// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Customer Credit Points Ledeger"] = {
	filters: [
        {
			"fieldname": "from_date",
			"label": "From Date",
			"fieldtype": "Date",
			"default": "Today - 7 days"
		},
		{
			"fieldname": "to_date",
			"label": "To Date",
			"fieldtype": "Date",
			"default": "Today"
		},
        {
            fieldname: "customer_name",
            label: "Customer",
            fieldtype: "Link",
            options: "Customer"
        },
		{
			fieldname: "entry_type",
			label: "Entry Type",
			fieldtype: "Select",
			options: "\nTurnover\nPayment Entry\nBreakage Claims",
			default: "",
			reqd: 0
		}

    ]
};
