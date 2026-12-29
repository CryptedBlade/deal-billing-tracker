# 🧾 Deal Billing Tracker

### Client invoices, vendor bills, approvals, unpaid money and disputes for 24 made-up investment banking deals

![Excel](https://img.shields.io/badge/Excel-Live%20formulas-217346)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Checks](https://img.shields.io/badge/Checks-44-0A9EDC)
![Data](https://img.shields.io/badge/Data-Made%20up-4ECDC4)

**This is a learning project. Every client, vendor, person and amount is made up.** It is not tax advice.

When a bank finishes a deal, someone still has to get it paid. The fee must match the engagement letter, the tax must be right, the right people must approve, and the lawyers' bills must be passed on. Then the money has to arrive. This project follows 24 deals through those steps and lists what went wrong.

![Dashboard](docs/dashboard.png)

---

## 📊 At a Glance

| | |
|---|---|
| Deals | **24**: 8 mergers and acquisitions (M&A), 8 share issues (ECM), 8 bond issues (DCM) |
| Papers | 52 client invoices (1 still a draft), 64 vendor estimates, 46 vendor bills, 178 approvals needed |
| Unpaid | **Rs 22.86 crore**, of which **Rs 15.90 crore** is overdue |
| Problems found | **28**, from 20 types of check |
| Excel against SQL | Same balance on 51 of 51 issued invoices |
| Checks | **44** |

---

## 🔍 Key Findings

1. **Overdue does not mean "send a reminder".** Rs 15.90 crore is overdue. Only Rs 10.88 crore of it should be chased today.
2. **Some clients had already paid.** Rs 3.46 crore was overdue only because two clients wrote the wrong reference, such as "PO-7741". The payer and the amount point to one invoice each.
3. **Disputes need an answer, not a reminder.** Another Rs 1.53 crore is on invoices the client disagrees with. One dispute has been open for 40 days.
4. **A short payment is often tax.** Indian clients hold back 10% of the fee as TDS and send it to the tax office. One client took 10% of the fee plus GST, so Rs 3.42 lakh is still owed.
5. **A finished milestone was never invoiced.** Project Loom was announced 63 days ago and no invoice exists for its Rs 80 lakh fee.
6. **One vendor bill came twice.** The second copy, for Rs 20.21 lakh with GST, has the same bill number as the first.

These problems were planted on purpose. The point is to show that the tracker finds them, and why each one matters.

---

## 🧭 How It Works

```mermaid
flowchart TD
    A["Deal milestone is done"] --> B["Prepare the invoice<br/>fee and GST"]
    V["Vendor sends a bill"] --> W["Compare with the estimate,<br/>approve, pay"]
    W --> B
    B --> C["Approvals: deal team,<br/>tax, finance head"]
    C --> D["Send to the client"]
    D --> E["Match the money received"]
    E --> F{"Anything left?"}
    F -->|No| G["Paid"]
    F -->|Yes| H["Chase, match, fix<br/>or settle a dispute"]
```

Python loads the CSV files into SQLite. SQL does the checks. Python then writes an Excel workbook, where the balances are worked out a second time with formulas.

---

## ✅ The Checks

| Area | What is checked |
|---|---|
| **Client invoices** | Fee matches the engagement letter, right GST, no second invoice for one milestone, sent in time, client cleared by compliance, billing contact on file |
| **Approvals** | Deal team and tax on every invoice, finance head from Rs 1 crore. Given before the invoice goes out, and never by the person who prepared it. Vendor bills need the deal team, and the finance head from Rs 10 lakh |
| **Vendor bills** | More than 10% over the estimate, sent twice, late, unpaid after the due date, not passed to the client, over the client's expense cap |
| **Money received** | No matching invoice, paid short, paid too much |
| **Disputes** | Open for more than 15 days |

Each problem has a priority, an owner and a next step.

### What to do about each unpaid invoice

The first line that fits wins, so nobody gets a reminder for an invoice that is wrong.

| Order | Status | Meaning |
|---|---|---|
| 1 | Fix the invoice | Our mistake: wrong amount, wrong tax or sent twice |
| 2 | Match the money | The client has paid, but we haven't linked it |
| 3 | Settle the dispute | The client disagrees |
| 4 | Paid short | Ask for the small part still missing |
| 5 | Chase | Overdue, and nothing is wrong on our side |
| 6 | Not due yet | Wait |

For the invoices to chase, the workbook has a reminder email ready to copy. It asks for the cash amount without TDS.

---

## 🧮 One Invoice, Step by Step

A fee of Rs 100 lakh for a client in Karnataka, billed from Maharashtra:

| | Rs lakh |
|---|---|
| Fee | 100.00 |
| GST at 18% | 18.00 |
| **Invoice total** | **118.00** |
| TDS held back: 10% of the fee, not of the GST | 10.00 |
| **Cash that should arrive** | **108.00** |

Which GST to use depends on where the client is:

| Client is in | GST |
|---|---|
| The same state (Maharashtra) | CGST 9% + SGST 9% |
| Another Indian state | IGST 18% |
| Another country | None, treated here as an export |

---

## 📗 The Workbook

| Sheet | What it shows |
|---|---|
| **Dashboard** | Unpaid money by what to do and by age, and problems by type |
| **Deal lookup** | Choose a deal to see its fees, invoices and problems |
| **Problems** | All 28, most urgent first |
| **Invoices** | GST, TDS, balance and days overdue, as formulas |
| **Reminders** | Emails for the six invoices to chase |
| **Vendor bills** | Estimate against bill, and whether the bill came in time |
| **Milestones, Approvals, Receipts, Disputes, Deals, Rules** | The records behind the results |

---

## 🚀 How to Run It

To see the result without installing anything, open `output/Deal Billing Tracker - Harsh.xlsx`.

These steps are for Windows. Use Command Prompt, not PowerShell.

1. **Install** [Python](https://www.python.org/downloads/) and tick "Add python.exe to PATH".
2. **Open Command Prompt in the project folder.** In File Explorer, click the address bar, type `cmd` and press Enter.
3. **Install the library**
   ```bat
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. **Run it**
   ```bat
   python run_tracker.py
   python check_tracker.py
   ```

Close the Excel file before you run it, because the file is replaced each time. On Mac or Linux, use `source venv/bin/activate`.

---

## 📁 Repository Structure

```
├── data/                # Deals, clients, invoices, bills, approvals, receipts, disputes, rules
├── sql/                 # Six files, run in number order
├── output/
│   ├── Deal Billing Tracker - Harsh.xlsx
│   └── billing.db       # Opens in DB Browser for SQLite
├── docs/                # Dashboard picture
├── make_data.py         # Writes the made-up data
├── mistakes.py          # The mistakes hidden in the data
├── run_tracker.py       # Loads the data, runs the SQL, writes the workbook
├── excel_report.py      # Layout and formulas of the workbook
└── check_tracker.py     # 44 checks
```

---

## 🚧 Limitations

- **Made-up data.** The problems were planted, so finding them all says little about real files.
- **Rupees only.** Overseas clients would often pay in dollars or euros, with an exchange rate to settle.
- **Simple tax rules.** GST-free billing for overseas clients has conditions of its own. TDS is 10% for every Indian client here, but some payments have other rules.
- **Fees are paid by invoice.** In share and bond issues, banks often take the fee out of the money raised.
- **Chosen limits.** The approval amounts, the 10% estimate limit and the 10, 15 and 30-day targets are choices made for this project, not a bank's policy.
- **Tested on Linux and Windows 11** with Python 3. Not yet tested on Mac.

---

## 🔭 Ideas for Future Updates

- **More currencies:** invoice in dollars and euros, and show the gain or loss from the exchange rate.
- **Fees taken from the deal money:** a funds flow sheet for share and bond issues.
- **Cash forecast:** use each client's past delays to guess when the money will come.
- **Vendor scorecard:** rank vendors on how close they are to the estimate and how fast they bill.
- **Better matching:** suggest an invoice when one payment covers several, or when the amount is slightly off.
- **Power BI page:** the same dashboard with filters by banker, product and client.
- **Read bills from PDF:** pick up the bill number, date and amount, then have a person check them.

---

## 📚 Sources

- [CGST Rules, rule 47](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter6/rule47_v1.00.html): a bank has 45 days to issue an invoice
- [IGST Act, section 12](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/acts/2017_IGST_Act/active/chapterv/section12_v1.00.html): the client's location decides which GST applies
- [Income-tax Act 2025, section 393](https://www.incometaxindia.gov.in/w/section-393-6): 10% TDS on professional fees

---

## 👤 Author

**Harshvardhan Singh**
B.Tech, Electronics & Computer Engineering

[GitHub](https://github.com/CryptedBlade) · [LinkedIn](https://linkedin.com/in/harshhhhhh) · [Portfolio](https://harshhhhhdata.pages.dev)
