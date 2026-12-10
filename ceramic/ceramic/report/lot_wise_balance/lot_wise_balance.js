// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

frappe.query_reports["Lot-Wise Balance"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"width": "80",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"width": "80",
			"default": frappe.datetime.get_today(),
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"width": "80",
			"default": frappe.datetime.get_today()
		},
		{
			"fieldname": "item_group",
			"label": __("Item Group"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				//if (!frappe.query_report.item_group) return;
				return frappe.db.get_link_options('Item Group', text)
			},
			"change": function () {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "tile_quality",
			"label": __("Tile Qulaity"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				//if (!frappe.query_report.item_group) return;
				return frappe.db.get_link_options('Tile Quality', text)
			},
			"change": function () {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "packing_type",
			"label": __("Packing Type"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				//if (!frappe.query_report.item_group) return;
				return frappe.db.get_link_options('Packing Type', text)
			},
			"change": function () {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "not_in_packing_type",
			"label": __("Not in Packing Type"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				return frappe.db.get_link_options('Packing Type', text)
			},
			"change": function () {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "item_code",
			"label": __("Item Code"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				//if (!frappe.query_report.item_group) return;
				return frappe.db.get_link_options('Item', text, filters = { 'is_item_series': 0, 'has_batch_no': 1 })
			},
			"change": function () {
				frappe.query_report.refresh();
			},

			// "get_query": function() {
			// 	var item_group = frappe.query_report.get_filter_value('item_group')
			// 	if (item_group){
			// 		return {
			// 			doctype: "Item",
			// 			filters: {
			// 				"item_group": item_group,
			// 				"is_item_series": 0
			// 			}
			// 		}
			// 	} else {
			// 		return {
			// 			doctype: "Item",
			// 			filters: {
			// 				"is_item_series": 0
			// 			}
			// 		}
			// 	}
			// }
		},
		{
			"fieldname": "not_in_item_code",
			"label": __("Not in Item Code"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				//if (!frappe.query_report.item_group) return;
				return frappe.db.get_link_options('Item', text, filters = { 'is_item_series': 0, 'has_batch_no': 1 })
			},
			"change": function () {
				frappe.query_report.refresh();
			},
		},
		{
			"fieldname": "print_with_picked_qty",
			"label": __("Print With Picked Qty"),
			"fieldtype": "Check",
			"options": "Tile Quality",
		},
		{
			"fieldname": "print_with_unlocked_qty",
			"label": __("Print With Unlocked Qty"),
			"fieldtype": "Check",
		},
		{
			"fieldname": "sales_order",
			"label": __("Sales Order"),
			"fieldtype": "Link",
			"options": "Sales Order",
			"get_query": function() {
				var company = frappe.query_report.get_filter_value('company');
				return {
					"doctype": "Sales Order",
					"filters": {
						"company": ['in', company],
						"docstatus": 1,
						"per_delivered": ['!=', 100],
						"status": ['not in', ('Draft', 'Submitted', 'Closed')]
					}
				}
			}
		},
		{
			// NewV16: restored from v14, the "Not in Packing Type" filter was missing
			"fieldname": "not_in_packing_type",
			"label": __("Not in Packing Type"),
			"fieldtype": "MultiSelectList",
			"get_data": function (text) {
				return frappe.db.get_link_options('Packing Type', text)
			},
			"change": function () {
				frappe.query_report.refresh();
			},
		},
		{
			"fieldname": "warehouse",
			"label": __("Show Warehouse"),
			"fieldtype": "Check"
		},
		{
			"fieldname": "show_location",
			"label": __("Show Location"),
			"fieldtype": "Check"
		},
		{
			// NewV16: restored from v14, the "Group Item Qty" filter was missing
			"fieldname": "group_item_qty",
			"label": __("Group Item Qty"),
			"fieldtype": "Check"
		},
	]
}


function get_picked_item_details(item_code, batch_no, company, from_date, to_date, bal_qty, total_picked_qty, total_remaining_qty, lot_no) {
	let template = `
		<table class="table table-borderless" style="border: 0 !important; font-size:95%;">
			<tr style="border: 0 !important;">
				<td style="border: 0 !important;"><b>Lot No: </b> {{ data[0]['lot_no'] }}</td>
				<td style="border: 0 !important;"><b>Picked Qty: </b> {{ data[0]['total_picked_qty'] }}</td>
			</tr>
			<tr style="border: 0 !important;">
				<td style="border: 0 !important;"><b>Qty: </b> {{ data[0]['bal_qty'] }}</td>
				<td style="border: 0 !important;"><b>Available Qty: </b> {{ data[0]['total_remaining_qty'] }}</td>
			</tr>
			<tr style="border: 0 !important;">
				<td style="border: 0 !important;"></td>
				<td style="border: 0 !important;"><b>Unlocked Qty: </b>{{ data[data.length-1].unlocked_qty }} </td>
			</tr>
		</table>
		{% if data[0]['customer'] %}
		<table class="table table-bordered" style="margin: 0; font-size:80%; width:700px;align:center">
			<thead>
				<th>{{ __("Customer") }}</th>
				<th>{{ __("Lock Pick Qty") }}</th>
				<th>{{ __("Sales Order") }}</th>
				<th>{{ __("Delivery Date") }}</th>
				<th>{{ __("Pick List") }}</th>
				<th>{{ __("% Picked") }}</th>
				<th>{{ __("Picked") }}</th>
				<th>{{ __("Unpick Qty") }}</th>
				<th></th>
			</thead>
			<tbody>
				
				{% for (let row of data ) { %}
				
					<tr class="{{ __(row['pick_list_item']) }}">
						<td>{{ __(row['customer']) }}</td>
						<td>{{ __(row['lock_picked_qty']) }}</td>
						<td>{{ __(row['sales_order_link']) }}</td>
						<td>{{ __(row['date']) }}</td>
						<td>{{ __(row['pick_list_link']) }}</td>
						<td>{{ __(frappe.format(row['per_picked'], {'fieldtype': 'Percent'})) }}</td>
						<td>{{ __(row['picked_qty']) }}</td>
						<td><input type="float"  min="0" onkeypress="return (event.charCode == 8 || event.charCode == 0) ? null : event.charCode >= 48 && event.charCode <= 57" style="width:30px" id="{{ row['pick_list_item'] }}"></input></td>
						<td><button style="margin-left:5px;border:none;color: #fff; background-color: red; padding: 3px 5px;border-radius: 5px;" type="button" sales-order="{{ __(row['sales_order']) }}" sales-order-item="{{ __(row['sales_order_item']) }}" pick-list="{{ __(row['pick_list']) }}" pick-list-item="{{ __(row['pick_list_item']) }}" onClick=remove_picked_item_lot_wise(this.getAttribute("sales-order"),this.getAttribute("sales-order-item"),this.getAttribute("pick-list"),this.getAttribute("pick-list-item"),document.getElementById("{{ row['pick_list_item'] }}").value)>Unpick</button></td>
					</tr>
				{% } %}
			</tbody>
		</table>
		{% endif %}`;

	// docudocument.getElementById("demo").innerHTML = item_code;

	frappe.call({
		method: "ceramic.api.get_picked_item",
		args: {
			item_code: item_code,
			batch_no: batch_no,
			from_date: from_date,
			to_date: to_date,
			company: company,
			bal_qty: bal_qty,
			total_picked_qty: total_picked_qty,
			total_remaining_qty: total_remaining_qty,
			lot_no: lot_no
		},
		callback: function (r) {
			let message = frappe.template.compile(template)({ 'data': r.message });
			frappe.msgprint({
				message: message,
				title: "Lot-Wise Balance Details : " + item_code,
				wide: true
			});
			setTimeout(function () {$(".modal-content").css("width", "129%");}, 250)
		}
	})
}

function remove_picked_item_lot_wise(sales_order, sales_order_item, pick_list, pick_list_item, unpick_qty) {
	frappe.call({
		method: "ceramic.ceramic.doc_events.pick_list.unpick_item",
		args: {
			sales_order: sales_order,
			sales_order_item: sales_order_item,
			pick_list: pick_list,
			pick_list_item: pick_list_item,
			unpick_qty:unpick_qty
		},
		callback: function (r) {
			if(r.message){
				$(".modal").modal('hide');
				setTimeout(function(){frappe.msgprint(r.message)}, 500);
			}
			$('.' + pick_list_item).hide()
		}
	})
}

function new_qty_details(company, item_code, item_group, balance_qty, warehouse, buying_unit_price, batch_no, lot_no, packing_type) {
	let dialog = new frappe.ui.Dialog({
		title: __("Change Qty: {0}", [item_code]),
		fields: [
			{
				fieldname: "company",
				label: __("Company"),
				fieldtype: "Link",
				options: "Company",
				default: company,
				read_only: 1
			},
			{
				fieldname: "warehouse",
				label: __("Warehouse"),
				fieldtype: "Link",
				options: "Warehouse",
				default: warehouse,
				read_only: 1
			},
			{
				fieldname: "col_break_1",
				fieldtype: "Column Break"
			},
			{
				fieldname: "item_group",
				label: __("Item Group"),
				fieldtype: "Data",
				default: item_group,
				read_only: 1
			},
			{
				fieldname: "balance_qty",
				label: __("Available Qty"),
				fieldtype: "Float",
				default: flt(balance_qty),
				read_only: 1
			},
			{
				fieldname: "sec_break_1",
				fieldtype: "Section Break"
			},
			{
				fieldname: "batch_no",
				label: __("Batch"),
				fieldtype: "Link",
				options: "Batch",
				default: batch_no,
				read_only: 1
			},
			{
				fieldname: "lot_no",
				label: __("Lot"),
				fieldtype: "Data",
				default: lot_no,
				read_only: 1
			},
			{
				fieldname: "col_break_2",
				fieldtype: "Column Break"
			},
			{
				fieldname: "date",
				label: __("Date"),
				fieldtype: "Date",
				default: frappe.datetime.get_today(),
				reqd: 1
			},
			{
				fieldname: "time",
				label: __("Time"),
				fieldtype: "Time",
				default: frappe.datetime.now_time(),
				reqd: 1
			},
			{
				fieldname: "sec_break_2",
				fieldtype: "Section Break"
			},
			{
				fieldname: "new_qty",
				label: __("New Qty"),
				fieldtype: "Float",
				reqd: 1
			}
		],
		primary_action_label: __("Create Stock Entry"),
		primary_action: function (values) {
			if (values.new_qty === undefined || values.new_qty === null || values.new_qty === "") {
				frappe.msgprint(__("Please enter New Qty"));
				return;
			}
			if (flt(values.new_qty) < 0) {
				frappe.msgprint(__("Please Don't Enter Negative Qty"));
				return;
			}
			if (flt(values.new_qty) === flt(balance_qty)) {
				frappe.msgprint(__("No quantity difference found"));
				return;
			}
			dialog.hide();
			create_stock_entry(company, warehouse, item_code, balance_qty, buying_unit_price, values.new_qty, values.date, values.time, batch_no, lot_no, packing_type);
		}
	});
	dialog.show();
}

function create_stock_entry(company, warehouse, item_code, balance_qty, buying_unit_price, new_qty, date, time, batch_no, lot_no, packing_type) {

	if (flt(new_qty) < 0) {
		frappe.throw(__("Please Don't Enter Negative Qty"));
		return;
	}

	frappe.call({
		method: "ceramic.ceramic.report.lot_wise_balance.lot_wise_balance.create_stock_entry",
		args: {
			company: company,
			warehouse: warehouse,
			item_code: item_code,
			balance_qty: balance_qty,
			buying_unit_price: buying_unit_price,
			new_qty: new_qty,
			date: date || frappe.datetime.get_today(),
			time: time || frappe.datetime.now_time(),
			batch_no: batch_no,
			lot_no: lot_no,
			packing_type: packing_type
		},
		freeze: true,
		freeze_message: __("<b>Creating Stock Entry...</b>"),
		callback: function (r) {
			if (r.message) {
				frappe.msgprint(__("Stock Entry Created: {0}", [r.message]));

				// 🔥 OPEN IN NEW TAB
				window.open(`/app/stock-entry/${r.message}`, "_blank");
				if (frappe.query_report) {
					frappe.query_report.refresh();
				}
			}
		}
	});
}


function change_location(item_code, batch_no, current_location) {
    frappe.prompt([
        {'fieldname': 'new_location', 'fieldtype': 'Data', 'label': 'New Location', 'reqd': 1, 'default': current_location}
    ],
    function(values){
        frappe.call({
            method: 'ceramic.ceramic.report.lot_wise_balance.lot_wise_balance.update_batch_location',
            args: {
                'item_code': item_code,
                'batch_no': batch_no,
                'new_location': values.new_location
            },
            callback: function(r) {
                if(r.message) {
                    frappe.show_alert({message: __('Location updated successfully'), indicator: 'green'});
                    // frappe.query_report.refresh();
                }
            }
        });
    },
    'Change Location',
    'Update'
    )
}

window.new_qty_details = new_qty_details;
window.create_stock_entry = create_stock_entry;
window.get_picked_item_details = get_picked_item_details;
window.remove_picked_item_lot_wise = remove_picked_item_lot_wise;
window.change_location = change_location;

frappe.query_reports["Lot-Wise Balance"].new_qty_details = new_qty_details;
frappe.query_reports["Lot-Wise Balance"].create_stock_entry = create_stock_entry;
frappe.query_reports["Lot-Wise Balance"].get_picked_item_details = get_picked_item_details;
frappe.query_reports["Lot-Wise Balance"].remove_picked_item_lot_wise = remove_picked_item_lot_wise;
frappe.query_reports["Lot-Wise Balance"].change_location = change_location;
