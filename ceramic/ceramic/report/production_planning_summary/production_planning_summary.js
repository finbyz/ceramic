// Copyright (c) 2016, Finbyz and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Production Planning Summary"] = {
	"filters": [
		{
			fieldname:"company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1
		},
		{
			fieldname:"item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group"
		},
		{
			fieldname:"item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
			get_query: function() {
				var item_group = frappe.query_report.get_filter_value('item_group')
				if (item_group){
					return {
						doctype: "Item",
						filters: {
							"item_group": item_group,
							"is_item_series": 0
						}
					}
				} else {
					return {
						doctype: "Item",
						filters: {
							"is_item_series": 0
						}
					}
				}
			}
		},
		// {
		// 	fieldname:"packing_type",
		// 	label: __("Packing Type"),
		// 	fieldtype: "Link",
		// 	options: "Packing Type",
		// },
		{
			fieldname:"order_priority",
			label: __("Order Priority"),
			fieldtype: "Int",
		},
		{
			"fieldname":"opening_date",
			"label": __("Sales Order Date"),
			"fieldtype": "DateRange"
		},
		{
			"fieldname":"date",
			"label": __("Delivery Date Upto"),
			"fieldtype": "Date"
		},
		{
			"fieldname":"sales_head",
			"label": __("Sales Head"),
			"fieldtype": "Link",
			options: "Sales Person"
		},
		{
			fieldname:"customer_group",
			label: __("Customer Group"),
			fieldtype: "Link",
			options: "Customer Group"
		},
		{
			fieldname:"show_locked_qty",
			label: __("Show Locked Qty"),
			fieldtype: "Check",
		},
		{
			fieldname:"include_manufacturing_plans",
			label: __("Include Manufacturing Plans"),
			fieldtype: "Check",
		},
		{
			fieldname:"show_customer_group",
			label: __("Show Customer Group"),
			fieldtype: "Check",
		},
		{
			fieldname:"include_only_locked_so",
			label: __("Include only Locked SO"),
			fieldtype: "Check",
		}
	]
};

function showItemDetails(btn,filters) {
    var itemCode = $(btn).data('item-code');
	var itemGroup = $(btn).data('item-group');
	var packingtype = $(btn).data('packing-type');

    frappe.call({
        method: "ceramic.api.get_item_details",
        args: {
            item_code: itemCode,
			filters:filters
        },
        callback: function(response) {
            let array_list = response.message;

            let tableHtml = `
                <div style="overflow-x: auto; max-width: 90%;">
                    <table class="table table-bordered" style="width: 800px; max-width: 100%;">
                        <thead>
                            <tr>
                                <th>SO</th>
                                <th>SO Date</th>
                                <th>Delivery Date</th>
                                <th>Title</th>
                                <th>Qty</th>
                                <th>Picked Qty</th>
                                <th>Delivered Qty</th>
                                <th>Packing Type</th>
                                <th>%picked</th>
                            </tr>
                        </thead>
                        <tbody>
            `;

            for (let item of array_list) {
                console.log("Item:", item);
                tableHtml += `
                    <tr>
                        <td><a href="https://erp.millenniumtiles.com/app/sales-order/${item.so}" target="_blank">${item.so}</a></td>
                        <td>${item.so_date}</td>
                        <td>${item.delivery_date}</td>
                        <td>${item.title}</td>
                        <td>${item.qty}</td>
                        <td>${item.picked_qty}</td>
                        <td>${item.delivered_qty}</td>
                        <td>${item.packing_type}</td>
                        <td>${item.percentage}</td>
                    </tr>
                `;
            }

            tableHtml += `
                        </tbody>
                    </table>
                </div>
            `;
            let message = frappe.template.compile(tableHtml)({ 'data':"ak" });
            // let d = frappe.msgprint(message, '', () => {
            //     // Add event listener to links after the dialog is rendered
            //     let links = d.msg_area.find('a');
            //     links.on('click', (event) => {
            //         event.preventDefault();
            //         window.open(event.target.href, '_blank');
            //     });
            // });
			frappe.msgprint({
				message: message,
				title:`"itemCode" : ${itemCode}<br> "itemGroup" : ${itemGroup}<br> "packingtype" : ${packingtype}`,
				wide: true
			});
			setTimeout(function () {$(".modal-content").css("width", "155%");}, 250)
        }
    });
}

// v16: report scripts run inside new Function(), so inline onclick handlers need to be global
window.showItemDetails = showItemDetails;
