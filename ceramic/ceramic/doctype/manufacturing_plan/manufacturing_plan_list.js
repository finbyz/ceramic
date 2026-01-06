frappe.listview_settings["Manufacturing Plan"] = {
  get_indicator: function (doc) {
    if (doc.status === "Planned") {
      return [__(doc.status), "grey", "status,=," + doc.status];
    } else if (doc.status === "Sampling") {
      return [__(doc.status), "yellow", "status,=," + doc.status];
    } else if (doc.status === "Matching Completed") {
      return [__(doc.status), "orange", "status,=," + doc.status];
    } else if (doc.status === "Running (digital)") {
      return [__(doc.status), "blue", "status,=," + doc.status];
    } else if (doc.status === "Kiln Out") {
      return [__(doc.status), "green", "status,=," + doc.status];
    } else if (doc.status === "Packing Completed") {
      return [__(doc.status), "green", "status,=," + doc.status];
    } else if (doc.status === "On Hold") {
      return [__(doc.status), "red", "status,=," + doc.status];
    }
  },
  onload(listview) {

    // Wait a bit to ensure the actions menu is ready
    setTimeout(() => {

      try {
        listview.page.add_actions_menu_item(__("Update Sequence"), () => {
          open_update_sequence_dialog(listview);
        });
        listview.page.add_actions_menu_item(__("Auto Correct Sequence"), () => {
          open_refresh_sequence_dialog(listview);
        });
      } catch (e) {

      }
    }, 250);
  },

  refresh: function (listview) {
    if (frappe.session.user !== "Administrator") {

      if (frappe.user_roles.includes("Manufacturing Dashboard User")) {
        // 1. Hide the entire list of documents
        listview.$page.find('.layout-main-section').hide();

        // 2. Show a custom message so the screen isn't just broken
        if (!$('.no-permission-msg').length) {
          listview.$page.find('.page-content').append(`
                    <div class="no-permission-msg" style="text-align: center; margin-top: 100px;">
                        <h3>Access Restricted</h3>
                        <p>You are authorized to view the Dashboard only.</p>
                    </div>
                `);
        }

        // 3. Hide the 'New' button and filter area
        listview.$page.find('.primary-action').hide();
        listview.$page.find('.filter-area').hide();
      }
      return;
    }
  }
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


  if (!selected || !selected.length) {
    frappe.msgprint(__("Please select at least one document."));
    return;
  }

  const names = selected.map((s) => s.name || s._name);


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



      frappe.call({
        method:
          "ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d.fix_workstation_time_and_sequence",
        args: {
          workstation: data.workstation,
        },
        callback: (r) => {

          frappe.msgprint(r.message || __("Done"));
          listview.refresh();
        },
        error: (err) => {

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
