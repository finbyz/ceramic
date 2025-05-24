// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

// frappe.query_reports["Customer Credit Points Ledger"] = {
// 	filters: [
//         {
// 			fieldname: "from_date",
// 			label: "From Date",
// 			fieldtype: "Date",
// 			default: frappe.datetime.add_days(frappe.datetime.get_today(), -7)
// 		},
// 		{
// 			fieldname: "to_date",
// 			label: "To Date",
// 			fieldtype: "Date",
// 			default: frappe.datetime.get_today()
// 		},
//         {
//             fieldname: "customer_name",
//             label: "Customer",
//             fieldtype: "Link",
//             options: "Customer"
//         },
// 		{
// 			fieldname: "credit_points_type",
// 			label: "Entry Type",
// 			fieldtype: "Select",
// 			options: "\nPayment Terms Discount\nTurnover Discount\nTiles Breakage Claims\nRedeem Customer Credit Point",
// 			default: ""
// 		}
//     ]
// };


frappe.query_reports["Customer Credit Points Ledger"] = {
	filters: [
		{
			fieldname: "from_date",
			label: "From Date",
			fieldtype: "Date",
			default: frappe.datetime.add_days(frappe.datetime.get_today(), -7),
			reqd: 1
		},
		{
			fieldname: "to_date",
			label: "To Date",
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1
		},
		{
			fieldname: "customer_name",
			label: "Customer",
			fieldtype: "Link",
			options: "Customer"
		},
		{
			fieldname: "credit_points_type",
			label: "Entry Type",
			fieldtype: "Select",
			options: "\nPayment Terms Discount\nTurnover Discount\nTiles Breakage Claims\nRedeem Customer Credit Point"
		}
	]
};