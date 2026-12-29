import frappe

# hidden or free text fields, fetched from other records: nothing searches or links by them
FIELDS = ("contract_no", "area_sales_manager_mo_no")


def execute():
	"""Make room in tabSales Invoice, whose text columns nearly fill MariaDB's row limit of 65,535 bytes.

	India Compliance's migrate step create_custom_fields #84 adds two more columns and failed with error 1118,
	"Row size too large". A text column takes about 12 bytes of the limit, a varchar(140) 562. Values are kept.

	This runs before the model sync, so before that step. The columns are changed directly, not with updatedb():
	that adds missing columns first, so it would fail again on a site where the migrate stopped half way.
	"""
	columns = [
		f for f in FIELDS
		if frappe.db.has_column("Sales Invoice", f)
		and frappe.db.get_column_type("Sales Invoice", f).lower().startswith("varchar")
	]
	if columns:
		# one statement, since each one rewrites the whole table
		frappe.db.sql_ddl("ALTER TABLE `tabSales Invoice` " + ", ".join(f"MODIFY `{f}` text" for f in columns))

	for f in FIELDS:
		name = f"Sales Invoice-{f}"
		if frappe.db.get_value("Custom Field", name, "fieldtype") == "Data":
			frappe.db.set_value("Custom Field", name, "fieldtype", "Small Text")
	frappe.clear_cache(doctype="Sales Invoice")

	add_missing_gst_columns()


def add_missing_gst_columns():
	"""Finish the step that error 1118 stopped. It had saved its Custom Fields already, for every DocType, but not
	all their columns, and it skips fields that exist when it runs again. Does nothing on other sites."""
	fields = frappe.get_all(
		"Custom Field", filters={"module": "GST India", "is_virtual": 0}, fields=["dt", "fieldname", "fieldtype"]
	)
	doctypes = {
		f.dt for f in fields
		if f.fieldtype in frappe.db.type_map
		and frappe.db.table_exists(f.dt)
		and not frappe.db.has_column(f.dt, f.fieldname)
	}
	for doctype in sorted(doctypes):
		frappe.clear_cache(doctype=doctype)
		frappe.db.updatedb(doctype)
