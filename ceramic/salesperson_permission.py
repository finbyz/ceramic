

import frappe
import json






@frappe.whitelist()
def validate_party_for_salesperson(party: str, salespersons) -> bool:
    """
    Returns True only if `party` (Customer) is assigned
    to at least one of the given salespersons.
    """
    if isinstance(salespersons, str):
        salespersons = json.loads(salespersons)

    if not salespersons:
        return False

    is_linked = frappe.db.exists(
        "Sales Team",
        {
            "parent": party,
            "parenttype": "Customer",
            "sales_person": ["in", salespersons],
        },
    )
    return bool(is_linked)


@frappe.whitelist()
def get_parties_for_salesperson(doctype, txt, searchfield, start, page_len, filters):
    """
    Reusable link query for Party filter across all reports.
    Point any report's get_query here.
    """
    frappe.log_error(f"Filters received in get_parties_for_salesperson: {filters}", "get_parties_for_salesperson")
    if isinstance(filters, str):
        try:
            filters = json.loads(filters)
        except Exception:
            filters = {}

    salespersons = filters.get("salespersons", [])
    if isinstance(salespersons, str):
        try:
            salespersons = json.loads(salespersons)
        except Exception:
            salespersons = [salespersons]

    if not salespersons:
        return []

    escaped_sps = ", ".join([frappe.db.escape(sp) for sp in salespersons])

    result = frappe.db.sql("""
        SELECT DISTINCT
            c.name,
            c.customer_name,
            c.customer_group,
            c.territory
        FROM `tabCustomer` c
        INNER JOIN `tabSales Team` st
            ON st.parent = c.name
            AND st.parenttype = 'Customer'
        WHERE st.sales_person IN ({sps})
          AND c.disabled = 0
          AND (
              c.name LIKE %(txt)s
              OR c.customer_name LIKE %(txt)s
          )
        ORDER BY c.customer_name ASC
        LIMIT %(start)s, %(page_len)s
    """.format(sps=escaped_sps), {
        "txt": f"%{txt}%",
        "start": int(start),
        "page_len": int(page_len),
    })

    return result