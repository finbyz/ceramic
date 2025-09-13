frappe.listview_settings['Purchase Invoice'] = {
    onload: function(listview) {
        listview.page.add_action_item(__('Create Test Invoices'), function() {
            let selected = listview.get_checked_items();
            if (!selected.length) {
                frappe.msgprint(__('Please select at least one Purchase Invoice'));
                return;
            }

            let docnames = selected.map(d => d.name);

            frappe.call({
                method: "ceramic.ceramic.doc_events.purchase_invoice.create_test_purchase_invoices",
                args: { docnames: JSON.stringify(docnames) },
                callback: function(r) {
                    if (r.message && r.message.length) {
                        frappe.msgprint(__('Created Test Invoices: ') + r.message.join(', '));
                        listview.refresh();
                    } else {
                        frappe.msgprint(__('No test invoices created (maybe already exist or unauthorized).'));
                    }
                }
            });
        });
    }
};
