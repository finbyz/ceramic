

window.SalespersonFilterUtils = {

    /**
     * Call this inside onload of any report.
     * Automatically handles SP restriction + party filter.
     */
    applyOnload: function (report) {
        const current_user = frappe.session.user;

        frappe.call({
            method: "ceramic.api.get_salesperson_permissions",
            callback: function (r) {
                const permissions = r.message || [];
                console.log(permissions.length)
                if (permissions.length > 0) {
                    const allowed_sps = permissions.map(p => p.for_value);

                    // Store on report object
                    report._allowed_salespersons = allowed_sps;
                    report._is_salesperson_restricted = true;

                    // Make party required
                    let primary_customer = report.get_filter("primary_customer")
                    const party_filter = report.get_filter("party")
                    if (party_filter) {
                        party_filter.df.reqd = 1;
                        party_filter.df.get_query = function () {
                            return {
                                query: "ceramic.salesperson_permission.get_parties_for_salesperson",
                                filters: { salespersons: allowed_sps },
                            };
                        };
                        party_filter.refresh();
                    }


                    if (primary_customer) {
                        primary_customer.df.reqd = 1;
                        primary_customer.df.get_query = function () {
                            return {
                                query: "ceramic.salesperson_permission.get_parties_for_salesperson",
                                filters: { salespersons: allowed_sps },
                            };
                        };
                        primary_customer.refresh();
                    }

                    frappe.show_alert({
                        message: __("Access restricted. Please <b>select a Party</b> to view the report."),
                        indicator: "blue",
                    }, 8);

                } else {
                    report._is_salesperson_restricted = false;
                }
            },
        });
        frappe.query_report.refresh();
    },
};

