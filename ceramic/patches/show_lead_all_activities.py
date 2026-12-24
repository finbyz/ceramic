import frappe


def execute():
	# ERPNext moves a Lead's Activity timeline into the "All Activities" section. A Property Setter made on the
	# site hid that section, so calls (and the "Spoke About" pencil from doctype_js/lead.js) never showed.
	name = "Lead-all_activities_section-hidden"
	if frappe.db.exists("Property Setter", name):
		frappe.delete_doc("Property Setter", name, ignore_permissions=True)
		frappe.clear_cache(doctype="Lead")
