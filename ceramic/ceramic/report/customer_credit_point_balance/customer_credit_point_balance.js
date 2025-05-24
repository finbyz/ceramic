// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Customer Credit Point Balance"] = {
	"filters": [
    {
        "fieldname": "customer_name",
        "label": "Customer",
        "fieldtype": "Link",
        "options": "Customer"
    },
    {
        "fieldname": "from_date",
        "label": "From Date",
        "fieldtype": "Date"
    },
    {
        "fieldname": "to_date",
        "label": "To Date",
        "fieldtype": "Date"
    },
    {
        "fieldname": "print_with_item",
        "label": "Print with Item",
        "fieldtype": "Check"
    }
]

};
