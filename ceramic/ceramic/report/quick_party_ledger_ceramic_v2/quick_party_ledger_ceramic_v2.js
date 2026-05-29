// Copyright (c) 2026, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Quick Party Ledger Ceramic v2"] = {
	
	onload: function (report) {

		SalespersonFilterUtils.applyOnload(report);
		console.log("jnjkasndjnf")
		report.page.add_inner_button(__("Save Report"), function () {
			const report_data = report.data || []; // get the already loaded report data

			frappe.call({
				method:
					"ceramic.ceramic.report.quick_party_ledger_ceramic_v2.quick_party_ledger_ceramic_v2.save_report",
				args: {
					filters: report.get_values(),
					data: report_data, // pass rows to server
				},
				callback: function (r) {
					console.log(r);
					if (!r.exc && r.message && r.message.status === "success") {
						const file_url = r.message.file_url;

						const message_html = `
					<div>
						<p>${__("Report saved successfully!")}<br><br>
						<a href="${file_url}" target="_blank">${file_url}</a></p>
						<br>
						<button class="btn btn-primary copy-url-btn">${__("Copy Link")}</button>
					</div>
				`;

						const d = frappe.msgprint({
							title: __("Success"),
							indicator: "green",
							message: message_html,
						});

						// Add event listener for the copy button after rendering
						d.$wrapper.find(".copy-url-btn").on("click", async function () {
							try {
								await navigator.clipboard.writeText(file_url);
								frappe.show_alert({ message: __("Link copied to clipboard!"), indicator: "green" });
							} catch (err) {
								console.error("Clipboard copy failed", err);
								frappe.show_alert({ message: __("Failed to copy link"), indicator: "red" });
							}
						});
					}

				},
			});
		});
	},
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
			"fieldname": "include_sub_party",
			"label": __("Include Sub-Party"),
			"fieldtype": "Check",
		},
		{
			"fieldname": "show_remarks",
			"label": __("Show Remarks"),
			"fieldtype": "Check",
			"default": 1,
			"hidden": 1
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
			"hidden": 1
		},
		{
			"label": __("Print With Item"),
			"fieldname": "print_with_item",
			"fieldtype": "Check",
			"default": 1,
		},
		{
			"label": __("Ignore ACC Tally Date"),
			"fieldname": "ignore_acc_tally_date",
			"fieldtype": "Check",
			"default": 1,
		},
		// {
		// 	"label": __("Show Partywise Closing"),
		// 	"fieldname": "show_party_wise_closing",
		// 	"fieldtype": "Check"
		// },
	],
	// onload: function (report) {
	// 	// Apply salesperson filter restrictions

	// },

};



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
		callback: function (r) {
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
					{ default_party_account: '', default_write_off_account: '' },
					formatted_date,
					formatted_balance,
					is_positive
				);
			}
		},
		error: function (r) {
			// If error, show dialog with empty defaults
			show_account_selection_dialog(
				target_party,
				target_company,
				posting_date,
				total_balance,
				party_type,
				{ default_party_account: '', default_write_off_account: '' },
				formatted_date,
				formatted_balance,
				is_positive
			);
		}
	});
}

function create_account_reco_entry(party, company, posting_date, total_balance, party_type) {
	console.log("Account Tallied clicked:", { party, company, posting_date, total_balance });

	// Validate
	if (!party || party === "" || party === "undefined") {
		// Try to get from filters
		const filters = frappe.query_report.get_values();
		party = filters.party || filters.primary_customer || "";

		if (!party) {
			frappe.msgprint({
				title: __('Error'),
				message: __('Please select a customer in the filters first'),
				indicator: 'red'
			});
			return;
		}
	}

	// Format date for display
	let display_date = posting_date;
	try {
		display_date = frappe.datetime.str_to_user(posting_date);
	} catch (e) {
		// Keep original if conversion fails
	}

	// Format amount for display
	const display_amount = Math.abs(parseFloat(total_balance) || 0).toLocaleString('en-IN', {
		minimumFractionDigits: 2,
		maximumFractionDigits: 2
	});

	// Simple confirmation
	let d = new frappe.ui.Dialog({
		title: "Update Account Reconciliation",
		size: "small",
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "info_html",
				options: `
                <div style="padding: 10px;">
                    <div style="padding: 10px; border-radius: 5px; margin: 10px 0;">
                        <p style="margin: 5px 0;"><strong>Customer:</strong> ${party}</p>
                        <p style="margin: 5px 0;"><strong>Company:</strong> ${company}</p>
                        <p style="margin: 5px 0;"><strong>Date:</strong> ${display_date}</p>
                        <p style="margin: 5px 0;"><strong>Amount:</strong> ${display_amount}</p>
                    </div>
                </div>
            `
			},

			// Custom field
			{
				label: "Remarks",
				fieldname: "remarks",
				fieldtype: "Small Text",
				reqd: 0
			},
		],

		primary_action_label: "Update",

		primary_action(values) {
			// User confirmed
			frappe.call({
				method: "ceramic.ceramic.report.quick_party_ledger_ceramic_v2.quick_party_ledger_ceramic_v2.create_account_reco_entry_backend",
				args: {
					party: party,
					company: company,
					posting_date: posting_date,
					total_balance: parseFloat(total_balance) || 0,
					party_type: party_type,
					remarks: values.remarks
				},
				freeze: true,
				callback: function (r) {
					if (r.message) {
						if (r.message.status === "success") {
							// Show success message with details
							frappe.msgprint({
								title: __('Success'),
								message: `
                                    <div style="padding: 10px;">
                                        <div style="color: #28a745; font-size: 18px; margin-bottom: 10px;">
                                            ✓ Account Reconciliation Updated
                                        </div>
                                        <div style="padding: 10px; border-radius: 5px; margin: 10px 0;">
                                            <p style="margin: 5px 0;"><strong>Customer:</strong> ${r.message.customer_name || r.message.customer}</p>
                                            <p style="margin: 5px 0;"><strong>Company:</strong> ${r.message.company}</p>
                                            <p style="margin: 5px 0;"><strong>Date Updated:</strong> ${frappe.datetime.str_to_user(r.message.account_reco_date || '')}</p>
                                            <p style="margin: 5px 0;"><strong>Amount Updated:</strong> ${(r.message.reconciled_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                                        </div>
                                    </div>
                                `,
								indicator: 'green'
							});

							// Refresh report after 1 second
							setTimeout(() => {
								frappe.query_report.refresh();
							}, 1000);

						} else {
							frappe.msgprint({
								title: __('Error'),
								message: r.message.message || __('Failed to update account reconciliation'),
								indicator: 'red'
							});
						}
					} else {
						frappe.msgprint({
							title: __('Error'),
							message: __('No response from server'),
							indicator: 'red'
						});
					}
				},
				error: function (r) {
					frappe.msgprint({
						title: __('Error'),
						message: __('Server error occurred'),
						indicator: 'red'
					});
				}
			});
		},
	});

	d.show();
}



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
				get_query: function () {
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
				get_query: function () {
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
	dialog.fields_dict.amount.$input.on('change', function () {
		const amount = flt($(this).val());
		updateLabelsAndAccountsBasedOnAmount(amount);
	});

	// Initialize labels based on initial amount
	updateLabels(is_positive);

	dialog.show();
}


