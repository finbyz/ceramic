# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
import frappe
from frappe import _, scrub
from frappe.utils import flt, cint, add_to_date
#from erpnext.accounts.party import get_partywise_advanced_payment_amount
from ceramic.ceramic.report.accounts_receivable_ceramic.accounts_receivable_ceramic import ReceivablePayableReport
from six import iteritems

def execute(filters=None):
	args = {
		"party_type": "Customer",
		"naming_by": ["Selling Settings", "cust_master_name"],
		"range_wise_data":True
	}

	return AccountsReceivableSummary(filters).run(args)


class AccountsReceivableSummary(ReceivablePayableReport):
	def run(self, args):
		self.party_type = args.get('party_type')
		self.party_naming_by = frappe.db.get_value(args.get("naming_by")[0], None, args.get("naming_by")[1])
		self.get_columns()
		self.get_data(args)
		return self.columns, self.data

	def get_data(self, args):
		self.data = []
		self.receivables = ReceivablePayableReport(self.filters).run(args)[1]

		self.get_party_total(args)
		if args.get("range_wise_data"):
			self.get_range_wise_data()

		for party, party_dict in iteritems(self.party_total):
			if party_dict.outstanding == 0 and party_dict.bank_outstanding == 0 and party_dict.cash_outstanding ==0:
				continue

			row = frappe._dict()

			if self.party_naming_by == "Naming Series":
				row.party_name = frappe.get_cached_value(self.party_type, party, scrub(self.party_type) + "_name")

			row.update(party_dict)
			reco_map_data = self.get_account_reco_details()
			if reco_map_data.get(row.primary_customer):
				row.reco_date = reco_map_data[row.primary_customer].reco_date
			if args.get("range_wise_data"):
				party_wise_balance_dict = self.party_wise_balance_data.get(row.party)
				party_wise_credit_debit_dict = self.party_wise_credit_debit_data.get(row.party)

				if party_wise_balance_dict:
					balance_range1 = party_wise_balance_dict.get("range1") or 0
					balance_range2 = party_wise_balance_dict.get("range2") or 0
					balance_range3 = party_wise_balance_dict.get("range3") or 0
					balance_range4 = party_wise_balance_dict.get("range4") or 0
				else:
					balance_range1 = 0
					balance_range2 = 0
					balance_range3 = 0
					balance_range4 = 0				

				if party_wise_credit_debit_dict:
					credit_debit_range1 = party_wise_credit_debit_dict.get("range1") or 0
					credit_debit_range2 = party_wise_credit_debit_dict.get("range2") or 0
					credit_debit_range3 = party_wise_credit_debit_dict.get("range3") or 0
					credit_debit_range4 = party_wise_credit_debit_dict.get("range4") or 0
				else:
					credit_debit_range1 = 0
					credit_debit_range2 = 0
					credit_debit_range3 = 0
					credit_debit_range4 = 0

				row.range1 = max(0,balance_range1 - credit_debit_range1)
				row.range2 = max(0,balance_range2 - credit_debit_range2)
				row.range3 = max(0,balance_range3 - credit_debit_range3)
				row.range4 = max(0,balance_range4 - credit_debit_range4)
			
			self.data.append(row)
			self.data = sorted(self.data, key = lambda i: (i['primary_customer'], i['party'])) 

	def get_range_wise_data(self):
		if not (self.filters.range1 and self.filters.range2 and self.filters.range3 and self.filters.range4):
			self.filters.range1, self.filters.range2, self.filters.range3, self.filters.range4 = 30, 60, 90, 120

		self.party_wise_balance_data = {}
		self.party_wise_credit_debit_data = {}

		# if party_tuple:
		for i, days in enumerate([self.filters.range1, self.filters.range2, self.filters.range3, self.filters.range4]):
			to_date = add_to_date(self.filters.report_date, days=-days)
			
			cond = ""
			if self.filters.company:
				cond += " and company in %(company)s"

			total_balance = frappe.db.sql(f"""
				select
					IF(party_type = "Customer", SUM(debit_in_account_currency - credit_in_account_currency), SUM(credit_in_account_currency - debit_in_account_currency)) as balance, party
				from
					`tabGL Entry`
				where
					party_type = '{self.party_type}' and
					is_cancelled = 0 and posting_date <= '{to_date}'{cond}
				group by party
			""", self.filters, as_dict= True)

			credit_or_debit = frappe.db.sql(f"""
				select
					IF(party_type = "Customer", SUM(credit_in_account_currency), SUM(debit_in_account_currency)) as credit_debit, party
				from
					`tabGL Entry`
				where
					party_type = '{self.party_type}' and is_cancelled = 0 and
					posting_date > '{to_date}' and posting_date <= '{self.filters.report_date}'{cond}
				group by party
			""", self.filters, as_dict= True)

			for row in total_balance:
				if self.party_wise_balance_data.get(row.party):
					self.party_wise_balance_data[row.party].update({'range'+ str(i+1): flt(row.balance)})
				else:
					self.party_wise_balance_data[row.party] = frappe._dict({'range'+ str(i+1): flt(row.balance)})

			for row in credit_or_debit:
				if self.party_wise_credit_debit_data.get(row.party):
					self.party_wise_credit_debit_data[row.party].update({'range'+ str(i+1): flt(row.credit_debit)})
				else:
					self.party_wise_credit_debit_data[row.party] = frappe._dict({'range'+ str(i+1): flt(row.credit_debit)})


	def get_party_total(self, args):
		self.party_total = frappe._dict()

		for d in self.receivables:
			self.init_party_total(d)

			# Add all amount columns
			for k in list(self.party_total[d.party+(d.primary_customer or '')]):
				if k not in ["currency", "sales_person", "party", "primary_customer"]:

					self.party_total[d.party+(d.primary_customer or '')][k] += d.get(k, 0.0)

			# set territory, customer_group, sales person etc
			self.set_party_details(d)
	def get_account_reco_details(self):
		data = frappe.db.sql("""SELECT parent as customer,account_reco_date as reco_date,reconciled_amount as reco_amount
		from `tabSales Team` where account_reco_date is not null and reconciled_amount != 0 and parenttype = 'Customer'""", as_dict = True)

		reco_map = {}
		for row in data:
			reco_map[row.customer] = row
		return reco_map
	
	def init_party_total(self, row):
		self.party_total.setdefault(row.party+(row.primary_customer or ''), frappe._dict({
			"party": row.party,
			"primary_customer": row.primary_customer or '',
			"invoiced": 0.0,
			"billed_amount": 0.0,
			"cash_amount": 0.0,
			"paid": 0.0,
			"cash_paid": 0.0,
			"bank_paid": 0.0,
			"credit_note": 0.0,
			"outstanding": 0.0,
			"bank_outstanding": 0.0,
			"cash_outstanding": 0.0,
			"credit_note": 0.0,
			"billed_credit_note": 0.0,
			"cash_credit_note": 0.0,
			"range1": 0.0,
			"range2": 0.0,
			"range3": 0.0,
			"range4": 0.0,
			"range5": 0.0,
			"sales_person": []
		}))

	def set_party_details(self, row):
		self.party_total[row.party+(row.primary_customer or '')].currency = row.currency

		for key in ('territory', 'customer_group', 'supplier_group'):
			if row.get(key):
				self.party_total[row.party+(row.primary_customer or '')][key] = row.get(key)

		if row.sales_person:
			self.party_total[row.party+(row.primary_customer or '')].sales_person.append(row.sales_person)

	def get_columns(self):
		self.columns = []
		self.add_column(label=_(self.party_type), fieldname='party',
			fieldtype='Link', options=self.party_type, width=180)
		self.add_column(_('Primary Customer'), fieldname='primary_customer', fieldtype='Data')
		self.add_column(label=_('Reco Date'), fieldname='reco_date', fieldtype='Date', width=100)
		self.add_column(_('Bank Outstanding Amoun'), fieldname='bank_outstanding')
		self.add_column(_('Cash Outstanding Amount'), fieldname='cash_outstanding')
		self.add_column(_('Total Outstanding Amount'), fieldname='outstanding')
		#self.add_column(_('Billed Amount'), fieldname='billed_amount')
		#self.add_column(_('Cash Amount'), fieldname='cash_amount')
		self.add_column(_('Invoiced Amount'), fieldname='invoiced')
		#if self.party_type == "Customer":
		#	self.add_column(_('Billed Credit Note'), fieldname='billed_credit_note')
		#	self.add_column(_('Cash Credit Note'), fieldname='cash_credit_note')
		#	self.add_column(_('Total Credit Note'), fieldname='credit_note')
		#else:
		#	# note: fieldname is still `credit_note`
		#	self.add_column(_('Billed Debit Note'), fieldname='billed_credit_note')
		#	self.add_column(_('Cash Debit Note'), fieldname='cash_credit_note')
		#	self.add_column(_('Debit Note'), fieldname='credit_note')
		#self.add_column(_('Bank Paid Amount'), fieldname='bank_paid')
		#self.add_column(_('Cash Paid Amount'), fieldname='cash_paid')
		#self.add_column(_('Total Paid Amount'), fieldname='paid')

		if self.party_naming_by == "Naming Series":
			self.add_column(_('{0} Name').format(self.party_type),
				fieldname = 'party_name', fieldtype='Data')

		credit_debit_label = "Credit Note" if self.party_type == 'Customer' else "Debit Note"

		# self.add_column(_(credit_debit_label), fieldname='credit_note')

		self.setup_ageing_columns()

		if self.party_type == "Customer":
			self.add_column(label=_('Territory'), fieldname='territory', fieldtype='Link',
				options='Territory')
			self.add_column(label=_('Customer Group'), fieldname='customer_group', fieldtype='Link',
				options='Customer Group')
			if self.filters.show_sales_person:
				self.add_column(label=_('Sales Person'), fieldname='sales_person', fieldtype='Data')
		else:
			self.add_column(label=_('Supplier Group'), fieldname='supplier_group', fieldtype='Link',
				options='Supplier Group')

		#self.add_column(label=_('Currency'), fieldname='currency', fieldtype='Link',
		#	options='Currency', width=80)

	def setup_ageing_columns(self):
		for i, label in enumerate(["{range1}".format(range1=self.filters["range1"]),
			"{range2}".format(range1=cint(self.filters["range1"])+ 1, range2=self.filters["range2"]),
			"{range3}".format(range2=cint(self.filters["range2"])+ 1, range3=self.filters["range3"]),
			"{range4}".format(range3=cint(self.filters["range3"])+ 1, range4=self.filters["range4"])]):
				self.add_column(label=label, fieldname='range' + str(i+1))
