-- What each invoice should say, next to what it does say.
CREATE VIEW invoice_check AS
SELECT i.*, c.client_id, c.client_name, m.fee AS agreed_fee, m.done_date,
       CASE WHEN c.country <> 'India' THEN 'NONE' WHEN c.state = r.home_state THEN 'CGST+SGST' ELSE 'IGST' END AS right_tax_type,
       CASE WHEN c.country <> 'India' THEN 0 ELSE CAST(ROUND(i.net * r.gst_rate) AS INTEGER) END AS right_tax,
       -- 1 for the first invoice of a milestone, 2 for the next one
       CASE WHEN i.milestone_id IS NULL THEN 1
            ELSE ROW_NUMBER() OVER (PARTITION BY i.milestone_id ORDER BY i.issued_date IS NULL, i.issued_date, i.invoice_id) END AS copy_no
FROM invoices i
JOIN deals d USING (deal_id)
JOIN clients c USING (client_id)
LEFT JOIN milestones m USING (milestone_id)
CROSS JOIN rules r;

-- Every approval that is needed, and when it was given.
CREATE VIEW approvals_needed AS
SELECT x.item_type, x.item_id, x.deal_id, ru.role, a.approver, a.approved_date, x.used_date, x.prepared_by, x.net
FROM (SELECT 'INVOICE' AS item_type, invoice_id AS item_id, deal_id, net, issued_date AS used_date, prepared_by FROM invoices
      UNION ALL
      SELECT 'BILL', b.bill_id, e.deal_id, b.net, b.paid_date, NULL FROM vendor_bills b JOIN estimates e USING (estimate_id)) x
JOIN approval_rules ru ON ru.item_type = x.item_type AND x.net >= ru.min_net
LEFT JOIN approvals a ON a.item_type = x.item_type AND a.item_id = x.item_id AND a.role = ru.role;
