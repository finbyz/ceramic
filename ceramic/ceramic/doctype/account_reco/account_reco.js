// Copyright (c) 2020, Finbyz and contributors
// For license information, please see license.txt

frappe.ui.form.on('Account Reco', {
	setup: function(frm) {
		frm.set_query("account", function(doc) {
			return { filters: { "company": doc.company } };
		});
		frm.set_query("party", function(doc) {
			if (doc.party_type == 'Customer') {
				return { filters: { "is_primary_customer": 1, "disabled": 0 } };
			}
			return { filters: { "disabled": 0 } };
		});
	}
});
