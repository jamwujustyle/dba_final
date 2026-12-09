"""Staff screens for the campus equipment desk. Start with python app.py."""
import re
import secrets
import sys
from pathlib import Path
from datetime import datetime, timedelta

# The ZIP includes the pure-Python web runtime so the demo works offline.
sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime" / "flask-runtime.zip"))

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import lending
from database import INTEGRITY_ERRORS, transaction
from lending import DeskError, campus_now

app = Flask(__name__)
# A local desk session lasts until sign-out or app restart.
app.config.update(SECRET_KEY=secrets.token_bytes(32), SESSION_COOKIE_SAMESITE="Lax")
CONDITIONS = ("Serviceable", "Maintenance", "Retired")
STATES = ("Available", "On loan", "Maintenance", "Retired")


def token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = token


@app.template_filter("moment")
def moment(value):
    return str(value)[:16] if value else "—"


@app.before_request
def identify_staff():
    if request.endpoint in ("static", None):
        return
    if request.method == "POST" and not secrets.compare_digest(
            session.get("csrf", "-"), request.form.get("csrf", "")):
        abort(400, "This form expired. Reload the page and try again.")
    g.staff = None
    if session.get("staff_id"):
        with transaction() as db:
            g.staff = db.one("SELECT id, name FROM users WHERE id = ? AND role = 'staff' AND active = 1",
                             (session["staff_id"],))
    if not g.staff and request.endpoint != "login":
        return redirect(url_for("login"))


def required(field, label):
    value = request.form.get(field, "").strip()
    if not value or len(value) > 160:
        raise DeskError(f"Enter {label} (up to 160 characters).")
    return value


def identifier(field):
    try:
        number = int(request.form.get(field, ""))
        if 0 < number < 2**31:
            return number
    except ValueError:
        pass
    raise DeskError("Choose an entry from each list.")


def local_time(value):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None and "T" in value:
            return parsed.replace(microsecond=0)
    except ValueError:
        pass
    raise DeskError("Enter a valid campus date and time.")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with transaction() as db:
            user = db.one("SELECT * FROM users WHERE email = ? AND role = 'staff' AND active = 1",
                          (request.form.get("email", "").strip().lower(),))
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["staff_id"] = user["id"]
            return redirect(url_for("equipment"))
        flash("Check your email and password, or ask whether your staff account is active.", "error")
    return render_template("login.html", title="Staff sign-in")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
def equipment():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", type=int) or 0
    status = request.args.get("status", "")
    now = campus_now()
    with transaction() as db:
        rows = lending.inventory(db, q, category, status)
        categories = db.all("SELECT * FROM categories ORDER BY name")
        counts = {r["status"]: r["n"] for r in db.all("SELECT status, COUNT(*) AS n FROM inventory GROUP BY status")}
        overdue_count = len(lending.overdue(db, now))
    return render_template("equipment.html", title="Equipment", rows=rows, categories=categories,
                           counts=counts, states=STATES, q=q, category=category, status=status,
                           now=lending.stamp(now), overdue_count=overdue_count)


@app.route("/equipment/new", methods=["GET", "POST"], defaults={"item_id": None})
@app.route("/equipment/<int:item_id>/edit", methods=["GET", "POST"])
def edit_equipment(item_id):
    with transaction() as db:
        item = db.one("SELECT * FROM equipment WHERE id = ?", (item_id,)) if item_id else {}
        if item_id and item is None:
            abort(404)
        categories = db.all("SELECT * FROM categories ORDER BY name")
    if request.method == "POST":
        try:
            name = required("name", "an equipment name")
            tag = required("asset_tag", "an asset tag").upper()
            category = identifier("category_id")
            condition = request.form.get("condition")
            if condition not in CONDITIONS or category not in [c["id"] for c in categories]:
                raise DeskError("Select a listed category and condition.")
            values = (name, tag, category, condition)
            with transaction(write=True) as db:
                if item_id:
                    db.execute("UPDATE equipment SET name=?, asset_tag=?, category_id=?, condition=? WHERE id=?",
                               (*values, item_id))
                else:
                    db.execute("INSERT INTO equipment (name, asset_tag, category_id, condition) VALUES (?, ?, ?, ?)", values)
            flash(f"Equipment {tag} saved.", "success")
            return redirect(url_for("equipment", q=tag))
        except DeskError as error:
            flash(str(error), "error")
        except INTEGRITY_ERRORS:
            flash("That asset tag is already in use. Choose a unique tag.", "error")
    return render_template("item.html", title="Edit equipment" if item_id else "Register equipment",
                           values=request.form if request.method == "POST" else item,
                           categories=categories, conditions=CONDITIONS)


@app.get("/people")
def people():
    q = request.args.get("q", "").strip().lower()
    with transaction() as db:
        users = db.all("""SELECT id, name, email, role, active FROM users
                          WHERE lower(name) LIKE ? OR email LIKE ? ORDER BY name""", ("%" + q + "%", "%" + q + "%"))
    return render_template("people.html", title="People", users=users, q=q)


@app.route("/people/new", methods=["GET", "POST"], defaults={"user_id": None})
@app.route("/people/<int:user_id>/edit", methods=["GET", "POST"])
def edit_person(user_id):
    with transaction() as db:
        person = db.one("SELECT id, name, email, role, active FROM users WHERE id=?", (user_id,)) if user_id else {}
        if user_id and person is None:
            abort(404)
    if request.method == "POST":
        try:
            name = required("name", "a name")
            email = required("email", "an email").lower()
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                raise DeskError("Enter a valid institutional email address.")
            active = int(request.form.get("active") == "1")
            if user_id == g.staff["id"] and not active:
                raise DeskError("Keep your own staff account active.")
            role = person["role"] if user_id else request.form.get("role", "")
            if role not in ("student", "staff"):
                raise DeskError("Choose Student or Staff.")
            password = request.form.get("password", "")
            if role == "staff" and (password or not user_id) and len(password) < 8:
                raise DeskError("Use at least eight characters for a staff password.")
            with transaction(write=True) as db:
                if user_id:
                    db.execute("UPDATE users SET name=?, email=?, active=? WHERE id=?", (name, email, active, user_id))
                    if role == "staff" and password:
                        db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), user_id))
                else:
                    hashed = generate_password_hash(password) if role == "staff" else None
                    db.execute("INSERT INTO users (name, email, role, active, password_hash) VALUES (?, ?, ?, ?, ?)",
                               (name, email, role, active, hashed))
            flash(f"Record saved for {name}.", "success")
            return redirect(url_for("people", q=email))
        except DeskError as error:
            flash(str(error), "error")
        except INTEGRITY_ERRORS:
            flash("That email already belongs to another person.", "error")
    values = request.form if request.method == "POST" else person
    return render_template("person.html", title="Edit person" if user_id else "Register person",
                           values=values, original=person, editing=bool(user_id))


@app.route("/checkout/<int:item_id>", methods=["GET", "POST"])
def checkout(item_id):
    with transaction() as db:
        item = db.one("SELECT * FROM inventory WHERE id=?", (item_id,))
        if not item:
            abort(404)
        students = db.all("SELECT id, name FROM users WHERE role='student' AND active=1 ORDER BY name")
    if request.method == "POST":
        try:
            lending.checkout(item_id, identifier("borrower_id"), g.staff["id"], local_time(request.form.get("due_at", "")))
            flash(f"{item['asset_tag']} checked out.", "success")
            return redirect(url_for("equipment", q=item["asset_tag"]))
        except DeskError as error:
            flash(str(error), "error")
    due = request.form.get("due_at", (campus_now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"))
    return render_template("checkout.html", title="Check out equipment", item=item, students=students, due=due)


@app.post("/return/<int:loan_id>")
def record_return(loan_id):
    try:
        lending.return_item(loan_id)
        flash("Return recorded. The loan stays in the borrower’s history.", "success")
    except DeskError as error:
        flash(str(error), "error")
    return redirect(url_for("equipment", q=request.form.get("tag", "")))


@app.get("/reports")
def reports():
    cutoff = campus_now()
    supplied = request.args.get("cutoff", "")
    if supplied:
        try:
            cutoff = local_time(supplied)
        except DeskError as error:
            flash(str(error), "error")
    borrower = request.args.get("borrower", type=int) or 0
    with transaction() as db:
        students = db.all("SELECT id, name FROM users WHERE role='student' ORDER BY name")
        past_due = lending.overdue(db, cutoff)
        loans = lending.history(db, borrower) if borrower else []
        counts = lending.totals(db)
    return render_template("reports.html", title="Loan reports", cutoff=cutoff.isoformat(timespec="seconds"),
                           students=students, borrower=borrower, loans=loans, past_due=past_due, counts=counts)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055, debug=False, use_reloader=False)
