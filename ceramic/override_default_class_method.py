import frappe
from frappe import _
from frappe.utils import cint, flt, formatdate, format_time, floor
from erpnext.stock.stock_ledger import get_previous_sle, NegativeStockError
from erpnext.stock.doctype.pick_list.pick_list import get_available_item_locations_for_batched_item
from frappe.model.naming import parse_naming_series
from frappe.permissions import get_doctypes_with_read
from ceramic.ceramic.doc_events.payment_entry import get_outstanding_invoices
from datetime import datetime
from six import iteritems


# NewV16: keep a handle on the core (unpatched) taxes_and_totals methods so the
# ceramic overrides can delegate to v16 core for every document that is not
# "Unauthorized". Stored on the class once, so re-importing never captures a patched method.
from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals as _ctt
from erpnext.stock.get_item_details import NOT_APPLICABLE_TAX


def _core_taxes_method(name):
	key = "_ceramic_core_" + name
	if not hasattr(_ctt, key):
		setattr(_ctt, key, getattr(_ctt, name))
	return getattr(_ctt, key)


_core_determine_exclusive_rate = _core_taxes_method("determine_exclusive_rate")
_core_calculate_taxes = _core_taxes_method("calculate_taxes")
_core_get_current_tax_and_net_amount = _core_taxes_method("get_current_tax_and_net_amount")


def _is_unauthorized(doc):
	return getattr(doc, "authority", None) == "Unauthorized"


@frappe.whitelist()
def populate_matching_invoices(self):
	self.payment_invoice_items = []
	self.map_unknown_transactions()
	added_invoices = []
	for entry in self.new_transaction_items:
		if (not entry.party or entry.party_type == "Account"): continue
		account = self.receivable_account if entry.party_type == "Customer" else self.payable_account
		#finbyz Changes Start
		invoices = get_outstanding_invoices(entry.party_type, entry.party, account, entry.primary_customer)
		#finbyz Changes End
		transaction_date = datetime.strptime(entry.transaction_date, "%Y-%m-%d").date()
		outstanding_invoices = [invoice for invoice in invoices if invoice.posting_date <= transaction_date and invoice.voucher_type != "Journal Entry"]
		amount = abs(entry.amount)
		matching_invoices = [invoice for invoice in outstanding_invoices if invoice.outstanding_amount == amount]
		sorted(outstanding_invoices, key=lambda k: k['posting_date'])
		for e in (matching_invoices + outstanding_invoices):
			added = next((inv for inv in added_invoices if inv == e.get('voucher_no')), None)
			if (added is not None): continue
			ent = self.append('payment_invoice_items', {})
			ent.transaction_date = entry.transaction_date
			ent.payment_description = frappe.safe_decode(entry.description)
			ent.party_type = entry.party_type
			ent.party = entry.party
			#finbyz Changes Start
			ent.primary_customer = e.get('primary_customer')
			#finbyz Changes End
			ent.invoice = e.get('voucher_no')
			added_invoices += [ent.invoice]
			ent.invoice_type = "Sales Invoice" if entry.party_type == "Customer" else "Purchase Invoice"
			ent.invoice_date = e.get('posting_date')
			ent.outstanding_amount = e.get('outstanding_amount')
			ent.allocated_amount = min(float(e.get('outstanding_amount')), amount)
			amount -= float(e.get('outstanding_amount'))
			if (amount <= 5): break
	self.match_invoice_to_payment()
	self.populate_matching_vouchers()
	self.map_transactions_on_journal_entry()

def create_payment_entry(self, pe):
	payment = frappe.new_doc("Payment Entry")
	payment.posting_date = pe.transaction_date
	payment.payment_type = "Receive" if pe.party_type == "Customer" else "Pay"
	payment.primary_customer = pe.primary_customer
	payment.dont_replicate = pe.dont_replicate
	payment.company = self.company
	payment.mode_of_payment = pe.mode_of_payment
	payment.party_type = pe.party_type
	payment.party = pe.party
	payment.paid_to = self.bank_account if pe.party_type == "Customer" else self.payable_account
	payment.paid_from = self.receivable_account if pe.party_type == "Customer" else self.bank_account
	payment.paid_amount = payment.received_amount = abs(pe.amount)
	payment.reference_no = pe.description
	payment.reference_date = pe.transaction_date
	payment.save()
	for inv_entry in self.payment_invoice_items:
		if (pe.description != inv_entry.payment_description or pe.transaction_date != inv_entry.transaction_date): continue
		if (pe.party != inv_entry.party): continue
		reference = payment.append("references", {})
		reference.reference_doctype = inv_entry.invoice_type
		reference.reference_name = inv_entry.invoice
		reference.allocated_amount = inv_entry.allocated_amount
		reference.primary_customer = inv_entry.primary_customer
		print ("Adding invoice {0} {1}".format(reference.reference_name, reference.allocated_amount))
	payment.setup_party_account_field()
	payment.set_missing_values()
	#payment.set_exchange_rate()
	#payment.set_amounts()
	#print("Created payment entry {0}".format(payment.as_dict()))
	payment.save()
	return payment

def raise_exceptions(self):
	msg_list = []
	for warehouse, exceptions in iteritems(self.exceptions):
		deficiency = min(e["diff"] for e in exceptions)

		if ((exceptions[0]["voucher_type"], exceptions[0]["voucher_no"]) in
			frappe.local.flags.currently_saving):

			msg = _("{0} units of {1} needed in {2} to complete this transaction.").format(
				abs(deficiency), frappe.get_desk_link('Item', exceptions[0]["item_code"]),
				frappe.get_desk_link('Warehouse', warehouse))
		else:
			msg = _("{0} units of {1} needed in {2} on {3} {4} for {5} to complete this transaction.").format(
				abs(deficiency), frappe.get_desk_link('Item', exceptions[0]["item_code"]),
				frappe.get_desk_link('Warehouse', warehouse),
				exceptions[0]["posting_date"], exceptions[0]["posting_time"],
				frappe.get_desk_link(exceptions[0]["voucher_type"], exceptions[0]["voucher_no"]))

		if msg:
			msg_list.append(msg)

	# finbyz change
	allow_negative_stock = frappe.db.get_value("Company", self.company, "allow_negative_stock")

	if not allow_negative_stock:
		if msg_list:
			message = "\n\n".join(msg_list)
			if self.verbose:
				frappe.throw(message, NegativeStockError, title='Insufficient Stock')
			else:
				raise NegativeStockError(message)


def set_actual_qty(self):
	allow_negative_stock = cint(frappe.db.get_value("Stock Settings", None, "allow_negative_stock")) or cint(frappe.db.get_value("Company", self.company, "allow_negative_stock"))

	for d in self.get('items'):
		previous_sle = get_previous_sle({
			"item_code": d.item_code,
			"warehouse": d.s_warehouse or d.t_warehouse,
			"posting_date": self.posting_date,
			"posting_time": self.posting_time
		})

		# get actual stock at source warehouse
		d.actual_qty = previous_sle.get("qty_after_transaction") or 0

		# validate qty during submit
		if d.docstatus==1 and d.s_warehouse and not allow_negative_stock and flt(d.actual_qty, d.precision("actual_qty")) < flt(d.transfer_qty, d.precision("actual_qty")):
			frappe.throw(_("Row {0}: Quantity not available for {4} in warehouse {1} at posting time of the entry ({2} {3})").format(d.idx,
				frappe.bold(d.s_warehouse), formatdate(self.posting_date),
				format_time(self.posting_time), frappe.bold(d.item_code))
				+ '<br><br>' + _("Available quantity is {0}, you need {1}").format(frappe.bold(d.actual_qty),
					frappe.bold(d.transfer_qty)),
				NegativeStockError, title=_('Insufficient Stock'))

def get_available_item_locations(item_code, from_warehouses, required_qty):
	locations = []
	if frappe.get_cached_value('Item', item_code, 'has_serial_no'):
		locations = get_available_item_locations_for_serialized_item(item_code, from_warehouses, required_qty)
	elif frappe.get_cached_value('Item', item_code, 'has_batch_no'):
		locations = get_available_item_locations_for_batched_item(item_code, from_warehouses, required_qty)
	else:
		locations = get_available_item_locations_for_other_item(item_code, from_warehouses, required_qty)

	total_qty_available = sum(location.get('qty') for location in locations)

	remaining_qty = required_qty - total_qty_available

	if remaining_qty > 0:
		frappe.msgprint(_('{0} units of {1} is not available.')
			.format(remaining_qty, frappe.get_desk_link('Item', item_code)))

	return locations

def get_items_with_location_and_quantity(item_doc, item_location_map):
	available_locations = item_location_map.get(item_doc.item_code)
	locations = []

	remaining_stock_qty = item_doc.stock_qty
	while remaining_stock_qty > 0 and available_locations:
		item_location = available_locations.pop(0)
		item_location = frappe._dict(item_location)

		stock_qty = remaining_stock_qty if item_location.qty >= remaining_stock_qty else item_location.qty
		qty = stock_qty / (item_doc.conversion_factor or 1)

		uom_must_be_whole_number = frappe.db.get_value('UOM', item_doc.uom, 'must_be_whole_number')
		if uom_must_be_whole_number:
			qty = floor(qty)
			stock_qty = qty * item_doc.conversion_factor
			if not stock_qty: break

		serial_nos = None
		if item_location.serial_no:
			serial_nos = '\n'.join(item_location.serial_no[0: cint(stock_qty)])

		locations.append(frappe._dict({
			'qty': qty,
			'stock_qty': stock_qty,
			'warehouse': item_location.warehouse,
			'serial_no': serial_nos,
			'batch_no': item_location.batch_no
		}))

		remaining_stock_qty -= stock_qty

		qty_diff = item_location.qty - stock_qty
		# if extra quantity is available push current warehouse to available locations
		if qty_diff > 0:
			item_location.qty = qty_diff
			if item_location.serial_no:
				# set remaining serial numbers
				item_location.serial_no = item_location.serial_no[-qty_diff:]
			available_locations = [item_location] + available_locations

	# update available locations for the item
	item_location_map[item_doc.item_code] = available_locations
	return locations

#NewV16: Whitelisted set_item_locations with save=False and *args, **kwargs to align with ERPNext v16 PickList.set_item_locations RPC calls and prevent PermissionError
# def set_item_locations(self):
# 	items = self.aggregate_item_qty()
# 	self.item_location_map = frappe._dict()
# 
# 	from_warehouses = None
# 	if self.parent_warehouse:
# 		from_warehouses = frappe.db.get_descendants('Warehouse', self.parent_warehouse)
# 
# 	# reset
# 	self.delete_key('locations')
# 	for item_doc in items:
# 		item_code = item_doc.item_code
# 
# 		self.item_location_map.setdefault(item_code,
# 			get_available_item_locations(item_code, from_warehouses, self.item_count_map.get(item_code)))
# 
# 		locations = get_items_with_location_and_quantity(item_doc, self.item_location_map)
# 
# 		item_doc.idx = None
# 		item_doc.name = None
# 
# 		for row in locations:
# 			row.update({
# 				'picked_qty': row.stock_qty
# 			})
# 
# 			location = item_doc.as_dict()
# 			location.update(row)
# 			self.append('locations', location)
# 
# def set_item_locations(self):
# 	pass

@frappe.whitelist()
def set_item_locations(self, save=False, *args, **kwargs):
	pass

# NewV16: In ERPNext v16, PickList uses validate_picked_items and updates SO via update_reference_qty on submit.
# update_sales_order_item was removed from PickList in v16.
def pick_list_before_submit(self):
	for item in self.locations:
		# if the user has not entered any picked qty, set it to stock_qty, before submit
		# if item.picked_qty == 0:
		# 	item.picked_qty = item.stock_qty

		if not frappe.get_cached_value("Item", item.item_code, "has_serial_no"):
			continue
		if not item.serial_no:
			frappe.throw(
				_("Row #{0}: {1} does not have any available serial numbers in {2}").format(
					frappe.bold(item.idx), frappe.bold(item.item_code), frappe.bold(item.warehouse)
				),
				title=_("Serial Nos Required"),
			)
		if len(item.serial_no.split("\n")) == item.picked_qty:
			continue
		frappe.throw(
			_(
				"For item {0} at row {1}, count of serial numbers does not match with the picked quantity"
			).format(frappe.bold(item.item_code), frappe.bold(item.idx)),
			title=_("Quantity Mismatch"),
		)

def get_current_tax_amount(self, item, tax, item_tax_map):
	"""NewV16: renamed from get_current_tax_amount to get_current_tax_and_net_amount.
	Returns (current_net_amount, current_tax_amount) tuple to match v16 signature.
	For non-Unauthorized documents, delegates to v16 core."""
	if not _is_unauthorized(self.doc):
		return _core_get_current_tax_and_net_amount(self, item, tax, item_tax_map)

	tax_rate = self._get_tax_rate(tax, item_tax_map)
	current_tax_amount = 0.0
	current_net_amount = 0.0

	if tax_rate == NOT_APPLICABLE_TAX:
		return current_net_amount, current_tax_amount

	if tax.charge_type == "Actual":
		current_net_amount = item.net_amount
		actual = flt(tax.tax_amount, tax.precision("tax_amount"))
		distribution = self._actual_tax_distribution[tax.idx]
		if distribution.net_total:
			current_tax_amount = item.net_amount * actual / distribution.net_total
		elif item is self._items[distribution.last_idx]:
			current_tax_amount = actual

	elif tax.charge_type == "On Net Total":
		current_net_amount = item.net_amount
		current_tax_amount = (tax_rate / 100.0) * item.discounted_net_amount
	elif tax.charge_type == "On Previous Row Amount":
		current_net_amount = self.doc.get("taxes")[cint(tax.row_id) - 1].tax_amount_for_current_item
		current_tax_amount = (tax_rate / 100.0) * current_net_amount
	elif tax.charge_type == "On Previous Row Total":
		current_net_amount = self.doc.get("taxes")[cint(tax.row_id) - 1].grand_total_for_current_item
		current_tax_amount = (tax_rate / 100.0) * current_net_amount
	elif tax.charge_type == "On Item Quantity":
		current_tax_amount = tax_rate * item.qty
	else:
		base = self.get_item_taxable_base(item, tax)
		current_net_amount = base
		current_tax_amount = (tax_rate / 100.0) * base

	if not tax.get("dont_recompute_tax"):
		self.set_item_wise_tax(item, tax, tax_rate, current_tax_amount, current_net_amount)

	return current_net_amount, current_tax_amount

def determine_exclusive_rate(self):
	# NewV16: only "Unauthorized" documents need the ceramic calculation, the rest use v16 core
	if not _is_unauthorized(self.doc):
		return _core_determine_exclusive_rate(self)

	if not any((cint(tax.included_in_print_rate) for tax in self.doc.get("taxes"))):
		return

	for item in self.doc.get("items"):
		item_tax_map = self._load_item_tax_rate(item.item_tax_rate)
		cumulated_tax_fraction = 0
		for i, tax in enumerate(self.doc.get("taxes")):
			tax.tax_fraction_for_current_item , inclusive_tax_amount_per_qty = self.get_current_tax_fraction(tax, item_tax_map, item)
			if i==0:
				tax.grand_total_fraction_for_current_item = 1 + tax.tax_fraction_for_current_item
			else:
				tax.grand_total_fraction_for_current_item = \
					self.doc.get("taxes")[i-1].grand_total_fraction_for_current_item \
					+ tax.tax_fraction_for_current_item

			cumulated_tax_fraction += tax.tax_fraction_for_current_item
		if cumulated_tax_fraction and not self.discount_amount_applied and item.qty:
			# Finbyz Changes for Tax Calculation on Real Rate
			if self.doc.authority == "Unauthorized":
				# item.discounted_amount = item.discounted_rate * item.real_qty
				amount_diff = item.amount - item.discounted_amount
				if tax.tax_exclusive == 1:
					item.discounted_net_amount = flt(item.amount - amount_diff)
					item.net_amount = item.amount - ((flt(item.amount - amount_diff)) * cumulated_tax_fraction)
				else:
					item.discounted_net_amount = flt((item.amount - amount_diff) / (1 + cumulated_tax_fraction))
					item.net_amount = item.amount - (item.discounted_amount - item.discounted_net_amount)
				
				try:
					item.discounted_net_rate = flt(item.discounted_net_amount / item.real_qty)
				except:
					item.discounted_net_rate = 0
								
				
				item.net_rate = flt(item.net_amount / item.qty, item.precision("net_rate"))
			# Finbyz Changes end here.
			else:
				item.net_amount = flt(item.amount / (1 + cumulated_tax_fraction))
				item.net_rate = flt(item.net_amount / item.qty, item.precision("net_rate"))
			item.discount_percentage = flt(item.discount_percentage,
				item.precision("discount_percentage"))

			self._set_in_company_currency(item, ["net_rate", "net_amount"])

#NewV16: Updated calculate_taxes to initialize self.grand_total_diff and align with ERPNext v16 calculate_taxes structure while preserving authority logic
# def calculate_taxes(self):
# 	self.doc.rounding_adjustment = 0
# 	# maintain actual tax rate based on idx
# 	actual_tax_dict = dict([[tax.idx, flt(tax.tax_amount, tax.precision("tax_amount"))]
# 		for tax in self.doc.get("taxes") if tax.charge_type == "Actual"])
# 
# 	for n, item in enumerate(self.doc.get("items")):
# 		item_tax_map = self._load_item_tax_rate(item.item_tax_rate)
# 		for i, tax in enumerate(self.doc.get("taxes")):
# 			# tax_amount represents the amount of tax for the current step
# 			current_tax_amount = self.get_current_tax_amount(item, tax, item_tax_map)
# 
# 			# Adjust divisional loss to the last item
# 			if tax.charge_type == "Actual":
# 				actual_tax_dict[tax.idx] -= current_tax_amount
# 				if n == len(self.doc.get("items")) - 1:
# 					current_tax_amount += actual_tax_dict[tax.idx]
# 
# 			# accumulate tax amount into tax.tax_amount
# 			if tax.charge_type != "Actual" and \
# 				not (self.discount_amount_applied and self.doc.apply_discount_on=="Grand Total"):
# 					tax.tax_amount += current_tax_amount
# 
# 			# store tax_amount for current item as it will be used for
# 			# charge type = 'On Previous Row Amount'
# 			tax.tax_amount_for_current_item = current_tax_amount
# 
# 			# set tax after discount
# 			tax.tax_amount_after_discount_amount += current_tax_amount
# 
# 			current_tax_amount = self.get_tax_amount_if_for_valuation_or_deduction(current_tax_amount, tax)
# 
# 			# note: grand_total_for_current_item contains the contribution of
# 			# item's amount, previously applied tax and the current tax on that item
# 			if i==0:
# 				# Finbyz Changes Start
# 				if self.doc.authority == "Unauthorized":
# 					tax.grand_total_for_current_item = flt(item.discounted_net_amount + current_tax_amount)
# 				# Finbuz Changes End
# 				else:
# 					tax.grand_total_for_current_item = flt(item.net_amount + current_tax_amount)
# 			else:
# 				tax.grand_total_for_current_item = \
# 					flt(self.doc.get("taxes")[i-1].grand_total_for_current_item + current_tax_amount)
# 
# 			# set precision in the last item iteration
# 			if n == len(self.doc.get("items")) - 1:
# 				self.round_off_totals(tax)
# 				self.set_cumulative_total(i, tax)
# 
# 				self._set_in_company_currency(tax,
# 					["total", "tax_amount", "tax_amount_after_discount_amount"])
# 
# 				# adjust Discount Amount loss in last tax iteration
# 				if i == (len(self.doc.get("taxes")) - 1) and self.discount_amount_applied \
# 					and self.doc.discount_amount and self.doc.apply_discount_on == "Grand Total":
# 						self.doc.rounding_adjustment = flt(self.doc.grand_total
# 							- flt(self.doc.discount_amount) - tax.total,
# 							self.doc.precision("rounding_adjustment"))

def calculate_taxes(self):
	# NewV16: only "Unauthorized" documents need the ceramic calculation, the rest use v16 core
	if not _is_unauthorized(self.doc):
		return _core_calculate_taxes(self)

	self.grand_total_diff = 0
	self.doc.rounding_adjustment = 0

	doc = self.doc
	if not doc.get("taxes"):
		return

	# maintain actual tax rate based on idx
	actual_tax_dict = dict([[tax.idx, flt(tax.tax_amount, tax.precision("tax_amount"))]
		for tax in doc.get("taxes") if tax.charge_type == "Actual"])

	items = getattr(self, "_items", None) or doc.get("items")
	# NewV16: get_current_tax_and_net_amount reads self._actual_tax_distribution for "Actual" taxes;
	# core calculate_taxes builds it, so this override must build it too.
	self._items = items
	self.set_actual_tax_distribution()

	for n, item in enumerate(items):
		item_tax_map = self._load_item_tax_rate(item.item_tax_rate)
		for i, tax in enumerate(doc.get("taxes")):
			# tax_amount represents the amount of tax for the current step
			current_net_amount, current_tax_amount = self.get_current_tax_and_net_amount(item, tax, item_tax_map)

			# Adjust divisional loss to the last item
			if tax.charge_type == "Actual":
				actual_tax_dict[tax.idx] -= current_tax_amount
				# NewV16: put the remainder on the last item the tax applies to (same as core)
				if n == self._actual_tax_distribution[tax.idx].last_idx:
					current_tax_amount += actual_tax_dict[tax.idx]

			# accumulate tax amount into tax.tax_amount
			if tax.charge_type != "Actual" and \
				not (self.discount_amount_applied and doc.apply_discount_on == "Grand Total"):
					tax.tax_amount += current_tax_amount
					tax.net_amount += current_net_amount

			# store tax_amount for current item as it will be used for
			# charge type = 'On Previous Row Amount'
			tax.tax_amount_for_current_item = current_tax_amount

			# set tax after discount
			tax.tax_amount_after_discount_amount += current_tax_amount

			current_tax_amount = self.get_tax_amount_if_for_valuation_or_deduction(current_tax_amount, tax)

			# note: grand_total_for_current_item contains the contribution of
			# item's amount, previously applied tax and the current tax on that item
			if i == 0:
				# Finbyz Changes Start
				if getattr(doc, "authority", None) == "Unauthorized":
					tax.grand_total_for_current_item = flt(item.discounted_net_amount + current_tax_amount)
				# Finbyz Changes End
				else:
					tax.grand_total_for_current_item = flt(item.net_amount + current_tax_amount)
			else:
				tax.grand_total_for_current_item = \
					flt(doc.get("taxes")[i-1].grand_total_for_current_item + current_tax_amount)

	discount_amount_applied = self.discount_amount_applied
	if doc.apply_discount_on == "Grand Total" and (
		discount_amount_applied or doc.discount_amount or doc.additional_discount_percentage
	):
		tax_amount_precision = doc.taxes[0].precision("tax_amount")

		for i, tax in enumerate(doc.taxes):
			if discount_amount_applied:
				tax.tax_amount_after_discount_amount = flt(
					tax.tax_amount_after_discount_amount, tax_amount_precision
				)

			self.set_cumulative_total(i, tax)

		if not discount_amount_applied:
			self.grand_total_for_distributing_discount = doc.taxes[-1].total
		else:
			self.grand_total_diff = flt(
				self.grand_total_for_distributing_discount - doc.discount_amount - doc.taxes[-1].total,
				doc.precision("grand_total"),
			)

	for i, tax in enumerate(doc.taxes):
		self.round_off_totals(tax)
		self._set_in_company_currency(
			tax, ["tax_amount", "tax_amount_after_discount_amount", "net_amount"]
		)

		self.round_off_base_values(tax)
		self.set_cumulative_total(i, tax)

		self._set_in_company_currency(tax, ["total"])

	if hasattr(self, "adjust_rounding_in_item_wise_tax_details"):
		self.adjust_rounding_in_item_wise_tax_details()

@frappe.whitelist()
def get_transactions(self, arg=None):
	doctypes = list(set(frappe.db.sql_list("""select parent
			from `tabDocField` df where fieldname='naming_series'""")
		+ frappe.db.sql_list("""select dt from `tabCustom Field`
			where fieldname='naming_series'""")))

	doctypes = list(set(get_doctypes_with_read()).intersection(set(doctypes)))
	prefixes = ""
	for d in doctypes:
		options = ""
		try:
			options = self.get_options(d)
		except frappe.DoesNotExistError:
			frappe.msgprint(_('Unable to find DocType {0}').format(d))
			#frappe.pass_does_not_exist_error()
			continue
			
		#finbyz
		if options:
			options = get_naming_series_options(d)
			prefixes = prefixes + "\n" + options
	prefixes.replace("\n\n", "\n")
	prefixes = sorted(list(set(prefixes.split("\n"))))

	custom_prefixes = frappe.get_all('DocType', fields=["autoname"],
		filters={"name": ('not in', doctypes), "autoname":('like', '%.#%'), 'module': ('not in', ['Core'])})
	if custom_prefixes:
		prefixes = prefixes + [d.autoname.rsplit('.', 1)[0] for d in custom_prefixes]

	prefixes = "\n".join(sorted(prefixes))

	return {
		"transactions": "\n".join([''] + sorted(doctypes)),
		"prefixes": prefixes
	}

#finbyz
def get_naming_series_options(doctype):
	meta = frappe.get_meta(doctype)
	options = meta.get_field("naming_series").options.split("\n")	
	options_list = []

	fields = [d.fieldname for d in meta.fields]
	# frappe.msgprint(str(len(options)))

	for option in options:
		parts = option.split('.')

		if parts[-1] == "#" * len(parts[-1]):
			del parts[-1]

		naming_str = parse_naming_series(parts)
		series = {}
		dynamic_field = {}
		field_list = []
		
		for part in parts:
			if part in fields:
				field_list.append(part)
				dynamic_field[part] = (frappe.db.sql_list("select distinct {field} from `tab{doctype}` where {field} is not NULL".format(field=part, doctype=doctype)))
	
		import itertools
		if dynamic_field.items():
			pair = [(k, v) for k, v in dynamic_field.items()]
			key = [item[0] for item in pair]
			value = [item[1] for item in pair]

			combination = list(itertools.product(*value))
			for item in combination:
				name = naming_str
				for k, v in zip(key, item):
					name = name.replace(k, v)

				options_list.append(name)
		
	return "\n".join(options_list)

#check for item quantity available in stock
def actual_amt_check(self):
	if self.batch_no and not self.get("allow_negative_stock"):
		batch_bal_after_transaction = flt(frappe.db.sql("""select sum(actual_qty)
			from `tabStock Ledger Entry`
			where warehouse=%s and item_code=%s and batch_no=%s""",
			(self.warehouse, self.item_code, self.batch_no))[0][0])

		if batch_bal_after_transaction < 0:
			frappe.throw(_("Stock balance in Batch {0} will become negative {1} for Item {2} at Warehouse {3}")
				.format(self.batch_no, batch_bal_after_transaction, self.item_code, self.warehouse))

		batch_bal_after_transaction_without_warehouse = flt(frappe.db.sql("""select sum(actual_qty)
			from `tabStock Ledger Entry`
			where item_code=%s and batch_no=%s""",
			(self.item_code, self.batch_no))[0][0])

		picked_qty = flt(frappe.db.sql("""select sum(qty - (delivered_qty + wastage_qty))
			from `tabPick List Item` as pli
			JOIN `tabPick List` as pl on pl.name = pli.parent
			where pli.item_code=%s and pli.batch_no=%s and pl.docstatus = 1""",
			(self.item_code, self.batch_no))[0][0])

		if batch_bal_after_transaction_without_warehouse - picked_qty < 0:
			frappe.throw(_("Stock balance after Picked Qty in Batch {0} will become negative {1} for Item {2}")
				.format(self.batch_no, (batch_bal_after_transaction - picked_qty), self.item_code))

from erpnext.stock.doctype.stock_entry.stock_entry import StockEntry
class CustomStockEntry(StockEntry):
	# NewV16: core signature takes allow_negative_stock / via_landed_cost_voucher (Landed Cost
	# Voucher and Repost Item Valuation pass them). Keep the Ceramic rule (Company flag allows
	# negative stock) and let core post the legs, including the v16 batch rate recalculation.
	def update_stock_ledger(self, allow_negative_stock=False, via_landed_cost_voucher=False):
		allow_negative_stock = allow_negative_stock or cint(
			frappe.db.get_value("Company", self.company, "allow_negative_stock")
		)
		return super().update_stock_ledger(
			allow_negative_stock=allow_negative_stock, via_landed_cost_voucher=via_landed_cost_voucher
		)
