// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Party Ledger Ceramic v2"] = {
	onload: function (report) {
    report.page.add_inner_button(__("Save Report"), function () {
      const button = report.page.inner_toolbar.find(`button:contains("${__("Save Report")}")`);
      
      // Disable the button immediately
      button.prop('disabled', true);

	  frappe.show_alert({ 
          message: __("Saving Report..."), 
          indicator: "green" 
        });
      
      // Set a timeout to show alert after 5 seconds
      const timeoutId = setTimeout(function() {
        frappe.show_alert({ 
          message: __("Working on report link..."), 
          indicator: "green" 
        });
      }, 5000);
      
      const report_data = report.data || []; // get the already loaded report data
	  const filters = report.get_values(); 

      frappe.call({
        method:
          "ceramic.ceramic.report.party_ledger_ceramic_with_primary_customer.party_ledger_ceramic_with_primary_customer.save_report",
        args: {
          filters: report.get_values(),
          data: report_data, // pass rows to server
        },
        callback: function (r) {

			if (r.exc) {
				frappe.msgprint(r.exc);
			}
          // Clear the timeout since we got a response
          clearTimeout(timeoutId);

		  frappe.show_alert({ 
			message: __("Report Saved"), 
			indicator: "green" 
			});
          
          console.log(r);
          if (!r.exc && r.message && r.message.status === "success") {
            const file_url = r.message.file_url;

            const party_display = filters.party 
            ? filters.party 
            : `All ${filters.party_type}`;

          const expiry_raw = frappe.datetime.add_days(frappe.datetime.get_today(), 2);
			const expiry_date = frappe.datetime.str_to_obj(expiry_raw);

			// Format as DD-MM-YYYY
			const formatted_expiry = `${String(expiry_date.getDate()).padStart(2, '0')}-${String(expiry_date.getMonth() + 1).padStart(2, '0')}-${expiry_date.getFullYear()}`;


          const message_html = `
            <div>
              <p>${__("Report saved successfully!")}<br><br></p>
              <p>Party: ${party_display}</p>
              <p>Expiry: ${formatted_expiry}</p>
              <p><a href="${file_url}" target="_blank">${file_url}</a></p>
              <br>
              <button class="btn btn-primary copy-url-btn">${__("Copy Details")}</button>
            </div>
          `;

            const d = frappe.msgprint({
              title: __("Success"),
              indicator: "green",
              message: message_html,
            });

            // Add event listener for the copy button after rendering
            d.$wrapper.find(".copy-url-btn").on("click", async function () {
            const copy_text = 
			`Party: ${party_display}\nExpiry: ${formatted_expiry}\nLink: ${file_url}`;

				try {
				await navigator.clipboard.writeText(copy_text);
				frappe.show_alert({ message: __("Details copied to clipboard!"), indicator: "green" });
				} catch (err) {
				console.error("Clipboard copy failed", err);
				frappe.show_alert({ message: __("Failed to copy details"), indicator: "red" });
				}
			});
          }
          
          // Re-enable the button after msgprint is shown
          button.prop('disabled', false);
        },
        error: function() {
          // Clear the timeout on error too
          clearTimeout(timeoutId);
          
          // Re-enable button even if there's an error
          button.prop('disabled', false);
        }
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
			fieldtype: "Dynamic Link",
			options: "party_type",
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
			"fieldtype": "Check",
			"default":1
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

// function create_account_reco_entry(party) {
//     const company = frappe.query_report.get_filter_value('company');
//     const filter_customer = frappe.query_report.get_filter_value('party');

//     // Prefer the filter customer if available
//     const customer_name = filter_customer || customer;

//     frappe.confirm(
//         `Are you sure you want to mark Account Tallied for ${party}?`,
//         () => {
//             frappe.call({
//                 method: "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.create_account_reco_entry_backend",
//                 args: {
//                     party: party,
//                     company: company
//                 },
//                 callback: function (r) {
//                     if (!r.exc) {
//                         frappe.msgprint(__('Account reconciliation updated for ') + party);
//                     }
//                 }
//             });
//         },
//         () => {
//             frappe.msgprint(__('Cancelled'));
//         }
//     );
// }


function create_account_reco_entry(party, company, posting_date, total_balance) {
    frappe.confirm(
        `Are you sure you want to mark Account Tallied for ${party}?`,
        () => {
            frappe.call({
                method: "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.create_account_reco_entry_backend",
                args: {
                    party: party,
                    company: company,
                    posting_date: posting_date,
                    total_balance: total_balance
                },
                callback: function (r) {
                    if (!r.exc) {
                        frappe.msgprint(__('Account reconciliation updated for ') + party);
                        // Optional: Refresh the report
                        frappe.ui.toolbar.clear_cache();
                    } else {
                        frappe.msgprint(__('Error updating account reconciliation'));
                    }
                },
                error: function (r) {
                    frappe.msgprint(__('Error occurred while updating account reconciliation'));
                }
            });
        },
        () => {
            frappe.msgprint(__('Cancelled'));
        }
    );
}