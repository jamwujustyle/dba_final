# Campus equipment desk database design

**One loan means one physical item issued to one student by one staff member.** The asset tag distinguishes identical items. Two cameras of the same model can be lent separately.

![Four tables and the one-to-many relationships between them](equipment-erd.svg)

A category may classify many items. Each item can appear in many historical loans. Users connect to loans twice, once as the borrower and once as the issuing staff member. Each foreign key on a loan refers to exactly one parent row.

## Data dictionary

All fields are required except where the table below specifies a condition or permits an empty value. PostgreSQL generates identity IDs. SQLite generates an integer key when the app omits it. Equipment condition describes its physical state. Loan status comes from its return time.

| Table | Field | SQL type | Meaning and constraints |
| --- | --- | --- | --- |
| users | id | INTEGER | Primary key for one person |
| users | name | TEXT | Display name, nonblank |
| users | email | TEXT | Unique, trimmed, lowercase institutional email |
| users | role | TEXT | `student` or `staff` |
| users | active | INTEGER | 1 for active, 0 for inactive. Defaults to 1. |
| users | password_hash | TEXT | Salted password hash required for staff, NULL for students |
| categories | id | INTEGER | Primary key for one equipment category |
| categories | name | TEXT | Unique, nonblank category name |
| equipment | id | INTEGER | Primary key for one physical item |
| equipment | asset_tag | TEXT | Unique, nonblank uppercase tag |
| equipment | name | TEXT | Nonblank item description |
| equipment | category_id | INTEGER | Foreign key to categories.id |
| equipment | condition | TEXT | Serviceable, Maintenance or Retired |
| loans | id | INTEGER | Primary key for one checkout |
| loans | equipment_id | INTEGER | Foreign key to equipment.id |
| loans | borrower_id | INTEGER | Foreign key to users.id. The application checks for an active student at checkout. |
| loans | issuer_id | INTEGER | Foreign key to users.id. The application checks for active staff at checkout. Must differ from borrower_id. |
| loans | checked_out_at | TIMESTAMP | Checkout time in campus time (UTC+5) |
| loans | due_at | TIMESTAMP | Deadline, at or after checkout |
| loans | returned_at | TIMESTAMP | NULL while open, otherwise at or after checkout |

SQLite stores timestamps as fixed-width ISO text to second precision. PostgreSQL stores native timestamps without a timezone. Both receive the same campus-local values.

## How the four tables avoid repetition

Each cell holds one value. Every table uses a single-column primary key, so its non-key fields depend on the whole key. A user's email depends on the user, a category name on the category, and the due time on a particular loan. Keeping those facts on their own rows avoids transitive dependencies in the loan table. These are the design decisions that put the four base tables in third normal form.

The app deactivates people and retires items. Foreign keys protect records that existing loans reference. A return fills the existing row's return timestamp. A repeat return matches zero open rows and preserves the original timestamp.

## What the queries mean

| Report | Rule | Example in the original sample |
| --- | --- | --- |
| Availability | Serviceable item with zero open loans | CAM-01 is available. CAM-02 is on loan. CAM-05 is in maintenance. |
| Borrower history | Join loans to people and items and select one borrower | Aliya has loan IDs 25, 21, 11 and 1, newest first. |
| Overdue loans | Return time is NULL and due time is earlier than the evaluation time | At noon on 9 December 2026, loans 25 and 26 qualify. Loan 27 becomes overdue one second later. |
| Category totals | Count loan IDs across every item in each category | Cameras account for 10 of the 30 checkouts. |

The overdue cutoff tests the due dates of loans that **remain open now**. The four executable examples and their expected results are in [reports.sql](../sql/reports.sql).

## How checkout prevents a double loan

1. Start a write transaction. PostgreSQL locks the requested item with `FOR UPDATE` and reads the borrower and issuer with shared row locks. SQLite begins an immediate write transaction.
2. Confirm that the item is serviceable, the two users have the required roles and active status, and the item has no open loan.
3. Insert one row and commit. Any failure rolls back the transaction. At the storage level, a unique index on `equipment_id` covers only rows with `returned_at IS NULL`. Closed loans remain in the table.

Database references for the design are the [PostgreSQL partial-index documentation](https://www.postgresql.org/docs/current/indexes-partial.html) and the [SQLite partial-index documentation](https://www.sqlite.org/partialindex.html).
