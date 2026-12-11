//NewV16: In Frappe v16, accessing cur_frm at file load time causes TypeError because cur_frm is not yet ready. Queries moved to form setup hook.
/*
cur_frm.fields_dict.customer.get_query = function (doc) {
  return {
    filters: {
      disabled: 0,
    },
  };
};
cur_frm.set_query("shipping_address_name", function () {
  return {
    query: "frappe.contacts.doctype.address.address.address_query",
    filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer },
  };
});

cur_frm.set_query("customer_address", function () {
  return {
    query: "frappe.contacts.doctype.address.address.address_query",
    filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer },
  };
});
*/
// erpnext.utils.update_child_items = function (opts) {
//   const frm = opts.frm;
//   const cannot_add_row =
//     typeof opts.cannot_add_row === "undefined" ? true : opts.cannot_add_row;
//   const child_docname =
//     typeof opts.cannot_add_row === "undefined" ? "items" : opts.child_docname;
//   this.data = [];
//   let me = this;
//   const dialog = new frappe.ui.Dialog({
//     title: __("Update Items"),
//     fields: [
//       {
//         fieldname: "trans_items",
//         fieldtype: "Table",
//         label: "Items",
//         cannot_add_rows: cannot_add_row,
//         in_place_edit: true,
//         reqd: 1,
//         data: this.data,
//         get_data: () => {
//           return this.data;
//         },
//         fields: [
//           {
//             fieldtype: "Data",
//             fieldname: "docname",
//             read_only: 1,
//             hidden: 1,
//           },
//           {
//             fieldtype: "Link",
//             fieldname: "item_code",
//             options: "Item",
//             in_list_view: 1,
//             read_only: 0,
//             reqd: 1,
//             disabled: 0,
//             columns: 3,
//             label: __("Item Code"),
//             change: function () {
//               let item_code = this.get_value();
//               if (item_code) {
//                 this.grid_row.on_grid_fields_dict.rate.set_value(0);
//               }
//             },
//           },
//           {
//             fieldtype: "Link",
//             fieldname: "packing_type",
//             options: "Packing Type",
//             in_list_view: 1,
//             read_only: 0,
//             // reqd: 1,
//             disabled: 0,
//             columns: 2,
//             label: __("Packing Type"),
//           },
//           {
//             fieldtype: "Float",
//             fieldname: "qty",
//             default: 0,
//             read_only: 0,
//             in_list_view: 1,
//             columns: 1,
//             label: __("Qty"),
//           },
//           {
//             fieldtype: "Float",
//             fieldname: "real_qty",
//             default: 0,
//             read_only: 0,
//             in_list_view: 0,
//             columns: 1,
//             label: __("Real Qty"),
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "sqf_price_list_rate",
//             default: 0,
//             in_list_view: 1,
//             columns: 2,
//             label: __("SQF Price List Rate"),
//             change: function () {
//               let row = this.grid_row;
//               let discount_value =
//                 (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
//                   row.on_grid_fields_dict.discount.get_value()) /
//                 100;
//               let final_sqf_rate =
//                 row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
//                 discount_value;
//               row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "discount",
//             default: 0,
//             in_list_view: 1,
//             columns: 2,
//             label: __("SQF Rate Discount %"),
//             change: function () {
//               let row = this.grid_row;
//               let discount_value =
//                 (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
//                   row.on_grid_fields_dict.discount.get_value()) /
//                 100;
//               let final_sqf_rate =
//                 row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
//                 discount_value;
//               row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "sqf_rate",
//             default: 0,
//             read_only: 0,
//             in_list_view: 1,
//             // columns: 1,
//             permlevel: 1,
//             label: __("SQF Rate"),
//             change: function () {
//               let sqf_rate = this.get_value();
//               if (sqf_rate) {
//                 frappe.db.get_value(
//                   "Item",
//                   this.grid_row.on_grid_fields_dict.item_code.get_value(),
//                   "item_group",
//                   (r) => {
//                     frappe.db.get_value(
//                       "Item Group",
//                       r.item_group,
//                       "sqf_calculation",
//                       (r) => {
//                         if (r.sqf_calculation) {
//                           this.grid_row.on_grid_fields_dict.rate.set_value(
//                             flt(sqf_rate * r.sqf_calculation)
//                           );
//                         } else {
//                           this.grid_row.on_grid_fields_dict.rate.set_value(
//                             flt(sqf_rate * 15.5)
//                           );
//                         }
//                       }
//                     );
//                   }
//                 );
//               }
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "rate",
//             default: 0,
//             read_only: 0,
//             in_list_view: 1,
//             // columns: 1,
//             permlevel: 2,
//             label: __("Rate"),
//           },
//           //  {
//           // 	fieldtype: 'Currency',
//           // 	fieldname: "discounted_rate",
//           // 	default: 0,
//           // 	read_only: 0,
//           // 	in_list_view: 1,
//           // 	// columns: 1,
//           // 	permlevel: 1,
//           // 	label: __('Discounted Rate')
//           // }
//         ],
//       },
//     ],
//     primary_action: function () {
//       const trans_items = this.get_values()["trans_items"];
//       frappe.call({
//         method: "ceramic.update_item.update_child_qty_rate",
//         freeze: true,
//         args: {
//           parent_doctype: frm.doc.doctype,
//           trans_items: trans_items,
//           parent_doctype_name: frm.doc.name,
//           child_docname: child_docname,
//           from_js: 1,
//         },
//         callback: function () {
//           frm.reload_doc();
//         },
//       });
//       this.hide();
//       refresh_field("items");
//     },
//     primary_action_label: __("Update"),
//   });

//   frm.doc[opts.child_docname].forEach((d) => {
//     dialog.fields_dict.trans_items.df.data.push({
//       docname: d.name,
//       name: d.name,
//       item_code: d.item_code,
//       qty: d.qty,
//       sqf_rate: d.sqf_rate,
//       rate: d.rate,
//       discounted_rate: d.discounted_rate,
//       real_qty: d.real_qty,
//       sqf_price_list_rate: d.sqf_price_list_rate,
//       discount: d.discount,
//     });
//     this.data = dialog.fields_dict.trans_items.df.data;
//     dialog.fields_dict.trans_items.grid.refresh();
//   });
//   dialog.show();
// };

// erpnext.utils.update_child_items = function (opts) {
//   const frm = opts.frm;
//   const cannot_add_row =
//     typeof opts.cannot_add_row === "undefined" ? true : opts.cannot_add_row;
//   const child_docname =
//     typeof opts.child_docname === "undefined" ? "items" : opts.child_docname;

//   this.data = [];
//   let me = this;

//   const dialog = new frappe.ui.Dialog({
//     title: __("Update Items"),
//     fields: [
//       {
//         fieldname: "trans_items",
//         fieldtype: "Table",
//         label: __("Items"),
//         cannot_add_rows: cannot_add_row,
//         in_place_edit: true,
//         reqd: 1,
//         data: this.data,
//         get_data: () => {
//           return this.data;
//         },
//         fields: [
//           {
//             fieldtype: "Data",
//             fieldname: "docname",
//             read_only: 1,
//             hidden: 1,
//           },
//           {
//             fieldtype: "Link",
//             fieldname: "item_code",
//             options: "Item",
//             in_list_view: 1,
//             reqd: 1,
//             columns: 3,
//             label: __("Item Code"),
//             change: function () {
//               let item_code = this.get_value();
//               if (item_code) {
//                 this.grid_row.on_grid_fields_dict.rate.set_value(0);
//               }
//             },
//           },
//           {
//             fieldtype: "Link",
//             fieldname: "packing_type",
//             options: "Packing Type",
//             in_list_view: 1,
//             columns: 2,
//             label: __("Packing Type"),

//           },
//           {
//             fieldtype: "Float",
//             fieldname: "qty",
//             default: 0,
//             in_list_view: 1,
//             columns: 1,
//             label: __("Qty"),
//           },
//           {
//             fieldtype: "Float",
//             fieldname: "real_qty",
//             default: 0,
//             in_list_view: 0,
//             columns: 1,
//             label: __("Real Qty"),
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "sqf_price_list_rate",
//             default: 0,
//             in_list_view: 1,
//             columns: 2,
//             label: __("SQF Price List Rate"),
//             change: function () {
//               let row = this.grid_row;
//               let discount_value =
//                 (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
//                   row.on_grid_fields_dict.discount.get_value()) / 100;

//               let final_sqf_rate =
//                 row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
//                 discount_value;

//               row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "discount",
//             default: 0,
//             in_list_view: 1,
//             columns: 2,
//             label: __("SQF Rate Discount %"),
//             change: function () {
//               let row = this.grid_row;
//               let discount_value =
//                 (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
//                   row.on_grid_fields_dict.discount.get_value()) / 100;

//               let final_sqf_rate =
//                 row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
//                 discount_value;

//               row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "sqf_rate",
//             default: 0,
//             in_list_view: 1,
//             permlevel: 1,
//             label: __("SQF Rate"),
//             change: function () {
//               let sqf_rate = this.get_value();
//               if (sqf_rate) {
//                 frappe.db.get_value(
//                   "Item",
//                   this.grid_row.on_grid_fields_dict.item_code.get_value(),
//                   "item_group",
//                   (r) => {
//                     frappe.db.get_value(
//                       "Item Group",
//                       r.item_group,
//                       "sqf_calculation",
//                       (ig) => {
//                         let factor = ig.sqf_calculation || 15.5;
//                         this.grid_row.on_grid_fields_dict.rate.set_value(
//                           flt(sqf_rate * factor)
//                         );
//                       }
//                     );
//                   }
//                 );
//               }
//             },
//           },
//           {
//             fieldtype: "Currency",
//             fieldname: "rate",
//             default: 0,
//             in_list_view: 1,
//             permlevel: 2,
//             label: __("Rate"),
//           },
//         ],
//       },
//     ],

//     primary_action_label: __("Update"),
//     primary_action: function () {
//       const trans_items = this.get_values().trans_items;

//       frappe.call({
//         method: "ceramic.update_item.update_child_qty_rate",
//         freeze: true,
//         args: {
//           parent_doctype: frm.doc.doctype,
//           parent_doctype_name: frm.doc.name,
//           child_docname: child_docname,
//           trans_items: trans_items,
//           from_js: 1,
//         },
//         callback: function () {
//           frm.reload_doc();
//         },
//       });

//       this.hide();
//       refresh_field(child_docname);
//     },
//   });

//   // Load existing items into dialog
//   frm.doc[child_docname].forEach((d) => {
//     dialog.fields_dict.trans_items.df.data.push({
//       docname: d.name,
//       name: d.name,
//       item_code: d.item_code,
//       packing_type: d.packing_type,
//       qty: d.qty,
//       real_qty: d.real_qty,
//       sqf_price_list_rate: d.sqf_price_list_rate,
//       discount: d.discount,
//       sqf_rate: d.sqf_rate,
//       rate: d.rate,
//       discounted_rate: d.discounted_rate,
//     });
//   });

//   dialog.fields_dict.trans_items.grid.refresh();

//   // Show dialog
//   dialog.show();

//   // 🔥 Increase dialog width
//   dialog.$wrapper.find(".modal-dialog").css({
//     width: "90%",
//     maxWidth: "1400px",
//   });

//   // // Optional: increase table scroll height
//   // dialog.$wrapper.find(".grid-body").css({
//   //   maxHeight: "65vh",
//   // });
// };

// NewV16: this override used to replace Update Items for every doctype in the session
// (Purchase Order too). Keep core for anything that is not a Sales Order.
if (!erpnext.utils._core_update_child_items) {
  erpnext.utils._core_update_child_items = erpnext.utils.update_child_items;
}
erpnext.utils.update_child_items = function (opts) {
  const frm = opts.frm;
  if (frm.doc.doctype !== "Sales Order") {
    return erpnext.utils._core_update_child_items.call(this, opts);
  }
  const cannot_add_row =
    typeof opts.cannot_add_row === "undefined" ? true : opts.cannot_add_row;
  const child_docname =
    typeof opts.child_docname === "undefined" ? "items" : opts.child_docname;

  this.data = [];
  let me = this;



  const dialog = new frappe.ui.Dialog({
    title: __("Update Items"),
    fields: [
      {
        fieldname: "trans_items",
        fieldtype: "Table",
        label: __("Items"),
        cannot_add_rows: cannot_add_row,
        in_place_edit: true,
        reqd: 1,
        data: this.data,
        get_data: () => {
          return this.data;
        },
        fields: [
          {
            fieldtype: "Data",
            fieldname: "docname",
            read_only: 1,
            hidden: 1,
          },
          {
            fieldtype: "Link",
            fieldname: "item_code",
            options: "Item",
            in_list_view: 1,
            reqd: 1,
            columns: 3,
            label: __("Item Code"),
            change: function () {
              let item_code = this.get_value();
              if (item_code) {
                this.grid_row.on_grid_fields_dict.rate.set_value(0);
                // new row: default Packing Type from the Company, as in the item table
                let grid_row = this.grid_row;
                if (!grid_row.doc.packing_type) {
                  frappe.db.get_value("Company", frm.doc.company, "default_packing_type", (r) => {
                    if (r && r.default_packing_type && !grid_row.doc.packing_type) {
                      grid_row.doc.packing_type = r.default_packing_type;
                      let field = grid_row.on_grid_fields_dict && grid_row.on_grid_fields_dict.packing_type;
                      if (field) field.set_value(r.default_packing_type);
                      else grid_row.refresh();
                    }
                  });
                }
              }
            },
          },
          {
            fieldtype: "Link",
            fieldname: "packing_type",
            options: "Packing Type",
            in_list_view: 1,
            columns: 2,
            label: __("Packing Type"),
          },
          {
            fieldtype: "Float",
            fieldname: "qty",
            default: 0,
            in_list_view: 1,
            columns: 1,
            label: __("Qty"),
          },
          {
            fieldtype: "Float",
            fieldname: "real_qty",
            default: 0,
            in_list_view: 0,
            columns: 1,
            label: __("Real Qty"),
          },
          {
            fieldtype: "Currency",
            fieldname: "sqf_price_list_rate",
            default: 0,
            in_list_view: 1,
            columns: 2,
            label: __("SQF Price List Rate"),
            change: function () {
              let row = this.grid_row;
              let discount_value =
                (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
                  row.on_grid_fields_dict.discount.get_value()) / 100;

              let final_sqf_rate =
                row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
                discount_value;

              row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
            },
          },
          {
            fieldtype: "Currency",
            fieldname: "discount",
            default: 0,
            in_list_view: 1,
            columns: 2,
            label: __("SQF Rate Discount %"),
            change: function () {
              let row = this.grid_row;
              let discount_value =
                (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
                  row.on_grid_fields_dict.discount.get_value()) / 100;

              let final_sqf_rate =
                row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
                discount_value;

              row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
            },
          },
          {
            fieldtype: "Currency",
            fieldname: "sqf_rate",
            default: 0,
            in_list_view: 1,
            permlevel: 1,
            label: __("SQF Rate"),
            change: function () {
              let sqf_rate = this.get_value();
              if (sqf_rate) {
                frappe.db.get_value(
                  "Item",
                  this.grid_row.on_grid_fields_dict.item_code.get_value(),
                  "item_group",
                  (r) => {
                    frappe.db.get_value(
                      "Item Group",
                      r.item_group,
                      "sqf_calculation",
                      (ig) => {
                        let factor = ig.sqf_calculation || 15.5;
                        this.grid_row.on_grid_fields_dict.rate.set_value(
                          flt(sqf_rate * factor)
                        );
                      }
                    );
                  }
                );
              }
            },
          },
          {
            fieldtype: "Currency",
            fieldname: "rate",
            default: 0,
            in_list_view: 1,
            permlevel: 2,
            label: __("Rate"),
          },
        ],
      },
    ],

    primary_action_label: __("Update"),
    primary_action: function () {
      const trans_items = this.get_values().trans_items;

      frappe.call({
        method: "ceramic.ceramic.doc_events.sales_order.delete_sales_order_item_reference_from_manufacturing_plan",
        args: { new_items: trans_items, sales_order: frm.doc.name },
        callback: function (r) {
          console.log(r.message)
        }
      })

      frappe.call({
        method: "ceramic.update_item.update_child_qty_rate",
        freeze: true,
        args: {
          parent_doctype: frm.doc.doctype,
          parent_doctype_name: frm.doc.name,
          child_docname: child_docname,
          trans_items: trans_items,  // ✅ This now includes packing_type automatically
          from_js: 1,
        },
        callback: function () {
          frm.reload_doc();
        },
      });

      this.hide();
      refresh_field(child_docname);
    },
  });

  // Load existing items into dialog
  frm.doc[child_docname].forEach((d) => {
    dialog.fields_dict.trans_items.df.data.push({
      docname: d.name,
      name: d.name,
      item_code: d.item_code,
      packing_type: d.packing_type,  // ✅ Load current packing_type
      qty: d.qty,
      real_qty: d.real_qty,
      sqf_price_list_rate: d.sqf_price_list_rate,
      discount: d.discount,
      sqf_rate: d.sqf_rate,
      rate: d.rate,
      discounted_rate: d.discounted_rate,
    });
  });

  dialog.fields_dict.trans_items.grid.refresh();

  // Show dialog
  dialog.show();

  // 🔥 Increase dialog width
  dialog.$wrapper.find(".modal-dialog").css({
    width: "90%",
    maxWidth: "1400px",
  });
};

//NewV16: Overwriting standard SalesOrderController breaks ERPNext v16 form rendering, and top-level this.frm.cscript.onload / cur_frm.fields_dict throw TypeError because this and cur_frm are not initialized when the script loads. All custom queries and buttons moved to form setup/refresh hooks below, and legacy code is commented out.
/*
erpnext.selling.SalesOrderController = class SalesOrderController extends (
  erpnext.selling.SellingController
) {
  refresh(doc, dt, dn) {
    var me = this;
    // FinByz Changes Start
    // this._super();
    // FinByz Changes Over
    let allow_delivery = false;

    if (doc.docstatus == 1) {
      if (this.frm.doc.per_delivered == 0) {
        this.frm.add_custom_button(__("Unpick All"), () =>
          this.unpick_all(this.frm.doc)
        );
      }

      if (this.frm.has_perm("submit")) {
        if (doc.status === "On Hold") {
          // un-hold
          this.frm.add_custom_button(
            __("Resume"),
            function () {
              me.frm.cscript.update_status("Resume", "Draft");
            },
            __("Status")
          );

          if (flt(doc.per_delivered, 6) < 100 || flt(doc.per_billed) < 100) {
            // close
            this.frm.add_custom_button(
              __("Close"),
              () => this.close_sales_order(),
              __("Status")
            );
          }
        } else if (doc.status === "Closed") {
          // un-close
          this.frm.add_custom_button(
            __("Re-open"),
            function () {
              me.frm.cscript.update_status("Re-open", "Draft");
            },
            __("Status")
          );
        }
      }
      if (doc.status !== "Closed") {
        if (doc.status !== "On Hold") {
          allow_delivery =
            this.frm.doc.items.some(
              (item) =>
                item.delivered_by_supplier === 0 &&
                item.qty > flt(item.delivered_qty)
            ) && !this.frm.doc.skip_delivery_note;

          if (this.frm.has_perm("submit")) {
            if (flt(doc.per_delivered, 6) < 100 || flt(doc.per_billed) < 100) {
              // hold
              this.frm.add_custom_button(
                __("Hold"),
                () => this.hold_sales_order(),
                __("Status")
              );
              // close
              this.frm.add_custom_button(
                __("Close"),
                () => this.close_sales_order(),
                __("Status")
              );
            }
          }
          if (this.frm.doc.per_picked !== 100) {
            this.frm.add_custom_button(
              __("Pick List"),
              () => this.create_pick_list(),
              __("Create")
            );
          }

          // delivery note
          if (
            flt(doc.per_delivered, 6) < 100 &&
            ["Sales", "Shopping Cart"].indexOf(doc.order_type) !== -1 &&
            allow_delivery &&
            doc.workflow_state == "Approved"
          ) {
            // this.frm.add_custom_button(__('Delivery Note'), () => this.make_delivery_note_based_on_delivery_date(), __('Create'));
            this.frm.add_custom_button(
              __("Work Order"),
              () => this.make_work_order(),
              __("Create")
            );
          }

          // FinByz Changes Start
          // sales invoice
          // if(flt(doc.per_billed, 6) < 100) {
          // 	this.frm.add_custom_button(__('Invoice'), () => me.make_sales_invoice(), __('Create'));
          // }
          // FinByz Changes End

          // material request
          if (
            !doc.order_type ||
            (["Sales", "Shopping Cart"].indexOf(doc.order_type) !== -1 &&
              flt(doc.per_delivered, 6) < 100)
          ) {
            this.frm.add_custom_button(
              __("Material Request"),
              () => this.make_material_request(),
              __("Create")
            );
            this.frm.add_custom_button(
              __("Request for Raw Materials"),
              () => this.make_raw_material_request(),
              __("Create")
            );
          }

          // make purchase order
          // FinByz Changes Start
          // this.frm.add_custom_button(__('Purchase Order'), () => this.make_purchase_order(), __('Create'));
          // FinByz Changes End

          // maintenance
          // FinByz Changes Start
          // if(flt(doc.per_delivered, 2) < 100 &&
          // 		["Sales", "Shopping Cart"].indexOf(doc.order_type)===-1) {
          // 	this.frm.add_custom_button(__('Maintenance Visit'), () => this.make_maintenance_visit(), __('Create'));
          // 	this.frm.add_custom_button(__('Maintenance Schedule'), () => this.make_maintenance_schedule(), __('Create'));
          // }
          // FinByz Changes End

          // project
          // FinByz Changes Start
          // if(flt(doc.per_delivered, 2) < 100 && ["Sales", "Shopping Cart"].indexOf(doc.order_type)!==-1 && allow_delivery) {
          // 		this.frm.add_custom_button(__('Project'), () => this.make_project(), __('Create'));
          // }
          // FinByz Changes End

          if (!doc.auto_repeat) {
            this.frm.add_custom_button(
              __("Subscription"),
              function () {
                erpnext.utils.make_subscription(doc.doctype, doc.name);
              },
              __("Create")
            );
          }

          if (doc.docstatus === 1 && !doc.inter_company_order_reference) {
            let me = this;
            frappe.model.with_doc("Customer", me.frm.doc.customer, () => {
              let customer = frappe.model.get_doc(
                "Customer",
                me.frm.doc.customer
              );
              let internal = customer.is_internal_customer;
              let disabled = customer.disabled;
              if (internal === 1 && disabled === 0) {
                me.frm.add_custom_button(
                  "Inter Company Order",
                  function () {
                    me.make_inter_company_order();
                  },
                  __("Create")
                );
              }
            });
          }
        }
        // payment request
        // FinByz Changes Start
        // if(flt(doc.per_billed)<100) {
        // 	this.frm.add_custom_button(__('Payment Request'), () => this.make_payment_request(), __('Create'));
        // 	this.frm.add_custom_button(__('Payment'), () => this.make_payment_entry(), __('Create'));
        // }
        // FinByz Changes End
        this.frm.page.set_inner_btn_group_as_primary(__("Create"));
      }
    }

    if (this.frm.doc.docstatus === 0) {
      this.frm.add_custom_button(
        __("Quotation"),
        function () {
          erpnext.utils.map_current_doc({
            method:
              "erpnext.selling.doctype.quotation.quotation.make_sales_order",
            source_doctype: "Quotation",
            target: me.frm,
            setters: [
              {
                label: "Customer",
                fieldname: "party_name",
                fieldtype: "Link",
                options: "Customer",
                default: me.frm.doc.customer || undefined,
              },
            ],
            get_query_filters: {
              company: me.frm.doc.company,
              docstatus: 1,
              status: ["!=", "Lost"],
            },
          });
        },
        __("Get items from")
      );
    }

    this.order_type(doc);
  }

  order_type() {
    this.toggle_delivery_date();
  }

  toggle_delivery_date() {
    this.frm.fields_dict.items.grid.toggle_reqd(
      "delivery_date",
      this.frm.doc.order_type == "Sales" && !this.frm.doc.skip_delivery_note
    );
  }

  unpick_all(doc, dt, dn) {
    frappe.call({
      method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
      args: {
        sales_order: doc.name,
      },
      callback: function (r) {
        frappe.msgprint(r.message);
      },
    });
  }

  price_list_rate(doc, cdt, cdn) {
    let d = locals[cdt][cdn];
    frappe.call({
      method: "ceramic.ceramic.doc_events.sales_order.get_rate_discounted_rate",
      args: {
        item_code: d.item_code,
        customer: doc.customer,
        company: doc.company,
        so_number: doc.name || null,
      },
      callback: function (r) {
        if (r.message) {
          frappe.model.set_value(cdt, cdn, "rate", r.message.rate);
          frappe.model.set_value(
            cdt,
            cdn,
            "discounted_rate",
            r.message.discounted_rate
          );
        }
      },
    });

    // this.calculate_taxes_and_totals();
  }
  // discounted_rate(frm, cdt, cdn) {
  // 	this.calculate_taxes_and_totals();
  // }
  // calculate_taxes() {
  // 	var me = this;
  // 	this.frm.doc.rounding_adjustment = 0;
  // 	var actual_tax_dict = {};

  // 	// maintain actual tax rate based on idx
  // 	$.each(this.frm.doc["taxes"] || [], function (i, tax) {
  // 		if (tax.charge_type == "Actual") {
  // 			actual_tax_dict[tax.idx] = flt(tax.tax_amount, precision("tax_amount", tax));
  // 		}
  // 	});

  // 	$.each(this.frm.doc["items"] || [], function (n, item) {
  // 		var item_tax_map = me._load_item_tax_rate(item.item_tax_rate);
  // 		$.each(me.frm.doc["taxes"] || [], function (i, tax) {
  // 			// tax_amount represents the amount of tax for the current step
  // 			var current_tax_amount = me.get_current_tax_amount(item, tax, item_tax_map);

  // 			// Adjust divisional loss to the last item
  // 			if (tax.charge_type == "Actual") {
  // 				actual_tax_dict[tax.idx] -= current_tax_amount;
  // 				if (n == me.frm.doc["items"].length - 1) {
  // 					current_tax_amount += actual_tax_dict[tax.idx];
  // 				}
  // 			}

  // 			// accumulate tax amount into tax.tax_amount
  // 			if (tax.charge_type != "Actual" &&
  // 				!(me.discount_amount_applied && me.frm.doc.apply_discount_on == "Grand Total")) {
  // 				tax.tax_amount += current_tax_amount;
  // 			}

  // 			// store tax_amount for current item as it will be used for
  // 			// charge type = 'On Previous Row Amount'
  // 			tax.tax_amount_for_current_item = current_tax_amount;

  // 			// tax amount after discount amount
  // 			tax.tax_amount_after_discount_amount += current_tax_amount;

  // 			// for buying
  // 			if (tax.category) {
  // 				// if just for valuation, do not add the tax amount in total
  // 				// hence, setting it as 0 for further steps
  // 				current_tax_amount = (tax.category == "Valuation") ? 0.0 : current_tax_amount;

  // 				current_tax_amount *= (tax.add_deduct_tax == "Deduct") ? -1.0 : 1.0;
  // 			}

  // 			// note: grand_total_for_current_item contains the contribution of
  // 			// item's amount, previously applied tax and the current tax on that item
  // 			if (i == 0) {
  // 				tax.grand_total_for_current_item = flt(item.discounted_net_amount + current_tax_amount);
  // 			} else {
  // 				tax.grand_total_for_current_item =
  // 					flt(me.frm.doc["taxes"][i - 1].grand_total_for_current_item + current_tax_amount);
  // 			}

  // 			// set precision in the last item iteration
  // 			if (n == me.frm.doc["items"].length - 1) {
  // 				me.round_off_totals(tax);

  // 				// in tax.total, accumulate grand total for each item
  // 				me.set_cumulative_total(i, tax);

  // 				me.set_in_company_currency(tax,
  // 					["total", "tax_amount", "tax_amount_after_discount_amount"]);

  // 				// adjust Discount Amount loss in last tax iteration
  // 				if ((i == me.frm.doc["taxes"].length - 1) && me.discount_amount_applied
  // 					&& me.frm.doc.apply_discount_on == "Grand Total" && me.frm.doc.discount_amount) {
  // 					me.frm.doc.rounding_adjustment = flt(me.frm.doc.grand_total -
  // 						flt(me.frm.doc.discount_amount) - tax.total, precision("rounding_adjustment"));
  // 				}
  // 			}
  // 		});
  // 	});
  // }
  // get_current_tax_amount(item, tax, item_tax_map) {
  // 	var tax_rate = this._get_tax_rate(tax, item_tax_map);
  // 	var current_tax_amount = 0.0;

  // 	if (tax.charge_type == "Actual") {
  // 		// distribute the tax amount proportionally to each item row
  // 		var actual = flt(tax.tax_amount, precision("tax_amount", tax));
  // 		current_tax_amount = this.frm.doc.net_total ?
  // 			((item.net_amount / this.frm.doc.net_total) * actual) : 0.0;

  // 	} else if (tax.charge_type == "On Net Total") {
  // 		current_tax_amount = (tax_rate / 100.0) * item.discounted_net_amount;
  // 	} else if (tax.charge_type == "On Previous Row Amount") {
  // 		current_tax_amount = (tax_rate / 100.0) *
  // 			this.frm.doc["taxes"][cint(tax.row_id) - 1].tax_amount_for_current_item;

  // 	} else if (tax.charge_type == "On Previous Row Total") {
  // 		current_tax_amount = (tax_rate / 100.0) *
  // 			this.frm.doc["taxes"][cint(tax.row_id) - 1].grand_total_for_current_item;
  // 	}

  // 	this.set_item_wise_tax(item, tax, tax_rate, current_tax_amount);

  // 	return current_tax_amount;
  // }
  close_sales_order() {
    let me = this;
    frappe.call({
      method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
      args: {
        sales_order: me.frm.doc.name,
      },
      callback: function (r) {
        if (r.message) {
          frappe.msgprint(r.message);
        }
      },
    });

    // 2️⃣ Update delivered quantities & close
    frappe.call({
      method:
        "ceramic.ceramic.doc_events.sales_order.update_delivered_quantities",
      args: {
        sales_order: me.frm.doc.name,
      },
      freeze: true,
      freeze_message: __("Updating delivered quantities..."),
      callback: (r) => {
        if (r.message && r.message.status === "error") {
          frappe.msgprint({
            title: __("Error"),
            indicator: "red",
            message: r.message.message,
          });
          return;
        }

        frappe.msgprint({
          title: __("Success"),
          indicator: "green",
          message: r.message.message,
        });

        // ✅ Correct usage
        me.frm.cscript.update_status("Close", "Closed");
        me.frm.reload_doc();
      },
    });
  }

  update_status(label, status) {
    var doc = this.frm.doc;
    var me = this;
    frappe.ui.form.is_saving = true;
    frappe.call({
      method: "erpnext.selling.doctype.sales_order.sales_order.update_status",
      args: { status: status, name: doc.name },
      callback: function (r) {
        me.frm.reload_doc();
      },
      always: function () {
        frappe.ui.form.is_saving = false;
      },
    });
  }
  // Finbyz Changes Start
  create_pick_list() {
    frappe.model.open_mapped_doc({
      method: "ceramic.ceramic.doc_events.sales_order.make_pick_list",
      frm: this.frm,
    });
  }
  make_delivery_note_based_on_delivery_date() {
    var me = this;

    var delivery_dates = [];
    $.each(this.frm.doc.items || [], function (i, d) {
      if (!delivery_dates.includes(d.delivery_date)) {
        delivery_dates.push(d.delivery_date);
      }
    });

    var item_grid = this.frm.fields_dict["items"].grid;
    if (!item_grid.get_selected().length && delivery_dates.length > 1) {
      var dialog = new frappe.ui.Dialog({
        title: __("Select Items based on Delivery Date"),
        fields: [{ fieldtype: "HTML", fieldname: "dates_html" }],
      });

      var html = $(`
				<div style="border: 1px solid #d1d8dd">
					<div class="list-item list-item--head">
						<div class="list-item__content list-item__content--flex-2">
							${__("Delivery Date")}
						</div>
					</div>
					${delivery_dates
          .map(
            (date) => `
						<div class="list-item">
							<div class="list-item__content list-item__content--flex-2">
								<label>
								<input type="checkbox" data-date="${date}" checked="checked"/>
								${frappe.datetime.str_to_user(date)}
								</label>
							</div>
						</div>
					`
          )
          .join("")}
				</div>
			`);

      var wrapper = dialog.fields_dict.dates_html.$wrapper;
      wrapper.html(html);

      dialog.set_primary_action(__("Select"), function () {
        var dates = wrapper
          .find("input[type=checkbox]:checked")
          .map((i, el) => $(el).attr("data-date"))
          .toArray();

        if (!dates) return;

        $.each(dates, function (i, d) {
          $.each(item_grid.grid_rows || [], function (j, row) {
            if (row.doc.delivery_date == d) {
              row.doc.__checked = 1;
            }
          });
        });
        me.make_delivery_note();
        dialog.hide();
      });
      dialog.show();
    } else {
      this.make_delivery_note();
    }
  }
  make_delivery_note() {
    frappe.model.open_mapped_doc({
      method: "ceramic.ceramic.doc_events.sales_order.make_delivery_note",
      frm: me.frm,
    });
  }
  // Finbyz Changes End
};
extend_cscript(
  cur_frm.cscript,
  new erpnext.selling.SalesOrderController({ frm: cur_frm })
);
this.frm.cscript.onload = function (frm) {
  this.frm.set_query("item_code", "items", function (doc) {
    // if (doc.authority == "Unauthorized"){
    // 	return {
    // 		query: "erpnext.controllers.queries.item_query",
    // 		filters: [
    // 			['is_sales_item', '=', 1],
    // 			['authority', 'in', ['', doc.authority]]
    // 		]
    // 	}
    // }
    // else{
    // }
    return {
      query: "erpnext.controllers.queries.item_query",
      filters: [["is_sales_item", "=", 1]],
    };
  });

  //NewV16: In Frappe v16, customer_query is provided by ceramic.controllers.queries.customer_query
  // this.frm.set_query("customer", function (doc) {
  //   return { query: "erpnext.controllers.queries.customer_query" };
  // });
  // this.frm.set_query("primary_customer", function (doc) {
  //   return { query: "erpnext.controllers.queries.customer_query" };
  // });
  this.frm.set_query("customer", function (doc) {
    return { query: "ceramic.controllers.queries.customer_query" };
  });
  this.frm.set_query("primary_customer", function (doc) {
    return { query: "ceramic.controllers.queries.customer_query" };
  });
};
cur_frm.fields_dict.taxes_and_charges.fet_query = function (doc) {
  return {
    filters: {
      company: doc.company,
      tax_paid: doc.tax_paid || 0,
    },
  };
};

cur_frm.fields_dict.items.grid.get_field("item_series").get_query = function (
  doc
) {
  return {
    filters: {
      authority: "Authorized",
    },
  };
};
cur_frm.set_query("primary_customer", function () {
  return {
    filters: {
      is_primary_customer: 1,
    },
  };
});
cur_frm.set_query("company", function () {
  return {
    filters: {
      authority: "Unauthorized",
    },
  };
});
*/

frappe.ui.form.on("Sales Order", {
  //NewV16: Setup field queries using standard frm.set_query API inside form setup hook
  setup: function (frm) {
    // ERPNext's own Create > "Delivery Note" button is added after Ceramic's refresh in v16,
    // so removing it with a timeout misses it. Skip it here; Ceramic adds its own
    // "Delivery Note " button (trailing space) only for Approved Sales Orders.
    if (!frm.__ceramic_skip_core_dn_button) {
      const core_add_custom_button = frm.add_custom_button.bind(frm);
      frm.add_custom_button = function (label, click, group) {
        if (label === __("Delivery Note") && group === __("Create")) {
          return;
        }
        return core_add_custom_button(...arguments);
      };
      frm.__ceramic_skip_core_dn_button = true;
    }
    //NewV16: ERPNext v16 colours the item dot by stock availability. Keep the v15 meaning:
    // red until the row is fully delivered, green once delivered. Runs after core's setup, so it wins.
    frm.set_indicator_formatter("item_code", function (doc) {
      return flt(doc.delivered_qty) >= flt(doc.qty) ? "green" : "red";
    });
    //NewV16: In Frappe v16, customer_query is in ceramic.controllers.queries
    // frm.set_query("customer", function () {
    //   return {
    //     query: "erpnext.controllers.queries.customer_query",
    //     filters: { disabled: 0 },
    //   };
    // });
    frm.set_query("customer", function () {
      return {
        query: "ceramic.controllers.queries.customer_query",
        filters: { disabled: 0 },
      };
    });
    frm.set_query("shipping_address_name", function (doc) {
      return {
        query: "frappe.contacts.doctype.address.address.address_query",
        filters: { link_doctype: "Customer", link_name: frm.doc.customer },
      };
    });
    frm.set_query("customer_address", function (doc) {
      return {
        query: "frappe.contacts.doctype.address.address.address_query",
        filters: { link_doctype: "Customer", link_name: frm.doc.customer },
      };
    });
    frm.set_query("item_code", "items", function (doc) {
      return {
        query: "erpnext.controllers.queries.item_query",
        filters: [["is_sales_item", "=", 1]],
      };
    });
    //NewV16: In Frappe v16, customer_query is in ceramic.controllers.queries
    // frm.set_query("primary_customer", function (doc) {
    //   return {
    //     query: "erpnext.controllers.queries.customer_query",
    //     filters: { is_primary_customer: 1 },
    //   };
    // });
    frm.set_query("primary_customer", function (doc) {
      return {
        query: "ceramic.controllers.queries.customer_query",
        filters: { is_primary_customer: 1 },
      };
    });
    frm.set_query("item_series", "items", function (doc) {
      return {
        filters: {
          authority: "Authorized",
        },
      };
    });
    frm.set_query("company", function () {
      return {
        filters: {
          authority: "Unauthorized",
        },
      };
    });
    frm.set_query("company_", "sales_team", function (doc) {
      return {
        filters: [["authority", "in", ["Authorized"]]],
      };
    });
  },
  update_item_group_rate: function (frm) {
    const c = frm;
    // frm.add_custom_button(__('Update Item group Price'), function (frm,opts) {
    const cannot_add_row = true;
    const child_docname = "items";
    var data = [];
    let me = this;

    const dialog = new frappe.ui.Dialog({
      title: __("Update price"),
      fields: [
        {
          fieldname: "trans_items",
          fieldtype: "Table",
          label: "Items",
          cannot_add_rows: cannot_add_row,
          in_place_edit: true,
          reqd: 1,
          data: data,
          get_data: () => {
            return data;
          },
          fields: [
            {
              fieldtype: "Data",
              fieldname: "docname",
              read_only: 1,
              hidden: 1,
            },
            {
              fieldtype: "Link",
              fieldname: "item_group",
              options: "Item Group",
              read_only: 1,
              in_list_view: 1,
              reqd: 1,
              columns: 2,
              label: __("Item group"),
              // before_change:function(){
              // 	var val=this.get_value();
              // 	frappe.msgprint(val)
              // },
              // change:function(){
              // 	var val=this.get_value();
              // 	frappe.msgprint(val)
              // 	frappe.throw("You cannot change item group")
              // 	frm.refresh();
              // }
            },

            {
              fieldtype: "Currency",
              fieldname: "sqf_price_list_rate",
              default: 10,
              in_list_view: 1,
              columns: 2,
              label: __("SQF Price List Rate"),
              change: function () {
                let row = this.grid_row;
                let discount_value =
                  (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
                    row.on_grid_fields_dict.discount.get_value()) /
                  100;
                let final_sqf_rate =
                  row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
                  discount_value;
                row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
              },
            },
            {
              fieldtype: "Currency",
              fieldname: "discount",
              default: 52,
              in_list_view: 1,
              columns: 2,
              label: __("SQF Rate Discount %"),
              change: function () {
                let row = this.grid_row;
                let discount_value =
                  (row.on_grid_fields_dict.sqf_price_list_rate.get_value() *
                    row.on_grid_fields_dict.discount.get_value()) /
                  100;
                let final_sqf_rate =
                  row.on_grid_fields_dict.sqf_price_list_rate.get_value() -
                  discount_value;
                row.on_grid_fields_dict.sqf_rate.set_value(final_sqf_rate);
              },
            },
            {
              fieldtype: "Currency",
              fieldname: "sqf_rate",
              default: 0,
              // read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
              in_list_view: 1,
              columns: 2,
              label: __("SQF Rate"),
              change: function () {
                let sqf_rate = this.get_value();
                if (sqf_rate) {
                  frappe.db.get_value(
                    "Item Group",
                    this.grid_row.on_grid_fields_dict.item_group.get_value(),
                    "sqf_calculation",
                    (r) => {
                      if (r.sqf_calculation) {
                        this.grid_row.on_grid_fields_dict.rate.set_value(
                          flt(sqf_rate * r.sqf_calculation)
                        );
                      } else {
                        this.grid_row.on_grid_fields_dict.rate.set_value(
                          flt(sqf_rate * 15.5)
                        );
                      }
                    }
                  );
                }
              },
            },
            {
              fieldtype: "Currency",
              fieldname: "rate",
              default: 0,
              // read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
              in_list_view: 1,
              columns: 2,
              label: __("Rate"),
            },
            // Removed 26-03-2025 As per Talk with Deep Patel
            // {
            // 	fieldtype: 'Currency',
            // 	fieldname: "discount_rate",
            // 	default: 0,
            // 	// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
            // 	in_list_view: 1,
            // 	columns: 2,
            // 	label: __('Discounted Rate')
            // },
            {
              fieldtype: "Date",
              fieldname: "date",
              // read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
              in_list_view: 1,
              columns: 2,
              label: __("Date"),
            },
          ],
        },
        {
          fieldtype: "Link",
          fieldname: "payment_terms_si",
          options: "Payment Terms Template",
          in_list_view: 1,
          columns: 2,
          default: cur_frm.doc.payment_terms_template,
          label: __("Payment Terms"),
        },
        {
          fieldtype: "Button",
          fieldname: "si_rate",
          in_list_view: 1,
          label: __("SI Rate"),
          click: function () {
            const trans_items = dialog.get_values()["trans_items"];

            frappe.call({
              method: "ceramic.update_item.update_rate_from_si",
              args: {
                parent_doctype: c.doc.doctype,
                trans_items: trans_items,
                parent_doctype_name: c.doc.name,
                child_docname: child_docname,
                items_table: c.doc.items,
                customer: frm.doc.customer,
              },
              callback: function (r) {
                const myDict = {};
                const dateDict = {};
                const sqfDict = {};
                for (const key in r.message.si_price_dict) {
                  if (r.message.si_price_dict.hasOwnProperty(key)) {
                    const value = r.message.si_price_dict[key];
                    myDict.key = key;
                    myDict.value = value;
                  }
                  for (var i = 0; i < trans_items.length; i++) {
                    if (trans_items[i].item_group == myDict.key) {
                      dialog.fields_dict.trans_items.df.data[i].rate =
                        myDict.value;
                      // dialog.fields_dict.trans_items.df.data[i].date = r.message.date;
                      dialog.fields_dict.trans_items.grid.refresh();
                    }
                    if (r.message.tax_paid_from_si) {
                      dialog.set_value(
                        "tax_paid_from_si",
                        r.message.tax_paid_from_si
                      );
                    }
                    if (r.message.payment_terms_template) {
                      dialog.set_value(
                        "payment_terms_si",
                        r.message.payment_terms_template
                      );
                    }
                  }
                }
                for (const key in r.message.si_date_dict) {
                  if (r.message.si_date_dict.hasOwnProperty(key)) {
                    const date_value = r.message.si_date_dict[key];
                    dateDict.key = key;
                    dateDict.value = date_value;
                  }
                  for (var i = 0; i < trans_items.length; i++) {
                    if (trans_items[i].item_group == dateDict.key) {
                      dialog.fields_dict.trans_items.df.data[i].date =
                        dateDict.value;
                      dialog.fields_dict.trans_items.grid.refresh();
                    }
                  }
                }
                for (const key in r.message.si_sqf_dict) {
                  if (r.message.si_sqf_dict.hasOwnProperty(key)) {
                    const sqf_rate = r.message.si_sqf_dict[key];
                    sqfDict.key = key;
                    sqfDict.value = sqf_rate;
                  }
                  for (var i = 0; i < trans_items.length; i++) {
                    if (trans_items[i].item_group == sqfDict.key) {
                      dialog.fields_dict.trans_items.df.data[i].sqf_rate =
                        sqfDict.value;
                      dialog.fields_dict.trans_items.grid.refresh();
                    }
                  }
                }
              },
            });
            refresh_field("items");
          },
        },
        {
          fieldtype: "Check",
          fieldname: "tax_paid",
          // read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
          in_list_view: 1,
          // columns: 1,
          label: __("Tax Paid From Quotation"),
        },
        {
          fieldtype: "Check",
          fieldname: "tax_paid_from_si",
          // read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
          in_list_view: 1,
          default: cur_frm.doc.tax_paid,
          // columns: 1,
          label: __("Tax Paid From Sales Invoice"),
        },
      ],
      primary_action: function () {
        const trans_items = this.get_values()["trans_items"];
        const tax_paid = dialog.get_value("tax_paid");
        const tax_paid_from_si = dialog.get_value("tax_paid_from_si");
        const payment_terms_template_si = dialog.get_value("payment_terms_si");
        const sqf_price_list_rate = dialog.get_value("sqf_price_list_rate");
        const discount = dialog.get_value("discount");
        frappe.call({
          method: "ceramic.update_item.update_child_price",
          freeze: true,
          args: {
            parent_doctype: c.doc.doctype,
            trans_items: trans_items,
            parent_doctype_name: c.doc.name,
            child_docname: child_docname,
            items_table: c.doc.items,
            tax_paid: tax_paid,
            tax_paid_from_si: tax_paid_from_si,
            payment_terms_template_si: payment_terms_template_si,
            sqf_price_list_rate: sqf_price_list_rate,
            discount: discount,
          },
          callback: function () {
            const payment_terms_template_si =
              dialog.get_value("payment_terms_si");
            frm.set_value("payment_terms_template", payment_terms_template_si);
            frm.set_value("tax_paid", tax_paid_from_si);
            frm.reload_doc();
          },
        });
        this.hide();
        refresh_field("items");
      },
      primary_action_label: __("Update"),
      secondary_action: function () {
        const trans_items = dialog.get_values()["trans_items"];

        frappe.call({
          method: "ceramic.update_item.update_child_rate",
          args: {
            customer: frm.doc.customer,
            trans_items: trans_items,
            items_table: frm.doc.items,
            parent_doctype: frm.doc.doctype,
            parent_doctype_name: frm.doc.name,
            child_docname: child_docname,
          },
          callback: function (r) {
            const myDict = {};
            const dateDict = {};
            const sqfDict = {};
            for (const key in r.message.quo_price_dict) {
              if (r.message.quo_price_dict.hasOwnProperty(key)) {
                const value = r.message.quo_price_dict[key];
                myDict.key = key;
                myDict.value = value;
              }
              for (var i = 0; i < trans_items.length; i++) {
                if (trans_items[i].item_group == myDict.key) {
                  dialog.fields_dict.trans_items.df.data[i].rate = myDict.value;
                  // dialog.fields_dict.trans_items.df.data[i].date = r.message.date
                  dialog.fields_dict.trans_items.grid.refresh();
                }
              }
              if (r.message.tax_paid_from_qo) {
                dialog.set_value("tax_paid", r.message.tax_paid_from_qo);
              }
              if (r.message.payment_terms_template_qo) {
                dialog.set_value(
                  "payment_terms_si",
                  r.message.payment_terms_template_qo
                );
              }
              for (const key in r.message.qo_date_dict) {
                if (r.message.qo_date_dict.hasOwnProperty(key)) {
                  const date_value = r.message.qo_date_dict[key];
                  dateDict.key = key;
                  dateDict.value = date_value;
                }
                for (var i = 0; i < trans_items.length; i++) {
                  if (trans_items[i].item_group == dateDict.key) {
                    dialog.fields_dict.trans_items.df.data[i].date =
                      dateDict.value;
                    dialog.fields_dict.trans_items.grid.refresh();
                  }
                }
              }
              for (const key in r.message.qo_sqf_dict) {
                if (r.message.qo_sqf_dict.hasOwnProperty(key)) {
                  const sqf_rate = r.message.qo_sqf_dict[key];
                  sqfDict.key = key;
                  sqfDict.value = sqf_rate;
                }
                for (var i = 0; i < trans_items.length; i++) {
                  if (trans_items[i].item_group == sqfDict.key) {
                    dialog.fields_dict.trans_items.df.data[i].sqf_rate =
                      sqfDict.value;
                    dialog.fields_dict.trans_items.grid.refresh();
                  }
                }
              }
            }
            refresh_field("trans_items");
          },
        });
      },
      secondary_action_label: __("Quotation Rate"),
    });

    const item_group = [];
    c.doc.items.forEach((d) => {
      if (!item_group.includes(d.item_group)) {
        dialog.fields_dict.trans_items.df.data.push({
          docname: d.name,
          name: d.name,
          item_group: d.item_group,
          rate: d.rate,
          discount_rate: d.discounted_rate,
          sqf_rate: d.sqf_rate,
          sqf_price_list_rate: d.sqf_price_list_rate,
          discount: d.discount,
        });
        data = dialog.fields_dict.trans_items.df.data;
        dialog.fields_dict.trans_items.grid.refresh();
        item_group.push(d.item_group);
      }
    });
    dialog.set_value("tax_paid_from_si", c.doc.tax_paid);
    dialog.set_value("payment_terms_si", c.doc.payment_terms_template);
    dialog.show();
  },
  refresh: function (frm, opts) {
    frm.trigger("set_filter_queries");
    if (frm.doc.amended_from && frm.doc.__islocal && frm.doc.docstatus == 0) {
      frm.set_value("so_ref", "");
    }
    frm.set_df_property(
      "company",
      "read_only",
      !frm.doc.__islocal || frm.doc.amended_from ? 1 : 0
    );
  },
  lotwise_balance: function (frm) {
    // window.open(window.location.href.split('app')[0] + "app/query-report/Lot-Wise Balance" + "/?" + "company="+ frm.doc.company + "&" + "sales_order=" + frm.doc.name,"_blank")
    // window.open("app/query-report/Lot-Wise Balance/?company=${frm.doc.company}&sales_order=${frm.doc.name}"");
    window.open(
      `/app/query-report/Lot-Wise Balance/?company=${frm.doc.company}&sales_order=${frm.doc.name}`
    );
    // window.open(`/app/query-report/Lot-Wise Balance/%3Fcompany%3D${frm.doc.company}%26sales_order%3D${frm.doc.name}`);
  },
  onload: function (frm) {
    // if(frm.doc.company && frm.doc.__islocal){
    //         frappe.db.get_value("Bank Account",{"company":frm.doc.company,"is_company_account":1,"is_default":1},"name", function(r){
    //             frm.set_value("bank_account",r.name);
    //         })
    //     }
    frm.trigger("set_filter_queries");
    frm.trigger("naming_series");
    if (frm.doc.__islocal) {
      frm.trigger("set_bank_account");
    }
    //NewV16: Use frm instead of cur_frm to prevent undefined reference errors
    if (frm.doc.per_delivered > 0) {
      // cur_frm.set_df_property("tax_category", "allow_on_submit", 0);
      // cur_frm.set_df_property("tax_paid", "allow_on_submit", 0);
      // cur_frm.set_df_property("taxes_and_charges", "allow_on_submit", 0);
      frm.set_df_property("tax_category", "allow_on_submit", 0);
      frm.set_df_property("tax_paid", "allow_on_submit", 0);
      frm.set_df_property("taxes_and_charges", "allow_on_submit", 0);
    }
    if (frm.doc.docstatus == 1 && frm.doc.workflow_state != "Approved") {
      frm.add_custom_button(__("Change Customer"), function () {
        let me = this;
        let dialog = new frappe.ui.Dialog({
          title: "Change Customer",
          fields: [
            {
              fieldtype: "Link",
              fieldname: "old_customer",
              label: __("Old Customer"),
              options: "Customer",
              default: frm.doc.customer,
              read_only: 1,
            },
            {
              fieldtype: "Link",
              fieldname: "new_customer",
              label: __("New Customer"),
              options: "Customer",
            },
          ],
        });
        dialog.show();
        dialog.set_primary_action(__("Change"), function () {
          var values = dialog.get_values();
          frappe.call({
            method: "ceramic.ceramic.doc_events.sales_order.change_customer",
            args: {
              customer: values.new_customer,
              doc: frm.doc.name,
            },
            callback: (r) => {
              if (r.message) {
                //frappe.msgprint('Customer changed successfully');
                dialog.hide();
                frm.reload_doc();
              }
            },
          });
        });
        dialog.get_close_btn().on("click", () => {
          dialog.hide();
        });
      });
    }
    // ✅ Add Cancel Confirmation logic
    if (frm.doc.docstatus == 1 && frm.doc.workflow_state == "Cancel") {
      frm.page.set_primary_action(__("Cancel"), function () {
        frappe.confirm(
          __("Are you sure you want to cancel this Sales Order?"),
          function () {
            // YES → Proceed to cancel
            frappe.call({
              method: "frappe.client.cancel",
              args: {
                doctype: frm.doc.doctype,
                name: frm.doc.name,
              },
              callback: function (r) {
                if (!r.exc) {
                  frappe.show_alert({
                    message: __("Sales Order cancelled successfully."),
                    indicator: "green",
                  });
                  frm.reload_doc();
                }
              },
            });
          },
          function () {
            // NO → Abort
            frappe.show_alert({
              message: __("Cancel action aborted."),
              indicator: "orange",
            });
          }
        );
      });
    }
  },
  customer: function (frm) {

    frm.clear_table("sales_team");

    setTimeout(() => {
        if (!frm.doc.customer || !frm.doc.company) return;

        frappe.db.get_doc('Customer', frm.doc.customer).then(cust => {
            // 1. Try to find a sales_team row matching the Sales Order company
            const match = (cust.sales_team || []).find(r => r.company === frm.doc.company);

            if (match) {
                frm.set_value('sales_head', match.sales_head);
                frm.set_value('regional_sales_manager', match.regional_sales_manager);
                frm.set_value('dispatch_person', match.dispatch_person);
            } else {
                // 2. No matching company: fall back to the Customer's own fields
                frm.set_value('sales_head', cust.sales_head || '');
                frm.set_value('regional_sales_manager', cust.sales_representative || '');
                frm.set_value('dispatch_person', cust.dispatch_person || '');
            }
        });
    }, 500);


    if (frm.doc.customer) {
      frm.set_value("primary_customer", "");
      frappe.db
        .get_value("Customer", frm.doc.customer, "primary_customer")
        .then(function (r) {
          frm.set_value("primary_customer", r.message.primary_customer);
        });

      //NewV16: promotional_scheme_applicable synced to DB schema; fetch from Customer to Sales Order
      frappe.db
        .get_value(
          "Customer",
          frm.doc.customer,
          "promotional_scheme_applicable"
        )
        .then(function (r) {
          if (r && r.message) {
            frm.set_value(
              "promotional_scheme_applicable",
              r.message.promotional_scheme_applicable
            );
          }
        });
      // if (!frm.doc.primary_customer) {
      //   setTimeout(function () {
      //     frm.doc.sales_team = [];
      //     frappe.model.with_doc("Customer", frm.doc.customer, function () {
      //       var cus_doc = frappe.model.get_doc("Customer", frm.doc.customer);
      //       $.each(cus_doc.sales_team, function (index, row) {
      //         if (row.company == frm.doc.company) {
      //           frm.set_value("sales_head", row.sales_person);
      //           if (!row.regional_sales_manager) {
      //             frm.set_value("regional_sales_manager", row.sales_person);
      //           } else {
      //             frm.set_value(
      //               "regional_sales_manager",
      //               row.regional_sales_manager
      //             );
      //           }
      //           frm.set_value("dispatch_person", row.sales_manager);

      //           // if(row.sales_person){
      //           // 	let st = frm.add_child("sales_team");
      //           // 	st.sales_person = row.sales_person
      //           // 	st.contact_no = row.contact_no
      //           // 	st.allocated_percentage = row.allocated_percentage
      //           // 	st.allocated_amount = row.allocated_amount
      //           // 	st.commission_rate = row.commission_rate
      //           // 	st.incentives = row.incentives
      //           // 	st.company = row.company
      //           // 	st.regional_sales_manager = frm.doc.regional_sales_manager
      //           // 	st.sales_manager = row.sales_manager
      //           // 	}
      //         }
      //       });

      //       frm.refresh_field("sales_team");
      //     });
      //   }, 20);
      // }
    }
  },
  primary_customer: function (frm) {
    // if (frm.doc.primary_customer) {
    // 	setTimeout(function () {
    // 		frm.doc.sales_team = []
    // 		frappe.model.with_doc("Customer", frm.doc.primary_customer, function () {
    // 			var cus_doc = frappe.model.get_doc("Customer", frm.doc.primary_customer)
    // 			$.each(cus_doc.sales_team, function (index, row) {
    // 				if (row.company == frm.doc.company) {
    // 					frm.set_value('sales_head',row.sales_person)
    // 					if (!row.regional_sales_manager){
    // 						frm.set_value('regional_sales_manager',row.sales_person)
    // 					}
    // 					else{
    // 						frm.set_value('regional_sales_manager',row.regional_sales_manager)
    // 					}
    // 					frm.set_value('dispatch_person',row.sales_manager)
    // 				// 	if(row.sales_person){
    // 				// 		let st = frm.add_child("sales_team");
    // 				// 		st.sales_person = row.sales_person
    // 				// 		st.contact_no = row.contact_no
    // 				// 		st.allocated_percentage = row.allocated_percentage
    // 				// 		st.allocated_amount = row.allocated_amount
    // 				// 		st.commission_rate = row.commission_rate
    // 				// 		st.incentives = row.incentives
    // 				// 		st.company = row.company
    // 				// 		st.regional_sales_manager = frm.doc.regional_sales_manager
    // 				// 		st.sales_manager = row.sales_manager
    // 				// }
    // 				}
    // 			})
    // 			frm.refresh_field("sales_team");
    // 		});
    // 	}, 2000);
    // }
  },
  before_save: function (frm) {
    frm.trigger("calculate_total");
    if (!frm.doc.primary_customer) {
      frm.set_value("primary_customer", frm.doc.customer);
    }
    frm.doc.sales_team = [];
    // frm.trigger('get_taxes')
  },
  set_bank_account: function (frm) {
    frappe.db.get_value(
      "Company",
      frm.doc.company,
      ["authority", "alternate_company"],
      function (d) {
        if (d.authority == "Authorized") {
          frappe.db.get_value(
            "Bank Account",
            { company: frm.doc.company, is_default: 1 },
            "name",
            function (r) {
              // frm.set_value('bank_account', r.name);
            }
          );
        } else if (d.authority == "Unauthorized") {
          frappe.db.get_value(
            "Bank Account",
            { company: d.alternate_company, is_default: 1 },
            "name",
            function (s) {
              frm.set_value("bank_account", s.name);
            }
          );
        }
      }
    );
  },
  // naming_series: function (frm) {
  // 	if (frm.doc.__islocal && frm.doc.company && !frm.doc.amended_from) {
  // 		frappe.call({
  // 			method: "ceramic.api.check_counter_series",
  // 			args: {
  // 				'name': frm.doc.naming_series,
  // 				'company_series': frm.doc.company_series,
  // 				'date': frm.doc.transaction_date,
  // 			},
  // 			callback: function (e) {
  // 				frm.set_value("series_value", e.message);
  // 			}
  // 		});
  // 	}
  // },
  company: function (frm) {
    frm.trigger("naming_series");
    frm.trigger("set_bank_account");
    frm.trigger("order_priority");
  },
  delivery_date: function (frm) {
    $.each(frm.doc.items || [], function (i, d) {
      d.delivery_date = frm.doc.delivery_date;
    });
    refresh_field("items");
  },
  transaction_date: function (frm) {
    frm.trigger("naming_series");
  },
  calculate_total: function (frm) {
    let total_qty = 0.0;
    let total_real_qty = 0.0;
    let total_picked_qty = 0.0;
    let total_picked_weight = 0.0;
    let total_net_weight = 0.0;

    frm.doc.items.forEach(function (d) {
      total_qty += flt(d.qty);
      total_real_qty += flt(d.real_qty);
      total_picked_qty += flt(d.picked_qty);
      d.picked_weight = flt(d.weight_per_unit * d.picked_qty);
      total_picked_weight += flt(d.picked_weight);
      d.total_weight = flt(d.weight_per_unit * d.qty);
      total_net_weight = flt(d.weight_per_unit * d.qty);
    });

    frm.set_value("total_qty", total_qty);
    frm.set_value("total_real_qty", total_real_qty);
    frm.set_value("total_picked_qty", total_picked_qty);
    frm.set_value("total_picked_weight", total_picked_weight);
  },
  update_items: function (frm) {
    erpnext.utils.update_child_items({
      frm: frm,
      child_docname: "items",
      child_doctype: "Sales Order Detail",
      cannot_add_row: false,
    });
  },
  tax_category: function (frm) {
    frm.trigger("get_taxes");
  },
  tax_paid: function (frm) {
    if (frm.doc.tax_category) {
      frm.trigger("get_taxes");
    }
  },
  get_taxes: function (frm) {
    frappe.call({
      method: "ceramic.ceramic.doc_events.sales_order.get_tax_template",
      args: {
        tax_paid: frm.doc.tax_paid,
        tax_category: frm.doc.tax_category,
        company: frm.doc.company,
        is_opening: frm.doc.is_opening,
      },
      callback: function (r) {
        if (r.message) {
          frm.set_value("taxes_and_charges", r.message);
        } else {
          frm.set_value("taxes_and_charges", null);
          frm.set_value("taxes", []);
        }
        frm.refresh_field("taxes");
      },
    });
  },
  transaction_date: function (frm) {
    frm.trigger("order_priority");
  },
  order_priority: function (frm) {
    if (frm.doc.order_priority && frm.doc.company && frm.doc.transaction_date) {
      frappe.call({
        method: "ceramic.ceramic.doc_events.sales_order.update_order_rank_",
        args: {
          date: frm.doc.transaction_date,
          order_priority: frm.doc.order_priority,
          company: frm.doc.company,
        },
        callback: function (r) {
          if (r.message) {
            frm.set_value("order_item_priority", r.message.order_item_priority);
            frm.set_value("order_rank", r.message.order_rank);
          }
        },
      });
    }
  },
  before_workflow_action: function (frm) {
    if (frm.doc.workflow_state == "Applied") {
      frm.doc.items.forEach(function (d) {
        if (!d.rate) {
          d.rate = 1;
          // frappe.throw(__("Row:{0} Rate can not be zero", [d.idx]))
        }
      });

      // ISS-07735
      // if (!frm.doc.payment_terms_template){
      // 	frappe.throw("Please Enter Payment Terms Template")
      // }
    }
  },

  correct_picked_qty: function (frm) {
    frappe.call({
      method: "ceramic.ceramic.doc_events.pick_list.correct_picked_qty",
      args: {
        sales_order: frm.doc.name,
      },
      callback: function (r) {
        frappe.msgprint(r.message);
      },
    });
  },
  validate: function (frm) {
    frm.doc.items.forEach(function (doc) {
      if (doc.uom != doc.stock_uom) {
        if (doc.stock_qty && doc.qty) {
          frappe.model.set_value(
            doc.doctype,
            doc.name,
            "conversion_factor",
            doc.stock_qty / doc.qty
          );
        }
      }
    });
    // frm.trigger('get_taxes')
  },
  set_filter_queries(frm) {
    frm.set_query("taxes_and_charges", function (doc) {
      return {
        filters: [
          ["Sales Taxes and Charges Template", "company", "=", doc.company],
          [
            "Sales Taxes and Charges Template",
            "tax_paid",
            "=",
            doc.tax_paid || 0,
          ],
          [
            "Sales Taxes and Charges Template",
            "tax_category",
            "=",
            doc.tax_category,
          ],
        ],
      };
    });
  },
});
frappe.ui.form.on("Sales Order Item", {
  items_add: function (frm, cdt, cdn) {
    var row = locals[cdt][cdn];
    row.delivery_date = frm.doc.delivery_date;
    frm.refresh_field("items");
  },
  item_code: function (frm, cdt, cdn) {
    var row = locals[cdt][cdn];
    frappe.db.get_value(
      "Company",
      frm.doc.company,
      "default_packing_type",
      function (r) {
        if (r.default_packing_type) {
          frappe.model.set_value(
            cdt,
            cdn,
            "packing_type",
            r.default_packing_type
          );
          // frm.refresh_field("items");
        }
      }
    );
  },
  sqf_price_list_rate: (frm, cdt, cdn) => {
    let row = locals[cdt][cdn];
    let discount_value = (row.sqf_price_list_rate * row.discount) / 100;
    let final_sqf_rate = row.sqf_price_list_rate - discount_value;
    frappe.model.set_value(cdt, cdn, "sqf_rate", final_sqf_rate);
  },
  discount: (frm, cdt, cdn) => {
    let row = locals[cdt][cdn];
    let discount_value = (row.sqf_price_list_rate * row.discount) / 100;
    let final_sqf_rate = row.sqf_price_list_rate - discount_value;
    frappe.model.set_value(cdt, cdn, "sqf_rate", final_sqf_rate);
  },
  sqf_rate: (frm, cdt, cdn) => {
    let d = locals[cdt][cdn];
    if (d.sqf_rate) {
      frappe.db.get_value(
        "Item Group",
        d.item_group,
        "sqf_calculation",
        function (r) {
          if (r.sqf_calculation) {
            frappe.model.set_value(
              cdt,
              cdn,
              "rate",
              flt(d.sqf_rate * r.sqf_calculation)
            );
          } else {
            frappe.model.set_value(cdt, cdn, "rate", flt(d.sqf_rate * 15.5));
          }
        }
      );
      // frappe.model.set_value(cdt, cdn, 'rate', flt(d.sqf_rate * 15.5));
    }
  },
  // discounted_rate: (frm, cdt, cdn) => {
  // 	let d = locals[cdt][cdn];
  // 	frappe.model.set_value(cdt, cdn, 'discounted_amount', d.discounted_rate * d.real_qty);
  // 	frappe.model.set_value(cdt, cdn, 'discounted_net_amount', d.discounted_rate * d.real_qty);
  // },
  // real_qty: (frm, cdt, cdn) => {
  // 	let d = locals[cdt][cdn];
  // 	frappe.model.set_value(cdt, cdn, 'discounted_amount', d.discounted_rate * d.real_qty);
  // 	frappe.model.set_value(cdt, cdn, 'discounted_net_amount', d.discounted_rate * d.real_qty);
  // },
  qty: (frm, cdt, cdn) => {
    let d = locals[cdt][cdn];
    frappe.model.set_value(cdt, cdn, "real_qty", d.qty);
    frm.events.calculate_total(frm);
    var doc = locals[cdt][cdn];
    if (doc.uom != doc.stock_uom) {
      if (doc.stock_qty && doc.qty) {
        frappe.model.set_value(
          cdt,
          cdn,
          "conversion_factor",
          doc.stock_qty / doc.qty
        );
      }
    }
  },
  real_qty: function (frm, cdt, cdn) {
    frm.events.calculate_total(frm);
  },
  unpick_item: function (frm, cdt, cdn) {
    let d = locals[cdt][cdn];

    // frappe.call({
    // 	method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
    // 	args: {
    // 		'sales_order': frm.doc.name,
    // 		'sales_order_item': d.name,
    // 	},
    // 	callback: function (r) {
    // 		frappe.msgprint(r.message);
    // 	}
    // })

    frappe.call({
      method:
        "ceramic.ceramic.doc_events.pick_list.unpick_picked_qty_sales_order",
      args: {
        sales_order: frm.doc.name,
        sales_order_item: d.name,
        item_code: d.item_code,
      },
      callback: function (r) {
        frappe.msgprint(r.message);
      },
    });
  },
  stock_qty: function (frm, cdt, cdn) {
    var doc = locals[cdt][cdn];
    if (doc.uom != doc.stock_uom) {
      if (doc.stock_qty && doc.qty) {
        frappe.model.set_value(
          cdt,
          cdn,
          "conversion_factor",
          doc.stock_qty / doc.qty
        );
      }
    }
  },
  uom: function (frm, cdt, cdn) {
    var doc = locals[cdt][cdn];
    if (doc.uom != doc.stock_uom) {
      if (doc.stock_qty && doc.qty) {
        frappe.model.set_value(
          cdt,
          cdn,
          "conversion_factor",
          doc.stock_qty / doc.qty
        );
      }
    }
  },
});

//NewV16: Top-level cur_frm.fields_dict query moved to setup hook above
/*
cur_frm.fields_dict.sales_team.grid.get_field("company_").get_query = function (
  doc
) {
  return {
    filters: [["authority", "in", ["Authorized"]]],
  };
};
*/

frappe.ui.form.on("Sales Order", {
  unpick_all(frm) {
    frappe.call({
      method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
      args: {
        sales_order: frm.doc.name,
      },
      callback: function (r) {
        frappe.msgprint(r.message);
      },
    });
  },
  refresh: function (frm) {
    setTimeout(() => {
      frm.remove_custom_button("Delivery Note", "Create");
    }, 10);
    // Delivery Note only after the Sales Order is approved (also enforced in delivery_note.validate)
    if (frm.doc.docstatus === 1 && frm.doc.workflow_state == "Approved") {
      if (frm.doc.status !== "Closed" && frm.doc.status !== "On Hold") {
        frm.add_custom_button(
          __("Delivery Note "),
          () => make_delivery_note_based_on_delivery_date(frm),
          __("Create")
        );
      }
    }
    //NewV16: Custom buttons from legacy SalesOrderController moved to standard refresh hook
    if (frm.doc.docstatus === 1) {
      if (frm.doc.per_delivered === 0) {
        frm.add_custom_button(__("Unpick All"), () => frm.events.unpick_all(frm));
      }
      if (frm.doc.per_picked !== 100) {
        frm.add_custom_button(__("Pick List"), function () {
          frappe.model.open_mapped_doc({
            method: "ceramic.ceramic.doc_events.sales_order.make_pick_list",
            frm: frm,
          });
        }, __("Create"));
      }
    }
  },
  before_workflow_action: function (frm) {
    if (frm.selected_workflow_action === "Approve") {
      frappe.ui.form.is_saving = false;
      frappe.dom.unfreeze();

      return new Promise((resolve, reject) => {
        frappe.call({
          method:
            "ceramic.ceramic.doc_events.sales_order.fetch_contract_dialog_data",
          args: { name: frm.doc.name },
          async: true,
          callback: function (r) {
            const res = r.message;
            if (res && res._show_contract_dialog) {
              show_contract_dialog(frm, res._contract_data, resolve, reject);
            }
          },
          error: function (err) {
            console.error("Error fetching contract data:", err); // Debug log
            frappe.msgprint(
              __("Error fetching contract data: {0}", [err.message])
            );
            frappe.dom.unfreeze(); // Ensure UI is unfrozen on error
            reject(err);
          },
        });
      });
    }
  },

  manufacturing_plans: function (frm) {
    if (!frm.doc.items || !frm.doc.items.length) {
      frappe.msgprint("No items found.");
      return;
    }
    refresh_dialog_box(frm);
  },

  onerror_workflow_action: function (frm) {
    frappe.dom.unfreeze(); // Ensure UI is unfrozen
    if (frm.selected_workflow_action === "Approve") {
      const res = frappe.last_response;
      if (res && res._show_contract_dialog) {
        show_contract_dialog(frm, res._contract_data);
      }
    }
  },
});

function close_open_dialog_boxes(frm) {

  if (frappe.ui && frappe.ui.open_dialogs && frappe.ui.open_dialogs.length) {
    // Create a copy of the array to avoid modification during iteration
    const dialogs_to_close = [...frappe.ui.open_dialogs];
    dialogs_to_close.forEach(dlg => {
      if (dlg && typeof dlg.hide === 'function') {
        dlg.hide();
      }
    });

    // Clear the array
    frappe.ui.open_dialogs = [];
  }
}

function refresh_dialog_box(frm) {

  let reference_list = frm.doc.items
    .filter(row =>
      row.item_code &&
      (row.qty - row.picked_qty) > row.manufacturing_planned_qty
    )
    .map(row => row.item_code);
  frappe.call({
    method:
      "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.fetch_manufacturing_plans",
    args: {
      references: reference_list,
      sales_order: frm.doc.name,
    },
    callback: function (r) {
      console.log("Callback received:", frm.doc.items); // Debug log
      // if (!r.message || !r.message.data || !r.message.data.length) {
      //   frappe.msgprint("No Manufacturing Plans found.");
      //   return;
      // }
      console.log("Manufacturing Plans Data:", r.message); // Debug log  
      open_manufacturing_plan_dialog(r.message.data, frm);
    },
  });
}

function open_manufacturing_plan_dialog(data, frm) {
  const d = new frappe.ui.Dialog({
    title: "Manufacturing Plans & Items",
    size: "extra-large",
    primary_action_label: "Close",
    primary_action() {
      d.hide();
    },
  });
  frappe.call({
    method:
      "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.fetch_combined_plan_so_data",
    args: {
      sales_order: frm.doc.name,
    },
    callback: function (r) {
      if (r.message || r.message.length) {


        {  // ===============================
          // Small Font + Input CSS (Scoped)
          // ===============================
          const small_font_css = `
            <style>
              .mp-small-font table {
                font-size: 12px;
              }
              .mp-small-font th,
              .mp-small-font td {
                padding: 6px 8px;
                vertical-align: middle;
              }
              .d-none {
                display: none !important;
              }
              .mp-small-font h5 {
                font-size: 14px;
                font-weight: 600;
              }
              .mp-small-font input.qty-input {
                width: 80px;
                text-align: right;
                font-size: 12px;
                padding: 3px 6px;
              }
            </style>
          `;
          // ===============================
          // Manufacturing Plan Table (LEFT)
          // ===============================
          let mp_table_html = `
            <table class="table table-bordered table-hover">
              <thead>
                <tr>
                  <th style="width:30px;" class="mp-checkbox-col">
                    <input type="checkbox" class="mp-select-all">
                  </th>
                  <th>Plan</th>
                  <th>Item Code</th>
                  <th style="display: none;">Workstation</th>
                  <th>Planned Date</th>
                  <th style="display: none;">To Plan Qty</th>
                  <th class="text-right">Total Qty</th>
                </tr>
              </thead>
              <tbody>
                ${data.length
              ? data
                .map(
                  (row) => `
                    <tr data-plan="${row.name}" data-item-code="${row.item_code}">
                      <td class="text-center mp-checkbox-col">
                        <input
                          type="checkbox"
                          class="mp-row-checkbox"
                          data-plan="${row.name}"
                          disabled
                        />
                      </td>

                      <td>
                        <a href="/app/manufacturing-plan/${row.name}" target="_blank">
                          ${row.name}
                        </a>
                      </td>
                      <td>${row.item_code || "-"}</td>
                      <td style="display: none;">${row.workstation || "-"}</td>
                      <td>${row.planned_date
                      ? frappe.datetime.str_to_user(row.planned_date)
                      : "-"
                    }</td>
                      <td class="text-right" style="display: none;">
                        <input
                          type="number"
                          class="form-control form-control-sm qty-input mp-total-qty"
                          value="${0}"
                          min="0"
                          data-plan="${row.name}"
                          disabled
                        />
                      </td>
                      <td>${row.total_planned_qty || "-"}</td>
                    </tr>
                  `
                )
                .join("")
              : `<tr>
                        <td colspan="6" class="text-center">
                          No Manufacturing Plans Found
                        </td>
                      </tr>`
            }
              </tbody>
            </table>
          `;

          // ===============================
          // Items Table (RIGHT)
          // ===============================
          let items_table_html = `
            <table class="table table-bordered table-hover">
              <thead>
                <tr>
                  <th style="width:30px;">
                    <input type="checkbox" class="item-select-all">
                  </th>
                  <th>Item Code</th>
                  <th class="text-right">Qty</th>
                  <th class="text-right">Picked Qty</th>
                  <th class="text-right">Pending Qty</th>
                  <th class="text-right" style="display: none;">Item Group</th>
                  <th class="text-right" style="display: none;">Name</th>
                  <th class="text-right" style="display: none;">Parent</th>
                  <th class="text-right" style="display: none;">Packing Type</th>
                </tr>
              </thead>
              <tbody>
                ${frm.doc.items && frm.doc.items.length
              ? frm.doc.items
                .filter((row) => {
                  // Calculate pending_qty to check the condition
                  const pending_qty = (row.qty || 0) - (row.picked_qty || 0);
                  // Only return rows where pending_qty is greater than manufacturing_planned_qty
                  return pending_qty > (row.manufacturing_planned_qty || 0);
                })
                .map((row) => {
                  const pending_qty = (row.qty || 0) - (row.picked_qty || 0);
                  return `
                            <tr>
                              <td class="text-center">
                                <input
                                  type="checkbox"
                                  class="item-row-checkbox"
                                  data-item-code="${row.item_code}"
                                />
                              </td>
                              <td>${row.item_code || "-"}</td>
                              <td class="text-right">${row.qty || 0}</td>
                              <td class="text-right">${row.picked_qty || 0}</td>
                              <td class="text-right">${pending_qty - (row.manufacturing_planned_qty || 0)}</td>
                              <td class="text-right" style="display: none;">${row.item_group}</td>
                              <td class="text-right" style="display: none;">${row.name}</td>
                              <td class="text-right" style="display: none;">${row.parent}</td>
                              <td class="text-right" style="display: none;">${row.packing_type}</td>
                            </tr>
                          `;
                })
                .join("")
              : `<tr>
                        <td colspan="5" class="text-center">
                          No Items Found
                        </td>
                      </tr>`
            }
              </tbody>
            </table>
          `;

          // ===============================
          // COMBINED TABLE (ONLY WITH MFG PLANS)
          // ===============================
          let combined_table_html = `
          <table class="table table-bordered table-hover">
            <thead>
              <tr>
                <th>Item Code</th>
                <th class="text-right">Qty</th>
                <th class="text-right">Picked Qty</th>
                <th class="text-right">To Plan Qty</th>
                <th>Plan</th>
                <th style="display: none;">Workstation</th>
                <th>Planned Date</th>
                <th>Sequence</th>
                <th class="text-right">Total Qty</th>
              </tr>
            </thead>
            <tbody>
              ${r.message && r.message.length
              ? r.message
                .map((combined_plan) => {
                  // find matching SO item
                  const item = (frm.doc.items || []).find(
                    (i) => i.item_code === combined_plan.item_code
                  );

                  if (!item) return ""; // 🔹 strictly skip if no item found

                  const qty = item.qty || 0;
                  const picked = item.picked_qty || 0;
                  const to_plan_qty = qty - picked;

                  return `
                          <tr>
                            <td>${item.item_code}</td>
                            <td class="text-right">${qty}</td>
                            <td class="text-right">${picked}</td>
                            <td class="text-right">${to_plan_qty}</td>
                            <td>
                              <a href="/app/manufacturing-plan/${combined_plan.manufacturing_plan}" target="_blank">
                                ${combined_plan.manufacturing_plan}
                              </a>
                            </td>
                            <td style="display: none;">${combined_plan.workstation || "-"}</td>
                            <td>${combined_plan.planned_date
                      ? frappe.datetime.str_to_user(combined_plan.planned_date)
                      : "-"
                    }</td>
                            <td>${combined_plan.sequence || "-"}</td>
                            <td class="text-right">${combined_plan.total_planned_qty || 0}</td>
                          </tr>
                        `;
                })
                .join("")
              : `
                    <tr>
                      <td colspan="10" class="text-center">
                        No Manufacturing Plans Found
                      </td>
                    </tr>
                  `
            }
            </tbody>
          </table>
        `;


          // ===============================
          // Layout
          // ===============================
          let layout_html = `
          ${small_font_css}


          <div class="mp-small-font mb-4" style="max-height:35vh; overflow:auto;">
            <h5 class="mb-2">Planned Item</h5>
            ${combined_table_html}
          </div>

          

          <h5 class="mb-2"><b>Pending Item</b></h5>
          <div class="row mp-small-font">
            <div class="col-md-6" style="max-height:60vh; overflow:auto;">
              ${items_table_html}
            </div>

            <div class="col-md-6" style="max-height:60vh; overflow:auto;">
              ${mp_table_html}
            </div>
          </div>
        `;

          // ===============================
          // FOOTER ACTION BUTTONS
          // ===============================
          d.add_custom_action(
            __("Create"),
            () => {
              const selected_items = [];

              d.$body.find(".item-row-checkbox:checked").each(function () {
                const $row = $(this).closest("tr");

                selected_items.push({
                  item_code: $(this).data("item-code"),
                  qty: cint($row.find("td:eq(2)").text()),
                  picked_qty: cint($row.find("td:eq(3)").text()),
                  pending_qty: cint($row.find("td:eq(4)").text()),
                  item_group: $row.find("td:eq(5)").text() || null,
                  name: $row.find("td:eq(6)").text() || null,
                  parent: $row.find("td:eq(7)").text() || null,
                  packing_type: $row.find("td:eq(8)").text() || null,
                });
              });

              if (!selected_items.length) {
                frappe.msgprint("Please select at least one item");
                return;
              }

              create_new_plan(frm, selected_items);
            },
            "btn-primary"
          );


          d.add_custom_action(
            __("Merge"),
            () => {
              const selected_items = [];
              const selected_plans = [];

              d.$body.find(".mp-row-checkbox:checked").each(function () {
                const $row = $(this).closest("tr");

                selected_plans.push({
                  plan: $(this).data("plan"),
                  item_code: $row.data("item-code"),
                  workstation: $row.find("td:eq(3)").text(),
                  planned_qty: cint($row.find("td:eq(5)").text()),
                });
              });

              d.$body.find(".item-row-checkbox:checked").each(function () {
                const $row = $(this).closest("tr");

                selected_items.push({
                  item_code: $(this).data("item-code"),

                  ordered_qty: cint($row.find("td:eq(2)").text()), // ✅ Qty
                  picked_qty: cint($row.find("td:eq(3)").text()),
                  pending_qty: cint($row.find("td:eq(4)").text()),

                  item_group: $row.find("td:eq(5)").text() || null,
                  name: $row.find("td:eq(6)").text() || null,
                  parent: $row.find("td:eq(7)").text() || null,
                  packing_type: $row.find("td:eq(8)").text() || null,
                });
              });

              if (!selected_items.length) {
                frappe.msgprint("Please select at least one item");
                return;
              }

              merge_with_existing(frm, selected_items, selected_plans);
            },
            "btn-warning"
          );

          // Set the HTML content
          d.$body.html(layout_html);

          $("<style>")
            .prop("type", "text/css")
            .html(`
              .navbar {
                z-index: 1051 !important;
              }
              .modal-backdrop {
                z-index: 1040 !important;
              }
              .modal {
                z-index: 1050 !important;
              }
            `)
            .appendTo("head");


          d.show();

          // ⏳ wait till footer buttons are rendered
          setTimeout(() => {
            const $footer = d.$wrapper.find(".modal-footer");

            const $btn_create = $footer.find("button:contains('Create')");
            const $btn_merge = $footer.find("button:contains('Merge')");


            // 🔒 HARD HIDE - initially hidden
            $btn_create.addClass("d-none");
            $btn_merge.addClass("d-none");

            // STORE globally for reuse
            d._btn_create = $btn_create;
            d._btn_merge = $btn_merge;
          }, 100); // Increased timeout to 100ms for reliability



          // 🔹 Toggle MP checkboxes based on item selection
          d.$body.on(
            "change",
            ".item-row-checkbox, .mp-row-checkbox",
            function () {

              // 0️⃣ Ensure only one MP per item can be selected
              if ($(this).hasClass("mp-row-checkbox") && $(this).is(":checked")) {
                const current_item = $(this).closest("tr").data("item-code");

                // Uncheck other MP rows of the same item
                d.$body
                  .find(`tr[data-item-code="${current_item}"] .mp-row-checkbox`)
                  .not(this)
                  .prop("checked", false);
              }

              // 1️⃣ Collect selected item codes
              const selected_items_set = new Set();
              d.$body.find(".item-row-checkbox:checked").each(function () {
                selected_items_set.add($(this).data("item-code"));
              });

              // 2️⃣ Handle MP rows
              d.$body.find("tr[data-plan]").each(function () {
                const mp_item = $(this).data("item-code");
                const mp_checkbox = $(this).find(".mp-row-checkbox");
                const qty_input = $(this).find(".mp-total-qty");

                if (selected_items_set.has(mp_item)) {
                  // Item selected → MP checkbox enabled
                  mp_checkbox.prop("disabled", false);

                  // Qty editable ONLY if MP checkbox is checked
                  if (mp_checkbox.is(":checked")) {
                    qty_input.prop("disabled", false);
                  } else {
                    qty_input.prop("disabled", true).val(0);
                  }
                } else {
                  // Item not selected → lock everything
                  mp_checkbox.prop("checked", false).prop("disabled", true);
                  qty_input.prop("disabled", true).val(0);
                }
              });

              // 3️⃣ Button visibility logic
              const selected_items = d.$body.find(".item-row-checkbox:checked").length;
              const selected_mp = d.$body.find(".mp-row-checkbox:checked").length;

              if (!selected_items) {
                d._btn_create.addClass("d-none");
                d._btn_merge.addClass("d-none");
                return;
              }

              if (selected_items && !selected_mp) {
                d._btn_create.removeClass("d-none");
                d._btn_merge.addClass("d-none");
                return;
              }

              if (selected_items && selected_mp) {
                d._btn_merge.removeClass("d-none");
                d._btn_create.removeClass("d-none");
              }
            }
          );




          // ===============================
          // SAVE TOTAL QTY ON CHANGE
          // ===============================
          d.$body.on("change", ".mp-total-qty", function () {
            const plan = $(this).data("plan");
            const value = flt($(this).val());

            if (value < 0) {
              frappe.msgprint("Total Qty cannot be negative");
              return;
            }

            frappe.call({
              method: "frappe.client.set_value",
              args: {
                doctype: "Manufacturing Plan",
                name: plan,
                fieldname: "total_planned_qty",
                value: value,
              },
              callback: function () {
                frappe.show_alert({
                  message: `Updated Total Qty for ${plan}`,
                  indicator: "green",
                });
              },
            });
          });
        }
      }
    }
  });

}

function editableRow(label, value, fieldname, mandatory = false) {
  return `
    <div class="editable-row ${mandatory ? "mandatory-field" : ""}"
         data-field="${fieldname}"
         data-mandatory="${mandatory}">
      <b>
        ${label}
        ${mandatory ? '<span style="color:red">*</span>' : ""}
      </b><br>
      <span class="value">${frappe.utils.escape_html(value || "-")}</span>
      <span class="edit-icon"
            title="Edit"
            style="cursor:pointer; color:#6b7280; margin-left:6px;">
        ✏️
      </span>
    </div>
  `;
}

function join_items_with_plans(selected_items, selected_plans) {
  const planMap = {};
  console.log(selected_items);
  // group plans by item_code
  selected_plans.forEach(plan => {
    if (!planMap[plan.item_code]) {
      planMap[plan.item_code] = [];
    }
    planMap[plan.item_code].push(plan);
  });

  console.log(planMap);

  // join items with plans
  return selected_items.flatMap(item => {
    const plans = planMap[item.item_code] || [];

    return plans.map(plan => ({
      item_code: item.item_code,

      // item fields
      sales_order_item: item.name,
      parent: item.parent,
      item_group: item.item_group,
      ordered_qty: item.ordered_qty,
      packing_type: item.packing_type,
      picked_qty: item.picked_qty,
      pending_qty: item.pending_qty,

      // plan fields
      manufacturing_plan: plan.plan,
      workstation: plan.workstation,
      planned_qty: item.pending_qty,
    }));
  });
}


function merge_with_existing(frm, selected_items, selected_plans) {

  const merged_list = join_items_with_plans(
    selected_items,
    selected_plans
  );

  if (!merged_list.length) {
    frappe.msgprint("No matching Item Codes between items and plans");
    return;
  }

  console.log("Merged List:", merged_list);
  frappe.call({
    method:
      "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.merge_qty_with_existing_plan",
    args: {
      item_list: merged_list,
    },
    callback(r) {
      close_open_dialog_boxes(frm);
      frm.reload_doc();
      frm.refresh();
      console.log("Plans", r.message.created_plans);
      const plans_list = r.message.created_plans.join('<br>');
      frappe.msgprint("New Plan Created.", plans_list);
    }
  });
}

function create_new_plan(frm, selected_items) {
  const d = new frappe.ui.Dialog({
    title: "Create Manufacturing Plan",
    fields: [
      {
        fieldname: "workstation",
        label: "Workstation",
        fieldtype: "Link",
        options: "Workstation",
        reqd: 1,
      },
      {
        fieldname: "high_priority",
        label: "High Priority",
        fieldtype: "Check",
        default: 0,
      },
    ],
    primary_action_label: "Create",
    primary_action(values) {
      frappe.call({
        method:
          "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.create_new_manufacturing_plan_from_sales_order",
        args: {
          sales_order_name: frm.doc.name,
          workstation: values.workstation,
          merge_with_existing: 0,
          high_priority: values.high_priority,
          item_group: null,
          sales_order_items: selected_items,
        },
        callback(r) {
          d.hide();
          close_open_dialog_boxes(frm);
          frm.reload_doc();
          frm.refresh();
          console.log("Plans", r.message.created_plans);
          const plans_list = r.message.created_plans.join('<br>');
          frappe.msgprint("New Plan Created.", plans_list);
          // refresh_dialog_box(frm);
          // if (r && r.message) {
          //   setTimeout(() => {
          //     frappe.msgprint({
          //       title: "Created Plan",
          //       message: r.message.created_plans,
          //       indicator: "green"
          //     });
          //   }, 500);
          // }
        },
      });
    },
    secondary_action_label: "Close",
    secondary_action() {
      d.hide();
    },
  });

  d.show();
}


function show_contract_dialog(frm, data, resolve, reject) {
  // 🔹 STEP 1: Check company checkbox BEFORE dialog creation
  frappe.db
    .get_value(
      "Company",
      frm.doc.company,
      "customer_reference_required_on_so_approval"
    )
    .then((r) => {
      const reference_required =
        r.message?.customer_reference_required_on_so_approval === 1;

      // =========================
      // Dynamic fields array
      // =========================
      let fields = [
        { fieldtype: "Section Break", label: __("Customer Info") },

        {
          fieldtype: "Data",
          label: __("Customer"),
          fieldname: "customer_name",
          default: data.customer_name || "",
          read_only: 1,
        },
        {
          fieldtype: "Data",
          label: __("Primary Customer"),
          fieldname: "primary_customer",
          default: data.primary_customer || "",
          read_only: 1,
        },
        {
          fieldtype: "Link",
          label: __("Customer Group"),
          fieldname: "customer_group",
          options: "Customer Group",
          reqd: 1,
          default: data.customer_group || "",
        },
        {
          fieldtype: "Link",
          label: __("Sales Representative"),
          fieldname: "sales_representative",
          options: "Sales Person",
          reqd: 1,
          default: data.sales_representative || "",
        },
        {
          fieldtype: "HTML",
          fieldname: "contract_status_html",
          options: data.dealership_message
            ? `<div class="contract-status"
              style="color:#dc3545; margin-top:-10px; margin-bottom:10px;">
              ${data.dealership_message}
            </div>`
            : "",
        },

        { fieldtype: "Column Break" },

        {
          fieldtype: "Link",
          label: __("Payment Terms"),
          fieldname: "payment_terms_template",
          options: "Payment Terms Template",
          reqd: 1,
          default: data.payment_terms_template || "",
        },
      ];

      // 🔹 STEP 2: Conditionally add reference field
      if (reference_required) {
        fields.push({
          fieldtype: "HTML",
          fieldname: "reference_reviews_html",
          options: editableRow(
            __("Reference, Reviews and Other Information"),
            data.reference_reviews_and_other_information,
            "reference_reviews_and_other_information",
            true
          ),
        });
      }

      // =========================
      // Create Dialog
      // =========================
      const dialog = new frappe.ui.Dialog({
        title: __("Approval Contract Check"),
        fields,
        primary_action_label: __("Confirm & Approve"),
        primary_action(values) {
          if (!validateMandatoryEditableFields(dialog.$wrapper)) {
            return; // ❌ STOP approval
          }

          const updated_values = {};
          const tracked_fields = [
            "sales_representative",
            "customer_group",
            "payment_terms_template",
            "reference_reviews_and_other_information",
          ];

          tracked_fields.forEach((key) => {
            if (values[key] !== data[key]) {
              updated_values[key] = values[key];
            }
          });

          frappe.dom.freeze(__("Processing approval..."));
          dialog.hide();

          frappe.call({
            method:
              "ceramic.ceramic.doc_events.sales_order.update_user_contract_inputs",
            args: {
              sales_order: frm.doc.name,
              values: updated_values,
            },
            callback(r) {
              frappe.dom.unfreeze();
              if (r.message?.status === "success") {
                frm.reload_doc().then(() => {
                  frappe.show_alert(__("Sales Order approved."));
                  resolve();
                });
              } else {
                frappe.msgprint(__("Update failed."));
              }
            },
            error(err) {
              frappe.dom.unfreeze();
              frappe.msgprint(err.message || __("Unknown error"));
              reject(err);
            },
          });
        },
        secondary_action_label: __("Cancel"),
        secondary_action() {
          dialog.hide();
          reject(new Error("Approval Cancelled"));
        },
      });

      dialog.$wrapper.find(".modal-dialog").css("width", "700px");
      dialog.show();

      // =========================
      // ✏️ INLINE EDIT (NO SAVE)
      // =========================
      dialog.$wrapper.on("click", ".edit-icon", function () {
        const $row = $(this).closest(".editable-row");
        const field = $row.data("field");
        const oldValue = $row.find(".value").text().trim();

        const textarea = $(`
        <textarea class="form-control" rows="4" style="margin-top:6px;">
          ${oldValue === "-" ? "" : oldValue}
        </textarea>
      `);

        $row.find(".value, .edit-icon").hide();
        $row.append(textarea);
        textarea.focus();

        textarea.on("blur", function () {
          const newValue = textarea.val().trim();

          // 🔹 Update Customer immediately
          frappe.call({
            method: "frappe.client.set_value",
            args: {
              doctype: "Customer",
              name: frm.doc.customer,
              fieldname: field,
              value: newValue,
            },
          });

          textarea.remove();
          $row
            .find(".value")
            .text(newValue || "-")
            .show();
          $row.find(".edit-icon").show();
        });
      });
    });
}

function validateMandatoryEditableFields(wrapper) {
  let isValid = true;

  $(wrapper)
    .find(".editable-row[data-mandatory='true']")
    .each(function () {
      const value = $(this).find(".value").text().trim();

      if (!value || value === "-") {
        isValid = false;
        $(this).css("border", "1px solid red");
      } else {
        $(this).css("border", "");
      }
    });

  if (!isValid) {
    frappe.msgprint({
      title: __("Missing Mandatory Field"),
      message: __("Please fill all mandatory fields marked with *"),
      indicator: "red",
    });
  }

  return isValid;
}

function make_delivery_note_based_on_delivery_date(frm) {
  var delivery_dates = [];
  $.each(frm.doc.items || [], function (i, d) {
    if (!delivery_dates.includes(d.delivery_date)) {
      delivery_dates.push(d.delivery_date);
    }
  });

  var item_grid = frm.fields_dict["items"].grid;
  if (!item_grid.get_selected().length && delivery_dates.length > 1) {
    var dialog = new frappe.ui.Dialog({
      title: __("Select Items based on Delivery Date"),
      fields: [{ fieldtype: "HTML", fieldname: "dates_html" }],
    });

    var html = $(`
			<div style="border: 1px solid #d1d8dd">
				<div class="list-item list-item--head">
					<div class="list-item__content list-item__content--flex-2">
						${__("Delivery Date")}
					</div>
				</div>
				${delivery_dates
        .map(
          (date) => `
					<div class="list-item">
						<div class="list-item__content list-item__content--flex-2">
							<label>
								<input type="checkbox" data-date="${date}" checked="checked"/>
								${frappe.datetime.str_to_user(date)}
							</label>
						</div>
					</div>
				`
        )
        .join("")}
			</div>
		`);

    var wrapper = dialog.fields_dict.dates_html.$wrapper;
    wrapper.html(html);

    dialog.set_primary_action(__("Select"), function () {
      var dates = wrapper
        .find("input[type=checkbox]:checked")
        .map((i, el) => $(el).attr("data-date"))
        .toArray();

      if (!dates) return;

      $.each(dates, function (i, d) {
        $.each(item_grid.grid_rows || [], function (j, row) {
          if (row.doc.delivery_date == d) {
            row.doc.__checked = 1;
          }
        });
      });
      make_delivery_note(frm);
      dialog.hide();
    });
    dialog.show();
  } else {
    make_delivery_note(frm);
  }
}

function make_delivery_note(frm) {
  frappe.model.open_mapped_doc({
    method: "ceramic.ceramic.doc_events.sales_order.make_delivery_note",
    frm: frm,
  });
}

frappe.ui.form.on("Sales Order", {
  onload(frm) {
    // Wait until print dialog is opened
    frappe.ui.form.on("Sales Order", "print", () => {
      setTimeout(reorder_print_formats, 300);
    });
  },
});

function reorder_print_formats() {
  const desired_order = [
    "Sales Order picked status V2",
    "Sales Order Status v3",
    "Sales Order Status v2",
    "Sales Order Status",
    "Sales Order Pending to Pick",
    "Standard",
  ];

  const select = document.querySelector(".print-format-select");

  if (!select) {
    console.warn("Print format dropdown not found");
    return;
  }

  const options = Array.from(select.options);

  const optionMap = {};
  options.forEach((opt) => {
    optionMap[opt.text.trim()] = opt;
  });

  // Clear existing options
  select.innerHTML = "";

  // Add in desired order
  desired_order.forEach((name) => {
    if (optionMap[name]) {
      select.appendChild(optionMap[name]);
      delete optionMap[name];
    }
  });

  // Append remaining formats (not listed)
  Object.values(optionMap).forEach((opt) => {
    select.appendChild(opt);
  });
}

frappe.ui.form.on("Sales Order", {
  customer(frm) {
    trigger_so_fetch(frm);
  },

  primary_customer(frm) {
    trigger_so_fetch(frm);
  },

  company(frm) {
    trigger_so_fetch(frm);
  }
});

function trigger_so_fetch(frm) {
  const customer = frm.doc.primary_customer || frm.doc.customer;
  const company = frm.doc.company;

  if (!customer || !company) return;

  // ⏳ Delay to let ERPNext finish internal logic
  setTimeout(() => {
    fetch_sales_team_for_so(frm, customer);
  }, 500);
}

function fetch_sales_team_for_so(frm, customer) {
  frappe.call({
    method: "frappe.client.get",
    args: {
      doctype: "Customer",
      name: customer
    },
    callback(r) {
      if (!r.message || !r.message.sales_team) return;

      const so_company = frm.doc.company.trim();

      for (let row of r.message.sales_team) {
        const row_company = (row.company || row.company_ || "").trim();

        if (row_company === so_company) {

          console.log("✅ FINAL SETTING SALES ORDER VALUES");

          // 🔥 FORCE SET AFTER ERPNext LOGIC
          frm.set_value("sales_head", row.sales_person || "");
          frm.set_value(
            "regional_sales_manager",
            row.regional_sales_manager || ""
          );
          frm.set_value("dispatch_person", row.sales_manager || "");

          break;
        }
      }
    }
  });
}
