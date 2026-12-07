import frappe
from frappe.utils import flt


def execute(dry_run=False):
	"""NewV16: ceramic's unpick lowered Pick List Item.qty to 0 but left stock_qty / picked_qty behind.
	v16 core reads those two fields, so it still counted the unpicked qty as picked and blocked new Pick Lists.
	Only rows that are fully unpicked (qty = 0 and not delivered) are corrected. Rows where picked_qty is
	greater than 0 and differs from qty for other reasons are not touched, they need a manual look.
	"""
	rows = frappe.db.sql(
		"""
		SELECT name, parent, sales_order, sales_order_item
		FROM `tabPick List Item`
		WHERE docstatus = 1 AND qty = 0 AND IFNULL(delivered_qty, 0) = 0
		AND (IFNULL(picked_qty, 0) > 0 OR IFNULL(stock_qty, 0) > 0)
		""",
		as_dict=True,
	)
	print(f"{len(rows)} fully unpicked Pick List Item rows to correct (dry_run={dry_run})")
	if dry_run:
		return rows

	for r in rows:
		frappe.db.set_value("Pick List Item", r.name, {"stock_qty": 0, "picked_qty": 0}, update_modified=False)

	# Sales Order Item.picked_qty is not touched: ceramic's unpick already reduced it when the qty was unpicked.
	frappe.db.commit()
	print(f"corrected {len(rows)} rows")
