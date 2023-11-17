#stock_ledger_entry

import frappe
from frappe import _

def validate_item(self):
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
		#Finbyz change to remove merge of item code and item name
		batch_item = (
			self.item_code
			if self.item_code == item_det.item_name
			else self.item_code
		)
		#Finbyz change End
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
