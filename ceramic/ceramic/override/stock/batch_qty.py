"""Batch qty fix for ceramic on ERPNext v16.

ERPNext v16 counts batch stock as bundle entries plus legacy SLEs whose batch_no is set,
assuming only pre-bundle SLEs carry batch_no. Ceramic's Stock Ledger Entry hooks copy
the bundle's batch into batch_no (ceramic reports read sle.batch_no), so those entries
were counted twice and batches showed less (often 0) stock in Pick List / Delivery Note.

get_stock_ledgers_batches below is the core function with one extra condition; it is
patched into erpnext's serial_and_batch_bundle module from ceramic.hooks.
Re-copy it from core if erpnext changes that function.
"""

import frappe
from frappe.query_builder.functions import IfNull, Sum
from frappe.utils import today


def get_stock_ledgers_batches(kwargs):
	"""Copy of erpnext v16 get_stock_ledgers_batches that skips SLEs with a
	Serial and Batch Bundle (see module docstring)."""
	stock_ledger_entry = frappe.qb.DocType("Stock Ledger Entry")
	batch_table = frappe.qb.DocType("Batch")

	query = (
		frappe.qb.from_(stock_ledger_entry)
		.inner_join(batch_table)
		.on(stock_ledger_entry.batch_no == batch_table.name)
		.select(
			stock_ledger_entry.warehouse,
			stock_ledger_entry.item_code,
			Sum(stock_ledger_entry.actual_qty).as_("qty"),
			stock_ledger_entry.batch_no,
			batch_table.expiry_date,
		)
		.where((stock_ledger_entry.is_cancelled == 0) & (stock_ledger_entry.batch_no.isnotnull()))
		# ceramic: SLEs that have a bundle are already counted from the bundle, even when
		# ceramic's SLE hook has copied the batch into batch_no as well
		.where(IfNull(stock_ledger_entry.serial_and_batch_bundle, "") == "")
		.groupby(stock_ledger_entry.batch_no, stock_ledger_entry.warehouse)
	)

	if kwargs.get("company"):
		query = query.where(stock_ledger_entry.company == kwargs.get("company"))

	for field in ["warehouse", "item_code", "batch_no"]:
		if not kwargs.get(field):
			continue

		if isinstance(kwargs.get(field), list):
			query = query.where(stock_ledger_entry[field].isin(kwargs.get(field)))
		else:
			query = query.where(stock_ledger_entry[field] == kwargs.get(field))

	if not kwargs.get("for_stock_levels"):
		query = query.where((batch_table.expiry_date >= today()) | (batch_table.expiry_date.isnull()))

	if kwargs.get("posting_datetime"):
		timestamp_condition = stock_ledger_entry.posting_datetime <= kwargs.posting_datetime

		if kwargs.get("creation"):
			timestamp_condition = stock_ledger_entry.posting_datetime < kwargs.posting_datetime

			timestamp_condition |= (stock_ledger_entry.posting_datetime == kwargs.posting_datetime) & (
				stock_ledger_entry.creation < kwargs.creation
			)

		query = query.where(timestamp_condition)

	if kwargs.get("ignore_voucher_nos"):
		query = query.where(stock_ledger_entry.voucher_no.notin(kwargs.get("ignore_voucher_nos")))

	if kwargs.based_on == "LIFO":
		query = query.orderby(batch_table.creation, order=frappe.qb.desc)
	elif kwargs.based_on == "Expiry":
		query = query.orderby(batch_table.expiry_date)
	else:
		query = query.orderby(batch_table.creation)

	data = query.run(as_dict=True)
	batches = {}
	for d in data:
		key = (d.batch_no, d.warehouse)
		if key not in batches:
			batches[key] = d
		else:
			batches[key].qty += d.qty

	return batches
