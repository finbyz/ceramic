import frappe
from frappe import _
from erpnext.stock.doctype.batch.batch import make_batch
from erpnext.stock.serial_batch_bundle import SerialBatchCreation

original_create_batch = SerialBatchCreation.create_batch


def custom_create_batch(self):
	"""
	Ceramic override for SerialBatchCreation.create_batch:
	Ensures mandatory Ceramic fields (lot_no, packing_type) are extracted from
	the voucher detail row and populated, or reuses an existing matching batch.
	"""
	# Standard rejected entry handling
	if hasattr(self, "is_rejected") and self.is_rejected:
		bundle = frappe.db.get_value(
			"Serial and Batch Bundle",
			{
				"voucher_no": self.voucher_no,
				"voucher_type": self.voucher_type,
				"voucher_detail_no": self.voucher_detail_no,
				"is_rejected": 0,
				"docstatus": 1,
				"is_cancelled": 0,
			},
			"name",
		)
		if bundle:
			if batch_no := frappe.db.get_value(
				"Serial and Batch Entry", {"parent": bundle}, "batch_no"
			):
				return batch_no

	voucher_type = self.get("voucher_type")
	voucher_no = self.get("voucher_no")
	voucher_detail_no = self.get("voucher_detail_no")
	item_code = self.get("item_code")

	lot_no = None
	packing_type = None

	# Determine child doctype based on voucher_type
	detail_doctype = None
	if voucher_type == "Stock Entry":
		detail_doctype = "Stock Entry Detail"
	elif voucher_type == "Purchase Receipt":
		detail_doctype = "Purchase Receipt Item"
	elif voucher_type == "Purchase Invoice":
		detail_doctype = "Purchase Invoice Item"
	elif voucher_type == "Subcontracting Receipt":
		detail_doctype = "Subcontracting Receipt Item"

	if detail_doctype and voucher_detail_no and frappe.db.exists(detail_doctype, voucher_detail_no):
		detail_data = frappe.db.get_value(
			detail_doctype,
			voucher_detail_no,
			["lot_no", "packing_type"],
			as_dict=True,
		)
		if detail_data:
			lot_no = detail_data.get("lot_no")
			packing_type = detail_data.get("packing_type")

	# If not found via detail_no, attempt to find in voucher lines matching item_code
	if not (lot_no and packing_type) and detail_doctype and voucher_no:
		detail_data = frappe.db.get_value(
			detail_doctype,
			{"parent": voucher_no, "item_code": item_code},
			["lot_no", "packing_type"],
			as_dict=True,
		)
		if detail_data:
			lot_no = lot_no or detail_data.get("lot_no")
			packing_type = packing_type or detail_data.get("packing_type")

	# If lot_no and packing_type are found, check if a matching batch already exists
	if lot_no and packing_type and item_code:
		from ceramic.query import get_batch
		existing_batch = get_batch({
			"item_code": item_code,
			"lot_no": lot_no,
			"packing_type": packing_type,
		})
		if existing_batch:
			return existing_batch

	# Create new batch with Ceramic fields populated
	batch_kwargs = {
		"item": item_code,
		"reference_doctype": voucher_type,
		"reference_name": voucher_no,
	}
	if lot_no:
		batch_kwargs["lot_no"] = lot_no
	if packing_type:
		batch_kwargs["packing_type"] = packing_type

	return make_batch(frappe._dict(batch_kwargs))

