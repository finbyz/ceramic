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
    }
})