// Ensure we don't override existing ERPNext settings
frappe.listview_settings['Sales Invoice'] = 
    frappe.listview_settings['Sales Invoice'] || {};

(function () {

    const existing_onload = frappe.listview_settings['Sales Invoice'].onload;

    frappe.listview_settings['Sales Invoice'].onload = function (listview) {

        // Call original ERPNext onload (VERY IMPORTANT)
        if (existing_onload) {
            existing_onload(listview);
        }

        // Add Custom Action Button
        listview.page.add_action_item(__('Create Test Invoices'), function () {

            const selected = listview.get_checked_items();

            if (!selected.length) {
                frappe.msgprint(__('Please select at least one Sales Invoice'));
                return;
            }

            const source_names = selected.map(d => d.name);

            frappe.call({
                method: "ceramic.ceramic.doc_events.sales_invoice.create_test_invoices",
                args: {
                    source_names: source_names
                },
                freeze: true,
                freeze_message: __("Creating Test Invoices..."),
                callback: function (r) {

                    const res = r.message || {};
                    const created = res.created || [];
                    const skipped = res.skipped || [];

                    if (created.length) {
                        frappe.msgprint({
                            title: __('Success'),
                            message: __('Created Test Invoices: {0}', [created.join(', ')]),
                            indicator: 'green'
                        });
                    }

                    if (skipped.length) {
                        frappe.msgprint({
                            title: __('Skipped'),
                            message: skipped
                                .map(s => `Skipped ${s.source}: ${s.reason}`)
                                .join('<br>'),
                            indicator: 'orange'
                        });
                    }

                    if (!created.length && !skipped.length) {
                        frappe.msgprint(__('No test invoices created.'));
                    }

                    listview.refresh();
                }
            });

        });
    };

})();