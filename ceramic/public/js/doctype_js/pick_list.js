// Finished Goods filter + core ERPNext rule (exclude rejected warehouses
// unless "Consider Rejected Warehouses" is checked)
const get_fg_warehouse_filters = (frm) => {
	const filters = {
		company: frm.doc.company || '',
		is_finished: 1,
		is_group: 0,
		disabled: 0
	};
	if (!frm.doc.consider_rejected_warehouses) {
		filters.is_rejected_warehouse = 0;
	}
	return filters;
};

// Applies to header warehouse and to the warehouse column in Item Locations
const set_fg_warehouse_query = (frm) => {
	const query = () => {
		if (!frm.doc.company) {
			frappe.show_alert({ message: __("Please select Company first"), indicator: "orange" });
		}
		return { filters: get_fg_warehouse_filters(frm) };
	};
	frm.set_query('parent_warehouse', query);
	frm.set_query('warehouse', 'locations', query);
};

frappe.ui.form.on('Pick List', {
	validate: (frm) => {
		if (!frm.doc.parent_warehouse){
			frappe.throw("Parent warehouse not selected for Pick List")
		}
		frm.trigger('check_qty')
	},

	setup: (frm) => {
		frm.clear_custom_buttons()
		frm.custom_make_buttons = {
			'Delivery Note': 'Delivery Note',
			'Stock Entry': 'Stock Entry',
		};
		set_fg_warehouse_query(frm);
		// frm.set_query('warehouse', (doc) => {
		// 	if (!frm.doc.company) {
		// 		frappe.msgprint(__("Please select Item Code"));
		// 	}
		// 	else {
		// 		return {
		// 			filters: {
		// 				'company': frm.doc.company
		// 			}
		// 		}
		// 	}
		// });
		frm.set_query("batch_no", "locations", function (doc, cdt, cdn) {
			let d = locals[cdt][cdn];
			if (!d.item_code) {
				frappe.msgprint(__("Please select Item Code"));
			}
			else {
				return {
					query: "ceramic.query.get_batch_no",
					filters: {
						'item_code': d.item_code,
						'company': frm.doc.company
					}
				}
			}
		});
		frm.set_query("sales_order", function () {
			return {
				query: "ceramic.api.sales_order_query",
				filters: {
					"customer": frm.doc.customer,
					"item_code": frm.doc.item,
					'company': frm.doc.company
				}
			}
		});
		frm.clear_custom_buttons()
	},
	refresh: function(frm) {
		frm.clear_custom_buttons()
		// Company may be set or changed after load (defaults, mapping, scripts);
		// re-pick the FG warehouse whenever it differs from the last company handled.
		// if (frm.is_new() && frm.doc.company && frm._fg_warehouse_company !== frm.doc.company) {
		// 	frm.trigger('set_finished_goods_warehouse');
		// }

		// Re-apply so it always overrides core's set_warehouse_query
		set_fg_warehouse_query(frm);

		const fg_key = `${frm.doc.name}|${frm.doc.company}`;
		if (frm.doc.docstatus === 0 && frm.doc.company && frm._fg_warehouse_key !== fg_key) {
			frm.events.set_finished_goods_warehouse(frm, { only_if_empty: !frm.is_new() });
		}
		if (frm.doc.__islocal){
			if ((frm.doc.customer || frm.doc.item) && frm.doc.available_qty.length == 0) {
				frm.trigger('get_item_qty');
			}
		}
		frm.set_df_property("locations", "read_only", frm.doc.docstatus == 0 ? 0 : 1);
		frm.set_df_property("company", "read_only", (!frm.doc.__islocal || frm.doc.amended_from) ? 1 : 0);
	},
	onload: function(frm){
		if (frm.doc.docstatus == 0 && frm.is_new()) {
			frm.trigger('get_so_items')
		}
	},
		company: function(frm) {
		if (frm.doc.parent_warehouse) {
			frm.set_value('parent_warehouse', '');
		}
		frm.events.set_finished_goods_warehouse(frm);
	},

	consider_rejected_warehouses: function(frm) {
		// Re-check the selected warehouse against the changed core rule
		frm.events.set_finished_goods_warehouse(frm);
	},

	set_finished_goods_warehouse: function(frm, opts) {
		opts = (opts && typeof opts === 'object') ? opts : {};

		const company = frm.doc.company;
		if (!company || frm.doc.docstatus !== 0) return;
		frm._fg_warehouse_key = `${frm.doc.name}|${company}`;

		frappe.db.get_list('Warehouse', {
			filters: get_fg_warehouse_filters(frm),
			fields: ['name'],
			order_by: 'name asc',
			limit: 0
		}).then(rows => {
			// Ignore stale responses if the company changed meanwhile
			if (frm.doc.company !== company) return;

			const names = (rows || []).map(r => r.name);
			const current = frm.doc.parent_warehouse;

			if (current && names.includes(current)) return;
			if (opts.only_if_empty && current) return;

			if (names.length === 1) {
				frm.set_value('parent_warehouse', names[0]);
				return;
			}

			if (current) frm.set_value('parent_warehouse', '');

			if (!names.length) {
				frappe.msgprint({
					title: __("No Finished Goods Warehouse"),
					message: __("No enabled, non-group warehouse with 'Is Finished' checked was found for company {0}.", [company.bold()]),
					indicator: "orange"
				});
			} else {
				frappe.show_alert({
					message: __("{0} Finished Goods warehouses found for {1}. Please select one.", [names.length, company]),
					indicator: "blue"
				}, 7);
			}
		});
	},

	add_get_items_button: (frm) => {
		frm.remove_custom_button(__('Get Items'));
	},
	create_remaining_pick: function(frm){
		let trans_items = []
		frappe.run_serially([
			() => {
				$.each(frm.doc["sales_order_item"] || [], function(i, d) {
					trans_items.push({
						'item_code': d.item,
						'rate':d.rate,
						'discounted_rate': d.discounted_rate,
						'name':d.sales_order_item,
						'docname':d.sales_order_item,
						'idx':d.idx,
						'real_qty':d.real_qty + d.delivered_real_qty,
						'qty':d.qty + d.delivered_qty + d.wastage_qty
					})
				});
			},
			() => {
				frappe.call({
					method: 'ceramic.update_item.update_child_qty_rate',
					args: {
						parent_doctype: "Sales Order",
						trans_items: trans_items,
						parent_doctype_name: frm.doc.sales_order,
					},
					callback: function(r){
						frm.trigger('update_items');
						frm.trigger('get_item_qty');
					}
				});
			},
		]);
	},
	parent_warehouse: function(frm) {
		if (!frm.doc.parent_warehouse) return;

		(frm.doc.locations || []).forEach(function(row) {
			frappe.model.set_value(row.doctype, row.name, "warehouse", frm.doc.parent_warehouse);
		});

		frm.refresh_field("locations");
	},
	update_items: function(frm){
		frappe.run_serially([
			() => {
				frm.set_df_property("update_items", "hidden", 1);
			},
			() => {
				frm.doc.locations = [];
				frm.refresh_field('locations')
			},
			() => {
				frm.doc.sales_order_item = []
				frm.refresh_field('sales_order_item')
			},
			() => {
				frm.doc.locations = [];
				frm.refresh_field('locations')
				frm.trigger('get_locations');
			},
			() => {
				frm.doc.sales_order_item = []
				frm.refresh_field('sales_order_item')
				frm.trigger('get_so_items');
			},
			() => {
				frm.set_df_property("update_items", "hidden", 0);
			},
			() => {
				frm.trigger('get_item_qty');
			}
		])
	},
	update_available_qty: function(frm) {
		frappe.run_serially([
			() => {
				frm.doc.sales_order_item = [];
				frm.trigger('get_item_qty');
				frm.refresh_field('available_qty');
				frm.trigger('update_so_items');
			}
		])
	},
	update_so_items: function(frm){
		(frm.doc.available_qty || []).forEach(function(item, index){
			let qty = 0;
			(frm.doc.locations || []).forEach(function(value, key){
				if (value.item_code == item.item_code && value.batch_no == item.batch_no){
					qty += value.qty;
				}
			});
			let remaining_qty = item.available_qty - (qty || 0)
			frappe.model.set_value(item.doctype, item.name, 'picked_in_current', qty || 0);
			frappe.model.set_value(item.doctype, item.name, 'remaining', remaining_qty || 0);
		})
	},
	get_locations: function(frm) {
		frm.doc.locations = [];

		frappe.call({
			method: 'ceramic.ceramic.doc_events.pick_list.get_item_from_sales_order',
			args: {
				company: frm.doc.company,
				item_code: frm.doc.item,
				customer: frm.doc.customer,
				sales_order: frm.doc.sales_order
			},
			callback: function(r){
				if (r.message){
					r.message.forEach(function(item, index){
						if ((item.so_qty - item.picked_qty) > 0.0){
							var d = frm.add_child('locations')
							let conv = flt(item.conversion_factor) || 1.0;
							frappe.model.set_value(d.doctype, d.name, 'conversion_factor', conv);
							if (item.uom) frappe.model.set_value(d.doctype, d.name, 'uom', item.uom);
							if (item.stock_uom) frappe.model.set_value(d.doctype, d.name, 'stock_uom', item.stock_uom);
							frappe.model.set_value(d.doctype, d.name, 'so_qty', item.so_qty)
							frappe.model.set_value(d.doctype, d.name, 'qty', item.qty);
							frappe.model.set_value(d.doctype, d.name, 'stock_qty', flt(item.qty) * conv);
							frappe.model.set_value(d.doctype, d.name, 'customer', item.customer);
							if (item.customer_name) frappe.model.set_value(d.doctype, d.name, 'customer_name', item.customer_name);
							frappe.model.set_value(d.doctype, d.name, 'date', item.transaction_date);
							frappe.model.set_value(d.doctype, d.name, 'delivery_date', item.delivery_date);
							frappe.model.set_value(d.doctype, d.name, 'item_code', item.item_code);
							frappe.model.set_value(d.doctype, d.name, 'item_name', item.item_name);
							frappe.model.set_value(d.doctype, d.name, 'picked_qty', 0);
							frappe.model.set_value(d.doctype, d.name, 'sales_order', item.sales_order);
							frappe.model.set_value(d.doctype, d.name, 'sales_order_item', item.sales_order_item);
							frappe.model.set_value(d.doctype, d.name, 'so_real_qty', item.real_qty);
							frappe.model.set_value(d.doctype, d.name, 'packing_type', item.packing_type);
							frappe.model.set_value(d.doctype, d.name, 'so_picked_percent', item.per_picked);
							frappe.model.set_value(d.doctype, d.name, 'order_item_priority', item.order_item_priority);
							frappe.model.set_value(d.doctype, d.name, 'order_rank', item.order_rank);
							frappe.model.set_value(d.doctype, d.name, 'so_delivered_without_pick', item.delivered_without_pick);
							frappe.model.set_value(d.doctype, d.name, 'warehouse', frm.doc.parent_warehouse);
						}
					});
					frm.refresh_field('locations');
				} else {
					frappe.msgprint({
						"title": "Error",
						"message": "Please Select Item Code or Customer",
						"indicator": "red" //or blue, orange, green
					});
				}
			}
		});
	},
	item: function(frm) {
		frm.trigger('get_item_qty')
	},
	customer: function(frm) {
		frm.trigger('get_item_qty')
	},
	sales_order: function(frm) {
		frm.trigger('get_item_qty')
	},
	get_item_qty: function(frm){
		frm.doc.available_qty = []
		frappe.call({
			method: 'ceramic.ceramic.doc_events.pick_list.get_item_qty',
			args: {
				company: frm.doc.company,
				item_code: frm.doc.item,
				customer: frm.doc.customer,
				sales_order: frm.doc.sales_order
			},
			callback: function(r){
				if (r.message){
					r.message.forEach(function(item, index){
						let d = frm.add_child('available_qty')
						frappe.model.set_value(d.doctype, d.name, 'item_code', item.item_code);
						frappe.model.set_value(d.doctype, d.name, 'batch_no', item.batch_no);
						frappe.model.set_value(d.doctype, d.name, 'lot_no', item.lot_no);
						frappe.model.set_value(d.doctype, d.name, 'total_qty', item.total_qty);
						frappe.model.set_value(d.doctype, d.name, 'picked_qty', item.picked_qty);
						frappe.model.set_value(d.doctype, d.name, 'available_qty', item.available_qty);
						frappe.model.set_value(d.doctype, d.name, 'remaining', item.available_qty);
						frappe.model.set_value(d.doctype, d.name, 'batch_no', item.batch_no);
					});
					
				} else {
					frappe.msgprint({
						"title": "Error",
						"message": "Please Select Item Code or Customer",
						"indicator": "red" //or blue, orange, green
					});
				}
				frm.refresh_field('available_qty')
			}
		});
	},
	check_qty: function(frm, cdt, cdn){
		(frm.doc.available_qty || []).forEach(function(item, index){
			let qty = 0;
			(frm.doc.locations || []).forEach(function(value, key){
				if (value.item_code == item.item_code && value.batch_no == item.batch_no){
					qty += value.qty;
				}
			});
			let remaining_qty = item.available_qty - (qty || 0)
			frappe.model.set_value(item.doctype, item.name, 'picked_in_current', qty || 0);
			frappe.model.set_value(item.doctype, item.name, 'remaining', remaining_qty || 0);
			if (remaining_qty < 0){
				let d = locals[cdt][cdn]
				frappe.model.set_value(cdt, cdn, 'qty', d.qty + remaining_qty)
			} 
		})
	},
	get_so_items: function(frm) {
		if(frm.doc.sales_order){
			frm.doc.sales_order_item = []
			frappe.call({
				method: 'ceramic.ceramic.doc_events.pick_list.get_sales_order_items',
				args: {
					sales_order: frm.doc.sales_order,
				},
				callback: function(r){
					if (r.message){
						r.message.forEach(function(item, index){
							var d = frm.add_child('sales_order_item')
							frappe.model.set_value(d.doctype, d.name, 'sales_order', item.sales_order);
							frappe.model.set_value(d.doctype, d.name, 'packing_type', item.packing_type);
							frappe.model.set_value(d.doctype, d.name, 'sales_order_item', item.sales_order_item);
							frappe.model.set_value(d.doctype, d.name, 'item', item.item_code);
							frappe.model.set_value(d.doctype, d.name, 'qty', item.qty);
							frappe.model.set_value(d.doctype, d.name, 'real_qty', item.real_qty);
							frappe.model.set_value(d.doctype, d.name, 'rate', item.rate);
							frappe.model.set_value(d.doctype, d.name, 'sqf_rate', item.sqf_rate);
							frappe.model.set_value(d.doctype, d.name, 'discounted_rate', item.discounted_rate);
							frappe.model.set_value(d.doctype, d.name, 'picked_qty', item.picked_qty);
							frappe.model.set_value(d.doctype, d.name, 'batch_no', item.batch_no);
							frappe.model.set_value(d.doctype, d.name, 'delivered_qty', item.delivered_qty);
							frappe.model.set_value(d.doctype, d.name, 'delivered_real_qty', item.delivered_real_qty);
							frappe.model.set_value(d.doctype, d.name, 'wastage_qty', item.wastage_qty);
							frappe.model.set_value(d.doctype, d.name, 'order_rank', item.order_rank);
							frappe.model.set_value(d.doctype, d.name, 'delivered_without_pick', item.delivered_without_pick);
						});
						frm.refresh_field('sales_order_item');
					}
				}
			});
		}
	},
});

frappe.ui.form.on('Sales Order Item Pick List', {
	view_detail: function(frm, cdt, cdn){
		let d = locals[cdt][cdn];

		if (d.sales_order_item){
			view_pick_list_details({
				frm:frm,
				item_code: d.item,
				sales_order: d.sales_order,
				sales_order_item: d.sales_order_item,
				qty: d.qty,
				real_qty: d.real_qty,
				company: frm.doc.company,
				customer: frm.doc.customer,
				idx: d.idx,
				picked_qty: d.picked_qty,
				batch_no: d.batch_no,
				delivered_qty: d.delivered_qty,
				delivered_real_qty: d.delivered_real_qty,
				wastage_qty: d.wastage_qty,
				doctype: cdt,
				name: cdn,
				packing_type: d.packing_type 
			});
		}
	},
	qty: function(frm, cdt, cdn){
		let d = locals[cdt][cdn]
		frappe.model.set_value(cdt, cdn, 'real_qty', d.qty);
		frm.refresh_field('sales_order_item')
	}
});

frappe.ui.form.on('Pick List Item', {
	qty: function(frm ,cdt, cdn){
		let d = locals[cdt][cdn];
		let sales_order_item = d.sales_order_item;
		frm.events.check_qty(frm, cdt, cdn)
		let remaining_qty = 0;
		let qty = 0;
		frm.doc.locations.forEach(function(item, idx){
			if (item.sales_order_item === sales_order_item){
				qty = qty + item.qty
				frappe.model.set_value(item.doctype, item.name, 'remaining_qty', d.so_qty - d.picked_qty - qty)
			}
		});
		frm.refresh_field('locations');
	},
	batch_no: function(frm ,cdt, cdn){
		let d = locals[cdt][cdn];
		frm.events.check_qty(frm, cdt, cdn);
	},
	update_item: function(frm, cdt, cdn){
		let d = locals[cdt][cdn];
		let so_date = d.date || (d.sales_order && locals["Sales Order"] && locals["Sales Order"][d.sales_order] ? locals["Sales Order"][d.sales_order].transaction_date : null) || (frm && frm.doc ? (frm.doc.transaction_date || frm.doc.posting_date) : null) || frappe.datetime.nowdate();
		select_items({frm:frm, item_code: d.item_code, sales_order: d.sales_order, sales_order_item: d.sales_order_item, so_qty: d.so_qty, company: frm.doc.company, customer: d.customer, date: so_date, delivery_date: d.delivery_date, picked_qty: d.picked_qty, so_real_qty: d.so_real_qty, remaining_to_pick: (d.so_qty - d.picked_qty - (d.so_delivered_without_pick || 0)), batch_no: d.batch_no, qty: d.qty, packaging_type: d.packing_type, so_picked_percent: d.so_picked_percent, idx: d.idx, delivered_without_pick: d.so_delivered_without_pick, conversion_factor: d.conversion_factor || 1.0, uom: d.uom, stock_uom: d.stock_uom});
	},
	customer: function(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (row.customer) {
			frappe.db.get_value('Customer', row.customer, 'customer_name')
				.then(r => {
					if (r.message) {
						frappe.model.set_value(cdt, cdn, 'customer_name', r.message.customer_name);
					}
				});
		}
	}
});

const select_items = (args) => {
	// no manual ?v= here: frappe.assets.extn() would read "v=..." as the extension and fail
	// ("r is not a function"); frappe.require already appends ?v=<build version> itself
	frappe.require("assets/ceramic/js/utils/item_selector.js", function() {
		new ItemSelector(args)
	})
}

const view_pick_list_details = (args) => {
	frappe.require("assets/ceramic/js/utils/view_pick_list_details.js", function() {
		new pickListItem(args)
	})
}

frappe.ui.form.on('Picked Sales Orders', {
	'unpick_item': (frm, cdt, cdn) => {
		let d = locals[cdt][cdn]

		frappe.call({
			method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
			args: {
				'sales_order': d.sales_order,
				'sales_order_item': d.sales_order_item,
				'pick_list': d.pick_list,
				'pick_list_item': d.pick_list_item,
				'unpick_qty': d.unpick_qty || 0
			},
			callback: function(r){
				frappe.msgprint(r.message);
				frm.events.get_item_qty(frm);

				if (d.sales_order == frm.sales_order){
					frm.events.get_item_qty('update_items');
				}
			}
		})
	}
});

frappe.ui.keys.add_shortcut({
	shortcut: 'ctrl+i',
    action: function(e) { 
		console.log("Control I Trigger")
		e.preventDefault();	
		if (!cur_dialog){
			const current_doc = $('.data-row.editable-row').parent().attr("data-name");
			
			// const current_doc = $('.grid-row').parent().attr('data-name');
			const d = locals["Pick List Item"][current_doc];
			let so_date = d.date || (d.sales_order && locals["Sales Order"] && locals["Sales Order"][d.sales_order] ? locals["Sales Order"][d.sales_order].transaction_date : null) || (cur_frm && cur_frm.doc ? (cur_frm.doc.transaction_date || cur_frm.doc.posting_date) : null) || frappe.datetime.nowdate();
			select_items({
				frm:cur_frm,
				item_code: d.item_code,
				sales_order: d.sales_order,
				sales_order_item: d.sales_order_item,
				so_qty: d.so_qty,
				company: cur_frm.doc.company,
				customer: d.customer,
				date: so_date, 
				delivery_date:d.delivery_date,
				picked_qty: d.picked_qty,
				so_real_qty: d.so_real_qty,
				remaining_to_pick: (d.so_qty - d.picked_qty - (d.so_delivered_without_pick || 0)),
				batch_no: d.batch_no,
				qty: d.qty,
				packaging_type: d.packing_type,
				so_picked_percent: d.so_picked_percent,
				idx: d.idx,
				conversion_factor: d.conversion_factor || 1.0,
				uom: d.uom,
				stock_uom: d.stock_uom
			});
		}
	},
	page: this.page,
    description: __('Select Lot from warehouse'),
    ignore_inputs: true,
});

frappe.ui.keys.add_shortcut({
	shortcut: 'ctrl+d',
	// only in the lot dialog of a Pick List, so the browser keeps the key elsewhere
	condition: () => cur_frm?.doctype === "Pick List" && cur_dialog?.fields_dict?.idx,
    action: function(e){ 
		e.preventDefault();

		if (cur_dialog){	
		
			// const current_doc = $('.data-row.editable-row').parent().attr("data-name");
			// var d = locals["Pick List Item"][current_doc];
			let next = cint(cur_dialog.fields_dict.idx.value) + 1
			let next_locations = cur_frm.doc.locations[next - 1]
			if (next_locations){
				// cur_frm.get_field('items').grid.get_field("item_code").'$input'.focus()
				// cur_dialog.cancel();
				// NewV16: v16 dialogs no longer use btn-primary btn-sm; click the open dialog's own primary (Add) button
				cur_dialog.get_primary_btn().trigger("click")
				var d = locals[next_locations.doctype][next_locations.name];
				let so_date = d.date || (d.sales_order && locals["Sales Order"] && locals["Sales Order"][d.sales_order] ? locals["Sales Order"][d.sales_order].transaction_date : null) || (cur_frm && cur_frm.doc ? (cur_frm.doc.transaction_date || cur_frm.doc.posting_date) : null) || frappe.datetime.nowdate();
				select_items({
					frm:cur_frm,
					item_code: d.item_code,
					sales_order: d.sales_order,
					sales_order_item: d.sales_order_item,
					so_qty: d.so_qty,
					company: cur_frm.doc.company,
					customer: d.customer,
					date: so_date,
					delivery_date: d.delivery_date,
					picked_qty: d.picked_qty,
					so_real_qty: d.so_real_qty,
					remaining_to_pick: (d.so_qty - d.picked_qty - (d.so_delivered_without_pick || 0)),
					batch_no: d.batch_no,
					qty: d.qty,
					packaging_type: d.packing_type,
					so_picked_percent: d.so_picked_percent,
					idx: d.idx,
					conversion_factor: d.conversion_factor || 1.0,
					uom: d.uom,
					stock_uom: d.stock_uom
				});
			}
		}
	},
	page: this.page,
    description: __('Select Lot from warehouse'),
    ignore_inputs: true,
});

frappe.ui.keys.add_shortcut({
	shortcut: 'ctrl+u',
	// only in the lot dialog of a Pick List, so the browser keeps the key elsewhere
	condition: () => cur_frm?.doctype === "Pick List" && cur_dialog?.fields_dict?.idx,
    action: function(e){ 
		e.preventDefault();

		if (cur_dialog){	
		
			// const current_doc = $('.data-row.editable-row').parent().attr("data-name");
			// var d = locals["Pick List Item"][current_doc];
			let previous = cint(cur_dialog.fields_dict.idx.value) - 1
			let previous_locations = cur_frm.doc.locations[previous - 1]
			if (previous_locations){
				// cur_frm.get_field('items').grid.get_field("item_code").'$input'.focus()
				// cur_dialog.cancel();
				// NewV16: v16 dialogs no longer use btn-primary btn-sm; click the open dialog's own primary (Add) button
				cur_dialog.get_primary_btn().trigger("click")
				var d = locals[previous_locations.doctype][previous_locations.name];
				let so_date = d.date || (d.sales_order && locals["Sales Order"] && locals["Sales Order"][d.sales_order] ? locals["Sales Order"][d.sales_order].transaction_date : null) || (cur_frm && cur_frm.doc ? (cur_frm.doc.transaction_date || cur_frm.doc.posting_date) : null) || frappe.datetime.nowdate();
				select_items({
					frm:cur_frm,
					item_code: d.item_code,
					sales_order: d.sales_order,
					sales_order_item: d.sales_order_item,
					so_qty: d.so_qty,
					company: cur_frm.doc.company,
					customer: d.customer,
					date: so_date,
					delivery_date: d.delivery_date,
					picked_qty: d.picked_qty,
					so_real_qty: d.so_real_qty,
					remaining_to_pick: (d.so_qty - d.picked_qty - (d.delivered_real_qty || 0)),
					batch_no: d.batch_no,
					qty: d.qty,
					packaging_type: d.packing_type,
					so_picked_percent: d.so_picked_percent,
					idx: d.idx,
					conversion_factor: d.conversion_factor || 1.0,
					uom: d.uom,
					stock_uom: d.stock_uom
				});
			}
		}
	},
	page: this.page,
    description: __('Select Lot from warehouse'),
    ignore_inputs: true,
});