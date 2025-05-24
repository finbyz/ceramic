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
frappe.ui.form.on('Customer Credit Points', {
    customer_name: function(frm) {
        if (frm.doc.customer_name) {
            frappe.db.get_value("Customer", frm.doc.customer_name, ["sales_head", "sales_representative"])
                .then(r => {
                    frm.set_value("sales_head", r.message.sales_head || "");
                    frm.set_value("sales_representative", r.message.sales_representative || "");
                });
        } else {
            frm.set_value("sales_head", "");
            frm.set_value("sales_representative", "");
        }
    },

    voucher_no: function(frm) {
        if (frm.doc.voucher_type == "Sales Invoice") {
            frappe.db.get_value("Sales Invoice", frm.doc.voucher_no, ["place_of_supply", "territory", "posting_date"])
                .then(r => {
                    frm.set_value("place_of_supply", r.message.place_of_supply || "");
                    frm.set_value("territory", r.message.territory || "");
                    frm.set_value("date", r.message.posting_date || "");
                });
        } else {
            frm.set_value("place_of_supply", "");
            frm.set_value("territory", "");
            frm.set_value("date", "");
        }
    },

    onload: function(frm) {
        frm.fields_dict.tiles_breakage_claims_items.grid.get_field('item_code').get_query = function(doc, cdt, cdn) {
            const row = locals[cdt][cdn];
            if (row.delivery_note && Array.isArray(row._item_code_filter)) {
                return {
                    filters: {
                        name: ['in', row._item_code_filter]
                    }
                };
            }
            return {};
        };

        frm.fields_dict.tiles_breakage_claims_items.grid.get_field('batch_number').get_query = function(doc, cdt, cdn) {
            const row = locals[cdt][cdn];
            if (row.delivery_note && Array.isArray(row._batch_number_filter)) {
                return {
                    filters: {
                        name: ['in', row._batch_number_filter]
                    }
                };
            }
            return {};
        };
    }
});

frappe.ui.form.on('Tiles Breakage Claims Items', {
    // total_broken_boxes: function(frm, cdt, cdn) {
    //     console.log("1")
    //     const row = locals[cdt][cdn];

    //     if (
    //         row.total_broken_boxes != null &&
    //         row.total_purchased_qty != null &&
    //         row.rate != null &&
    //         row.item_category
    //     ) {
    //         let excess_broken = 0;

    //         if (row.item_category === 'P1') {
    //             console.log("2")
    //             excess_broken = row.total_broken_boxes - Math.round(0.01 * row.total_purchased_qty);
    //         } else {
    //             excess_broken = row.total_broken_boxes;
    //         }

    //         if (excess_broken < 0) excess_broken = 0;

    //         frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
    //         frappe.model.set_value(cdt, cdn, 'credit_point', excess_broken * row.rate);
    //     }
    // },

    // total_purchased_qty: function(frm, cdt, cdn) {
    //     const row = locals[cdt][cdn];
    //     console.log("3")

    //     if (
    //         row.total_broken_boxes != null &&
    //         row.total_purchased_qty != null &&
    //         row.rate != null &&
    //         row.item_category
    //     ) {
    //         let excess_broken = 0;

    //         if (row.item_category === 'P1') {
    //             console.log("4")
    //             excess_broken = row.total_broken_boxes - Math.round(0.01 * row.total_purchased_qty);
    //         } else {
    //             excess_broken = row.total_broken_boxes;
    //         }

    //         if (excess_broken < 0) excess_broken = 0;

    //         frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
    //         frappe.model.set_value(cdt, cdn, 'credit_point', excess_broken * row.rate);
    //     }
    // },
    // rate: function(frm, cdt, cdn) {
    //     console.log("5")
    //     const row = locals[cdt][cdn];

    //     if (
    //         row.total_broken_boxes != null &&
    //         row.total_purchased_qty != null &&
    //         row.rate != null &&
    //         row.item_category
    //     ) {
    //         let excess_broken = 0;
    //         console.log("6")
    //         if (row.item_category === 'P1') {
    //             excess_broken = row.total_broken_boxes - Math.round(0.01 * row.total_purchased_qty);
    //         } else {
    //             excess_broken = row.total_broken_boxes;
    //         }

    //         if (excess_broken < 0) excess_broken = 0;

    //         frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
    //         frappe.model.set_value(cdt, cdn, 'credit_point', excess_broken * row.rate);
    //     }
    // },
    total_broken_boxes: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        const { excess_broken, credit_point } = calculate_excess_and_credit(row);
        frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
        frappe.model.set_value(cdt, cdn, 'credit_point', credit_point);
    },

    total_purchased_qty: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        const { excess_broken, credit_point } = calculate_excess_and_credit(row);
        frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
        frappe.model.set_value(cdt, cdn, 'credit_point', credit_point);
    },

    rate: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        const { excess_broken, credit_point } = calculate_excess_and_credit(row);
        frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
        frappe.model.set_value(cdt, cdn, 'credit_point', credit_point);
    },

    excess_broken_boxe: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        // Manual override case — use current excess_broken_boxe and rate
        if (row.excess_broken_boxe != null && row.rate != null) {
            frappe.model.set_value(cdt, cdn, 'credit_point', row.excess_broken_boxe * row.rate);
        }
    },
    item_category: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        console.log("7")

        if (
            row.total_broken_boxes != null &&
            row.total_purchased_qty != null &&
            row.rate != null &&
            row.item_category
        ) {
            let excess_broken = 0;

            if (row.item_category === 'P1') {
                console.log("8")
                excess_broken = row.total_broken_boxes - Math.round(0.01 * row.total_purchased_qty);
            } else {
                excess_broken = row.total_broken_boxes;
            }

            if (excess_broken < 0) excess_broken = 0;

            frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess_broken);
            frappe.model.set_value(cdt, cdn, 'credit_point', excess_broken * row.rate);
        }
    },
    delivery_note: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.delivery_note) {
            frappe.model.set_value(cdt, cdn, 'item_code', null);
            frappe.model.set_value(cdt, cdn, 'batch_number', null);
            frappe.model.set_value(cdt, cdn, 'total_purchased_qty', null);

            row._item_code_filter = [];
            row._batch_number_filter = [];

            frm.refresh_field('tiles_breakage_claims_items');
            return;
        }

        frappe.call({
            method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.get_delivery_note_items',
            args: { delivery_note: row.delivery_note },
            callback: function(r) {
                if (!r.exc && r.message) {
                    const item_codes = r.message.item_codes || [];
                    const batch_numbers = r.message.batch_nos || [];
                    const qty_map = r.message.qty_map || {};

                    row._item_code_filter = item_codes;
                    row._batch_number_filter = batch_numbers;
                    row._qty_map = qty_map;

                    // Clear invalid values
                    if (row.item_code && !item_codes.includes(row.item_code)) {
                        frappe.model.set_value(cdt, cdn, 'item_code', null);
                    }
                    if (row.batch_number && !batch_numbers.includes(row.batch_number)) {
                        frappe.model.set_value(cdt, cdn, 'batch_number', null);
                    }

                    frm.refresh_field('tiles_breakage_claims_items');
                }
            }
        });
    },

    batch_number: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        // Set total_purchased_qty when batch_number is selected, using qty map from delivery_note call
        if (row.delivery_note && row.item_code && row._qty_map) {
            const qty = row._qty_map[row.item_code] || 0;
            frappe.model.set_value(cdt, cdn, 'total_purchased_qty', qty);
        } else {
            frappe.model.set_value(cdt, cdn, 'total_purchased_qty', null);
        }

        frm.refresh_field('tiles_breakage_claims_items');
    },
    item_code: function(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        // If item_code is cleared, reset item_series
        if (!row.item_code) {
            frappe.model.set_value(cdt, cdn, 'item_series', null);
            return;
        }

        // Step 1: Get the Item doc
        frappe.db.get_doc('Item', row.item_code).then(item_doc => {
            const tile_quality = item_doc.tile_quality;
            const item_group = item_doc.item_group;

            if (!tile_quality || !item_group) return;

            // Step 2: Get the Item Group doc
            frappe.db.get_doc('Item Group', item_group).then(group_doc => {
                const tile_quality_items = group_doc.tile_quality_item || [];

                // Step 3: Match tile_quality
                const match = tile_quality_items.find(d => d.tile_quality === tile_quality);

                // Step 4: Set item_series if match found
                if (match && match.item_series) {
                    frappe.model.set_value(cdt, cdn, 'item_series', match.item_series);
                } else {
                    frappe.model.set_value(cdt, cdn, 'item_series', null);
                }
            });
        });
    }
});

function calculate_excess_and_credit(row) {
    let excess_broken = 0;

    if (
        row.total_broken_boxes != null &&
        row.total_purchased_qty != null &&
        row.rate != null &&
        row.item_category
    ) {
        if (row.item_category === 'P1') {
            excess_broken = row.total_broken_boxes - Math.round(0.01 * row.total_purchased_qty);
        } else {
            excess_broken = row.total_broken_boxes;
        }

        if (excess_broken < 0) excess_broken = 0;

        return {
            excess_broken: excess_broken,
            credit_point: excess_broken * row.rate
        };
    }

    return {
        excess_broken: 0,
        credit_point: 0
    };
}

function calculate_credit_point(frm, cdt, cdn) {
    const row = locals[cdt][cdn];

    if (
        row.total_broken_boxes != null &&
        row.total_purchased_qty != null &&
        row.rate != null &&
        row.item_category
    ) {
        let excess = 0;

        if (row.item_category === 'P1') {
            let allowed = Math.round(0.01 * row.total_purchased_qty);
            excess = row.total_broken_boxes - allowed;
        } else {
            excess = row.total_broken_boxes;
        }

        if (excess < 0) excess = 0;

        frappe.model.set_value(cdt, cdn, 'excess_broken_boxe', excess);
        frappe.model.set_value(cdt, cdn, 'credit_point', row.rate * excess);
    }
}
