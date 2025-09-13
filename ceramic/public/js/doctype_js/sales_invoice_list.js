frappe.listview_settings['Sales Invoice'] = {
    onload(listview) {
        listview.page.add_action_item(__('Create Test Invoices'), function () {
            const selected = listview.get_checked_items();
            if (!selected.length) {
                frappe.msgprint(__('Please select at least one Sales Invoice'));
                return;
            }

            const source_names = selected.map(d => d.name);

            frappe.call({
                method: "ceramic.ceramic.doc_events.sales_invoice.create_test_invoices",
                args: { source_names: JSON.stringify(source_names) },
                callback: function (r) {
                    const res = r.message || {};
                    const created = res.created || [];
                    const skipped = res.skipped || [];

                    if (created.length) {
                        frappe.msgprint(__('Created Test Invoices: {0}', [created.join(', ')]));
                    }
                    if (skipped.length) {
                        frappe.msgprint(skipped
                            .map(s => `Skipped ${s.source}: ${s.reason}`)
                            .join('<br>'));
                    }

                    if (!created.length && !skipped.length) {
                        frappe.msgprint(__('No test invoices created.'));
                    }

                    listview.refresh();
                }
            });
        });
    }
};
