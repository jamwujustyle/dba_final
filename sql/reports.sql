-- These four SELECT statements run unchanged on both supported databases.
-- Results listed here refer to the original sample.
-- 1. Available cameras: CAM-01, CAM-03, CAM-04.
SELECT asset_tag, name FROM inventory
WHERE category = 'Camera' AND status = 'Available' ORDER BY asset_tag;

-- 2. All loans to Aliya Karimova (student 3), newest first: 25, 21, 11, 1.
SELECT id, borrower, asset_tag, issuer, checked_out_at, due_at, returned_at
FROM loan_details WHERE borrower_id = 3 ORDER BY checked_out_at DESC, id DESC;

-- 3. Still-open loans due before noon campus time on 9 December 2026:
-- 25 / CAM-02 and 26 / LAP-01. Loan 27 is due at noon exactly.
SELECT id, borrower, asset_tag, checked_out_at, due_at FROM loan_details
WHERE returned_at IS NULL AND due_at < '2026-12-09 12:00:00'
ORDER BY due_at, id;

-- 4. Lifetime checkouts: Audio kit 7, Camera 10, Laptop 7, Projector 6.
SELECT name, loan_count FROM category_totals ORDER BY name;
