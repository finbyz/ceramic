"""Batch valuation fix for ceramic on ERPNext v16.

ERPNext v16 values an outgoing batch from its Serial and Batch Bundle entries plus the
legacy Stock Ledger Entries that carry batch_no (assumed to be pre-bundle entries only).
Ceramic's Stock Ledger Entry hooks copy the bundle's batch into batch_no on every SLE
(ceramic reports read sle.batch_no), so entries with a bundle were counted twice: once
from the bundle and once as a legacy SLE. Outgoing entries on batches with older stock
were then refused with "Batch No ... has negative stock" and valued from wrong totals.

The two methods below are copies of erpnext/stock/deprecated_serial_batch.py
(DeprecatedBatchNoValuation) with one extra condition: skip SLEs that have a bundle.
They are patched in from ceramic.hooks. Re-copy them if erpnext changes these methods.
"""

import datetime

import frappe
from frappe.query_builder.functions import IfNull, Sum
from frappe.utils import flt

from erpnext.stock.deprecated_serial_batch import has_legacy_batch_ledgers


def get_sle_for_batches(self):
	from erpnext.stock.utils import get_combine_datetime

	if not self.batchwise_valuation_batches or not has_legacy_batch_ledgers(
		tuple(sorted(self.batchwise_valuation_batches))
	):
		return []

	sle = frappe.qb.DocType("Stock Ledger Entry")

	timestamp_condition = None
	if self.sle.posting_datetime:
		posting_datetime = self.sle.posting_datetime
		if not self.sle.creation:
			posting_datetime = posting_datetime + datetime.timedelta(milliseconds=1)

		timestamp_condition = sle.posting_datetime < posting_datetime

		if self.sle.creation:
			timestamp_condition |= (sle.posting_datetime == posting_datetime) & (
				sle.creation < self.sle.creation
			)

	query = (
		frappe.qb.from_(sle)
		.select(
			sle.batch_no,
			Sum(sle.stock_value_difference).as_("batch_value"),
			Sum(sle.actual_qty).as_("batch_qty"),
		)
		.where(
			(sle.item_code == self.sle.item_code)
			& (sle.warehouse == self.sle.warehouse)
			& (sle.batch_no.isin(self.batchwise_valuation_batches))
			& (sle.batch_no.isnotnull())
			# ceramic: skip SLEs with a bundle, they are counted from the bundle already
			& (IfNull(sle.serial_and_batch_bundle, "") == "")
			& (sle.is_cancelled == 0)
		)
		.for_update()
		.groupby(sle.batch_no)
	)

	if timestamp_condition:
		query = query.where(timestamp_condition)

	if self.sle.name:
		query = query.where(sle.name != self.sle.name)

	if getattr(self, "stock_closing_from_datetime", None):
		query = query.where(sle.posting_datetime >= self.stock_closing_from_datetime)

	return query.run(as_dict=True)


def set_balance_value_from_sl_entries(self) -> None:
	from erpnext.stock.utils import get_combine_datetime

	if not has_legacy_batch_ledgers(tuple(sorted(self.non_batchwise_valuation_batches))):
		return

	sle = frappe.qb.DocType("Stock Ledger Entry")
	batch = frappe.qb.DocType("Batch")

	posting_datetime = self.sle.posting_datetime

	if not posting_datetime and self.sle.posting_date:
		posting_datetime = get_combine_datetime(self.sle.posting_date, self.sle.posting_time)

	if not self.sle.creation:
		posting_datetime = posting_datetime + datetime.timedelta(milliseconds=1)

	timestamp_condition = sle.posting_datetime < posting_datetime

	if self.sle.creation:
		timestamp_condition |= (sle.posting_datetime == posting_datetime) & (
			sle.creation < self.sle.creation
		)

	query = (
		frappe.qb.from_(sle)
		.inner_join(batch)
		.on(sle.batch_no == batch.name)
		.select(
			sle.batch_no,
			Sum(sle.actual_qty).as_("batch_qty"),
			Sum(sle.stock_value_difference).as_("batch_value"),
		)
		.where(
			(sle.item_code == self.sle.item_code)
			& (sle.warehouse == self.sle.warehouse)
			& (sle.batch_no.isnotnull())
			# ceramic: skip SLEs with a bundle, they are counted from the bundle already
			& (IfNull(sle.serial_and_batch_bundle, "") == "")
			& (sle.is_cancelled == 0)
			& (sle.batch_no.isin(self.non_batchwise_valuation_batches))
		)
		.for_update()
		.where(timestamp_condition)
		.groupby(sle.batch_no)
	)

	if self.sle.name:
		query = query.where(sle.name != self.sle.name)

	# Moving Average items with no Use Batch wise Valuation but want to use batch wise valuation
	moving_avg_item_non_batch_value = self.use_batch_pool_for_moving_average()
	if moving_avg_item_non_batch_value:
		query = query.where(batch.use_batchwise_valuation == 0)

	batch_data = query.run(as_dict=True)
	for d in batch_data:
		self.available_qty[d.batch_no] += flt(d.batch_qty)
		if moving_avg_item_non_batch_value:
			self.non_batchwise_balance_qty[d.batch_no] += flt(d.batch_qty)
			self.non_batchwise_balance_value[d.batch_no] += flt(d.batch_value)

	if moving_avg_item_non_batch_value:
		return

	for d in batch_data:
		if self.available_qty.get(d.batch_no):
			self.non_batchwise_balance_value[d.batch_no] += flt(self.last_sle.stock_value)
			self.non_batchwise_balance_qty[d.batch_no] += flt(self.last_sle.qty_after_transaction)
