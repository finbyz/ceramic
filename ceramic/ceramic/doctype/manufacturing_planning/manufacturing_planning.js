// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt

frappe.ui.form.on("Manufacturing Planning", {
  item_group: function (frm) {
    check_and_fetch_capacity(frm);
  },
  workstation: function (frm) {
    check_and_fetch_capacity(frm);
  },
  get_sales_order: function (frm) {
    frappe.call({
      method: "get_unplanned_sales_orders",
      item_code: frm.doc.item_code,
      callback: function (r) {
        console.log(r.message);
        refresh_field("sales_orders");
      },
    });
  },
});

function check_and_fetch_capacity(frm) {
  if (frm.doc.item_group && frm.doc.workstation) {
    frappe.db
      .get_list("Workstation Capacity", {
        filters: {
          item_group: frm.doc.item_group,
          workstation: frm.doc.workstation,
        },
        fields: ["name", "capacity", "time_per_unit"],
        limit: 1, // fetch only one record
      })
      .then((records) => {
        if (records.length) {
          let record = records[0];
          frm.set_value("time_per_unit", record.time_per_unit || 0);
          frm.refresh_field("time_per_unit");
        } else {
          frappe.msgprint(__("No matching Workstation Capacity found."));
          frm.set_value("time_per_unit", 0);
        }
      });
  }
}
