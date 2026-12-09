"""The desk's two transactions and its report queries."""
from datetime import datetime, timedelta, timezone

from database import PG_URL, transaction

CAMPUS_ZONE = timezone(timedelta(hours=5))


class DeskError(ValueError):
    """A rule the staff member can act on."""


def campus_now():
    return datetime.now(CAMPUS_ZONE).replace(tzinfo=None, microsecond=0)


def stamp(value):
    return value.isoformat(sep=" ", timespec="seconds")


def checkout(equipment_id, borrower_id, issuer_id, due, now=None):
    with transaction(write=True) as db:
        item_lock = " FOR UPDATE" if PG_URL else ""
        user_lock = " FOR SHARE" if PG_URL else ""
        item = db.one("SELECT condition FROM equipment WHERE id = ?" + item_lock, (equipment_id,))
        if not item or item["condition"] != "Serviceable":
            raise DeskError("Choose serviceable equipment.")
        borrower = db.one("SELECT role, active FROM users WHERE id = ?" + user_lock, (borrower_id,))
        staff = db.one("SELECT role, active FROM users WHERE id = ?" + user_lock, (issuer_id,))
        if not borrower or borrower["role"] != "student" or not borrower["active"]:
            raise DeskError("Choose an active student.")
        if not staff or staff["role"] != "staff" or not staff["active"]:
            raise DeskError("An active staff account must issue the loan.")
        if db.one("SELECT id FROM loans WHERE equipment_id = ? AND returned_at IS NULL", (equipment_id,)):
            raise DeskError("This item is already on loan.")
        issued = now or campus_now()
        if due < issued:
            raise DeskError("Choose a due time at or after checkout.")
        loan = db.one("""INSERT INTO loans (equipment_id, borrower_id, issuer_id, checked_out_at, due_at)
                         VALUES (?, ?, ?, ?, ?) RETURNING id""",
                      (equipment_id, borrower_id, issuer_id, stamp(issued), stamp(due)))
        return loan["id"]


def return_item(loan_id, now=None):
    with transaction(write=True) as db:
        row = db.one("""UPDATE loans SET returned_at = ?
                        WHERE id = ? AND returned_at IS NULL RETURNING id""",
                     (stamp(now or campus_now()), loan_id))
        if not row:
            raise DeskError("There is no open loan to return. Check the loan history.")


def inventory(db, query="", category_id=0, status=""):
    pattern = "%" + query.lower() + "%"
    return db.all("""SELECT * FROM inventory
        WHERE (lower(asset_tag) LIKE ? OR lower(name) LIKE ?)
        AND (? = 0 OR category_id = ?) AND (? = '' OR status = ?)
        ORDER BY category, asset_tag""", (pattern, pattern, category_id, category_id, status, status))


def history(db, borrower_id):
    return db.all("""SELECT * FROM loan_details WHERE borrower_id = ?
                     ORDER BY checked_out_at DESC, id DESC""", (borrower_id,))


def overdue(db, cutoff):
    return db.all("""SELECT * FROM loan_details WHERE returned_at IS NULL AND due_at < ?
                     ORDER BY due_at, id""", (stamp(cutoff),))


def totals(db):
    return db.all("SELECT * FROM category_totals ORDER BY name")
