// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt

frappe.realtime.on("reload_open_docs", (data) => {
  if (!cur_frm) return;

  if (
    cur_frm.doc.doctype === data.doctype &&
    (!data.name || cur_frm.doc.name === data.name)
  ) {
    cur_frm.reload_doc();
  }
});

frappe.ui.form.on("Manufacturing Plan", {
  on_load: function (frm) {
    if (frm.doc.workstation) {
      frappe.db.get_doc("Workstation", frm.doc.workstation).then((doc) => {
        frm.set_value("company", doc.company);
      });
    }
  },
  after_save: function (frm) {
    setTimeout(() => {
      console.log("reloading...")
      frm.reload_doc();
    }, 1500);
  },
  refresh: function (frm) {

    // frm.set_df_property("sales_order", "cannot_add_rows", true);
    // frm.set_df_property("sales_order", "cannot_delete_rows", true);
    // frm.set_df_property("sales_order", "cannot_delete_all_rows", true);

    // // 2. Force hide using CSS selectors (as a fallback for persistent buttons)
    // frm.fields_dict['sales_order'].grid.wrapper.find('.grid-add-row').hide();
    // frm.fields_dict['sales_order'].grid.wrapper.find('.grid-remove-rows').hide();
    // // Check if the document is submitted
    // if (frm.doc.is_started) {
    //   frm.add_custom_button(__("Finish Manufacturing"), function () {
    //     frappe.db.set_value(
    //       frm.doctype,
    //       frm.doc.name,
    //       "actual_end_date_time",
    //       frappe.datetime.now_datetime()
    //     );
    //     frappe.db.set_value(frm.doctype, frm.doc.name, "status", "Completed");
    //     frappe.db.set_value(frm.doctype, frm.doc.name, "is_started", 0);
    //     frm.reload_doc();
    //   });
    // }
    // if (frm.doc.workstation) {
    //   frappe.db.get_doc("Workstation", frm.doc.workstation).then((doc) => {
    //     frm.set_value("company", doc.company);
    //   });
    // }
  },
  digital_box_status: function (frm) {
    // if (frm.doc.digital_box_status == "Completed") {
    //   frm.doc.status = "Kiln Out";
    //   frm.refresh_field("status");
    // } else if (frm.doc.digital_box_status == "Running") {
    //   frm.doc.status = "Running (digital)";
    //   frm.refresh_field("status");
    // }
  },
  status: function (frm) {
    if (frm.doc.status == "Running (digital)") {
      frm.doc.digital_box_status = "Running";

      frm.refresh_field("digital_box_status");
    } else if (frm.doc.status == "Kiln Out") {
      frm.doc.digital_box_status = "Completed";

      frm.refresh_field("digital_box_status");
    }
    else if (frm.doc.status == "Packing Completed") {
      frm.doc.packing_box_status = "Completed";

      frm.refresh_field("packing_box_status");
    }
  },
  // packing_box_status: function (frm) {
  //   if (frm.doc.packing_box_status == "Running") {
  //     frm.doc.status = "Running";

  //     frm.refresh_field("status");
  //   } else if (frm.doc.packing_box_status == "Completed") {
  //     frm.doc.status = "Cutting";

  //     frm.refresh_field("status");
  //   }
  // },
  workstation: function (frm) {
    if (frm.doc.workstation && frm.doc.item_group) {
      frappe.db.get_doc("Workstation", frm.doc.workstation).then((doc) => {
        let row = doc.item_group_capacity.find(
          (r) => r.item_group === frm.doc.item_group
        );
        if (row) {
          let time_per_unit = row.time_per_unit;
          // Do something with the value
          console.log("Time per unit:", time_per_unit);

          // Example: set it in a field
          frm.set_value("time_per_unit", time_per_unit);
        } else {
          frappe.msgprint(
            `No matching item group found in Workstation ${frm.doc.workstation}.\nUsing Default Capacity.`
          );
          (async () => {
            const capacity = await calculate_default_capacity(
              frm.doc.workstation
            );
            console.log("Per unit capacity:", capacity);
            frm.set_value("time_per_unit", capacity);
          })();
        }
      });
    }
    if (frm.doc.workstation) {
      frappe.db.get_doc("Workstation", frm.doc.workstation).then((doc) => {
        frm.set_value("company", doc.company);
      });
    }
  },
  total_planned_qty: function (frm) {
    if (frm.doc.total_planned_qty > frm.doc.sub_total) {
      let additional_qty = frm.doc.total_planned_qty - frm.doc.sub_total
      frm.set_value("additional_qty", additional_qty);
    } else {
      frm.set_value("total_planned_qty", sub_total);
    }
  },
  additional_qty: function (frm) {
    let total_additional_qty = flt(frm.doc.additional_qty) || 0;

    if (frm.doc.sales_order && frm.doc.sales_order.length > 0) {
      console.log("Calculating total additional qty from item group capacity");
      frm.doc.sales_order.forEach((row) => {
        total_additional_qty += flt(row.to_plan_qty);
      });
    }

    frm.set_value("total_planned_qty", total_additional_qty);
    frm.refresh_field("total_planned_qty");
  },
  remove_sales_order: function (frm) {
    // Use all child rows, not only selected ones
    const rows = frm.doc.sales_order || [];

    if (!rows.length) {
      frappe.msgprint("No sales order rows found.");
      return;
    }

    // Build HTML table for dialog preview
    const buildTableHtml = (rows) => {
      let html = `<div style="max-height:360px; overflow:auto;">
      <table class="table table-bordered">
        <thead>
          <tr>
            <th style="width:30px">
              <input type="checkbox" id="so_chk_all" />
            </th>
            <th>Sales Order</th>
            <th>Sales Order Title</th>
            <th>Date</th>
            <th>Delivery Date</th>
            <th>Packing Type</th>
            <th>To Deliver Qty</th>
            <th>Pending To Plan</th>
          </tr>
        </thead>
        <tbody>`;

      rows.forEach((r) => {
        html += `
        <tr data-name="${r.name}">
          <td>
            <input type="checkbox" class="so_row_chk" data-name="${r.name}" />
          </td>
          <td>${frappe.utils.escape_html(r.sales_order || "")}</td>
          <td>${frappe.utils.escape_html(r.sales_order_title || "")}</td>
          <td>${frappe.utils.escape_html(r.date || "")}</td>
          <td>${frappe.utils.escape_html(r.delivery_date || "")}</td>
          <td>${frappe.utils.escape_html(r.packing_type || "")}</td>
          <td>${frappe.utils.escape_html(r.to_deliver_qty || "0")}</td>
          <td>${frappe.utils.escape_html(
          r.to_plan_qty || r.pending_qty || "0"
        )}</td>
        </tr>`;
      });

      html += `</tbody></table></div>`;
      return html;
    };


    const d = new frappe.ui.Dialog({
      title: __("All Sales Orders"),
      size: "extra-large",
      fields: [
        { fieldtype: "HTML", fieldname: "table_html", label: __("Preview") },
      ],
      primary_action_label: __("Remove Selected"),
      primary_action: () => {
        const $wrapper = d.fields_dict.table_html.$wrapper;
        const checked = $wrapper
          .find(".so_row_chk:checked")
          .map(function () {
            return $(this).attr("data-name");
          })
          .get();

        if (!checked.length) {
          frappe.msgprint("No rows checked for removal.");
          return;
        }

        // map to actual rows in frm.doc.sales_order and gather their idx
        const toRemove = checked
          .map((name) => {
            const row = frm.doc.sales_order.find((r) => r.name === name);
            return row
              ? {
                name: row.name,
                idx: row.idx,
                sales_order_item_ref: row.sales_order_item_ref,
                to_plan_qty: row.to_plan_qty,
              }
              : null;
          })
          .filter(Boolean);

        if (!toRemove.length) {
          frappe.msgprint(
            "Selected rows were not found (they may have been removed)."
          );
          d.hide();
          return;
        }

        // Sort by idx descending to avoid index shifting
        toRemove.sort((a, b) => b.idx - a.idx);

        console.log(toRemove);

        frappe.call({
          method:
            "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.remove_sales_order_planned_qty",
          args: {
            rows: toRemove,
          },
          callback: function (data) {
            console.log("return", data.message);
            // Remove rows robustly
            toRemove.forEach((r) => {
              try {
                // Prefer grid.remove by zero-based index
                frm.fields_dict.sales_order.grid.remove(r.idx - 1);
              } catch (e) {
                // Fallback: find the grid row by name and remove it
                const grid_row = frm.fields_dict.sales_order.grid.get_row(
                  r.name
                );
                if (grid_row) {
                  grid_row.remove();
                } else {
                  // As a last resort, remove from frm.doc and refresh
                  const i = frm.doc.sales_order.findIndex(
                    (x) => x.name === r.name
                  );
                  if (i !== -1) {
                    frm.doc.sales_order.splice(i, 1);
                  }
                }
              }
            });

            frm.refresh_field("sales_order");
            d.hide();
            frappe.msgprint(__(`${toRemove.length} row(s) removed.`));
            frm.save();
          },
        });
      },
    });

    d.show();
    d.fields_dict.table_html.$wrapper.html(buildTableHtml(rows));

    // wire select-all after content is attached
    d.fields_dict.table_html.$wrapper
      .find("#so_chk_all")
      .on("change", function () {
        const checked = $(this).is(":checked");
        d.fields_dict.table_html.$wrapper
          .find(".so_row_chk")
          .prop("checked", checked);
      });
  },
  get_sales_order: function (frm) {
    if (!frm.doc.item_code) {
      frappe.msgprint("Please select an Item Code first.");
      return;
    }

    if (!frm.doc.workstation) {
      frappe.msgprint("Please select a Workstation first.");
      return;
    }

    let order_list = frm.doc.sales_order.map((e) => e.sales_order);
    console.log(order_list);

    frappe.call({
      method:
        "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.get_sales_orders_pending_to_plan",
      args: { item_code: frm.doc.item_code, company: frm.doc.company, existing_sales_order_list: order_list },
      callback: function (r) {
        if (!(r.message && r.message.length)) {
          frappe.msgprint("No Sales Orders found with pending plan qty.");
          return;
        }

        const rows = r.message;

        // Build HTML table for dialog
        let table_html = `
      <div style="max-height:400px; overflow:auto;">
      <table class="table table-bordered">
        <thead>
          <tr>
            <th style="width:40px"><input type="checkbox" id="__select_all_so" /></th>
            <th>Sales Order</th>
            <th>Sales Order Title</th>
            <th>Date</th>
            <th>Delivery Date</th>
            <th>Packing Type</th>
            <th>To Deliver Qty</th>
            <th style="width:250px; text-align:center; display:none;">Sales Order Item Ref</th>
            <th style="width:150px; text-align:center; display:none;">Ordered Qty</th>
            <th style="width:150px; text-align:center;">Pending To Plan</th>
          </tr>
        </thead>
        <tbody>
    `;

        rows.forEach((d, idx) => {
          const cb_id = `so_cb_${idx}`;
          table_html += `
        <tr data-idx="${idx}" data-so-item="${frappe.utils.escape_html(
            d.sales_order_item || ""
          )}">
          <td style="vertical-align:middle">
            <input type="checkbox" id="${cb_id}" class="so_select_cb" data-idx="${idx}" />
          </td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.sales_order || ""
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.sales_order_title || ""
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.transaction_date || ""
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.delivery_date || ""
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.packing_type || ""
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.pending_to_deliver_qty || ""
          )}</td>
          <td style="vertical-align:middle; display:none">${frappe.utils.escape_html(
            d.sales_order_item || ""
          )}</td>
          <td style="vertical-align:middle; display:none">${frappe.utils.escape_html(
            d.ordered_qty == null ? "" : d.ordered_qty
          )}</td>
          <td style="vertical-align:middle">${frappe.utils.escape_html(
            d.pending_to_plan_qty == null ? "" : d.pending_to_plan_qty
          )}</td>
        </tr>
      `;
        });

        table_html += `</tbody></table></div>`;

        // Create dialog
        const d = new frappe.ui.Dialog({
          title: __("Add Sales Orders to Plan"),
          size: "extra-large",
          fields: [
            {
              fieldtype: "HTML",
              fieldname: "orders_html",
              options: table_html,
            },
            {
              fieldtype: "Button",
              fieldname: "add_selected",
              label: __("Add Selected"),
            },
            {
              fieldtype: "Button",
              fieldname: "cancel_btn",
              label: __("Cancel"),
            },
          ],
          primary_action_label: __("Add Selected"),
          primary_action(values) {
            // Primary action will perform the same add logic as the Add button
            const wrapper = d.get_field("orders_html").$wrapper;

            // collect checked indexes
            const selected = [];
            wrapper.find(".so_select_cb:checked").each(function () {
              const idx = $(this).data("idx");
              if (typeof idx !== "undefined") selected.push(parseInt(idx, 10));
            });

            console.log(selected);

            if (!selected.length) {
              frappe.msgprint(
                __("Please select at least one Sales Order to add.")
              );
              return;
            }

            // Build a set of existing sales_order_item_ref to avoid duplicates
            const existing_refs = (frm.doc.sales_order || []).map(row => row.sales_order_item);
            console.log(frm.doc.sales_order);

            // Add each selected row to frm.sales_order (skipping duplicates)
            let actuallyAdded = 0;
            selected.forEach((i) => {
              const drow = rows[i];
              if (!drow) return;
              console.log("drow", drow.sales_order_item);
              console.log("existing_refs", existing_refs);
              console.log("checking", existing_refs.includes(drow.sales_order_item));
              // skip if already present
              if (
                drow.sales_order_item &&
                existing_refs.includes(drow.sales_order_item)
              ) {
                return;
              }

              const child = frm.add_child("sales_order");
              // populate fields - adjust names to match your child table fieldnames
              child.sales_order = drow.sales_order;
              child.sales_order_title = drow.sales_order_title;
              child.date = drow.transaction_date;
              child.delivery_date = drow.delivery_date;
              child.to_deliver_qty = drow.pending_to_deliver_qty;
              child.packing_type = drow.packing_type;
              child.to_plan_qty = drow.pending_to_plan_qty;
              child.sales_order_item = drow.sales_order_item;
              child.ordered_qty = drow.ordered_qty;

              if (drow.sales_order_item)
                existing_refs.push(drow.sales_order_item);
              actuallyAdded++;
            });

            // Recalculate total_planned_qty (sum of ordered_qty)
            let total = 0;
            (frm.doc.sales_order || []).forEach((d) => {
              total += d.to_plan_qty || 0;
            });
            frm.set_value("sub_total", total);

            frm.refresh_field("sales_order");
            frm.refresh_field("sub_total");
            console.log(frm.doc.sub_total);
            console.log(frm.doc.total_planned_qty);

            if (!frm.doc.total_planned_qty) {
              frm.set_value("total_planned_qty", total);
            }

            if (frm.doc.sub_total > frm.doc.total_planned_qty) {
              frm.set_value("total_planned_qty", total);
            } else {
              let additional_qty = frm.doc.total_planned_qty - frm.doc.sub_total;
              frm.set_value("additional_qty", additional_qty);
            }

            d.hide();
            frappe.msgprint(__(`${actuallyAdded} Sales Order(s) added.`));
          },
        });

        // When dialog is shown, wire up select-all and button handlers
        d.show();

        const wrapper = d.get_field("orders_html").$wrapper;

        // select all checkbox handler
        wrapper.on("change", "#__select_all_so", function () {
          const checked = $(this).is(":checked");
          wrapper.find(".so_select_cb").prop("checked", checked);
        });

        // Connect the inline "Add Selected" button to trigger the primary action (same behavior)
        $(d.body).on(
          "click",
          "button[data-fieldname='add_selected']",
          function (ev) {
            ev && ev.preventDefault();
            d.get_primary_btn().trigger("click");
          }
        );

        // Cancel button
        $(d.body).on(
          "click",
          "button[data-fieldname='cancel_btn']",
          function (ev) {
            ev && ev.preventDefault();
            d.hide();
          }
        );

        // Optionally set default: check all by default
        wrapper.find(".so_select_cb").prop("checked", true);
        wrapper.find("#__select_all_so").prop("checked", true);

        // Inform user
        frappe.msgprint(`Fetched ${rows.length} Sales Orders.`);
      },
    });
  },

  total_planned_qty: function (frm) {
    let total_duration = 0;
    total_duration =
      flt(frm.doc.total_planned_qty) * flt(frm.doc.time_per_unit);
    frm.set_value("total_job_duration", total_duration);

    console.log("total_planned_qty");
    let total = 0;

    (frm.doc.sales_order || []).forEach((row) => {
      total += flt(row.to_plan_qty);
    });

    let additional_qty = frm.doc.total_planned_qty - total
    frm.set_value("sub_total", total);
    frm.set_value("additional_qty", additional_qty);
  },
});

function open_remove_dialog(frm) {
  let d = new frappe.ui.Dialog({
    title: "Remove Sales Order",
    size: "large",
    fields: [
      {
        fieldname: "html_table",
        fieldtype: "HTML",
      },
    ],
    primary_action_label: "Remove Selected",
    primary_action: function () {
      // your logic
    },
  });

  d.show();

  // now frm.doc.sales_order WILL have rows
  console.log("Inside dialog:", frm.doc.sales_order);
}

async function calculate_default_capacity(workstation) {
  if (!workstation) return 0;

  // Fetch Workstation document (async)
  const doc = await frappe.db.get_doc("Workstation", workstation);

  const kinal_cycle_speed = flt(doc.kinal_cycle_speed) || 0;
  const capacity_margin = flt(doc.capacity_margin) || 0;
  const default_capacity = flt(doc.default_item_group_capacity) || 1; // prevent divide by 0

  const margin_factor = capacity_margin > 0 ? 1 + capacity_margin / 100 : 1;

  // Per-unit capacity (per day, based on your formula)
  const per_unit_capacity =
    1440 * (kinal_cycle_speed / default_capacity) * margin_factor;

  return per_unit_capacity;
}
