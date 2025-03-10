frappe.pages['powerbi-on-erp-north'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'PowerBi on erp-North 2 Zone Sales',
		single_column: true
	});
}
$(document).ready(function() {
    // Create the iframe element
    var iframe = $('<iframe>', {
        title: 'deep',
        width: '1900',
        height: '1300',
        src: "https://app.powerbi.com/view?r=eyJrIjoiZDBkZGUwNmUtZDJkOC00ZmMzLWFjZjUtODQ1M2I5OGVmZjE3IiwidCI6IjE5NGIwOGM3LThlYjEtNGI5YS1hMDlhLTA1MzZiZDNmZTk0ZSJ9",
        frameborder: '0',
        allowfullscreen: true
    });
    // Append the iframe to the layout-main-section
    $('.layout-main-section').append(iframe);
});