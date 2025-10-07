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
frappe.ui.form.on('Purchase Invoice', {
	refresh: function(frm){
		// if (!frm.is_new() && frm.doc.docstatus === 2 && frappe.user_roles.includes("Local Admin")) {
        //     frm.add_custom_button(__("Delete Invoice"), function() {
        //         frappe.confirm(
        //             __("Are you sure you want to permanently delete this Purchase Invoice and its linked records?"),
        //             function() {
        //                 frappe.call({
        //                     method: "ceramic.ceramic.doc_events.purchase_invoice.force_delete_purchase_invoice",
        //                     args: {
        //                         invoice_name: frm.doc.name
        //                     },
        //                     callback: function(r) {
        //                         if (!r.exc) {
        //                             frappe.msgprint(r.message);
        //                             frappe.set_route("List", "Purchase Invoice");
        //                         }
        //                     }
        //                 });
        //             }
        //         );
        //     }).addClass("btn-danger"); // 🔴 make button red for clarity
        // }
		// if (!frm.is_new() && frm.doc.docstatus === 2 && frappe.user_roles.includes("Local Admin")) {

        //     // 🧹 Prevent duplicate buttons or comments
        //     frm.dashboard.clear_headline();
        //     frm.dashboard.clear_comment();
        //     frm.custom_delete_button_added = false;

        //     frappe.db.get_value('Purchase Invoice', { 'amended_from': frm.doc.name }, 'name')
        //         .then(r => {
        //             if (!r || !r.message || !r.message.name) {
        //                 // ✅ No amendment exists → show delete button
        //                 if (!frm.custom_delete_button_added) {
        //                     frm.add_custom_button(__("Delete Invoice"), function () {
        //                         frappe.confirm(
        //                             __("Are you sure you want to permanently delete this Purchase Invoice and its linked records?"),
        //                             function () {
        //                                 frappe.call({
        //                                     method: "ceramic.ceramic.doc_events.purchase_invoice.force_delete_purchase_invoice",
        //                                     args: { invoice_name: frm.doc.name },
        //                                     callback: function (r) {
        //                                         if (!r.exc) {
        //                                             frappe.msgprint(r.message);
        //                                             frappe.set_route("List", "Purchase Invoice");
        //                                         }
        //                                     }
        //                                 });
        //                             }
        //                         );
        //                     }).addClass("btn-danger");

        //                     frm.custom_delete_button_added = true;
        //                 }

        //             } else {
        //                 // 🚫 Amendment exists → show message only once
        //                 let amended_invoice = r.message.name;
        //                 frm.dashboard.add_comment(
        //                     __('This Purchase Invoice has already been amended as {0}. Delete option is disabled.',
        //                         [repl('<a href="/app/purchase-invoice/' + amended_invoice + '">' + amended_invoice + '</a>')]
        //                     ),
        //                     'red'
        //                 );
        //             }
        //         });
        // }
		if (frm.doc.docstatus == 1) {
            cur_frm.add_custom_button(__('Purchase Invoice Testing'), function() {
                frm.events.make_purchase_invoice_test(frm);
            }, __('Create'));
        }
		
		if (frm.doc.amended_from && frm.doc.__islocal && frm.doc.docstatus == 0){
			frm.set_value("pi_ref", null);
		}
		if (cur_frm.doc.company && frm.doc.__islocal){
			frappe.db.get_value("Company", cur_frm.doc.company, 'company_series',(r) => {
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
		
        if (frm.doc.docstatus === 1 && frm.doc.authority == "Unauthorized") {
            frm.add_custom_button("Force Cancel", () => {
                frappe.call({
                    method: "ceramic.ceramic.doc_events.purchase_invoice.unlink_and_cancel_invoice",
                    args: {
                        pi_name: frm.doc.name
                    },
                });
            });
        }
	},
	// make_purchase_invoice_test: function(frm) {
	// 	frappe.call({
	// 		method: "ceramic.ceramic.doc_events.purchase_invoice.create_test_purchase_invoice",
	// 		args: {
	// 			docname: frm.doc.name
	// 		},
	// 		callback: function(r) {
	// 			if (!r.exc) {
	// 				frappe.msgprint(__('Purchase Invoice created: ') + r.message);
	// 				frm.reload_doc();
	// 			}
	// 		}
	// 	});
	// },
	make_purchase_invoice_test: function(frm) {
	frappe.call({
		method: "ceramic.ceramic.doc_events.purchase_invoice.create_test_purchase_invoice",
		args: {
			docname: frm.doc.name
		},
		callback: function(r) {
				if (r && !r.exc && r.message && (r.message.name || typeof r.message === 'string')) {
					const invoice_name = r.message.name || r.message;
                    frappe.show_alert({
                        message: __('Purchase Invoice {0} created successfully : ', [invoice_name]),
                        title: __('Purchase Invoice Created'),
                        indicator: 'green',
                    });
					setTimeout(() => {
                    frappe.set_route('Form', 'Purchase Invoice', invoice_name);
                }, 1500);
				}
		}
	});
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
	onload(frm) {
		frm.ignore_doctypes_on_cancel_all = ["Purchase Invoice"]
        if (frm.is_new() && !frm.doc.bill_date) {
            frm.set_value('bill_date', frm.doc.posting_date || frappe.datetime.get_today());
        }
    },
	posting_date(frm) {
        // Set bill_date equal to posting_date
        frm.set_value('bill_date', frm.doc.posting_date);
    },
	buying_price_list: function(frm) {
        // Loop through items and update sqf_rate based on selected buying_price_list
        (frm.doc.items || []).forEach(row => {
            if (row.item_code) {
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
                    callback: function(r) {
                        if (r.message) {
                            frappe.model.set_value(row.doctype, row.name, "sqf_rate", r.message.sqf_rate || 0);
                        }
                    }
                });
            }
        });
    }
});

frappe.ui.form.on("Purchase Invoice Item", {
    sqf_rate: function(frm, cdt, cdn) {
        let d = locals[cdt][cdn];
        if (!d.sqf_rate) return;

        frappe.db.get_value("Item Group", d.item_group, "sqf_calculation").then(r => {
            let factor = (r && r.message && r.message.sqf_calculation) || 15.5;
            frappe.model.set_value(cdt, cdn, "rate", flt(d.sqf_rate) * flt(factor));
        });
    },
    item_code: function(frm, cdt, cdn) {
        let d = locals[cdt][cdn];
        if (!d.item_code || !frm.doc.buying_price_list) return;

        frappe.call({
            method: "frappe.client.get_value",
            args: {
                doctype: "Item Price",
                filters: {
                    item_code: d.item_code,
                    price_list: frm.doc.buying_price_list
                },
                fieldname: "sqf_rate"
            },
            callback: function(r) {
                if (r.message) {
                    frappe.model.set_value(cdt, cdn, "sqf_rate", r.message.sqf_rate || 0);
                }
            }
        });
    }
});