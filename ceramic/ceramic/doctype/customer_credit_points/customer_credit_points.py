# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from collections import defaultdict
from datetime import datetime, timedelta
from frappe.utils import flt

class CustomerCreditPoints(Document):
    def before_insert(self):
        self.set_company_from_voucher()
    def before_save(self):
        self.set_company_from_voucher()
    def validate(self):
        self.calculate_total_credit_points()

    def calculate_total_credit_points(self):
        total = 0
        if self.tiles_breakage_claims_items:
            for row in self.tiles_breakage_claims_items:
                total += flt(row.credit_point)
            self.total_credit_points = round(total,2)
        if self.turnover_items:
            for row1 in self.turnover_items:
                total += row1.credit_points or 0
            self.total_credit_points = round(total,2)
        if self.payment_entry_items:
            for row2 in self.payment_entry_items:
                total += row2.credit_points or 0
            self.total_credit_points = round(total,2)
    def set_company_from_voucher(self):
        if self.voucher_type and self.voucher_no and not self.company:
            company = frappe.db.get_value(self.voucher_type, self.voucher_no, "company")
            if company:
                self.company = company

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




def turnover_based_discount(from_date=None, to_date=None):
    # Step 1: Fetch settings
    settings = frappe.get_single("Customer Credit Points Setting")

    # Step 2: Decide period (Monthly or Quarterly)
    if not from_date or not to_date:
        today = datetime.today()

        if settings.discount_apply_on == "Monthly":
            first_day_this_month = today.replace(day=1)
            last_day_last_month = first_day_this_month - timedelta(days=1)
            first_day_last_month = last_day_last_month.replace(day=1)
            from_date = first_day_last_month.strftime("%Y-%m-%d")
            to_date = last_day_last_month.strftime("%Y-%m-%d")

        elif settings.discount_apply_on == "Quarterly":
            current_month = today.month
            current_quarter = (current_month - 1) // 3 + 1
            previous_quarter = current_quarter - 1 if current_quarter > 1 else 4
            year = today.year if current_quarter > 1 else today.year - 1

            quarter_months = {
                1: (1, 3),
                2: (4, 6),
                3: (7, 9),
                4: (10, 12)
            }

            start_month, end_month = quarter_months[previous_quarter]
            from_date = datetime(year, start_month, 1).strftime("%Y-%m-%d")
            end_day = datetime(year, end_month + 1, 1) - timedelta(days=1)
            to_date = end_day.strftime("%Y-%m-%d")

    print(f"🔍 Running turnover discount for period: {from_date} to {to_date} | Mode: {settings.discount_apply_on}")

    # Step 3: Get submitted Sales Invoices where promotional_scheme_applicable is checked and within date range
    invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "docstatus": 1,
            "promotional_scheme_applicable": 1,
            "company": settings.company,
            "posting_date": ["between", [from_date, to_date]]
        },
        fields=["name", "total", "customer"]
    )

    # Step 4: Group invoices by customer
    customer_invoices = defaultdict(list)
    for inv in invoices:
        customer_invoices[inv.customer].append(inv)

    # Step 5: Get turnover slabs from settings
    sorted_rows = sorted(settings.turnover_limit, key=lambda row: row.transactions)

    category_to_discount_field = {
        "P1": "p1_essential",
        "P2": "p2_regal",
        "P3": "p3_xquisite"
    }

    # Step 6: Loop through each customer
    for customer, inv_list in customer_invoices.items():
        total_turnover = sum(inv.total for inv in inv_list)

        # Match highest eligible turnover slab
        matched_row = None
        for row in reversed(sorted_rows):
            if total_turnover >= row.transactions:
                matched_row = row
                break

        if not matched_row:
            print(f"❌ Customer: {customer} ➜ No matching turnover slab for total ₹{total_turnover}")
            continue

        # Step 7: Loop through each invoice and create credit entries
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
            credit_doc.paid_amount = full_invoice.total
            credit_doc.sales_head = full_invoice.sales_head
            credit_doc.sales_representative = full_invoice.dispatch_person
            credit_doc.turnover_value = total_turnover
            credit_doc.turnover_slab = matched_row.transactions
            credit_doc.place_of_supply = full_invoice.place_of_supply
            credit_doc.territory = full_invoice.territory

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
                    "qty": item.qty,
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

# def turnover_based_discounts():
#     # Step 1: Fetch settings
#     settings = frappe.get_single("Customer Credit Points Setting")

#     # Step 2: Use from_date and to_date from settings
#     if not settings.from_date or not settings.to_date:
#         frappe.throw("Please set both 'From Date' and 'To Date' in Customer Credit Points Setting.")

#     from_date = settings.from_date
#     to_date = settings.to_date
#     posting_date = settings.posting_date

#     print(f"🔍 Running turnover discount for period: {from_date} to {to_date}")

#     # Step 3: Get submitted Sales Invoices with promotional scheme applicable
#     invoices = frappe.get_all(
#         "Sales Invoice",
#         filters={
#             "docstatus": 1,
#             "promotional_scheme_applicable": 1,
#             "company": settings.company,
#             "posting_date": ["between", [from_date, to_date]]
#         },
#         fields=["name", "total", "customer"]
#     )

#     # Step 4: Group invoices by customer
#     customer_invoices = defaultdict(list)
#     for inv in invoices:
#         customer_invoices[inv.customer].append(inv)

#     # Step 5: Get turnover slabs
#     sorted_rows = sorted(settings.turnover_limit, key=lambda row: row.transactions)

#     category_to_discount_field = {
#         "P1": "p1_essential",
#         "P2": "p2_regal",
#         "P3": "p3_xquisite"
#     }

#     # Step 6: Loop through each customer
#     for customer, inv_list in customer_invoices.items():
#         total_turnover = sum(inv.total for inv in inv_list)

#         # Match highest eligible slab
#         matched_row = None
#         for row in reversed(sorted_rows):
#             if total_turnover >= row.transactions:
#                 matched_row = row
#                 break

#         if not matched_row:
#             print(f"❌ Customer: {customer} ➜ No matching turnover slab for total ₹{total_turnover}")
#             continue

#         # Step 7: Process invoices and create credit entries
#         for inv in inv_list:
#             full_invoice = frappe.get_doc("Sales Invoice", inv.name)

#             credit_doc = frappe.new_doc("Customer Credit Points")
#             credit_doc.credit_points_type = "Turnover Discount"
#             credit_doc.customer = inv.customer
#             credit_doc.reference_invoice = inv.name
#             credit_doc.voucher_type = full_invoice.doctype
#             credit_doc.voucher_no = inv.name
#             credit_doc.customer_name = inv.customer
#             credit_doc.date = full_invoice.posting_date
#             credit_doc.posting_date = posting_date
#             credit_doc.paid_amount = full_invoice.total
#             credit_doc.sales_head = full_invoice.sales_head
#             credit_doc.sales_representative = full_invoice.dispatch_person
#             credit_doc.turnover_value = total_turnover
#             credit_doc.turnover_slab = matched_row.transactions
#             credit_doc.place_of_supply = full_invoice.place_of_supply

#             for item in full_invoice.items:
#                 category = item.tile_product_category.strip() if item.tile_product_category else None

#                 if not category:
#                     continue

#                 discount_field = category_to_discount_field.get(category)
#                 if not discount_field:
#                     print(f"⚠️ Unknown category '{category}' in invoice {inv.name}, item {item.item_code}")
#                     continue

#                 discount = getattr(matched_row, discount_field, 0)
#                 credit_points = round((item.amount * discount) / 100)

#                 credit_doc.append("turnover_items", {
#                     "item_code": item.item_code,
#                     "item_category": category,
#                     "net_rate": item.rate,
#                     "qty": item.qty,
#                     "amount": item.amount,
#                     "discount": discount,
#                     "credit_points": credit_points
#                 })

#             if settings.submit_turnover_credit_entries == 1:
#                 credit_doc.submit()
#             else:
#                 credit_doc.save(ignore_permissions=True)

#             print(f"✅ Created Credit Points for Invoice {inv.name} | Slab: {matched_row.transactions}")

#     frappe.db.commit()

# @frappe.whitelist()
# def get_delivery_note_items(delivery_note):
#     if not delivery_note:
#         return []

#     return frappe.get_all(
#         "Delivery Note Item",
#         filters={"parent": delivery_note},
#         fields=["item_code"],
#         limit_page_length=0,
#         ignore_permissions=True  # 👈 This bypasses all permission checks
#     )

@frappe.whitelist()
def get_delivery_note_items(delivery_note):
    if not delivery_note:
        return {"item_codes": [], "batch_nos": [], "qty_map": {}}

    items = frappe.get_all(
        "Delivery Note Item",
        filters={"parent": delivery_note},
        fields=["item_code", "batch_no", "qty"],
        limit_page_length=0,
        ignore_permissions=True
    )

    item_codes = list(set([item.item_code for item in items if item.item_code]))
    batch_nos = list(set([item.batch_no for item in items if item.batch_no]))
    
    # Build a qty map by item_code
    qty_map = {}
    for item in items:
        if item.item_code:
            qty_map[item.item_code] = qty_map.get(item.item_code, 0) + item.qty

    return {
        "item_codes": item_codes,
        "batch_nos": batch_nos,
        "qty_map": qty_map
    }


# @frappe.whitelist()
# def turnover_based_discounts():
#     settings = frappe.get_single("Customer Credit Points Setting")
#     # if not settings.from_date or not settings.to_date:
#     #     frappe.throw("Please set both 'From Date' and 'To Date' in Customer Credit Points Setting.")

#     from_date = settings.from_date
#     to_date = settings.to_date
#     posting_date = settings.posting_date

#     customer_filter = {}
#     if settings.customer:
#         customer_filter["customer"] = settings.customer

#     filters = {
#         "docstatus": 1,
#         "promotional_scheme_applicable": 1,
#         "company": settings.company,
#         "posting_date": ["between", [from_date, to_date]],
#     }
#     filters.update(customer_filter)

#     invoices = frappe.get_all("Sales Invoice", filters=filters, fields=["name", "total", "customer"])

#     if not invoices:
#         return []

#     from collections import defaultdict
#     customer_invoices = defaultdict(list)
#     for inv in invoices:
#         customer_invoices[inv.customer].append(inv)

#     sorted_rows = sorted(settings.turnover_limit, key=lambda row: row.transactions)
#     category_to_discount_field = {"P1": "p1_essential", "P2": "p2_regal", "P3": "p3_xquisite"}

#     created_ccps = []

#     for customer, inv_list in customer_invoices.items():
#         total_turnover = sum(inv.total for inv in inv_list)

#         matched_row = None
#         for row in reversed(sorted_rows):
#             if total_turnover >= row.transactions:
#                 matched_row = row
#                 break

#         if not matched_row:
#             continue

#         for inv in inv_list:
#             full_invoice = frappe.get_doc("Sales Invoice", inv.name)
#             credit_doc = frappe.new_doc("Customer Credit Points")
#             credit_doc.credit_points_type = "Turnover Discount"
#             credit_doc.customer = inv.customer
#             credit_doc.reference_invoice = inv.name
#             credit_doc.voucher_type = full_invoice.doctype
#             credit_doc.voucher_no = inv.name
#             credit_doc.customer_name = inv.customer
#             credit_doc.date = full_invoice.posting_date
#             credit_doc.posting_date = posting_date
#             credit_doc.paid_amount = full_invoice.total
#             credit_doc.sales_head = full_invoice.sales_head
#             credit_doc.sales_representative = full_invoice.dispatch_person
#             credit_doc.turnover_value = total_turnover
#             credit_doc.turnover_slab = matched_row.transactions
#             credit_doc.place_of_supply = full_invoice.place_of_supply

#             for item in full_invoice.items:
#                 category = item.tile_product_category.strip() if item.tile_product_category else None
#                 if not category:
#                     continue
#                 discount_field = category_to_discount_field.get(category)
#                 if not discount_field:
#                     continue
#                 discount = getattr(matched_row, discount_field, 0)
#                 credit_points = round((item.amount * discount) / 100)
#                 credit_doc.append("turnover_items", {
#                     "item_code": item.item_code,
#                     "item_category": category,
#                     "net_rate": item.rate,
#                     "qty": item.qty,
#                     "amount": item.amount,
#                     "discount": discount,
#                     "credit_points": credit_points
#                 })

#             if settings.submit_turnover_credit_entries == 1:
#                 credit_doc.submit()
#             else:
#                 credit_doc.save(ignore_permissions=True)

#             created_ccps.append(credit_doc.name)

#     frappe.db.commit()
#     return created_ccps

# import frappe
# from frappe.utils import getdate
# from ceramic.ceramic.doc_events.payment_entry import customer_credit_points

# @frappe.whitelist()
# def payment_entry_patch():
#     settings = frappe.get_single("Customer Credit Points Setting")

#     start_date = settings.payment_from_date
#     end_date = settings.payment_to_date

#     # if not start_date or not end_date:
#     #     frappe.throw("Please set both 'Payment From Date' and 'Payment To Date' in Customer Credit Points Setting.")

#     filters = {
#         "posting_date": ["between", [start_date, end_date]],
#         "docstatus": 1
#     }

#     if settings.payment_customer:
#         filters["party"] = settings.payment_customer
#         print(f"📌 Filtering Payment Entries for customer: {settings.payment_customer}")

#     payment_entries = frappe.get_all("Payment Entry", filters=filters, fields=["name"])

#     if not payment_entries:
#         print("ℹ️ No Payment Entries found for given filters.")
#         return []

#     created_ccps = []

#     for pe in payment_entries:
#         try:
#             doc = frappe.get_doc("Payment Entry", pe.name)
#             before = frappe.get_all("Customer Credit Points", filters={"voucher_no": doc.name})
#             customer_credit_points(doc, "manual_run")
#             after = frappe.get_all("Customer Credit Points", filters={"voucher_no": doc.name})
#             new_entries = list(set(x["name"] for x in after) - set(x["name"] for x in before))
#             created_ccps.extend(new_entries)
#             if new_entries:
#                 print(f"✅ CCP created for Payment Entry: {doc.name}")
#             else:
#                 print(f"⚠️  No CCP created for Payment Entry: {doc.name}")
#         except Exception as e:
#             print(f"❌ Error processing Payment Entry {pe.name}: {e}")

#     return created_ccps

@frappe.whitelist()
def turnover_based_discounts(from_date=None, to_date=None, customer=None, posting_date=None):
    from frappe.utils import getdate
    settings = frappe.get_single("Customer Credit Points Setting")

    # Use values from dialog or fallback to settings
    from_date = getdate(from_date) or settings.from_date
    to_date = getdate(to_date) or settings.to_date
    posting_date = getdate(posting_date) or settings.posting_date

    if not from_date or not to_date or not posting_date:
        frappe.throw("Please provide From Date, To Date, and Posting Date.")

    filters = {
        "docstatus": 1,
        "promotional_scheme_applicable": 1,
        "company": settings.company,
        "posting_date": ["between", [from_date, to_date]],
    }
    if customer:
        filters["customer"] = customer

    invoices = frappe.get_all("Sales Invoice", filters=filters, fields=["name", "total", "customer"])

    if not invoices:
        return []

    from collections import defaultdict
    customer_invoices = defaultdict(list)
    for inv in invoices:
        customer_invoices[inv.customer].append(inv)

    sorted_rows = sorted(settings.turnover_limit, key=lambda row: row.transactions)
    category_to_discount_field = {"P1": "p1_essential", "P2": "p2_regal", "P3": "p3_xquisite"}

    created_ccps = []

    for customer, inv_list in customer_invoices.items():
        total_turnover = sum(inv.total for inv in inv_list)

        matched_row = None
        for row in reversed(sorted_rows):
            if total_turnover >= row.transactions:
                matched_row = row
                break

        if not matched_row:
            continue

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
            credit_doc.posting_date = posting_date
            credit_doc.paid_amount = full_invoice.total
            credit_doc.sales_head = full_invoice.sales_head
            credit_doc.sales_representative = full_invoice.dispatch_person
            credit_doc.turnover_value = total_turnover
            credit_doc.turnover_slab = matched_row.transactions
            credit_doc.place_of_supply = full_invoice.place_of_supply
            credit_doc.territory = full_invoice.territory

            for item in full_invoice.items:
                category = item.tile_product_category.strip() if item.tile_product_category else None
                if not category:
                    continue
                discount_field = category_to_discount_field.get(category)
                if not discount_field:
                    continue
                discount = getattr(matched_row, discount_field, 0)
                credit_points = round((item.amount * discount) / 100)
                credit_doc.append("turnover_items", {
                    "item_code": item.item_code,
                    "item_category": category,
                    "net_rate": item.rate,
                    "qty": item.qty,
                    "amount": item.amount,
                    "discount": discount,
                    "credit_points": credit_points
                })

            if settings.submit_turnover_credit_entries == 1:
                credit_doc.submit()
            else:
                credit_doc.save(ignore_permissions=True)

            created_ccps.append(credit_doc.name)

    frappe.db.commit()
    return created_ccps

@frappe.whitelist()
def payment_entry_patch(from_date=None, to_date=None, customer=None):
    from frappe.utils import getdate
    from ceramic.ceramic.doc_events.payment_entry import customer_credit_points

    settings = frappe.get_single("Customer Credit Points Setting")

    start_date = getdate(from_date) or settings.payment_from_date
    end_date = getdate(to_date) or settings.payment_to_date

    if not start_date or not end_date:
        frappe.throw("Please provide both Payment From Date and To Date.")

    filters = {
        "posting_date": ["between", [start_date, end_date]],
        "docstatus": 1
    }

    if customer:
        filters["party"] = customer
        print(f"📌 Filtering Payment Entries for customer: {customer}")

    payment_entries = frappe.get_all("Payment Entry", filters=filters, fields=["name"])

    if not payment_entries:
        print("ℹ️ No Payment Entries found for given filters.")
        return []

    created_ccps = []

    for pe in payment_entries:
        try:
            doc = frappe.get_doc("Payment Entry", pe.name)
            before = frappe.get_all("Customer Credit Points", filters={"voucher_no": doc.name})
            customer_credit_points(doc, "manual_run")
            after = frappe.get_all("Customer Credit Points", filters={"voucher_no": doc.name})
            new_entries = list(set(x["name"] for x in after) - set(x["name"] for x in before))
            created_ccps.extend(new_entries)
            if new_entries:
                print(f"✅ CCP created for Payment Entry: {doc.name}")
            else:
                print(f"⚠️ No CCP created for Payment Entry: {doc.name}")
        except Exception as e:
            print(f"❌ Error processing Payment Entry {pe.name}: {e}")

    return created_ccps

@frappe.whitelist()
def delete_turnover_ccp(from_date=None, to_date=None, customer=None):
    from frappe.utils import getdate

    from_date = getdate(from_date)
    to_date = getdate(to_date)

    if not from_date or not to_date:
        frappe.throw("Please provide both From Date and To Date.")

    conditions = """
        credit_points_type = 'Turnover Discount'
        AND posting_date BETWEEN %(from_date)s AND %(to_date)s
    """
    params = {"from_date": from_date, "to_date": to_date}

    if customer:
        conditions += " AND customer_name = %(customer)s"
        params["customer"] = customer

    entries = frappe.db.sql(f"""
        SELECT name FROM `tabCustomer Credit Points`
        WHERE {conditions}
    """, params, as_dict=True)

    frappe.msgprint(f"🧾 Entries Found: {len(entries)}")

    deleted = []

    for entry in entries:
        try:
            doc = frappe.get_doc("Customer Credit Points", entry.name)
            if doc.docstatus == 1:
                doc.cancel()
            doc.delete()
            deleted.append(entry.name)
        except Exception as e:
            frappe.log_error(f"Error deleting CCP {entry.name}: {e}")

    frappe.msgprint(f"""🧹 Delete Request
    📅 From: {from_date}, To: {to_date}
    👤 Customer: {customer or "All"}
    🗑️ Deleted Entries: {len(deleted)}""")

    return deleted

@frappe.whitelist()
def delete_payment_entry_ccp(payment_from_date=None, payment_to_date=None, payment_customer=None):
    from frappe.utils import getdate

    payment_from_date = getdate(payment_from_date)
    payment_to_date = getdate(payment_to_date)

    if not payment_from_date or not payment_to_date:
        frappe.throw("Please provide both From Date and To Date.")

    filters = """
        posting_date BETWEEN %(from_date)s AND %(to_date)s
        AND docstatus = 1
    """
    params = {"from_date": payment_from_date, "to_date": payment_to_date}

    if payment_customer:
        filters += " AND party = %(customer)s"
        params["customer"] = payment_customer

    payment_entries = frappe.db.sql(f"""
        SELECT name FROM `tabPayment Entry`
        WHERE {filters}
    """, params, as_dict=True)

    deleted_ccps = []

    for pe in payment_entries:
        ccp_list = frappe.db.sql("""
            SELECT name FROM `tabCustomer Credit Points`
            WHERE voucher_type = 'Payment Entry'
              AND voucher_no = %(voucher_no)s
              AND credit_points_type = 'Payment Terms Discount'
        """, {"voucher_no": pe.name}, as_dict=True)

        for ccp in ccp_list:
            try:
                doc = frappe.get_doc("Customer Credit Points", ccp.name)
                if doc.docstatus == 1:
                    doc.cancel()
                doc.delete()
                deleted_ccps.append(ccp.name)
            except Exception as e:
                frappe.log_error(f"❌ Error deleting CCP {ccp.name}: {e}")

    frappe.msgprint(f"""🧹 Delete Request
📅 From: {payment_from_date}, To: {payment_to_date}
👤 Customer: {payment_customer or "All"}
🗑️ Deleted Entries: {len(deleted_ccps)}""")

    return deleted_ccps


# import frappe
# from ceramic.ceramic.doc_events.sales_invoice import redeem_customer_credit_points
# from frappe import _
# from frappe.utils import getdate

# @frappe.whitelist()
# def generate_redeem_credit_points(doc=None, method=None,
#         payment_from_date=None, payment_to_date=None,
#         payment_customer=None, sales_invoice=None):
#     # Support both DocEvent (on_submit) and dialog context
#     if doc and method:
#         sales_invoice = doc.name

#     if not sales_invoice and (not payment_from_date or not payment_to_date):
#         frappe.throw(_("Select From/To Date, or pick a Sales Invoice"))

#     conditions = ["si.docstatus = 1"]
#     if sales_invoice:
#         conditions.append(f"si.name = {frappe.db.escape(sales_invoice)}")
#     else:
#         conditions.append(
#             f"si.posting_date BETWEEN {frappe.db.escape(payment_from_date)} AND {frappe.db.escape(payment_to_date)}"
#         )
#         if payment_customer:
#             conditions.append(f"si.customer = {frappe.db.escape(payment_customer)}")

#     invoice_list = frappe.db.sql(f"""
#         SELECT name FROM `tabSales Invoice` si
#         WHERE {" AND ".join(conditions)}
#     """, as_dict=True)

#     if not invoice_list:
#         return {"status": "no_invoices", "created": [], "message": _("No matching Sales Invoices found.")}

#     created = []
#     for rec in invoice_list:
#         si = frappe.get_doc("Sales Invoice", rec.name)

#         if not any([
#             si.apply_for_customer_credit_point,
#             si.apply_for_advance_payment_discount,
#             si.credit_note_redeem_points
#         ]):
#             continue

#         exists = frappe.db.exists("Customer Credit Points", {
#             "voucher_type": "Sales Invoice",
#             "voucher_no": si.name,
#             "credit_points_type": "Redeem Customer Credit Point"
#         })

#         if not exists:
#             ccp = redeem_customer_credit_points(si)  # if your function returns the doc, else retrieve
#             created.append(ccp.name if ccp and hasattr(ccp, "name") else si.name)

#     return {
#         "status": "success",
#         "created": created,
#         "message": _("{0} Customer Credit Points created").format(len(created))
#     }

# @frappe.whitelist()
# def delete_redeem_credit_points(payment_from_date=None, payment_to_date=None, payment_customer=None, sales_invoice=None):
#     if not payment_from_date or not payment_to_date:
#         frappe.throw(_("Please provide both From Date and To Date"))

#     filters = {
#         "posting_date": ["between", [getdate(payment_from_date), getdate(payment_to_date)]],
#         "credit_points_type": "Redeem Customer Credit Point"
#     }

#     if payment_customer:
#         filters["customer_name"] = payment_customer
#     if sales_invoice:
#         filters["sales_invoice"] = sales_invoice

#     entries = frappe.get_all("Customer Credit Points", filters=filters, fields=["name"])

#     for entry in entries:
#         doc = frappe.get_doc("Customer Credit Points", entry.name)
#         if doc.docstatus == 1:
#             doc.cancel()
#         doc.delete()

#     return {
#         "status": "success",
#         "message": f"{len(entries)} entries deleted"
#     }



import frappe
from ceramic.ceramic.doc_events.sales_invoice import redeem_customer_credit_points
from frappe import _
from frappe.utils import getdate

@frappe.whitelist()
def generate_redeem_credit_points(payment_from_date=None, payment_to_date=None,
                                  payment_customer=None, sales_invoice=None,
                                  doc=None, method=None):

    if doc and method:
        sales_invoice = doc.name

    if not sales_invoice and (not payment_from_date or not payment_to_date):
        frappe.throw(_("Select From/To Date, or pick a Sales Invoice"))

    conditions = ["si.docstatus = 1"]
    if sales_invoice:
        conditions.append(f"si.name = {frappe.db.escape(sales_invoice)}")
    else:
        conditions.append(
            f"si.posting_date BETWEEN {frappe.db.escape(payment_from_date)} AND {frappe.db.escape(payment_to_date)}"
        )
        if payment_customer:
            conditions.append(f"si.customer = {frappe.db.escape(payment_customer)}")

    invoices = frappe.db.sql(f"""
        SELECT 
            si.name AS invoice_name,
            si.apply_for_customer_credit_point,
            si.apply_for_advance_payment_discount,
            si.credit_note_redeem_points
        FROM `tabSales Invoice` si
        WHERE {" AND ".join(conditions)}
    """, as_dict=True)

    if not invoices:
        return {"status": "no_invoices", "created": [], "message": _("No matching Sales Invoices found.")}

    created_ccps = []
    for inv in invoices:
        if not any([inv.apply_for_customer_credit_point,
                    inv.apply_for_advance_payment_discount,
                    inv.credit_note_redeem_points]):
            continue

        exists = frappe.db.exists("Customer Credit Points", {
            "voucher_type": "Sales Invoice",
            "voucher_no": inv.invoice_name,
            "credit_points_type": "Redeem Customer Credit Point"
        })

        if not exists:
            si = frappe.get_doc("Sales Invoice", inv.invoice_name)
            ccp = redeem_customer_credit_points(si)
            # If redeem returns the CCP doc, otherwise fetch latest created
            if hasattr(ccp, "name"):
                created_ccps.append(ccp.name)
            else:
                # fallback: find the CCP just created
                last = frappe.db.sql("""
                    SELECT name FROM `tabCustomer Credit Points`
                    WHERE voucher_type='Sales Invoice'
                      AND voucher_no=%s
                      AND credit_points_type='Redeem Customer Credit Point'
                    ORDER BY creation DESC LIMIT 1
                """, si.name)
                created_ccps.append(last and last[0][0] or "(unknown)")

    return {
        "status": "success",
        "created": created_ccps,
        "message": _("Created CCP entries: ") + ", ".join(created_ccps)
    }

import frappe
from frappe import _
from frappe.utils import getdate

@frappe.whitelist()
def delete_redeem_credit_points(payment_from_date=None, payment_to_date=None,
                                payment_customer=None, sales_invoice=None):

    if not payment_from_date or not payment_to_date:
        frappe.throw(_("Please provide both From Date and To Date"))

    conditions = ["ccp.credit_points_type = 'Redeem Customer Credit Point'",
                  f"ccp.posting_date BETWEEN {frappe.db.escape(payment_from_date)} AND {frappe.db.escape(payment_to_date)}"]
    if payment_customer:
        conditions.append(f"ccp.customer_name = {frappe.db.escape(payment_customer)}")
    if sales_invoice:
        conditions.append(f"ccp.voucher_no = {frappe.db.escape(sales_invoice)}")

    entries = frappe.db.sql(f"""
        SELECT name FROM `tabCustomer Credit Points` ccp
        WHERE {" AND ".join(conditions)}
    """, as_dict=True)

    deleted = []
    for e in entries:
        doc = frappe.get_doc("Customer Credit Points", e.name)
        if doc.docstatus == 1:
            doc.cancel()
        name = doc.name
        doc.delete()
        deleted.append(name)

    return {
        "status": "success",
        "deleted": deleted,
        "message": _("Deleted CCP entries: ") + ", ".join(deleted)
    }
