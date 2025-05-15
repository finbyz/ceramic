frappe.ui.form.on('Customer Credit Points', {
    // refresh:function(frm){
    //     // Filter item_code based on selected delivery note
    //     frm.fields_dict.tiles_breakage_claims_items.grid.update_docfield_property('item_code', 'get_query', function (doc, cdt, cdn) {
    //         if (!frm.doc.delivery_note) {
    //             frappe.msgprint("Please select a Delivery Note first.");
    //             return {};
    //         }

    //         return {
    //             query: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_items",
    //             filters: {
    //                 delivery_note: frm.doc.delivery_note
    //             }
    //         };
    //     });
    //     frm.fields_dict.tiles_breakage_claims_items.grid.update_docfield_property('batch_number', 'get_query', function (doc, cdt, cdn) {
    //         if (!frm.doc.delivery_note) {
    //             frappe.msgprint("Please select a Delivery Note first.");
    //             return {};
    //         }
        
    //         return {
    //             query: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_batches",
    //             filters: {
    //                 delivery_note: frm.doc.delivery_note
    //             }
    //         };
    //     });
    //     // frm.clear_table("tiles_breakage_claims_items");
    //     // frm.refresh_field("tiles_breakage_claims_items");
    // },
    // onload: function(frm) {
    //     // frm.fields_dict['tiles_breakage_claims_items'].grid.get_field('batch_number').get_query = function (doc, cdt, cdn) {
    //     //   let child = locals[cdt][cdn];
    //     //   return {
    //     //     filters: {
    //     //       item: child.item_code
    //     //     }
    //     //   };
    //     // };
    // },
    // delivery_note: function(frm) {
    //     if (frm.doc.delivery_note) {
    //         frappe.call({
    //             method: "frappe.client.get",
    //             args: {
    //                 doctype: "Delivery Note",
    //                 name: frm.doc.delivery_note
    //             },
    //             callback: function(r) {
    //                 if (r.message) {
    //                     // Example fields you might want to fetch
    //                     frm.set_value("sales_head", r.message.sales_head || "");
    //                     frm.set_value("customer_name", r.message.customer || "");
    //                     frm.set_value("sales_representative", r.message.regional_sales_manager || "");
                        
    //                     // Add more fields as needed
    //                 }
    //             }
    //         });
    //     }
    // },
});
frappe.ui.form.on('Tiles Breakage Claims Items', {
    // item_code: function(frm, cdt, cdn) {
    //     let child = locals[cdt][cdn];
    //     if (frm.doc.delivery_note && child.item_code) {
    //         frappe.call({
    //             method: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_item_qty_from_dn",
    //             args: {
    //                 delivery_note: frm.doc.delivery_note,
    //                 item_code: child.item_code
    //             },
    //             callback: function(r) {
    //                 if (r.message !== undefined) {
    //                     frappe.model.set_value(cdt, cdn, 'total_purchased_qty', r.message);
    //                     // console.log(r.message)
    //                 } else {
    //                     frappe.model.set_value(cdt, cdn, 'total_purchased_qty', 0);
    //                 }
    //             }
    //         });
    //     }
    // },
    
    // credit_point: function(frm, cdt, cdn) {
    //     calculate_total_credit_points(frm);
    // }
});




frappe.ui.form.on('Customer Credit Points', {
    customer_name: function(frm) {
        if (frm.doc.customer_name) {
            frappe.db.get_value("Customer", frm.doc.customer_name, ["sales_head", "sales_representative"])
                .then(r => {
                    frm.set_value("sales_head", r.message.sales_head || "");
                    frm.set_value("sales_representative", r.message.sales_representative || "");
                })
        } else {
            frm.set_value("sales_head", "");
            frm.set_value("sales_representative", "");
        }
    },
    voucher_no: function(frm){
        if (frm.doc.voucher_type == "Sales Invoice"){
            frappe.db.get_value("Sales Invoice", frm.doc.voucher_no, ["place_of_supply", "territory","posting_date"])
                .then(r => {
                    frm.set_value("place_of_supply", r.message.place_of_supply || "");
                    frm.set_value("territory", r.message.territory || "");
                    frm.set_value("date", r.message.posting_date || "");
                })
        } else {
            frm.set_value("place_of_supply", "");
            frm.set_value("territory", "");
            frm.set_value("date", "");
        }
    },
   
    onload: function(frm) {
        // Attach per-row item_code filter
        frm.fields_dict.tiles_breakage_claims_items.grid.get_field('item_code').get_query = function(doc, cdt, cdn) {
            const row = locals[cdt][cdn];

            // Only filter if delivery_note is selected and filter data is loaded
            if (row.delivery_note && Array.isArray(row._item_code_filter)) {
                return {
                    filters: {
                        name: ['in', row._item_code_filter]
                    }
                };
            }
            return {};  // No filter fallback
        };
        frm.fields_dict['tiles_breakage_claims_items'].grid.get_field('batch_number').get_query = function (doc, cdt, cdn) {
          let child = locals[cdt][cdn];
          return {
            filters: {
              item: child.item_code
            }
          };
        };
    }
});
frappe.ui.form.on('Tiles Breakage Claims Items', {
    delivery_note: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.delivery_note) {
            frappe.model.set_value(cdt, cdn, 'item_code', null);
            row._item_code_filter = [];  // Clear filter
            frm.refresh_field('tiles_breakage_claims_items');
            return;
        }

        frappe.call({
            method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_items',
            args: { delivery_note: row.delivery_note },
            callback: function(r) {
                if (!r.exc && Array.isArray(r.message)) {
                    const item_codes = r.message.map(i => i.item_code);

                    // Store per-row filter in special variable (not saved in DB)
                    row._item_code_filter = item_codes;

                    // Reset invalid item_code
                    if (row.item_code && !item_codes.includes(row.item_code)) {
                        frappe.model.set_value(cdt, cdn, 'item_code', null);
                    }

                    frm.refresh_field('tiles_breakage_claims_items');
                }
            }
        });
    }
});