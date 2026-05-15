// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Party Ledger Ceramic v2"] = {
	onload: function (report) {

    // Apply salesperson filter restrictions
     SalespersonFilterUtils.applyOnload(report); 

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
      console.log(report_data);
      frappe.call({
        method:
          "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.save_report",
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
		  let fieldname = filters.party_type.toLowerCase() + "_name";
		  frappe.db.get_value(filters.party_type, filters.party, fieldname)
    .then(fetched_party => {
          if (!r.exc && r.message && r.message.status === "success") {
            const file_url = r.message.file_url;

            const party_display = filters.party 
            ? fetched_party.message[fieldname]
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
		});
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
			// "default": frappe.defaults.get_user_default("Company"),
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
        {
			"label": __("Ignore ACC Tally Date"),
			"fieldname": "ignore_acc_tally_date",
			"fieldtype": "Check",
            "default": 1,
            // "depends_on": "eval:frappe.user.has_role('Local Admin')"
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
    console.log("🔍 Filter Company (frontend):", company);

    frappe.confirm(
        `Are you sure you want to mark Account Tallied for ${party}?`,
        () => {
            frappe.call({
                method: "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.create_account_reco_entry_backend",
                args: {
                    party: party,
                    company: company, // <- make sure this is the correct filter value
                    posting_date: posting_date,
                    total_balance: total_balance
                },
                callback: function (r) {
                    if (!r.exc) {
                        frappe.msgprint(__('✅ Account reconciliation updated for ') + party);
                        frappe.ui.toolbar.clear_cache();
                    } else {
                        frappe.msgprint(__('❌ Error updating account reconciliation'));
                    }
                },
                error: function (r) {
                    frappe.msgprint(__('⚠️ Error occurred while updating account reconciliation'));
                }
            });
        },
        () => {
            frappe.msgprint(__('Cancelled'));
        }
    );
}


function confirm_create_journal_entry(party, company, posting_date, total_balance) {
    // Get filter values
    const filter_party = frappe.query_report.get_filter_value('party');
    const party_type = frappe.query_report.get_filter_value('party_type');
    const company_filter = frappe.query_report.get_filter_value('company');
    
    // Use filter party if available, otherwise use row party
    const target_party = filter_party || party;
    const target_company = company_filter || company;
    
    // Format values for display
    const formatted_date = frappe.datetime.str_to_user(posting_date);
    const formatted_balance = format_currency(Math.abs(total_balance));
    const is_positive = total_balance > 0;
    
    // First, get account options for default values
    frappe.call({
        method: "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.get_account_options",
        args: {
            company: target_company,
            party_type: party_type
        },
        callback: function(r) {
            if (r.message) {
                show_account_selection_dialog(
                    target_party, 
                    target_company, 
                    posting_date, 
                    total_balance, 
                    party_type, 
                    r.message,
                    formatted_date,
                    formatted_balance,
                    is_positive
                );
            } else {
                // If account options fail, show dialog with empty defaults
                show_account_selection_dialog(
                    target_party, 
                    target_company, 
                    posting_date, 
                    total_balance, 
                    party_type, 
                    {default_party_account: '', default_write_off_account: ''},
                    formatted_date,
                    formatted_balance,
                    is_positive
                );
            }
        },
        error: function(r) {
            // If error, show dialog with empty defaults
            show_account_selection_dialog(
                target_party, 
                target_company, 
                posting_date, 
                total_balance, 
                party_type, 
                {default_party_account: '', default_write_off_account: ''},
                formatted_date,
                formatted_balance,
                is_positive
            );
        }
    });
}


// function show_account_selection_dialog(party, company, posting_date, total_balance, party_type, account_data, formatted_date, formatted_balance, is_positive) {
//     const amount = Math.abs(total_balance);
//     const nextDay = frappe.datetime.add_days(posting_date, 1);
//     const formatted_next_day = frappe.datetime.str_to_user(nextDay);
    
//     // Determine initial state based on the original total_balance sign
//     let current_is_positive = is_positive;
    
//     const dialog = new frappe.ui.Dialog({
//         title: __('Create Journal Entry'),
//         fields: [
//             {
//                 fieldname: 'info_section',
//                 fieldtype: 'Section Break',
//                 label: __('Transaction Details')
//             },
//             {
//                 fieldname: 'party_html',
//                 fieldtype: 'HTML',
//                 options: `
//                     <div style="padding: 15px; border-radius: 5px; margin-bottom: 15px; background: #f8f9fa;">
//                         <p><strong>Party Type:</strong> ${party_type}</p>
//                         <p><strong>Party:</strong> ${party}</p>
//                         <p><strong>Company:</strong> ${company}</p>
//                         <p><strong>Original Amount:</strong> ${formatted_balance} <span style="color: ${is_positive ? 'green' : 'red'}">(${is_positive ? 'Receivable' : 'Payable'})</span></p>
                       
//                     </div>
//                 `
//             },
//             {
//                 fieldname: 'date_amount_section',
//                 fieldtype: 'Section Break',
//                 label: __('Date & Amount')
//             },
//             {
//                 fieldname: 'posting_date',
//                 label: __('Posting Date'),
//                 fieldtype: 'Date',
//                 default: nextDay,
//                 reqd: 1,
//             },
//             {
//                 fieldname: 'amount',
//                 label: __('Journal Entry Amount'),
//                 fieldtype: 'Currency',
//                 default: total_balance, // Keep the original signed amount
//                 reqd: 1,
//                 description: __('Positive: Credit Party, Debit Write-off | Negative: Debit Party, Credit Write-off')
//             },
//             {
//                 fieldname: 'accounts_section',
//                 fieldtype: 'Section Break', 
//                 label: __('Account Selection')
//             },
//             {
//                 fieldname: 'debit_account',
//                 label: is_positive ? __('Debit Account (Write Off)') : __('Debit Account (Party)'),
//                 fieldtype: 'Link',
//                 options: 'Account',
//                 default: is_positive ? account_data.default_write_off_account : account_data.default_party_account,
//                 reqd: 1,
//                 get_query: function() {
//                     return {
//                         filters: {
//                             'company': company,
//                             'is_group': 0
//                         }
//                     };
//                 }
//             },
//             {
//                 fieldname: 'credit_account',
//                 label: is_positive ? __('Credit Account (Party)') : __('Credit Account (Write Off)'),
//                 fieldtype: 'Link',
//                 options: 'Account',
//                 default: is_positive ? account_data.default_party_account : account_data.default_write_off_account,
//                 reqd: 1,
//                 get_query: function() {
//                     return {
//                         filters: {
//                             'company': company,
//                             'is_group': 0
//                         }
//                     };
//                 }
//             },
//             {
//                 fieldname: 'remarks',
//                 label: __('Remarks'),
//                 fieldtype: 'Data',
//                 default: "Outstanding Balance Settlement"
//             }
//         ],
//         primary_action_label: __('Create Journal Entry'),
//         primary_action(values) {
//             if (values.debit_account === values.credit_account) {
//                 frappe.msgprint({
//                     title: __('Error'),
//                     message: __('Debit and Credit accounts cannot be the same'),
//                     indicator: 'red'
//                 });
//                 return;
//             }
            
//             if (values.amount === 0) {
//                 frappe.msgprint({
//                     title: __('Error'),
//                     message: __('Amount cannot be zero'),
//                     indicator: 'red'
//                 });
//                 return;
//             }
            
//             // Pass the user-entered amount with sign to Python
//             create_journal_entry_python(
//                 party, 
//                 company, 
//                 values.posting_date,
//                 values.amount, // Pass the user-entered amount (can be positive or negative)
//                 party_type,
//                 values.debit_account,
//                 values.credit_account,
//                 values.remarks
//             );
//             dialog.hide();
//         },
//         secondary_action_label: __('Cancel'),
//         secondary_action() {
//             dialog.hide();
//         }
//     });
    
//     // Function to update labels based on amount sign
//     function updateLabelsBasedOnAmount(amount) {
//         const is_positive_now = amount > 0;
//         current_is_positive = is_positive_now;
        
//         // Update debit account label and description
//         const debit_field = dialog.fields_dict.debit_account;
//         debit_field.df.label = is_positive_now ? __('Debit Account (Write Off)') : __('Debit Account (Party)');
//         debit_field.df.description = is_positive_now ? 
//             'Write Off account will be DEBITED (Amount > 0)' : 
//             'Party account will be DEBITED (Amount < 0)';
            
//         // Update credit account label and description  
//         const credit_field = dialog.fields_dict.credit_account;
//         credit_field.df.label = is_positive_now ? __('Credit Account (Party)') : __('Credit Account (Write Off)');
//         credit_field.df.description = is_positive_now ?
//             'Party account will be CREDITED (Amount > 0)' :
//             'Write Off account will be CREDITED (Amount < 0)';
        
//         // Also swap the default accounts if they match the expected types
//         if (debit_field.get_value() === account_data.default_party_account && is_positive_now) {
//             // If current debit is party account but amount is positive, swap to write-off
//             debit_field.set_value(account_data.default_write_off_account);
//         } else if (debit_field.get_value() === account_data.default_write_off_account && !is_positive_now) {
//             // If current debit is write-off but amount is negative, swap to party
//             debit_field.set_value(account_data.default_party_account);
//         }
        
//         if (credit_field.get_value() === account_data.default_party_account && !is_positive_now) {
//             // If current credit is party account but amount is negative, swap to write-off
//             credit_field.set_value(account_data.default_write_off_account);
//         } else if (credit_field.get_value() === account_data.default_write_off_account && is_positive_now) {
//             // If current credit is write-off but amount is positive, swap to party
//             credit_field.set_value(account_data.default_party_account);
//         }
        
//         // Refresh the dialog to show updated labels
//         dialog.refresh();
//     }
    
//     // Add event listener to update labels based on amount sign
//     dialog.fields_dict.amount.$input.on('change', function() {
//         const amount = flt($(this).val());
//         updateLabelsBasedOnAmount(amount);
//     });
    
//     // Initialize labels based on initial amount
//     updateLabelsBasedOnAmount(total_balance);
    
//     dialog.show();
// }

function show_account_selection_dialog(party, company, posting_date, total_balance, party_type, account_data, formatted_date, formatted_balance, is_positive) {
    const amount = Math.abs(total_balance);
    const nextDay = posting_date;
    const formatted_next_day = frappe.datetime.str_to_user(nextDay);
    
    // Determine initial state based on the original total_balance sign
    let current_is_positive = is_positive;
    
    const dialog = new frappe.ui.Dialog({
        title: __('Create Journal Entry'),
        fields: [
            {
                fieldname: 'info_section',
                fieldtype: 'Section Break',
                label: __('Transaction Details')
            },
            {
                fieldname: 'party_html',
                fieldtype: 'HTML',
                options: `
                    <div style="padding: 15px; border-radius: 5px; margin-bottom: 15px; background: #f8f9fa;">
                        <p><strong>Party Type:</strong> ${party_type}</p>
                        <p><strong>Party:</strong> ${party}</p>
                        <p><strong>Company:</strong> ${company}</p>
                        <p><strong>Original Amount:</strong> ${formatted_balance} <span style="color: ${is_positive ? 'green' : 'red'}">(${is_positive ? 'Receivable' : 'Payable'})</span></p>
                       
                    </div>
                `
            },
            {
                fieldname: 'date_amount_section',
                fieldtype: 'Section Break',
                label: __('Date & Amount')
            },
            {
                fieldname: 'posting_date',
                label: __('Posting Date'),
                fieldtype: 'Date',
                default: nextDay,
                reqd: 1,
            },
            {
                fieldname: 'amount',
                label: __('Journal Entry Amount'),
                fieldtype: 'Currency',
                default: total_balance, // Keep the original signed amount
                reqd: 1,
                description: __('Positive: Credit Party, Debit Write-off | Negative: Debit Party, Credit Write-off')
            },
            {
                fieldname: 'accounts_section',
                fieldtype: 'Section Break', 
                label: __('Account Selection')
            },
            {
                fieldname: 'debit_account',
                label: is_positive ? __('Debit Account (Write Off)') : __('Debit Account (Party)'),
                fieldtype: 'Link',
                options: 'Account',
                default: is_positive ? account_data.default_write_off_account : account_data.default_party_account,
                reqd: 1,
                get_query: function() {
                    return {
                        filters: {
                            'company': company,
                            'is_group': 0
                        }
                    };
                }
            },
            {
                fieldname: 'credit_account',
                label: is_positive ? __('Credit Account (Party)') : __('Credit Account (Write Off)'),
                fieldtype: 'Link',
                options: 'Account',
                default: is_positive ? account_data.default_party_account : account_data.default_write_off_account,
                reqd: 1,
                get_query: function() {
                    return {
                        filters: {
                            'company': company,
                            'is_group': 0
                        }
                    };
                }
            },
            {
                fieldname: 'remarks',
                label: __('Remarks'),
                fieldtype: 'Data',
                default: "Outstanding Balance Settlement"
            }
        ],
        primary_action_label: __('Create Journal Entry'),
        primary_action(values) {
            if (values.debit_account === values.credit_account) {
                frappe.msgprint({
                    title: __('Error'),
                    message: __('Debit and Credit accounts cannot be the same'),
                    indicator: 'red'
                });
                return;
            }
            
            if (values.amount === 0) {
                frappe.msgprint({
                    title: __('Error'),
                    message: __('Amount cannot be zero'),
                    indicator: 'red'
                });
                return;
            }
            
            // Pass the user-entered amount with sign to Python
            create_journal_entry_python(
                party, 
                company, 
                values.posting_date,
                values.amount, // Pass the user-entered amount (can be positive or negative)
                party_type,
                values.debit_account,
                values.credit_account,
                values.remarks
            );
            dialog.hide();
        },
        secondary_action_label: __('Cancel'),
        secondary_action() {
            dialog.hide();
        }
    });
    
    // Store current account values for swapping
    let currentDebitAccount = is_positive ? account_data.default_write_off_account : account_data.default_party_account;
    let currentCreditAccount = is_positive ? account_data.default_party_account : account_data.default_write_off_account;
    
    // Function to update labels and swap accounts based on amount sign
    function updateLabelsAndAccountsBasedOnAmount(amount) {
        const is_positive_now = amount > 0;
        
        // Only swap if the sign actually changed
        if (is_positive_now !== current_is_positive) {
            // Swap the accounts
            const tempDebit = currentDebitAccount;
            const tempCredit = currentCreditAccount;
            
            currentDebitAccount = tempCredit;
            currentCreditAccount = tempDebit;
            
            // Update the dialog fields with swapped accounts
            if (dialog.fields_dict.debit_account.get_value() === tempDebit) {
                dialog.fields_dict.debit_account.set_value(currentDebitAccount);
            }
            if (dialog.fields_dict.credit_account.get_value() === tempCredit) {
                dialog.fields_dict.credit_account.set_value(currentCreditAccount);
            }
            
            current_is_positive = is_positive_now;
        }
        
        // Update labels and descriptions
        updateLabels(is_positive_now);
    }
    
    // Function to update only labels
    function updateLabels(is_positive_now) {
        // Update debit account label and description
        const debit_field = dialog.fields_dict.debit_account;
        debit_field.df.label = is_positive_now ? __('Debit Account (Write Off)') : __('Debit Account (Party)');
        debit_field.df.description = is_positive_now ? 
            'Write Off account will be DEBITED (Amount > 0)' : 
            'Party account will be DEBITED (Amount < 0)';
            
        // Update credit account label and description  
        const credit_field = dialog.fields_dict.credit_account;
        credit_field.df.label = is_positive_now ? __('Credit Account (Party)') : __('Credit Account (Write Off)');
        credit_field.df.description = is_positive_now ?
            'Party account will be CREDITED (Amount > 0)' :
            'Write Off account will be CREDITED (Amount < 0)';
        
        // Refresh the dialog to show updated labels
        dialog.refresh();
    }
    
    // Add event listener to update labels and swap accounts based on amount sign
    dialog.fields_dict.amount.$input.on('change', function() {
        const amount = flt($(this).val());
        updateLabelsAndAccountsBasedOnAmount(amount);
    });
    
    // Initialize labels based on initial amount
    updateLabels(is_positive);
    
    dialog.show();
}

function create_journal_entry_python(party, company, posting_date, total_balance, party_type, debit_account, credit_account, remarks) {
    frappe.call({
        method: "ceramic.ceramic.report.party_ledger_ceramic_v2.party_ledger_ceramic_v2.create_journal_entry_from_report",
        args: {
            party: party,
            company: company,
            posting_date: posting_date,
            total_balance: total_balance, // Pass with original sign
            party_type: party_type,
            debit_account: debit_account,
            credit_account: credit_account
        },
        callback: function(r) {
            if (r.message && r.message.status === "success") {
                frappe.msgprint({
                    title: __('Success'),
                    message: __('{0}: {1}', [r.message.message, r.message.journal_entry_name]),
                    indicator: 'green'
                });
                
                // Open the created Journal Entry in a NEW TAB
                const je_url = frappe.urllib.get_full_url(`/app/journal-entry/${r.message.journal_entry_name}`);
                window.open(je_url, '_blank');
                
                // Optional: Refresh the report
                frappe.query_report.refresh();
                
            } else {
                frappe.msgprint({
                    title: __('Error'),
                    message: __('Failed to create Journal Entry: {0}', [r.message ? r.message.message : 'Unknown error']),
                    indicator: 'red'
                });
            }
        },
        error: function(r) {
            frappe.msgprint({
                title: __('Error'),
                message: __('Error occurred while creating Journal Entry'),
                indicator: 'red'
            });
        }
    });
}