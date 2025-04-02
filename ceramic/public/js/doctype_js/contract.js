frappe.ui.form.on('Contract', {
    setup: function (frm) {
        frm.set_query('authorised', function () {
            console.log("Setting query for authorised field");
            if (frm.doc.party_name) {
                return {
                    query: "ceramic.ceramic.doc_events.contract.get_authorised_contacts",
                    filters: {
                        party_name: frm.doc.party_name
                    }
                };
            }
        });
        frm.set_query('signee', function () {
            console.log("Setting query for signee field");
            if (frm.doc.party_name) {
                return {
                    query: 'frappe.contacts.doctype.contact.contact.contact_query',
                    filters: {
                        link_doctype: frm.doc.party_type,
                        link_name: frm.doc.party_name
                    }
                };
            }
        });
        frm.fields_dict['contract_cheque_number_for_security'].grid.get_field('bank_name').get_query = function() {
           
            return {
                filters:{
                    party : frm.doc.party_name
                }
            };
         };
    },
    refresh: function(frm) {
        frm.fields_dict['contract_cheque_number_for_security'].grid.get_field('bank_name').get_query = function(doc, cdt, cdn) {
            return {
                filters: {
                    party: frm.doc.party_name
                }
            };
        };
    },
    party_type: function(frm) {
        // Reset fields when changing party_type
        frm.set_value("party_name", "");
        frm.set_value("customer_name", "");
        frm.set_value("state", "");
    },

    party_name: function(frm) {
        if (!frm.doc.party_name) {
            frm.set_value("customer_name", "");
            frm.set_value("state", "");
        } else {
            if (frm.doc.party_type) {
                // Call backend function to fetch state
                frappe.call({
                    method: "ceramic.ceramic.doc_events.contract.get_party_state",
                    args: {
                        party_type: frm.doc.party_type,
                        party_name: frm.doc.party_name
                    },
                    callback: function(r) {
                        if (r.message) {
                            frm.set_value("state", r.message);
                        }
                    }
                });

                // Fetch customer/supplier name and set it in the customer_name field
                let doctype = frm.doc.party_type === "Customer" ? "Customer" : "Supplier";
                let fieldname = frm.doc.party_type === "Customer" ? "customer_name" : "supplier_name";

                frappe.db.get_value(doctype, frm.doc.party_name, fieldname, function(value) {
                    if (value) {
                        frm.set_value("customer_name", value[fieldname]);
                    }
                });
            }
        }
    }
});
