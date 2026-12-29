CREATE TABLE settings (name TEXT PRIMARY KEY, value, note TEXT);
CREATE TABLE approval_rules (item_type TEXT, role TEXT, min_net INTEGER);
CREATE TABLE issue_rules (code TEXT PRIMARY KEY, issue TEXT, priority TEXT, owner TEXT, next_step TEXT);

CREATE TABLE clients (
    client_id TEXT PRIMARY KEY, client_name TEXT NOT NULL, state TEXT, country TEXT NOT NULL, days_to_pay INTEGER NOT NULL,
    compliance TEXT CHECK (compliance IN ('CLEARED', 'PENDING')), contact_name TEXT, contact_email TEXT);

CREATE TABLE vendors (
    vendor_id TEXT PRIMARY KEY, vendor_name TEXT NOT NULL, vendor_type TEXT, bill_within_days INTEGER, pay_within_days INTEGER);

CREATE TABLE deals (
    deal_id TEXT PRIMARY KEY, deal_name TEXT NOT NULL, client_id TEXT NOT NULL REFERENCES clients, product TEXT CHECK (product IN ('M&A', 'ECM', 'DCM')),
    description TEXT, banker TEXT, expense_cap INTEGER, status TEXT CHECK (status IN ('OPEN', 'FINISHED')));

CREATE TABLE milestones (
    milestone_id TEXT PRIMARY KEY, deal_id TEXT NOT NULL REFERENCES deals, milestone TEXT, planned_date TEXT, done_date TEXT,
    fee INTEGER CHECK (fee > 0));

CREATE TABLE estimates (
    estimate_id TEXT PRIMARY KEY, deal_id TEXT NOT NULL REFERENCES deals, vendor_id TEXT NOT NULL REFERENCES vendors,
    estimate INTEGER CHECK (estimate > 0), work_done TEXT);

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY, deal_id TEXT NOT NULL REFERENCES deals, kind TEXT CHECK (kind IN ('FEE', 'EXPENSES')),
    milestone_id TEXT REFERENCES milestones, net INTEGER CHECK (net > 0), tax_type TEXT CHECK (tax_type IN ('CGST+SGST', 'IGST', 'NONE')),
    tax INTEGER, prepared_by TEXT, issued_date TEXT, due_date TEXT);

CREATE TABLE vendor_bills (
    bill_id TEXT PRIMARY KEY, estimate_id TEXT NOT NULL REFERENCES estimates, vendor_ref TEXT, received_date TEXT, net INTEGER CHECK (net > 0),
    gst INTEGER, due_date TEXT, paid_date TEXT, recharge_invoice TEXT REFERENCES invoices);

CREATE TABLE approvals (item_type TEXT, item_id TEXT, role TEXT, approver TEXT, approved_date TEXT);

CREATE TABLE receipts (
    receipt_id TEXT PRIMARY KEY, received_date TEXT, payer TEXT, invoice_ref TEXT, amount INTEGER CHECK (amount > 0), tds_claimed INTEGER);

CREATE TABLE disputes (
    dispute_id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL REFERENCES invoices, opened TEXT, reason TEXT, disputed_net INTEGER,
    closed TEXT, outcome TEXT, credit_net INTEGER, credit_tax INTEGER);

-- one row with every setting as a column, so the other files can read them easily
CREATE VIEW rules AS SELECT
    MAX(CASE name WHEN 'today' THEN value END) AS today,
    MAX(CASE name WHEN 'home_state' THEN value END) AS home_state,
    MAX(CASE name WHEN 'gst_rate' THEN value END) AS gst_rate,
    MAX(CASE name WHEN 'tds_rate' THEN value END) AS tds_rate,
    MAX(CASE name WHEN 'invoice_target_days' THEN value END) AS invoice_target_days,
    MAX(CASE name WHEN 'invoice_limit_days' THEN value END) AS invoice_limit_days,
    MAX(CASE name WHEN 'estimate_tolerance' THEN value END) AS estimate_tolerance,
    MAX(CASE name WHEN 'dispute_target_days' THEN value END) AS dispute_target_days,
    MAX(CASE name WHEN 'recharge_target_days' THEN value END) AS recharge_target_days
FROM settings;
