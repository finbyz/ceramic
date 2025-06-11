
# import frappe
# from frappe.utils import flt

# def execute(filters=None):
#     columns = get_columns()
#     data = get_data(filters)
#     return columns, data

# def get_columns():
#     return [
#         {"label": "Posting Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
#         {"label": "Voucher No", "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 150},
#         {"label": "Voucher Type", "fieldname": "voucher_type", "fieldtype": "Data", "width": 120},
#         {"label": "Credit Type", "fieldname": "credit_points_type", "fieldtype": "Data", "width": 150},
#         {"label": "Customer", "fieldname": "customer_name", "fieldtype": "Link", "options": "Customer", "width": 180},
#         {"label": "In", "fieldname": "credit_in", "fieldtype": "Float", "width": 80},
#         {"label": "Out", "fieldname": "credit_out", "fieldtype": "Float", "width": 80},
#         {"label": "Running Balance", "fieldname": "running_balance", "fieldtype": "Float", "width": 120},
#         {"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 100},
#         {"label": "Sales Head", "fieldname": "sales_head", "fieldtype": "Link", "options": "Sales Person", "width": 150},
#         {"label": "Territory", "fieldname": "territory", "fieldtype": "Data", "width": 120},
#     ]

# def get_data(filters):
#     customer_filter = f" AND ccp.customer_name = '{filters['customer_name']}'" if filters.get("customer_name") else ""
#     company_filter = f" AND ccp.company = '{filters['company']}'" if filters.get("company") else ""
#     from_date = filters.get("from_date")
#     to_date = filters.get("to_date")

#     result = []
#     running_balances = {}

#     # --------- Opening Balance ----------
#     opening_entries = frappe.db.sql(f"""
#         SELECT ccp.customer_name, ccp.credit_points_type, ccp.total_credit_points
#         FROM `tabCustomer Credit Points` ccp
#         WHERE ccp.posting_date < %s AND ccp.docstatus < 2 {customer_filter}
#     """, (from_date,), as_dict=True)

#     opening_balance_map = {}

#     for d in opening_entries:
#         customer = d.customer_name
#         credit_in = 0
#         credit_out = 0
#         if d.credit_points_type == "Redeem Customer Credit Point":
#             credit_out = abs(flt(d.total_credit_points))
#         else:
#             credit_in = flt(d.total_credit_points)

#         opening_balance_map.setdefault(customer, 0)
#         opening_balance_map[customer] += (credit_in - credit_out)

#     for customer, opening_balance in opening_balance_map.items():
#         running_balances[customer] = opening_balance
#         result.append({
#             "posting_date": "",
#             "voucher_no": "",
#             "voucher_type": "",
#             "credit_points_type": "",
#             "customer_name": customer,
#             "credit_in": 0,
#             "credit_out": 0,
#             "running_balance": opening_balance,
#             "status": "Opening Balance",
#             "sales_head": "",
#             "territory": ""
#         })

#     # --------- Main Entries ----------
#     main_entries = frappe.db.sql(f"""
#         SELECT 
#             ccp.posting_date, ccp.voucher_no, ccp.voucher_type, ccp.credit_points_type,
#             ccp.customer_name, ccp.total_credit_points, ccp.docstatus,
#             ccp.sales_head, ccp.territory, pecp.sales_invoice, pecp.posting_date as sales_invoice_date,
#             pecp.payment_allocation, pecp.age, pecp.discount as payment_entry_discount,
#             pecp.credit_points as payment_entry_credit_points,
#             tccp.item_code as turnover_item_code, tccp.item_category as turnover_item_category,
#             tccp.qty as turnover_quantity, tccp.net_rate as turnover_net_rate,
#             tccp.amount as turnover_amount, tccp.discount as turnover_discount,
#             tccp.credit_points as turnover_credit_points,
#             tbci.delivery_note as tiles_breakage_delivery_note, tbci.company as tiles_breakage_company,
#             tbci.item_code as tiles_breakage_item_code, tbci.batch_number as tiles_breakage_batch_number,
#             tbci.total_purchased_qty as tiles_breakage_total_purchased_qty,
#             tbci.total_broken_boxes as tiles_breakage_total_broken_boxes,
#             tbci.excess_broken_boxe as tiles_breakage_excess_broken_boxe,
#             tbci.rate as tiles_breakage_rate, tbci.credit_point as tiles_breakage_credit_point
#         FROM `tabCustomer Credit Points` ccp
#         LEFT JOIN `tabPayment Entry Item Customer Credit Points` pecp ON ccp.name = pecp.parent
#         LEFT JOIN `tabTurnover Customer Credit Points` tccp ON ccp.name = tccp.parent
#         LEFT JOIN `tabTiles Breakage Claims Items` tbci ON ccp.name = tbci.parent
#         WHERE ccp.posting_date BETWEEN %s AND %s AND ccp.docstatus < 2 {customer_filter} {company_filter}
        
#         """, (from_date, to_date), as_dict=True)
# # ORDER BY ccp.customer_name, ccp.posting_date, ccp.creation
#     for d in main_entries:
#         customer = d.customer_name
#         credit_in = 0
#         credit_out = 0

#         if d.credit_points_type == "Redeem Customer Credit Point":
#             credit_out = abs(flt(d.total_credit_points))
#         else:
#             credit_in = flt(d.total_credit_points)

#         running_balances.setdefault(customer, 0)
#         running_balances[customer] += (credit_in - credit_out)

#         status = "Draft" if d.docstatus == 0 else "Submitted" if d.docstatus == 1 else "Cancelled"

#         row = {
#             "posting_date": d.posting_date,
#             "voucher_no": d.voucher_no,
#             "voucher_type": d.voucher_type,
#             "credit_points_type": d.credit_points_type,
#             "customer_name": customer,
#             "credit_in": credit_in,
#             "credit_out": credit_out,
#             "running_balance": running_balances[customer],
#             "status": status,
#             "sales_head": d.sales_head,
#             "territory": d.territory
#         }

#         # Include all child fields 
#         row.update({
#             "sales_invoice": d.sales_invoice,
#             "sales_invoice_date": d.sales_invoice_date,
#             "payment_allocation": d.payment_allocation,
#             "age": d.age,
#             "payment_entry_discount": d.payment_entry_discount,
#             "payment_entry_credit_points": d.payment_entry_credit_points,
#             "turnover_item_code": d.turnover_item_code,
#             "turnover_item_category": d.turnover_item_category,
#             "turnover_quantity": d.turnover_quantity,
#             "turnover_net_rate": d.turnover_net_rate,
#             "turnover_amount": d.turnover_amount,
#             "turnover_discount": d.turnover_discount,
#             "turnover_credit_points": d.turnover_credit_points,
#             "tiles_breakage_delivery_note": d.tiles_breakage_delivery_note,
#             "tiles_breakage_company": d.tiles_breakage_company,
#             "tiles_breakage_item_code": d.tiles_breakage_item_code,
#             "tiles_breakage_batch_number": d.tiles_breakage_batch_number,
#             "tiles_breakage_total_purchased_qty": d.tiles_breakage_total_purchased_qty,
#             "tiles_breakage_total_broken_boxes": d.tiles_breakage_total_broken_boxes,
#             "tiles_breakage_excess_broken_boxe": d.tiles_breakage_excess_broken_boxe,
#             "tiles_breakage_rate": d.tiles_breakage_rate,
#             "tiles_breakage_credit_point": d.tiles_breakage_credit_point
#         })

#         result.append(row)

#     # --------- Closing Balance ----------
#     for customer, balance in running_balances.items():
#         result.append({
#             "posting_date": "",
#             "voucher_no": "",
#             "voucher_type": "",
#             "credit_points_type": "",
#             "customer_name": customer,
#             "credit_in": 0,
#             "credit_out": 0,
#             "running_balance": balance,
#             "status": "Closing Balance",
#             "sales_head": "",
#             "territory": ""
#         })
#     # frappe.msgprint(str(result))
#     return result

import frappe
from frappe.utils import flt, getdate
from datetime import date

def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    return columns, data

def get_columns():
    return [
        # {"label": "", "fieldname": "name", "fieldtype": "Data", "width": 200},
        {"label": "Custome Credit Point ID", "fieldname": "name", "fieldtype": "Link", "options": "Customer Credit Points", "width": 100},
        {"label": "Posting Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": "Voucher Posting Date", "fieldname": "date", "fieldtype": "Date", "width": 120},
        {"label": "Voucher No", "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 150},
        {"label": "Voucher Type", "fieldname": "voucher_type", "fieldtype": "Data", "width": 120},
        {"label": "Credit Type", "fieldname": "credit_points_type", "fieldtype": "Data", "width": 150},
        {"label": "Customer", "fieldname": "customer_name", "fieldtype": "Link", "options": "Customer", "width": 180},
        {"label": "In", "fieldname": "credit_in", "fieldtype": "Float", "width": 80},
        {"label": "Out", "fieldname": "credit_out", "fieldtype": "Float", "width": 80},
        {"label": "Running Balance", "fieldname": "running_balance", "fieldtype": "Float", "width": 120},
        {"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 100},
        {"label": "Sales Head", "fieldname": "sales_head", "fieldtype": "Link", "options": "Sales Person", "width": 150},
        {"label": "Territory", "fieldname": "territory", "fieldtype": "Data", "width": 120},
    ]
def get_data(filters):
    customer_filter = f" AND ccp.customer_name = '{filters['customer_name']}'" if filters.get("customer_name") else ""
    company_filter = f" AND ccp.company = '{filters['company']}'" if filters.get("company") else ""
    from_date = getdate(filters.get("from_date"))
    to_date = getdate(filters.get("to_date"))

    running_balances = {}

    opening_rows = []
    main_rows = []
    closing_rows = []

    # --------- Opening Balance ----------
    opening_entries = frappe.db.sql(f"""
        SELECT ccp.customer_name, ccp.credit_points_type, ccp.total_credit_points, ccp.posting_date
        FROM `tabCustomer Credit Points` ccp
        WHERE ccp.docstatus < 2 {customer_filter} {company_filter}
    """, as_dict=True)

    opening_balance_map = {}

    for d in opening_entries:
        if getdate(d.posting_date) < from_date:
            customer = d.customer_name
            credit_in = 0
            credit_out = 0
            if d.credit_points_type == "Redeem Customer Credit Point":
                credit_out = abs(flt(d.total_credit_points))
            else:
                credit_in = flt(d.total_credit_points)

            opening_balance_map.setdefault(customer, 0)
            opening_balance_map[customer] += (credit_in - credit_out)

    for customer, opening_balance in opening_balance_map.items():
        running_balances[customer] = opening_balance
        opening_rows.append({
            "name": "",
            "posting_date": "",
            "date": "",
            "voucher_no": "",
            "voucher_type": "",
            "credit_points_type": "",
            "customer_name": customer,
            "credit_in": 0,
            "credit_out": 0,
            "running_balance": opening_balance,
            "status": "Opening Balance",
            "sales_head": "",
            "territory": ""
        })

    # --------- Main Entries ----------
    order_by = "ccp.posting_date, ccp.date" if filters.get("sorting_with_voucher_posting_date") else "ccp.date"
    
    main_entries = frappe.db.sql(f"""
        SELECT 
            ccp.posting_date, ccp.voucher_no, ccp.voucher_type, ccp.credit_points_type,
            ccp.customer_name, ccp.total_credit_points, ccp.docstatus, ccp.date, ccp.name,
            ccp.sales_head, ccp.territory
        FROM `tabCustomer Credit Points` ccp
        WHERE ccp.posting_date BETWEEN %s AND %s AND ccp.docstatus < 2 {customer_filter} {company_filter}
        ORDER BY {order_by}
    """, (from_date, to_date), as_dict=True)

    for d in main_entries:
        customer = d.customer_name
        credit_in = 0
        credit_out = 0

        if d.credit_points_type == "Redeem Customer Credit Point":
            credit_out = abs(flt(d.total_credit_points))
        else:
            credit_in = flt(d.total_credit_points)

        running_balances.setdefault(customer, 0)
        running_balances[customer] += (credit_in - credit_out)

        status = "Draft" if d.docstatus == 0 else "Submitted" if d.docstatus == 1 else "Cancelled"

        main_rows.append({
            "name": d.name,
            "posting_date": d.posting_date,
            "date": d.date,
            "voucher_no": d.voucher_no,
            "voucher_type": d.voucher_type,
            "credit_points_type": d.credit_points_type,
            "customer_name": customer,
            "credit_in": credit_in,
            "credit_out": credit_out,
            "running_balance": running_balances[customer],
            "status": status,
            "sales_head": d.sales_head,
            "territory": d.territory,
        })

    # --------- Closing Balance ----------
    for customer, balance in running_balances.items():
        closing_rows.append({
            "name": "",
            "posting_date": "",
            "date": "",
            "voucher_no": "",
            "voucher_type": "",
            "credit_points_type": "",
            "customer_name": customer,
            "credit_in": 0,
            "credit_out": 0,
            "running_balance": balance,
            "status": "Closing Balance",
            "sales_head": "",
            "territory": ""
        })

    # Combine all rows: Opening → Main → Closing
    result = opening_rows + main_rows + closing_rows

    return result