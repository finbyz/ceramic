// frappe.pages['company-vs-item'].on_page_load = function(wrapper) {
// 	var page = frappe.ui.make_app_page({
// 		parent: wrapper,
// 		title: 'None',
// 		single_column: true
// 	});
// }
frappe.pages['company-vs-item'].on_page_load = function(wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: 'Company Vs Items',
        single_column: true
    });
    
    function appendIframe() {
        // Create a container div to control iframe positioning
        var container = $('<div>', {
            css: {
                position: 'relative',
                width: '1900px',
                height: '700px',
                overflow: 'hidden'
            }
        });
        
        var iframe = $('<iframe>', {
            title: 'Power BI Report',
            width: '1900',
            height: '700', // Made slightly taller to account for shift
            src: "https://app.powerbi.com/view?r=eyJrIjoiN2QxNWNiZmYtYWU3NS00YzUyLWFmMjEtYTJiZGMwMjkzMTVkIiwidCI6IjE5NGIwOGM3LThlYjEtNGI5YS1hMDlhLTA1MzZiZDNmZTk0ZSJ9&pageName=ReportSection0876db1bb06dcca18076",
            frameborder: '0',
            allowfullscreen: true,
            css: {
                position: 'absolute',
                bottom: '-30px', // Shift iframe bottom to hide logo bar
                left: '0'
            }
        });
        
        container.append(iframe);
        $('.layout-main-section').append(container);
    }
    
    appendIframe();
};

