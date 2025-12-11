frappe.ui.form.on("Workstation", {
  kinal_cycle_speed: function (frm) {
    update_item_group_capacity(frm);
  },

  // Trigger when capacity_margin changes
  capacity_margin: function (frm) {
    update_item_group_capacity(frm);
    frm.doc.item_group_capacity.forEach((row) => {
      calculate_capacity(frm, row.doctype, row.name);
    });
  },
});

function update_item_group_capacity(frm) {
  let kinal_cycle_speed = flt(frm.doc.kinal_cycle_speed) || 0;
  let capacity_margin = flt(frm.doc.capacity_margin) || 0;

  (frm.doc.item_group_capacity || []).forEach(function (row) {
    // Base capacity calculation
    let capacity = kinal_cycle_speed * flt(row.item_group_factor);

    // Add margin (%)
    if (capacity_margin > 0) {
      capacity = capacity + (capacity * capacity_margin) / 100;
    }

    // Per minute capacity
    let per_minute_capacity = capacity / 60;

    // Update child table values
    frappe.model.set_value(
      row.doctype,
      row.name,
      "item_group_capacity",
      capacity
    );
    frappe.model.set_value(
      row.doctype,
      row.name,
      "time_per_unit",
      per_minute_capacity
    );
  });

  // Refresh the child table field
  frm.refresh_field("item_group_capacity");
}

frappe.ui.form.on("Workstation Item Group", {
  item_group_factor: function (frm, cdt, cdn) {
    // Get the current child row
    let row = locals[cdt][cdn];

    // Get the field value from parent doctype
    let kinal_cycle_speed = frm.doc.kinal_cycle_speed || 0;

    // Calculate capacity
    let capacity = flt(kinal_cycle_speed) * flt(row.item_group_factor);

    // Add capacity_margin%
    if (capacity_margin > 0) {
      capacity = capacity + (capacity * capacity_margin) / 100;
    }

    //per unit capacity
    let per_minute_capacity = capacity / 60;

    // Set the calculated value into child table field
    frappe.model.set_value(cdt, cdn, "item_group_capacity", capacity);
    frappe.model.set_value(cdt, cdn, "time_per_unit", per_minute_capacity);
  },
});

function calculate_capacity(frm, cdt, cdn) {
  let row = locals[cdt][cdn];

  // Get values from parent
  let kinal_cycle_speed = frm.doc.kinal_cycle_speed || 0;
  let capacity_margin = frm.doc.capacity_margin || 0;

  // Calculate base capacity
  let capacity = flt(kinal_cycle_speed) * flt(row.item_group_factor);

  // Apply margin (capacity_margin is assumed to be a percentage, e.g. 20 means +20%)
  capacity = capacity * (1 + flt(capacity_margin) / 100);

  // per unit capacity (per minute)
  let per_minute_capacity = capacity / 60;

  // Update child table fields
  frappe.model.set_value(cdt, cdn, "item_group_capacity", capacity);
  frappe.model.set_value(cdt, cdn, "time_per_unit", per_minute_capacity);
}
