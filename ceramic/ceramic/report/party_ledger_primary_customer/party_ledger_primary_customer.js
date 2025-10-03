// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Party Ledger Primary Customer"] = {
  onload: function (report) {
    report.page.add_inner_button(__("Save Report"), function () {
      const report_data = report.data || []; // get the already loaded report data

      frappe.call({
        method:
          "ceramic.ceramic.report.party_ledger_primary_customer.party_ledger_primary_customer.save_report",
        args: {
          filters: report.get_values(),
          data: report_data, // pass rows to server
        },
        callback: function (r) {
          if (!r.exc) {
            frappe.msgprint(__("Report saved successfully!"));
          }
        },
      });
    });
  },
  filters: [
    {
      fieldname: "company",
      label: __("Company"),
      fieldtype: "Link",
      options: "Company",
      default: frappe.defaults.get_user_default("Company"),
      reqd: 1,
    },
    // {
    // 	"fieldname":"finance_book",
    // 	"label": __("Finance Book"),
    // 	"fieldtype": "Link",
    // 	"options": "Finance Book"
    // },
    {
      fieldname: "from_date",
      label: __("From Date"),
      fieldtype: "Date",
      default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
      reqd: 1,
      width: "60px",
    },
    {
      fieldname: "to_date",
      label: __("To Date"),
      fieldtype: "Date",
      default: frappe.datetime.get_today(),
      reqd: 1,
      width: "60px",
    },
    // {
    // 	"fieldname": "account",
    // 	"label": __("Account"),
    // 	"fieldtype": "Link",
    // 	"options": "Account",
    // 	"get_query": function() {
    // 		var company = frappe.query_report.get_filter_value('company');
    // 		return {
    // 			"doctype": "Account",
    // 			"filters": {
    // 				"company": company
    // 			}
    // 		};
    // 	},
    // 	"default": function() {
    // 		var company = frappe.query_report.get_filter_value('company');
    // 		return company ? "Debtors - " + company.abbr : "";
    // 	}
    // },

    // {
    // 	"fieldname":"voucher_no",
    // 	"label": __("Voucher No"),
    // 	"fieldtype": "Data",
    // 	on_change: function() {
    // 		frappe.query_report.set_filter_value('group_by', "Group by Voucher (Consolidated)");
    // 	}
    // },
    {
      fieldtype: "Break",
    },
    {
      fieldname: "party_type",
      label: __("Party Type"),
      fieldtype: "Autocomplete",
      options: Object.keys(frappe.boot.party_account_types),
      on_change: function () {
        frappe.query_report.set_filter_value("party", "");
      },
      default: "Customer",
    },
    {
      fieldname: "party",
      label: __("Primary Cusomer"),
      fieldtype: "MultiSelectList",
      get_data: function (txt) {
        if (!frappe.query_report.filters) return;

        let party_type = frappe.query_report.get_filter_value("party_type");
        if (!party_type) return;

        return frappe.db.get_link_options(party_type, txt);
      },
      on_change: function () {
        if (!frappe.query_report.get_filter_value("show_primary_customers")) {
          return;
        }
        var party_type = frappe.query_report.get_filter_value("party_type");
        var selected_parties = frappe.query_report.get_filter_value("party");

        if (!party_type || selected_parties.length === 0) {
          frappe.query_report.set_filter_value("party_name", "");
          return;
        }

        var selected_party = selected_parties[0];

        // Fetch the primary customer for the selected party
        frappe.db.get_value(
          party_type,
          selected_party,
          "primary_customer",
          function (primary_customer_data) {
            var primary_customer = primary_customer_data.primary_customer;

            if (primary_customer) {
              // Fetch all customers linked to the primary customer
              frappe.db
                .get_list(party_type, {
                  filters: { primary_customer: primary_customer },
                  fields: ["name"],
                })
                .then((customers) => {
                  let all_customers = customers.map((c) => c.name);

                  // Set all related customers in the filter
                  frappe.query_report.set_filter_value("party", all_customers);
                });
            } else {
              // If no primary customer, just update the party name normally
              var fieldname =
                erpnext.utils.get_party_name(party_type) || "name";
              frappe.db.get_value(
                party_type,
                selected_party,
                fieldname,
                function (value) {
                  frappe.query_report.set_filter_value(
                    "party_name",
                    value[fieldname]
                  );
                }
              );
            }
          }
        );

        frappe.query_report.refresh();
      },
    },
    {
      fieldname: "party_name",
      label: __("Party Name"),
      fieldtype: "Data",
      hidden: 1,
    },
    {
      fieldname: "group_by",
      label: __("Group by"),
      fieldtype: "Select",
      options: [
        "",
        // {
        // 	label: __("Group by Voucher"),
        // 	value: "Group by Voucher",
        // },
        {
          label: __("Group by Voucher (Consolidated)"),
          value: "Group by Voucher (Consolidated)",
        },
        // {
        // 	label: __("Group by Account"),
        // 	value: "Group by Account",
        // },
        {
          label: __("Group by Party"),
          value: "Group by Party",
        },
      ],
      default: "Group by Voucher (Consolidated)",

      hidden: 1,
    },
    // {
    // 	"fieldname":"tax_id",
    // 	"label": __("Tax Id"),
    // 	"fieldtype": "Data",
    // 	"hidden": 1
    // },
    // {
    // 	"fieldname": "presentation_currency",
    // 	"label": __("Currency"),
    // 	"fieldtype": "Select",
    // 	"options": erpnext.get_presentation_currency_list()
    // },
    // {
    // 	"fieldname":"cost_center",
    // 	"label": __("Cost Center"),
    // 	"fieldtype": "MultiSelectList",
    // 	get_data: function(txt) {
    // 		return frappe.db.get_link_options('Cost Center', txt, {
    // 			company: frappe.query_report.get_filter_value("company")
    // 		});
    // 	}
    // },
    // {
    // 	"fieldname":"project",
    // 	"label": __("Project"),
    // 	"fieldtype": "MultiSelectList",
    // 	get_data: function(txt) {
    // 		return frappe.db.get_link_options('Project', txt, {
    // 			company: frappe.query_report.get_filter_value("company")
    // 		});
    // 	}
    // },
    // {
    // 	"fieldname": "include_dimensions",
    // 	"label": __("Consider Accounting Dimensions"),
    // 	"fieldtype": "Check",
    // 	"default": 1
    // },
    {
      fieldname: "show_primary_customers",
      label: __("Show Primary Customers"),
      fieldtype: "Check",
    },
    {
      fieldname: "show_opening_entries",
      label: __("Show Opening Entries"),
      fieldtype: "Check",
    },
    // {
    // 	"fieldname": "include_default_book_entries",
    // 	"label": __("Include Default FB Entries"),
    // 	"fieldtype": "Check",
    // 	"default": 1
    // },
    // {
    // 	"fieldname": "show_cancelled_entries",
    // 	"label": __("Show Cancelled Entries"),
    // 	"fieldtype": "Check"
    // },
    // {
    // 	"fieldname": "show_net_values_in_party_account",
    // 	"label": __("Show Net Values in Party Account"),
    // 	"fieldtype": "Check"
    // },
    // {
    // 	"fieldname": "show_remarks",
    // 	"label": __("Show Remarks"),
    // 	"fieldtype": "Check"
    // },
    {
      label: __("Print With Item"),
      fieldname: "print_with_item",
      fieldtype: "Check",
    },
    {
      label: __("Print With Description"),
      fieldname: "print_with_description",
      fieldtype: "Check",
      default: 1,
    },
  ],
  // on_change: function(report) {
  // 	let account = report.get_filter('account');
  // 	let company = report.get_filter_value("company");

  // 	if (company) {
  // 		frappe.db.get_value("Company", company, "abbr").then(r => {
  // 			let abbr = r.message.abbr;
  // 			if (abbr) {
  // 				account.set_value([`Debtors - ${abbr}`]);
  // 			}
  // 		});
  // 	}
  // }
};
