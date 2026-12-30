import frappe
from frappe import _
from frappe.utils import today
from frappe.model.mapper import get_mapped_doc, map_child_doc, map_doc, map_fields
from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note as create_delivery_note_from_sales_order
from erpnext.stock.doctype.pick_list.pick_list import get_items_with_location_and_quantity
from frappe.utils import flt
from ceramic.ceramic.doc_events.sales_order import update_sales_order_total_values

def before_validate(self, method):
	for item in self.locations:
		if not item.warehouse and getattr(self, "parent_warehouse", None):
			item.warehouse = self.parent_warehouse
	remove_items_without_batch_no(self)
	fill_sales_order_qty(self)
	update_remaining_qty(self)
	set_use_serial_batch_fields(self)
	# NewV16: core validate checks stock before ceramic's before_submit, so a row with no lot got
	# "Insufficient Stock" instead of "Select a Lot". Check the lot first when submitting.
	if self.docstatus == 1 and self.get("_action") == "submit":
		validate_lot_selected(self)

def fill_sales_order_qty(self):
	# NewV16: only fills Sales Order Qty when it is 0 on a draft row (core rebuilds rows and drops it)
	if self.docstatus != 0:
		return
	for item in self.locations:
		if item.sales_order_item and not flt(item.so_qty):
			item.so_qty = flt(frappe.db.get_value("Sales Order Item", item.sales_order_item, "qty"))

def set_use_serial_batch_fields(self):
	# NewV16: ceramic picks by batch_no on the row. v16 Pick List on_submit refuses a row that has
	# batch_no / serial_no but "Use Serial / Batch Fields" unticked, so tick it (the bundle is then
	# created from batch_no by core). Only when Stock Settings allows the old fields.
	if not frappe.db.get_single_value("Stock Settings", "use_serial_batch_fields"):
		return
	for item in self.locations:
		if (item.batch_no or item.serial_no) and not item.serial_and_batch_bundle:
			item.use_serial_batch_fields = 1

def validate(self, method):
	check_item_qty(self)
	remove_items_without_batch_no(self)
	update_remaining_qty(self)

	for item in self.locations:
		if item.qty < 0:
			frappe.throw(f"Row: {item.idx} Quantity can not be negative.")

		if not item.conversion_factor:
			item.conversion_factor = 1.0
		if not item.stock_qty:
			item.stock_qty = flt(item.qty) * flt(item.conversion_factor)

		ig = frappe.db.get_value("Item",item.item_code,'item_group')
		if ig != item.item_group:
			item.item_group = ig

def validate_sales_order(self):
	if self.sales_order:
		status = frappe.db.get_value("Sales Order",self.sales_order,"status")
		if status == "Closed" or status == "Cancelled":
			frappe.throw(_(f"Sales Order Cannot be cancelled or submitted"))

	for item in self.sales_order_item:
		if item.sales_order:
			status = frappe.db.get_value("Sales Order",item.sales_order,"status")
			if status == "Closed" or status == "Cancelled":
				frappe.throw(_(f"ROW: {item.idx} : Sales Order Cannot be cancelled or submitted"))

def before_submit(self, method):
	# NewV16: write an SO Qty changed in the lot dialog to the Sales Order before core's on_submit
	# checks the picked qty against it, so raising the qty no longer fails with "picking more than required"
	update_item_so_qty(self)
	validate_sales_order(self)
	validate_lot_selected(self)
	update_available_qty(self)
	update_remaining_qty(self)
	self.picked_sales_orders = []
	self.available_qty = []
	self.sales_order_item = []

def validate_lot_selected(self):
	# NewV16: v16 core (PickList.validate_picked_items) sets picked_qty = stock_qty on every row with
	# picked_qty 0 at submit, even when no batch was chosen. Ceramic picks by lot, so a batch item
	# submitted without a batch showed as picked on the Sales Order but had no lot in Lot-Wise Balance
	# or the Delivery Note. Stop the submit and name the rows instead.
	missing = []
	for item in self.locations:
		if item.batch_no or item.serial_and_batch_bundle:
			continue
		if not flt(item.stock_qty or item.qty):
			continue
		if frappe.get_cached_value("Item", item.item_code, "has_batch_no"):
			missing.append(f"Row {item.idx}: {item.item_code}")

	if missing:
		frappe.throw(
			_("Select a Lot / Batch for these rows, or remove them, before submitting:<br>{0}").format(
				"<br>".join(missing)
			),
			title=_("Lot Not Selected"),
		)


def get_row_picked_qty(row):
	"""Picked qty of a Pick List Item in stock UOM.

	v16 core keeps it in picked_qty. Rows made before the v16 upgrade have picked_qty = 0 and
	ceramic kept their picked qty in qty (unpick reduced qty but left stock_qty as it was),
	so fall back to qty x conversion factor, never to stock_qty."""
	return flt(row.get("picked_qty")) or flt(row.get("qty")) * (flt(row.get("conversion_factor")) or 1.0)


# SQL form of get_row_picked_qty for a Pick List Item aliased as pli.
PICKED_QTY_SQL_EXPR = "IFNULL(NULLIF(pli.picked_qty, 0), pli.qty * IFNULL(NULLIF(pli.conversion_factor, 0), 1))"


# Picked qty that counts towards a Sales Order: only rows with a batch picked, or items without batches.
# Rows of batch items without a batch (submitted before validate_lot_selected existed) are left out.
ACTIVE_PICKED_QTY_SQL = """
	SELECT SUM(""" + PICKED_QTY_SQL_EXPR + """ - IFNULL(pli.wastage_qty, 0))
	FROM `tabPick List Item` pli
	JOIN `tabItem` i ON i.name = pli.item_code
	WHERE pli.sales_order_item = %s AND pli.docstatus = 1
		AND (IFNULL(pli.batch_no, '') != '' OR IFNULL(pli.serial_and_batch_bundle, '') != '' OR i.has_batch_no = 0)
"""

def on_submit(self, method):
	frappe.flags.pick_list_submitted = True
	check_item_qty(self)
	update_sales_order(self, "submit")
	update_status_sales_order(self)
	frappe.flags.pick_list_submitted = False

def before_update_after_submit(self,method):
	validate_item_qty(self)


import json
def update_item_so_qty(self):
	from ceramic.update_item import update_child_qty_rate
	for item in self.locations:
		if not item.sales_order or not item.sales_order_item or not flt(item.so_qty):
			continue
		parent_doc = frappe.get_doc("Sales Order", item.sales_order)
		so_item = next((r for r in parent_doc.items if r.name == item.sales_order_item), None)
		if not so_item or flt(so_item.qty) == flt(item.so_qty):
			continue

		# Send every field update_child_qty_rate writes back, with the row's current value:
		# it sets sqf_rate, sqf_price_list_rate and discount from this data, so leaving them out
		# reset them to 0 on every row of the Sales Order and logged false "Packing Type Changed" comments.
		data = []
		for row in parent_doc.items:
			is_changed_row = row.name == item.sales_order_item
			data.append({
				'docname': row.name,
				'name': row.name,
				'item_code': row.item_code,
				'qty': item.so_qty if is_changed_row else row.qty,
				'real_qty': item.so_real_qty if is_changed_row else row.real_qty,
				'rate': row.rate,
				'discounted_rate': row.discounted_rate,
				'packing_type': row.packing_type,
				'sqf_rate': row.sqf_rate,
				'sqf_price_list_rate': row.sqf_price_list_rate,
				'discount': row.discount,
			})

		update_child_qty_rate("Sales Order", json.dumps(data), parent_doc.name)

def on_cancel(self, method):
	update_sales_order(self, "cancel")
	update_status_sales_order(self)
	
def check_item_qty(self):
	for item in self.available_qty:
		if item.remaining < 0:
			frappe.throw(f"Row {item.idx}: Remaining Qty Less than 0")

def validate_item_qty(self):
	for row in self.locations:
		if row.qty < flt(row.delivered_qty + row.wastage_qty):
			frappe.throw(f"Row {row.idx}: Qty can not be Less than delivered qty {flt(row.delivered_qty + row.wastage_qty)}")
		if row.qty > row.so_qty:
			frappe.throw(f"Row {row.idx}: Qty can not be greater than sales order qty {row.so_qty}")

def remove_items_without_batch_no(self):
	# NewV16: drop every row that is not picked once at least one row is picked, so blank rows no longer
	# have to be deleted by hand before submit. A row counts as picked when it has a Picked Qty (lot
	# dialog) or a Batch chosen in the table. A Pick List where nothing is picked yet keeps its rows, so
	# lots can still be picked after the first save. Runs before core's submit fills picked_qty.
	if not self.locations or self.docstatus == 2:
		return
	if self.docstatus == 1 and self.get("_action") != "submit":
		return

	def is_picked(item):
		return flt(item.picked_qty) or item.batch_no or item.serial_and_batch_bundle

	if not any(is_picked(item) for item in self.locations):
		return

	valid_locations = [item for item in self.locations if is_picked(item)]
	if len(valid_locations) == len(self.locations):
		return

	for idx, item in enumerate(valid_locations, start=1):
		item.idx = idx
	self.locations = valid_locations

def update_delivered_percent(self):
	qty = 0
	delivered_qty = 0
	if self.locations:
		for index, item in enumerate(self.locations):
			qty += item.qty
			delivered_qty += item.delivered_qty

			item.db_set('idx', index + 1)

		try:
			self.db_set('per_delivered', (delivered_qty / qty) * 100)
		except:
			self.db_set('per_delivered', 0)

def update_available_qty(self):
	self.available_qty = []
	data = get_item_qty(self.company, self.item, self.customer, self.sales_order)
	for item in data:
		self.append('available_qty',{
			'item_code': item.item_code,
			'batch_no': item.batch_no,
			'lot_no': item.lot_no,
			'total_qty': item.total_qty,
			'picked_qty': item.picked_qty,
			'available_qty': item.available_qty,
			'remaining': item.available_qty,
			'picked_in_current': 0,
		})
	
	for i in self.available_qty:
		qty = 0
		for j in self.locations:
			if i.item_code == j.item_code and i.batch_no == j.batch_no:
				qty += j.qty
		i.picked_in_current = qty
		i.remaining -= qty

		if i.remaining < 0:
			frappe.throw(_(f"Remaining Qty Cannot be less than 0 ({i.remaining}) for item {i.item_code} and lot {i.lot_no}"))
	
def update_remaining_qty(self):
	sales_order_item_list = list(set([row.sales_order_item for row in self.locations if row.sales_order_item]))

	for sales_order_item in sales_order_item_list:
		so_qty, so_picked_qty, so_delivered_without_pick = frappe.db.get_value(
			"Sales Order Item", sales_order_item, ["qty", "picked_qty", "delivered_without_pick"]
		) or (0, 0, 0)

		# If this document is already submitted (e.g. updating after submit), exclude this document's quantity
		if self.docstatus == 1:
			this_doc_qty = sum(flt(item.qty) for item in self.locations if item.sales_order_item == sales_order_item)
			so_picked_qty = max(0, flt(so_picked_qty) - this_doc_qty)

		qty = 0
		for item in self.locations:
			if sales_order_item == item.sales_order_item:
				qty += flt(item.qty)
				current_so_qty = flt(item.so_qty) or flt(so_qty)
				item.remaining_qty = current_so_qty - flt(so_picked_qty) - flt(so_delivered_without_pick) - qty

				if item.remaining_qty < 0:
					frappe.throw(_(f"Row {item.idx}: Remaining Qty Cannot be less than 0."))

def pick_qty_comment(sales_order,data):
	comment_so_doc = frappe.new_doc("Comment")
	comment_so_doc.comment_type = "Info"
	comment_so_doc.comment_email = frappe.session.user
	comment_so_doc.reference_doctype = "Sales Order"
	comment_so_doc.reference_name = sales_order

	comment_so_doc.content = data

	comment_so_doc.save()

def update_sales_order(self, method):
	sales_orders = set()
	for item in self.locations:
		if item.sales_order:
			sales_orders.add(item.sales_order)

	for sales_order in sales_orders:
		so = frappe.get_doc("Sales Order", sales_order)
		total_picked_qty = 0.0
		total_picked_weight = 0.0
		for row in so.items:
			active_picked = flt(frappe.db.sql(ACTIVE_PICKED_QTY_SQL, (row.name,))[0][0])
			if row.picked_qty != active_picked:
				row.db_set("picked_qty", active_picked)

			row.db_set("picked_weight", flt(row.weight_per_unit * row.picked_qty))
			total_picked_qty += row.picked_qty
			total_picked_weight += row.picked_weight

		so.db_set("total_picked_qty", total_picked_qty)
		so.db_set("total_picked_weight", total_picked_weight)
		update_sales_order_total_values(so)

		total_stock_qty = sum(flt(item.stock_qty) or flt(item.qty) for item in so.items)
		if total_stock_qty:
			so.db_set("per_picked", (total_picked_qty / total_stock_qty) * 100)

	if method == "submit":
		for item in self.locations:
			actual_picked = get_row_picked_qty(item)
			if item.sales_order and actual_picked > 0:
				pick_qty_comment(item.sales_order, f"Picked Qty {actual_picked} from item {item.item_code}")

def update_status_sales_order(self):
	sales_order_list = list(set([item.sales_order for item in self.locations if item.sales_order]))

	for sales_order in sales_order_list:
		so = frappe.get_doc("Sales Order", sales_order)
		update_sales_order_total_values(so)
		total_stock_qty = sum(flt(item.stock_qty) or flt(item.qty) for item in so.items)
		picked_qty = sum(flt(item.picked_qty) for item in so.items)

		so.db_set('per_picked', (picked_qty / total_stock_qty) * 100 if total_stock_qty else 0)

@frappe.whitelist()
def get_item_qty(company, item_code = None, customer = None, sales_order = None):
	if not item_code and not customer and not sales_order:
		return
	
	batch_locations = []

	where_cond = ''
	if sales_order:
		where_cond = f" and soi.parent = '{sales_order}'"
	
	if customer:
		item_code_list = frappe.db.sql(f"""
			SELECT 
				DISTINCT soi.item_code
			FROM 
				`tabSales Order Item` as soi JOIN `tabSales Order` as so ON so.name = soi.parent
			WHERE
				so.docstatus = 1 AND
				so.customer = '{customer}' AND
				soi.qty != soi.picked_qty {where_cond} AND
				so.status != 'Closed'
		""")
		item_codes = [item[0] for item in item_code_list]
	
	if item_code and customer:
		if item_code not in item_codes:
			frappe.throw(_(f"Item {item_code} is not in sales order for Customer {customer}"))
	if sales_order:
		item_code_list = frappe.db.sql(f"""
			SELECT 
				DISTINCT soi.item_code
			FROM 
				`tabSales Order Item` as soi JOIN `tabSales Order` as so ON so.name = soi.parent
			WHERE
				so.docstatus = 1 AND
				soi.qty != soi.picked_qty {where_cond} AND
				so.status != 'Closed'
		""")
		# where_clause += f" AND so.name = '{sales_order}'"
		item_codes = [item[0] for item in item_code_list]
	
	if item_code:
		item_codes = [item_code]

	for item in item_codes:
		batch_locations += frappe.db.sql("""
			SELECT
				sle.`item_code`,
				sle.`batch_no`,
				batch.`lot_no`,
				SUM(sle.`actual_qty`) AS `actual_qty`
			FROM
				`tabStock Ledger Entry` sle, `tabBatch` batch
			WHERE
				sle.is_cancelled = 0 and sle.batch_no = batch.name
				and sle.`item_code`=%(item_code)s
				and sle.`company` = '{company}'
				and IFNULL(batch.`expiry_date`, '2200-01-01') > %(today)s
			GROUP BY
				`batch_no`,
				`item_code`
			HAVING `actual_qty` > 0
			ORDER BY IFNULL(batch.`expiry_date`, '2200-01-01'), batch.`creation`
		""".format(company=company), { #nosec
			'item_code': item,
			'today': today(),
		}, as_dict=1)
	
	for item in batch_locations:
		item['item_name'] = frappe.db.get_value('Item', item['item_code'], 'item_name')
		
		pick_list_available = frappe.db.sql(f"""
			SELECT SUM(pli.qty - (pli.delivered_qty + pli.wastage_qty)) FROM `tabPick List Item` as pli
			JOIN `tabPick List` AS pl ON pl.name = pli.parent
			WHERE pli.`item_code` = '{item['item_code']}'
			AND pli.`batch_no` = '{item['batch_no']}'
			AND pl.`docstatus` = 1
		""")

		item['picked_qty'] = (pick_list_available[0][0] or 0.0)
		item['to_pick_qty'] = item['available_qty'] = item['actual_qty'] - item['picked_qty']
		item['total_qty'] = item['actual_qty'] 

	return batch_locations

@frappe.whitelist()
def get_item_from_sales_order(company, item_code = None, customer = None, sales_order = None):
	if not item_code and not customer and not sales_order:
		return
	where_clause = ''
	where_cond = ''
	if sales_order:
		where_cond = f" and soi.parent = '{sales_order}'"
	sales_order_list = []

	if customer:
		item_code_list = frappe.db.sql(f"""
			SELECT 
				DISTINCT soi.item_code
			FROM 
				`tabSales Order Item` as soi JOIN `tabSales Order` as so ON so.name = soi.parent
			WHERE
				so.docstatus = 1 AND
				so.customer = '{customer}' AND
				soi.qty != soi.picked_qty {where_cond} AND
				so.status != 'Closed'
		""")
		where_clause += f" AND so.customer = '{customer}'"
		item_codes = [item[0] for item in item_code_list]
	
	if item_code and customer:
		if item_code not in item_codes:
			frappe.throw(_(f"Item {item_code} is not in sales order for Customer {customer}"))
	
	if sales_order:
		item_code_list = frappe.db.sql(f"""
			SELECT 
				DISTINCT soi.item_code
			FROM 
				`tabSales Order Item` as soi JOIN `tabSales Order` as so ON so.name = soi.parent
			WHERE
				so.docstatus = 1 AND
				soi.qty != soi.picked_qty {where_cond} AND
				so.status != 'Closed'
		""")
		where_clause += f" AND so.name = '{sales_order}'"
		item_codes = [item[0] for item in item_code_list]
	# frappe.throw(str(item_codes))
	
	if item_code and sales_order:
		if item_code not in item_codes:
			frappe.throw(_(f"Item {item_code} is not in sales order {sales_order}"))
	
	if item_code:
		item_codes = [item_code]
	
	for item in item_codes:
		sales_order_list += frappe.db.sql(f"""
			SELECT 
				so.name as sales_order, soi.delivered_without_pick, so.customer, so.customer_name, so.transaction_date, so.delivery_date, soi.packing_type as packing_type, so.per_picked, so.order_item_priority, so.order_rank,
				soi.name as sales_order_item, soi.item_code, soi.picked_qty, soi.qty - soi.delivered_without_pick - soi.picked_qty as qty, soi.qty as so_qty, soi.real_qty, soi.uom, soi.stock_qty, soi.stock_uom, soi.conversion_factor
			FROM
				`tabSales Order Item` as soi JOIN 
				`tabSales Order`as so ON soi.parent = so.name 
			WHERE
				soi.item_code = '{item}' AND
				so.company = '{company}' AND
				so.`docstatus` = 1 {where_clause} AND
				soi.qty > soi.picked_qty AND
				so.status not in ('Closed','Completed','Cancelled','On Hold')
			ORDER BY
				soi.order_item_priority DESC
		""", as_dict = 1)

	return sales_order_list

@frappe.whitelist()
def get_pick_list_so(sales_order, item_code, sales_order_item):
	pick_list_list = frappe.db.sql(f"""
		SELECT 
			pli.sales_order, pli.sales_order_item, pli.customer, pli.name as pick_list_item, batch.packing_type,
			pli.date, pli.item_code, pli.qty, pli.qty - pli.delivered_qty - pli.wastage_qty as picked_qty, pli.delivered_qty, pli.wastage_qty,
			pli.delivered_qty, pli.batch_no,
			pli.lot_no, pli.uom, pli.stock_qty, pli.stock_uom,
			pli.conversion_factor, pli.name, pli.parent
		FROM
			`tabPick List Item` as pli
			JOIN `tabBatch` as batch on batch.name = pli.batch_no
		WHERE
			pli.item_code = '{item_code}' AND
			pli.sales_order = '{sales_order}' AND
			pli.sales_order_item = '{sales_order_item}' AND
			pli.`docstatus` = 1
	""", as_dict = 1)
	pick_list_list1 = []
	for item in pick_list_list:
		actual_qty = frappe.db.sql(f"""
			SELECT
				SUM(sle.`actual_qty`) AS `actual_qty`
			FROM
				`tabStock Ledger Entry` sle, `tabBatch` batch
			WHERE
				sle.is_cancelled = 0 and sle.batch_no = batch.name
				and sle.`item_code` = '{item_code}'
				and sle.batch_no = '{item.batch_no}'
			GROUP BY
				`batch_no`
			HAVING `actual_qty` > 0
		""")

		if actual_qty:
			actual_qty = actual_qty[0][0] or 0
		else:
			actual_qty = 0

		pick_list_available = frappe.db.sql(f"""
			SELECT SUM(pli.qty - (pli.delivered_qty + pli.wastage_qty)) FROM `tabPick List Item` as pli
			JOIN `tabPick List` AS pl ON pl.name = pli.parent
			WHERE `item_code` = '{item_code}'
			AND batch_no = '{item.batch_no}'
			AND pl.docstatus = 1
		""")

		if pick_list_available:
			pick_list_available = pick_list_available[0][0] or 0
		else:
			pick_list_available = 0

		# frappe.msgprint(str(actual_qty))
		# frappe.msgprint(str(pick_list_available))
		
		item.available_qty = actual_qty - pick_list_available + item.picked_qty
		item.actual_qty = actual_qty

		if item.qty > item.delivered_qty + item.wastage_qty:
			pick_list_list1.append(item)
		
	return pick_list_list

def get_delivered_qty_from_delivery_notes(doc):
	"""Qty (stock UOM) that submitted Delivery Notes show for a Pick List Item, by either link field."""
	return flt(frappe.db.sql("""
		SELECT SUM(stock_qty) FROM `tabDelivery Note Item`
		WHERE docstatus = 1
			AND (pick_list_item = %(row)s OR (against_pick_list = %(pick_list)s AND pl_detail = %(row)s))
	""", {"row": doc.name, "pick_list": doc.parent})[0][0])

def validate_unpick_against_delivery_notes(doc, new_stock_qty):
	# NewV16: Pick List Item delivered_qty can be lower than what was really delivered (see
	# delivery_note.set_pick_list_item_link), so check the Delivery Notes before reducing the picked qty.
	if new_stock_qty >= get_row_picked_qty(doc):
		return
	delivered = get_delivered_qty_from_delivery_notes(doc)
	if new_stock_qty + 0.001 < delivered + flt(doc.wastage_qty):
		frappe.throw(
			_("Cannot unpick {0} in Pick List {1}: picked qty would become {2}, but Delivery Notes show {3} delivered.").format(
				frappe.bold(doc.item_code), frappe.bold(doc.parent), flt(new_stock_qty), delivered
			),
			title=_("Already Delivered"),
		)

def set_picked_row_qty(doc, new_qty):
	# NewV16: ceramic keeps the picked qty in Pick List Item.qty, but v16 core reads stock_qty and picked_qty
	# (update_sales_order_item_qty, validate_picked_qty). Changing only qty left the old picked_qty behind, so core
	# still saw the unpicked qty as picked and blocked a new Pick List with "picking more than required quantity".
	new_qty = flt(new_qty)
	stock_qty = new_qty * (flt(doc.conversion_factor) or 1.0)
	validate_unpick_against_delivery_notes(doc, stock_qty)
	doc.db_set({"qty": new_qty, "stock_qty": stock_qty, "picked_qty": stock_qty})

def remove_fully_unpicked_row(pick_list_item):
	# A row unpicked to 0 with nothing delivered or wasted is taken out of the Pick List.
	# A row with a Serial and Batch Bundle is kept, so its bundle is never left without a row.
	row = frappe.db.get_value(
		"Pick List Item", pick_list_item,
		["qty", "delivered_qty", "wastage_qty", "serial_and_batch_bundle"], as_dict=True
	)
	if not row or flt(row.qty) or flt(row.delivered_qty) or flt(row.wastage_qty) or row.serial_and_batch_bundle:
		return
	frappe.db.delete("Pick List Item", {"name": pick_list_item})

@frappe.whitelist()
def unpick_item_1(sales_order, sales_order_item = None, pick_list = None, pick_list_item = None, unpick_qty = None):
	try:
		unpick_item(sales_order, sales_order_item, pick_list, pick_list_item, unpick_qty)
	except:
		return "Error"


def unpick_qty_comment(reference_name, sales_order, data):
	comment_pl_doc = frappe.new_doc("Comment")
	comment_pl_doc.comment_type = "Info"
	comment_pl_doc.comment_email = frappe.session.user
	comment_pl_doc.reference_doctype = "Pick List"
	comment_pl_doc.reference_name = reference_name

	comment_pl_doc.content = data

	comment_pl_doc.save()

	comment_so_doc = frappe.new_doc("Comment")
	comment_so_doc.comment_type = "Info"
	comment_so_doc.comment_email = frappe.session.user
	comment_so_doc.reference_doctype = "Sales Order"
	comment_so_doc.reference_name = sales_order

	comment_so_doc.content = data

	comment_so_doc.save()

@frappe.whitelist()
def unpick_item(sales_order, sales_order_item = None, pick_list = None, pick_list_item = None, unpick_qty = None, sales_order_differnce_qty = 0.0):
	# if flt(unpick_qty) < 0:
	# 	frappe.throw(_("Unpick qty cannot be negative"))
	user = frappe.get_doc("User",frappe.session.user)
	role_list = [r.role for r in user.roles]
	

	if frappe.db.get_value("Sales Order",sales_order,'lock_picked_qty'):
		dispatch_person_user = frappe.db.get_value("Sales Person",frappe.db.get_value("Sales Order",sales_order,'dispatch_person'),'user')
		if dispatch_person_user:
			if user.name != dispatch_person_user and 'Local Admin' not in role_list and 'Sales Head' not in role_list:
				return "Only {} is allowed to unpick".format(dispatch_person_user)
	if pick_list_item and pick_list:
		unpick_qty = flt(unpick_qty)
		doc = frappe.get_doc("Pick List Item", pick_list_item)
		original_picked = doc.qty
		soi_doc = frappe.get_doc("Sales Order Item", sales_order_item)
		if not unpick_qty:
			diff_qty = doc.qty - doc.delivered_qty - flt(doc.wastage_qty)
			set_picked_row_qty(doc, doc.qty - diff_qty)

			if diff_qty == 0:
				frappe.throw(_("You can not cancel this Sales Order, Delivery Note already there for this Sales Order."))

			picked_qty = frappe.db.get_value("Sales Order Item", doc.sales_order_item, 'picked_qty')
			soi_doc.db_set('picked_qty', flt(picked_qty) - flt(diff_qty))
			# frappe.db.set_value("Sales Order Item", doc.sales_order_item, 'picked_qty', (flt(picked_qty)- flt(diff_qty)))
		
			if not doc.delivered_qty and not doc.wastage_qty:
				# doc.flags.ignore_permissions = True
				doc.cancel()
				doc.delete()
			
			if diff_qty > 0:
				unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {diff_qty} / {original_picked} from item {doc.item_code}")
		else:
			if unpick_qty > 0 and unpick_qty > doc.qty - doc.wastage_qty - doc.delivered_qty:
				frappe.throw(f"You can not unpick qty {unpick_qty} higher than remaining pick qty { doc.qty - doc.wastage_qty - doc.delivered_qty }")
			elif unpick_qty < 0:
				actual_qty = frappe.db.sql(f"""
					SELECT
						SUM(sle.`actual_qty`) AS `actual_qty`
					FROM
						`tabStock Ledger Entry` sle, `tabBatch` batch
					WHERE
						sle.is_cancelled = 0 and sle.batch_no = batch.name
						and sle.`item_code` = '{soi_doc.item_code}'
						and sle.batch_no = '{doc.batch_no}'
					GROUP BY
						`batch_no`
					HAVING `actual_qty` > 0
				""")[0][0]

				pick_list_available = frappe.db.sql(f"""
					SELECT SUM(pli.qty - (pli.delivered_qty + pli.wastage_qty)) FROM `tabPick List Item` as pli
					JOIN `tabPick List` AS pl ON pl.name = pli.parent
					WHERE `item_code` = '{soi_doc.item_code}'
					AND batch_no = '{doc.batch_no}'
					AND pl.docstatus = 1
				""")[0][0] or 0
				
				available_qty = actual_qty - pick_list_available + doc.qty
				
				if available_qty < doc.qty - unpick_qty:
					frappe.throw(f"Qty can not be greater than available qty {available_qty} in Lot {doc.lot_no}")
				original_picked = doc.qty
				set_picked_row_qty(doc, doc.qty - unpick_qty)
				soi_doc.db_set('picked_qty', flt(soi_doc.picked_qty) - flt(unpick_qty))
				if unpick_qty > 0:
					unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {unpick_qty} / {original_picked} from item {doc.item_code}")
			else:
				original_picked = doc.qty
				set_picked_row_qty(doc, doc.qty - unpick_qty)
				soi_doc.db_set('picked_qty', flt(soi_doc.picked_qty) - flt(unpick_qty))
				if unpick_qty > 0:
					unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {unpick_qty} / {original_picked} from item {doc.item_code}")

		
		remove_fully_unpicked_row(doc.name)
		update_delivered_percent(frappe.get_doc("Pick List", doc.parent))
		update_sales_order_total_values(frappe.get_doc("Sales Order", doc.sales_order))
		
	elif sales_order and sales_order_item:
		data = frappe.get_all("Pick List Item", {'sales_order': sales_order, 'sales_order_item': sales_order_item, 'docstatus': 1}, ['name'])
		if sales_order_differnce_qty:
			
			for pl in data:
				if not sales_order_differnce_qty:
					break
				doc = frappe.get_doc("Pick List Item", pl.name)
				original_picked = doc.qty
				soi_doc = frappe.get_doc("Sales Order Item", doc.sales_order_item)
				diff_qty = flt(doc.qty) - flt(doc.delivered_qty) - flt(doc.wastage_qty)
				
				if sales_order_differnce_qty >= diff_qty:
					sales_order_differnce_qty -= diff_qty
				else:
					diff_qty = sales_order_differnce_qty
					sales_order_differnce_qty = 0
				
				set_picked_row_qty(doc, doc.qty - diff_qty)

				picked_qty = frappe.db.get_value("Sales Order Item", doc.sales_order_item, 'picked_qty')
				#soi_doc.db_set('picked_qty', flt(picked_qty) - flt(diff_qty))
								
				if not unpick_qty:
					if not doc.delivered_qty and not doc.wastage_qty and not doc.qty:
						if doc.docstatus == 1:
							doc.cancel()
						doc.delete()
				
				if diff_qty > 0:
					unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {diff_qty} / {original_picked} from item {doc.item_code}")
				
				update_delivered_percent(frappe.get_doc("Pick List", doc.parent))
				# update_sales_order_total_values(frappe.get_doc("Sales Order", doc.sales_order))
		else:
			for pl in data:
				doc = frappe.get_doc("Pick List Item", pl.name)
				original_picked = doc.qty
				soi_doc = frappe.get_doc("Sales Order Item", doc.sales_order_item)
				diff_qty = flt(doc.qty) - flt(doc.delivered_qty) - flt(doc.wastage_qty)
				set_picked_row_qty(doc, doc.qty - diff_qty)

				picked_qty = frappe.db.get_value("Sales Order Item", doc.sales_order_item, 'picked_qty')
				
				soi_doc.db_set('picked_qty', flt(picked_qty) - flt(diff_qty))
				
				if not unpick_qty:
					if not doc.delivered_qty and not doc.wastage_qty:
						if doc.docstatus == 1:
							doc.cancel()
						doc.delete()
				
				if diff_qty > 0:
					unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {diff_qty} / {original_picked} from item {doc.item_code}")
				
				update_delivered_percent(frappe.get_doc("Pick List", doc.parent))
				update_sales_order_total_values(frappe.get_doc("Sales Order", doc.sales_order))
		
	else:
		data = frappe.get_all("Pick List Item", {'sales_order': sales_order, 'docstatus': 1}, ['name'])
		for pl in data:
			doc = frappe.get_doc("Pick List Item", pl.name)
			soi_doc = frappe.get_doc("Sales Order Item", doc.sales_order_item)
			original_picked = doc.qty
			diff_qty = doc.qty - doc.delivered_qty - flt(doc.wastage_qty)
			set_picked_row_qty(doc, doc.qty - diff_qty)

			picked_qty = frappe.db.get_value("Sales Order Item", doc.sales_order_item, 'picked_qty')
			soi_doc.db_set('picked_qty', flt(picked_qty) - flt(diff_qty))
			# frappe.db.set_value("Sales Order Item", doc.sales_order_item, 'picked_qty', flt(picked_qty) - flt(diff_qty))

			if not unpick_qty:
				if not doc.delivered_qty and not doc.wastage_qty:
					if doc.docstatus == 1:
						doc.cancel()
					
					doc.delete()
			
			if diff_qty > 0:
				unpick_qty_comment(doc.parent, doc.sales_order, f"Unpicked Qty {diff_qty} / {original_picked} from item {doc.item_code}")
			
			update_delivered_percent(frappe.get_doc("Pick List", doc.parent))
		
		update_sales_order_total_values(frappe.get_doc("Sales Order", sales_order))
		
	return "Pick List to this Sales Order Have Been Deleted."

@frappe.whitelist()
def unpick_picked_qty_sales_order(sales_order, sales_order_item, item_code):
	unpick_item(sales_order, sales_order_item = sales_order_item)
	correct_picked_qty(sales_order)

@frappe.whitelist()
def correct_picked_qty(sales_order):
	so=frappe.get_doc("Sales Order",sales_order)

	for item in so.items:
		picked_qty = flt(frappe.db.sql(ACTIVE_PICKED_QTY_SQL, (item.name,))[0][0])
		soi_doc = frappe.get_doc("Sales Order Item", item.name)
		soi_doc.db_set('picked_qty', picked_qty)
	
	update_sales_order_total_values(frappe.get_doc("Sales Order", sales_order))

	return "Pick List to this Sales Order Has been Corrected."
	
@frappe.whitelist()
def get_items(filters):
	from six import string_types
	import json

	if isinstance(filters, string_types):
		filters = json.loads(filters)

	batch_locations = frappe.db.sql("""
		SELECT
			sle.`item_code`,
			sle.`batch_no`,
			batch.lot_no,
			batch.packing_type,
			SUM(sle.`actual_qty`) AS `actual_qty`
		FROM
			`tabStock Ledger Entry` sle, `tabBatch` batch
		WHERE
			sle.is_cancelled = 0 and sle.batch_no = batch.name
			and sle.`item_code`=%(item_code)s
			and sle.`company` = '{company}'
			and IFNULL(batch.`expiry_date`, '2200-01-01') > %(today)s
		GROUP BY
			`batch_no`,
			`item_code`
		HAVING `actual_qty` > 0
		ORDER BY IFNULL(batch.`expiry_date`, '2200-01-01'), batch.`creation`
	""".format(company=filters['company']), { #nosec
		'item_code': filters['item_code'],
		'today': today(),
	}, as_dict=1)

	item_name = frappe.db.get_value('Item', filters['item_code'], 'item_name')
	
	data = []
	for item in batch_locations:
		item['item_name'] = item_name
		
		pick_list_available = frappe.db.sql(f"""
			SELECT SUM(pli.qty - (pli.delivered_qty + pli.wastage_qty)) FROM `tabPick List Item` as pli
			JOIN `tabPick List` AS pl ON pl.name = pli.parent
			WHERE `item_code` = '{filters['item_code']}'
			AND batch_no = '{item['batch_no']}'
			AND pl.docstatus = 1
		""")
		
		item['picked_qty'] = flt(pick_list_available[0][0] or 0.0)
		item['available_qty'] = flt(item['actual_qty'] - (pick_list_available[0][0] or 0.0))
		item['to_pick_qty'] = str(min(flt(item['available_qty']), flt(filters['to_pick_qty'])))
		if item['available_qty'] <= 0.0:
			item = None

		if item:
			data.append(item)
	# frappe.msgprint(str(data))
	return data

@frappe.whitelist()
def get_sales_order_items(sales_order):
	doc = frappe.get_doc("Sales Order", sales_order)

	items = []
	for item in doc.items:
		items.append({
			'sales_order': doc.name,
			'sales_order_item': item.name,
			'qty': item.qty - item.wastage_qty - item.delivered_qty,
			'real_qty': item.real_qty - item.delivered_real_qty,
			'item_code': item.item_code,
			'rate': item.rate,
			'sqf_rate': item.sqf_rate,
			'discounted_rate': item.discounted_rate,
			'picked_qty': item.picked_qty + item.delivered_without_pick - item.delivered_qty,
			'delivered_qty': item.delivered_qty,
			'wastage_qty': item.wastage_qty,
			'delivered_real_qty': item.delivered_real_qty,
			'packing_type': item.packing_type,
			'order_rank': doc.order_rank,
			'delivered_without_pick': item.delivered_without_pick
		})
	return items

@frappe.whitelist()
def update_pick_list(items):
	picked_items = json.loads(items)
	for item in picked_items:
		pick_list_item_doc = frappe.get_doc("Pick List Item", item['pick_list_item'])

		picked_qty_old = pick_list_item_doc.qty
		diff_qty = picked_qty_old - flt(item['picked_qty'])
		
		if diff_qty:
			unpick_item(pick_list_item_doc.sales_order, sales_order_item = pick_list_item_doc.sales_order_item, pick_list = pick_list_item_doc.parent, pick_list_item = pick_list_item_doc.name, unpick_qty = diff_qty)

	return 'success'


LEGACY_PICKED_ROWS_WHERE = """
	pli.docstatus = 1 AND IFNULL(pli.picked_qty, 0) = 0 AND pli.qty > 0
"""


def fix_legacy_picked_qty(dry_run=1, recompute_so=1):
	"""One-time fix for Pick List Items submitted before the v16 upgrade.

	Those rows have picked_qty = 0 and keep the real picked qty in qty, so v16 core
	(Create Delivery Note from Pick List, Pick List per_delivered) sees nothing picked.
	Sets stock_qty and picked_qty to qty x conversion factor, then recomputes Sales Order
	Item picked_qty for open Sales Orders that have such rows.

	bench --site <site> execute ceramic.ceramic.doc_events.pick_list.fix_legacy_picked_qty --kwargs "{'dry_run': 1}"
	"""
	dry_run = int(dry_run)
	cf_sql = "IFNULL(NULLIF(pli.conversion_factor, 0), 1)"

	summary = frappe.db.sql(f"""
		SELECT
			COUNT(*) AS rows_to_fix,
			COUNT(DISTINCT pli.parent) AS pick_lists,
			SUM(ABS(pli.stock_qty - pli.qty * {cf_sql}) > 0.001) AS stock_qty_changes,
			SUM(pli.delivered_qty + IFNULL(pli.wastage_qty, 0) > pli.qty * {cf_sql} + 0.001) AS delivered_above_qty,
			SUM(pli.qty * {cf_sql} - pli.delivered_qty - IFNULL(pli.wastage_qty, 0) > 0.001) AS still_to_deliver
		FROM `tabPick List Item` pli
		WHERE {LEGACY_PICKED_ROWS_WHERE}
	""", as_dict=True)[0]

	# SO picked qty only moves where stock_qty differed from qty (it was the old fallback),
	# and only matters while the SO still has qty to deliver.
	open_sales_orders = [r[0] for r in frappe.db.sql(f"""
		SELECT DISTINCT pli.sales_order
		FROM `tabPick List Item` pli
		JOIN `tabSales Order` so ON so.name = pli.sales_order
		WHERE {LEGACY_PICKED_ROWS_WHERE}
			AND ABS(pli.stock_qty - pli.qty * {cf_sql}) > 0.001
			AND so.docstatus = 1 AND so.status IN ('To Deliver and Bill', 'To Deliver')
	""")]
	summary["open_sales_orders"] = len(open_sales_orders)

	if dry_run:
		summary["dry_run"] = 1
		return summary

	frappe.db.sql(f"""
		UPDATE `tabPick List Item` pli
		SET pli.stock_qty = pli.qty * {cf_sql},
			pli.picked_qty = pli.qty * {cf_sql}
		WHERE {LEGACY_PICKED_ROWS_WHERE}
	""")
	frappe.db.commit()

	if int(recompute_so):
		for i, sales_order in enumerate(open_sales_orders, 1):
			correct_picked_qty(sales_order)
			if i % 100 == 0:
				frappe.db.commit()
		frappe.db.commit()

	summary["dry_run"] = 0
	return summary