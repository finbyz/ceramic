import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, get_datetime, get_link_to_form, getdate, now, nowdate
from erpnext.stock.stock_ledger import (get_future_sle_with_negative_qty, is_negative_with_precision, get_future_sle_with_negative_batch_qty)


from erpnext.stock import stock_ledger as _stock_ledger
from erpnext.stock.stock_ledger import NegativeStockError  # NewV16: use core class so core except-blocks catch it

if not hasattr(_stock_ledger, "_ceramic_core_validate_negative_qty_in_future_sle"):
	_stock_ledger._ceramic_core_validate_negative_qty_in_future_sle = _stock_ledger.validate_negative_qty_in_future_sle
_core_validate_negative_qty_in_future_sle = _stock_ledger._ceramic_core_validate_negative_qty_in_future_sle

def validate_negative_qty_in_future_sle(args, allow_negative_stock=False):
	# NewV16: wrap v16 core instead of a v15 copy. Ceramic rule kept: a Company with
	# "allow_negative_stock" ticked skips the check. A caller that passes
	# allow_negative_stock=True (Landed Cost Voucher, Repost Item Valuation) is respected,
	# and v16 checks (reserved stock, batch qty, Stock Reconciliation bundles) still run.
	allow_negative_stock = allow_negative_stock or cint(
		frappe.db.get_value("Company", args.company, "allow_negative_stock")
	)
	return _core_validate_negative_qty_in_future_sle(args, allow_negative_stock)


