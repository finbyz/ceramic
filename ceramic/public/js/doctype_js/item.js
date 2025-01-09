if (cur_frm.fields_dict.item_series) {
    cur_frm.fields_dict.item_series.get_query = function(doc) {
        return {
            filters: {
                "authority": "Authorized",
            }
        };
    };
}

if (cur_frm.fields_dict.billing_item) {
    cur_frm.fields_dict.billing_item.get_query = function(doc) {
        return {
            filters: {
                "is_stock_item": 0
            }
        };
    };
}
frappe.ui.form.on('Item', {
	refresh(frm) {
		// your code here
	}
});