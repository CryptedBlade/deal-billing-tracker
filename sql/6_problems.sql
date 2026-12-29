-- Every problem in one list. amount is the money the problem touches, in rupees.
CREATE TABLE problems AS
WITH found AS (
    SELECT 'I1' AS code, invoice_id AS item, deal_id, ABS(net - agreed_fee) AS amount,
           'Invoice says Rs ' || printf('%.1f', net / 1e5) || ' lakh, the letter says Rs ' || printf('%.1f', agreed_fee / 1e5) || ' lakh' AS detail
    FROM invoice_check WHERE net <> agreed_fee AND copy_no = 1
    UNION ALL
    SELECT 'I2', invoice_id, deal_id, tax, 'Charged ' || tax_type || ' of Rs ' || printf('%.1f', tax / 1e5) || ' lakh, should be ' ||
           CASE right_tax_type WHEN 'NONE' THEN 'no GST (overseas client)' ELSE right_tax_type END
    FROM invoice_check WHERE tax_type <> right_tax_type OR tax <> right_tax
    UNION ALL
    SELECT 'I3', x.invoice_id, x.deal_id, x.net + x.tax, 'Same milestone as ' || f.invoice_id
    FROM invoice_check x JOIN invoice_check f ON f.milestone_id = x.milestone_id AND f.copy_no = 1 WHERE x.copy_no > 1
    UNION ALL
    SELECT CASE item_type WHEN 'INVOICE' THEN 'I4' ELSE 'V4' END, item_id, deal_id, net,
           role || CASE WHEN approved_date IS NULL THEN ' approval is missing' ELSE ' approved on ' || approved_date || ', after ' || used_date END
    FROM approvals_needed WHERE used_date IS NOT NULL AND (approved_date IS NULL OR approved_date > used_date)
    UNION ALL
    SELECT 'I5', item_id, deal_id, net, approver || ' prepared it and gave the ' || role || ' approval'
    FROM approvals_needed WHERE approver = prepared_by
    UNION ALL
    SELECT 'I6', milestone_id, deal_id, fee, milestone || ' ' || days_waiting || ' days ago. ' ||
           CASE WHEN draft_id IS NULL THEN 'No draft exists' ELSE 'Draft ' || draft_id || ' is waiting for approval' END ||
           CASE WHEN days_waiting > invoice_limit_days THEN '. Over the ' || invoice_limit_days || '-day limit' ELSE '' END
    FROM not_invoiced CROSS JOIN rules WHERE days_waiting > invoice_target_days
    UNION ALL
    SELECT 'I7', invoice_id, deal_id, net, 'Sent ' || CAST(julianday(issued_date) - julianday(done_date) AS INTEGER) || ' days after the milestone'
    FROM invoice_check CROSS JOIN rules WHERE copy_no = 1 AND julianday(issued_date) - julianday(done_date) > invoice_limit_days
    UNION ALL
    SELECT 'I8', client_id, MIN(deal_id), SUM(net), client_name || ' has ' || COUNT(*) || ' invoices'
    FROM invoice_check JOIN clients USING (client_id, client_name) WHERE compliance <> 'CLEARED' AND issued_date IS NOT NULL GROUP BY client_id
    UNION ALL
    SELECT 'I9', client_id, MIN(deal_id), NULL, client_name FROM clients JOIN deals USING (client_id) WHERE contact_email IS NULL GROUP BY client_id
    UNION ALL
    SELECT 'V1', bill_id, deal_id, billed - estimate, vendor_name || ' billed ' || CAST(ROUND(over_estimate * 100) AS INTEGER) || '% over the estimate'
    FROM estimate_check CROSS JOIN rules WHERE over_estimate > estimate_tolerance
    UNION ALL
    SELECT 'V2', x.bill_id, x.deal_id, x.net + x.gst, x.vendor_name || ' number ' || x.vendor_ref || ' already came as ' || f.bill_id
    FROM bill_list x JOIN bill_list f ON f.vendor_id = x.vendor_id AND f.vendor_ref = x.vendor_ref AND f.copy_no = 1 WHERE x.copy_no > 1
    UNION ALL
    SELECT 'V3', estimate_id, deal_id, estimate, vendor_name || ' was due to bill by ' || bill_expected FROM estimate_check WHERE bill_status = 'LATE'
    UNION ALL
    SELECT 'V5', bill_id, deal_id, net + gst, vendor_name || ' was due on ' || due_date
    FROM bill_list CROSS JOIN rules WHERE paid_date IS NULL AND due_date < today AND copy_no = 1
    UNION ALL
    SELECT 'V6', bill_id, deal_id, net, vendor_name || ' bill came on ' || received_date
    FROM bill_list JOIN deals USING (deal_id) CROSS JOIN rules
    WHERE recharge_invoice IS NULL AND copy_no = 1 AND status = 'FINISHED' AND julianday(today) - julianday(received_date) > recharge_target_days
    UNION ALL
    SELECT 'V7', deal_id, deal_id, vendor_billed - expense_cap, 'Costs of Rs ' || printf('%.1f', vendor_billed / 1e5) || ' lakh, cap is Rs ' || printf('%.1f', expense_cap / 1e5) || ' lakh'
    FROM deal_summary WHERE vendor_billed > expense_cap
    UNION ALL
    SELECT 'C1', receipt_id, deal_id, amount, payer || ' wrote "' || invoice_ref || '". ' || COALESCE('Looks like ' || likely_invoice, 'No likely invoice')
    FROM unmatched_money
    UNION ALL
    SELECT 'C2', invoice_id, deal_id, balance, CASE WHEN tds_claimed > tds_allowed THEN 'Client took TDS on the GST as well' ELSE 'Small gap, probably bank charges' END
    FROM receivables WHERE status = 'PAID SHORT'
    UNION ALL
    SELECT 'C3', invoice_id, deal_id, -balance, client_name || ' paid more than the invoice' FROM receivables WHERE status = 'PAID TOO MUCH'
    UNION ALL
    SELECT 'D1', dispute_id, deal_id, disputed_net, invoice_id || ' open for ' || CAST(julianday(today) - julianday(opened) AS INTEGER) || ' days. ' || reason
    FROM disputes JOIN invoices USING (invoice_id) CROSS JOIN rules WHERE closed IS NULL AND julianday(today) - julianday(opened) > dispute_target_days
)
SELECT f.code, r.issue, r.priority, f.item, f.deal_id, d.deal_name, f.amount, f.detail, r.owner, r.next_step
FROM found f JOIN issue_rules r USING (code) JOIN deals d USING (deal_id)
ORDER BY CASE r.priority WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END, f.amount DESC;
