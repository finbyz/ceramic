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
    }
});
