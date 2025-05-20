import frappe
from frappe.utils import getdate, today, add_days

def execute(filters=None):
    if not filters:
        filters = {}

    from_date = filters.get("from_date") or add_days(today(), -7)
    to_date = filters.get("to_date") or today()
    customer_name = filters.get("customer_name")
    credit_points_type = filters.get("credit_points_type")

    columns = get_columns()
    data = []

    # Build SQL conditions
    conditions = "ccp.date BETWEEN %(from_date)s AND %(to_date)s"
    if customer_name:
        conditions += " AND ccp.customer_name = %(customer_name)s"
    if credit_points_type:
        conditions += " AND ccp.credit_points_type = %(credit_points_type)s"

    # Fetch parent documents
    parent_docs = frappe.db.sql("""
        SELECT 
            name, date, customer_name, credit_points_type,
            COALESCE(redeemed_cn_amount, 0) AS redeemed_cn_amount,
            COALESCE(total_credit_points, 0) AS total_credit_points,
            COALESCE(net_credit_points, 0) AS net_credit_points
        FROM `tabCustomer Credit Points` ccp
        WHERE {conditions}
        ORDER BY ccp.date ASC
    """.format(conditions=conditions), {
        "from_date": from_date,
        "to_date": to_date,
        "customer_name": customer_name,
        "credit_points_type": credit_points_type
    }, as_dict=True)

    # Track totals
    total_credit = 0
    total_redeemed = 0
    total_net = 0

    for doc in parent_docs:
        data.append([
            doc.name,
            doc.date,
            doc.customer_name,
            doc.credit_points_type,
            doc.total_credit_points,
            doc.redeemed_cn_amount,
            doc.net_credit_points
        ])

        total_credit += doc.total_credit_points
        total_redeemed += doc.redeemed_cn_amount
        total_net += doc.net_credit_points

    # Add totals row
    data.append([
        "", "", "", "<b>Total</b>",
        total_credit,
        total_redeemed,
        total_net
    ])

    return columns, data

def get_columns():
    return [
        {"label": "Document", "fieldname": "document", "fieldtype": "Link", "options": "Customer Credit Points", "width": 140},
        {"label": "Date", "fieldname": "date", "fieldtype": "Date", "width": 100},
        {"label": "Customer", "fieldname": "customer_name", "fieldtype": "Link", "options": "Customer", "width": 180},
        {"label": "Entry Type", "fieldname": "credit_points_type", "fieldtype": "Data", "width": 160},
        {"label": "Total Credit Points", "fieldname": "total_credit_points", "fieldtype": "Float", "width": 150},
        {"label": "Redeemed CN Amount", "fieldname": "redeemed_cn_amount", "fieldtype": "Currency", "width": 160},
        {"label": "Net Credit Points", "fieldname": "net_credit_points", "fieldtype": "Float", "width": 150},
    ]
