erpnext.accounts.SalesInvoiceController = class SalesInvoiceController extends erpnext.selling.SellingController {
    refresh(doc, dt, dn) {
        const me = this;
        // FinByz Changes Start
        // this._super();
        // FinByz Changes End
        if (cur_frm.msgbox && cur_frm.msgbox.$wrapper.is(":visible")) {
            // hide new msgbox
            cur_frm.msgbox.hide();
        }

        this.frm.toggle_reqd("due_date", !this.frm.doc.is_return);

        if (this.frm.doc.is_return) {
            this.frm.return_print_format = "Sales Invoice Return";
        }

        this.show_general_ledger();

        if (doc.update_stock) this.show_stock_ledger();

        if (doc.docstatus == 1 && doc.outstanding_amount != 0 &&
            !(cint(doc.is_return) && doc.return_against)) {
            cur_frm.add_custom_button(__('Payment'),
                this.make_payment_entry, __('Create'));
            cur_frm.page.set_inner_btn_group_as_primary(__('Create'));
        }

        if (doc.docstatus == 1 && !doc.is_return) {

            var is_delivered_by_supplier = false;

            is_delivered_by_supplier = cur_frm.doc.items.some(function (item) {
                return item.is_delivered_by_supplier ? true : false;
            })

            if (doc.outstanding_amount >= 0 || Math.abs(flt(doc.outstanding_amount)) < flt(doc.grand_total)) {
                cur_frm.add_custom_button(__('Return / Credit Note'),
                    this.make_sales_return, __('Create'));
                cur_frm.page.set_inner_btn_group_as_primary(__('Create'));
            }

            if (cint(doc.update_stock) != 1) {
                // show Make Delivery Note button only if Sales Invoice is not created from Delivery Note
                var from_delivery_note = false;
                from_delivery_note = cur_frm.doc.items
                    .some(function (item) {
                        return item.delivery_note ? true : false;
                    });

                if (!from_delivery_note && !is_delivered_by_supplier) {
                    cur_frm.add_custom_button(__('Delivery'),
                        cur_frm.cscript['Make Delivery Note'], __('Create'));
                }
            }

            if (doc.outstanding_amount > 0) {
                cur_frm.add_custom_button(__('Payment Request'), function () {
                    me.make_payment_request();
                }, __('Create'));

                // FinByz Changes Start
                // cur_frm.add_custom_button(__('Invoice Discounting'), function() {
                // 	cur_frm.events.create_invoice_discounting(cur_frm);
                // }, __('Create'));
                // FinByz Change End
            }

            // FinByz Changes Start
            // if (doc.docstatus === 1) {
            // 	cur_frm.add_custom_button(__('Maintenance Schedule'), function () {
            // 		cur_frm.cscript.make_maintenance_schedule();
            // 	}, __('Create'));
            // }
            // FinByz Changes End

            if (!doc.auto_repeat) {
                cur_frm.add_custom_button(__('Subscription'), function () {
                    erpnext.utils.make_subscription(doc.doctype, doc.name)
                }, __('Create'))
            }
        }

        // Show buttons only when pos view is active
        if (cint(doc.docstatus == 0) && cur_frm.page.current_view_name !== "pos" && !doc.is_return) {
            this.frm.cscript.sales_order_btn();
            this.frm.cscript.delivery_note_btn();
            this.frm.cscript.quotation_btn();
        }

        this.set_default_print_format();
        if (doc.docstatus == 1 && !doc.inter_company_invoice_reference) {
            frappe.model.with_doc("Customer", me.frm.doc.customer, function () {
                var customer = frappe.model.get_doc("Customer", me.frm.doc.customer);
                var internal = customer.is_internal_customer;
                var disabled = customer.disabled;
                if (internal == 1 && disabled == 0) {
                    me.frm.add_custom_button("Inter Company Invoice", function () {
                        me.make_inter_company_invoice();
                    }, __('Create'));
                }
            });
        }
    }
};

$.extend(cur_frm.cscript, new erpnext.accounts.SalesInvoiceController({ frm: cur_frm }));
this.frm.cscript.onload = function (frm) {
    this.frm.set_query("item_code", "items", function (doc) {
        return {
            query: "erpnext.controllers.queries.item_query",
            filters: [

                ['is_sales_item', '=', 1]
                // ['authority', 'in', ['', doc.authority]]
            ]
        }
    });
    this.frm.set_query("customer", function (doc) {
        return { query: "erpnext.controllers.queries.customer_query" }
    });
}
// cur_frm.set_query("shipping_address_name", function() {
//     return {
//         query: "frappe.contacts.doctype.address.address.address_query",
//         filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer }
//     };
// });

cur_frm.set_query("customer_address", function () {
    return {
        query: "frappe.contacts.doctype.address.address.address_query",
        filters: { link_doctype: "Customer", link_name: cur_frm.doc.customer }
    };
});
cur_frm.fields_dict.items.grid.get_field("warehouse").get_query = function (doc) {
    return {
        filters: {
            "company": doc.company,
        }
    }
};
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
cur_frm.fields_dict.set_warehouse.get_query = function (doc) {
    return {
        filters: {
            "company": doc.company
        }
    }
};
frappe.ui.form.on('Sales Invoice', {
    // update_item_rate:function(frm){
    // 	const c=frm
    // 	// frm.add_custom_button(__('Update Item group Price'), function (frm,opts) {
    // 	const cannot_add_row = true;
    // 	const child_docname = "items";
    // 	var data = [];
    // 	let me = this;
    // 	const dialog = new frappe.ui.Dialog({
    // 		title: __("Update price"),
    // 		fields: [
    // 			{
    // 				fieldname: "trans_items",
    // 				fieldtype: "Table",
    // 				label: "Items",
    // 				cannot_add_rows: cannot_add_row,
    // 				in_place_edit: true,
    // 				reqd: 1,
    // 				data: data,
    // 				get_data: () => {
    // 					return data;
    // 				},
    // 				fields: [{
    // 					fieldtype: 'Data',
    // 					fieldname: "docname",
    // 					read_only: 1,
    // 					hidden: 1,
    // 				}, {
    // 					fieldtype: 'Link',
    // 					fieldname: "item_code",
    // 					options: 'Item',
    // 					read_only: 1,
    // 					in_list_view: 1,
    // 					reqd: 1,
    // 					columns: 2,
    // 					label: __('Item code'),
    // 					// before_change:function(){
    // 					// 	var val=this.get_value();
    // 					// 	frappe.msgprint(val)
    // 					// },
    // 					// change:function(){
    // 					// 	var val=this.get_value();
    // 					// 	frappe.msgprint(val)
    // 					// 	frappe.throw("You cannot change item group")
    // 					// 	frm.refresh();
    // 					// }
    // 				},
    // 				{
    // 					fieldtype: 'Currency',
    // 					fieldname: "sqf_rate",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns: 1,
    // 					label: __('SQF Rate'),
    // 					change:function(){
    // 						let sqf_rate = this.get_value();
    // 						if(sqf_rate){ 
    // 							frappe.db.get_value("Item Group",this.grid_row.on_grid_fields_dict.item_group.get_value(),'sqf_calculation' ,(r) =>{
    // 								if (r.sqf_calculation){
    // 									this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate*r.sqf_calculation));
    // 								}
    // 								else{
    // 									this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate*15.5));
    // 								}
    // 							})
    // 						}
    // 					}
    // 				},
    // 				{
    // 					fieldtype: 'Currency',
    // 					fieldname: "rate",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns: 1,
    // 					label: __('Rate')
    // 				},
    //                 {
    // 					fieldtype: 'float',
    // 					fieldname: "basic_disc",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns:1,
    // 					label: __('Basic Disc')
    // 				},
    //                 {
    // 					fieldtype: 'float',
    // 					fieldname: "cmd_discount",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns:1,
    // 					label: __('CMD Discount')
    // 				},
    //                 {
    // 					fieldtype: 'float',
    // 					fieldname: "additional_disc",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns:1,
    // 					label: __('Additional Disc')
    // 				},
    //                 {
    // 					fieldtype: 'float',
    // 					fieldname: "discount_percentage",
    // 					default: 0,
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns:1,
    // 					label: __('Discount Percentage')
    // 				},
    // 				{
    // 					fieldtype: 'Date',
    // 					fieldname: "date",
    // 					// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 					in_list_view: 1,
    // 					columns: 2,
    // 					label: __('Date')
    // 				},


    // 				]
    // 			},
    // 			{
    // 				fieldtype: 'Link',
    // 				fieldname: "payment_terms_si",
    // 				options: "Payment Terms Template",
    // 				in_list_view: 1,
    // 				columns: 2,
    // 				label: __('Payment Terms')
    // 			},
    // 			{
    // 				fieldtype: 'Button',
    // 				fieldname: "si_rate",
    // 				in_list_view: 1,
    // 				label: __('SI Rate'),
    // 				click: function(){
    // 					const trans_items = dialog.get_values()["trans_items"];

    // 					frappe.call({
    // 						method: 'ceramic.update_item.update_rate_from_si_item',
    // 						args: {
    // 							'parent_doctype': c.doc.doctype,
    // 							'trans_items': trans_items,
    // 							'parent_doctype_name': c.doc.name,
    // 							'child_docname': child_docname,
    // 							'items_table':c.doc.items,
    // 							'customer': frm.doc.customer,

    // 						},
    // 						callback: function(r){
    // 							const myDict = {}
    // 							const dateDict = {}
    // 							const sqfDict = {}
    // 							for (const key in r.message.si_price_dict){
    // 								if (r.message.si_price_dict.hasOwnProperty(key)){
    // 									const value = r.message.si_price_dict[key];
    // 									myDict.key = key;
    // 									myDict.value = value;
    // 								}
    // 								for(var i = 0; i < trans_items.length; i++){
    // 									if (trans_items[i].item_code == myDict.key){
    // 										dialog.fields_dict.trans_items.df.data[i].rate = myDict.value;
    // 										// dialog.fields_dict.trans_items.df.data[i].date = r.message.date;
    // 										dialog.fields_dict.trans_items.grid.refresh();

    // 									}
    // 							if (r.message.tax_paid_from_si){
    // 								dialog.set_value("tax_paid_from_si", r.message.tax_paid_from_si)
    // 							}
    // 							if (r.message.payment_terms_template){
    // 								dialog.set_value("payment_terms_si", r.message.payment_terms_template)
    // 							}
    // 							}
    // 						  }
    // 						  	for(const key in r.message.si_date_dict){
    // 								if(r.message.si_date_dict.hasOwnProperty(key)){
    // 									const date_value = r.message.si_date_dict[key];
    // 									dateDict.key = key;
    // 									dateDict.value = date_value;
    // 								}
    // 								for(var i = 0; i < trans_items.length; i++){
    // 									if(trans_items[i].item_code == dateDict.key){
    // 										dialog.fields_dict.trans_items.df.data[i].date = dateDict.value;
    // 										dialog.fields_dict.trans_items.grid.refresh();

    // 									}
    // 								}
    // 							}
    // 							for(const key in r.message.si_sqf_dict){
    // 								if(r.message.si_sqf_dict.hasOwnProperty(key)){
    // 									const sqf_rate = r.message.si_sqf_dict[key];
    // 									sqfDict.key = key;
    // 									sqfDict.value = sqf_rate;
    // 								}
    // 								for(var i = 0; i < trans_items.length; i++){
    // 									if(trans_items[i].item_code == sqfDict.key){
    // 										dialog.fields_dict.trans_items.df.data[i].sqf_rate = sqfDict.value;
    // 										dialog.fields_dict.trans_items.grid.refresh();

    // 									}
    // 								}
    // 							}

    // 						}
    // 					});
    // 					refresh_field("items");

    // 				}
    // 			},
    // 			{
    // 				fieldtype: 'Check',
    // 				fieldname: "tax_paid",
    // 				// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 				in_list_view: 1,
    // 				// columns: 1,
    // 				label: __('Tax Paid From Quotation')
    // 			},
    // 			{
    // 				fieldtype: 'Check',
    // 				fieldname: "tax_paid_from_si",
    // 				// read_only: 1, # Removed 31-01-2023 As per Talk with Deep Patel
    // 				in_list_view: 1,
    // 				// columns: 1,
    // 				label: __('Tax Paid From Sales Invoice')
    // 			},

    // 		],
    // 		primary_action: function () {
    // 				const trans_items = this.get_values()["trans_items"];
    // 				const tax_paid = dialog.get_value('tax_paid')
    // 				const tax_paid_from_si = dialog.get_value('tax_paid_from_si')
    // 				const payment_terms_template_si = dialog.get_value('payment_terms_si')
    // 				frappe.call({
    // 					method: 'ceramic.update_item.update_child_price_sales_invoice_item',
    // 					freeze: true,
    // 					args: {
    // 						'parent_doctype': c.doc.doctype,
    // 						'trans_items': trans_items,
    // 						'parent_doctype_name': c.doc.name,
    // 						'child_docname': child_docname,
    // 						'items_table':c.doc.items,
    // 						'tax_paid': tax_paid,
    // 						'tax_paid_from_si': tax_paid_from_si,
    // 						'payment_terms_template_si': payment_terms_template_si
    // 					},
    // 					callback: function () {
    // 						const tax = dialog.get_value('tax_paid');
    // 						const tax_paid_from_si = dialog.get_value('tax_paid_from_si')
    // 						var payment_terms_template_si = dialog.get_value("payment_terms_si")
    // 						frm.set_value('tax_paid', tax_paid_from_si)
    // 						frm.set_value("tax_paid", tax)
    //                         if(payment_terms_template_si){
    // 						    frm.set_value("payment_terms_template", payment_terms_template_si)
    //                         }
    //                             frm.reload_doc();
    // 						// c.refresh();
    // 					}
    // 				});
    // 			this.hide();
    // 				refresh_field("items");
    // 		},
    // 		primary_action_label: __('Update'),
    // 		secondary_action: function(){
    // 			const trans_items = dialog.get_values()["trans_items"]

    // 			frappe.call({
    // 				method: "ceramic.update_item.update_child_rate",
    // 				args: {
    // 					'customer': frm.doc.customer,
    // 					'trans_items': trans_items,
    // 					'items_table':frm.doc.items,
    // 					'parent_doctype': frm.doc.doctype,
    // 					'parent_doctype_name': frm.doc.name,
    // 					'child_docname': child_docname,
    // 				},
    // 				callback: function(r){
    // 					const myDict = {}
    // 					const dateDict = {}
    // 					const sqfDict = {}
    // 					for (const key in r.message.quo_price_dict){
    // 						if (r.message.quo_price_dict.hasOwnProperty(key)){
    // 							const value = r.message.quo_price_dict[key];
    // 							myDict.key = key;
    // 							myDict.value = value;
    // 						}
    // 						for(var i = 0; i < trans_items.length; i++){
    // 							if (trans_items[i]. item_group == myDict.key){
    // 								dialog.fields_dict.trans_items.df.data[i].rate = myDict.value;
    // 								// dialog.fields_dict.trans_items.df.data[i].date = r.message.date
    // 								dialog.fields_dict.trans_items.grid.refresh();

    // 							}
    // 						}
    // 					if(r.message.tax_paid_from_qo){
    // 						dialog.set_value("tax_paid", r.message.tax_paid_from_qo)
    // 					}
    // 					if(r.message.payment_terms_template_qo){
    // 						dialog.set_value("payment_terms_si", r.message.payment_terms_template_qo)
    // 					}
    // 					for(const key in r.message.qo_date_dict){
    // 						if(r.message.qo_date_dict.hasOwnProperty(key)){
    // 							const date_value = r.message.qo_date_dict[key];
    // 							dateDict.key = key;
    // 							dateDict.value = date_value;
    // 						}
    // 						for(var i = 0; i < trans_items.length; i++){
    // 							if(trans_items[i].item_group == dateDict.key){
    // 								dialog.fields_dict.trans_items.df.data[i].date = dateDict.value;
    // 								dialog.fields_dict.trans_items.grid.refresh();

    // 							}
    // 						}
    // 					}
    // 					for(const key in r.message.qo_sqf_dict){
    // 						if(r.message.qo_sqf_dict.hasOwnProperty(key)){
    // 							const sqf_rate = r.message.qo_sqf_dict[key];
    // 							sqfDict.key = key;
    // 							sqfDict.value = sqf_rate;
    // 						}
    // 						for(var i = 0; i < trans_items.length; i++){
    // 							if(trans_items[i].item_group == sqfDict.key){
    // 								dialog.fields_dict.trans_items.df.data[i].sqf_rate = sqfDict.value;
    // 								dialog.fields_dict.trans_items.grid.refresh();

    // 							}
    // 						}
    // 					}


    // 				 }
    // 					refresh_field("trans_items");
    // 				}
    // 			})
    // 		},
    // 		secondary_action_label: __('Quotation Rate'),
    // 	});
    //     // Increase the size of the dialog
    //     dialog.$wrapper.find('.modal-dialog').css({
    //         'width': '80%',
    //         'max-width': '1000px'
    //     });

    //     // Increase the size of the table inside the dialog
    //     dialog.$wrapper.find('.form-layout').css({
    //         'max-height': '70vh',
    //         'overflow-y': 'auto'
    //     });					
    // 	const item_code=[];
    // 	c.doc.items.forEach(d => {
    // 		if( !item_code.includes(d.item_code)){

    // 			dialog.fields_dict.trans_items.df.data.push({
    // 				"docname": d.name,
    // 				"name": d.name,
    // 				"item_code": d.item_code,
    // 				"rate": d.rate,
    // 				"discount_rate": d.discounted_rate,
    // 				'sqf_rate':d.sqf_rate
    // 			});
    // 			data = dialog.fields_dict.trans_items.df.data;
    // 			dialog.fields_dict.trans_items.grid.refresh();
    // 			item_code.push(d.item_code)
    // 		}
    // 	})
    // 	dialog.show();

    // },
    update_item_rate: function (frm) {
        const c = frm;
        const cannot_add_row = true;
        const child_docname = "items";
        var data = [];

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
                            fieldtype: 'Date',
                            fieldname: "date",
                            in_list_view: 1,
                            columns: 1,
                            label: __('Date')
                        },
                        {
                            fieldtype: 'Data',
                            fieldname: "docname",
                            read_only: 1,
                            hidden: 1,
                        },
                        {
                            fieldtype: 'Link',
                            fieldname: "item_code",
                            options: 'Item',
                            read_only: 1,
                            in_list_view: 1,
                            reqd: 1,
                            columns: 2,
                            label: __('Item code')
                        },
                        {
                            fieldtype: 'Link',
                            fieldname: "item_group",
                            options: 'Item Group',
                            read_only: 1,
                            hidden: 1,
                            label: __('Item Group')
                        },
                        {
                            fieldtype: 'Currency',
                            fieldname: "sqf_rate",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('SQF Rate'),
                            change: function () {
                                let sqf_rate = this.get_value();
                                if (sqf_rate) {
                                    frappe.db.get_value("Item Group", this.grid_row.on_grid_fields_dict.item_group.get_value(), 'sqf_calculation', (r) => {
                                        if (r.sqf_calculation) {
                                            this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate * r.sqf_calculation));
                                        } else {
                                            this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate * 15.5));
                                        }
                                    })
                                }
                            }
                        },
                        {
                            fieldtype: 'Currency',
                            fieldname: "rate",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('Rate')
                        },
                        {
                            fieldtype: 'Float',
                            fieldname: "basic_disc",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('Basic Disc')
                        },
                        {
                            fieldtype: 'Float',
                            fieldname: "cmd_discount",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('CMD Discount')
                        },
                        {
                            fieldtype: 'Float',
                            fieldname: "additional_disc",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('Additional Disc')
                        },
                        {
                            fieldtype: 'Float',
                            fieldname: "discount_percentage",
                            default: 0,
                            // in_list_view: 1,
                            columns: 0,
                            label: __('Discount Percentage')
                        },

                        {
                            fieldtype: 'Currency',
                            fieldname: "price_list_rate",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('Price List Rate')
                        },
                        {
                            fieldtype: 'Currency',
                            fieldname: "sqf_price_list_rate",
                            default: 0,
                            in_list_view: 1,
                            columns: 1,
                            label: __('SQF Price List Rate')
                        }

                    ]
                },
                // sqf_price_list_rate  price_list_rate
                {
                    fieldtype: 'Link',
                    fieldname: "payment_terms_si",
                    options: "Payment Terms Template",
                    in_list_view: 1,
                    columns: 2,
                    label: __('Payment Terms')
                },
                {
                    fieldtype: 'Link',
                    fieldname: "selling_price_list_si",
                    options: "Price List",
                    in_list_view: 1,
                    columns: 2,
                    label: __('Price List')
                },
                {
                    fieldtype: 'Button',
                    fieldname: "si_rate",
                    in_list_view: 1,
                    label: __('SI Rate'),
                    click: function () {
                        const trans_items = dialog.get_values()["trans_items"];
                        frappe.call({
                            method: 'ceramic.update_item.update_rate_from_si_item',
                            args: {
                                'parent_doctype': c.doc.doctype,
                                'trans_items': trans_items,
                                'parent_doctype_name': c.doc.name,
                                'child_docname': child_docname,
                                'items_table': c.doc.items,
                                'customer': frm.doc.customer,
                                'company': frm.doc.company
                            },
                            callback: function (r) {
                                for (const [key, value] of Object.entries(r.message.si_price_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].rate = value;
                                        }
                                    }
                                }
                                for (const [key, value] of Object.entries(r.message.si_date_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].date = value;
                                        }
                                    }
                                }
                                for (const [key, value] of Object.entries(r.message.si_sqf_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].sqf_rate = value;
                                        }
                                    }
                                }
                                // 🔹 Basic Disc
                                for (const [key, value] of Object.entries(r.message.si_basic_disc_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].basic_disc = value;
                                        }
                                    }
                                }
                                // 🔹 CMD Discount
                                for (const [key, value] of Object.entries(r.message.si_cmd_disc_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].cmd_discount = value;
                                        }
                                    }
                                }
                                // 🔹 Additional Disc
                                for (const [key, value] of Object.entries(r.message.si_add_disc_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].additional_disc = value;
                                        }
                                    }
                                }
                                // 🔹 Discount Percentage
                                for (const [key, value] of Object.entries(r.message.si_disc_dict || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].discount_percentage = value;
                                        }
                                    }
                                }
                                // sqf_price_list_rate
                                for (const [key, value] of Object.entries(r.message.si_sqf_price_list_rate || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].sqf_price_list_rate = value;
                                        }
                                    }
                                }
                                // price_list_rate
                                for (const [key, value] of Object.entries(r.message.si_price_list_rate || {})) {
                                    for (let i = 0; i < trans_items.length; i++) {
                                        if (trans_items[i].item_code == key) {
                                            dialog.fields_dict.trans_items.df.data[i].price_list_rate = value;
                                        }
                                    }
                                }
                                if (r.message.tax_paid_from_si) {
                                    dialog.set_value("tax_paid_from_si", r.message.tax_paid_from_si);
                                }
                                if (r.message.payment_terms_template) {
                                    dialog.set_value("payment_terms_si", r.message.payment_terms_template);
                                }
                                if (r.message.selling_price_list) {
                                    dialog.set_value("selling_price_list_si", r.message.selling_price_list);
                                }

                                dialog.fields_dict.trans_items.grid.refresh();
                            }
                        });
                        refresh_field("items");
                    }
                },
                {
                    fieldtype: 'Check',
                    fieldname: "tax_paid",
                    in_list_view: 1,
                    label: __('Tax Paid From Quotation')
                },
                {
                    fieldtype: 'Check',
                    fieldname: "tax_paid_from_si",
                    in_list_view: 1,
                    label: __('Tax Paid From Sales Invoice')
                },
            ],
            primary_action: function () {
                const trans_items = this.get_values()["trans_items"];
                const tax_paid = dialog.get_value('tax_paid');
                const tax_paid_from_si = dialog.get_value('tax_paid_from_si');
                const payment_terms_template_si = dialog.get_value('payment_terms_si');
                const selling_price_list_si = dialog.get_value('selling_price_list_si');


                frappe.call({
                    method: 'ceramic.update_item.update_child_price_sales_invoice_item',
                    freeze: true,
                    args: {
                        'parent_doctype': c.doc.doctype,
                        'trans_items': trans_items,
                        'parent_doctype_name': c.doc.name,
                        'child_docname': child_docname,
                        'items_table': c.doc.items,
                        'tax_paid': tax_paid,
                        'tax_paid_from_si': tax_paid_from_si,
                        'payment_terms_template_si': payment_terms_template_si,
                        'selling_price_list_si': selling_price_list_si
                    },
                    callback: function () {
                        if (payment_terms_template_si) {
                            frm.set_value("payment_terms_template", payment_terms_template_si);
                        }
                        if (selling_price_list_si) {
                            frm.set_value("selling_price_list", selling_price_list_si);
                        }
                        frm.reload_doc();   // ✅ reload full Sales Invoice with updated child rows
                    }
                });
                this.hide();
            },

            primary_action_label: __('Update'),
            secondary_action: function () {
                const trans_items = dialog.get_values()["trans_items"];
                frappe.call({
                    method: "ceramic.update_item.update_child_rate",
                    args: {
                        'customer': frm.doc.customer,
                        'trans_items': trans_items,
                        'items_table': frm.doc.items,
                        'parent_doctype': frm.doc.doctype,
                        'parent_doctype_name': frm.doc.name,
                        'child_docname': child_docname,
                    },
                    callback: function (r) {
                        for (const [key, value] of Object.entries(r.message.quo_price_dict || {})) {
                            for (let i = 0; i < trans_items.length; i++) {
                                if (trans_items[i].item_group == key) {
                                    dialog.fields_dict.trans_items.df.data[i].rate = value;
                                }
                            }
                        }
                        for (const [key, value] of Object.entries(r.message.qo_date_dict || {})) {
                            for (let i = 0; i < trans_items.length; i++) {
                                if (trans_items[i].item_group == key) {
                                    dialog.fields_dict.trans_items.df.data[i].date = value;
                                }
                            }
                        }
                        for (const [key, value] of Object.entries(r.message.qo_sqf_dict || {})) {
                            for (let i = 0; i < trans_items.length; i++) {
                                if (trans_items[i].item_group == key) {
                                    dialog.fields_dict.trans_items.df.data[i].sqf_rate = value;
                                }
                            }
                        }
                        if (r.message.tax_paid_from_qo) {
                            dialog.set_value("tax_paid", r.message.tax_paid_from_qo);
                        }
                        if (r.message.payment_terms_template_qo) {
                            dialog.set_value("payment_terms_si", r.message.payment_terms_template_qo);
                        }
                        dialog.fields_dict.trans_items.grid.refresh();
                    }
                })
            },
            secondary_action_label: __('Quotation Rate'),
        });

        // Widen the dialog
        dialog.$wrapper.find('.modal-dialog').css({
            'width': '80%',
            'max-width': '1000px'
        });
        dialog.$wrapper.find('.form-layout').css({
            'max-height': '70vh',
            'overflow-y': 'auto'
        });

        // Populate items into dialog
        const item_code = [];
        c.doc.items.forEach(d => {
            if (!item_code.includes(d.item_code)) {
                dialog.fields_dict.trans_items.df.data.push({
                    "docname": d.name,
                    "name": d.name,
                    "item_code": d.item_code,
                    "item_group": d.item_group,
                    "rate": d.rate,
                    "discount_rate": d.discounted_rate,
                    "sqf_rate": d.sqf_rate,
                    "basic_disc": d.basic_disc,
                    "cmd_discount": d.cmd_discount,
                    "additional_disc": d.additional_disc,
                    "discount_percentage": d.discount_percentage,
                    "price_list_rate": d.price_list_rate,
                    "sqf_price_list_rate": d.sqf_price_list_rate

                });
                item_code.push(d.item_code);
            }
        });
        data = dialog.fields_dict.trans_items.df.data;
        dialog.fields_dict.trans_items.grid.refresh();
        dialog.show();
    },
    refresh: function (frm) {
        //    if (!frm.is_new() && frm.doc.docstatus === 2 && frappe.user_roles.includes("Local Admin")) {
        //         // Avoid duplicate buttons
        //         if (frm.custom_delete_button_added) return;
        //         frappe.db.get_value('Sales Invoice', { amended_from: frm.doc.name }, 'name')
        //             .then(r => {
        //                 if (!r.message || !r.message.name) {
        //                     // No amended invoice → allow delete
        //                     frm.add_custom_button(__('Delete Invoice'), function () {
        //                         frappe.confirm(
        //                             __("Are you sure you want to permanently delete this invoice and all linked records?"),
        //                             function () {
        //                                 frappe.call({
        //                                     method: "ceramic.ceramic.doc_events.sales_invoice.force_delete_invoice",
        //                                     args: { invoice_name: frm.doc.name },
        //                                     callback(r) {
        //                                         if (!r.exc) {
        //                                             frappe.msgprint(r.message);
        //                                             frappe.set_route("List", "Sales Invoice");
        //                                         }
        //                                     }
        //                                 });
        //                             }
        //                         );

        //                     }).addClass("btn-danger");
        //                     frm.custom_delete_button_added = true;
        //                 } else {
        //                     // Amended exists → show message
        //                     let amended_invoice = r.message.name;
        //                     frm.dashboard.add_comment(
        //                         __('This Sales Invoice is amended as {0}. Delete option disabled.', [
        //                             repl(`<a href="/app/sales-invoice/${amended_invoice}">${amended_invoice}</a>`)
        //                         ]),
        //                         'red'
        //                     );
        //                 }
        //             });
        //     }

        if (frm.doc.docstatus === 1) {
            frm.add_custom_button(__('Save Report'), function () {
                const timeoutId = setTimeout(function () {
                    frappe.show_alert({
                        message: __("Working on report link..."),
                        indicator: "green"
                    });
                }, 5000);
                frappe.call({
                    method: "ceramic.ceramic.report.quick_party_ledger_ceramic_v2.quick_party_ledger_ceramic_v2.get_data",
                    args: {
                        filters: {
                            company: frm.doc.company,
                            from_date: frappe.datetime.add_days(frappe.datetime.get_today(), -90),
                            to_date: frappe.datetime.get_today(),
                            party_type: "Customer",
                            party: frm.doc.customer,
                            include_sub_party: 1,
                            print_with_item: 1,
                            show_opening_entries: 1,
                            show_remarks: 1,
                            show_party_wise_closing: 0
                        }
                    },
                    callback: function (r) {
                        if (r.message) {
                            console.log("Report Result:", r.message);
                            frappe.call({
                                method:
                                    "ceramic.ceramic.doc_events.sales_invoice.save_report",
                                args: {
                                    doc: frm.doc,
                                    data: r.message,
                                    start: frappe.datetime.add_days(frappe.datetime.get_today(), -90),
                                    end: frappe.datetime.get_today(),
                                },
                                callback: function (r) {

                                    if (r.exc) {
                                        frappe.msgprint(r.exc);
                                    }
                                    // Clear the timeout since we got a response
                                    clearTimeout(timeoutId);

                                    frappe.show_alert({
                                        message: __("Report Saved"),
                                        indicator: "green"
                                    });

                                    console.log(r);
                                    frappe.db.get_value("Customer", frm.doc.customer, "customer_name")
                                        .then(fetched_party => {
                                            if (!r.exc && r.message && r.message.status === "success") {
                                                const file_url = r.message.file_url;

                                                const party_display = frm.doc.customer
                                                    ? fetched_party.message["customer_name"]
                                                    : `All Customer`;

                                                const expiry_raw = frappe.datetime.add_days(frappe.datetime.get_today(), 2);
                                                const expiry_date = frappe.datetime.str_to_obj(expiry_raw);

                                                // Format as DD-MM-YYYY
                                                const formatted_expiry = `${String(expiry_date.getDate()).padStart(2, '0')}-${String(expiry_date.getMonth() + 1).padStart(2, '0')}-${expiry_date.getFullYear()}`;
                                                const invoiceDate = formatDate(frm.doc.posting_date);
                                                const dueDate = formatDate(frm.doc.due_date);

                                                const message_html = `
            <div>
                <p>Dear Valuable Customer,</p><br>

                <p>
                    Sales invoice has been added with the following details.<br>
                    Please let us know within 24 hours if it requires any changes.
                </p><br>

                <p><b>Customer Name</b> : ${party_display}</p>
                <p><b>Invoice Date</b> : ${invoiceDate}</p>
                <p><b>Total Quantity</b> : ${frm.doc.total_qty}</p>
                <p><b>Payment Due Date</b> : ${dueDate}</p><br>

                <p><b>Ledger Link</b> : <a href="${file_url}" target="_blank">${file_url}</a></p>
                <p><b>Expiry Date</b> : ${formatted_expiry}</p><br> 

                <br>
                <button class="btn btn-primary copy-url-btn">${__("Copy Details")}</button>
                </div>
          `;

                                                const d = frappe.msgprint({
                                                    title: __("Success"),
                                                    indicator: "green",
                                                    message: message_html,
                                                });

                                                // Add event listener for the copy button after rendering
                                                d.$wrapper.find(".copy-url-btn").on("click", async function () {
                                                    const invoiceDate = formatDate(frm.doc.posting_date);
                                                    const dueDate = formatDate(frm.doc.due_date);
                                                    const copy_text =
                                                        `Dear Valuable Customer,\n\nSales invoice has been added with the following details.\nPlease let us know within 24 hours if it requires any changes.\n\nCustomer Name : ${party_display}\nInvoice Date : ${invoiceDate}\nTotal Quantity : ${frm.doc.total_qty}\nPayment Due Date : ${dueDate}\n\nLedger Link : "${file_url}"\nExpiry Date : ${formatted_expiry}`;

                                                    try {
                                                        await navigator.clipboard.writeText(copy_text);
                                                        frappe.show_alert({ message: __("Details copied to clipboard!"), indicator: "green" });
                                                    } catch (err) {
                                                        console.error("Clipboard copy failed", err);
                                                        frappe.show_alert({ message: __("Failed to copy details"), indicator: "red" });
                                                    }
                                                });
                                            }
                                        });
                                    // Re-enable the button after msgprint is shown
                                    //   button.prop('disabled', false);
                                },
                                error: function () {
                                    // Clear the timeout on error too
                                    clearTimeout(timeoutId);

                                    // Re-enable button even if there's an error
                                    //   button.prop('disabled', false);
                                }
                            });
                        } else {
                            frappe.msgprint(__('No data found for the given filters.'));
                        }
                    }
                });

                var formatDate = function (dateStr) {
                    const d = new Date(dateStr);
                    if (isNaN(d)) return dateStr; // fallback to avoid errors
                    const day = String(d.getDate()).padStart(2, "0");
                    const month = String(d.getMonth() + 1).padStart(2, "0");
                    const year = d.getFullYear();
                    return `${day}-${month}-${year}`;
                };

            });
        }

        if (frm.doc.authority == "Unauthorized" && frm.doc.docstatus === 1) {
            console.log("Unauthorized");
            if (!frm.custom_cancel_override) {
                frm.custom_cancel_override = true;

                // Replace the cancel action with custom logic
                frm.page.set_secondary_action(__('Cancel'), function () {
                    frappe.confirm(
                        __('Are you sure you want to cancel this document?'),
                        function () {

                            frappe.call({
                                method: "ceramic.ceramic.doc_events.sales_invoice.delink_sales_invoices",
                                args: {
                                    frm: frm.doc.name
                                },
                                callback: function (response) {
                                    console.log("Reset the override to allow normal cancel behavior");
                                    console.log(response);
                                    // After your custom logic completes successfully, trigger normal cancel
                                    if (response && !response.exc) {
                                        // Reset the override to allow normal cancel behavior
                                        frm.custom_cancel_override = false;

                                        // Trigger the standard cancel workflow
                                        frm.reload_doc();
                                        frappe.call({
                                            method: "frappe.client.cancel",
                                            args: {
                                                doctype: frm.doc.doctype,
                                                name: frm.doc.name
                                            },
                                            callback: function (response) {
                                                if (!response.exc) {
                                                    frappe.msgprint(__('Document Cancelled'));
                                                    frm.reload_doc();
                                                }
                                            }
                                        });

                                    }
                                },
                                error: function (err) {
                                    frappe.msgprint(__('Error occurred during custom cancel process'));
                                    console.error(err);
                                }
                            });
                        },
                        function () {
                            return
                        });
                    // Your custom code runs first

                });
            }
        }

        // if (frm.doc.docstatus === 1) {
        //     frm.add_custom_button("Force Cancel", () => {
        //         frappe.call({
        //             method: "ceramic.ceramic.doc_events.sales_invoice.unlink_sales_invoice_refs",
        //             args: {
        //                 sales_invoice_name: frm.doc.name
        //             },
        //             callback: function() {
        //                 frm.reload_doc();
        //             }
        //         });
        //     });
        // }
        if (cur_frm.doc.company) {
            frappe.db.get_value("Company", cur_frm.doc.company, 'company_series', (r) => {
                if (frm.doc.company_series != r.company_series) {
                    frm.set_value('company_series', r.company_series);
                }
            });
        }

        if (frm.doc.__islocal) {
            frm.trigger('naming_series');
        }

        frm.set_df_property("company", "read_only", (!frm.doc.__islocal || frm.doc.amended_from) ? 1 : 0);
        cur_frm.set_df_property("primary_customer", "allow_on_submit", 1);

        if (!frm.doc.cost_center) {
            frappe.db.get_value("Company", frm.doc.company, 'cost_center', function (r) {
                frm.set_value('cost_center', r.cost_center);
            });
        }

        cur_frm.page.set_inner_btn_group_as_primary(__('Create'));
        frm.trigger('fetch_city');
        frm.trigger('set_filter_queries');
        frm.trigger('update_payment_terms_from_sales_order');

        if (frm.doc.docstatus == 1) {
            cur_frm.add_custom_button(__('Sales Invoice Testing'), function () {
                frm.events.make_sales_invoice_test(frm);
            }, __('Create'));
        }
    },

    selling_price_list: function (frm) {
        frm.doc.items.forEach(function (row) {
            if (row.item_code) {
                fetch_and_set_sqf_rate(frm, row.doctype, row.name, row.item_code);
            }
        });
    },

    make_sales_invoice_test: function (frm) {
        frappe.call({
            method: "ceramic.ceramic.doc_events.sales_invoice.create_invoice_test",
            args: {
                source_name: frm.doc.name
            },
            callback: function (r) {
                if (!r.exc && r.message && r.message.name) {
                    const invoice_name = r.message.name;
                    // console.log("Testing Sales Invoice", invoice_name);
                    frappe.show_alert({
                        message: __('Sales Invoice {0} created successfully! Redirecting...', [invoice_name]),
                        title: __('Sales Invoice Created'),
                        indicator: 'green'
                    });

                    setTimeout(() => {
                        frappe.set_route('Form', 'Sales Invoice', invoice_name);
                    }, 1500);
                }
            }
        });
    },

    onload: function (frm) {
        frm.ignore_doctypes_on_cancel_all = ['Sales Invoice'];
        if (frm.doc.irn_cancelled && frm.doc.irn && frm.doc.__islocal && frm.doc.amended_from) {
            frm.set_value("irn", '')
            frm.set_value("irn_cancelled", 0)
        }
        if (frm.doc.eway_bill_cancelled && frm.doc.ewaybill && frm.doc.__islocal && frm.doc.amended_from) {
            frm.set_value("ewaybill", '')
            frm.set_value("eway_bill_cancelled", 0)
        }
        if (frm.doc.company && frm.doc.__islocal) {
            frappe.db.get_value("Bank Account", { "company": frm.doc.company, "is_company_account": 1, "is_default": 1 }, "name", function (r) {
                frm.set_value("bank_account", r.name);
            })
        }
        frm.trigger('fetch_city');
        frm.trigger('set_filter_queries');
        frm.trigger('update_payment_terms_from_sales_order');

    },
    update_item_group_rate: function (frm) {
        const c = frm;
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
                    },
                    {
                        fieldtype: 'Data',
                        fieldname: "tile_quality",
                        read_only: 1,
                        in_list_view: 1,
                        columns: 1,
                        label: __('Tile Quality'),
                    },
                    {
                        fieldtype: 'Currency',
                        fieldname: "sqf_rate",
                        default: 0,
                        in_list_view: 1,
                        columns: 1,
                        label: __('SQF Rate'),
                        change: function () {
                            let sqf_rate = this.get_value();
                            if (sqf_rate) {
                                frappe.db.get_value("Item Group", this.grid_row.on_grid_fields_dict.item_group.get_value(), 'sqf_calculation', (r) => {
                                    if (r.sqf_calculation) {
                                        this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate * r.sqf_calculation));
                                    } else {
                                        this.grid_row.on_grid_fields_dict.rate.set_value(flt(sqf_rate * 15.5));
                                    }
                                })
                            }
                        }
                    },
                    {
                        fieldtype: 'Currency',
                        fieldname: "rate",
                        default: 0,
                        in_list_view: 1,
                        columns: 1,
                        label: __('Rate')
                    },
                    {
                        fieldtype: 'Date',
                        fieldname: "date",
                        in_list_view: 1,
                        columns: 1,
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
                    click: function () {
                        const trans_items = dialog.get_values()["trans_items"];
                        frappe.call({
                            method: 'ceramic.update_item.update_rate_from_si',
                            args: {
                                'parent_doctype': c.doc.doctype,
                                'trans_items': trans_items,
                                'parent_doctype_name': c.doc.name,
                                'child_docname': child_docname,
                                'items_table': c.doc.items,
                                'customer': frm.doc.customer,
                                'company': frm.doc.company,
                            },
                            callback: function (r) {
                                if (r.message) {
                                    const { si_price_dict, si_date_dict, si_sqf_dict, tax_paid_from_si, payment_terms_template } = r.message;

                                    function isNoneOrUndefined(value) {
                                        return value === null || value === undefined || value === "None" || value === "";
                                    }

                                    function updateItemValue(dict, field) {
                                        for (const key in dict) {
                                            if (dict.hasOwnProperty(key)) {
                                                const [item_group, tile_quality] = key.split('|||');
                                                const value = dict[key];

                                                for (let i = 0; i < trans_items.length; i++) {
                                                    if (trans_items[i].item_group == item_group &&
                                                        (isNoneOrUndefined(tile_quality) ||
                                                            trans_items[i].tile_quality == tile_quality ||
                                                            (isNoneOrUndefined(trans_items[i].tile_quality) && isNoneOrUndefined(tile_quality)))) {
                                                        dialog.fields_dict.trans_items.df.data[i][field] = value;
                                                    }
                                                }
                                            }
                                        }
                                        dialog.fields_dict.trans_items.grid.refresh();
                                    }

                                    updateItemValue(si_price_dict, 'rate');
                                    updateItemValue(si_date_dict, 'date');
                                    updateItemValue(si_sqf_dict, 'sqf_rate');

                                    if (tax_paid_from_si) {
                                        dialog.set_value("tax_paid_from_si", tax_paid_from_si);
                                    }
                                    if (payment_terms_template) {
                                        dialog.set_value("payment_terms_si", payment_terms_template);
                                    }

                                    refresh_field("items");
                                }
                            }
                        });
                    }
                },
                {
                    fieldtype: 'Check',
                    fieldname: "tax_paid",
                    in_list_view: 1,
                    label: __('Tax Paid From Quotation')
                },
                {
                    fieldtype: 'Check',
                    fieldname: "tax_paid_from_si",
                    in_list_view: 1,
                    label: __('Tax Paid From Sales Invoice')
                },
            ],
            primary_action: function () {
                const trans_items = this.get_values()["trans_items"];
                const tax_paid = dialog.get_value('tax_paid');
                const tax_paid_from_si = dialog.get_value('tax_paid_from_si');
                const payment_terms_template_si = dialog.get_value('payment_terms_si');
                frappe.call({
                    method: 'ceramic.update_item.update_child_price_sales_invoice',
                    freeze: true,
                    args: {
                        'parent_doctype': c.doc.doctype,
                        'trans_items': trans_items,
                        'parent_doctype_name': c.doc.name,
                        'child_docname': child_docname,
                        'items_table': c.doc.items,
                        'tax_paid': tax_paid,
                        'tax_paid_from_si': tax_paid_from_si,
                        'payment_terms_template_si': payment_terms_template_si
                    },
                    callback: function () {
                        // frm.set_value("tax_paid",dialog.get_value('tax_paid_from_si'));
                        frm.set_value("payment_terms_template", payment_terms_template_si);
                        frm.refresh_field("taxes_and_charges");
                        frm.reload_doc();
                    }
                });
                this.hide();
                refresh_field("items");
            },
            primary_action_label: __('Update'),
            secondary_action: function () {
                const trans_items = dialog.get_values()["trans_items"];
                frappe.call({
                    method: "ceramic.update_item.update_child_rate",
                    args: {
                        'customer': frm.doc.customer,
                        'trans_items': trans_items,
                        'items_table': frm.doc.items,
                        'parent_doctype': frm.doc.doctype,
                        'parent_doctype_name': frm.doc.name,
                        'child_docname': child_docname,
                    },
                    callback: function (r) {
                        // ... (keep existing callback logic)
                    }
                });
            },
            secondary_action_label: __('Quotation Rate'),
        });

        // Increase the size of the dialog
        dialog.$wrapper.find('.modal-dialog').css({
            'width': '80%',
            'max-width': '1000px'
        });

        // Increase the size of the table inside the dialog
        dialog.$wrapper.find('.form-layout').css({
            'max-height': '70vh',
            'overflow-y': 'auto'
        });

        const item_group_quality = [];
        c.doc.items.forEach(d => {
            const key = `${d.item_group}_${d.tile_quality}`;
            if (!item_group_quality.includes(key)) {
                dialog.fields_dict.trans_items.df.data.push({
                    "docname": d.name,
                    "name": d.name,
                    "item_group": d.item_group,
                    "rate": d.rate,
                    "discount_rate": d.discounted_rate,
                    'sqf_rate': d.sqf_rate,
                    "tile_quality": d.tile_quality
                });
                data = dialog.fields_dict.trans_items.df.data;
                dialog.fields_dict.trans_items.grid.refresh();
                item_group_quality.push(key);
            }
        });
        dialog.set_value('tax_paid_from_si', c.doc.tax_paid);
        dialog.set_value('payment_terms_si', c.doc.payment_terms_template);
        dialog.show();
    },
    shipping_address_name: function (frm) {
        frm.trigger('fetch_city');
    },
    fetch_city: function (frm) {
        if (frm.doc.shipping_address_name && frm.doc.docstatus == 0) {
            frappe.db.get_value("Address", frm.doc.shipping_address_name, "city", function (r) {
                if (r.city != frm.doc.city) {
                    frm.set_value("city", r.city);
                }
            })
        }
    },
    customer: function (frm) {
        if (frm.doc.customer) {
            frm.set_value("primary_customer", '')
            frappe.db.get_value("Customer", frm.doc.customer, 'primary_customer').then(function (r) {
                frm.set_value("primary_customer", r.message.primary_customer)
            })
            frappe.db.get_value("Customer", frm.doc.customer, 'sales_head').then(function (r) {
                frm.set_value("sales_head", r.message.sales_head)
                // console.log(r.message.sales_head)
            })
            frappe.db.get_value("Customer", frm.doc.customer, 'dispatch_person').then(function (r) {
                frm.set_value("dispatch_person", r.message.dispatch_person)
                // console.log(r.message.dispatch_person)
            })
            frappe.db.get_value("Customer", frm.doc.customer, 'sales_representative').then(function (r) {
                frm.set_value("regional_sales_manager", r.message.sales_representative)
                // console.log(r.message.sales_representative)
            })
            // if (!frm.doc.primary_customer) {
            //     setTimeout(function() {
            //         frm.doc.sales_team = []
            //         frappe.db.get_value("Company",frm.doc.company,"alternate_company", function(r){
            //         frappe.model.with_doc("Customer", frm.doc.customer, function() {
            //             var cus_doc = frappe.model.get_doc("Customer", frm.doc.customer)
            //             $.each(cus_doc.sales_team, function(index, row) {
            //                 if (row.company == frm.doc.company || row.company == r.alternate_company) {
            //                     frm.set_value('sales_head', row.sales_person)
            //                     if (!row.regional_sales_manager) {
            //                         frm.set_value('regional_sales_manager', row.sales_person)
            //                     } else {
            //                         frm.set_value('regional_sales_manager', row.regional_sales_manager)
            //                     }
            //                     frm.set_value('dispatch_person', row.sales_manager)

            //                     if (row.sales_person) {
            //                         let st = frm.add_child("sales_team");
            //                         st.sales_person = row.sales_person
            //                         st.contact_no = row.contact_no
            //                         st.allocated_percentage = row.allocated_percentage
            //                         st.allocated_amount = row.allocated_amount
            //                         st.commission_rate = row.commission_rate
            //                         st.incentives = row.incentives
            //                         st.company = row.company
            //                         st.regional_sales_manager = frm.doc.regional_sales_manager
            //                         st.sales_manager = row.sales_manager
            //                     }
            //                 }
            //             })
            //             frm.refresh_field("sales_team");
            //         });
            //     })
            //     }, 1000);
            // }
        }

    },
    primary_customer: function (frm) {
        //  if (frm.doc.primary_customer && frm.doc.customer !== frm.doc.primary_customer) {
        //     frappe.msgprint(__('Primary Customer must match Customer.'));
        // }
        // if (frm.doc.primary_customer) {
        //     setTimeout(function() {
        //         frm.doc.sales_team = []
        //         frappe.db.get_value("Company",frm.doc.company,"alternate_company", function(r){
        //         frappe.model.with_doc("Customer", frm.doc.primary_customer, function() {
        //             var cus_doc = frappe.model.get_doc("Customer", frm.doc.primary_customer)
        //             $.each(cus_doc.sales_team, function(index, row) {
        //                 if (row.company == frm.doc.company) {
        //                     frm.set_value('sales_head', row.sales_person)
        //                     if (!row.regional_sales_manager) {
        //                         frm.set_value('regional_sales_manager', row.sales_person)
        //                     } else {
        //                         frm.set_value('regional_sales_manager', row.regional_sales_manager)
        //                     }
        //                     frm.set_value('dispatch_person', row.sales_manager)
        //                     if (row.sales_person) {
        //                         let st = frm.add_child("sales_team");
        //                         st.sales_person = row.sales_person
        //                         st.contact_no = row.contact_no
        //                         st.allocated_percentage = row.allocated_percentage
        //                         st.allocated_amount = row.allocated_amount
        //                         st.commission_rate = row.commission_rate
        //                         st.incentives = row.incentives
        //                         st.company = row.company
        //                         st.regional_sales_manager = frm.doc.regional_sales_manager
        //                         st.sales_manager = row.sales_manager
        //                     }
        //                 }
        //             })

        //             frm.refresh_field("sales_team");
        //         })
        //         });
        //     }, 2000);
        // }
    },
    before_save: function (frm) {
        if (!frm.doc.primary_customer) {
            frm.set_value('primary_customer', frm.doc.customer)
        }
        frm.trigger('calculate_total');
    },
    set_sales_team_details: function (frm) {
        if (frm.doc.customer && !frm.doc.primary_customer) {
            setTimeout(function () {
                frm.doc.sales_team = []
                frappe.db.get_value("Company", frm.doc.company, "alternate_company", function (r) {
                    frappe.model.with_doc("Customer", frm.doc.customer, function () {
                        var cus_doc = frappe.model.get_doc("Customer", frm.doc.customer)
                        $.each(cus_doc.sales_team, function (index, row) {
                            if (row.company == frm.doc.company || row.company == r.alternate_company) {

                                if (row.sales_person) {
                                    let st = frm.add_child("sales_team");
                                    st.sales_person = row.sales_person
                                    st.contact_no = row.contact_no
                                    st.allocated_percentage = row.allocated_percentage
                                    st.allocated_amount = row.allocated_amount
                                    st.commission_rate = row.commission_rate
                                    st.incentives = row.incentives
                                    st.company = row.company
                                    st.regional_sales_manager = frm.doc.regional_sales_manager
                                    st.sales_manager = row.sales_manager
                                }
                            }
                        })
                        frm.refresh_field("sales_team");
                    });
                })
            }, 1000);
        }


        if (frm.doc.customer && frm.doc.primary_customer) {
            setTimeout(function () {
                frm.doc.sales_team = []
                frappe.db.get_value("Company", frm.doc.company, "alternate_company", function (r) {
                    frappe.model.with_doc("Customer", frm.doc.primary_customer, function () {
                        var cus_doc = frappe.model.get_doc("Customer", frm.doc.primary_customer)
                        $.each(cus_doc.sales_team, function (index, row) {
                            if (row.company == frm.doc.company) {
                                if (row.sales_person) {
                                    let st = frm.add_child("sales_team");
                                    st.sales_person = row.sales_person
                                    st.contact_no = row.contact_no
                                    st.allocated_percentage = row.allocated_percentage
                                    st.allocated_amount = row.allocated_amount
                                    st.commission_rate = row.commission_rate
                                    st.incentives = row.incentives
                                    st.company = row.company
                                    st.regional_sales_manager = frm.doc.regional_sales_manager
                                    st.sales_manager = row.sales_manager
                                }
                            }
                        })

                        frm.refresh_field("sales_team");
                    })
                });
            }, 2000);
        }
    },
    validate: function (frm) {
        // if (frm.doc.customer !== frm.doc.primary_customer) {
        //     frappe.throw(__('Customer and Primary Customer must be the same.'));
        // }
        frm.trigger('update_payment_terms_from_sales_order');
        frm.doc.items.forEach(function (doc) {
            if (doc.uom != doc.stock_uom) {
                if (doc.stock_qty && doc.qty) {
                    console.log(doc.stock_qty / doc.qty)
                    frappe.model.set_value(doc.doctype, doc.name, "conversion_factor", doc.stock_qty / doc.qty)
                }
            }
        });
    },
    calculate_total: function (frm) {
        let total_qty = 0.0
        let total_net_weight = 0.0

        frm.doc.items.forEach(function (d) {
            total_qty += flt(d.qty);
            d.total_weight = flt(d.weight_per_unit * d.qty)
            total_net_weight += flt(d.weight_per_unit * d.qty)
        });

        frm.set_value("total_qty", total_qty);
        frm.set_value("total_net_weight", total_net_weight);
    },
    update_payment_terms_from_sales_order: function (frm) {
        if (frm.doc.docstatus == 0 && frm.doc.items)
            if (frm.doc.items[0].sales_order) {
                frappe.db.get_value("Sales Order", frm.doc.items[0].sales_order, "payment_terms_template", function (r) {
                    if (frm.doc.payment_terms_template != r.payment_terms_template) {
                        frm.set_value("payment_terms_template", r.payment_terms_template)
                    }
                })
            }
    },
    naming_series_: function (frm) {
        if (frm.doc.company && !frm.doc.amended_from) {
            frappe.call({
                method: "ceramic.api.check_counter_series",
                args: {
                    'name': frm.doc.naming_series,
                    'date': frm.doc.posting_date,
                    'company_series': frm.doc.company_series,
                },
                callback: function (e) {
                    frm.set_value("series_value", e.message);
                }
            });
        }
    },
    naming_series: function (frm) {
        if (frm.doc.__islocal) {
            frm.trigger('naming_series_');
        }
    },

    company: function (frm) {
        if (frm.doc.__islocal) {
            frm.trigger('naming_series_');
        }
        frappe.db.get_value("Company", frm.doc.company, ['cost_center', 'default_income_account', 'abbr'], function (r) {
            frm.doc.items.forEach(function (row) {
                frappe.model.set_value(row.doctype, row.name, 'cost_center', r.cost_center)
                frappe.model.set_value(row.doctype, row.name, 'income_account', r.default_income_account)
            })

        })

        if (frm.doc.company) {
            frappe.db.get_value("Bank Account", { "company": frm.doc.company, "is_company_account": 1, "is_default": 1 }, "name", function (r) {
                if (r.name) {
                    frm.set_value("bank_account", r.name);
                }
            })
        }

    },
    company_series: function (frm) {
        if (frm.doc.__islocal) {
            frm.trigger('naming_series');
        }
    },
    tax_category: function (frm) {
        frm.trigger('get_taxes')
    },
    tax_paid: function (frm) {
        if (frm.doc.tax_category) {
            frm.trigger('get_taxes')
            // console.log("hello anubhav")
        }
    },
    get_taxes: function (frm) {
        frappe.call({
            method: "ceramic.ceramic.doc_events.sales_order.get_tax_template",
            args: {
                'tax_paid': frm.doc.tax_paid,
                'tax_category': frm.doc.tax_category,
                'company': frm.doc.company
            },
            callback: function (r) {
                if (r.message) {
                    frm.set_value('taxes_and_charges', r.message)
                }
                else {
                    frm.set_value('taxes_and_charges', null)
                    frm.set_value('taxes', [])
                }
                frm.refresh_field("taxes");
            }
        })
    },
    set_filter_queries(frm) {
        frm.set_query("taxes_and_charges", function (doc) {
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
frappe.ui.form.on("Sales Invoice Item", {
    // validate: (frm, cdt, cdn) => {
    //     let row = locals[cdt][cdn];
    // 	if (row.sqf_price_list_rate !== 0) {
    // 		let price_list_rate = row.sqf_price_list_rate || 0;
    // 		// let discount_percentage = row.discount_percentage || 0; // Ensure correct field

    // 		console.log("Price List Rate:", price_list_rate);
    // 		console.log("Discount Percentage:", discount_percentage);

    // 		let discount_value = (price_list_rate * discount_percentage) / 100;
    // 		let final_sqf_rate = price_list_rate - discount_value;

    // 		console.log("Discount Value:", discount_value);
    // 		console.log("Final SQF Rate:", final_sqf_rate);

    // 		frappe.model.set_value(cdt, cdn, "sqf_rate", final_sqf_rate);}
    // },

    qty: (frm, cdt, cdn) => {
        let d = locals[cdt][cdn];
        frm.events.calculate_total(frm);

        if (d.uom !== d.stock_uom && d.stock_qty && d.qty) {
            frappe.model.set_value(cdt, cdn, "conversion_factor", d.stock_qty / d.qty);
        }
    },


    sqf_rate: (frm, cdt, cdn) => {
        let d = locals[cdt][cdn];

        // Set a flag before updating rate to prevent resetting sqf_rate
        frm._updating_from_sqf_rate = true;

        if (d.sqf_rate) {
            frappe.db.get_value("Item Group", d.item_group, 'sqf_calculation', function (r) {
                let calculation_factor = r.sqf_calculation || 15.5;
                frappe.model.set_value(cdt, cdn, 'rate', flt(d.sqf_rate * calculation_factor));
            });
        }

        // Clear the flag shortly after
        setTimeout(() => {
            frm._updating_from_sqf_rate = false;
        }, 600);
    },

    rate: (frm, cdt, cdn) => {
        // If this rate change is caused by sqf_rate update, skip resetting
        if (frm._updating_from_sqf_rate) return;

        let d = locals[cdt][cdn];
        frappe.model.set_value(cdt, cdn, "sqf_rate", 0);
    },
    weight_per_unit: function (frm) {
        frm.events.calculate_total(frm);
    },

    stock_qty: function (frm, cdt, cdn) {
        let doc = locals[cdt][cdn];
        if (doc.uom !== doc.stock_uom && doc.stock_qty && doc.qty) {
            frappe.model.set_value(cdt, cdn, "conversion_factor", doc.stock_qty / doc.qty);
        }
    },

    uom: function (frm, cdt, cdn) {
        let doc = locals[cdt][cdn];
        if (doc.uom !== doc.stock_uom && doc.stock_qty && doc.qty) {
            frappe.model.set_value(cdt, cdn, "conversion_factor", doc.stock_qty / doc.qty);
        }
    },

    discount_percentage: function (frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if (row.sqf_price_list_rate !== 0) {
            let price_list_rate = row.sqf_price_list_rate || 0;
            let discount_percentage = row.discount_percentage || 0;

            console.log("Price List Rate:", price_list_rate);
            console.log("Discount Percentage:", discount_percentage);

            let discount_value = (price_list_rate * discount_percentage) / 100;
            let final_sqf_rate = price_list_rate - discount_value;

            console.log("Discount Value:", discount_value);
            console.log("Final SQF Rate:", final_sqf_rate);

            frappe.model.set_value(cdt, cdn, "sqf_rate", final_sqf_rate);
        }
    },

    // item_code: function(frm, cdt, cdn) {
    //     let row = locals[cdt][cdn];

    //     if (row.item_code) {
    // 		frappe.db.get_value('Item', row.item_code, 'tile_quality')
    // 			.then(r => {
    // 			if (r.message) {
    // 				frappe.model.set_value(cdt, cdn, 'tile_quality', r.message.tile_quality);
    // 			}
    // 			});
    //         frappe.call({
    //             method: "frappe.client.get_value",
    //             args: {
    //                 doctype: "Item Price",
    //                 filters: {
    //                     item_code: row.item_code,
    //                     price_list: frm.doc.selling_price_list
    //                 },
    //                 fieldname: "sqf_rate"
    //             },
    //             callback: function(response) {
    //                 if (response.message) {
    //                     let sqf_rate = response.message.sqf_rate || 0;
    //                     frappe.model.set_value(cdt, cdn, "sqf_price_list_rate", sqf_rate);
    //                     frappe.model.set_value(cdt, cdn, "sqf_rate", sqf_rate);
    //                 }
    //             }
    //         });
    //     }
    // }
});




// ---------- Helpers ----------
function flt(v) {
    v = parseFloat(v);
    return isNaN(v) ? 0 : v;
}

function _get_disc_state(frm, cdn) {
    frm.__disc_state = frm.__disc_state || {};
    frm.__disc_state[cdn] = frm.__disc_state[cdn] || { programmatic: false, manual: false };
    return frm.__disc_state[cdn];
}
function _set_programmatic(frm, cdn, v) { _get_disc_state(frm, cdn).programmatic = !!v; }
function _set_manual(frm, cdn, v) { _get_disc_state(frm, cdn).manual = !!v; }

// ---------- Core recalculation ----------
function recalculate_sqf_rate_based_on_discount(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    const base_rate = flt(row.sqf_price_list_rate || row.price_list_rate || 0);

    // read components and effective discount
    const a = flt(row.basic_disc) || 0;
    const b = flt(row.cmd_discount) || 0;
    const c = flt(row.additional_disc) || 0;
    const dp = flt(row.discount_percentage) || 0;

    // if any component discount exists -> compute sequentially (Excel-style)
    if (a > 0 || b > 0 || c > 0) {
        let current = base_rate;

        if (a > 0) current = current * (1 - a / 100);
        if (b > 0) current = current * (1 - b / 100);
        if (c > 0) current = current * (1 - c / 100);

        const final_rate = current;
        const total_discount_value = base_rate - final_rate;
        const effective_dp = base_rate > 0 ? (total_discount_value / base_rate) * 100 : 0;

        // set both discount_percentage (programmatically) and sqf_rate together
        _set_programmatic(frm, cdn, true);
        return frappe.model.set_value(cdt, cdn, {
            discount_percentage: effective_dp,
            sqf_rate: final_rate
        }).then(() => {
            _set_programmatic(frm, cdn, false);
            // recalc taxes after DOM updates (avoid recursion)
            setTimeout(() => {
                try { frm.calculate_taxes_and_totals(); } catch (e) { /* ignore */ }
            }, 0);
        });
    }

    // else: no component discounts -> use discount_percentage directly
    const final_rate = base_rate * (1 - dp / 100);

    return frappe.model.set_value(cdt, cdn, "sqf_rate", final_rate).then(() => {
        setTimeout(() => {
            try { frm.calculate_taxes_and_totals(); } catch (e) { /* ignore */ }
        }, 0);
    });
}

frappe.ui.form.on("Sales Invoice Item", {
    qty: function (frm, cdt, cdn) {
        console.log('test')
        var d = locals[cdt][cdn];
        if (d.qty) {
            frappe.db.get_value("Item Group", d.item_group, "sqf_calculation", function (r) {
                frappe.model.set_value(cdt, cdn, "area", d.qty * r.sqf_calculation);
            })
        }
    },
    // user manually edits discount_percentage
    discount_percentage(frm, cdt, cdn) {
        const state = _get_disc_state(frm, cdn);

        // if programmatic update (from our code) just recalc final rate and return
        if (state.programmatic) {
            recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
            return;
        }

        // manual edit -> clear components (without their handlers overriding the manual DP)
        _set_manual(frm, cdn, true);
        frappe.model.set_value(cdt, cdn, {
            basic_disc: 0,
            cmd_discount: 0,
            additional_disc: 0
        }).then(() => {
            // done clearing, release manual guard and recalc final rate using the manual DP
            _set_manual(frm, cdn, false);
            recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
        });
    },

    // component changes -> recalc (but skip while we're in manual-clear phase)
    basic_disc(frm, cdt, cdn) {
        if (_get_disc_state(frm, cdn).manual) return;
        recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
    },
    cmd_discount(frm, cdt, cdn) {
        if (_get_disc_state(frm, cdn).manual) return;
        recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
    },
    additional_disc(frm, cdt, cdn) {
        if (_get_disc_state(frm, cdn).manual) return;
        recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
    },

    // if base rate changes, just recalc
    sqf_price_list_rate(frm, cdt, cdn) {
        recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
    },
    selling_price_list: function (frm) {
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
})



// function update_discount_and_sqf_rate(frm, cdt, cdn) {
//     let row = locals[cdt][cdn];

//     let price_list_rate = row.sqf_price_list_rate || 0;
//     let basic = row.basic_disc || 0;
//     let additional = row.additional_disc || 0;

//     let total_discount = basic + additional;

//     // Set discount_percentage and wait to then calculate sqf_rate
//     frappe.model.set_value(cdt, cdn, "discount_percentage", total_discount).then(() => {
//         recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
//     });
// }

// function update_discount_and_sqf_rate(frm, cdt, cdn) {
//     let row = locals[cdt][cdn];

//     let price_list_rate = row.sqf_price_list_rate || 0;
//     let basic = row.basic_disc || 0;
//     let additional = row.additional_disc || 0;

//     let total_discount = basic + additional;

//     // Set discount_percentage and wait to then calculate sqf_rate
//     frappe.model.set_value(cdt, cdn, "discount_percentage", total_discount).then(() => {
//         recalculate_sqf_rate_based_on_discount(frm, cdt, cdn);
//     });
// }

// function recalculate_sqf_rate_based_on_discount(frm, cdt, cdn) {
//     let row = locals[cdt][cdn];

//     let price_list_rate = row.sqf_price_list_rate || 0;
//     let discount = row.discount_percentage || 0;

//     let discount_value = (price_list_rate * discount) / 100;
//     let final_rate = price_list_rate - discount_value;

//     frappe.model.set_value(cdt, cdn, "sqf_rate", final_rate);

//     // Call tax calculation after values are all updated
//     frm.calculate_taxes_and_totals();
// }


function fetch_and_set_sqf_rate(frm, cdt, cdn, item_code) {
    frappe.call({
        method: "frappe.client.get_value",
        args: {
            doctype: "Item Price",
            filters: {
                item_code: item_code,
                price_list: frm.doc.selling_price_list
            },
            fieldname: "sqf_rate"
        },
        callback: function (response) {
            if (response.message) {
                let sqf_rate = response.message.sqf_rate || 0;
                // Set values in the child table
                frappe.model.set_value(cdt, cdn, "sqf_price_list_rate", sqf_rate);
                frappe.model.set_value(cdt, cdn, "sqf_rate", sqf_rate);
            } else {
                // Handle case where no sqf_rate is found
                frappe.model.set_value(cdt, cdn, "sqf_price_list_rate", 0);
                frappe.model.set_value(cdt, cdn, "sqf_rate", 0);
            }
        }
    });
}