"""Writes the Excel workbook.

Totals, tax, balances, days overdue and the dashboard are Excel formulas. The balance is worked out
twice, once in SQL and once in Excel, and the "Same as SQL" column compares the two.
"""
from datetime import date

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as col_name

BLUE = "#1F5FA8"
RUPEES = r'[>=10000000]##\,##\,##\,##0_);[>=100000]##\,##\,##0_);#,##0_)'          # 1,23,45,678 as written in India
STATUSES = [("CHASE", "Remind the client"), ("MATCH THE MONEY", "Already paid, but not matched to the invoice"),
            ("SETTLE THE DISPUTE", "Client disagrees, so settle that first"), ("FIX THE INVOICE", "Wrong amount, wrong tax or sent twice"),
            ("PAID SHORT", "Ask for the small part still missing"), ("NOT DUE YET", "Nothing to do yet")]
AGES = ["Not overdue", "1-30 days", "31-60 days", "Over 60 days"]


def nice_date(text):
    return date.fromisoformat(text).strftime("%d %b %Y").lstrip("0")


def lakh(n):
    return f"Rs {n / 1e5:,.2f} lakh"


def reminder(r):
    """The email for one overdue invoice. The tone gets firmer with age."""
    ask = {"1-30 days": "Could you tell us when we can expect the payment?",
           "31-60 days": "This is now more than a month late. Please send us a payment date this week.",
           "Over 60 days": "This is now more than two months late. Your banker will call you about it today."}[r["age_group"]]
    tds = f" after TDS of {lakh(r['tds_to_come'])}" if r["tds_to_come"] else ""
    return (f"Hello {r['contact_name'].split()[0]},\n\nInvoice {r['invoice_id']} for {r['deal_name']} was due on {nice_date(r['due_date'])} "
            f"and is {r['days_overdue']} day{'s' if r['days_overdue'] > 1 else ''} late. The amount to pay is {lakh(r['balance'] - r['tds_to_come'])}{tds}.\n\n{ask} "
            "If something on the invoice looks wrong, please tell us and we will look at it first.\n\nThank you,\nDeal billing team")


def write_report(con, path):
    wb = xlsxwriter.Workbook(str(path))
    wb.set_calc_mode("auto")

    def fmt(**k):
        return wb.add_format({"font_name": "Calibri", "font_size": 11, "valign": "top", **k})

    title, sub, section = fmt(bold=True, font_size=16), fmt(italic=True, font_color="#595959"), fmt(bold=True, font_size=12)
    head = fmt(bold=True, bottom=1, bg_color="#E7E6E6", text_wrap=True)
    head_right = fmt(bold=True, bottom=1, bg_color="#E7E6E6", text_wrap=True, align="right")
    wrap, rupees, plain = fmt(text_wrap=True), fmt(num_format=RUPEES), fmt(num_format="0", align="left")
    crore, pct = fmt(num_format="0.00"), fmt(num_format="0%", align="left")
    day, typed = fmt(num_format="dd mmm yyyy", align="left"), fmt(font_color="#0000FF", align="left")
    typed_day = fmt(font_color="#0000FF", align="left", num_format="dd mmm yyyy")
    big, big_crore = fmt(bold=True, font_size=20, align="left"), fmt(bold=True, font_size=20, align="left", num_format="0.00")
    pick = fmt(bold=True, font_size=14, bg_color="#FFF2CC", border=1, align="left")
    total_line = fmt(bold=True, top=1, num_format="0.00")
    looks = {"red": wb.add_format({"bg_color": "#F8CBAD", "font_color": "#7F1D1D"}), "amber": wb.add_format({"bg_color": "#FFE699", "font_color": "#5F4B00"}),
             "green": wb.add_format({"bg_color": "#E2EFDA", "font_color": "#274E13"})}
    colour = {"HIGH": "red", "MEDIUM": "amber", "CHASE": "red", "FIX THE INVOICE": "red", "MATCH THE MONEY": "amber", "SETTLE THE DISPUTE": "amber", "PAID SHORT": "amber",
              "PAID TOO MUCH": "amber", "PAID": "green", "LATE": "red", "OPEN": "amber", "MISSING": "red", "TOO LATE": "red", "DIFFERENT": "red", "SAME PERSON": "red",
              "OVER": "red", "SECOND COPY": "red", "NOT SENT": "red"}

    s = {n: wb.add_worksheet(n) for n in ["Dashboard", "Deal lookup", "Problems", "Invoices", "Reminders", "Vendor bills", "Milestones", "Approvals",
                                          "Receipts", "Disputes", "Deals", "Rules"]}
    for ws in s.values():
        ws.hide_gridlines(2)
        ws.set_landscape()
        ws.set_paper(9)
        ws.fit_to_pages(1, 0)
        ws.set_column(0, 25, 12, wrap)

    def q(sql):
        return con.execute(sql).fetchall()

    def put(ws, r, c, v, look=None):
        if isinstance(v, str) and len(v) == 10 and v[4] == v[7] == "-":
            ws.write_datetime(r, c, date.fromisoformat(v), look or day)
        else:
            ws.write(r, c, "" if v is None else v, look or (plain if isinstance(v, (int, float)) else wrap))

    def table(name, heading, note, columns, rows, colour_cols=()):
        """columns = (label, width, format). A cell given as (formula, value) is written as a formula."""
        ws = s[name]
        ws.write(0, 0, heading, title)
        ws.write(1, 0, note, sub)
        for c, (label, width, look) in enumerate(columns):
            ws.write(3, c, label, head_right if look is rupees else head)
            ws.set_column(c, c, width)
        for i, r in enumerate(rows):
            for c, v in enumerate(r):
                look = columns[c][2]
                if isinstance(v, tuple):
                    ws.write_formula(4 + i, c, v[0].replace("{r}", str(5 + i)), look or wrap, v[1])
                else:
                    put(ws, 4 + i, c, v, look if v is not None else None)
        last = 3 + len(rows)
        ws.autofilter(3, 0, last, len(columns) - 1)
        ws.freeze_panes(4, 1)
        ws.repeat_rows(3)
        for c in colour_cols:
            for word, look in colour.items():
                ws.conditional_format(4, c, last, c, {"type": "cell", "criteria": "==", "value": f'"{word}"', "format": looks[look]})
        return last + 1                                          # last row, counted the Excel way

    # ---------------------------------------------------------------- Rules
    ws = s["Rules"]
    ws.write(0, 0, "Rules and settings", title)
    ws.write(1, 0, "Blue values can be changed, and the Invoices, Vendor bills and Dashboard sheets follow. To change the SQL results too, edit data/settings.csv and run again.", sub)
    for c, (label, width) in enumerate([("Setting", 26), ("Value", 16), ("Note", 52), ("", 14), ("", 50)]):
        ws.set_column(c, c, width)
        if label:
            ws.write(3, c, label, head)
    where = {}
    for i, r in enumerate(q("SELECT * FROM settings")):
        ws.write(4 + i, 0, r["name"].replace("_", " ").capitalize().replace("Gst", "GST").replace("Tds", "TDS"), wrap)
        put(ws, 4 + i, 1, r["value"], typed_day if r["name"] == "today" else typed)
        ws.write(4 + i, 2, r["note"], wrap)
        where[r["name"]] = f"Rules!$B${5 + i}"
    row = 6 + len(where)
    ws.write(row - 1, 0, "Who must approve", section)
    for c, label in enumerate(["Paper", "For amounts from (Rs)", "Role"]):
        ws.write(row, c, label, head)
    for r in q("SELECT * FROM approval_rules"):
        row += 1
        ws.write(row, 0, "Client invoice" if r["item_type"] == "INVOICE" else "Vendor bill", wrap)
        ws.write(row, 1, r["min_net"], fmt(num_format=RUPEES, align="left"))
        ws.write(row, 2, r["role"].capitalize(), wrap)
    row += 3
    ws.write(row - 1, 0, "Checks", section)
    for c, label in enumerate(["Code", "Priority", "Problem", "Owner", "Next step"]):
        ws.write(row, c, label, head)
    for r in q("SELECT code, priority, issue, owner, next_step FROM issue_rules"):
        row += 1
        for c, v in enumerate(r):
            ws.write(row, c, v, wrap)

    # ---------------------------------------------------------------- plain lists used by the formulas
    n_rec = table("Receipts", "Money received", "One row per payment, with the invoice number the client wrote.",
                  [("Receipt", 10, None), ("Date", 13, None), ("Payer", 30, None), ("Client wrote", 14, None), ("Amount (Rs)", 15, rupees), ("TDS claimed (Rs)", 15, rupees),
                   ("Real invoice?", 12, None)],
                  [(*r, ('=IF(COUNTIF(Invoices!$A:$A,D{r})>0,"YES","NOT MATCHED")', "YES" if r["invoice_ref"].startswith("INV-") else "NOT MATCHED")) for r in
                   q("SELECT receipt_id, received_date, payer, invoice_ref, amount, tds_claimed FROM receipts")])
    n_dis = table("Disputes", "Disputes", "Amounts are before GST. A credit note lowers what the client owes.",
                  [("Dispute", 9, None), ("Invoice", 10, None), ("Client", 26, None), ("Deal", 20, None), ("Opened", 13, None), ("Closed", 13, None), ("Reason", 50, None),
                   ("Disputed (Rs)", 14, rupees), ("Outcome", 17, None), ("Credit note (Rs)", 14, rupees), ("GST on credit (Rs)", 14, rupees), ("Days open", 9, plain)],
                  [(*r, (f"=IF(F{{r}}=\"\",{where['today']},F{{r}})-E{{r}}", r2["days"])) for r, r2 in zip(
                      q("""SELECT dispute_id, invoice_id, client_name, deal_name, opened, closed, reason, disputed_net, outcome, credit_net, credit_tax
                           FROM disputes JOIN invoices USING (invoice_id) JOIN deals USING (deal_id) JOIN clients USING (client_id) ORDER BY dispute_id"""),
                      q("SELECT CAST(julianday(COALESCE(closed, today)) - julianday(opened) AS INTEGER) AS days FROM disputes, rules ORDER BY dispute_id"))], (8,))

    # ---------------------------------------------------------------- Invoices
    seen = {}

    def key(deal, column):
        """Project Kiln-1, Project Kiln-2 and so on, so the lookup sheet can find each row of a deal."""
        seen[deal, column] = seen.get((deal, column), 0) + 1
        return (f'={column}{{r}}&"-"&COUNTIF({column}$5:{column}{{r}},{column}{{r}})', f"{deal}-{seen[deal, column]}")

    rows = []
    for r in q("""SELECT x.*, d.deal_name, c.country, c.state FROM receivables x JOIN deals d USING (deal_id) JOIN clients c USING (client_id) ORDER BY invoice_id"""):
        total = r["total"]
        rows.append((
            r["invoice_id"], r["deal_name"], r["client_name"], "Fee" if r["kind"] == "FEE" else "Expenses", r["issued_date"], r["due_date"], f"{r['state']}, India" if r["state"] else r["country"], r["net"], r["tax_type"], r["tax"],
            (f'=IF(RIGHT(G{{r}},5)<>"India","NONE",IF(G{{r}}={where["home_state"]}&", India","CGST+SGST","IGST"))', r["right_tax_type"]),
            ("=H{r}+J{r}", total),
            (f"=SUMIFS(Receipts!$E$5:$E${n_rec},Receipts!$D$5:$D${n_rec},A{{r}})", r["received"]),
            (f'=IF(RIGHT(G{{r}},5)<>"India",0,MIN(SUMIFS(Receipts!$F$5:$F${n_rec},Receipts!$D$5:$D${n_rec},A{{r}}),'
             f'ROUND((H{{r}}-SUMIFS(Disputes!$J$5:$J${n_dis},Disputes!$B$5:$B${n_dis},A{{r}}))*{where["tds_rate"]},0)))', r["tds_allowed"]),
            (f"=SUMIFS(Disputes!$J$5:$J${n_dis},Disputes!$B$5:$B${n_dis},A{{r}})+SUMIFS(Disputes!$K$5:$K${n_dis},Disputes!$B$5:$B${n_dis},A{{r}})", r["credited"]),
            ("=L{r}-M{r}-N{r}-O{r}", r["balance"]),
            (f"=IF(P{{r}}<=0,0,MAX(0,{where['today']}-F{{r}}))", r["days_overdue"] if r["balance"] > 0 else 0),
            ('=IF(Q{r}=0,"Not overdue",IF(Q{r}<=30,"1-30 days",IF(Q{r}<=60,"31-60 days","Over 60 days")))', r["age_group"]),
            r["status"], ('=IF(P{r}=' + str(r["balance"]) + ',"YES","NO")', "YES"), key(r["deal_name"], "B")))
    n_inv = table("Invoices", "Client invoices", "Every issued invoice. Balance = total - money received - TDS - credit notes. Drafts are on the Milestones sheet.",
                  [("Invoice", 10, None), ("Deal", 21, None), ("Client", 28, None), ("For", 10, None), ("Issued", 13, None), ("Due", 13, None), ("Client is in", 20, None),
                   ("Amount (Rs)", 14, rupees), ("GST type", 12, None), ("GST (Rs)", 13, rupees), ("GST type should be", 12, None), ("Total (Rs)", 14, rupees), ("Received (Rs)", 14, rupees),
                   ("TDS (Rs)", 13, rupees), ("Credit notes (Rs)", 12, rupees), ("Balance (Rs)", 14, rupees), ("Days overdue", 9, plain),
                   ("Age", 12, None), ("What to do", 20, None), ("Same as SQL", 9, None), ("Key for lookup", 20, None)], rows, (18,))
    s["Invoices"].conditional_format(4, 15, n_inv - 1, 15, {"type": "cell", "criteria": "<", "value": 0, "format": wb.add_format({"font_color": "#C00000", "num_format": r"-##\,##\,##0_)"})})
    s["Invoices"].conditional_format(4, 10, n_inv - 1, 10, {"type": "formula", "criteria": "=$K5<>$I5", "format": looks["red"]})

    # ---------------------------------------------------------------- Vendor bills
    rows = []
    for r in q("""SELECT e.*, d.deal_name, 1 AS copy_no, x.gst, x.due_date, x.paid_date, x.recharge_invoice FROM estimate_check e JOIN deals d USING (deal_id)
                  LEFT JOIN bill_list x ON x.bill_id = e.bill_id
                  UNION ALL
                  SELECT estimate_id, b.deal_id, vendor_id, estimate, work_done, vendor_name, vendor_type, 0, NULL, bill_id, received_date, net, NULL, 'SECOND COPY', d.deal_name,
                         copy_no, gst, due_date, paid_date, recharge_invoice FROM bill_list b JOIN deals d USING (deal_id) WHERE copy_no > 1
                  ORDER BY 2, 1"""):
        over = r["over_estimate"]
        limit = con.execute("SELECT estimate_tolerance FROM rules").fetchone()[0]
        rows.append((r["estimate_id"], r["deal_name"], r["vendor_name"], r["vendor_type"], r["estimate"], r["work_done"], r["bill_expected"], r["bill_id"], r["received_date"], r["billed"],
                     ('=IF(OR(J{r}="",N{r}="SECOND COPY"),"",J{r}/E{r}-1)', "" if over is None else over),
                     (f'=IF(K{{r}}="","",IF(K{{r}}>{where["estimate_tolerance"]},"OVER","OK"))', "" if over is None else "OVER" if over > limit else "OK"),
                     ('=IF(OR(G{r}="",I{r}=""),"",IF(I{r}<=G{r},"YES","NO"))', "" if not r["bill_expected"] or not r["received_date"] else "YES" if r["received_date"] <= r["bill_expected"] else "NO"),
                     r["bill_status"], r["gst"], r["due_date"], r["paid_date"], r["recharge_invoice"]))
    table("Vendor bills", "Vendor estimates and bills", "One row per estimate, plus one for a bill that came twice. Amounts are before GST.",
          [("Estimate", 9, None), ("Deal", 21, None), ("Vendor", 27, None), ("Type", 18, None), ("Estimate (Rs)", 13, rupees), ("Work done", 13, None), ("Bill expected by", 13, None),
           ("Bill", 8, None), ("Received", 13, None), ("Billed (Rs)", 13, rupees), ("Over estimate", 10, pct), ("Within limit?", 9, None), ("On time?", 9, None), ("Status", 17, None),
           ("GST (Rs)", 12, rupees), ("Pay by", 13, None), ("Paid", 13, None), ("Charged to client on", 12, None)], rows, (11, 13))

    # ---------------------------------------------------------------- other lists
    table("Milestones", "Milestones", "Each fee is agreed in the engagement letter and becomes due when its milestone is done.",
          [("Milestone", 11, None), ("Deal", 21, None), ("Type", 7, None), ("What", 20, None), ("Banker", 17, None), ("Planned", 13, None), ("Done", 13, None), ("Fee (Rs)", 14, rupees),
           ("Invoice", 10, None), ("Issued", 13, None), ("Days to invoice", 9, plain), ("Status", 14, None)],
          q("""SELECT m.milestone_id, d.deal_name, d.product, m.milestone, d.banker, m.planned_date, m.done_date, m.fee, i.invoice_id, i.issued_date,
                      CAST(julianday(COALESCE(i.issued_date, r.today)) - julianday(m.done_date) AS INTEGER),
                      CASE WHEN m.done_date IS NULL THEN 'STILL TO COME' WHEN i.issued_date IS NULL THEN 'NOT SENT' ELSE 'INVOICED' END
               FROM milestones m JOIN deals d USING (deal_id) CROSS JOIN rules r LEFT JOIN invoice_check i ON i.milestone_id = m.milestone_id AND i.copy_no = 1 ORDER BY 1"""), (11,))
    table("Approvals", "Approvals", "Every approval that is needed, for client invoices and vendor bills. Used = the day the invoice went out or the bill was paid.",
          [("Paper", 10, None), ("Number", 10, None), ("Deal", 21, None), ("Amount (Rs)", 14, rupees), ("Role", 15, None), ("Prepared by", 17, None), ("Approved by", 17, None),
           ("Approved", 13, None), ("Used", 13, None), ("Result", 14, None)],
          q("""SELECT item_type, item_id, deal_name, net, role, prepared_by, approver, approved_date, used_date,
                      CASE WHEN approved_date IS NULL THEN CASE WHEN used_date IS NULL THEN 'WAITING' ELSE 'MISSING' END WHEN approved_date > used_date THEN 'TOO LATE'
                           WHEN approver = prepared_by THEN 'SAME PERSON' ELSE 'OK' END
               FROM approvals_needed JOIN deals USING (deal_id) ORDER BY item_type DESC, item_id, role"""), (9,))
    n_prob = table("Problems", "Problems to fix", "Most urgent first, then by amount. Amounts can overlap, so do not add them up.",
                   [("Priority", 10, None), ("Code", 7, None), ("Problem", 34, None), ("Item", 10, None), ("Deal", 21, None), ("Amount (Rs)", 14, rupees), ("Detail", 58, None),
                    ("Owner", 14, None), ("Next step", 48, None), ("Key for lookup", 20, None)],
                   [(*r, key(r["deal_name"], "E")) for r in q("SELECT priority, code, issue, item, deal_name, amount, detail, owner, next_step FROM problems")], (0,))
    chase = q("""SELECT x.*, d.deal_name, c.contact_name, c.contact_email FROM receivables x JOIN deals d USING (deal_id) JOIN clients c USING (client_id)
                 WHERE x.status = 'CHASE' ORDER BY days_overdue DESC""")
    table("Reminders", "Payment reminders to send", "Only for overdue invoices with nothing wrong on our side. Disputed, wrong and already paid invoices are left out.",
          [("Invoice", 10, None), ("Client", 28, None), ("To", 26, None), ("Days overdue", 9, plain), ("Balance (Rs)", 14, rupees), ("Cash to expect (Rs)", 14, rupees), ("Email", 90, None)],
          [(r["invoice_id"], r["client_name"], r["contact_email"], r["days_overdue"], r["balance"], r["balance"] - r["tds_to_come"], reminder(r)) for r in chase])

    # ---------------------------------------------------------------- Deals and the lookup
    deals = q("SELECT * FROM deal_summary")
    n_deal = table("Deals", "All deals", "Invoiced, received and unpaid include GST. The other amounts do not.",
                   [("Deal", 22, None), ("Client", 28, None), ("Type", 7, None), ("Status", 10, None), ("Banker", 17, None), ("Fees agreed (Rs)", 14, rupees), ("Fees earned so far (Rs)", 14, rupees),
                    ("Invoiced (Rs)", 14, rupees), ("Received (Rs)", 14, rupees), ("Unpaid (Rs)", 14, rupees), ("Vendor estimates (Rs)", 14, rupees), ("Vendor bills (Rs)", 14, rupees),
                    ("Expense cap (Rs)", 14, rupees), ("Problems", 9, plain)],
                   [(r["deal_name"], r["client_name"], r["product"], r["status"].capitalize(), r["banker"], r["fees_agreed"], r["fees_earned"],
                     (f"=SUMIFS(Invoices!$L$5:$L${n_inv},Invoices!$B$5:$B${n_inv},A{{r}})", r["invoiced"]), (f"=SUMIFS(Invoices!$M$5:$M${n_inv},Invoices!$B$5:$B${n_inv},A{{r}})", r["received"]),
                     (f'=SUMIFS(Invoices!$P$5:$P${n_inv},Invoices!$B$5:$B${n_inv},A{{r}},Invoices!$P$5:$P${n_inv},">0")', r["unpaid"]), r["vendor_estimate"], r["vendor_billed"], r["expense_cap"],
                     (f"=COUNTIF(Problems!$E$5:$E${n_prob},A{{r}})", con.execute("SELECT COUNT(*) FROM problems WHERE deal_id = ?", (r["deal_id"],)).fetchone()[0])) for r in deals])
    ws = s["Deal lookup"]
    ws.set_column(0, 0, 26)
    ws.set_column(1, 1, 32)
    ws.set_column(2, 6, 16)
    ws.write(0, 0, "Deal lookup", title)
    ws.write(1, 0, "Choose a deal in the yellow cell.", sub)
    first = next(r for r in deals if r["deal_name"] == "Project Kiln")
    ws.write(3, 0, "Deal", section)
    ws.write(3, 1, first["deal_name"], pick)
    ws.data_validation(3, 1, 3, 1, {"validate": "list", "source": f"=Deals!$A$5:$A${n_deal}"})
    keys = ["client_name", "product", "status", "banker", "fees_agreed", "fees_earned", "invoiced", "received", "unpaid", "vendor_estimate", "vendor_billed", "expense_cap"]
    labels = ["Client", "Type", "Status", "Banker", "Fees agreed (Rs)", "Fees earned so far (Rs)", "Invoiced with GST (Rs)", "Received (Rs)", "Unpaid (Rs)", "Vendor estimates (Rs)", "Vendor bills (Rs)", "Expense cap (Rs)"]
    left = fmt(num_format=RUPEES, align="left")
    for i, (label, key) in enumerate(zip(labels, keys)):
        ws.write(5 + i, 0, label, wrap)
        c = col_name(i + 1)
        v = first[key].capitalize() if key == "status" else first[key]
        ws.write_formula(5 + i, 1, f"=INDEX(Deals!${c}$5:${c}${n_deal},MATCH($B$4,Deals!$A$5:$A${n_deal},0))", left, v)

    def lines(top, heading, sheet, last, key_col, picks, sql):
        """Lists the rows of another sheet that belong to the chosen deal (up to six)."""
        ws.write(top, 0, heading, section)
        for c, (label, _, _) in enumerate(picks):
            ws.write(top + 1, c, label, head)
        got = q(sql)
        for i in range(6):
            for c, (_, src, look) in enumerate(picks):
                find = f'MATCH($B$4&"-{i + 1}",{sheet}!${key_col}$5:${key_col}${last},0)'
                ws.write_formula(top + 2 + i, c, f'=IFERROR(INDEX({sheet}!${src}$5:${src}${last},{find}),"")', look, got[i][c] if i < len(got) else "")

    lines(19, "Invoices", "Invoices", n_inv, "U", [("Invoice", "A", wrap), ("What to do", "S", wrap), ("Due", "F", day), ("Total (Rs)", "L", left), ("Balance (Rs)", "P", left), ("Days overdue", "Q", plain)],
          "SELECT invoice_id, status, julianday(due_date) - 2415018.5, total, balance, CASE WHEN balance > 0 THEN days_overdue ELSE 0 END FROM receivables WHERE deal_id = 'D02' ORDER BY 1")
    lines(29, "Problems", "Problems", n_prob, "J", [("Item", "D", wrap), ("Problem", "C", wrap), ("Priority", "A", wrap), ("Amount (Rs)", "F", left), ("Owner", "H", wrap)],
          "SELECT item, issue, priority, amount, owner FROM problems WHERE deal_id = 'D02'")

    # ---------------------------------------------------------------- Dashboard
    ws = s["Dashboard"]
    ws.set_column(0, 0, 24)
    ws.set_column(1, 1, 44)
    ws.set_column(2, 3, 13)
    ws.set_column(4, 4, 3)
    ws.set_column(5, 5, 40)
    ws.set_column(6, 7, 11)
    ws.write(0, 0, "Deal billing dashboard", title)
    ws.write_formula(1, 0, f'="Made-up data. As of "&TEXT({where["today"]},"d mmm yyyy")&". Money is in Rs crore, GST included."', sub, "Made-up data. As of 28 Dec 2026. Money is in Rs crore, GST included.")
    bal, ages, status = f"Invoices!$P$5:$P${n_inv}", f"Invoices!$R$5:$R${n_inv}", f"Invoices!$S$5:$S${n_inv}"
    one = lambda sql: con.execute(sql).fetchone()[0] or 0
    unpaid, overdue = one("SELECT SUM(balance) FROM receivables WHERE balance > 0"), one("SELECT SUM(balance) FROM receivables WHERE balance > 0 AND days_overdue > 0")
    tiles = [("Unpaid", f'=SUMIFS({bal},{bal},">0")/10^7', unpaid / 1e7), ("Overdue", f'=(SUMIFS({bal},{bal},">0")-SUMIFS({bal},{bal},">0",{ages},"Not overdue"))/10^7', overdue / 1e7),
             ("Problems to fix", f"=COUNTA(Problems!$A$5:$A${n_prob})", one("SELECT COUNT(*) FROM problems")), ("Balances same as SQL", f'=COUNTIF(Invoices!$T$5:$T${n_inv},"YES")&" of "&ROWS(Invoices!$T$5:$T${n_inv})', f"{n_inv - 4} of {n_inv - 4}")]
    for c, (label, formula, value) in zip([0, 1, 5, 6], tiles):
        ws.write(3, c, label, sub)
        ws.write_formula(4, c, formula, big_crore if c < 2 else big, value)
    ws.write(6, 0, "What to do about the unpaid money", section)
    for c, label in enumerate(["What to do", "Why", "Unpaid", "Overdue"]):
        ws.write(7, c, label, head_right if c > 1 else head)
    for i, (name, why) in enumerate(STATUSES):
        r = 8 + i
        ws.write(r, 0, name.capitalize(), wrap)
        ws.write(r, 1, why, wrap)
        ws.write_formula(r, 2, f'=SUMIFS({bal},{status},A{r + 1})/10^7', crore, one(f"SELECT SUM(balance) FROM receivables WHERE status = '{name}'") / 1e7)
        ws.write_formula(r, 3, f'=C{r + 1}-SUMIFS({bal},{status},A{r + 1},{ages},"Not overdue")/10^7', crore, one(f"SELECT SUM(balance) FROM receivables WHERE status = '{name}' AND days_overdue > 0") / 1e7)
    end = 8 + len(STATUSES)
    ws.write(end, 0, "Total", fmt(bold=True, top=1))
    ws.write(end, 1, "", fmt(top=1))
    ws.write_formula(end, 2, f"=SUM(C9:C{end})", total_line, unpaid / 1e7)
    ws.write_formula(end, 3, f"=SUM(D9:D{end})", total_line, overdue / 1e7)
    ws.write(6, 5, "Problems by type", section)
    for c, label in enumerate(["Problem", "Priority", "Count"]):
        ws.write(7, 5 + c, label, head)
    kinds = q("SELECT issue, priority, COUNT(*) AS n FROM problems GROUP BY code ORDER BY CASE priority WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END, code")
    for i, r in enumerate(kinds):
        ws.write(8 + i, 5, r["issue"], wrap)
        ws.write(8 + i, 6, r["priority"].capitalize(), wrap)
        ws.write_formula(8 + i, 7, f"=COUNTIF(Problems!$C$5:$C${n_prob},F{9 + i})", plain, r["n"])
    top = end + 2
    ws.write(top, 0, "How late the unpaid money is", section)
    ws.write(top + 1, 0, "Age", head)
    ws.write(top + 1, 1, "", head)
    ws.write(top + 1, 2, "Unpaid", head_right)
    for i, a in enumerate(AGES):
        ws.write(top + 2 + i, 0, a, wrap)
        ws.write_formula(top + 2 + i, 2, f'=SUMIFS({bal},{ages},A{top + 3 + i},{bal},">0")/10^7', crore, one(f"SELECT SUM(balance) FROM receivables WHERE balance > 0 AND age_group = '{a}'") / 1e7)
    chart = wb.add_chart({"type": "bar"})
    chart.add_series({"name": "Unpaid, Rs crore", "categories": ["Dashboard", 8, 0, end - 1, 0], "values": ["Dashboard", 8, 2, end - 1, 2], "fill": {"color": BLUE}, "gap": 50,
                      "data_labels": {"value": True, "num_format": "0.00"}})
    chart.set_title({"name": "Unpaid money by what to do, Rs crore", "name_font": {"size": 12}})
    chart.set_legend({"none": True})
    chart.set_x_axis({"visible": False, "major_gridlines": {"visible": False}})
    chart.set_y_axis({"reverse": True, "line": {"none": True}})
    chart.set_size({"width": 660, "height": 230})
    ws.insert_chart(top + 7, 0, chart, {"y_offset": 8})
    ws.activate()
    wb.close()
