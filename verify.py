"""Repeatable checks on the primary project database. See README for both modes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from uuid import uuid4

from app import app
from werkzeug.security import generate_password_hash

import lending
from database import INTEGRITY_ERRORS, PG_URL, transaction

CUT = datetime(2026, 12, 9, 12)
checks = []


def compare(case, expected, actual):
    if expected != actual:
        raise AssertionError(f"{case}: expected {expected!r}, got {actual!r}")
    checks.append((case, str(expected), str(actual)))
    print(f"PASS  {case}  |  {actual}")


def rejected(case, error_types, operation):
    try:
        operation()
    except error_types:
        compare(case, "Rejected", "Rejected")
    else:
        raise AssertionError(f"{case}: operation unexpectedly succeeded")


def sample():
    with transaction() as db:
        counts = {r["role"]: r["n"] for r in db.all("SELECT role, COUNT(*) AS n FROM users GROUP BY role")}
        compare("Student and staff rows", {"student": 10, "staff": 2}, counts)
        compare("Tagged items", 20, len(lending.inventory(db)))
        compare("Loan rows", 30, db.one("SELECT COUNT(*) AS n FROM loans")["n"])
        expected = ["AUD-03", "AUD-04", "CAM-01", "CAM-03", "CAM-04", "LAP-03",
                    "LAP-04", "LAP-05", "PRO-02", "PRO-03", "PRO-04", "PRO-05"]
        compare("Every available asset tag", expected, [r["asset_tag"] for r in lending.inventory(db, status="Available")])
        compare("Search available cameras", ["CAM-01", "CAM-03", "CAM-04"],
                [r["asset_tag"] for r in lending.inventory(db, "cam-", 1, "Available")])
        compare("Aliya's complete history, newest first", [25, 21, 11, 1], [r["id"] for r in lending.history(db, 3)])
        compare("All open overdue loans at noon", [25, 26], [r["id"] for r in lending.overdue(db, CUT)])
        compare("One second after the boundary", [25, 26, 27],
                [r["id"] for r in lending.overdue(db, CUT + timedelta(seconds=1))])
        compare("All four category totals", [("Audio kit", 7), ("Camera", 10), ("Laptop", 7), ("Projector", 6)],
                [(r["name"], r["loan_count"]) for r in lending.totals(db)])
        if not PG_URL:
            compare("SQLite file integrity", "ok", db.one("PRAGMA integrity_check")[0])
            compare("Foreign key violations", 0, len(db.all("PRAGMA foreign_key_check")))


def rule_checks():
    # Give this run its own rows in the primary database. Cleanup uses these exact IDs.
    suffix = uuid4().hex[:12]
    tag, mail, password = "CHECK-" + suffix.upper(), suffix + "@campus.example", uuid4().hex
    with transaction(write=True) as db:
        cat = db.one("INSERT INTO categories (name) VALUES (?) RETURNING id", (tag,))["id"]
        item = db.one("""INSERT INTO equipment (asset_tag,name,category_id,condition)
                         VALUES (?, 'Check camera', ?, 'Serviceable') RETURNING id""", (tag, cat))["id"]
        staff = db.one("""INSERT INTO users (name,email,role,active,password_hash)
                          VALUES ('Check staff',?,'staff',1,?) RETURNING id""",
                       (mail, generate_password_hash(password)))["id"]
        student = db.one("""INSERT INTO users (name,email,role,active) VALUES ('Check student',?,'student',1)
                            RETURNING id""", ("s" + mail,))["id"]

    def run_sql(query, params):
        with transaction(write=True) as db:
            db.execute(query, params)

    def issue():
        return lending.checkout(item, student, staff, CUT + timedelta(days=2), now=CUT)

    def open_loans():
        with transaction() as db:
            return db.all("SELECT id FROM loans WHERE equipment_id=? AND returned_at IS NULL", (item,))

    try:
        client = app.test_client()
        compare("Staff-only inventory", 302, client.get("/").status_code)
        client.get("/login")
        with client.session_transaction() as session:
            token = session["csrf"]
        compare("Wrong password", True, b"Check your email" in client.post("/login", data={
            "email": mail, "password": "wrong", "csrf": token}).data)
        login = client.post("/login", data={"email": mail, "password": password, "csrf": token}, follow_redirects=True)
        compare("Staff login opens inventory", True, login.status_code == 200 and b"Register equipment" in login.data)
        with client.session_transaction() as session:
            token = session["csrf"]
        for label, page in [("people", "/people"), ("reports", "/reports"), ("register equipment", "/equipment/new"),
                            ("edit equipment", f"/equipment/{item}/edit"), ("register person", "/people/new"),
                            ("edit person", f"/people/{student}/edit"), ("checkout", f"/checkout/{item}")]:
            compare("Open " + label + " screen", 200, client.get(page).status_code)
        compare("Form token required", 400, client.post(f"/checkout/{item}", data={}).status_code)
        compare("Missing borrower field", True, b"Choose an entry" in client.post(f"/checkout/{item}", data={
            "csrf": token, "due_at": "2099-01-01T12:00"}).data)
        reply = client.post(f"/equipment/{item}/edit", data={"csrf": token, "name": "Edited camera",
            "asset_tag": tag, "category_id": cat, "condition": "Serviceable"}, follow_redirects=True)
        compare("Staff edits an item", True, b"Edited camera" in reply.data)
        reply = client.post(f"/people/{student}/edit", data={"csrf": token, "name": "Edited student",
            "email": "s" + mail, "active": "1"}, follow_redirects=True)
        compare("Staff edits a borrower", True, b"Edited student" in reply.data)
        duplicate = client.post("/equipment/new", data={"csrf": token, "name": "Duplicate", "asset_tag": tag,
                                                       "category_id": cat, "condition": "Serviceable"})
        compare("Duplicate asset tag", True, b"already in use" in duplicate.data)
        new_item = client.post("/equipment/new", data={"csrf": token, "name": "New camera", "asset_tag": tag + "-B",
                              "category_id": cat, "condition": "Serviceable"}, follow_redirects=True)
        compare("Register equipment from the form", True, new_item.status_code == 200 and b"New camera" in new_item.data)
        new_student = client.post("/people/new", data={"csrf": token, "name": "New student", "email": "new" + mail,
                                  "role": "student", "active": "1"}, follow_redirects=True)
        compare("Register a student from the form", True, new_student.status_code == 200 and b"Record saved" in new_student.data)
        due = (lending.campus_now() + timedelta(days=2)).isoformat(timespec="minutes")
        reply = client.post(f"/checkout/{item}", data={"csrf": token, "borrower_id": student, "due_at": due},
                            follow_redirects=True)
        compare("Checkout from staff form", True, b"Return item" in reply.data and len(open_loans()) == 1)
        loan_id = open_loans()[0]["id"]
        run_sql("UPDATE users SET active=0 WHERE id=?", (student,))
        reply = client.post(f"/return/{loan_id}", data={"csrf": token, "tag": tag}, follow_redirects=True)
        compare("Return after borrower deactivation", True, b"Return recorded" in reply.data and not open_loans())
        with transaction() as db:
            first_return = db.one("SELECT returned_at FROM loans WHERE id=?", (loan_id,))["returned_at"]
        rejected("Repeated return", lending.DeskError, lambda: lending.return_item(loan_id))
        with transaction() as db:
            compare("Original return timestamp preserved", True,
                    first_return == db.one("SELECT returned_at FROM loans WHERE id=?", (loan_id,))["returned_at"])
            compare("Returned loan stays in history", [loan_id], [r["id"] for r in lending.history(db, student)])
        rejected("Inactive borrower", lending.DeskError, issue)
        run_sql("UPDATE users SET active=1 WHERE id=?", (student,))
        run_sql("UPDATE users SET active=0 WHERE id=?", (staff,))
        rejected("Inactive issuer", lending.DeskError, issue)
        run_sql("UPDATE users SET active=1 WHERE id=?", (staff,))
        rejected("Staff cannot be the borrower", lending.DeskError,
                 lambda: lending.checkout(item, staff, staff, CUT, now=CUT))
        rejected("Student cannot issue a loan", lending.DeskError,
                 lambda: lending.checkout(item, student, student, CUT, now=CUT))
        rejected("Due time precedes checkout", lending.DeskError,
                 lambda: lending.checkout(item, student, staff, CUT - timedelta(seconds=1), now=CUT))
        insert = """INSERT INTO loans (equipment_id, borrower_id, issuer_id, checked_out_at, due_at, returned_at)
                    VALUES (?, ?, ?, ?, ?, ?)"""
        checkout_at = lending.stamp(CUT)
        invalid_time = lending.stamp(CUT - timedelta(seconds=1))
        for case, fields in [
            ("Missing required due time", (item, student, staff, checkout_at, None, None)),
            ("Invalid equipment reference", (-1, student, staff, checkout_at, checkout_at, None)),
            ("Database due order", (item, student, staff, checkout_at, invalid_time, None)),
            ("Database return order", (item, student, staff, checkout_at, checkout_at, invalid_time)),
        ]:
            rejected(case, INTEGRITY_ERRORS, lambda: run_sql(insert, fields))
        compare("Rejected loans leave no open rows", 0, len(open_loans()))

        barrier = Barrier(2)
        def compete():
            barrier.wait(timeout=10)
            try:
                issue()
                return "Issued"
            except lending.DeskError:
                return "Rejected"
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(compete) for _ in range(2)]
            compare("Two concurrent checkouts", ["Issued", "Rejected"], sorted(a.result() for a in attempts))
        compare("Open loans after the race", 1, len(open_loans()))
        rejected("Partial unique index blocks a direct duplicate", INTEGRITY_ERRORS, lambda: run_sql(
            insert, (item, student, staff, checkout_at, checkout_at, None)))
        loan_id = open_loans()[0]["id"]
        run_sql("UPDATE equipment SET condition='Maintenance' WHERE id=?", (item,))
        lending.return_item(loan_id, now=CUT + timedelta(days=1))
        for condition in ("Maintenance", "Retired"):
            run_sql("UPDATE equipment SET condition=? WHERE id=?", (condition, item))
            with transaction() as db:
                compare("Returned item marked " + condition, condition, db.one("SELECT status FROM inventory WHERE id=?", (item,))["status"])
            rejected("Checkout of " + condition.lower() + " equipment", lending.DeskError, issue)
        rejected("Historical borrower protected by a foreign key", INTEGRITY_ERRORS,
                 lambda: run_sql("DELETE FROM users WHERE id=?", (student,)))
    finally:
        with transaction(write=True) as db:
            db.execute("DELETE FROM loans WHERE equipment_id=?", (item,))
            db.execute("DELETE FROM equipment WHERE category_id=?", (cat,))
            db.execute("DELETE FROM users WHERE id IN (?,?) OR email=?", (student, staff, "new" + mail))
            db.execute("DELETE FROM categories WHERE id=?", (cat,))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="compare the original sample reports")
    if parser.parse_args().sample:
        sample()
    else:
        rule_checks()
    print(f"{len(checks)} checks passed.")
