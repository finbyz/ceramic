#stock_ledger_entry

import frappe
from frappe import _
from erpnext.controllers.item_variant import ItemTemplateCannotHaveStock


def before_insert(self, method=None):
	set_batch_from_bundle_or_voucher(self)


def on_submit_sle(self, method=None):
	if not self.batch_no and self.serial_and_batch_bundle:
		batch_no = frappe.db.get_value(
			"Serial and Batch Entry",
			{"parent": self.serial_and_batch_bundle},
			"batch_no",
		)
		if batch_no:
			self.db_set("batch_no", batch_no)


def set_batch_from_bundle_or_voucher(self):
	if not self.batch_no:
		if self.serial_and_batch_bundle:
			batch_no = frappe.db.get_value(
				"Serial and Batch Entry",
				{"parent": self.serial_and_batch_bundle},
				"batch_no",
			)
			if batch_no:
				self.batch_no = batch_no

		if not self.batch_no and self.voucher_type and self.voucher_detail_no:
			detail_dt = {
				"Stock Entry": "Stock Entry Detail",
				"Purchase Receipt": "Purchase Receipt Item",
				"Purchase Invoice": "Purchase Invoice Item",
				"Delivery Note": "Delivery Note Item",
				"Sales Invoice": "Sales Invoice Item",
				"Subcontracting Receipt": "Subcontracting Receipt Item",
			}.get(self.voucher_type)
			if detail_dt and frappe.db.exists(detail_dt, self.voucher_detail_no):
				self.batch_no = frappe.db.get_value(
					detail_dt, self.voucher_detail_no, "batch_no"
				)


def validate_item(self, method=None):
	set_batch_from_bundle_or_voucher(self)

	item_det = frappe.db.sql(
		"""select name, item_name, has_batch_no, docstatus,
		is_stock_item, has_variants, stock_uom, create_new_batch
		from tabItem where name=%s""",
		self.item_code,
		as_dict=True,
	)

	if not item_det:
		frappe.throw(_("Item {0} not found").format(self.item_code))

	item_det = item_det[0]

	if item_det.is_stock_item != 1:
		frappe.throw(_("Item {0} must be a stock Item").format(self.item_code))

	# check if batch number is valid
	if item_det.has_batch_no == 1:
		batch_item = (
			self.item_code
			if self.item_code == item_det.item_name
			else self.item_code
		)
		if not self.batch_no:
			frappe.throw(_("Batch number is mandatory for Item {0}").format(batch_item))
		elif not frappe.db.get_value("Batch", {"item": self.item_code, "name": self.batch_no}):
			frappe.throw(
				_("{0} is not a valid Batch Number for Item {1}").format(self.batch_no, batch_item)
			)

	elif item_det.has_batch_no == 0 and self.batch_no and self.is_cancelled == 0:
		frappe.throw(_("The Item {0} cannot have Batch").format(self.item_code))

	if item_det.has_variants:
		frappe.throw(
			_("Stock cannot exist for Item {0} since has variants").format(self.item_code),
			ItemTemplateCannotHaveStock,
		)

	self.stock_uom = item_det.stock_uom


def actual_amt_check(self, method=None):
	"""Check batch stock balance including picked qty. Throws if negative."""
	from frappe.utils import flt

	if not self.batch_no or self.get("allow_negative_stock"):
		return

	# NewV16: this runs on validate, before the entry is saved, so the sums below do not
	# include this entry's own qty. An incoming entry (for example the stock coming back
	# when a Delivery Note is cancelled) can only raise the balance, so skip it. Otherwise
	# the check counts the Pick List qty that v16 has already released but not the stock
	# returning, and blocks the cancel with a wrong negative balance.
	if flt(self.actual_qty) >= 0:
		return

	batch_bal_after_transaction = flt(frappe.db.sql(
		"""select sum(actual_qty)
		from `tabStock Ledger Entry`
		where warehouse=%s and item_code=%s and batch_no=%s""",
		(self.warehouse, self.item_code, self.batch_no),
	)[0][0])

	if batch_bal_after_transaction < 0:
		frappe.throw(
			_("Stock balance in Batch {0} will become negative {1} for Item {2} at Warehouse {3}").format(
				self.batch_no, batch_bal_after_transaction, self.item_code, self.warehouse
			)
		)

	batch_bal_without_warehouse = flt(frappe.db.sql(
		"""select sum(actual_qty)
		from `tabStock Ledger Entry`
		where item_code=%s and batch_no=%s""",
		(self.item_code, self.batch_no),
	)[0][0])

	picked_qty = flt(frappe.db.sql(
		"""select sum(qty - (delivered_qty + wastage_qty))
		from `tabPick List Item` as pli
		JOIN `tabPick List` as pl on pl.name = pli.parent
		where pli.item_code=%s and pli.batch_no=%s and pl.docstatus = 1""",
		(self.item_code, self.batch_no),
	)[0][0])

	if batch_bal_without_warehouse - picked_qty < 0:
		frappe.throw(
			_("Stock balance after Picked Qty in Batch {0} will become negative {1} for Item {2}").format(
				self.batch_no, (batch_bal_after_transaction - picked_qty), self.item_code
			)
		)
