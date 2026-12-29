-- One row per vendor bill. copy_no 2 means the vendor sent the same bill number again.
CREATE VIEW bill_list AS
SELECT b.*, e.deal_id, e.vendor_id, v.vendor_name, v.vendor_type, e.estimate, e.work_done,
       ROW_NUMBER() OVER (PARTITION BY e.vendor_id, b.vendor_ref ORDER BY b.received_date, b.bill_id) AS copy_no
FROM vendor_bills b
JOIN estimates e USING (estimate_id)
JOIN vendors v USING (vendor_id);

-- One row per estimate: what we expected, what came, and whether it came in time.
CREATE VIEW estimate_check AS
SELECT e.*, v.vendor_name, v.vendor_type, v.bill_within_days, date(e.work_done, '+' || v.bill_within_days || ' days') AS bill_expected,
       b.bill_id, b.received_date, b.net AS billed, 1.0 * b.net / e.estimate - 1 AS over_estimate,
       CASE WHEN e.work_done IS NULL THEN 'WORK NOT DONE'
            WHEN b.bill_id IS NULL AND r.today > date(e.work_done, '+' || v.bill_within_days || ' days') THEN 'LATE'
            WHEN b.bill_id IS NULL THEN 'WAITING'
            ELSE 'RECEIVED' END AS bill_status
FROM estimates e
JOIN vendors v USING (vendor_id)
LEFT JOIN bill_list b ON b.estimate_id = e.estimate_id AND b.copy_no = 1
CROSS JOIN rules r;
