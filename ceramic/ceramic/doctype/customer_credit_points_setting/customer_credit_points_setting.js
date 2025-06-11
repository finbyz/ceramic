// Copyright (c) 2025, Finbyz and contributors
// For license information, please see license.txt

frappe.ui.form.on('Customer Credit Points Setting', {
    // create_payment_entry_discount: function(frm) {
    //     frappe.call({
    //         method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.payment_entry_patch',
    //         callback: function(r) {
    //             if (r.message && r.message.length) {
    //                 frappe.msgprint(__('✅ Created CCP Entries:<br>' + r.message.map(d => `🔹 ${d}`).join('<br>')));
    //             } else {
    //                 frappe.msgprint(__('⚠️ No new CCP entries created.'));
    //             }
    //         }
    //     });
    // },
    create_payment_entry_discount: function (frm) {
    frappe.call({
        method: 'frappe.client.get',
        args: {
            doctype: 'Customer Credit Points Setting',
            name: 'Customer Credit Points Setting'
        },
        callback: function (res) {
            const settings = res.message;
            

            let d = new frappe.ui.Dialog({
                title: 'Generate Payment Entry Discounts',
                fields: [
                    {
                        label: 'From Date',
                        fieldname: 'payment_from_date',
                        fieldtype: 'Date',
                        
                    },
                    {
                        label: 'To Date',
                        fieldname: 'payment_to_date',
                        fieldtype: 'Date',
                        
                    },
                    {
                        label: 'Customer',
                        fieldname: 'payment_customer',
                        fieldtype: 'Link',
                        options: 'Customer',
                        reqd: 0
                    }
                ],
                primary_action_label: 'Generate',
                primary_action(values) {
                    if (!values.payment_from_date || !values.payment_to_date) {
                        frappe.msgprint(__('Please select both Payment From Date and Payment To Date.'));
                        return;
                    }

                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.payment_entry_patch',
                        args: {
                            from_date: values.payment_from_date,
                            to_date: values.payment_to_date,
                            customer: values.payment_customer
                        },
                        callback: function (r) {
                            if (r.message && r.message.length) {
                                frappe.msgprint(__('✅ Created CCP Entries:<br>' + r.message.map(d => `🔹 ${d}`).join('<br>')));
                            } else {
                                frappe.msgprint(__('⚠️ No new CCP entries created.'));
                            }
                        }
                    });

                    d.hide();
                },
                secondary_action_label: 'Remove',
                secondary_action() {
                    const values = d.get_values();

                    if (!values || !values.payment_from_date || !values.payment_to_date) {
                        frappe.msgprint(__('Please fill required fields for deletion.'));
                        return;
                    }

                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.delete_payment_entry_ccp',
                        args: {
                            payment_from_date: values.payment_from_date,
                            payment_to_date: values.payment_to_date,
                            payment_customer: values.payment_customer
                        },
                        callback: function (r) {
                            if (r.message && r.message.length) {
                                frappe.msgprint(__('🗑️ Deleted Payment Discount CCP Entries:<br>' + r.message.map(d => `❌ ${d}`).join('<br>')));
                            } else {
                                frappe.msgprint(__('⚠️ No Payment Discount CCP entries found for deletion.'));
                            }
                        }
                    });

                    d.hide();
                }
            })
            d.show();
        }
    });
},

create_turnover_entries: function (frm) {
    frappe.call({
        method: 'frappe.client.get',
        args: {
            doctype: 'Customer Credit Points Setting',
            name: 'Customer Credit Points Setting'
        },
        callback: function (res) {
            const settings = res.message;

            let d = new frappe.ui.Dialog({
                title: 'Generate Turnover CCP Entries',
                fields: [
                    {
                        label: 'From Date',
                        fieldname: 'from_date',
                        fieldtype: 'Date',
                    },
                    {
                        label: 'To Date',
                        fieldname: 'to_date',
                        fieldtype: 'Date',
                    },
                    {
                        label: 'Customer',
                        fieldname: 'customer',
                        fieldtype: 'Link',
                        options: 'Customer',
                        reqd: 0
                    },
                    {
                        label: 'Posting Date',
                        fieldname: 'posting_date',
                        fieldtype: 'Date',
                        default: frappe.datetime.get_today()
                    }
                ],
                primary_action_label: 'Generate',
                primary_action(values) {
                    if (!values.from_date || !values.to_date || !values.posting_date) {
                        frappe.msgprint(__('Please fill all required fields.'));
                        return;
                    }

                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.turnover_based_discounts',
                        args: {
                            from_date: values.from_date,
                            to_date: values.to_date,
                            customer: values.customer,
                            posting_date: values.posting_date
                        },
                        callback: function (r) {
                            if (r.message && r.message.length) {
                                frappe.msgprint(__('✅ Created Turnover CCP Entries:<br>' + r.message.map(d => `🔹 ${d}`).join('<br>')));
                            } else {
                                frappe.msgprint(__('⚠️ No turnover CCP entries created.'));
                            }
                        }
                    });

                    d.hide();
                },
                secondary_action_label: 'Remove',
                secondary_action() {
                    const values = d.get_values();

                    if (!values || !values.from_date || !values.to_date) {
                        frappe.msgprint(__('Please fill required fields for deletion.'));
                        return;
                    }

                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.delete_turnover_ccp',
                        args: {
                            from_date: values.from_date,
                            to_date: values.to_date,
                            customer: values.customer
                        },
                        callback: function (r) {
                            if (r.message && r.message.length) {
                                frappe.msgprint(__('🗑️ Deleted Turnover CCP Entries:<br>' + r.message.map(d => `❌ ${d}`).join('<br>')));
                            } else {
                                frappe.msgprint(__('⚠️ No Turnover CCP entries found for deletion.'));
                            }
                        }
                    });

                    d.hide();
                }
            });

            d.show();
        }
    });
},
// credit_note_redeem_point: function (frm) {
//     frappe.call({
//         method: 'frappe.client.get',
//         args: {
//             doctype: 'Customer Credit Points Setting',
//             name: 'Customer Credit Points Setting'
//         },
//         callback: function (res) {
//             const settings = res.message;

//             let d = new frappe.ui.Dialog({
//                 title: 'Generate Sales Invoice Redeem Point',
//                 fields: [
//                     {
//                         label: 'From Date',
//                         fieldname: 'payment_from_date',
//                         fieldtype: 'Date',
//                     },
//                     {
//                         label: 'To Date',
//                         fieldname: 'payment_to_date',
//                         fieldtype: 'Date',
//                     },
//                     {
//                         label: 'Customer',
//                         fieldname: 'payment_customer',
//                         fieldtype: 'Link',
//                         options: 'Customer',
//                         reqd: 0
//                     },
//                     {
//                         label: 'Sales Invoice',
//                         fieldname: 'sales_invoice',
//                         fieldtype: 'Link',
//                         options: 'Sales Invoice',
//                         reqd: 0
//                     }
//                 ],
//                 primary_action_label: 'Generate',
//                 primary_action(values) {
//                     if (!values.payment_from_date || !values.payment_to_date) {
//                         frappe.msgprint(__('Please select both Payment From Date and Payment To Date.'));
//                         return;
//                     }

//                     frappe.call({
//                         method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.generate_redeem_credit_points',
//                         args: values,
//                         callback: function (r) {
//                             if (r.message) {
//                                 frappe.msgprint(r.message);
//                             }
//                         }
//                     });

//                     d.hide();
//                 },
//                 secondary_action_label: 'Remove',
//                 secondary_action() {
//                     const values = d.get_values();

//                     if (!values || !values.payment_from_date || !values.payment_to_date) {
//                         frappe.msgprint(__('Please fill required fields for deletion.'));
//                         return;
//                     }

//                     frappe.call({
//                         method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.delete_redeem_credit_points',
//                         args: values,
//                         callback: function (r) {
//                             if (r.message) {
//                                 frappe.msgprint(r.message);
//                             }
//                         }
//                     });

//                     d.hide();
//                 }
//             });
//             d.show();
//         }
//     });
// }
credit_note_redeem_point: function (frm) {
    frappe.call({
        method: 'frappe.client.get',
        args: {
            doctype: 'Customer Credit Points Setting',
            name: 'Customer Credit Points Setting'
        },
        callback: function (res) {
            let d = new frappe.ui.Dialog({
                title: 'Generate / Delete Redeem CCP',
                fields: [
                    { label: 'From Date', fieldname: 'payment_from_date', fieldtype: 'Date' },
                    { label: 'To Date', fieldname: 'payment_to_date', fieldtype: 'Date' },
                    { label: 'Customer', fieldname: 'payment_customer', fieldtype: 'Link', options: 'Customer' },
                    { label: 'Sales Invoice', fieldname: 'sales_invoice', fieldtype: 'Link', options: 'Sales Invoice' }
                ],
                primary_action_label: 'Generate',
                primary_action(values) {
                    if (!values.payment_from_date || !values.payment_to_date) {
                        frappe.msgprint(__('Please select both Payment From Date and Payment To Date.'));
                        return;
                    }
                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.generate_redeem_credit_points',
                        args: values,
                        callback: function (r) {
                            if (r.message) {
                                if (r.message.created && r.message.created.length) {
                                    frappe.msgprint({
                                        title: __('Created CCPs'),
                                        message: r.message.created.join(', '),
                                        indicator: 'green'
                                    });
                                } else {
                                    frappe.msgprint(r.message.message);
                                }
                            }
                        }
                    });
                    d.hide();
                },
                secondary_action_label: 'Delete',
                secondary_action() {
                    const values = d.get_values();
                    if (!values || !values.payment_from_date || !values.payment_to_date) {
                        frappe.msgprint(__('Please fill required fields for deletion.'));
                        return;
                    }
                    frappe.call({
                        method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.delete_redeem_credit_points',
                        args: values,
                        callback: function (r) {
                            if (r.message) {
                                if (r.message.deleted && r.message.deleted.length) {
                                    frappe.msgprint({
                                        title: __('Deleted CCPs'),
                                        message: r.message.deleted.join(', '),
                                        indicator: 'red'
                                    });
                                } else {
                                    frappe.msgprint(r.message.message);
                                }
                            }
                        }
                    });
                    d.hide();
                }
            });
            d.show();
        }
    });
}



    // create_turnover_entries: function(frm) {
    //     frappe.call({
    //         method: 'ceramic.ceramic.doctype.customer_credit_points.customer_credit_points.turnover_based_discounts',
    //         callback: function(r) {
    //             if (r.message && r.message.length) {
    //                 frappe.msgprint(__('✅ Created Turnover CCP Entries:<br>' + r.message.map(d => `🔹 ${d}`).join('<br>')));
    //             } else {
    //                 frappe.msgprint(__('⚠️ No turnover CCP entries created.'));
    //             }
    //         }
    //     });
    // },
	
});