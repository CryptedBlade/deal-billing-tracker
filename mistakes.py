"""The mistakes hidden in the made-up data. The tracker has to find every one of them."""
from datetime import date, timedelta

LAKH = 100_000
d = date.fromisoformat


def invoice(T, key):
    """key is a milestone such as D06-M2, or D06-EXP for the expense invoice of a deal."""
    return next(i for i in T["invoices"] if (i["milestone_id"] or f"{i['deal_id']}-EXP") == key)


def bill(T, deal, vendor):
    e = next(e for e in T["estimates"] if e["deal_id"] == deal and e["vendor_id"] == vendor)
    return next(b for b in T["vendor_bills"] if b["estimate_id"] == e["estimate_id"])


def drop_approval(T, item, role):
    T["approvals"] = [a for a in T["approvals"] if (a["item_id"], a["role"]) != (item, role)]


def set_net(inv, net):
    inv["net"], inv["tax"] = net, (round(net * 0.18) if inv["tax"] else 0)


def before_payment(T):
    # vendor bills
    b = bill(T, "D02", "V03")                                      # law firm bill 25% over its estimate
    extra = 2_450_000 - b["net"]
    b["net"], b["gst"] = 2_450_000, 441_000
    set_net(invoice(T, "D02-EXP"), invoice(T, "D02-EXP")["net"] + extra)
    b = bill(T, "D22", "V01")                                      # 20% over
    extra = 576_000 - b["net"]
    b["net"], b["gst"] = 576_000, 103_680
    set_net(invoice(T, "D22-EXP"), invoice(T, "D22-EXP")["net"] + extra)
    first = bill(T, "D14", "V01")                                  # same bill sent again
    T["vendor_bills"].append({**first, "bill_id": f"B{len(T['vendor_bills']) + 1:03}", "received_date": d("2026-12-21"),
                              "due_date": d("2027-01-20"), "paid_date": None, "recharge_invoice": None})
    for deal, vendor in [("D20", "V02"), ("D16", "V03")]:          # work done, no bill yet
        next(e for e in T["estimates"] if e["deal_id"] == deal and e["vendor_id"] == vendor)["work_done"] = d("2026-11-20")
    drop_approval(T, bill(T, "D17", "V01")["bill_id"], "FINANCE HEAD")
    bill(T, "D15", "V01")["paid_date"] = None                      # past its due date
    b = bill(T, "D12", "V08")                                      # left out of the expense invoice
    set_net(invoice(T, "D12-EXP"), invoice(T, "D12-EXP")["net"] - b["net"])
    b["recharge_invoice"] = None
    next(x for x in T["deals"] if x["deal_id"] == "D13")["expense_cap"] = 30 * LAKH

    # client invoices
    set_net(invoice(T, "D22-M1"), 101 * LAKH)                      # 110 typed as 101
    invoice(T, "D24-M1")["tax_type"] = "IGST"                      # same state, so CGST+SGST
    inv = invoice(T, "D09-EXP")                                    # overseas client charged GST
    inv["tax_type"], inv["tax"] = "IGST", round(inv["net"] * 0.18)
    first = invoice(T, "D21-M1")                                   # same milestone invoiced again
    T["invoices"].append({**first, "invoice_id": "SECOND", "prepared_by": "Priya Nair", "issued_date": d("2026-12-23"), "due_date": d("2027-01-07")})
    T["approvals"] += [{**a, "item_id": "SECOND", "approved_date": d("2026-12-22")} for a in T["approvals"] if a["item_id"] == first["invoice_id"]]
    drop_approval(T, invoice(T, "D18-M2")["invoice_id"], "TAX")
    for a in T["approvals"]:                                       # approved three days after it went out
        if (a["item_id"], a["role"]) == (invoice(T, "D02-M3")["invoice_id"], "FINANCE HEAD"):
            a["approved_date"] = d("2026-11-16")
    invoice(T, "D15-M1")["prepared_by"] = "Manoj Iyer"             # he also gave the tax approval
    draft = invoice(T, "D20-M1")                                   # still a draft
    draft["issued_date"] = draft["due_date"] = None
    drop_approval(T, draft["invoice_id"], "FINANCE HEAD")
    gone = invoice(T, "D08-M2")                                    # nobody prepared it
    T["invoices"].remove(gone)
    T["approvals"] = [a for a in T["approvals"] if a["item_id"] != gone["invoice_id"]]
    late = invoice(T, "D12-M1")                                    # 54 days after the bond was allotted
    late["issued_date"], late["due_date"] = d("2026-10-20"), d("2026-11-19")
    for a in T["approvals"]:
        if a["item_id"] == late["invoice_id"]:
            a["approved_date"] = d("2026-10-19")

    # clients
    clients = {c["client_id"]: c for c in T["clients"]}
    clients["C18"]["compliance"] = "PENDING"
    clients["C16"]["contact_name"] = clients["C16"]["contact_email"] = None


def after_payment(T):
    def receipt(key):
        ref = invoice(T, key)["invoice_id"]
        return next(r for r in T["receipts"] if r["invoice_ref"] == ref)

    for key in ["D14-M1", "D07-M1", "D05-EXP", "D01-EXP", "D13-M2", "D14-EXP", "D02-EXP"]:       # not paid
        T["receipts"].remove(receipt(key))
    receipt("D02-M3")["invoice_ref"] = "PO-7741"                   # clients quoted something else
    receipt("D07-EXP")["invoice_ref"] = "GANTRY OCT"
    r, inv = receipt("D17-M1"), invoice(T, "D17-M1")               # TDS taken on fee plus GST
    r["tds_claimed"] = round((inv["net"] + inv["tax"]) * 0.10)
    r["amount"] = inv["net"] + inv["tax"] - r["tds_claimed"]
    receipt("D10-M1")["amount"] -= 2_850                           # bank charges
    T["receipts"].append({**receipt("D13-M1"), "received_date": d("2026-09-25"), "tds_claimed": 0})

    def dispute(key, opened, reason, net, closed=None, outcome="OPEN", credit=0):
        T["disputes"].append(dict(dispute_id=f"DP{len(T['disputes']) + 1}", invoice_id=invoice(T, key)["invoice_id"], opened=d(opened), reason=reason,
                                  disputed_net=net, closed=closed, outcome=outcome, credit_net=credit, credit_tax=round(credit * 0.18)))

    def keep_back(key, net):
        r = receipt(key)
        r["amount"] -= round(net * 1.08)                           # net + 18% GST - 10% TDS
        r["tds_claimed"] -= round(net * 0.10)

    dispute("D11-M1", "2026-09-08", "Client thought the filing fee was part of the listing fee", 55 * LAKH, d("2026-09-18"), "INVOICE CORRECT")
    dispute("D19-M1", "2026-10-01", "Fee worked out on the planned bond size, not the final size", 5 * LAKH, d("2026-10-12"), "CREDIT GIVEN", 5 * LAKH)
    keep_back("D19-M1", 5 * LAKH)
    dispute("D06-M2", "2026-11-18", "Client says the extra share option was not used, so 10% of the fee is not due", 64 * LAKH)
    keep_back("D06-M2", 64 * LAKH)
    dispute("D14-EXP", "2026-12-10", "Client did not agree to the roadshow hotel cost", 619_600)
    dispute("D02-EXP", "2026-12-21", "Law firm bill is far above the estimate the client saw", 490_000)


def renumber(T):
    """Gives invoices their numbers in date order, drafts last."""
    T["invoices"].sort(key=lambda i: (i["issued_date"] or date.max, i["deal_id"], i["kind"]))
    new = {i["invoice_id"]: f"INV-{n:03}" for n, i in enumerate(T["invoices"], 1)}
    for table, column in [("invoices", "invoice_id"), ("approvals", "item_id"), ("receipts", "invoice_ref"), ("disputes", "invoice_id"), ("vendor_bills", "recharge_invoice")]:
        for r in T[table]:
            r[column] = new.get(r[column], r[column])
    T["approvals"].sort(key=lambda a: (a["item_type"], a["item_id"], a["approved_date"]))
    T["receipts"].sort(key=lambda r: r["received_date"])
