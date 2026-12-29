-- What is still owed on each issued invoice.
-- TDS counts as paid, because the client sends it to the tax office for us, but only up to 10% of the fee before GST.
CREATE VIEW invoice_balance AS
WITH paid AS (SELECT invoice_ref AS invoice_id, SUM(amount) AS received, SUM(tds_claimed) AS tds_claimed FROM receipts GROUP BY invoice_ref),
     credits AS (SELECT invoice_id, SUM(credit_net + credit_tax) AS credited, SUM(credit_net) AS credit_net FROM disputes GROUP BY invoice_id),
     sums AS (
        SELECT i.*, i.net + i.tax AS total, COALESCE(p.received, 0) AS received, COALESCE(p.tds_claimed, 0) AS tds_claimed,
               MIN(COALESCE(p.tds_claimed, 0), CASE WHEN c.country = 'India' THEN CAST(ROUND((i.net - COALESCE(cr.credit_net, 0)) * r.tds_rate) AS INTEGER) ELSE 0 END) AS tds_allowed,
               COALESCE(cr.credited, 0) AS credited, COALESCE(cr.credit_net, 0) AS credit_net
        FROM invoice_check i JOIN clients c USING (client_id) CROSS JOIN rules r
        LEFT JOIN paid p USING (invoice_id) LEFT JOIN credits cr USING (invoice_id)
        WHERE i.issued_date IS NOT NULL)
SELECT s.*, s.total - s.received - s.tds_allowed - s.credited AS balance,
       -- the part of the balance that will come as TDS and not as cash
       CASE WHEN s.right_tax_type = 'NONE' THEN 0 ELSE MAX(0, CAST(ROUND((s.net - s.credit_net) * r.tds_rate) AS INTEGER) - s.tds_claimed) END AS tds_to_come,
       MAX(0, CAST(julianday(r.today) - julianday(s.due_date) AS INTEGER)) AS days_overdue
FROM sums s CROSS JOIN rules r;

-- Money that came in without a real invoice number, and the invoice it seems to belong to (same payer, same amount).
CREATE VIEW unmatched_money AS
SELECT rc.*, b.invoice_id AS likely_invoice, b.deal_id
FROM receipts rc
LEFT JOIN invoice_balance b ON b.client_name = rc.payer AND b.balance = rc.amount + rc.tds_claimed
WHERE rc.invoice_ref NOT IN (SELECT invoice_id FROM invoices);

-- What to do about each invoice today. The first line that fits wins.
CREATE VIEW receivables AS
SELECT b.*,
       CASE WHEN balance <= 0 OR days_overdue = 0 THEN 'Not overdue' WHEN days_overdue <= 30 THEN '1-30 days' WHEN days_overdue <= 60 THEN '31-60 days' ELSE 'Over 60 days' END AS age_group,
       CASE WHEN balance = 0 THEN 'PAID'
            WHEN balance < 0 THEN 'PAID TOO MUCH'
            WHEN copy_no > 1 OR (agreed_fee IS NOT NULL AND net <> agreed_fee) OR tax <> right_tax OR tax_type <> right_tax_type THEN 'FIX THE INVOICE'
            WHEN invoice_id IN (SELECT likely_invoice FROM unmatched_money) THEN 'MATCH THE MONEY'
            WHEN invoice_id IN (SELECT invoice_id FROM disputes WHERE closed IS NULL) THEN 'SETTLE THE DISPUTE'
            WHEN received > 0 THEN 'PAID SHORT'
            WHEN days_overdue > 0 THEN 'CHASE'
            ELSE 'NOT DUE YET' END AS status
FROM invoice_balance b;
