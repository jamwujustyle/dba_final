# Campus Equipment Loan Management System

Zhamshid Abdulazizov · Database Applications · Webster University in Tashkent

A staff member can look up a tagged camera, lend it to a student and record its return. The same loan record supplies the due date and the student's borrowing history. All sample people and transactions are fictional.

## Run the class demo

1. Extract the whole submission ZIP. Open a terminal inside the extracted `Campus-Equipment` folder, the one containing `app.py`.
2. With **Python 3.10 or newer** and SQLite 3.35 or newer (included in most current Python installations), run **`python3 app.py`**. On Windows, run **`py -3 app.py`**.
3. Open **[the equipment desk](http://127.0.0.1:5055/)** in your browser. Keep the terminal open during the demo.
4. Sign in with **`desk@campus.example`** and the sample password **`CameraDesk26`**.

The bundled web libraries and preloaded database work offline. Press Ctrl+C in the terminal to stop. Restarting keeps your changes. If the address is already in use by this project, open the existing desk in your browser.

## Present in about three minutes

Open **Class presentation.pptx**. Each slide has speaker notes. For a one-page rehearsal sheet, open **[Class walkthrough](docs/Class%20walkthrough.html)** in a browser.

| Time | Show | Point to make |
| --- | --- | --- |
| 0:00–0:30 | Title and tables | One asset tag identifies one physical camera. |
| 0:30–1:30 | Equipment | Search **CAM-01**, click **Filter**, choose **Check out**, select **Aliya Karimova**, keep the suggested due time and **Confirm checkout**. The row now shows **On loan** and Aliya's name. |
| 1:30–2:15 | Return and history | Click **Return item**. The camera becomes **Available**. Under **People**, search for Aliya and open **History** to see the completed loan. |
| 2:15–3:00 | Reports | Set the overdue cutoff to **9 December 2026 at 12:00:00** and apply it. In the supplied sample, CAM-02 and LAP-01 are overdue. PRO-01 is due exactly at noon. |

Every rehearsal adds one legitimate history row. Returning CAM-01 prepares it for the next rehearsal. If you need the original 30-row dataset, keep the original submission ZIP and extract a fresh copy for later use.

## Staff guide

- **Register or edit equipment.** On Equipment choose **Register equipment**, enter a unique tag, name, category and condition, then save. Select an existing asset tag to edit it. Set its condition to **Maintenance** or **Retired** when it should stay off the shelf.
- **Maintain people.** Under People choose **Register person** for a student or staff member. Staff need a password of at least eight characters. Click a name to edit its details or make it inactive. The second sample staff login is `evening@campus.example` with sample password `EveningDesk26`.
- **Check out and return.** Only serviceable items with no open loan offer checkout. Only active students appear in the borrower list. Keep the suggested deadline or enter another campus time at or after checkout. A return closes the loan even if the borrower has since become inactive.
- **Read reports.** The availability search filters the current inventory. Borrower history includes open and completed loans. The overdue report lists currently open loans due strictly before the selected cutoff. It opens with the current campus time. Category totals count all recorded checkouts.
- **Respond to a validation message.** For a duplicate tag or email, find the existing record under Equipment or People. For an unavailable item, choose another available tag. If a form expires, reload and sign in again if prompted.

## Files to review

| File | Purpose |
| --- | --- |
| `app.py`, `templates/`, `static/` | Staff login, forms and searchable reports |
| `lending.py` | Checkout, return and report rules |
| `database.py` | Connections, parameter binding and transaction boundaries |
| `data/campus.sqlite3` | Ready-to-use class database |
| `sql/` | Database schemas, shared sample inserts and four example reporting queries |
| [Database design](docs/Database%20design.md) and [entity relationship diagram](docs/equipment-erd.svg) | Fields, keys, relationships and normalization |
| [Test results](docs/Test%20results.md) and `verify.py` | Expected and observed results, plus repeatable checks |
| [Completed proposal](docs/Project%20proposal.docx) | Original course proposal |
| `runtime/flask-runtime.zip` | Pure-Python copies of Flask and its dependencies, with license files |
| `requirements.txt`, `requirements-postgres.txt` | Dependency declarations for a conventional Python environment |

## Local development

The project's root `justfile` wraps the same Python commands. With Python and the optional `just` command runner installed, run `just` to list recipes. Windows users can use the direct `py -3` commands above and below.

| Command | Purpose |
| --- | --- |
| `just run` | Run the primary app in the foreground |
| `just check` or `python3 verify.py` | Check forms and lending rules. Each run creates uniquely named fixture records and removes them at the end. Close any active checkout form during the check. |
| `just check-sample` or `python3 verify.py --sample` | Read-only comparison of the **original** sample with the expected reports. Run before editing records or rehearsing. |
| `just setup-postgres` | Install the optional PostgreSQL driver into the project's virtual environment. Requires internet access for initial installation. |

The classroom run uses one local Flask process bound to the loopback address. All displayed times use campus time (UTC+5). Passwords are stored as salted hashes. Form tokens protect state-changing submissions, and the app binds database values as SQL parameters.

## PostgreSQL version

The proposal specifies PostgreSQL. The PostgreSQL schema, sample SQL and backend are included. The preloaded SQLite file gives the classroom version the same tables and reports with one-command startup. The verified run used SQLite. PostgreSQL requires access to an existing dedicated database.

1. In this folder, run `just setup-postgres`. Activate the environment with `source .venv/bin/activate` on Linux/macOS or `.venv\Scripts\activate.bat` in Windows Command Prompt. Without just, create a virtual environment, activate it and run `python -m pip install -r requirements-postgres.txt`.
2. Set `CAMPUS_DATABASE_URL` to the connection string for an **empty project database**. The account needs permission to create tables, views and indexes. A libpq service string such as `service=campus_loans` also works when already configured.
3. Using psql connected to that database, run the following commands once **from this project directory**. Both files load in a single transaction. A second attempt against populated tables stops at the first existing table.

   ```sql
   \set ON_ERROR_STOP on
   BEGIN;
   \i sql/schema-postgres.sql
   \i sql/sample.sql
   COMMIT;
   ```

4. With the environment still active, run `python verify.py --sample`, `python verify.py` and then `python app.py`. Clear `CAMPUS_DATABASE_URL` to select the bundled SQLite file again.

PostgreSQL locks the item row during checkout. SQLite takes a write transaction before reading it. Both schemas enforce the same unique index on open loans. The SQL examples in `sql/reports.sql` work with either database.
