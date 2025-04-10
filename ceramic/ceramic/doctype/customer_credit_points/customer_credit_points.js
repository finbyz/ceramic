frappe.ui.form.on('Customer Credit Points', {
    refresh:function(frm){
        // Filter item_code based on selected delivery note
        frm.fields_dict.tiles_breakage_claims_items.grid.update_docfield_property('item_code', 'get_query', function (doc, cdt, cdn) {
            if (!frm.doc.delivery_note) {
                frappe.msgprint("Please select a Delivery Note first.");
                return {};
            }

            return {
                query: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_items",
                filters: {
                    delivery_note: frm.doc.delivery_note
                }
            };
        });
        frm.fields_dict.tiles_breakage_claims_items.grid.update_docfield_property('batch_number', 'get_query', function (doc, cdt, cdn) {
            if (!frm.doc.delivery_note) {
                frappe.msgprint("Please select a Delivery Note first.");
                return {};
            }
        
            return {
                query: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_batches",
                filters: {
                    delivery_note: frm.doc.delivery_note
                }
            };
        });
        // frm.clear_table("tiles_breakage_claims_items");
        // frm.refresh_field("tiles_breakage_claims_items");
    },
    onload: function(frm) {
        // frm.fields_dict['tiles_breakage_claims_items'].grid.get_field('batch_number').get_query = function (doc, cdt, cdn) {
        //   let child = locals[cdt][cdn];
        //   return {
        //     filters: {
        //       item: child.item_code
        //     }
        //   };
        // };
    },
});
frappe.ui.form.on('Tiles Breakage Claims Items', {
    item_code: function(frm, cdt, cdn) {
        let child = locals[cdt][cdn];
        if (frm.doc.delivery_note && child.item_code) {
            frappe.call({
                method: "ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_item_qty_from_dn",
                args: {
                    delivery_note: frm.doc.delivery_note,
                    item_code: child.item_code
                },
                callback: function(r) {
                    if (r.message !== undefined) {
                        frappe.model.set_value(cdt, cdn, 'total_purchased_qty', r.message);
                        // console.log(r.message)
                    } else {
                        frappe.model.set_value(cdt, cdn, 'total_purchased_qty', 0);
                    }
                }
            });
        }
    },
    credit_point: function(frm, cdt, cdn) {
        calculate_total_credit_points(frm);
    }
});
function calculate_total_credit_points(frm) {
    let total = 0;
    (frm.doc.tiles_breakage_claims_items || []).forEach(row => {
        total += flt(row.credit_point);
    });
    frm.set_value('total_credit_points', total);
}