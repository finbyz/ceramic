import frappe
from ceramic.ceramic.doc_events.payment_entry import unreconcile_customer_credit_points

def on_submit(doc, method=None):
    if doc.voucher_type == "Payment Entry" and doc.voucher_no:
        try:
            payment_entry = frappe.get_doc("Payment Entry", doc.voucher_no)
            unreconcile_customer_credit_points(payment_entry)
        except Exception as e:
            frappe.log_error(f"Error in unreconcile CCP for {doc.voucher_no}: {str(e)}")
