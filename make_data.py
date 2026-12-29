"""Writes the made-up data into the data folder. Every client, vendor, person and amount is invented.

The normal records follow simple rules. The mistakes are added by mistakes.py,
so it is easy to see what the tracker is expected to find.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

from mistakes import after_payment, before_payment, renumber

OUT = Path(__file__).parent / "data"
TODAY = date(2026, 12, 28)
rng = random.Random(12)
LAKH, CRORE = 100_000, 10_000_000

SETTINGS = [
    ("today", "2026-12-28", "Report date"),
    ("home_state", "Maharashtra", "Where the made-up bank is registered"),
    ("gst_rate", 0.18, "GST on financial services"),
    ("tds_rate", 0.10, "Income-tax Act 2025, section 393(1): professional fees"),
    ("invoice_target_days", 10, "Own target: days from milestone to invoice"),
    ("invoice_limit_days", 45, "CGST Rules, rule 47: limit for a bank"),
    ("estimate_tolerance", 0.10, "Own choice: how far a bill may go over its estimate"),
    ("dispute_target_days", 15, "Own target: days to settle a dispute"),
    ("recharge_target_days", 30, "Own target: days to pass a vendor cost to the client"),
]
APPROVAL_RULES = [
    ("INVOICE", "DEAL TEAM", 0), ("INVOICE", "TAX", 0), ("INVOICE", "FINANCE HEAD", 1 * CRORE),
    ("BILL", "DEAL TEAM", 0), ("BILL", "FINANCE HEAD", 10 * LAKH),
]
ISSUE_RULES = [
    ("I1", "Fee differs from the engagement letter", "HIGH", "Billing", "Cancel with a credit note and issue the right amount"),
    ("I2", "Wrong tax", "HIGH", "Tax", "Correct the tax with a credit note and a new invoice"),
    ("I3", "Milestone invoiced twice", "HIGH", "Billing", "Cancel the second invoice with a credit note"),
    ("I4", "Issued without every approval", "HIGH", "Finance head", "Get the approval now and record why it was missed"),
    ("I5", "Prepared and approved by the same person", "HIGH", "Finance head", "Have a second person check it"),
    ("I6", "Milestone done, no invoice sent", "HIGH", "Billing", "Send the invoice, or get the draft approved"),
    ("I7", "Invoiced after the 45-day limit", "MEDIUM", "Tax", "Tell Tax, and find out why it was late"),
    ("I8", "Client not cleared by compliance", "HIGH", "Compliance", "Send nothing more until the client is cleared"),
    ("I9", "No billing contact", "LOW", "Deal team", "Ask the deal team for a name and an email"),
    ("V1", "Bill over the estimate", "MEDIUM", "Deal team", "Ask the vendor to explain before anyone approves it"),
    ("V2", "Vendor bill sent twice", "HIGH", "Billing", "Reject the second copy"),
    ("V3", "Vendor bill is late", "MEDIUM", "Billing", "Ask the vendor for the bill"),
    ("V4", "Paid without every approval", "HIGH", "Finance head", "Get the approval now and record why it was missed"),
    ("V5", "Vendor bill unpaid after its due date", "MEDIUM", "Payments", "Pay it, or tell the vendor why not"),
    ("V6", "Cost not passed to the client", "HIGH", "Billing", "Add it to an expense invoice"),
    ("V7", "Expenses over the client's cap", "HIGH", "Deal team", "Get the client's written yes, or credit the extra"),
    ("C1", "Money received with no matching invoice", "HIGH", "Payments", "Match it using the amount and the payer"),
    ("C2", "Paid short, reason not valid", "MEDIUM", "Billing", "Show the client the sum and ask for the rest"),
    ("C3", "Paid too much", "MEDIUM", "Payments", "Ask the client: refund, or set against the next invoice"),
    ("D1", "Dispute open too long", "HIGH", "Deal team", "Escalate to the banker with both sides' papers"),
]

# client, place, country, days allowed to pay
CLIENTS = [
    ("Vellanoor Agro Foods", "Kerala", "India", 30), ("Tamrakar Copper Works", "Maharashtra", "India", 30),
    ("Neelgiri Orbit Telecom", "Karnataka", "India", 30), ("Saanjhi Home Finance", "Delhi", "India", 15),
    ("Quillmark Paper Mills", "Gujarat", "India", 45), ("Ombrelle Skincare", "Maharashtra", "India", 30),
    ("Dhruvtara Logistics Parks", "Maharashtra", "India", 30), ("Hexaloom Textiles", "Tamil Nadu", "India", 45),
    ("Brightwell Harbour Capital", "", "Singapore", 30), ("Kestrel Fen Partners", "", "United Kingdom", 30),
    ("Mridang Audio Devices", "Karnataka", "India", 30), ("Pahadi Hydro Power", "Himachal Pradesh", "India", 30),
    ("Zaffran Hotels", "Rajasthan", "India", 30), ("Lotuspond Diagnostics", "Telangana", "India", 30),
    ("Coralline Marine Services", "Goa", "India", 30), ("Ironbark Tools", "Haryana", "India", 45),
    ("Suvarna Rekha Jewels", "Maharashtra", "India", 15), ("Northlight Rail Systems", "", "Germany", 30),
    ("Banyan Bridge Education", "Maharashtra", "India", 30), ("Tidewell Desalination", "Gujarat", "India", 30),
]
CONTACTS = ["Anvi Rao", "Kabir Sethi", "Leela Menon", "Farhan Qazi", "Ritu Bhatt", "Jonah Dsouza", "Meher Contractor", "Tejas Naik"]
BANKERS = {"M&A": ["Ishaan Vora", "Naina Kapadia"], "ECM": ["Rohit Salian", "Devika Pillai"], "DCM": ["Arnav Ghosh", "Zoya Merchant"]}
PREPARERS = ["Priya Nair", "Omkar Jadhav", "Sana Shaikh"]
TAX, FINANCE = "Manoj Iyer", "Sunita Kulkarni"

VENDORS = [
    ("V01", "Rukhmabai & Sen Advocates", "Law firm", 21, 30), ("V02", "Tallgrass Legal", "Law firm", 30, 30),
    ("V03", "Merrow Pike Solicitors", "Law firm", 21, 45), ("V04", "Inkwell Offer Printers", "Printer", 10, 30),
    ("V05", "Vaultleaf Data Rooms", "Data room", 7, 15), ("V06", "Milepost Roadshows", "Roadshow travel", 14, 30),
    ("V07", "Ledgerstone Diligence", "Accounting checks", 21, 30), ("V08", "Clearquill Trustees", "Debenture trustee", 14, 30),
]
# deal name, client number, product, what it is, expense cap in lakh, [(milestone, date done or due, fee in lakh)], finished?
DEALS = [
    ("Project Saffron", 1, "M&A", "Sale of the spice business", 60, [("Retainer", "2026-05-11", 25), ("Deal announced", "2026-07-20", 90), ("Deal closed", "2026-09-28", 360)], 1),
    ("Project Kiln", 2, "M&A", "Purchase of a smelter", 50, [("Retainer", "2026-06-02", 20), ("Deal announced", "2026-08-17", 75), ("Deal closed", "2026-11-09", 285)], 1),
    ("Project Antenna", 3, "ECM", "Share sale to large investors", 45, [("Issue closed", "2026-08-05", 420)], 1),
    ("Project Doorstep", 4, "DCM", "Five-year bond", 20, [("Bond allotted", "2026-07-14", 85)], 1),
    ("Project Pulp", 5, "ECM", "Rights issue", 35, [("Issue closed", "2026-09-10", 140)], 1),
    ("Project Dewdrop", 6, "ECM", "First listing of shares", 90, [("Offer papers filed", "2026-06-22", 60), ("Shares listed", "2026-10-15", 640)], 1),
    ("Project Gantry", 7, "DCM", "Ten-year bond", 25, [("Bond allotted", "2026-10-06", 130)], 1),
    ("Project Loom", 8, "M&A", "Merger with a yarn maker", 45, [("Retainer", "2026-07-06", 20), ("Deal announced", "2026-10-26", 80), ("Deal closed", "2027-02-26", 260)], 0),
    ("Project Lighthouse", 9, "M&A", "Purchase of an Indian lender's stake", 70, [("Retainer", "2026-06-15", 40), ("Deal announced", "2026-09-02", 150), ("Deal closed", "2026-11-24", 480)], 1),
    ("Project Fenwick", 10, "ECM", "Block sale of listed shares", 30, [("Trade settled", "2026-09-22", 210)], 1),
    ("Project Tabla", 11, "ECM", "First listing of shares", 80, [("Offer papers filed", "2026-08-24", 55), ("Shares listed", "2027-01-28", 560)], 0),
    ("Project Glacier", 12, "DCM", "Green bond", 30, [("Bond allotted", "2026-08-27", 175)], 1),
    ("Project Haveli", 13, "M&A", "Sale of three hotels", 40, [("Retainer", "2026-08-10", 18), ("Deal announced", "2026-10-19", 65), ("Deal closed", "2026-12-14", 230)], 1),
    ("Project Petri", 14, "ECM", "Share sale to large investors", 40, [("Issue closed", "2026-10-29", 265)], 1),
    ("Project Anchor", 15, "DCM", "Three-year bond", 18, [("Bond allotted", "2026-11-03", 70)], 1),
    ("Project Spanner", 16, "M&A", "Purchase of a rival", 40, [("Retainer", "2026-09-01", 15), ("Deal announced", "2026-12-07", 70), ("Deal closed", "2027-03-15", 240)], 0),
    ("Project Mangal", 17, "ECM", "Share sale to large investors", 40, [("Issue closed", "2026-11-12", 190)], 1),
    ("Project Bogie", 18, "M&A", "Joint venture in India", 55, [("Retainer", "2026-07-27", 35), ("Deal announced", "2026-11-16", 120), ("Deal closed", "2027-04-09", 400)], 0),
    ("Project Slate", 19, "DCM", "Seven-year bond", 22, [("Bond allotted", "2026-09-17", 95)], 1),
    ("Project Brine", 20, "DCM", "Infrastructure bond", 30, [("Bond allotted", "2026-12-10", 160)], 1),
    ("Project Doorstep II", 4, "DCM", "Second bond of the year", 20, [("Bond allotted", "2026-11-19", 90)], 1),
    ("Project Kiln Bond", 2, "DCM", "Bond to fund the smelter", 25, [("Bond allotted", "2026-12-02", 110)], 1),
    ("Project Gantry Rights", 7, "ECM", "Rights issue", 35, [("Issue closed", "2027-01-19", 150)], 0),
    ("Project Dewdrop Buy", 6, "M&A", "Purchase of a soap brand", 45, [("Retainer", "2026-12-01", 20), ("Deal announced", "2027-02-10", 60), ("Deal closed", "2027-05-20", 210)], 0),
]
WORK = {"M&A": [(["V01", "V02", "V03"], 18), (["V05"], 4), (["V07"], 9)],
        "ECM": [(["V01", "V02", "V03"], 14), (["V04"], 5), (["V06"], 7)],
        "DCM": [(["V01", "V02", "V03"], 6), (["V08"], 3)]}

d = date.fromisoformat
T = {}                                                            # table name -> list of rows (dicts)


def plus(day, n):
    """Adds days, and moves a weekend to Monday."""
    day += timedelta(days=n)
    return day + timedelta(days={5: 2, 6: 1}.get(day.weekday(), 0))


def tax_for(client, net):
    if client["country"] != "India":
        return "NONE", 0
    return ("CGST+SGST" if client["state"] == "Maharashtra" else "IGST"), round(net * 0.18)


def add_invoice(deal, client, kind, milestone, net, issued):
    n = len(T["invoices"]) + 1
    kind_tax, tax = tax_for(client, net)
    inv = dict(invoice_id=f"INV-{n:03}", deal_id=deal["deal_id"], kind=kind, milestone_id=milestone, net=net, tax_type=kind_tax, tax=tax,
               prepared_by=rng.choice(PREPARERS), issued_date=issued, due_date=issued + timedelta(days=client["days_to_pay"]))
    T["invoices"].append(inv)
    approve("INVOICE", inv["invoice_id"], net, deal["banker"], issued - timedelta(days=1))
    return inv


def approve(kind, item, net, banker, day):
    who = {"DEAL TEAM": banker, "TAX": TAX, "FINANCE HEAD": FINANCE}
    for k, role, least in APPROVAL_RULES:
        if k == kind and net >= least:
            T["approvals"].append(dict(item_type=kind, item_id=item, role=role, approver=who[role], approved_date=day))


def normal_records():
    for t in ["clients", "vendors", "deals", "milestones", "estimates", "invoices", "vendor_bills", "approvals", "receipts", "disputes"]:
        T[t] = []
    for i, (name, state, country, days) in enumerate(CLIENTS, 1):
        contact = CONTACTS[(i * 3) % len(CONTACTS)]
        T["clients"].append(dict(client_id=f"C{i:02}", client_name=name, state=state, country=country, days_to_pay=days, compliance="CLEARED",
                                 contact_name=contact, contact_email=f"{contact.split()[0].lower()}@{name.split()[0].lower()}.example"))
    T["vendors"] = [dict(zip(["vendor_id", "vendor_name", "vendor_type", "bill_within_days", "pay_within_days"], v)) for v in VENDORS]
    for i, (name, c, product, what, cap, steps, finished) in enumerate(DEALS, 1):
        deal = dict(deal_id=f"D{i:02}", deal_name=name, client_id=f"C{c:02}", product=product, description=what,
                    banker=BANKERS[product][i % 2], expense_cap=cap * LAKH, status="FINISHED" if finished else "OPEN")
        T["deals"].append(deal)
        for k, (step, day, fee) in enumerate(steps, 1):
            done = d(day) <= TODAY
            T["milestones"].append(dict(milestone_id=f"{deal['deal_id']}-M{k}", deal_id=deal["deal_id"], milestone=step, planned_date=d(day),
                                        done_date=d(day) if done else None, fee=fee * LAKH))
        last = d(steps[-1][1])
        for who, lakh in WORK[product]:
            estimate = round(lakh * LAKH * rng.uniform(0.8, 1.25), -4)
            done = plus(last, -rng.randint(3, 12))
            T["estimates"].append(dict(estimate_id=f"E{len(T['estimates']) + 1:03}", deal_id=deal["deal_id"], vendor_id=rng.choice(who),
                                       estimate=int(estimate), work_done=done if done <= TODAY else None))
    clients = {c["client_id"]: c for c in T["clients"]}
    deals = {x["deal_id"]: x for x in T["deals"]}
    vendors = {v["vendor_id"]: v for v in T["vendors"]}

    # vendor bills: arrive in time, close to the estimate, approved and paid
    for e in T["estimates"]:
        v = vendors[e["vendor_id"]]
        if not e["work_done"]:
            continue
        came = plus(e["work_done"], rng.randint(3, v["bill_within_days"] - 1))
        if came > TODAY:
            continue
        n = len(T["vendor_bills"]) + 1
        net = int(round(e["estimate"] * rng.uniform(0.9, 1.04), -2))
        due = came + timedelta(days=v["pay_within_days"])
        paid = plus(due, -rng.randint(3, 6))
        b = dict(bill_id=f"B{n:03}", estimate_id=e["estimate_id"], vendor_ref=f"{v['vendor_name'][:3].upper()}/{rng.randint(1000, 9999)}", received_date=came,
                 net=net, gst=round(net * 0.18), due_date=due, paid_date=paid if paid <= TODAY else None, recharge_invoice=None)
        T["vendor_bills"].append(b)
        approve("BILL", b["bill_id"], net, deals[e["deal_id"]]["banker"], plus(came, 2))

    # client invoices: one for each milestone done, then one for expenses when the deal is finished
    todo = [(plus(m["done_date"], rng.randint(2, 7)), m["deal_id"], m) for m in T["milestones"] if m["done_date"]]
    est_deal = {e["estimate_id"]: e["deal_id"] for e in T["estimates"]}
    for deal in T["deals"]:
        bills = [b for b in T["vendor_bills"] if est_deal[b["estimate_id"]] == deal["deal_id"]]
        waiting = [e for e in T["estimates"] if e["deal_id"] == deal["deal_id"] and not any(b["estimate_id"] == e["estimate_id"] for b in bills)]
        if deal["status"] == "FINISHED" and not waiting:
            todo.append((plus(max(b["received_date"] for b in bills), 6), deal["deal_id"], bills))
    for issued, deal_id, item in sorted(todo, key=lambda t: (t[0], t[1])):
        if issued > TODAY:
            continue
        deal = deals[deal_id]
        client = clients[deal["client_id"]]
        if isinstance(item, dict):
            add_invoice(deal, client, "FEE", item["milestone_id"], item["fee"], issued)
        else:
            inv = add_invoice(deal, client, "EXPENSES", None, sum(b["net"] for b in item), issued)
            for b in item:
                b["recharge_invoice"] = inv["invoice_id"]


def payments():
    """Indian clients hold back 10% of the fee as TDS. Overseas clients pay in full."""
    clients = {c["client_id"]: c for c in T["clients"]}
    deals = {x["deal_id"]: x for x in T["deals"]}
    for inv in T["invoices"]:
        if not inv["issued_date"] or inv["invoice_id"] == "SECOND":
            continue
        client = clients[deals[inv["deal_id"]]["client_id"]]
        day = plus(inv["due_date"], rng.randint(-6, 4))
        if day < TODAY:
            tds = round(inv["net"] * 0.10) if client["country"] == "India" else 0
            T["receipts"].append(dict(receipt_id="", received_date=day, payer=client["client_name"], invoice_ref=inv["invoice_id"],
                                      amount=inv["net"] + inv["tax"] - tds, tds_claimed=tds))


if __name__ == "__main__":
    normal_records()
    before_payment(T)
    payments()
    after_payment(T)
    renumber(T)
    for i, r in enumerate(T["receipts"], 1):
        r["receipt_id"] = f"R{i:03}"
    T["settings"] = [dict(name=a, value=b, note=c) for a, b, c in SETTINGS]
    T["approval_rules"] = [dict(item_type=a, role=b, min_net=c) for a, b, c in APPROVAL_RULES]
    T["issue_rules"] = [dict(zip(["code", "issue", "priority", "owner", "next_step"], r)) for r in ISSUE_RULES]
    OUT.mkdir(exist_ok=True)
    for name, rows in T.items():
        with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        print(f"{name:<16}{len(rows):>4} rows")
