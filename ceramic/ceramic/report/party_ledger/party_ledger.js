// Copyright (c) 2016, FinByz Tech Pvt Ltd and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Party Ledger"] = {
  filters: [
    {
      fieldname: "company",
      label: __("Company"),
      fieldtype: "Link",
      options: "Company",
      default: "Millennium Inframarket TBS Pvt Ltd",
      reqd: 1,
    },
    {
      fieldname: "finance_book",
      label: __("Finance Book"),
      fieldtype: "Link",
      options: "Finance Book",
    },
    {
      fieldname: "from_date",
      label: __("From Date"),
      fieldtype: "Date",
      default: frappe.datetime.add_months(frappe.datetime.get_today(), -6),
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
    {
      fieldname: "account",
      label: __("Account"),
      fieldtype: "Link",
      options: "Account",
      get_query: function () {
        var company = frappe.query_report.get_filter_value("company");
        return {
          doctype: "Account",
          filters: {
            company: company,
          },
        };
      },
    },
    {
      fieldname: "voucher_no",
      label: __("Voucher No"),
      fieldtype: "Data",
      on_change: function () {
        frappe.query_report.set_filter_value("group_by", "");
      },
    },
    {
      fieldname: "group_by",
      label: __("Group by"),
      fieldtype: "Select",
      options: [__("Group by Party")],
      default: __("Group by Party"),
    },
    {
      fieldname: "tax_id",
      label: __("Tax Id"),
      fieldtype: "Data",
      hidden: 1,
    },
    {
      fieldname: "presentation_currency",
      label: __("Currency"),
      fieldtype: "Select",
      options: erpnext.get_presentation_currency_list(),
    },
    {
      fieldname: "partyname",
      label: __("Party Name"),
      fieldtype: "Data",
      hidden: 0,
    },
    // {
    // 	"fieldname": "show_opening_entries",
    // 	"label": __("Show Opening Entries"),
    // 	"fieldtype": "Check"
    // },
    // {
    // 	"fieldname": "include_default_book_entries",
    // 	"label": __("Include Default Book Entries"),
    // 	"fieldtype": "Check"
    // }
  ],
  onload_post_render: function (report) {
    console.log("readonly");
    const makeReadOnly = () => {
      const f = report.page.fields_dict && report.page.fields_dict.company;
      if (!f) return false;

      // ensure the filter has the correct value
      report.set_filter_value("company", "Millennium Inframarket TBS Pvt Ltd");

      // disable typing and appearance
      if (f.$input) {
        f.$input.prop("disabled", true); // disables input
        f.$input.attr("readonly", true); // set readonly attribute
        f.$input.css("pointer-events", "none");
        f.$wrapper && f.$wrapper.css("opacity", 0.7);
      }

      // Prevent link picker / dialog from opening on click/focus
      if (f.$input) {
        f.$input.off("click");
        f.$input.off("focus");
        f.$input.on("focus", function (e) {
          e.preventDefault();
          this.blur();
        });
      }

      // If there's a clear/x or search icon, hide it
      if (f.$wrapper) {
        f.$wrapper.find(".btn, .octicon, .icon, .dropdown-toggle").hide();
      }

      return true;
    };

    // Try immediately, and again shortly after in case rendering delayed.
    if (!makeReadOnly()) {
      setTimeout(makeReadOnly, 200);
      setTimeout(makeReadOnly, 500);
    }
  },
};

erpnext.dimension_filters.forEach((dimension) => {
  frappe.query_reports["Party Ledger"].filters.splice(15, 0, {
    fieldname: dimension["fieldname"],
    label: __(dimension["label"]),
    fieldtype: "Link",
    options: dimension["document_type"],
  });
});
