frappe.ui.form.on('Journal Entry', {
    onload: function(frm){
        if (frappe.user_roles.includes('Local Admin')) {
            frm.set_df_property("user_remark", "allow_on_submit", 1);
        } else {
            frm.set_df_property("user_remark", "allow_on_submit", 0);
        }
    },
    before_save: function(frm){
        if (frm.doc.company && frm.doc.accounts){
            frm.doc.accounts.forEach(function(row){
                if(!row.cost_center){
                    frappe.db.get_value("Company",frm.doc.company,"cost_center",function(r){
					    frappe.model.set_value(row.doctype,row.name,"cost_center",r.cost_center)
					})
                }
            })
        }
    },
    refresh: function(frm) {
        if (frm.doc.docstatus == 1) {
            cur_frm.add_custom_button(__('Journal Entry Testing'), function() {
                frm.events.make_journal_entry_test(frm);
            }, __('Create'));
        }
    },

    make_journal_entry_test: function(frm) {
        frappe.call({
            method: "ceramic.ceramic.doc_events.journal_entry.create_journal_entry_test",
            args: {
                source_name: frm.doc.name
            },
            callback: function(r) {
                if (!r.exc && r.message && r.message.name) {
                    const je_name = r.message.name;
                    console.log("Testing Journal Entry", je_name);
                    frappe.show_alert({
                        message: __('Journal Entry {0} created successfully! Redirecting...', [je_name]),
                        title: __('Journal Entry Created'),
                        indicator: 'green'
                    });

                    setTimeout(() => {
                        frappe.set_route('Form', 'Journal Entry', je_name);
                    }, 1500); 
                }
            }
        });
    }
})