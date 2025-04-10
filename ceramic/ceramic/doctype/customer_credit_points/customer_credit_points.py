# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class CustomerCreditPoints(Document):
    def validate(self):
        self.calculate_total_credit_points()

    def calculate_total_credit_points(self):
        total = 0
        for row in self.tiles_breakage_claims_items:
            total += row.credit_point or 0
        self.total_credit_points = total

@frappe.whitelist()
def get_delivery_note_items(doctype, txt, searchfield, start, page_len, filters):
    delivery_note = filters.get("delivery_note")
    if not delivery_note:
        return []

    return frappe.db.sql("""
        SELECT item_code, item_code
        FROM `tabDelivery Note Item`
        WHERE parent = %s AND item_code LIKE %s
        LIMIT %s OFFSET %s
    """, (delivery_note, f"%{txt}%", page_len, start))

@frappe.whitelist()
def get_delivery_note_batches(doctype, txt, searchfield, start, page_len, filters):
    delivery_note = filters.get("delivery_note")
    if not delivery_note:
        return []

    return frappe.db.sql("""
        SELECT batch_no, batch_no
        FROM `tabDelivery Note Item`
        WHERE parent = %s AND batch_no LIKE %s
        LIMIT %s OFFSET %s
    """, (delivery_note, f"%{txt}%", page_len, start))


# @frappe.whitelist()
# def get_delivery_note_items(doctype, txt, searchfield, start, page_len, filters):
#     delivery_note = filters.get("delivery_note")
#     if not delivery_note:
#         return []

#     return frappe.db.sql("""
#         SELECT item_code, item_code
#         FROM `tabDelivery Note Item`
#         WHERE parent = %s AND item_code LIKE %s
#         LIMIT %s OFFSET %s
#     """, (delivery_note, f"%{txt}%", page_len, start))

@frappe.whitelist()
def get_item_qty_from_dn(delivery_note, item_code):
    qty = frappe.db.get_value("Delivery Note Item", {
        "parent": delivery_note,
        "item_code": item_code
    }, "qty")

    return qty or 0
