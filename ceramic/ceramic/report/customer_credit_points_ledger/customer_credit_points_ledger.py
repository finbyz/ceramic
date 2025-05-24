# import frappe
# from frappe.utils import getdate, today, add_days

# def execute(filters=None):
#     if not filters:
#         filters = {}

#     from_date = filters.get("from_date") or add_days(today(), -7)
#     to_date = filters.get("to_date") or today()
#     customer_name = filters.get("customer_name")
#     credit_points_type = filters.get("credit_points_type")

#     columns = get_columns()
#     data = []

#     # Build SQL conditions
#     conditions = "ccp.date BETWEEN %(from_date)s AND %(to_date)s"
#     if customer_name:
#         conditions += " AND ccp.customer_name = %(customer_name)s"
#     if credit_points_type:
#         conditions += " AND ccp.credit_points_type = %(credit_points_type)s"

#     # Fetch parent documents
#     parent_docs = frappe.db.sql("""
#         SELECT 
#             name, date, customer_name, credit_points_type,
#             COALESCE(total_credit_points, 0) AS total_credit_points
#         FROM `tabCustomer Credit Points` ccp
#         WHERE {conditions}
#         ORDER BY ccp.date ASC
#     """.format(conditions=conditions), {
#         "from_date": from_date,
#         "to_date": to_date,
#         "customer_name": customer_name,
#         "credit_points_type": credit_points_type
#     }, as_dict=True)

#     # Track totals
#     total_credit = 0
#     # total_redeemed = 0
#     # total_net = 0

#     for doc in parent_docs:
#         data.append([
#             doc.name,
#             doc.date,
#             doc.customer_name,
#             doc.credit_points_type,
#             doc.total_credit_points,
#             # doc.redeemed_cn_amount,
#             # doc.net_credit_points
#         ])

#         total_credit += doc.total_credit_points
#         # total_redeemed += doc.redeemed_cn_amount
#         # total_net += doc.net_credit_points

#     # Add totals row
#     data.append([
#         "", "", "", "<b>Total</b>",
#         total_credit,
#         # total_redeemed,
#         # total_net
#     ])

#     return columns, data

# def get_columns():
#     return [
#         {"label": "Document", "fieldname": "document", "fieldtype": "Link", "options": "Customer Credit Points", "width": 140},
#         {"label": "Date", "fieldname": "date", "fieldtype": "Date", "width": 100},
#         {"label": "Customer", "fieldname": "customer_name", "fieldtype": "Link", "options": "Customer", "width": 180},
#         {"label": "Entry Type", "fieldname": "credit_points_type", "fieldtype": "Data", "width": 160},
#         {"label": "Total Credit Points", "fieldname": "total_credit_points", "fieldtype": "Float", "width": 150},
#         # {"label": "Redeemed CN Amount", "fieldname": "redeemed_cn_amount", "fieldtype": "Currency", "width": 160},
#         # {"label": "Net Credit Points", "fieldname": "net_credit_points", "fieldtype": "Float", "width": 150},
#     ]


import frappe

def execute(filters=None):
    columns = get_columns()
    data = get_data(filters or {})
    totals = get_totals(data)
    if totals:
        data.append(totals)
    return columns, data

def get_columns():
    return [
        {"fieldname": "posting_date", "label": "Posting Date", "fieldtype": "Date", "width": 100},
        {"fieldname": "customer_name", "label": "Customer", "fieldtype": "Link", "options": "Customer", "width": 200},
        {"fieldname": "voucher_type", "label": "Voucher Type", "fieldtype": "Data", "width": 150},
        {"fieldname": "voucher_no", "label": "Voucher No", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 180},
        {"fieldname": "sales_invoice", "label": "Sales Invoice / Ref", "fieldtype": "Link", "options": "Sales Invoice", "width": 180},
        {"fieldname": "paid_amount", "label": "Paid Amount", "fieldtype": "Currency", "width": 120},
        {"fieldname": "discount", "label": "Discount %", "fieldtype": "Float", "width": 100},
        {"fieldname": "credit_points", "label": "Credit Points", "fieldtype": "Float", "width": 130},
        # {"fieldname": "total_credit_points", "label": "Total Credit Points", "fieldtype": "Float", "width": 150},
    ]

def get_data(filters):
    conditions = {}

    if filters.get("from_date") and filters.get("to_date"):
        conditions["posting_date"] = ["between", [filters["from_date"], filters["to_date"]]]
    elif filters.get("from_date"):
        conditions["posting_date"] = [">=", filters["from_date"]]
    elif filters.get("to_date"):
        conditions["posting_date"] = ["<=", filters["to_date"]]

    if filters.get("customer_name"):
        conditions["customer_name"] = filters["customer_name"]

    if filters.get("credit_points_type"):
        conditions["credit_points_type"] = filters["credit_points_type"]

    credit_docs = frappe.get_all(
        "Customer Credit Points", 
        filters=conditions,
        fields=["name", "posting_date", "customer_name", "credit_points_type", "voucher_type", "voucher_no", "paid_amount", "total_credit_points"]
    )

    data = []

    for doc in credit_docs:
        child_entries = []

        if doc.credit_points_type == "Payment Terms Discount":
            child_entries = frappe.get_all(
                "Payment Entry Item Customer Credit Points", 
                filters={"parent": doc.name}, 
                fields=["sales_invoice", "discount", "credit_points"]
            )
        elif doc.credit_points_type == "Turnover Discount":
            child_entries = frappe.get_all(
                "Turnover Customer Credit Points", 
                filters={"parent": doc.name}, 
                fields=["item_code as sales_invoice", "discount", "credit_points"]
            )
        elif doc.credit_points_type == "Tiles Breakage Claims":
            child_entries = frappe.get_all(
                "Tiles Breakage Claims Items", 
                filters={"parent": doc.name}, 
                fields=["delivery_note as sales_invoice", "credit_point as credit_points"]
            )
        else:
            # Redeem or unknown
            child_entries = [{
                "sales_invoice": None,
                "discount": 0,
                "credit_points": doc.total_credit_points or 0
            }]

        for child in child_entries:
            data.append({
                "posting_date": doc.posting_date,
                "customer_name": doc.customer_name,
                "credit_points_type": doc.credit_points_type,
                "voucher_type": doc.voucher_type,
                "voucher_no": doc.voucher_no,
                "sales_invoice": child.get("sales_invoice"),
                "paid_amount": doc.paid_amount,
                "discount": child.get("discount", 0),
                "credit_points": child.get("credit_points", 0),
                "total_credit_points": doc.total_credit_points
            })

    return data

def get_totals(data):
    if not data:
        return None

    total_paid = sum(row.get("paid_amount", 0) or 0 for row in data)
    total_cp = sum(row.get("credit_points", 0) or 0 for row in data)
    # total_total_cp = sum(row.get("total_credit_points", 0) or 0 for row in data)

    return {
        "posting_date": "",
        "customer_name": "Grand Total",
        "credit_points_type": "",
        "voucher_type": "",
        "voucher_no": "",
        "sales_invoice": "",
        "paid_amount": total_paid,
        "discount": "",
        "credit_points": total_cp,
        # "total_credit_points": total_total_cp
    }
