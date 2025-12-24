frappe.listview_settings["Sales Order"] = {
  add_fields: [
    "base_grand_total",
    "customer_name",
    "currency",
    "delivery_date",
    "per_delivered",
    "per_billed",
    "status",
    "order_type",
    "name",
    "skip_delivery_note",
    "workflow_state",
  ],
  get_indicator: function (doc) {
    if (doc.status === "Closed") {
      // Closed
      return [__("Closed"), "green", "status,=,Closed"];
    } else if (doc.status === "On Hold") {
      // on hold
      return [__("On Hold"), "orange", "status,=,On Hold"];
    } else if (doc.status === "Completed") {
      return [__("Completed"), "green", "status,=,Completed"];
    } else if (!doc.skip_delivery_note && flt(doc.per_delivered, 6) < 100) {
      if (frappe.datetime.get_diff(doc.delivery_date) < 0) {
        // not delivered & overdue
        return [
          __("Overdue"),
          "red",
          "per_delivered,<,100|delivery_date,<,Today|status,!=,Closed",
        ];
      } else if (
        flt(doc.per_delivered, 6) < 100 &&
        doc.workflow_state == "Applied"
      ) {
        // not delivered & not billed
        return [
          __("Applied"),
          "blue",
          "per_delivered,<,100|per_billed,<,100|status,!=,Closed,workflow_state,=,Applied",
        ];
      } else if (flt(doc.grand_total) === 0) {
        // not delivered (zero-amount order)
        return [
          __("To Deliver"),
          "orange",
          "per_delivered,<,100|grand_total,=,0|status,!=,Closed",
        ];
      } else if (flt(doc.per_billed, 6) < 100) {
        // not delivered & not billed
        return [
          __("To Deliver and Bill"),
          "orange",
          "per_delivered,<,100|per_billed,<,100|status,!=,Closed",
        ];
      } else {
        // not billed
        return [
          __("To Deliver"),
          "orange",
          "per_delivered,<,100|per_billed,=,100|status,!=,Closed",
        ];
      }
    } else if (
      flt(doc.per_delivered, 6) === 100 &&
      flt(doc.grand_total) !== 0 &&
      flt(doc.per_billed, 6) < 100
    ) {
      // to bill
      return [
        __("To Bill"),
        "orange",
        "per_delivered,=,100|per_billed,<,100|status,!=,Closed",
      ];
    } else if (doc.skip_delivery_note && flt(doc.per_billed, 6) < 100) {
      return [__("To Bill"), "orange", "per_billed,<,100|status,!=,Closed"];
    }
  },
  onload: function (listview) {
    var method =
      "erpnext.selling.doctype.sales_order.sales_order.close_or_unclose_sales_orders";

    listview.page.add_menu_item(__("Close"), function () {
      listview.call_for_selected_items(method, { status: "Closed" });
    });

    listview.page.add_menu_item(__("Re-open"), function () {
      listview.call_for_selected_items(method, { status: "Submitted" });
    });

    listview.page.add_actions_menu_item(__("Manufacturing Plan"), () => {
      let selected = listview.get_checked_items();

      if (!selected.length) {
        frappe.msgprint(__("Please select at least one Sales Order."));
        return;
      }

      let names = selected.map((d) => d.name);
      let names_html = names.join("<br>");

      frappe.call({
        method: "frappe.client.get",
        args: {
          doctype: "Sales Order",
          name: names[0],
        },
        callback: function (r) {
          if (!r.message || !r.message.company) {
            frappe.msgprint(__("Company not found in Sales Order."));
            return;
          }

          frappe.call({
            method: "frappe.client.get_list",
            args: {
              doctype: "Workstation",
              filters: { company: r.message.company },
              fields: ["name"],
              order_by: "name asc",
              limit_page_length: 1,
            },
            callback: function (res) {
              let workstation = res.message?.[0]?.name || "";

              // ✅ Create dialog AFTER workstation is ready
              let dialog = new frappe.ui.Dialog({
                title: __("Create Manufacturing Plan"),
                fields: [
                  {
                    fieldtype: "HTML",
                    fieldname: "orders_html",
                    options: `<b>Selected Sales Orders:</b><br>${names_html}`,
                  },
                  {
                    label: "Workstation",
                    fieldname: "workstation",
                    fieldtype: "Link",
                    options: "Workstation",
                    default: workstation,
                    reqd: 1,
                  },
                  {
                    label: "Item Group",
                    fieldname: "item_group",
                    fieldtype: "Link",
                    options: "Item Group",
                  },
                  { fieldtype: "Section Break" },
                  {
                    label: "Merge with Existing",
                    fieldname: "merge_with_existing",
                    fieldtype: "Check",
                    default: 0,
                  },
                  { fieldtype: "Column Break" },
                  {
                    label: "High Priority",
                    fieldname: "high_priority",
                    fieldtype: "Check",
                    default: 0,
                  },
                ],
                primary_action_label: "Create",
                primary_action(values) {
                  frappe.call({
                    method:
                      "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.create_manufacturing_plan",
                    args: {
                      sales_orders: names,
                      workstation: values.workstation,
                      merge_with_existing: values.merge_with_existing,
                      high_priority: values.high_priority,
                      item_group: values.item_group || null,
                    },
                    callback(r) {
                      console.log("response", r);
                      if (r.message && r.message.created_plans) {
                        let created_plans = r.message.created_plans;
                        let plans_links = created_plans
                          .map(
                            (plan) =>
                              `<a href="/app/manufacturing-plan/${plan}" target="_blank">${plan}</a>`
                          )
                          .join("<br>");

                        frappe.msgprint(
                          __(
                            `Manufacturing Plans created successfully:<br>${plans_links}`
                          )
                        );
                      } else {
                        frappe.msgprint(r.message);
                      }
                      dialog.hide();
                    },
                  });
                },
              });

              dialog.show();
            },
          });
        },
      });
    });
  },
};
