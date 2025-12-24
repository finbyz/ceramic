frappe.listview_settings["Manufacturing Plan"] = {
  onload(listview) {
    console.log("listview onload for", listview.doctype);

    // Wait a bit to ensure the actions menu is ready
    setTimeout(() => {
      console.log("Registering Update Sequence action");
      try {
        listview.page.add_actions_menu_item(__("Update Sequence"), () => {
          console.log("Update Sequence clicked");
          open_update_sequence_dialog(listview);
        });
        listview.page.add_actions_menu_item(__("Auto Correct Sequence"), () => {
          console.log("Update Sequence clicked");
          open_refresh_sequence_dialog(listview);
        });
      } catch (e) {
        console.error("Failed to add actions menu item:", e);
      }
    }, 250);
  },
};

function htmlEscape(str) {
  // simple safe escaping
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function open_refresh_sequence_dialog(listview) {
  const selected = listview.get_checked_items();
  console.log("selected rows:", selected);

  if (!selected || !selected.length) {
    frappe.msgprint(__("Please select at least one document."));
    return;
  }

  const names = selected.map((s) => s.name || s._name);
  console.log("names:", names);

  // Create dialog
  const d = new frappe.ui.Dialog({
    title: __("Update Sequence"),
    fields: [
      {
        fieldtype: "Link",
        fieldname: "workstation",
        label: __("Workstation"),
        options: "Workstation",
        reqd: 1,
      },
    ],
    primary_action_label: __("Process"),
    primary_action() {
      const data = d.get_values();
      if (!data) return;

      console.log("Processing with value:", data.sequence);

      frappe.call({
        method:
          "ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d.fix_workstation_time_and_sequence",
        args: {
          workstation: data.workstation,
        },
        callback: (r) => {
          console.log("Server response:", r);
          frappe.msgprint(r.message || __("Done"));
          listview.refresh();
        },
        error: (err) => {
          console.error("Backend error", err);
          frappe.msgprint({
            title: __("Error"),
            message: __("Server error occurred"),
          });
        },
        always: () => {
          d.hide();
        },
      });
    },
  });

  // // Render selected names safely
  // const html = `<div style="max-height:200px; overflow:auto"><ul>${names
  //   .map((n) => `<li>${htmlEscape(n)}</li>`)
  //   .join("")}</ul></div>`;
  // d.fields_dict.selected_docs_html.$wrapper.html(html);

  console.log("Showing dialog");
  d.show();
}

function open_update_sequence_dialog(listview) {
  const selected = listview.get_checked_items();
  console.log("selected rows:", selected);

  if (!selected || !selected.length) {
    frappe.msgprint(__("Please select at least one document."));
    return;
  }

  const names = selected.map((s) => s.name || s._name);
  console.log("names:", names);

  // Create dialog
  const d = new frappe.ui.Dialog({
    title: __("Update Sequence"),
    fields: [
      {
        fieldtype: "HTML",
        fieldname: "selected_docs_html",
        label: __("Selected"),
      },
      {
        fieldtype: "Int",
        fieldname: "sequence",
        label: __("Sequence start"),
        reqd: 1,
      },
    ],
    primary_action_label: __("Process"),
    primary_action() {
      const data = d.get_values();
      if (!data) return;

      console.log("Processing with value:", data.sequence);

      frappe.call({
        method:
          "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.bulk_sequence_update",
        args: {
          selected_list: names,
          new_sequence: data.sequence,
        },
        callback: (r) => {
          console.log("Server response:", r);
          frappe.msgprint(r.message || __("Done"));
          listview.refresh();
        },
        error: (err) => {
          console.error("Backend error", err);
          frappe.msgprint({
            title: __("Error"),
            message: __("Server error occurred"),
          });
        },
        always: () => {
          d.hide();
        },
      });
    },
  });

  // Render selected names safely
  const html = `<div style="max-height:200px; overflow:auto"><ul>${names
    .map((n) => `<li>${htmlEscape(n)}</li>`)
    .join("")}</ul></div>`;
  d.fields_dict.selected_docs_html.$wrapper.html(html);

  console.log("Showing dialog");
  d.show();
}
