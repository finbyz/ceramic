# NewV16: wrapped in execute() so that importing this module (e.g. via /api/method/<module>.x,
# which imports before the whitelist check) no longer runs it. Run on purpose with:
#   bench --site <site> execute ceramic.patches.default_user.execute

import frappe


def execute():
	doc = frappe.new_doc("Custom Field")
	doc.dt = "User"
	doc.label = "Default User"
	doc.insert_after = "enabled"
	doc.fieldtype = "Check"
	doc.insert(ignore_permissions=True)
