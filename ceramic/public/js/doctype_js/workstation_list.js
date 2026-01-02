frappe.listview_settings["Workstation"] = {
    refresh: function (listview) {
        // Fix: Added parentheses around the condition
        if (frappe.session.user === "Administrator") {
            return;
        }

        if (frappe.user_roles.includes("Manufacturing Dashboard User")) {
            // 1. Hide the entire list of documents
            listview.$page.find('.layout-main-section').hide();

            // 2. Show a custom message
            if (!$('.no-permission-msg').length) {
                listview.$page.find('.page-content').append(`
                    <div class="no-permission-msg" style="text-align: center; margin-top: 100px;">
                        <div class="indicator red" style="font-size: 1.5em; margin-bottom: 10px;"></div>
                        <h3>Access Restricted</h3>
                        <p>You are authorized to view the Dashboard only.</p>
                    </div>
                `);
            }

            // 3. Hide the 'New' button and filter area
            listview.$page.find('.primary-action').hide();
            listview.$page.find('.filter-area').hide();

            // Optional: Hide the sidebar to prevent navigation back to the list
            listview.$page.find('.layout-side-section').hide();
        }
    }
}