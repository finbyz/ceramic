// Copyright (c) 2020, Finbyz and contributors
// For license information, please see license.txt

frappe.ui.form.on('Tile Item Creation Tool', {
	setup: function(frm) {
		frm.set_query("default_warehouse", "item_defaults", function(doc, cdt, cdn) {
			let d = locals[cdt][cdn];
			return { filters: { "is_group": 0, "company": d.company } };
		});
		frm.set_query("item_series", function() {
			return { filters: { 'is_item_series': 1 } };
		});
		frm.set_query("item_group", function() {
			return { filters: { 'is_group': 0 } };
		});
	},
	refresh: function(frm){
		// NewV16: skip when Item Group is empty, otherwise the server throws "Please Enter Item Group" on every refresh and the pop-up blocks selecting it
		if (frm.doc.__islocal && frm.doc.item_group){
			frappe.call({
				method: "ceramic.ceramic.doctype.tile_item_creation_tool.tile_item_creation_tool.get_tile_quality",
				args:{
                  "item_group":frm.doc.item_group
				},
				callback: function(r){
					if (r.message) {
						frm.doc.tile_quality = [];

						$.each(r.message, function(index, value){
							var row = frm.add_child('tile_quality');
							frappe.model.set_value(row.doctype, row.name, 'tile_quality', value);
						});

						frm.refresh_field('tile_quality');
					}
				}
			});
		}

		if (frm.doc.docstatus == 1 && frm.doc.item_series) {
			frm.add_custom_button(__("Change Design"), function () {
				var dialog = new frappe.ui.Dialog({
					title: __("Change Item Design Name"),
					fields: [
						{
							"fieldtype": "Data", "label": __("Old Item Design"), "fieldname": "old_item_design",
							"reqd": 1, "default": frm.doc.item_design, 'read_only': 1
						},
						{
							"fieldtype": "Data", "label": __("New Item Design"), "fieldname": "new_item_design",
							"reqd": 1
						},
						
					]
				});
				
				dialog.show();
				
				dialog.set_primary_action(__("Done"), function () {
					var values = dialog.get_values();
					frappe.call({
						method: "ceramic.ceramic.doctype.tile_item_creation_tool.tile_item_creation_tool.change_item_design",
						args: {
							'doc': frm.doc.name,
							'new_value': values.new_item_design
						},
						callback: function (r) {
							if (r.message) {
								frappe.set_route("Form", frm.doc.doctype, r.message[0]);
							}
						}
					})
					dialog.hide();
				});
			})
		
		}
	},

	item_group: function(frm){
		if (frm.doc.__islocal) {
			if (frm.doc.is_item_series) {
				frm.doc.item_name = frm.doc.item_design
			}
			else {	
				frm.doc.item_name = frm.doc.item_design + '-' + frm.doc.item_group_name
			}
			if (frm.doc.__islocal){
				frappe.call({
					method: "ceramic.ceramic.doctype.tile_item_creation_tool.tile_item_creation_tool.get_tile_quality",
					args:{
					  "item_group":frm.doc.item_group
					},
					callback: function(r){
						if (r.message) {
							frm.doc.tile_quality = [];
	
							$.each(r.message, function(index, value){
								var row = frm.add_child('tile_quality');
								frappe.model.set_value(row.doctype, row.name, 'tile_quality', value);
							});
	
							frm.refresh_field('tile_quality');
						}
						else{
							frm.doc.tile_quality = [];
						}
					}
				});
			}
		}
	},

	item_design: function(frm){
		if (frm.doc.__islocal) {
			if (frm.doc.is_item_series) {
				frm.doc.item_name = frm.doc.item_design
			}
			else {	
				frm.doc.item_name = frm.doc.item_design + '-' + frm.doc.item_group_name
			}
		}
	},	
	// image:function(frm){
	// 	if (frm.doc.image){
	// 	frappe.db.set_value("Tile Item Creation Tool",frm.doc.name,"image",frm.doc.image)
	// 	frm.refresh();
	// }
	// 	else{
	// 		frm.refresh();
	// 	}
	// },
	// cover_image:function(frm){
	// 	if (frm.doc.cover_image){
	// 	frappe.db.set_value("Tile Item Creation Tool",frm.doc.name,"cover_image",frm.doc.cover_image)
	// 	frm.refresh();
	// 	}
	// 	else{
	// 		frm.refresh();
	// 	}
	// },
	// default_production_price: function(frm) {
	// 	$.each(frm.doc.tile_quality || [], function(i, d) {
	// 		d.production_price = frm.doc.default_production_price;
	// 	});
	// 	refresh_field("tile_quality");
	// },
});