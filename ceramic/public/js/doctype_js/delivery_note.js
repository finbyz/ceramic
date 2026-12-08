//NewV16: Overwriting standard DeliveryNoteController breaks ERPNext v16 form rendering, and top-level this.frm.cscript.onload / cur_frm.fields_dict throw TypeError because this and cur_frm are not initialized when the script loads. All custom queries moved to form setup hook below.
/*
cur_frm.fields_dict.items.grid.get_field("item_code").get_query = function(doc,cdt,cdn) {
	let d = locals[cdt][cdn];
	if(cur_frm.doc.authority == "Authorized"){
		return {
			filters: {
				"item_series": ['NOT IN', [null, '']],
			}
		}
	}else{
		return {
			filters: {
				"item_series": ['IN', [null, '']],
			}
		}
	}
		
};
// cur_frm.set_query("shipping_address_name", function () {
// 	return {
// 		query: "frappe.contacts.doctype.address.address.address_query",
// 		filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer }
// 	};
// });
// cur_frm.set_query("si_ref", function (doc) {
// 	return {

// 		filters: {
// 			"primary_customer":doc.primary_customer,
// 			"company":doc.company,
// 			"docstatus":doc.docstatus==1,
// 			"posting_date":doc.posting_date
// 		}
// 	};
// });


cur_frm.set_query("customer_address", function () {
	return {
		query: "frappe.contacts.doctype.address.address.address_query",
		filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer }
	};
});
erpnext.stock.DeliveryNoteController = class DeliveryNoteController extends erpnext.selling.SellingController {
	refresh(doc, dt, dn) {
		var me = this;
		// this._super();
		if ((!doc.is_return) && (doc.status!="Closed" || this.frm.is_new())) {
			if (this.frm.doc.docstatus===0) {
				this.frm.add_custom_button(__('Sales Order'),
					function() {
						erpnext.utils.map_current_doc({
							method: "ceramic.ceramic.doc_events.sales_order.make_delivery_note",
							source_doctype: "Sales Order",
							target: me.frm,
							setters: {
								customer: me.frm.doc.customer || undefined,
							},
							get_query_filters: {
								docstatus: 1,
								status: ["not in", ["Closed", "On Hold"]],
								per_delivered: ["<", 99.99],
								company: me.frm.doc.company,
								project: me.frm.doc.project || undefined,
							}
						})
					}, __("Get items from"));
			}
		}

		if (!doc.is_return && doc.status!="Closed") {
			if(flt(doc.per_installed, 2) < 100 && doc.docstatus==1)
				this.frm.add_custom_button(__('Installation Note'), function() {
					me.make_installation_note() }, __('Create'));

			if (doc.docstatus==1) {
				this.frm.add_custom_button(__('Sales Return'), function() {
					me.make_sales_return() }, __('Create'));
			}

			if (doc.docstatus==1) {
				this.frm.add_custom_button(__('Delivery Trip'), function() {
					me.make_delivery_trip() }, __('Create'));
			}

			if(doc.docstatus==0 && !doc.__islocal) {
				this.frm.add_custom_button(__('Packing Slip'), function() {
					frappe.model.open_mapped_doc({
						method: "erpnext.stock.doctype.delivery_note.delivery_note.make_packing_slip",
						frm: me.frm
					}) }, __('Create'));
			}

			if (!doc.__islocal && doc.docstatus==1) {
				this.frm.page.set_inner_btn_group_as_primary(__('Create'));
			}
		}

		if (doc.docstatus==1) {
			this.show_stock_ledger();
			if (erpnext.is_perpetual_inventory_enabled(doc.company)) {
				this.show_general_ledger();
			}
			if (this.frm.has_perm("submit") && doc.status !== "Closed") {
				me.frm.add_custom_button(__("Close"), function() { me.close_delivery_note() },
					__("Status"))
			}
		}

		if(doc.docstatus==1 && !doc.is_return && doc.status!="Closed" && flt(doc.per_billed) < 100) {
			// show Make Invoice button only if Delivery Note is not created from Sales Invoice
			var from_sales_invoice = false;
			from_sales_invoice = me.frm.doc.items.some(function(item) {
				return item.against_sales_invoice ? true : false;
			});

			if(!from_sales_invoice) {
				this.frm.add_custom_button(__('Sales Invoice'), function() { me.make_sales_invoice_test() },
					__('Create'));
				// if(doc.discounted_grand_total != 0){
				// this.frm.add_custom_button(__('Sales Invoice'), function() {me.make_sales_invoice()}, 
				// 	__('Create'));
				// }
				// else{	
				// this.frm.add_custom_button(__('Sales Invoice Test'), function() { me.make_sales_invoice_test() },
				// 	__('Create'));
				// }
			}
		}

		if(doc.docstatus==1 && doc.status === "Closed" && this.frm.has_perm("submit")) {
			this.frm.add_custom_button(__('Reopen'), function() { me.reopen_delivery_note() },
				__("Status"))
		}
		erpnext.stock.delivery_note.set_print_hide(doc, dt, dn);

		if(doc.docstatus==1 && !doc.is_return && !doc.auto_repeat) {
			cur_frm.add_custom_button(__('Subscription'), function() {
				erpnext.utils.make_subscription(doc.doctype, doc.name)
			}, __('Create'))
		}
	}
	make_sales_return() {
		frappe.model.open_mapped_doc({
			method: "erpnext.stock.doctype.delivery_note.delivery_note.make_sales_return",
			frm: this.frm
		})
	}
    make_sales_invoice() {
		frappe.model.open_mapped_doc({
			method: "ceramic.ceramic.doc_events.delivery_note.create_invoice",
			frm: this.frm
		});
	}
	close_delivery_note(doc){
		this.update_status("Closed")
	}
	reopen_delivery_note() {
		this.update_status("Submitted")
	}
	update_status(status) {
		var me = this;
		frappe.ui.form.is_saving = true;
		frappe.call({
			method:"erpnext.stock.doctype.delivery_note.delivery_note.update_delivery_note_status",
			args: {docname: me.frm.doc.name, status: status},
			callback: function(r){
				if(!r.exc)
					me.frm.reload_doc();
			},
			always: function(){
				frappe.ui.form.is_saving = false;
			}
		})
	}
	// Finbyz Changes to override for Make Sales Invoice Test
	make_sales_invoice_test() {
		frappe.model.open_mapped_doc({
			method: "ceramic.ceramic.doc_events.delivery_note.create_invoice_test",
			frm: this.frm
		});
	}
};

extend_cscript(cur_frm.cscript, new erpnext.stock.DeliveryNoteController({frm: cur_frm}));

this.frm.cscript.onload = function (frm) {
	this.frm.set_query("batch_no", "items", function (doc, cdt, cdn) {
		let d = locals[cdt][cdn];
		if (!d.item_code) {
			frappe.msgprint(__("Please select Item Code"));
		}
		else if (!d.warehouse) {
			frappe.msgprint(__("Please select warehouse"));
		}
		else {
			return {
				query: "ceramic.query.get_batch_no",
				filters: {
					'item_code': d.item_code,
					'company': doc.company,
					'warehouse': d.warehouse
				}
			}
		}
	});
}
this.frm.cscript.onload = function (frm) {
	this.frm.set_query("item_code", "items", function (doc) {
		return {
			query: "erpnext.controllers.queries.item_query",
			filters: [

				['is_sales_item', '=', 1],
				
			]
		}
	});
	this.frm.set_query("warehouse", "items", function (doc, cdt, cdn) {
		let d = locals[cdt][cdn];
		return {
			query: "ceramic.query.get_warehouse",
			filters: {
				'batch_no': d.batch_no,
				'item_code': d.item_code
			}
		}
	});
	//NewV16: In Frappe v16, customer_query is in ceramic.controllers.queries
	// this.frm.set_query("customer", function (doc) {
	// 	return { query: "erpnext.controllers.queries.customer_query" }
	// });
	this.frm.set_query("customer", function (doc) {
		return { query: "ceramic.controllers.queries.customer_query" }
	});
}
// cur_frm.fields_dict.taxes_and_charges.get_query = function (doc) {
// 	return {
// 		filters: {
// 			"company": doc.company,
// 			"tax_paid": doc.tax_paid || 0,
// 			"tax_category":doc.tax_category
// 		}
// 	}
// };
cur_frm.fields_dict.customer.get_query = function (doc) {
	return {
		filters: {
			"disabled": 0
		}
	}
};
cur_frm.fields_dict.invoice_company.get_query = function (doc) {
	return {
		filters: {
			"authority": 'Authorized'
		}
	}
};
cur_frm.fields_dict.items.grid.get_field("item_series").get_query = function (doc) {
	return {
		filters: {
			"authority": "Authorized",
		}
	}
}
*/

frappe.ui.form.on('Delivery Note', {
	//NewV16: Setup field queries using standard frm.set_query in setup hook
	setup: function(frm) {
		frm.set_query("customer_address", function () {
			return {
				query: "frappe.contacts.doctype.address.address.address_query",
				filters: { link_doctype: "Customer", link_name: frm.doc.customer }
			};
		});
		frm.set_query("batch_no", "items", function (doc, cdt, cdn) {
			let d = locals[cdt][cdn];
			if (d && d.item_code && d.warehouse) {
				return {
					query: "ceramic.query.get_batch_no",
					filters: {
						'item_code': d.item_code,
						'company': doc.company,
						'warehouse': d.warehouse
					}
				};
			}
		});
		frm.set_query("item_code", "items", function (doc) {
			let filters = [['is_sales_item', '=', 1]];
			if (doc.authority == "Authorized") {
				filters.push(['item_series', 'not in', [null, '']]);
			} else if (doc.authority) {
				filters.push(['item_series', 'in', [null, '']]);
			}
			return {
				query: "erpnext.controllers.queries.item_query",
				filters: filters
			};
		});
		frm.set_query("warehouse", "items", function (doc, cdt, cdn) {
			let d = locals[cdt][cdn];
			if (d && d.batch_no) {
				return {
					query: "ceramic.query.get_warehouse",
					filters: {
						'batch_no': d.batch_no,
						'item_code': d.item_code
					}
				};
			}
		});
		//NewV16: In Frappe v16, customer_query is in ceramic.controllers.queries
		// frm.set_query("customer", function (doc) {
		// 	return {
		// 		query: "erpnext.controllers.queries.customer_query",
		// 		filters: { disabled: 0 }
		// 	};
		// });
		frm.set_query("customer", function (doc) {
			return {
				query: "ceramic.controllers.queries.customer_query",
				filters: { disabled: 0 }
			};
		});
		frm.set_query("invoice_company", function (doc) {
			return {
				filters: {
					authority: 'Authorized'
				}
			};
		});
		frm.set_query("item_series", "items", function (doc) {
			return {
				filters: {
					authority: 'Authorized'
				}
			};
		});
	},
	onload: function (frm) {
				frm.ignore_doctypes_on_cancel_all = ["Sales Invoice", "Purchase Invoice", "Serial and Batch Bundle"];
		if (frm.doc__islocal) {
			frappe.db.get_value("Company", frm.doc.company, 'alternate_company', function (r) {
				frm.set_value('invoice_company', r.alternate_company)
			})
		}
		frm.trigger('set_filter_queries')
	},
	refresh: function(frm) {
		if(frm.is_dirty()){
			frm.set_value("billing_date",frm.doc.posting_date);
		}
		frappe.db.get_value("Company",frm.doc.company,"alternate_company",function(r){
			frm.fields_dict["si_ref"].get_query = function(doc) {
					return {
						filters: {
							"primary_customer":frm.doc.customer,
							"company":r.alternate_company,
							"si_ref":'',
							"docstatus":1,
							"posting_date":frm.doc.billing_date
						}
					};
				}
		})
		if (frm.doc__islocal == 1) {
			frappe.db.get_value("Company", frm.doc.company, 'alternate_company', function (r) {
				frm.set_value('invoice_company', r.alternate_company)
			})
		}
		frm.trigger('add_get_items_button')
		// if (frm.doc.tax_category && frm.doc.docstatus ==0) {
		// 	frm.trigger('get_taxes')
		// }
		if (frm.doc.__islocal){
			frm.trigger('naming_series');
		}
		frm.set_df_property("company", "read_only", (!frm.doc.__islocal || frm.doc.amended_from) ? 1 : 0);
		frm.trigger('set_filter_queries')
	},
	before_save: function (frm) {
		if (!frm.doc.primary_customer) {
			frm.set_value('primary_customer', frm.doc.customer)
		}
		// if(frm.doc.si_ref){
		// 	frappe.db.get_value("Sales Invoice",frm.doc.si_ref,["tax_paid","tax_category"], function(r){
		// 		if (frm.doc.tax_paid != r.tax_paid){
		// 			frm.set_value('tax_paid',r.tax_paid)
		// 		}
		// 		if(frm.doc.tax_category != r.tax_category){
		// 			frm.set_value('tax_category',r.tax_category)
		// 		} 
		// 	})
		// }
		// NewV16: keep a template the user selected; fill one only when the field is empty
		if (!frm.doc.taxes_and_charges) {
			frm.trigger('get_taxes');
		}
	},

	before_submit: function(frm){
		if(!frm.doc.si_ref){
			return new Promise((resolve, reject) => {
				frappe.confirm(
					'Are you sure to Save this document without Sales Invoice?',
					function(){
						resolve();
					},
					function(){
						reject();
						window.close();
					}
				)
			})
		}
	},
	update_item_group_rate:function(frm){
		const c=frm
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
					fields: [{
						fieldtype: 'Data',
						fieldname: "docname",
						read_only: 1,
						hidden: 1,
					}, {
						fieldtype: 'Link',
						fieldname: "item_group",
						options: 'Item Group',
						read_only: 1,
						in_list_view: 1,
						reqd: 1,
						columns: 2,
						label: __('Item group'),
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
						fieldtype: 'Currency',
						fieldname: "sqf_rate",
						default: 0,
						// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
						in_list_view: 1,
						columns: 2,
						label: __('SQF Rate'),
						change:function(){
							let sqf_rate = this.get_value();
							if(sqf_rate){ 
								frappe.db.get_value("Item Group",this.grid_row.on_grid_fields_dict.item_group.get_value(),'sqf_calculation' ,(r) =>{
									if (r.sqf_calculation){
										this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate*r.sqf_calculation));
									}
									else{
										this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate*15.5));
									}
								})
							}
						}
					},
					{
						fieldtype: 'Currency',
						fieldname: "rate",
						default: 0,
						// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
						in_list_view: 1,
						columns: 2,
						label: __('Rate')
					},
					{
						fieldtype: 'Date',
						fieldname: "date",
						// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
						in_list_view: 1,
						columns: 2,
						label: __('Date')
					},
					
					
					]
				},
				{
					fieldtype: 'Link',
					fieldname: "payment_terms_si",
					options: "Payment Terms Template",
					in_list_view: 1,
					columns: 2,
					label: __('Payment Terms')
				},
				{
					fieldtype: 'Button',
					fieldname: "si_rate",
					in_list_view: 1,
					label: __('SI Rate'),
					click: function(){
						const trans_items = dialog.get_values()["trans_items"];

						frappe.call({
							method: 'ceramic.update_item.update_rate_from_si',
							args: {
								'parent_doctype': c.doc.doctype,
								'trans_items': trans_items,
								'parent_doctype_name': c.doc.name,
								'child_docname': child_docname,
								'items_table':c.doc.items,
								'customer': frm.doc.customer,
								
							},
							callback: function(r){
								const myDict = {}
								const dateDict = {}
								const sqfDict = {}
								for (const key in r.message.si_price_dict){
									if (r.message.si_price_dict.hasOwnProperty(key)){
										const value = r.message.si_price_dict[key];
										myDict.key = key;
										myDict.value = value;
									}
									for(var i = 0; i < trans_items.length; i++){
										if (trans_items[i].item_group == myDict.key){
											dialog.fields_dict.trans_items.df.data[i].rate = myDict.value;
											// dialog.fields_dict.trans_items.df.data[i].date = r.message.date;
											dialog.fields_dict.trans_items.grid.refresh();
			
										}
								if (r.message.tax_paid_from_si){
									dialog.set_value("tax_paid_from_si", r.message.tax_paid_from_si)
								}
								if (r.message.payment_terms_template){
									dialog.set_value("payment_terms_si", r.message.payment_terms_template)
								}
								}
							  }
							  	for(const key in r.message.si_date_dict){
									if(r.message.si_date_dict.hasOwnProperty(key)){
										const date_value = r.message.si_date_dict[key];
										dateDict.key = key;
										dateDict.value = date_value;
									}
									for(var i = 0; i < trans_items.length; i++){
										if(trans_items[i].item_group == dateDict.key){
											dialog.fields_dict.trans_items.df.data[i].date = dateDict.value;
											dialog.fields_dict.trans_items.grid.refresh();

										}
									}
								}
								for(const key in r.message.si_sqf_dict){
									if(r.message.si_sqf_dict.hasOwnProperty(key)){
										const sqf_rate = r.message.si_sqf_dict[key];
										sqfDict.key = key;
										sqfDict.value = sqf_rate;
									}
									for(var i = 0; i < trans_items.length; i++){
										if(trans_items[i].item_group == sqfDict.key){
											dialog.fields_dict.trans_items.df.data[i].sqf_rate = sqfDict.value;
											dialog.fields_dict.trans_items.grid.refresh();

										}
									}
								}
							
							}
						});
						refresh_field("items");

					}
				},
				{
					fieldtype: 'Check',
					fieldname: "tax_paid",
					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
					in_list_view: 1,
					// columns: 1,
					label: __('Tax Paid From Quotation')
				},
				{
					fieldtype: 'Check',
					fieldname: "tax_paid_from_si",
					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
					in_list_view: 1,
					// columns: 1,
					label: __('Tax Paid From Sales Invoice')
				},
				
			],
				primary_action: function () {
					const trans_items = this.get_values()["trans_items"];
					const tax_paid = dialog.get_value('tax_paid')
					const tax_paid_from_si = dialog.get_value('tax_paid_from_si')
					const payment_terms_template_si = dialog.get_value('payment_terms_si')
					frappe.call({
						method: 'ceramic.update_item.update_child_price_delivery_note',
						freeze: true,
						args: {
							'parent_doctype': c.doc.doctype,
							'trans_items': trans_items,
							'parent_doctype_name': c.doc.name,
							'child_docname': child_docname,
							'items_table':c.doc.items,
							'tax_paid': tax_paid,
							'tax_paid_from_si': tax_paid_from_si,
							'payment_terms_template_si': payment_terms_template_si
						},
						callback: function () {
							const tax_paid = dialog.get_value('tax_paid');
							const tax_paid_from_si = dialog.get_value('tax_paid_from_si')
							const payment_terms_template_si = dialog.get_value("payment_terms_si")
							frm.set_value('tax_paid', tax_paid_from_si)
							frm.set_value("tax_paid", tax_paid)
							frm.set_value("payment_terms_template", payment_terms_template_si)
							frm.reload_doc();
							// c.refresh();
						}
					});
				this.hide();
				refresh_field("items");
			},
			primary_action_label: __('Update'),
			secondary_action: function(){
				const trans_items = dialog.get_values()["trans_items"]
				
				frappe.call({
					method: "ceramic.update_item.update_child_rate",
					args: {
						'customer': frm.doc.customer,
						'trans_items': trans_items,
						'items_table':frm.doc.items,
						'parent_doctype': frm.doc.doctype,
						'parent_doctype_name': frm.doc.name,
						'child_docname': child_docname,
					},
					callback: function(r){
						const myDict = {}
						const dateDict = {}
						const sqfDict = {}
						for (const key in r.message.quo_price_dict){
							if (r.message.quo_price_dict.hasOwnProperty(key)){
								const value = r.message.quo_price_dict[key];
								myDict.key = key;
								myDict.value = value;
							}
							for(var i = 0; i < trans_items.length; i++){
								if (trans_items[i]. item_group == myDict.key){
									dialog.fields_dict.trans_items.df.data[i].rate = myDict.value;
									// dialog.fields_dict.trans_items.df.data[i].date = r.message.date
									dialog.fields_dict.trans_items.grid.refresh();

								}
							}
						if(r.message.tax_paid_from_qo){
							dialog.set_value("tax_paid", r.message.tax_paid_from_qo)
						}
						if(r.message.payment_terms_template_qo){
							dialog.set_value("payment_terms_si", r.message.payment_terms_template_qo)
						}
						for(const key in r.message.qo_date_dict){
							if(r.message.qo_date_dict.hasOwnProperty(key)){
								const date_value = r.message.qo_date_dict[key];
								dateDict.key = key;
								dateDict.value = date_value;
							}
							for(var i = 0; i < trans_items.length; i++){
								if(trans_items[i].item_group == dateDict.key){
									dialog.fields_dict.trans_items.df.data[i].date = dateDict.value;
									dialog.fields_dict.trans_items.grid.refresh();

								}
							}
						}
						for(const key in r.message.qo_sqf_dict){
							if(r.message.qo_sqf_dict.hasOwnProperty(key)){
								const sqf_rate = r.message.qo_sqf_dict[key];
								sqfDict.key = key;
								sqfDict.value = sqf_rate;
							}
							for(var i = 0; i < trans_items.length; i++){
								if(trans_items[i].item_group == sqfDict.key){
									dialog.fields_dict.trans_items.df.data[i].sqf_rate = sqfDict.value;
									dialog.fields_dict.trans_items.grid.refresh();

								}
							}
						}
						
						
					 }
						refresh_field("trans_items");
					}
				})
			},
			secondary_action_label: __('Quotation Rate'),
		});
						
		const item_group=[];
		c.doc.items.forEach(d => {
			if( !item_group.includes(d.item_group)){
				
				dialog.fields_dict.trans_items.df.data.push({
					"docname": d.name,
					"name": d.name,
					"item_group": d.item_group,
					"rate": d.rate,
					"discount_rate": d.discounted_rate,
					'sqf_rate':d.sqf_rate
				});
				data = dialog.fields_dict.trans_items.df.data;
				dialog.fields_dict.trans_items.grid.refresh();
				item_group.push(d.item_group)
			}
		})
		dialog.show();
					
	},
	customer: function (frm) {
		if (frm.doc.customer){
			frappe.db.get_value("Customer", frm.doc.customer, 'primary_customer').then(function(r){
				frm.set_value("primary_customer", r.message.primary_customer)
			});
		}
	},
	posting_date:function(frm){
		frm.set_value("billing_date",frm.doc.posting_date);
	},
	naming_series: function(frm) {
		if (frm.doc.company && !frm.doc.amended_from && frm.doc.__islocal){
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
	company: function(frm) {
		if (frm.doc.__islocal){
			frm.trigger('naming_series');
		}
		
	},
	add_get_items_button: (frm) => {
		let get_query_filters = {
			docstatus: 1,
			customer: frm.doc.customer,
			company: frm.doc.company,
		};
	},
	calculate_total: function (frm) {
		let total_qty = 0.0
		let total_net_weight = 0.0

		frm.doc.items.forEach(function (d) {
			total_qty += flt(d.qty);
			//d.wastage_qty = flt(d.picked_qty - d.qty)
		});

		frm.set_value("total_qty", total_qty);
		frm.set_value("total_net_weight", total_net_weight);
		frm.set_value("material_weight", flt(frm.doc.final_weight - frm.doc.initial_weight));
	},
	final_weight: function (frm) {
		if (frm.doc.initial_weight) {	
			frm.set_value("material_weight", flt(frm.doc.final_weight - frm.doc.initial_weight));
		}
	},
	initial_weight: function (frm) {
		if (frm.doc.final_weight) {
			frm.set_value("material_weight", flt(frm.doc.final_weight - frm.doc.initial_weight));
		}
	},
	tax_category: function (frm) {
		frm.trigger('get_taxes')
	},
	tax_paid: function (frm) {
		if (frm.doc.tax_category) {
			frm.trigger('get_taxes')
		}
	},
	validate:function(frm){
		frm.doc.items.forEach(function(doc){
			if (doc.uom != doc.stock_uom){
				if (doc.stock_qty && doc.qty){
				frappe.model.set_value(doc.doctype,doc.name,"conversion_factor",doc.stock_qty/doc.qty)
				}
			}
			if(!doc.rate){
				doc.rate = 1
			}
		});
	},
	get_taxes: function (frm) {
		if(frm.doc.tax_category){
			frappe.call({
				method: "ceramic.ceramic.doc_events.sales_order.get_tax_template",
				args: {
					'tax_paid': frm.doc.tax_paid,
					'tax_category': frm.doc.tax_category,
					'company': frm.doc.company
				},
				callback: function (r) {		
					if (r.message) {
						if(r.message != frm.doc.taxes_and_charges){
							frm.set_value('taxes_and_charges', r.message)
						}
					}
					else {
						frm.set_value('taxes_and_charges', null)
						frm.set_value('taxes', [])
					}
					frm.refresh_field("taxes");
				}
			})
		}
	},
	customer: function (frm) {
		// frappe.db.get_value("Customer", frm.doc.customer, 'sales_head').then(function(r) {
        //         frm.set_value("sales_head", r.message.sales_head)
		// 		// console.log(r.message.sales_head)
        //     })
		// 	frappe.db.get_value("Customer", frm.doc.customer, 'dispatch_person').then(function(r) {
        //         frm.set_value("dispatch_person", r.message.dispatch_person)
		// 		// console.log(r.message.dispatch_person)
        //     })
		// 	frappe.db.get_value("Customer", frm.doc.customer, 'sales_representative').then(function(r) {
        //         frm.set_value("regional_sales_manager", r.message.sales_representative)
		// 		// console.log(r.message.sales_representative)
        //     })
		frm.clear_table("sales_team");
		if (frm.doc.customer) {
			frm.set_value("primary_customer", '')
			frappe.db.get_value("Customer", frm.doc.customer, 'primary_customer').then(function (r) {
				frm.set_value("primary_customer", r.message.primary_customer)
			})
			// if (!frm.doc.primary_customer) {
			// 	setTimeout(function () {
			// 		frm.doc.sales_team = []
			// 		frappe.model.with_doc("Customer", frm.doc.customer, function () {
			// 			var cus_doc = frappe.model.get_doc("Customer", frm.doc.customer)
			// 			$.each(cus_doc.sales_team, function (index, row) {
			// 				if (row.company == frm.doc.company) {
			// 				frm.set_value('sales_head',row.sales_person)
			// 				frm.set_value('regional_sales_manager',row.regional_sales_manager)
			// 				frm.set_value('dispatch_person',row.sales_manager)
			// 					let st = frm.add_child("sales_team");
			// 					st.sales_person = row.sales_person
			// 					st.contact_no = row.contact_no
			// 					st.allocated_percentage = row.allocated_percentage
			// 					st.allocated_amount = row.allocated_amount
			// 					st.commission_rate = row.commission_rate
			// 					st.incentives = row.incentives
			// 					st.company = row.company
			// 					st.regional_sales_manager = row.regional_sales_manager
			// 					st.sales_manager = row.sales_manager
			// 				}
			// 			})

			// 			frm.refresh_field("sales_team");
			// 		});
			// 	}, 1000);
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
		// 					frm.set_value('regional_sales_manager',row.regional_sales_manager)
		// 					frm.set_value('dispatch_person',row.sales_manager)
		// 					let st = frm.add_child("sales_team");
		// 					st.sales_person = row.sales_person
		// 					st.contact_no = row.contact_no
		// 					st.allocated_percentage = row.allocated_percentage
		// 					st.allocated_amount = row.allocated_amount
		// 					st.commission_rate = row.commission_rate
		// 					st.incentives = row.incentives
		// 					st.company = row.company
		// 					st.regional_sales_manager = row.regional_sales_manager
		// 					st.sales_manager = row.sales_manager
		// 				}
		// 			})

		// 			frm.refresh_field("sales_team");
		// 		});
		// 	}, 2000);
		// }
	},
    set_filter_queries(frm){
		frm.set_query("taxes_and_charges", function(doc) {
			return {
				filters: [
					['Sales Taxes and Charges Template', 'company', '=', doc.company],
					['Sales Taxes and Charges Template', 'tax_paid', '=', doc.tax_paid || 0],
					['Sales Taxes and Charges Template', 'tax_category', '=', doc.tax_category]
				]
			};
		});
	}
});
frappe.ui.form.on("Delivery Note Item", {
	qty: (frm, cdt, cdn) => {
		let d = locals[cdt][cdn];
		frm.events.calculate_total(frm)
		if (d.uom != d.stock_uom){
			if (d.stock_qty && d.qty){
				frappe.model.set_value(cdt,cdn,"conversion_factor",d.stock_qty/d.qty)
				frm.refresh();
				}
		}
	},
	sqf_rate: (frm, cdt, cdn) => {
		let d = locals[cdt][cdn];
		if(d.sqf_rate){
			frappe.db.get_value(
				"Item Group",d.item_group,'sqf_calculation',function(r){
					if (r.sqf_calculation){
						frappe.model.set_value(cdt, cdn, 'rate', flt(d.sqf_rate * r.sqf_calculation));
					}
					else{
						frappe.model.set_value(cdt, cdn, 'rate', flt(d.sqf_rate * 15.5));
					}
				}
			)
		}
	},
	stock_qty:function(frm,cdt,cdn){
        var doc=locals[cdt][cdn]
		if (doc.uom != doc.stock_uom){
        if (doc.stock_qty && doc.qty){
        frappe.model.set_value(cdt,cdn,"conversion_factor",doc.stock_qty/doc.qty)
		frm.refresh();
        }
    }
},
uom:function(frm,cdt,cdn){
	var doc=locals[cdt][cdn]
	if (doc.uom != doc.stock_uom){
	if (doc.stock_qty && doc.qty){
	frappe.model.set_value(cdt,cdn,"conversion_factor",doc.stock_qty/doc.qty)
	}
}
}
	// real_qty: function (frm, cdt, cdn) {
	// 	frm.events.calculate_total(frm)
	// },
	// qty: function (frm, cdt, cdn) {
	// 	let d = locals[cdt][cdn];
	// 	if (!d.against_sales_invoice && !d.against_pick_list){
	// 		frappe.call({
	// 			method: "ceramic.ceramic.doc_events.delivery_note.get_rate_discounted_rate",
	// 			args: {
	// 				"item_code": d.item_code,
	// 				"customer": frm.doc.customer,
	// 				"company": frm.doc.company,
	// 				"so_number": frm.doc.name || null
	// 			},
	// 			callback: function (r) {
	// 				if (r.message) {
	// 					if (!d.rate){
	// 						frappe.model.set_value(cdt, cdn, 'rate', r.message.rate);
	// 					}
	// 					if (!d.discounted_rate){
	// 						frappe.model.set_value(cdt, cdn, 'discounted_rate', r.message.discounted_rate);
	// 					}
	// 				}
	// 			}
	// 		});
	// 	}
	// },
});


// Sales Team: one row for the Delivery Note company, same rule as Sales Invoice
// (see fetch_sales_team in sales_invoice.js and before_validate in delivery_note.py).
frappe.ui.form.on("Delivery Note", {
  customer(frm) {
    fetch_dn_sales_team(frm);
  },

  primary_customer(frm) {
    fetch_dn_sales_team(frm);
  },

  company(frm) {
    fetch_dn_sales_team(frm);
  }
});

function fetch_dn_sales_team(frm) {
  if (frm.doc.docstatus !== 0 || !frm.doc.customer || !frm.doc.company) return;

  // Made from a Sales Order: keep the order's people, only rebuild the table.
  if (frm.doc.sales_head && (frm.doc.items || []).some((d) => d.against_sales_order)) {
    set_dn_sales_team_from_header(frm);
    return;
  }

  frappe.call({
    method: "ceramic.ceramic.doc_events.sales_invoice.get_sales_persons_for_invoice",
    args: {
      customer: frm.doc.customer,
      company: frm.doc.company,
      primary_customer: frm.doc.primary_customer || null
    },
    callback(r) {
      // Wait until ERPNext's get_party_details reply is applied.
      const apply = () => {
        if (frm.updating_party_details) {
          setTimeout(() => frappe.after_ajax(apply), 100);
          return;
        }
        // No matching company row: clear, same as before_validate.
        const v = r.message || {};
        frm.doc.sales_head = v.sales_head || "";
        frm.doc.regional_sales_manager = v.regional_sales_manager || "";
        frm.doc.dispatch_person = v.dispatch_person || "";
        frm.refresh_field("sales_head");
        frm.refresh_field("regional_sales_manager");
        frm.refresh_field("dispatch_person");
        set_dn_sales_team_from_header(frm);
      };
      frappe.after_ajax(apply);
    }
  });
}

// Same layout as set_sales_team_from_header in sales_invoice.py.
function set_dn_sales_team_from_header(frm) {
  frm.clear_table("sales_team");
  if (frm.doc.sales_head) {
    let row = frm.add_child("sales_team");
    row.sales_person = frm.doc.sales_head;
    row.allocated_percentage = 100;
    row.regional_sales_manager = frm.doc.regional_sales_manager;
    row.sales_manager = frm.doc.dispatch_person;
    row.company = frm.doc.company;
  }
  frm.refresh_field("sales_team");
}
