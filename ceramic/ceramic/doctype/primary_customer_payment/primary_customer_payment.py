# -*- coding: utf-8 -*-
# Copyright (c) 2020, Finbyz and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
import frappe,erpnext,json
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate, flt
from erpnext.accounts.utils import get_balance_on,get_account_currency
from erpnext.accounts.doctype.payment_entry.payment_entry import get_outstanding_reference_documents
from six import string_types
from collections import defaultdict
from ceramic.ceramic.doc_events.payment_entry import get_outstanding_reference_document


class PrimaryCustomerPayment(Document):
	def validate(self):
		self.clear_unallocated_reference_document_rows()
		self.set_amounts()
	
	# it will clear Primary Customer Payment Reference entries where allocated_amount is 0
	def clear_unallocated_reference_document_rows(self):
		self.set("references", self.get("references", {"allocated_amount": ["not in", [0, None, ""]]}))
		frappe.db.sql("""delete from `tabPrimary Customer Payment Reference`
			where parent = %s and allocated_amount = 0""", self.name)

	def on_submit(self):
		if (self.total_allocated_amount + self.unallocated_amount) != self.paid_amount:
			frappe.throw("Total Allocated Amount + Unallocated Amount cannot be different than Paid Amount")
		self.create_primay_customer_payment_entry()

	def before_cancel(self):
		self.cancel_primay_customer_payment_entry()
	
	def create_primay_customer_payment_entry(self):
		reference_dict={}
		final_reference_dict = defaultdict(list)
		references_has_primary_customer = False
		for reference in self.references:
			#it will create dict for Primary Customer Payment Reference Entries
			reference_dict=dict(([(reference.customer,[{reference.reference_doctype,reference.reference_name,reference.due_date,reference.total_amount,reference.outstanding_amount,reference.allocated_amount}])]))
			# if primary customer is equal to customer selected from Primary Customer Payment Reference then it will append all values with unallocated amount
			if reference.customer == self.primary_customer and references_has_primary_customer==False:
				references_has_primary_customer = True
				final_reference_dict[reference.customer].append({
					'reference_doctype': reference.reference_doctype,
					'reference_name': reference.reference_name,
					'due_date': reference.due_date,
					'total_amount': reference.total_amount,
					'outstanding_amount': reference.outstanding_amount,
					'allocated_amount': reference.allocated_amount,
					'unallocated_amount': self.unallocated_amount,
					'real_difference_amount': reference.real_difference_amount or 0
				})	
			# if not primary customer selected then unallocated amount will be 0
			else:
				final_reference_dict[reference.customer].append({
					'reference_doctype': reference.reference_doctype,
					'reference_name': reference.reference_name,
					'due_date': reference.due_date,
					'total_amount': reference.total_amount,
					'outstanding_amount': reference.outstanding_amount,
					'allocated_amount': reference.allocated_amount,
					'unallocated_amount': 0.0,
					'real_difference_amount': reference.real_difference_amount or 0
				})
		
		if references_has_primary_customer == False:
			if self.unallocated_amount>0:
				final_reference_dict[self.primary_customer].append({
					'allocated_amount': 0.0,
					'unallocated_amount': self.unallocated_amount,
					'real_difference_amount': 0.0
				})

		# iterate loop over dict created from Primary Customer Payment Reference Entries and create new Payment Entry
		for key,invoices in final_reference_dict.items():
			payment_entry = frappe.new_doc("Payment Entry")
			payment_entry.posting_date = self.posting_date
			payment_entry.payment_type = "Receive"
			payment_entry.company = self.company
			payment_entry.mode_of_payment = self.mode_of_payment
			payment_entry.party = key
			payment_entry.party_type = "Customer"
			payment_entry.party_name = key
			payment_entry.primary_customer = self.primary_customer
			payment_entry.received_amount = 1
			payment_entry.paid_to = self.paid_to
			payment_entry.reference_doctype = self.doctype
			payment_entry.reference_docname = self.name
			payment_entry.reference_no = self.reference_no
			payment_entry.reference_date = self.reference_date
			
			paid_amount = 0.0
			unallocated_amount = 0.0
			
			# iterate loop over multiple invoices
			for invoice in invoices:
				# Check and cap allocated amount based on real_difference_amount
				allocated_amount = invoice.get('allocated_amount', 0)
				real_difference = invoice.get('real_difference_amount', 0)
				outstanding_amount = invoice.get('outstanding_amount', 0)
				
				# Take the minimum between outstanding_amount and real_difference_amount
				if real_difference > 0:
					max_allowed = min(outstanding_amount, real_difference)
					if allocated_amount > max_allowed:
						allocated_amount = max_allowed
						invoice['allocated_amount'] = allocated_amount
				
				# paid amount should be allocated amount + unallocated amount
				paid_amount += allocated_amount + invoice.get('unallocated_amount', 0)
				unallocated_amount += invoice.get('unallocated_amount', 0)
				
				if allocated_amount:
					payment_entry.append("references", {
						'reference_doctype': invoice.get('reference_doctype'),
						'reference_name': invoice.get('reference_name'),
						'total_amount': invoice.get('total_amount', 0),
						'outstanding_amount': outstanding_amount,
						'allocated_amount': allocated_amount,
						'due_date': invoice.get('due_date')
					})
				
			for deduction in self.deductions:
				paid_amount -= deduction.amount
				payment_entry.append("deductions", {
					"account": deduction.account,
					"cost_center": deduction.cost_center,
					"amount": deduction.amount
				})
			
			payment_entry.unallocated_amount = unallocated_amount
			payment_entry.paid_amount = paid_amount
			payment_entry.received_amount = payment_entry.paid_amount
			payment_entry.save(ignore_permissions=True)
			payment_entry.submit()
	
	def set_amounts(self):
		self.set_total_allocated_amount()
		self.set_unallocated_amount()
		self.set_difference_amount() 
	
	def set_total_allocated_amount(self):
		total_allocated_amount = 0
		for d in self.get("references"):
			if d.allocated_amount:
				# Apply real_difference_amount cap when calculating total
				if d.real_difference_amount > 0 and d.allocated_amount > d.real_difference_amount:
					allocated = d.real_difference_amount
				else:
					allocated = d.allocated_amount
				total_allocated_amount += flt(allocated)

		self.total_allocated_amount = abs(total_allocated_amount)
	
	def set_unallocated_amount(self):
		self.unallocated_amount = 0
		if self.primary_customer:
			total_deductions = sum([flt(d.amount) for d in self.get("deductions")])
			if self.payment_type == "Receive" \
				and self.total_allocated_amount < self.paid_amount + total_deductions:
					self.unallocated_amount = (self.received_amount + total_deductions - 
						self.total_allocated_amount)
	
	def set_difference_amount(self):
		party_amount = flt(self.total_allocated_amount) + flt(self.unallocated_amount)

		if self.payment_type == "Receive":
			self.difference_amount = party_amount - flt(self.received_amount)

		total_deductions = sum([flt(d.amount) for d in self.get("deductions")])

		self.difference_amount = flt(self.difference_amount - total_deductions,
			self.precision("difference_amount"))

	# it will cancel created primary customer payment entry using reference doctype and reference docname
	def cancel_primay_customer_payment_entry(self):
		cancel_entry = frappe.get_list("Payment Entry", {
			'reference_doctype': self.doctype,
			'reference_docname': self.name
		})
		for row in cancel_entry:
			pe_doc = frappe.get_doc("Payment Entry", row.name)
			pe_doc.flags.ignore_permissions = True
			if pe_doc.docstatus == 1:
				pe_doc.cancel_it = True
				pe_doc.cancel()
				pe_doc.db_set('reference_doctype', '')
				pe_doc.db_set('reference_docname', '')

		
@frappe.whitelist()
def get_account_details(account, date, cost_center=None):
	frappe.has_permission('Primary Customer Payment', throw=True)

	# to check if the passed account is accessible under reference doctype Payment Entry
	account_list = frappe.get_list('Account', {
		'name': account
	}, reference_doctype='Primary Customer Payment', limit=1)

	if not account_list:
		frappe.throw(_('Account: {0} is not permitted under Primary Customer Payment').format(account))

	account_balance = get_balance_on(account, date, cost_center=cost_center,
		ignore_account_permission=True)

	return frappe._dict({
		"account_currency": get_account_currency(account),
		"account_balance": account_balance,
		"account_type": frappe.db.get_value("Account", account, "account_type")
	})


@frappe.whitelist()
def get_primary_customer_reference_documents(args):
	if isinstance(args, string_types):
		args = json.loads(args)

	primary_customer = args.get("primary_customer")
	company = args.get("company")
	
	if not primary_customer or not company:
		frappe.throw(_("Primary Customer and Company are required"))

	# Step 1: Get customers under primary_customer
	customer_list = frappe.get_all(
		"Customer",
		filters={"primary_customer": primary_customer, "disabled": 0},
		fields=["name"]
	)

	invoices = []
	for cust in customer_list:
		cust_name = cust.name
		si_list = frappe.get_all(
			"Sales Invoice",
			filters={
				"customer": cust_name,
				"company": company,
				"outstanding_amount": (">", 0),
				"docstatus": 1
			},
			fields=["name", "posting_date", "due_date", "total", "outstanding_amount", "real_difference_amount"]
		)
		for si in si_list:
			diff_amt = flt(frappe.db.get_value("Sales Invoice", si.name, "pay_amount_left") or 0)
			if diff_amt > 0:
				# Get real_difference_amount, default to 0 if None
				real_diff = flt(si.real_difference_amount or 0)
				
				invoices.append({
					"party": cust_name,
					"voucher_type": "Sales Invoice",
					"voucher_no": si.name,
					"posting_date": si.posting_date,
					"due_date": si.due_date,
					"invoice_amount": si.total,
					"outstanding_amount": si.outstanding_amount,
					"diff_amt": diff_amt,
					"real_difference_amount": real_diff
				})

	return {
		"customers_count": len(customer_list),
		"invoices_count": len(invoices),
		"invoices": invoices
	}