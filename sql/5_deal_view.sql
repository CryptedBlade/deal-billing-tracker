-- One row per deal: agreed, invoiced, received, unpaid, and vendor costs against the cap.
CREATE VIEW deal_summary AS
SELECT d.deal_id, d.deal_name, c.client_name, d.product, d.status, d.banker,
       (SELECT SUM(fee) FROM milestones m WHERE m.deal_id = d.deal_id) AS fees_agreed,
       (SELECT COALESCE(SUM(fee), 0) FROM milestones m WHERE m.deal_id = d.deal_id AND done_date IS NOT NULL) AS fees_earned,
       (SELECT COALESCE(SUM(total), 0) FROM receivables x WHERE x.deal_id = d.deal_id) AS invoiced,
       (SELECT COALESCE(SUM(received), 0) FROM receivables x WHERE x.deal_id = d.deal_id) AS received,
       (SELECT COALESCE(SUM(balance), 0) FROM receivables x WHERE x.deal_id = d.deal_id AND balance > 0) AS unpaid,
       (SELECT COALESCE(SUM(estimate), 0) FROM estimates e WHERE e.deal_id = d.deal_id) AS vendor_estimate,
       (SELECT COALESCE(SUM(net), 0) FROM bill_list b WHERE b.deal_id = d.deal_id AND copy_no = 1) AS vendor_billed,
       d.expense_cap
FROM deals d JOIN clients c USING (client_id);

-- Milestones that are done but have no issued invoice.
CREATE VIEW not_invoiced AS
SELECT m.*, d.deal_name, CAST(julianday(r.today) - julianday(m.done_date) AS INTEGER) AS days_waiting,
       (SELECT invoice_id FROM invoices i WHERE i.milestone_id = m.milestone_id) AS draft_id
FROM milestones m JOIN deals d USING (deal_id) CROSS JOIN rules r
WHERE m.done_date IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM invoices i WHERE i.milestone_id = m.milestone_id AND i.issued_date IS NOT NULL);
