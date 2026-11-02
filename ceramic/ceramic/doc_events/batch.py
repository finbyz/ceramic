import frappe
from frappe import _
from frappe.model.naming import make_autoname
from erpnext.accounts.utils import get_fiscal_year
from erpnext.stock.doctype.batch.batch import Batch
from erpnext.stock.doctype.batch.batch import (
	batch_uses_naming_series,
	get_name_from_hash,
	_get_batch_prefix,
	_make_naming_series_key,
)
from frappe.utils.jinja import render_template
from frappe.utils import getdate



def get_fiscal(date):
	fy = get_fiscal_year(date)[0]
	fiscal = frappe.db.get_value("Fiscal Year", fy, "fiscal")

	return fiscal if fiscal else fy.split("-")[0][2:] + fy.split("-")[1][2:]


def populate_missing_ceramic_fields(self):
	"""Populate lot_no and packing_type from reference voucher if missing"""
	if (
		(not self.get("lot_no") or not self.get("packing_type"))
		and self.get("reference_doctype")
		and self.get("reference_name")
	):
		ref_dt = self.reference_doctype
		ref_dn = self.reference_name
		detail_doctype = None
		if ref_dt == "Stock Entry":
			detail_doctype = "Stock Entry Detail"
		elif ref_dt == "Purchase Receipt":
			detail_doctype = "Purchase Receipt Item"
		elif ref_dt == "Purchase Invoice":
			detail_doctype = "Purchase Invoice Item"
		elif ref_dt == "Subcontracting Receipt":
			detail_doctype = "Subcontracting Receipt Item"

		if detail_doctype:
			filters = {"parent": ref_dn}
			if self.get("item"):
				filters["item_code"] = self.item
			row = frappe.db.get_value(
				detail_doctype, filters, ["lot_no", "packing_type"], as_dict=True
			)
			if row:
				if not self.get("lot_no") and row.get("lot_no"):
					self.lot_no = row.get("lot_no")
				if not self.get("packing_type") and row.get("packing_type"):
					self.packing_type = row.get("packing_type")


def batch_before_name(self, method=None):
	populate_missing_ceramic_fields(self)
	Batch.autoname = override_batch_autoname


def batch_before_validate(self, method=None):
	populate_missing_ceramic_fields(self)


def override_batch_autoname(self):
	"""Generate random ID for batch if not specified"""
	if not self.batch_id:
		create_new_batch, batch_number_series = frappe.db.get_value(
			"Item", self.item, ["create_new_batch", "batch_number_series"]
		)

		if create_new_batch:
			if self.lot_no and batch_number_series:
				self.batch_id = make_autoname(self.lot_no + batch_number_series)
			elif batch_number_series and not self.lot_no:
				self.batch_id = make_autoname(batch_number_series)
			elif batch_uses_naming_series():
				self.batch_id = get_name_from_naming_series(self)
			else:
				self.batch_id = get_name_from_hash()
		else:
			frappe.throw(_("Batch ID is mandatory"), frappe.MandatoryError)

	date = self.get("manufacturing_date") or getdate()
	fiscal = get_fiscal(date)

	self.batch_id = self.batch_id.replace("fiscal", fiscal)
	self.name = self.batch_id


def get_name_from_naming_series(self):
	"""
	Get a name generated for a Batch from the Batch's naming series.
	:return: The string that was generated.
	"""
	naming_series_prefix = _get_batch_prefix()
	# validate_template(naming_series_prefix)
	naming_series_prefix = render_template(str(naming_series_prefix), self.__dict__)
	key = _make_naming_series_key(naming_series_prefix)
	if self.lot_no:
		name = make_autoname(self.lot_no + key)
	else:
		name = make_autoname(key)
	return name
