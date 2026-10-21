//NewV16: In Frappe v16, top-level this.frm and cur_frm.fields_dict are undefined at script evaluation time causing TypeError. Queries moved to form setup hook.
/*
cur_frm.fields_dict.taxes_and_charges.get_query = function(doc) {
	return {
		filters: {
			"docstatus": 0 && 1,
			"company": doc.company
		}
	}
};

this.frm.cscript.onload = function (frm) {
		this.frm.set_query("item_code", "items", function (doc) {
			return {
				query: "erpnext.controllers.queries.item_query",
				filters: [
	
					['is_purchase_item', '=', 1],
					// ['authority', 'in', ['', doc.authority]]
				]
			}
		});
}
*/
frappe.ui.form.on('Purchase Invoice', {
	//NewV16: Setup field queries using standard frm.set_query in setup hook
	setup: function(frm) {
		frm.set_query("taxes_and_charges", function(doc) {
			return {
				filters: {
					"company": doc.company
				}
			};
		});
		frm.set_query("item_code", "items", function (doc) {
			return {
				query: "erpnext.controllers.queries.item_query",
				filters: [
					['is_purchase_item', '=', 1],
				]
			};
		});
	},
	validate: function(frm){
		if (frm.doc.amended_from && frm.doc.__islocal && frm.doc.docstatus == 0){
			frm.set_value("pi_ref", null);
		}
		//NewV16: Use frm instead of cur_frm
		// if (cur_frm.doc.company && frm.doc.__islocal){
		// 	frappe.db.get_value("Company", cur_frm.doc.company, 'company_series',(r) => {
		// 		frm.set_value('company_series', r.company_series);
		// 	});
		// }
		if (frm.doc.company && frm.doc.__islocal){
			frappe.db.get_value("Company", frm.doc.company, 'company_series',(r) => {
				frm.set_value('company_series', r.company_series);
			});
		}
		if (frm.doc.__islocal){
			frm.trigger('naming_series');
		}
		frm.set_df_property("company", "read_only", (!frm.doc.__islocal || frm.doc.amended_from) ? 1 : 0);
		if (!frm.doc.cost_center) {
            frappe.db.get_value("Company", frm.doc.company, 'cost_center', function(r) {
                frm.set_value('cost_center', r.cost_center)
            })
        }
	},
	// onload: function(frm){
	// 	frm.set_value("cost_center", "")
	// },
	naming_series: function(frm) {
		if (frm.doc.company && !frm.doc.amended_from){
			frappe.call({
				method: "ceramic.api.check_counter_series",
				args: {
					'name': frm.doc.naming_series,
					'date': frm.doc.posting_date,
					'company_series': frm.doc.company_series,
				},
				callback: function(e) {
					frm.set_value("series_value", e.message);
				}
			});
		}
	},
	company: function(frm){
		if (frm.doc.__islocal){
			frm.trigger('naming_series');
			frm.trigger('set_cost_center');
		}
	},
	set_cost_center: function (frm) {
		frappe.db.get_value("Company", frm.doc.company, 'cost_center', function (r) {
			if (r.cost_center) {
				frm.doc.items.forEach(function (d) {
					frappe.model.set_value(d.doctype,d.name,'cost_center',r.cost_center)
				})
			}
		})
	},
	company_series: function(frm){
		if (frm.doc.__islocal){
			frm.trigger('naming_series');
		}
	},
	buying_price_list: function(frm) {
        // 1. Refresh the entire items child table
        frm.refresh_field("items");
        // 2. Loop through each row in items
        (frm.doc.items || []).forEach(row => {
            // Option A: force re-render the cell
            frappe.model.set_value(row.doctype, row.name, "item_code", row.item_code);
            // Option B: also trigger the item_code handler (runs ERPNext logic for prices, etc.)
            frm.script_manager.trigger("item_code", row.doctype, row.name);
        });
    }
});
frappe.ui.form.on("Purchase Invoice Item", {
	// sqf_rate: (frm, cdt, cdn) => {
    //     let d = locals[cdt][cdn];
    //     if (d.sqf_rate) {
    //         frappe.db.get_value("Item Group", d.item_group, 'sqf_calculation', function(r) {
    //             let calculation_factor = r.sqf_calculation || 15.5; // Default to 15.5 if no factor found
    //             frappe.model.set_value(cdt, cdn, 'rate', flt(d.sqf_rate * calculation_factor));
    //         });
    //     }
    // },
	item_code: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];

        if (row.item_code) {
			frappe.db.get_value('Item', row.item_code, 'tile_quality')
				.then(r => {
				if (r.message) {
					frappe.model.set_value(cdt, cdn, 'tile_quality', r.message.tile_quality);
				}
				});
			
            frappe.call({
                method: "frappe.client.get_value",
                args: {
                    doctype: "Item Price",
                    filters: {
                        item_code: row.item_code,
                        price_list: frm.doc.buying_price_list
                    },
                    fieldname: "sqf_rate"
                },
                callback: function(response) {
                    if (response.message) {
                        let sqf_rate = response.message.sqf_rate || 0;
                        frappe.model.set_value(cdt, cdn, "sqf_price_list_rate", sqf_rate);
                        frappe.model.set_value(cdt, cdn, "sqf_rate", sqf_rate);
                    }
                }
            });
        }
    }
})