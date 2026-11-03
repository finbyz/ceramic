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


def validate_item(self):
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
