# # Copyright (c) 2025, Finbyz and contributors
# # For license information, please see license.txt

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
#     conditions = ""
#     if filters.get("customer_name"):
#         conditions += f" AND customer_name = '{filters['customer_name']}'"
#     if filters.get("from_date"):
#         conditions += f" AND posting_date >= '{filters['from_date']}'"
#     if filters.get("to_date"):
#         conditions += f" AND posting_date <= '{filters['to_date']}'"

#     # Fetch all records, including draft, submitted, and cancelled
#     entries = frappe.db.sql(f"""
#         SELECT 
#             posting_date, voucher_no, voucher_type, credit_points_type,
#             customer_name, total_credit_points, docstatus,
#             sales_head, territory
#         FROM `tabCustomer Credit Points`
#         WHERE 1=1 {conditions}
#         ORDER BY customer_name, posting_date, creation
#     """, as_dict=True)

#     running_balances = {}
#     result = []

#     for d in entries:
#         customer = d.customer_name
#         credit_in = 0
#         credit_out = 0

#         if d.credit_points_type == "Redeem Customer Credit Point":
#             credit_out = abs(flt(d.total_credit_points))  # Ensure it's positive and subtract
#         else:
#             credit_in = flt(d.total_credit_points)

#         running_balances.setdefault(customer, 0)
#         running_balances[customer] += (credit_in - credit_out)

#         # Determine human-readable docstatus
#         status = "Draft" if d.docstatus == 0 else "Submitted" if d.docstatus == 1 else "Cancelled"

#         result.append({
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
#         })

#     return result

# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt

def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    return columns, data

def get_columns():
    return [
        {"label": "Posting Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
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
    customer_filter = f" AND customer_name = '{filters['customer_name']}'" if filters.get("customer_name") else ""
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    result = []
    running_balances = {}

    # --------- Get Opening Balance -------------
    opening_entries = frappe.db.sql(f"""
        SELECT customer_name, credit_points_type, total_credit_points
        FROM `tabCustomer Credit Points`
        WHERE posting_date < %s AND docstatus < 2 {customer_filter}
    """, (from_date,), as_dict=True)

    opening_balance_map = {}

    for d in opening_entries:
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
        result.append({
            "posting_date": "",
            "voucher_no": "",
            "voucher_type": "",
            "credit_points_type": "",
            "customer_name": "Opening Balance",
            "credit_in": 0,
            "credit_out": 0,
            "running_balance": opening_balance,
            "status": "",
            "sales_head": "",
            "territory": ""
        })

    # --------- Get Entries in Range -------------
    main_entries = frappe.db.sql(f"""
        SELECT 
            posting_date, voucher_no, voucher_type, credit_points_type,
            customer_name, total_credit_points, docstatus,
            sales_head, territory
        FROM `tabCustomer Credit Points`
        WHERE posting_date BETWEEN %s AND %s AND docstatus < 2 {customer_filter}
        ORDER BY customer_name, posting_date, creation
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

        result.append({
            "posting_date": d.posting_date,
            "voucher_no": d.voucher_no,
            "voucher_type": d.voucher_type,
            "credit_points_type": d.credit_points_type,
            "customer_name": customer,
            "credit_in": credit_in,
            "credit_out": credit_out,
            "running_balance": running_balances[customer],
            "status": status,
            "sales_head": d.sales_head,
            "territory": d.territory
        })

    # --------- Add Closing Balance Row ----------
    for customer, balance in running_balances.items():
        result.append({
            "posting_date": "",
            "voucher_no": "",
            "voucher_type": "",
            "credit_points_type": "",
            "customer_name": "Closing Balance",
            "credit_in": 0,
            "credit_out": 0,
            "running_balance": balance,
            "status": "",
            "sales_head": "",
            "territory": ""
        })

    return result
