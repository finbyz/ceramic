// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Party Ledger Ceramic with Customer and Primary Customer"] = {
	onload: function (report) {
    report.page.add_inner_button(__("Save Report"), function () {
      const report_data = report.data || []; // get the already loaded report data

      frappe.call({
        method:
          "ceramic.ceramic.report.party_ledger_ceramic_with_primary_customer.party_ledger_ceramic_with_primary_customer.save_report",
        args: {
          filters: report.get_values(),
          data: report_data, // pass rows to server
        },
        callback: function (r) {
		console.log(r);
		if (!r.exc && r.message && r.message.status === "success") {
			frappe.msgprint(
			__("Report saved successfully!") + "<br><br>" +
			`<a href="${r.message.file_url}" target="_blank">${r.message.file_url}</a>`
			);
		}
		},
      });
    });
  },
"filters": [
		{
			"fieldname":"company",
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
			"fieldname":"from_date",
			"label": __("From Date"),
			"fieldtype": "Date",	
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -3),
			"reqd": 1,
			"width": "40px"
		},
		{
			"fieldname":"to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.get_today(),
			"reqd": 1,
			"width": "40px"
		},
		// {
		// 	"fieldname":"party_type",
		// 	"label": __("Party Type"),
		// 	"fieldtype": "Link",
		// 	"options": "Party Type",
		// 	"default": "Customer",
		// 	get_query: () => {
		// 		return {
		// 			filters: {
		// 				name : ['in', ['Customer', 'Supplier']]
		// 			}
		// 		}
		// 	},
		// 	"on_change": function(){
		// 		if (frappe.query_report.get_filter_value('party_type') == 'Customer'){
		// 			frappe.query_report.get_filter('primary_customer').toggle(true)
		// 			frappe.query_report.get_filter('party').toggle(false)
		// 		}
		// 		else{
		// 			frappe.query_report.get_filter('party').toggle(true)
		// 			frappe.query_report.get_filter('primary_customer').toggle(false)
		// 		}
		// 		frappe.query_report.refresh();				
		// 	}
		// },
		// {
		// 	"fieldname":"party",
		// 	"label": __("Party"),
		// 	"fieldtype": "Dynamic Link",
		// 	"options": "party_type",
		// 	"width": "80px",
		// 	"hidden":1,
		// },
		// {
		// 	"fieldname":"primary_customer",
		// 	"label": __("Primary Customer"),
		// 	"fieldtype": "Link",
		// 	"options": "Customer",
		// 	"width": "80px",
		// 	get_query: () => {
		// 		return { query: "ceramic.controllers.queries.new_customer_query" }
		// 	},
		// 	"hidden":1,
		// },
		{
			"fieldname":"party_type",
			"label": __("Party Type"),
			"fieldtype": "Autocomplete",
			options: Object.keys(frappe.boot.party_account_types),
			on_change: function() {
				frappe.query_report.set_filter_value('party', "");
			},
			"default":"Customer"
		},
		// {
		// 	"fieldname":"party",
		// 	"label": __("Primary Cusomer"),
		// 	"fieldtype": "MultiSelectList",
		// 	get_data: function(txt) {
		// 		if (!frappe.query_report.filters) return;

		// 		let party_type = frappe.query_report.get_filter_value('party_type');
		// 		if (!party_type) return;

		// 		return frappe.db.get_link_options(party_type, txt);
		// 	},
		// 	on_change: function() {
		// 		if(!frappe.query_report.get_filter_value('show_primary_customers')){
		// 			return
		// 		}
		// 		var party_type = frappe.query_report.get_filter_value('party_type');
		// 		var selected_parties = frappe.query_report.get_filter_value('party');
			
		// 		if (!party_type || selected_parties.length === 0) {
		// 			frappe.query_report.set_filter_value('party_name', "");
		// 			return;
		// 		} 
			
		// 		var selected_party = selected_parties[0];
			
		// 		// Fetch the primary customer for the selected party
		// 		frappe.db.get_value(party_type, selected_party, "primary_customer", function(primary_customer_data) {
		// 			var primary_customer = primary_customer_data.primary_customer;
			
		// 			if (primary_customer) {
		// 				// Fetch all customers linked to the primary customer
		// 				frappe.db.get_list(party_type, {
		// 					filters: { "primary_customer": primary_customer },
		// 					fields: ["name"]
		// 				}).then(customers => {
		// 					let all_customers = customers.map(c => c.name);
		// 					console.log(all_customers)
		// 					// Set all related customers in the filter
		// 					frappe.query_report.set_filter_value('party', all_customers);
		// 				});
		// 			} else {
		// 				// If no primary customer, just update the party name normally
		// 				var fieldname = erpnext.utils.get_party_name(party_type) || "name";
		// 				frappe.db.get_value(party_type, selected_party, fieldname, function(value) {
		// 					frappe.query_report.set_filter_value('party_name', value[fieldname]);
		// 				});
		// 			}
		// 		});
			
		// 		frappe.query_report.refresh();
		// 	}
			
		// },
		{
			fieldname: "party",
			label: __("Party"),
			fieldtype: "Link",
			options: "Customer",
			// on_change: function () {
			// 	if (!frappe.query_report.get_filter_value("show_primary_customers")) {
			// 		return;
			// 	}
			// 	let selected_party = frappe.query_report.get_filter_value("party");
			// 	if (!selected_party) return;

			// 	// Fetch the primary customer for the selected party
			// 	frappe.db.get_value("Customer", selected_party, "primary_customer", function (r) {
			// 		if (r && r.primary_customer) {
			// 			// Fetch all customers linked to the primary customer
			// 			frappe.db.get_list("Customer", {
			// 				filters: { primary_customer: r.primary_customer },
			// 				fields: ["name"],
			// 			}).then((customers) => {
			// 				let all_customers = customers.map((c) => c.name);
			// 				// Replace current party filter value with expanded list
			// 				frappe.query_report.set_filter_value("party", all_customers[0]); // just pick primary for Link field
			// 			});
			// 		}
			// 	});

			// 	frappe.query_report.refresh();
			// },
		},
		// {
		// 	"fieldname":"party_name",
		// 	"label": __("Party Name"),
		// 	"fieldtype": "Data",
		// 	"hidden": 1
		// },
		{
			"fieldname": "show_primary_customers",
			"label": __("Include Sub-Party"),
			"fieldtype": "Check"
		},
		{
			"label": __("Print With Item"),
			"fieldname": "print_with_item",
			"fieldtype": "Check",
			"default":1
		},
		// {
		// 	"label": __("Show Unlinked Transactions"),
		// 	"fieldname": "show_unlinked_transactions",
		// 	"fieldtype": "Check",
		// 	"default":1,
		// },	
		// {
		// 	"label": __("Show Only Unlinked Transactions"),
		// 	"fieldname": "show_only_unlinked_transactions",
		// 	"fieldtype": "Check"
		// },	
		// {
		// 	"label": __("Show Partywise Closing"),
		// 	"fieldname": "show_party_wise_closing",
		// 	"fieldtype": "Check"
		// },	
		// {
		// 	"label": __("Show Conditional Balance"),
		// 	"fieldname": "show_conditional_balance",
		// 	"fieldtype": "Check",
		// },	
		// {
		// 	"label": __("180 Days"),
		// 	"fieldname": "180_days",
		// 	"fieldtype": "Check"
		// },
		{
			"label": __("Show Partywise Closing"),
			"fieldname": "show_party_wise_closing",
			"fieldtype": "Check"
		},
	],
};
