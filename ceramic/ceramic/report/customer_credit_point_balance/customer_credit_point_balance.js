// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Customer Credit Point Balance"] = {
	"filters": [
    {
        "fieldname": "company",
        "label": "Company",
        "fieldtype": "Link",
        "options": "Company",
    },
    {
        "fieldname": "from_date",
        "label": "From Date",
        "fieldtype": "Date",
        "default": frappe.datetime.month_start()
    },
    {
        "fieldname": "to_date",
        "label": "To Date",
        "fieldtype": "Date",
        "default": frappe.datetime.month_end()
    },
     {
        "fieldname": "customer_name",
        "label": "Customer",
        "fieldtype": "Link",
        "options": "Customer",
        "reqd": 1,
    },
    {
        "fieldname": "print_with_item",
        "label": "Print with Item",
        "fieldtype": "Check"
    }
]

};
