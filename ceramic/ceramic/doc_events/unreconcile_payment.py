# import frappe
# from ceramic.ceramic.doc_events.payment_entry import unreconcile_customer_credit_points

# def on_submit(doc, method=None):
#     if doc.voucher_type == "Payment Entry" and doc.voucher_no:
#         try:
#             payment_entry = frappe.get_doc("Payment Entry", doc.voucher_no)
#             unreconcile_customer_credit_points(payment_entry)
#         except Exception as e:
#             frappe.log_error(f"Error in unreconcile CCP for {doc.voucher_no}: {str(e)}")

# import frappe

# def on_submit(doc, method=None):
#     pass
    # if doc.voucher_type == "Payment Entry" and doc.voucher_no:
    #     try:
    #         # Fetch related CCPs
    #         ccp_entries = frappe.get_all(
    #             "Customer Credit Points",
    #             filters={
    #                 "voucher_type": "Payment Entry",
    #                 "voucher_no": doc.voucher_no,
    #                 "credit_points_type": "Payment Terms Discount"
    #             },
    #             pluck="name"
    #         )

    #         for name in ccp_entries:
    #             try:
    #                 ccp_doc = frappe.get_doc("Customer Credit Points", name)
    #                 if ccp_doc.docstatus == 1:
    #                     ccp_doc.cancel()
    #                 if ccp_doc.docstatus in [0, 2]:
    #                     ccp_doc.delete()
    #             except Exception as e:
    #                 frappe.log_error(f"[CCP Unreconcile] Error processing CCP {name}:\n{frappe.get_traceback()}")

    #         frappe.msgprint("✅ Customer Credit Points removed successfully.")
    #     except Exception as e:
    #         frappe.throw(f"Error during unreconciliation: {str(e)}")


import frappe
from ceramic.ceramic.doc_events.payment_period import update_payment_period


def on_submit(doc, method=None):
    """
    Trigger payment_period recalculation when payments are unreconciled
    """

    sales_invoices = set()

    # allocations = child table
    for row in doc.allocations:
        if (
            row.reference_doctype == "Sales Invoice"
            and row.reference_name
        ):
            sales_invoices.add(row.reference_name)

    for si in sales_invoices:
        update_payment_period(si)