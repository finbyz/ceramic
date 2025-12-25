# import frappe
# from frappe.utils import getdate, date_diff

# # ----------------------------------------
# # PAYMENT / JOURNAL ENTRY EVENTS
# # ----------------------------------------
# def on_submit(doc, method):
#     _update_sales_invoices_from_voucher(doc)

# def on_update_after_submit(doc, method):
#     _update_sales_invoices_from_voucher(doc)

# def on_cancel(doc, method):
#     _update_sales_invoices_from_voucher(doc)


# # ----------------------------------------
# # PAYMENT LEDGER ENTRY EVENTS
# # (Reconciliation / Delink / Cancel)
# # ----------------------------------------
# def on_ple_change(doc, method=None):
#     if doc.voucher_type not in ("Payment Entry", "Journal Entry", "Sales Invoice"):
#         return

#     if doc.against_voucher_type != "Sales Invoice":
#         return

#     # 🔁 ALWAYS recalculate
#     update_payment_period(doc.against_voucher_no)


# # ----------------------------------------
# # FIND SALES INVOICES FROM PAYMENT / JE
# # ----------------------------------------
# def _update_sales_invoices_from_voucher(doc):
#     if doc.doctype not in ("Payment Entry", "Journal Entry", "Sales Invoice"):
#         return

#     sales_invoices = frappe.get_all(
#         "Payment Ledger Entry",
#         filters={
#             "voucher_type": doc.doctype,
#             "voucher_no": doc.name,
#             "against_voucher_type": "Sales Invoice",
#         },
#         pluck="against_voucher_no",
#     )

#     for si in set(sales_invoices):
#         update_payment_period(si)


# # ----------------------------------------
# # CORE PAYMENT PERIOD CALCULATION
# # ----------------------------------------
# def update_payment_period(sales_invoice):
#     invoice_date = frappe.db.get_value(
#         "Sales Invoice", sales_invoice, "posting_date"
#     )
#     if not invoice_date:
#         return

#     invoice_date = getdate(invoice_date)

#     # ✅ Include Payment Entry, Journal Entry, CN (Sales Invoice)
#     payments = frappe.db.sql("""
#         SELECT
#             posting_date,
#             amount,
#             voucher_type,
#             voucher_no
#         FROM `tabPayment Ledger Entry`
#         WHERE
#             docstatus = 1
#             AND voucher_type IN ('Payment Entry', 'Journal Entry', 'Sales Invoice')
#             AND against_voucher_type = 'Sales Invoice'
#             AND against_voucher_no = %s
#             AND amount < 0
#             AND IFNULL(delinked, 0) = 0
#         ORDER BY posting_date
#     """, sales_invoice, as_dict=True)

#     total_amount = 0
#     weighted_days = 0

#     for row in payments:
#         amount = abs(row.amount)
#         days = date_diff(getdate(row.posting_date), invoice_date)

#         weighted_days += amount * days
#         total_amount += amount

#     payment_period = round(weighted_days / total_amount, 2) if total_amount else 0

#     frappe.db.set_value(
#         "Sales Invoice",
#         sales_invoice,
#         "payment_period",
#         payment_period,
#         update_modified=False
#     )



import frappe
from frappe.utils import getdate, date_diff


# ----------------------------------------
# PAYMENT / JOURAL ENTRY EVENTS
# ----------------------------------------
def on_submit(doc, method=None):
    _update_sales_invoices_from_voucher(doc)


def on_update_after_submit(doc, method=None):
    _update_sales_invoices_from_voucher(doc)


def on_cancel(doc, method=None):
    _update_sales_invoices_from_voucher(doc)


# ----------------------------------------
# PAYMENT LEDGER ENTRY EVENTS
# (Reconcile / Unreconcile / Delink)
# ----------------------------------------
def on_ple_change(doc, method=None):
    """
    This fires for:
    - Reconcile
    - Unreconcile
    - Delink
    - Relink
    """

    if doc.against_voucher_type != "Sales Invoice":
        return

    if not doc.against_voucher_no:
        return

    # 🔁 ALWAYS recalculate
    update_payment_period(doc.against_voucher_no)


# ----------------------------------------
# FIND SALES INVOICES FROM PAYMENT / JE / CN
# ----------------------------------------
def _update_sales_invoices_from_voucher(doc):
    if doc.doctype not in ("Payment Entry", "Journal Entry", "Sales Invoice"):
        return

    sales_invoices = frappe.get_all(
        "Payment Ledger Entry",
        filters={
            "voucher_type": doc.doctype,
            "voucher_no": doc.name,
            "against_voucher_type": "Sales Invoice",
        },
        pluck="against_voucher_no",
    )

    for si in set(sales_invoices):
        update_payment_period(si)


# ----------------------------------------
# CORE PAYMENT PERIOD CALCULATION
# ----------------------------------------
def update_payment_period(sales_invoice):
    invoice_date = frappe.db.get_value(
        "Sales Invoice",
        sales_invoice,
        "posting_date"
    )

    if not invoice_date:
        return

    invoice_date = getdate(invoice_date)

    # ✅ Include:
    # - Payment Entry
    # - Journal Entry
    # - Credit Note (Sales Invoice)
    payments = frappe.db.sql("""
        SELECT
            posting_date,
            amount,
            voucher_type,
            voucher_no
        FROM `tabPayment Ledger Entry`
        WHERE
            docstatus = 1
            AND against_voucher_type = 'Sales Invoice'
            AND against_voucher_no = %s
            AND amount < 0
            AND IFNULL(delinked, 0) = 0
            AND voucher_type IN ('Payment Entry', 'Journal Entry', 'Sales Invoice')
        ORDER BY posting_date
    """, sales_invoice, as_dict=True)

    total_amount = 0
    weighted_days = 0

    for row in payments:
        amount = abs(row.amount)
        days = date_diff(getdate(row.posting_date), invoice_date)

        total_amount += amount
        weighted_days += amount * days

    payment_period = (
        round(weighted_days / total_amount, 2)
        if total_amount else 0
    )

    frappe.db.set_value(
        "Sales Invoice",
        sales_invoice,
        "payment_period",
        payment_period,
        update_modified=False
    )


# import frappe
# from frappe.utils import getdate, date_diff

# def update_payment_period(sales_invoice):
#     print(f"🚀 update_payment_period CALLED for {sales_invoice}")

#     invoice_date = frappe.db.get_value("Sales Invoice", sales_invoice, "posting_date")
#     print(f"📅 Invoice Date = {invoice_date}")

#     if not invoice_date:
#         print("❌ Invoice date not found")
#         return

#     invoice_date = getdate(invoice_date)

#     # Only negative amounts and only Payment Entry / Journal Entry
#     payments = frappe.db.sql("""
#         SELECT
#             name,
#             posting_date,
#             amount,
#             amount_in_account_currency,
#             voucher_type,
#             voucher_no,
#             against_voucher_type,
#             against_voucher_no
#         FROM `tabPayment Ledger Entry`
#         WHERE docstatus = 1
#           AND voucher_type IN ('Payment Entry', 'Journal Entry')
#           AND against_voucher_type = 'Sales Invoice'
#           AND against_voucher_no = %s
#           AND amount < 0
#     """, sales_invoice, as_dict=True)

#     print(f"📄 PLE rows found (negative only) = {len(payments)}")

#     if not payments:
#         print("❌ NO PAYMENT LEDGER ENTRIES FOUND")
#         return

#     total_amount = 0
#     weighted_days = 0

#     for row in payments:
#         # Make amount positive for weighted calculation
#         amount = abs(row.amount or row.amount_in_account_currency or 0)
#         days = date_diff(getdate(row.posting_date), invoice_date)

#         print(f"➡ PLE {row.name} | Amount={amount} | Days={days} | Voucher Type={row.voucher_type}")

#         if not amount:
#             print("⚠ Skipping row due to zero amount")
#             continue

#         weighted_days += amount * days
#         total_amount += amount

#     print(f"Σ Total Amount = {total_amount}")
#     print(f"Σ Weighted Days = {weighted_days}")

#     if not total_amount:
#         print("❌ Total amount is ZERO, cannot calculate")
#         return

#     payment_period = round(weighted_days / total_amount, 2)
#     print(f"✅ Calculated Payment Period = {payment_period}")

#     frappe.db.set_value(
#         "Sales Invoice",
#         sales_invoice,
#         "payment_period",
#         payment_period,
#         update_modified=False
#     )

#     frappe.db.commit()
#     print("🎯 Sales Invoice UPDATED SUCCESSFULLY")
