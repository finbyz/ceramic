"""Closing a Sales Order releases what was picked but not delivered (extend_doctype_class in hooks.py).

ERPNext's Close (Status > Close on the form, and Close in the list view) only changed the status, so picked but
undelivered qty stayed on the Pick List and the Sales Order. Every close goes through SalesOrder.update_status, so
this runs for all of them, in one transaction: unpick undelivered qty from submitted Pick Lists, set each row qty to
its delivered qty (rows with nothing delivered are removed), then close. If any step fails nothing is saved.
"""

import frappe
from frappe import _
from frappe.utils import flt


class SalesOrderCloseMixin:
	def update_status(self, status):
		if status == "Closed" and self.docstatus == 1 and self.status != "Closed":
			release_undelivered_qty(self)
			# the steps above write through the database; reload so the close works on the current rows and timestamp
			self.reload()
		return super().update_status(status)


def release_undelivered_qty(so):
	from ceramic.ceramic.doc_events.pick_list import unpick_item
	from ceramic.ceramic.doc_events.sales_order import apply_delivered_quantities

	if not any(flt(item.delivered_qty) for item in so.items):
		frappe.throw(_("Nothing is delivered against Sales Order {0}. Please cancel it instead of closing it.").format(so.name))

	check_can_unpick(so)

	has_undelivered_picks = frappe.db.sql(
		"""SELECT 1 FROM `tabPick List Item`
		WHERE sales_order = %s AND docstatus = 1 AND qty - IFNULL(delivered_qty, 0) - IFNULL(wastage_qty, 0) > 0
		LIMIT 1""",
		so.name,
	)
	if has_undelivered_picks:
		unpick_item(so.name)

	apply_delivered_quantities(so.name)


def check_can_unpick(so):
	"""Same rule as pick_list.unpick_item, which only returns a message; here the close stops instead."""
	if not so.get("lock_picked_qty"):
		return
	dispatch_person_user = frappe.db.get_value("Sales Person", so.dispatch_person, "user") if so.dispatch_person else None
	if not dispatch_person_user or frappe.session.user == dispatch_person_user:
		return
	if {"Local Admin", "Sales Head"} & set(frappe.get_roles()):
		return
	frappe.throw(
		_("Lock picked Qty is set on {0}. Only {1}, Local Admin or Sales Head can close it.").format(
			so.name, dispatch_person_user
		)
	)
