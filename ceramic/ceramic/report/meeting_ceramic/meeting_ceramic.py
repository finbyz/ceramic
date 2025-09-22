# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.utils.nestedset import get_descendants_of


def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)

    # --- Calculate Average Meeting time ---#
    avg_minutes = 0
    if data:
        total_minutes = sum([d.get("duration") or 0 for d in data])
        avg_minutes = round(total_minutes / len(data))

        hours = avg_minutes // 60
        minutes = avg_minutes % 60
        avg_formatted = f"{hours} hr {minutes} min" if hours else f"{minutes} min"

        # --- Count by party type (Customer, Lead, Supplier) ---
        customer_count = sum(1 for d in data if d.get(
            "party_type") == "Customer")
        lead_count = sum(1 for d in data if d.get("party_type") == "Lead")
        supplier_count = sum(1 for d in data if d.get(
            "party_type") == "Supplier")

        report_summary = [
            {
                "value": avg_formatted,
                "indicator": "Blue",
                "label": "Average Meeting Time",
                "datatype": "Data"
            },
            {
                "value": customer_count,
                "indicator": "Green",
                "label": "Customer Meetings",
                "datatype": "Int"
            },
            {
                "value": lead_count,
                "indicator": "Orange",
                "label": "Lead Meetings",
                "datatype": "Int"
            },
            {
                "value": supplier_count,
                "indicator": "Red",
                "label": "Supplier Meetings",
                "datatype": "Int"
            }

        ]

        return columns, data, {"report_summary": report_summary}
    else:
        report_summary = [
            {
                "value": "No Data Available",
                "indicator": "Blue",
                "label": "Average Meeting Time",
                "datatype": "Data"
            }

        ]
        return columns, data, {"report_summary": report_summary}


def get_columns():
    return [
        {"label": "Meeting ID", "fieldname": "name",
            "fieldtype": "Link", "options": "Meeting", "width": 150},
        {"label": "Party Type", "fieldname": "party_type",
            "fieldtype": "Data", "width": 120},
        {"label": "Party", "fieldname": "party",
            "fieldtype": "Data", "width": 200},
        {"label": "Party Name", "fieldname": "company_name",
            "fieldtype": "Data", "width": 200},
        {"label": "Purpose", "fieldname": "purpose",
            "fieldtype": "Data", "width": 200},
        {"label": "Sales Person", "fieldname": "sales_person",
            "fieldtype": "Data", "width": 180},
        {"label": "Meeting Date", "fieldname": "meeting_date",
            "fieldtype": "Date", "width": 120},
        {"label": "Duration", "fieldname": "duration_str",
            "fieldtype": "Data", "width": 150},
        {"label": "Discussion", "fieldname": "discussion",
            "fieldtype": "Text", "width": 300},
        {"label": "Contact Person", "fieldname": "contact_person",
            "fieldtype": "Data", "width": 180},
        {"label": "Phone No", "fieldname": "phone_no",
            "fieldtype": "Data", "width": 150},
        # {"label": "Territory", "fieldname": "territory",
        #     "fieldtype": "Link", "options": "Territory", "width": 150},
        # {"label": "From", "fieldname": "meeting_from", "fieldtype": "Datetime", "width": 180},
        # {"label": "To", "fieldname": "meeting_to", "fieldtype": "Datetime", "width": 180},
        # {"label": "Start Location", "fieldname": "meeting_start_location",
        #     "fieldtype": "Data", "width": 250},
        # {"label": "End Location", "fieldname": "meeting_end_location",
        #     "fieldtype": "Data", "width": 250},
    ]


def get_data(filters):
    conditions = ""
    values = {}

    if filters.get("from_date") and filters.get("to_date"):
        conditions += " AND m.meeting_date BETWEEN %(from_date)s AND %(to_date)s"
        values.update({
            "from_date": filters["from_date"],
            "to_date": filters["to_date"]
        })

    if filters.get("sales_person"):
        conditions += " AND m.sales_person = %(sales_person)s"
        values["sales_person"] = filters["sales_person"]
    else:
        # Auto restrict to logged-in user's sales person and descendants
        user = frappe.session.user
        root_sales_person = frappe.db.get_value(
            "Sales Person", {"user": user}, "name")

        if root_sales_person:
            descendants = get_descendants(root_sales_person)

            # Add an IN condition
            conditions += " AND m.sales_person in %(sales_persons)s"
            values["sales_persons"] = tuple(descendants) or ("",)

    if filters.get("territory"):
        territory_list = get_descendants_of("Territory", filters["territory"])
        if territory_list:
            conditions += " AND m.territory IN %(territory_list)s"
            values["territory_list"] = tuple(territory_list)

    if filters.get("party_type"):
        conditions += " AND m.party_type = %(party_type)s"
        values["party_type"] = filters["party_type"]

    if filters.get("party"):
        conditions += " AND m.party = %(party)s"
        values["party"] = filters["party"]
    # Base query
    query = f"""
        SELECT
            m.name,
            m.party_type,
            m.party,
            m.company_name,
            m.purpose,
            m.territory,
            m.sales_person,
            m.meeting_date,
            m.meeting_from,
            m.meeting_to,
            m.contact_person,
            TIMESTAMPDIFF(MINUTE, m.meeting_from, m.meeting_to) as duration,
            m.phone_no,
            m.meeting_start_location,
            m.meeting_end_location,
            m.longitude_start,
            m.longitude_end,
            m.latitude_start,
            m.latitude_end,
            m.discussion
        FROM `tabMeeting` m
        WHERE m.docstatus < 2 {conditions}
    """

    # Apply grouping
    if filters.get("group_by") == "Sales Person":
        query += " ORDER BY m.sales_person, m.meeting_date DESC"
    else:
        query += " ORDER BY m.meeting_date DESC"

    data = frappe.db.sql(query, values, as_dict=True)

    for d in data:
        if d.get("duration") is not None:
            hours = d["duration"] // 60
            minutes = d["duration"] % 60
            if hours > 0:
                d["duration_str"] = f"{hours} hr {minutes} min"
            else:
                d["duration_str"] = f"{minutes} min"
    return data


@frappe.whitelist()
def party_query(doctype, txt, searchfield, start, page_len, filters=None):
    txt = txt or ""
    filters = filters or {}
    party_type = filters.get("party_type")

    results = []

    if party_type == "Lead":
        # Search in lead_name
        items = frappe.get_all(
            "Lead",
            filters={"lead_name": ["like", f"%{txt}%"]},
            fields=["name", "lead_name"],
            limit_page_length=20
        )
        results = [[item["name"], item["lead_name"]] for item in items]

    elif party_type == "Customer":
        # Search in name
        items = frappe.get_all(
            "Customer",
            filters={"name": ["like", f"%{txt}%"]},
            fields=["name", "customer_name"],
            limit_page_length=20
        )
        results = [[item["name"], item["customer_name"]] for item in items]
    else:
        # party_type not selected, include both Customer and Lead
        customers = frappe.get_all(
            "Customer",
            filters={"name": ["like", f"%{txt}%"]},
            fields=["name", "customer_name"],
            limit_page_length=10
        )
        leads = frappe.get_all(
            "Lead",
            filters={"lead_name": ["like", f"%{txt}%"]},
            fields=["name", "lead_name"],
            limit_page_length=10
        )
        results = (
            [[c["name"], c["customer_name"]] for c in customers] +
            [[l["name"], l["lead_name"]] for l in leads]
        )

    return results


@frappe.whitelist()
def get_sales_persons(doctype, txt, searchfield, start, page_len, filters):
    user = frappe.session.user
    root_sales_person = frappe.db.get_value(
        "User Permission", {"user": "frappe.erpnext+kaushik.dl@gmail.com", "allow": "Sales Person"}, "for_value")
    frappe.throw(root_sales_person)
    if not root_sales_person:
        return []

    # get all descendants
    descendants = get_descendants(root_sales_person)

    # filter by search text
    return [(d,) for d in descendants if txt.lower() in d.lower()]


def get_descendants(sales_person):
    """Recursively fetch all child sales persons"""
    names = [sales_person]

    children = frappe.get_all(
        "Sales Person",
        filters={"parent_sales_person": sales_person},
        pluck="name"
    )

    for child in children:
        names.extend(get_descendants(child))

    return names
