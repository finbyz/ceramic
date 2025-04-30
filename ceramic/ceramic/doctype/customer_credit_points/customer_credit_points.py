# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from collections import defaultdict

class CustomerCreditPoints(Document):
    def validate(self):
        self.calculate_total_credit_points()

    def calculate_total_credit_points(self):
        total = 0
        for row in self.tiles_breakage_claims_items:
            total += row.credit_point or 0
        self.total_credit_points = round(total,2)
        for row1 in self.turnover_items:
            total += row1.credit_points or 0
        self.total_credit_points = round(total,2)
        for row2 in self.payment_entry_items:
            total += row2.credit_points or 0
        self.total_credit_points = round(total,2)
            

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


@frappe.whitelist()
def get_item_qty_from_dn(delivery_note, item_code):
    qty = frappe.db.get_value("Delivery Note Item", {
        "parent": delivery_note,
        "item_code": item_code
    }, "qty")

    return qty or 0


def turnover_based_discount():
    # Step 1: Get submitted Sales Invoices where promotional_scheme_applicable is checked
    invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "docstatus": 1,
            "promotional_scheme_applicable": 1
        },
        fields=["name", "net_total", "customer"]
    )

    # Step 2: Group invoices by customer
    customer_invoices = defaultdict(list)
    for inv in invoices:
        customer_invoices[inv.customer].append(inv)

    # Step 3: Get turnover slabs from settings
    settings = frappe.get_single("Customer Credit Points Setting")
    sorted_rows = sorted(settings.turnover_limit, key=lambda row: row.transactions)

    category_to_discount_field = {
        "P1": "p1_essential",
        "P2": "p2_regal",
        "P3": "p3_xquisite"
    }

    # Step 4: Loop through each customer
    for customer, inv_list in customer_invoices.items():
        total_turnover = sum(inv.net_total for inv in inv_list)

        # Match highest eligible turnover slab
        matched_row = None
        for row in reversed(sorted_rows):
            if total_turnover >= row.transactions:
                matched_row = row
                break

        if not matched_row:
            print(f"❌ Customer: {customer} ➜ No matching turnover slab for total ₹{total_turnover}")
            continue

        # Step 5: Loop through each invoice and create credit entries
        for inv in inv_list:
            full_invoice = frappe.get_doc("Sales Invoice", inv.name)

            credit_doc = frappe.new_doc("Customer Credit Points")
            credit_doc.credit_points_type = "Turnover Discount"
            credit_doc.customer = inv.customer
            credit_doc.reference_invoice = inv.name
            credit_doc.voucher_type = full_invoice.doctype
            credit_doc.voucher_no = inv.name
            credit_doc.customer_name = inv.customer
            credit_doc.date = full_invoice.posting_date
            credit_doc.paid_amount = full_invoice.net_total
            credit_doc.sales_head = full_invoice.sales_head
            credit_doc.sales_representative = full_invoice.dispatch_person
            credit_doc.turnover_value = total_turnover
            credit_doc.turnover_slab = matched_row.transactions
            credit_doc.place_of_supply = full_invoice.place_of_supply
            

            for item in full_invoice.items:
                category = item.tile_product_category.strip() if item.tile_product_category else None

                if not category:
                    continue

                discount_field = category_to_discount_field.get(category)
                if not discount_field:
                    print(f"⚠️ Unknown category '{category}' in invoice {inv.name}, item {item.item_code}")
                    continue

                discount = getattr(matched_row, discount_field, 0)
                credit_points = round((item.amount * discount) / 100)


                credit_doc.append("turnover_items", {
                    "item_code": item.item_code,
                    "item_category": category,
                    "net_rate": item.rate,
                    "qty":item.qty,
                    "amount": item.amount,
                    "discount": discount,
                    "credit_points": credit_points
                })
            
            
            if settings.submit_turnover_credit_entries == 1:
                credit_doc.submit()
            else:
                credit_doc.save(ignore_permissions=True)
            print(f"✅ Created Credit Points for Invoice {inv.name} | Slab: {matched_row.transactions}")
    frappe.db.commit()
