// Copyright (c) 2026, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Quick Party Ledger Ceramic v2"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1,
			get_query: () => {
				var company = frappe.query_report.get_filter_value('company');
				return {
					filters: {
						'authority': 'Unauthorized'
					}
				}
			}
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -6),
			"reqd": 1,
			"width": "40px"
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.get_today(),
			"reqd": 1,
			"width": "40px"
		},
		{
			"fieldname": "party_type",
			"label": __("Party Type"),
			"fieldtype": "Link",
			"options": "Party Type",
			"default": "Customer",
			get_query: () => {
				return {
					filters: {
						name: ['in', ['Customer', 'Supplier', "Employee", "Shareholder", "Student"]]
					}
				}
			},
			"on_change": function () {
				// if (frappe.query_report.get_filter_value('party_type') == 'Customer'){
				// 	frappe.query_report.get_filter('primary_customer').toggle(true)
				// 	frappe.query_report.get_filter('party').toggle(false)
				// }
				// else{
				// 	frappe.query_report.get_filter('party').toggle(true)
				// 	frappe.query_report.get_filter('primary_customer').toggle(false)
				// }
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "party",
			"label": __("Party"),
			"fieldtype": "Dynamic Link",
			"options": "party_type",
			"width": "80px"
		},
		{
			"fieldname": "show_remarks",
			"label": __("Show Remarks"),
			"fieldtype": "Check",
			"default": 1,
		},
		{
			"fieldname": "show_party_wise_closing",
			"label": __("Show Party Wise Closing"),
			"fieldtype": "Check",
			"default": 1,
		},
		{
			"fieldname": "show_opening_entries",
			"label": __("Show Opening Entries"),
			"fieldtype": "Check",
			"default": 1,
		},
		{
			"fieldname": "include_sub_party",
			"label": __("Include Sub-Party"),
			"fieldtype": "Check",
		},
		// {
		// 	"label": __("Show Partywise Closing"),
		// 	"fieldname": "show_party_wise_closing",
		// 	"fieldtype": "Check"
		// },
	],
	onload: function (report) {
		// Apply salesperson filter restrictions
		SalespersonFilterUtils.applyOnload(report);
	},

};

