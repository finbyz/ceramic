import frappe
from frappe.utils import getdate, add_days, formatdate

def get_data(filters):
    # Set default dates if not provided: last 7 days
    if not filters.get("from_date"):
        filters["from_date"] = formatdate(add_days(getdate(), -7))
    if not filters.get("to_date"):
        filters["to_date"] = formatdate(getdate())

    customer_name = filters.get("customer_name")
    credit_points_type = filters.get("credit_points_type")
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    # Fetch parent Customer Credit Points entries matching filters
    parent_filters = {
        "posting_date": ["between", (from_date, to_date)]
    }
    if customer_name:
        parent_filters["customer_name"] = customer_name
    if credit_points_type:
        parent_filters["credit_points_type"] = credit_points_type

    parent_entries = frappe.get_all(
        "Customer Credit Points",
        filters=parent_filters,
        fields=["name", "customer_name", "posting_date", "credit_points_type"]
    )

    data = []
    totals = {
        "payment_allocation": 0,
        "credit_points": 0,
        "discount": 0,
        "amount": 0
    }

    # For each parent, get child table entries (assuming child table is "payment_entry_item_customer_credit_points")
    for parent in parent_entries:
        child_rows = frappe.get_all(
            "Payment Entry Item Customer Credit Points",
            filters={"parent": parent.name},
            fields=[
                "sales_invoice",
                "posting_date",
                "advance_payment",
                "payment_allocation",
                "age",
                "discount",
                "amount",
                "credit_points"
            ]
        )
        for row in child_rows:
            data.append({
                "customer_name": parent.customer_name,
                "credit_points_type": parent.credit_points_type,
                "posting_date": parent.posting_date,
                "sales_invoice": row.sales_invoice,
                "child_posting_date": row.posting_date,
                "advance_payment": row.advance_payment,
                "payment_allocation": row.payment_allocation,
                "age": row.age,
                "discount": row.discount,
                "amount": row.amount,
                "credit_points": row.credit_points,
            })

            totals["payment_allocation"] += row.payment_allocation or 0
            totals["credit_points"] += row.credit_points or 0
            totals["discount"] += row.discount or 0
            totals["amount"] += row.amount or 0

    # Add a totals row at the end
    data.append({
        "customer_name": "Total",
        "credit_points_type": "",
        "posting_date": "",
        "sales_invoice": "",
        "child_posting_date": "",
        "advance_payment": "",
        "payment_allocation": totals["payment_allocation"],
        "age": "",
        "discount": totals["discount"],
        "amount": totals["amount"],
        "credit_points": totals["credit_points"],
    })

    return data

def execute(filters=None):
    if not filters:
        filters = {}

    columns = [
        {"fieldname": "customer_name", "label": "Customer", "fieldtype": "Data", "width": 150},
        {"fieldname": "credit_points_type", "label": "Credit Points Type", "fieldtype": "Data", "width": 130},
        {"fieldname": "posting_date", "label": "Posting Date", "fieldtype": "Date", "width": 100},
        {"fieldname": "sales_invoice", "label": "Sales Invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 130},
        {"fieldname": "child_posting_date", "label": "Child Posting Date", "fieldtype": "Date", "width": 100},
        {"fieldname": "advance_payment", "label": "Advance Payment", "fieldtype": "Currency", "width": 120},
        {"fieldname": "payment_allocation", "label": "Payment Allocation", "fieldtype": "Currency", "width": 120},
        {"fieldname": "age", "label": "Age (Days)", "fieldtype": "Int", "width": 90},
        {"fieldname": "discount", "label": "Discount %", "fieldtype": "Percent", "width": 90},
        {"fieldname": "amount", "label": "Credit Point Amount", "fieldtype": "Currency", "width": 120},
        {"fieldname": "credit_points", "label": "Net Credit Points", "fieldtype": "Currency", "width": 120},
    ]

    data = get_data(filters)

    return columns, data
