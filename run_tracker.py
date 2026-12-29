"""Loads the CSV files into SQLite, runs the SQL files in order and writes the Excel workbook."""
import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
TABLES = ["settings", "approval_rules", "issue_rules", "clients", "vendors", "deals", "milestones", "estimates", "invoices",
          "vendor_bills", "approvals", "receipts", "disputes"]


def number(v):
    try:
        return float(v) if "." in v else int(v)
    except ValueError:
        return v


def build(db_path, data_dir=HERE / "data"):
    if str(db_path) != ":memory:":
        Path(db_path).unlink(missing_ok=True)
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")                     # stops an invoice for a deal that does not exist
    sql_files = sorted((HERE / "sql").glob("*.sql"))
    con.executescript(sql_files[0].read_text(encoding="utf-8"))
    for table in TABLES:
        with open(Path(data_dir) / f"{table}.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        marks = ",".join("?" * len(rows[0]))
        for r in rows[1:]:
            values = [None if v == "" else v for v in r]         # an empty cell means "not known" or "not yet"
            if table == "settings":
                values[1] = number(values[1])
            con.execute(f"INSERT INTO {table} ({','.join(rows[0])}) VALUES ({marks})", values)
    for f in sql_files[1:]:
        con.executescript(f.read_text(encoding="utf-8"))
    con.commit()
    return con


if __name__ == "__main__":
    from excel_report import write_report

    out = HERE / "output"
    out.mkdir(exist_ok=True)
    con = build(out / "billing.db")
    write_report(con, out / "Deal Billing Tracker - Harsh.xlsx")
    for r in con.execute("SELECT status, COUNT(*) AS n, SUM(balance) AS money FROM receivables GROUP BY status ORDER BY money DESC"):
        print(f"{r['status']:<20}{r['n']:>3} invoices  Rs {r['money'] / 1e7:>6.2f} crore")
    print(con.execute("SELECT COUNT(*) FROM problems").fetchone()[0], "problems. Workbook saved in the output folder.")
