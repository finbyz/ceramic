from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from ceramic.ceramic.override.stock import get_item_details as gid


class TestUpdateStockV16(IntegrationTestCase):
	"""v16 enforces the `batch_no: str` type hint on erpnext.stock.get_item_details.get_batch_qty.

	ceramic's update_stock calls it with the result of get_batch_no(), which is None when no batch
	has stock. That used to be a harmless no-op on v15 and raised FrappeTypeError on v16, which broke
	creating a Delivery Note from a Sales Order.
	"""

	def _out(self):
		return frappe._dict(
			warehouse="Test WH",
			stock_qty=10,
			qty=10,
			item_code="Test Item",
			has_batch_no=1,
			has_serial_no=0,
		)

	def test_no_batch_available_does_not_raise(self):
		out = self._out()
		args = frappe._dict(doctype="Delivery Note")
		with patch.object(gid, "get_batch_no", return_value=None):
			gid.update_stock(args, out)  # must not raise FrappeTypeError
		self.assertFalse(out.get("actual_batch_qty"))

	def test_batch_available_sets_actual_batch_qty(self):
		out = self._out()
		args = frappe._dict(doctype="Delivery Note")
		with (
			patch.object(gid, "get_batch_no", return_value="BATCH-1"),
			patch.object(gid, "get_batch_qty", return_value={"actual_batch_qty": 7}) as qty,
		):
			gid.update_stock(args, out)
		qty.assert_called_once_with("BATCH-1", "Test WH", "Test Item")
		self.assertEqual(out.batch_no, "BATCH-1")
		self.assertEqual(out.actual_batch_qty, 7)
