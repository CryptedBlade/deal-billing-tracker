"""Checks the tracker. Run it after any change: python check_tracker.py"""
import csv
import shutil
import sqlite3
import tempfile
from datetime import date
from pathlib import Path

from excel_report import reminder
from run_tracker import HERE, TABLES, build

done, failed = 0, []


def check(name, ok):
    global done
    done += 1
    if not ok:
        failed.append(name)
        print("FAILED:", name)


def read(table, folder=HERE / "data"):
    with open(Path(folder) / f"{table}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def with_change(table, change):
    """Builds the tracker again from a copy of the data with one table changed, and returns its problems."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(HERE / "data", tmp, dirs_exist_ok=True)
        rows = read(table)
        header = list(rows[0])
        change(rows)
        with open(Path(tmp) / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, header)
            w.writeheader()
            w.writerows(rows)
        con = build(":memory:", tmp)
        return {(r["code"], r["item"]) for r in con.execute("SELECT * FROM problems")}, con


def row(rows, **match):
    return next(r for r in rows if all(r[k] == v for k, v in match.items()))


con = build(":memory:")
one = lambda sql: con.execute(sql).fetchone()[0]

# --- everything loaded
for t in TABLES:
    check(f"{t}: every row loaded", one(f"SELECT COUNT(*) FROM {t}") == len(read(t)))
check("no invoice or bill is lost between the tables", one("SELECT COUNT(*) FROM invoice_check") == len(read("invoices")) and one("SELECT COUNT(*) FROM bill_list") == len(read("vendor_bills")))
check("invoice numbers follow the dates", [r["issued_date"] for r in read("invoices") if r["issued_date"]] == sorted(r["issued_date"] for r in read("invoices") if r["issued_date"]))

# --- the 28 planted problems are found, and nothing else
PLANTED = {("I1", "INV-045"), ("I2", "INV-043"), ("I2", "INV-044"), ("I3", "INV-051"), ("I4", "INV-036"), ("I4", "INV-038"), ("I5", "INV-033"), ("I6", "D20-M1"), ("I6", "D08-M2"),
           ("I7", "INV-027"), ("I8", "C18"), ("I9", "C16"), ("V1", "B004"), ("V1", "B044"), ("V2", "B046"), ("V3", "E042"), ("V3", "E053"), ("V4", "B036"), ("V5", "B034"),
           ("V6", "B027"), ("V7", "D13"), ("C1", "R027"), ("C1", "R031"), ("C2", "INV-021"), ("C2", "INV-037"), ("C3", "INV-012"), ("D1", "DP3"), ("D1", "DP4")}
found = {(r["code"], r["item"]) for r in con.execute("SELECT * FROM problems")}
check("every planted problem is found", PLANTED <= found)
check("nothing else is reported", found <= PLANTED)
check("no problem is listed twice", one("SELECT COUNT(*) FROM problems") == len(found))
check("every check has a planted example", {c for c, _ in PLANTED} == {r["code"] for r in read("issue_rules")})

# --- balances worked out again in plain Python, straight from the CSV files
clients = {c["client_id"]: c for c in read("clients")}
deals = {d["deal_id"]: d for d in read("deals")}
balances, today = {}, date(2026, 12, 28)
for i in read("invoices"):
    if not i["issued_date"]:
        continue
    home = clients[deals[i["deal_id"]]["client_id"]]["country"] == "India"
    credit = [d for d in read("disputes") if d["invoice_id"] == i["invoice_id"]]
    net_left = int(i["net"]) - sum(int(d["credit_net"]) for d in credit)
    got = [r for r in read("receipts") if r["invoice_ref"] == i["invoice_id"]]
    tds = min(sum(int(r["tds_claimed"]) for r in got), round(net_left * 0.1)) if home else 0
    balances[i["invoice_id"]] = int(i["net"]) + int(i["tax"]) - sum(int(r["amount"]) for r in got) - tds - sum(int(d["credit_net"]) + int(d["credit_tax"]) for d in credit)
sql_bal = {r["invoice_id"]: r for r in con.execute("SELECT * FROM receivables")}
check("balances match a second calculation in Python", balances == {k: r["balance"] for k, r in sql_bal.items()})
check("days overdue match", all(r["days_overdue"] == max(0, (today - date.fromisoformat(r["due_date"])).days) for r in sql_bal.values()))
check("invoiced = received + TDS + credit notes + balances",
      one("SELECT SUM(total) FROM receivables") == one("SELECT SUM(received + tds_allowed + credited + balance) FROM receivables"))
check("every rupee received is on an invoice or in the unmatched list",
      one("SELECT SUM(amount) FROM receipts") == one("SELECT SUM(received) FROM receivables") + one("SELECT SUM(amount) FROM unmatched_money"))
check("deal totals add up to the invoice totals", one("SELECT SUM(unpaid) FROM deal_summary") == one("SELECT SUM(balance) FROM receivables WHERE balance > 0"))
check("the status groups cover every unpaid invoice", one("SELECT COUNT(*) FROM receivables WHERE balance > 0 AND status IN ('PAID', 'PAID TOO MUCH')") == 0)
check("both unmatched payments point to one invoice", [r["likely_invoice"] for r in con.execute("SELECT * FROM unmatched_money ORDER BY receipt_id")] == ["INV-029", "INV-036"])

# --- reminders go only to the right invoices
chase = con.execute("""SELECT x.*, deal_name, contact_name, contact_email FROM receivables x JOIN deals USING (deal_id) JOIN clients c ON c.client_id = x.client_id WHERE x.status = 'CHASE'""").fetchall()
names = {r["invoice_id"] for r in chase}
bad = {i for c, i in PLANTED if c in ("I1", "I2", "I3")} | {r["invoice_id"] for r in read("disputes") if not r["closed"]} | {"INV-029", "INV-036"}
check("no reminder for a wrong, disputed or already paid invoice", names and not names & bad)
check("every reminder is overdue and has an address", all(r["days_overdue"] > 0 and r["contact_email"] for r in chase))
check("a reminder asks for the cash without TDS", all(f"{(r['balance'] - r['tds_to_come']) / 1e5:,.2f} lakh" in reminder(r) for r in chase))

# --- fixing or breaking one thing changes only that thing
fixed, _ = with_change("invoices", lambda x: row(x, invoice_id="INV-045").update(net="11000000", tax="1980000"))
check("right fee clears I1", PLANTED - fixed == {("I1", "INV-045")} and not fixed - PLANTED)
fixed, _ = with_change("clients", lambda x: row(x, client_id="C18").update(compliance="CLEARED"))
check("clearing the client clears I8", PLANTED - fixed == {("I8", "C18")})
fixed, c2 = with_change("receipts", lambda x: row(x, invoice_ref="PO-7741").update(invoice_ref="INV-036"))
check("matching the money clears C1 and pays the invoice", PLANTED - fixed == {("C1", "R031")} and c2.execute("SELECT status FROM receivables WHERE invoice_id = 'INV-036'").fetchone()[0] == "PAID")
fixed, c2 = with_change("disputes", lambda x: row(x, dispute_id="DP3").update(closed="2026-12-24", outcome="CREDIT GIVEN", credit_net="6400000", credit_tax="1152000"))
check("a credit note settles the listing fee dispute", PLANTED - fixed == {("D1", "DP3")} and c2.execute("SELECT balance FROM receivables WHERE invoice_id = 'INV-028'").fetchone()[0] == 0)
broken, _ = with_change("settings", lambda x: row(x, name="estimate_tolerance").update(value="0.30"))
check("a looser estimate limit hides both V1 problems", PLANTED - broken == {("V1", "B004"), ("V1", "B044")})
broken, _ = with_change("vendor_bills", lambda x: row(x, bill_id="B001").update(net="2100000"))
check("a bigger bill is caught", ("V1", "B001") in broken)
broken, _ = with_change("approvals", lambda x: x.remove(row(x, item_id="INV-001", role="TAX")))
check("a removed approval is caught", broken - PLANTED == {("I4", "INV-001")})

# --- limits are tested right at the edge
for days, late in [(45, False), (46, True)]:
    issued = date.fromordinal(date(2026, 8, 27).toordinal() + days).isoformat()
    got, _ = with_change("invoices", lambda x: row(x, invoice_id="INV-027").update(issued_date=issued))
    check(f"invoice sent after {days} days: late = {late}", (("I7", "INV-027") in got) == late)
try:
    with_change("invoices", lambda x: row(x, invoice_id="INV-001").update(deal_id="D99"))
    check("an invoice for an unknown deal is refused", False)
except sqlite3.IntegrityError:
    check("an invoice for an unknown deal is refused", True)

# --- the README numbers, so they cannot go out of date unnoticed
money = {r[0]: r[1] for r in con.execute("SELECT status, SUM(balance) FROM receivables GROUP BY status")}
text = (HERE / "README.md").read_text(encoding="utf-8") if (HERE / "README.md").exists() else ""
overdue = one("SELECT SUM(balance) FROM receivables WHERE balance > 0 AND days_overdue > 0")
for label, value in [("overdue", overdue), ("to chase", money["CHASE"]), ("already paid", money["MATCH THE MONEY"]), ("in dispute", money["SETTLE THE DISPUTE"]),
                     ("unpaid", one("SELECT SUM(balance) FROM receivables WHERE balance > 0"))]:
    check(f"README has the {label} figure", f"Rs {value / 1e7:.2f} crore" in text)

print(f"{done - len(failed)} of {done} checks pass.")
raise SystemExit(1 if failed else 0)
