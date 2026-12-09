# Test results

The packaged SQLite database passed 40 application and lending checks and 11 sample-data checks on 9 December 2026. Flask handled the form requests in process. The concurrent check used two independent connections to the same primary database file.

The workflow checks use uniquely tagged, temporary records. The sample checks compare all returned rows in each listed report with independently specified expected IDs, tags or totals.

## Staff screens and lending rules

| Case | Expected | Observed | Result |
| --- | --- | --- | --- |
| Staff-only inventory | 302 | 302 | Pass |
| Wrong password | Sign-in refused | Sign-in refused | Pass |
| Staff login opens inventory | Inventory displayed | Inventory displayed | Pass |
| Open people screen | 200 | 200 | Pass |
| Open reports screen | 200 | 200 | Pass |
| Open register equipment screen | 200 | 200 | Pass |
| Open edit equipment screen | 200 | 200 | Pass |
| Open register person screen | 200 | 200 | Pass |
| Open edit person screen | 200 | 200 | Pass |
| Open checkout screen | 200 | 200 | Pass |
| Form token required | 400 | 400 | Pass |
| Missing borrower field | Validation message displayed | Validation message displayed | Pass |
| Staff edits an item | Updated item displayed | Updated item displayed | Pass |
| Staff edits a borrower | Updated person displayed | Updated person displayed | Pass |
| Duplicate asset tag | Duplicate rejected | Duplicate rejected | Pass |
| Register equipment from the form | New item displayed | New item displayed | Pass |
| Register a student from the form | Person saved | Person saved | Pass |
| Checkout from staff form | One open loan and a return action | One open loan and a return action | Pass |
| Return after borrower deactivation | Loan closed | Loan closed | Pass |
| Repeated return | Rejected | Rejected | Pass |
| Original return timestamp preserved | Timestamp unchanged | Timestamp unchanged | Pass |
| Returned loan stays in history | [31] | [31] | Pass |
| Inactive borrower | Rejected | Rejected | Pass |
| Inactive issuer | Rejected | Rejected | Pass |
| Staff cannot be the borrower | Rejected | Rejected | Pass |
| Student cannot issue a loan | Rejected | Rejected | Pass |
| Due time precedes checkout | Rejected | Rejected | Pass |
| Missing required due time | Rejected | Rejected | Pass |
| Invalid equipment reference | Rejected | Rejected | Pass |
| Database due order | Rejected | Rejected | Pass |
| Database return order | Rejected | Rejected | Pass |
| Rejected loans leave no open rows | 0 | 0 | Pass |
| Two concurrent checkouts | ['Issued', 'Rejected'] | ['Issued', 'Rejected'] | Pass |
| Open loans after the race | 1 | 1 | Pass |
| Partial unique index blocks a direct duplicate | Rejected | Rejected | Pass |
| Returned item marked Maintenance | Maintenance | Maintenance | Pass |
| Checkout of maintenance equipment | Rejected | Rejected | Pass |
| Returned item marked Retired | Retired | Retired | Pass |
| Checkout of retired equipment | Rejected | Rejected | Pass |
| Historical borrower protected by a foreign key | Rejected | Rejected | Pass |

## Original sample and reports

| Case | Expected | Observed | Result |
| --- | --- | --- | --- |
| Student and staff rows | {'student': 10, 'staff': 2} | {'staff': 2, 'student': 10} | Pass |
| Tagged items | 20 | 20 | Pass |
| Loan rows | 30 | 30 | Pass |
| Every available asset tag | ['AUD-03', 'AUD-04', 'CAM-01', 'CAM-03', 'CAM-04', 'LAP-03', 'LAP-04', 'LAP-05', 'PRO-02', 'PRO-03', 'PRO-04', 'PRO-05'] | ['AUD-03', 'AUD-04', 'CAM-01', 'CAM-03', 'CAM-04', 'LAP-03', 'LAP-04', 'LAP-05', 'PRO-02', 'PRO-03', 'PRO-04', 'PRO-05'] | Pass |
| Search available cameras | ['CAM-01', 'CAM-03', 'CAM-04'] | ['CAM-01', 'CAM-03', 'CAM-04'] | Pass |
| Aliya's complete history, newest first | [25, 21, 11, 1] | [25, 21, 11, 1] | Pass |
| All open overdue loans at noon | [25, 26] | [25, 26] | Pass |
| One second after the boundary | [25, 26, 27] | [25, 26, 27] | Pass |
| All four category totals | [('Audio kit', 7), ('Camera', 10), ('Laptop', 7), ('Projector', 6)] | [('Audio kit', 7), ('Camera', 10), ('Laptop', 7), ('Projector', 6)] | Pass |
| SQLite file integrity | ok | ok | Pass |
| Foreign key violations | 0 | 0 | Pass |

## Class walkthrough and PostgreSQL

The sample staff login issued CAM-01 to Aliya Karimova and recorded its return. The newest row in her history retained the return time. This rehearsal ran in one rolled-back transaction so CAM-01 starts available in the submission.

The PostgreSQL driver installed successfully. A PostgreSQL parser accepted the schema, sample inserts and four reporting statements. Executing the transactions on the local PostgreSQL server requires a project database login, which was unavailable. The observed application results above apply to SQLite.

To repeat the checks, use the commands in the [project guide](../README.md).
