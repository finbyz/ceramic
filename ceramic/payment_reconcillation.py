# from __future__ import unicode_literals

# import frappe
# from frappe import _, msgprint
# from frappe.model.document import Document
# from frappe.utils import flt, getdate, nowdate, today
# from frappe.utils.background_jobs import enqueue, get_jobs

# import erpnext
# from erpnext.accounts.utils import get_outstanding_invoices, reconcile_against_document
# from erpnext.controllers.accounts_controller import get_advance_payment_entries
# from erpnext.accounts.report.accounts_receivable.accounts_receivable import ReceivablePayableReport
# from erpnext.accounts.party import get_party_account

# # from frappe import utils,utils
# # from frappe.utils.data import flt
# # # from ceramic.ceramic.report.accounts_receivable_ceramic.accounts_receivable_ceramic import ReceivablePayableReport

# def execute():
# 	enqueue(execute_background, queue= "long", timeout= 10800)
# 	# execute_background()

# def execute_background(filters=None):
# 	company_list = frappe.db.get_all("Company", {
# 			"name": ("in","Millennium Vitrified Tiles Pvt. Ltd.","Millennium Vitrified Tiles Pvt. Ltd. Testing")
# 			} , pluck= 'name', order_by= "authority ASC")

# 	for company in company_list:
# 		filters = {"company": company , "range1": "30", "range2": "60", "range3": "90",
# 			"range4": "120", "ageing_based_on": "Posting Date", "report_date": frappe.utils.nowdate()}

# 		for party_type in ["receivable","payable"]:
# 			party_list=[]

# 			if party_type == "payable":
# 				args = {
# 					"party_type": "Supplier",
# 					"naming_by": ["Buying Settings", "supp_master_name"],
# 				}

# 			if party_type == "receivable":
# 				args = {
# 					"party_type": "Customer",
# 					"naming_by": ["Selling Settings", "cust_master_name"],
# 				}

# 			data = ReceivablePayableReport(filters).run(args)

# 			for each in data[1]:
# 				if each['party'] not in party_list:
# 					party_list.append(each['party'])

# 			for party in party_list:
# 				payment_reconcile(company, party_type, party)


# @frappe.whitelist()
# def get_unreconciled_entries(self):
# 	get_nonreconciled_payment_entries(self)
# 	get_invoice_entries(self)

# def get_nonreconciled_payment_entries(self):
# 	check_mandatory_to_fetch(self)

# 	payment_entries = get_payment_entries(self)
# 	journal_entries = get_jv_entries(self)

# 	if self.party_type in ["Customer", "Supplier"]:
# 		dr_or_cr_notes = get_dr_or_cr_notes(self)
# 	else:
# 		dr_or_cr_notes = []

# 	non_reconciled_payments = payment_entries + journal_entries + dr_or_cr_notes
# 	if self.payment_limit:
# 		non_reconciled_payments = non_reconciled_payments[:self.payment_limit]

# 	non_reconciled_payments = sorted(non_reconciled_payments, key=lambda k: k['posting_date'] or getdate(nowdate()))

# 	add_payment_entries(self, non_reconciled_payments)

# def get_payment_entries(self):
# 	order_doctype = "Sales Order" if self.party_type=="Customer" else "Purchase Order"
# 	condition = get_conditions(self, get_payments=True)
# 	payment_entries = get_advance_payment_entries(self.party_type, self.party,
# 		self.receivable_payable_account, order_doctype, against_all_orders=True, limit=self.payment_limit,
# 		condition=condition)
# 	return payment_entries

# def get_jv_entries(self):
# 	condition = get_conditions(self)
# 	dr_or_cr = ("credit_in_account_currency" if erpnext.get_party_account_type(self.party_type) == 'Receivable'
# 		else "debit_in_account_currency")

# 	bank_account_condition = "t2.against_account like %(bank_cash_account)s" \
# 			if self.bank_cash_account else "1=1"

# 	journal_entries = frappe.db.sql("""
# 		select
# 			"Journal Entry" as reference_type, t1.name as reference_name,
# 			t1.posting_date, t1.remark as remarks, t2.name as reference_row,
# 			{dr_or_cr} as amount, t2.is_advance,
# 			t2.account_currency as currency
# 		from
# 			`tabJournal Entry` t1, `tabJournal Entry Account` t2
# 		where
# 			t1.name = t2.parent and t1.docstatus = 1 and t2.docstatus = 1
# 			and t2.party_type = %(party_type)s and t2.party = %(party)s
# 			and t2.account = %(account)s and {dr_or_cr} > 0 {condition}
# 			and (t2.reference_type is null or t2.reference_type = '' or
# 				(t2.reference_type in ('Sales Order', 'Purchase Order')
# 					and t2.reference_name is not null and t2.reference_name != ''))
# 			and (CASE
# 				WHEN t1.voucher_type in ('Debit Note', 'Credit Note')
# 				THEN 1=1
# 				ELSE {bank_account_condition}
# 			END)
# 		order by t1.posting_date
# 		""".format(**{
# 			"dr_or_cr": dr_or_cr,
# 			"bank_account_condition": bank_account_condition,
# 			"condition": condition
# 		}), {
# 			"party_type": self.party_type,
# 			"party": self.party,
# 			"account": self.receivable_payable_account,
# 			"bank_cash_account": "%%%s%%" % self.bank_cash_account
# 		}, as_dict=1)

# 	return list(journal_entries)

# def get_dr_or_cr_notes(self):
# 	condition = get_conditions(self, get_return_invoices=True)
# 	dr_or_cr = ("credit_in_account_currency"
# 		if erpnext.get_party_account_type(self.party_type) == 'Receivable' else "debit_in_account_currency")

# 	reconciled_dr_or_cr =  ("debit_in_account_currency"
# 		if dr_or_cr == "credit_in_account_currency" else "credit_in_account_currency")

# 	voucher_type = ('Sales Invoice'
# 		if self.party_type == 'Customer' else "Purchase Invoice")

# 	return frappe.db.sql(""" SELECT doc.name as reference_name, %(voucher_type)s as reference_type,
# 			(sum(gl.{dr_or_cr}) - sum(gl.{reconciled_dr_or_cr})) as amount, doc.posting_date,
# 			account_currency as currency
# 		FROM `tab{doc}` doc, `tabGL Entry` gl
# 		WHERE
# 			(doc.name = gl.against_voucher or doc.name = gl.voucher_no)
# 			and doc.{party_type_field} = %(party)s
# 			and doc.is_return = 1 and ifnull(doc.return_against, "") = ""
# 			and gl.against_voucher_type = %(voucher_type)s
# 			and doc.docstatus = 1 and gl.party = %(party)s
# 			and gl.party_type = %(party_type)s and gl.account = %(account)s
# 			and gl.is_cancelled = 0 {condition}
# 		GROUP BY doc.name
# 		Having
# 			amount > 0
# 		ORDER BY doc.posting_date
# 	""".format(
# 		doc=voucher_type,
# 		dr_or_cr=dr_or_cr,
# 		reconciled_dr_or_cr=reconciled_dr_or_cr,
# 		party_type_field=frappe.scrub(self.party_type),
# 		condition=condition or ""),
# 		{
# 			'party': self.party,
# 			'party_type': self.party_type,
# 			'voucher_type': voucher_type,
# 			'account': self.receivable_payable_account
# 		}, as_dict=1)

# # def get_advance_payment_entries(self, party_type, party, party_account, order_doctype,
# # 		order_list=None, include_unallocated=True, against_all_orders=False, limit=None, condition=None):
# # 	party_account_field = "paid_from" if party_type == "Customer" else "paid_to"
# # 	currency_field = "paid_from_account_currency" if party_type == "Customer" else "paid_to_account_currency"
# # 	payment_type = "Receive" if party_type == "Customer" else "Pay"
# # 	exchange_rate_field = "source_exchange_rate" if payment_type == "Receive" else "target_exchange_rate"

# # 	payment_entries_against_order, unallocated_payment_entries = [], []
# # 	limit_cond = "limit %s" % limit if limit else ""

# # 	if order_list or against_all_orders:
# # 		if order_list:
# # 			reference_condition = " and t2.reference_name in ({0})" \
# # 				.format(', '.join(['%s'] * len(order_list)))
# # 		else:
# # 			reference_condition = ""
# # 			order_list = []

# # 		payment_entries_against_order = frappe.db.sql("""
# # 			select
# # 				"Payment Entry" as reference_type, t1.name as reference_name,
# # 				t1.remarks, t2.allocated_amount as amount, t2.name as reference_row,
# # 				t2.reference_name as against_order, t1.posting_date,
# # 				t1.{0} as currency, t1.{4} as exchange_rate
# # 			from `tabPayment Entry` t1, `tabPayment Entry Reference` t2
# # 			where
# # 				t1.name = t2.parent and t1.{1} = %s and t1.payment_type = %s
# # 				and t1.party_type = %s and t1.party = %s and t1.docstatus = 1
# # 				and t2.reference_doctype = %s {2}
# # 			order by t1.posting_date {3}
# # 		""".format(currency_field, party_account_field, reference_condition, limit_cond, exchange_rate_field),
# # 													  [party_account, payment_type, party_type, party,
# # 													   order_doctype] + order_list, as_dict=1)

# # 	if include_unallocated:
# # 		new_condition = " and pe.company = '{0}' ".format(self.company)
# # 		new_condition += " and pe.posting_date >= {0}".format(frappe.db.escape(self.from_payment_date)) if self.from_payment_date else ""
# # 		new_condition += " and pe.posting_date <= {0}".format(frappe.db.escape(self.to_payment_date)) if self.to_payment_date else ""

# # 		if self.minimum_payment_amount:
# # 			new_condition += " and pe.unallocated_amount >= {0}".format(flt(self.minimum_payment_amount))
# # 		if self.maximum_payment_amount:
# # 			new_condition += " and pe.unallocated_amount <= {0}".format(flt(self.maximum_payment_amount))

# # 		company_authority = frappe.db.get_value("Company", self.company, "authority")

# # 		if company_authority == "Unauthorized":
# # 			new_condition += " and pe.authority = 'Unauthorized' and pe.pe_ref is null "

# # 		elif company_authority == "Authorized":
# # 			join_cond = "LEFT JOIN `tabPayment Entry` as pe2 on pe2.name = pe.pe_ref"
# # 			new_condition += " and pe.authority = 'Authorized' and pe.primary_customer = pe2.party"

# # 		unallocated_payment_entries = frappe.db.sql("""
# # 				select 
# # 					"Payment Entry" as reference_type, pe.name as reference_name, pe.posting_date,
# # 					pe.remarks, pe.unallocated_amount as amount, pe.{2} as exchange_rate, pe.{3} as currency
# # 				from 
# # 					`tabPayment Entry` as pe
# # 					{join_cond}
# # 				where
# # 					pe.{0} = %s and pe.party_type = %s and pe.party = %s and pe.payment_type = %s
# # 					and pe.docstatus = 1 and pe.unallocated_amount > 0 {condition}
# # 				order by pe.posting_date {1}
# # 			""".format(party_account_field, limit_cond, exchange_rate_field, currency_field, condition=new_condition, join_cond=join_cond),
# # 			(party_account, party_type, party, payment_type), as_dict=1)

# # 	return list(payment_entries_against_order) + list(unallocated_payment_entries)


# def add_payment_entries(self, non_reconciled_payments):
# 	self.set('payments', [])

# 	for payment in non_reconciled_payments:
# 		row = self.append('payments', frappe._dict({}))
# 		row.update(payment)

# def get_invoice_entries(self):
# 	#Fetch JVs, Sales and Purchase Invoices for 'invoices' to reconcile against

# 	condition = get_conditions(self, get_invoices=True)

# 	non_reconciled_invoices = get_outstanding_invoices(self.party_type, self.party,
# 		self.receivable_payable_account, condition=condition)

# 	if frappe.db.get_value("Company",self.company,"authority") == "Unauthorized":

# 		for invoice_row in non_reconciled_invoices:
# 			if invoice_row.voucher_type == "Sales Invoice" and frappe.db.get_value("Sales Invoice",invoice_row.voucher_no,"si_ref"):
# 				non_reconciled_invoices.remove(invoice_row)

# 	if self.invoice_limit:
# 		non_reconciled_invoices = non_reconciled_invoices[:self.invoice_limit]

# 	add_invoice_entries(self, non_reconciled_invoices)

# def add_invoice_entries(self, non_reconciled_invoices):
# 	#Populate 'invoices' with JVs and Invoices to reconcile against
# 	self.set('invoices', [])

# 	for entry in non_reconciled_invoices:
# 		inv = self.append('invoices', frappe._dict({}))
# 		inv.invoice_type = entry.get('voucher_type')
# 		inv.invoice_number = entry.get('voucher_no')
# 		inv.invoice_date = entry.get('posting_date')
# 		inv.amount = flt(entry.get('invoice_amount'))
# 		inv.currency = entry.get('currency')
# 		inv.outstanding_amount = flt(entry.get('outstanding_amount'))
# 		inv.original_outstanding_amount = flt(entry.get('outstanding_amount')) # Finbyz Changes

# @frappe.whitelist()
# def allocate_entries(self, args):
# 	validate_entries(self)
# 	entries = []
# 	for pay in args.get('payments',[]):
# 		pay.update({'unreconciled_amount': flt(pay.get('amount'))})
# 		for inv in args.get('invoices',[]):

# 			if flt(pay.get('amount')) >= flt(inv.get('outstanding_amount')):
# 				res = get_allocated_entry(self, pay, inv, flt(inv.get('outstanding_amount')))
# 				pay.update({'amount':flt(pay.get('amount')) - flt(inv.get('outstanding_amount'))})
# 				inv.update({'outstanding_amount':0})

# 			else:
# 				res = get_allocated_entry(self, pay, inv, flt(pay.get('amount')))
# 				inv.update({'outstanding_amount':flt(inv.get('outstanding_amount')) - flt(pay.get('amount'))})
# 				pay.update({'amount':0})

# 			if pay.get('amount') == 0:
# 				entries.append(res)
# 				break
# 			elif inv.get('outstanding_amount') == 0:
# 				entries.append(res)
# 				continue
# 		else:
# 			break

# 	self.set('allocation', [])
# 	for entry in entries:
# 		if entry['allocated_amount'] != 0:
# 			row = self.append('allocation', frappe._dict({}))
# 			row.update(entry)

# def get_allocated_entry(self, pay, inv, allocated_amount):
# 	return frappe._dict({
# 		'reference_type': pay.get('reference_type'),
# 		'reference_name': pay.get('reference_name'),
# 		'reference_row': pay.get('reference_row'),
# 		'invoice_type': inv.get('invoice_type'),
# 		'invoice_number': inv.get('invoice_number'),
# 		'unreconciled_amount': pay.get('unreconciled_amount'),
# 		'amount': pay.get('amount'),
# 		'allocated_amount': allocated_amount,
# 		'difference_amount': pay.get('difference_amount')
# 	})

# @frappe.whitelist()
# def reconcile(self):
# 	validate_allocation(self)
# 	dr_or_cr = ("credit_in_account_currency"
# 		if erpnext.get_party_account_type(self.party_type) == 'Receivable' else "debit_in_account_currency")

# 	entry_list = []
# 	dr_or_cr_notes = []
# 	for row in self.get('allocation'):
# 		reconciled_entry = []
# 		if row.invoice_number and row.allocated_amount:
# 			if row.reference_type in ['Sales Invoice', 'Purchase Invoice']:
# 				reconciled_entry = dr_or_cr_notes
# 			else:
# 				reconciled_entry = entry_list

# 			reconciled_entry.append(get_payment_details(self, row, dr_or_cr))
# 	if entry_list:
# 		reconcile_against_document(entry_list)

# 	if dr_or_cr_notes:
# 		reconcile_dr_cr_note(dr_or_cr_notes, self.company)

# 	# msgprint(_("Successfully Reconciled"))
# 	# get_unreconciled_entries(self)

# def get_payment_details(self, row, dr_or_cr):
# 	return frappe._dict({
# 		'voucher_type': row.get('reference_type'),
# 		'voucher_no' : row.get('reference_name'),
# 		'voucher_detail_no' : row.get('reference_row'),
# 		'against_voucher_type' : row.get('invoice_type'),
# 		'against_voucher'  : row.get('invoice_number'),
# 		'account' : self.receivable_payable_account,
# 		'party_type': self.party_type,
# 		'party': self.party,
# 		'is_advance' : row.get('is_advance'),
# 		'dr_or_cr' : dr_or_cr,
# 		'unreconciled_amount': flt(row.get('unreconciled_amount')),
# 		'unadjusted_amount' : flt(row.get('amount')),
# 		'allocated_amount' : flt(row.get('allocated_amount')),
# 		'difference_amount': flt(row.get('difference_amount')),
# 		'difference_account': row.get('difference_account')
# 	})

# def check_mandatory_to_fetch(self):
# 	for fieldname in ["company", "party_type", "party", "receivable_payable_account"]:
# 		if not self.get(fieldname):
# 			frappe.throw(_("Please select {0} first").format(self.meta.get_label(fieldname)))

# def validate_entries(self):
# 	if not self.get("invoices"):
# 		frappe.throw(_("No records found in the Invoices table"))

# 	if not self.get("payments"):
# 		frappe.throw(_("No records found in the Payments table"))

# def validate_allocation(self):
# 	unreconciled_invoices = frappe._dict()

# 	for inv in self.get("invoices"):
# 		unreconciled_invoices.setdefault(inv.invoice_type, {}).setdefault(inv.invoice_number, inv.original_outstanding_amount) # Finbyz Changes

# 	invoices_to_reconcile = []
# 	remove_entry_list = []
# 	for row in self.get("allocation"):
# 		if row.invoice_type and row.invoice_number and row.allocated_amount:
# 			if row.reference_type == "Payment Entry" and row.invoice_type == "Sales Invoice" and row.reference_name:

# 				authorized_invoice_party, invoice_ref = frappe.db.get_value("Sales Invoice", row.invoice_number, ["customer","si_ref"])
				
# 				company_authority = frappe.db.get_value("Company", self.company, "authority")

# 				if invoice_ref:
# 					if company_authority == "Authorized":
# 						unauthorized_invoice_party = frappe.db.get_value("Sales Invoice", invoice_ref, "customer")

# 						validate_party = frappe.db.sql(f"""
# 							select
# 								pe.name
# 							from
# 								`tabPayment Entry` as pe
# 								JOIN `tabPayment Entry` as pe2 on pe2.name = pe.pe_ref
# 							where
# 								pe.name = '{row.reference_name}' and pe.docstatus = 1 and pe2.docstatus = 1
# 								and pe.authority = "Authorized" and pe2.authority = "Unauthorized"
# 								and pe.party = '{authorized_invoice_party}' and pe2.party = '{unauthorized_invoice_party}'
# 								and pe.unallocated_amount >= {row.allocated_amount} and pe2.unallocated_amount >= {row.allocated_amount}
# 						""")
						
# 					elif company_authority == "Unauthorized":
# 						validate_party = False

# 					if not validate_party:
# 						remove_entry_list.append(row)	

# 	for i in remove_entry_list:
# 		self.allocation.remove(i)

# 	# [self.allocation.remove(x) for x in remove_entry_list]

# 	for row in self.get("allocation"):
# 		if row.invoice_type and row.invoice_number and row.allocated_amount:
# 			invoices_to_reconcile.append(row.invoice_number)

# 			if flt(row.amount) - flt(row.allocated_amount) < 0:
# 				frappe.throw(_("Row {0}: Allocated amount {1} must be less than or equal to remaining payment amount {2}")
# 					.format(row.idx, row.allocated_amount, row.amount))

# 			invoice_outstanding = unreconciled_invoices.get(row.invoice_type, {}).get(row.invoice_number)
# 			if flt(row.allocated_amount) - invoice_outstanding > 0.009:
# 				frappe.throw(_("Row {0}: Allocated amount {1} must be less than or equal to invoice outstanding amount {2}")
# 					.format(row.idx, row.allocated_amount, invoice_outstanding))



# 	if not invoices_to_reconcile:
# 		frappe.throw(_("No records found in Allocation table"))

# def get_conditions(self, get_invoices=False, get_payments=False, get_return_invoices=False):
# 	condition = " and company = '{0}' ".format(self.company)

# 	if get_invoices:
# 		condition += " and posting_date >= {0}".format(frappe.db.escape(self.from_invoice_date)) if self.from_invoice_date else ""
# 		condition += " and posting_date <= {0}".format(frappe.db.escape(self.to_invoice_date)) if self.to_invoice_date else ""
# 		dr_or_cr = ("debit_in_account_currency" if erpnext.get_party_account_type(self.party_type) == 'Receivable'
# 			else "credit_in_account_currency")

# 		if self.minimum_invoice_amount:
# 			condition += " and `{0}` >= {1}".format(dr_or_cr, flt(self.minimum_invoice_amount))
# 		if self.maximum_invoice_amount:
# 			condition += " and `{0}` <= {1}".format(dr_or_cr, flt(self.maximum_invoice_amount))

# 	elif get_return_invoices:
# 		condition = " and doc.company = '{0}' ".format(self.company)
# 		condition += " and doc.posting_date >= {0}".format(frappe.db.escape(self.from_payment_date)) if self.from_payment_date else ""
# 		condition += " and doc.posting_date <= {0}".format(frappe.db.escape(self.to_payment_date)) if self.to_payment_date else ""
# 		dr_or_cr = ("gl.debit_in_account_currency" if erpnext.get_party_account_type(self.party_type) == 'Receivable'
# 			else "gl.credit_in_account_currency")

# 		if self.minimum_invoice_amount:
# 			condition += " and `{0}` >= {1}".format(dr_or_cr, flt(self.minimum_payment_amount))
# 		if self.maximum_invoice_amount:
# 			condition += " and `{0}` <= {1}".format(dr_or_cr, flt(self.maximum_payment_amount))

# 	else:
# 		condition += " and posting_date >= {0}".format(frappe.db.escape(self.from_payment_date)) if self.from_payment_date else ""
# 		condition += " and posting_date <= {0}".format(frappe.db.escape(self.to_payment_date)) if self.to_payment_date else ""

# 		if self.minimum_payment_amount:
# 			condition += " and unallocated_amount >= {0}".format(flt(self.minimum_payment_amount)) if get_payments \
# 				else " and total_debit >= {0}".format(flt(self.minimum_payment_amount))
# 		if self.maximum_payment_amount:
# 			condition += " and unallocated_amount <= {0}".format(flt(self.maximum_payment_amount)) if get_payments \
# 				else " and total_debit <= {0}".format(flt(self.maximum_payment_amount))

# 		if (get_payments and frappe.db.get_value("Company", self.company, "authority") == "Unauthorized"):
# 			condition += " and authority = 'Unauthorized' and pe_ref is null "

# 	return condition

# def reconcile_dr_cr_note(dr_cr_notes, company):
# 	for inv in dr_cr_notes:
# 		voucher_type = ('Credit Note'
# 			if inv.voucher_type == 'Sales Invoice' else 'Debit Note')

# 		reconcile_dr_or_cr = ('debit_in_account_currency'
# 			if inv.dr_or_cr == 'credit_in_account_currency' else 'credit_in_account_currency')

# 		company_currency = erpnext.get_company_currency(company)

# 		jv = frappe.get_doc({
# 			"doctype": "Journal Entry",
# 			"voucher_type": voucher_type,
# 			"posting_date": today(),
# 			"company": company,
# 			"multi_currency": 1 if inv.currency != company_currency else 0,
# 			"accounts": [
# 				{
# 					'account': inv.account,
# 					'party': inv.party,
# 					'party_type': inv.party_type,
# 					inv.dr_or_cr: abs(inv.allocated_amount),
# 					'reference_type': inv.against_voucher_type,
# 					'reference_name': inv.against_voucher,
# 					'cost_center': erpnext.get_default_cost_center(company)
# 				},
# 				{
# 					'account': inv.account,
# 					'party': inv.party,
# 					'party_type': inv.party_type,
# 					reconcile_dr_or_cr: (abs(inv.allocated_amount)
# 						if abs(inv.unadjusted_amount) > abs(inv.allocated_amount) else abs(inv.unadjusted_amount)),
# 					'reference_type': inv.voucher_type,
# 					'reference_name': inv.voucher_no,
# 					'cost_center': erpnext.get_default_cost_center(company)
# 				}
# 			]
# 		})
# 		jv.flags.ignore_mandatory = True
# 		jv.submit()



# def payment_reconcile(company, party_type, party):
# 	# from erpnext.accounts.doctype.payment_reconciliation.payment_reconciliation import PaymentReconciliation as payment

# 	cpr = frappe.new_doc("Payment Reconciliation")
# 	cpr.company = company
# 	cpr.invoices, cpr.payments ,cpr.allocation = [],[],[]
# 	cpr.party_type = "Customer" if party_type == "receivable" else "Supplier"
# 	cpr.party=party

# 	done = False

# 	try:
# 		cpr.receivable_payable_account = get_party_account(cpr.party_type,cpr.party,cpr.company)
# 		get_unreconciled_entries(cpr)

# 		if cpr.get('payments',[]) and cpr.get('invoices',[]):
# 			allocate_entries(cpr,{"invoices":cpr.invoices,"payments":cpr.payments})
# 			if cpr.allocation:
				
# 				reconcile(cpr)
# 				print(f"reconciled for {cpr.party}")
# 				done = True
# 				return True

# 	except:
# 		frappe.log_error(frappe.get_traceback(),f'error when reconsiling for {cpr.party_type} {cpr.party} ')
# 		print(f"error log for {cpr.party_type} {cpr.party}")
# 		return False

# 	# if done:
# 	# 	frappe.db.commit()