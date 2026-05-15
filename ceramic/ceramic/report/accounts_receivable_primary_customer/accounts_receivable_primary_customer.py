# Copyright (c) 2020, Finbyz Tech Pvt. Ltd. and Contributors and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
from six import iteritems
import json
import datetime as dt
import frappe
from frappe import _, scrub
from frappe.utils import flt, cint, add_to_date

from ceramic.ceramic.report.accounts_receivable_ceramic.accounts_receivable_ceramic import ReceivablePayableReport


def execute(filters=None):
	args = {
		"party_type": "Customer",
		"naming_by": ["Selling Settings", "cust_master_name"],
	}
	user = frappe.session.user

	# Step 1: Get Sales Person of logged-in user
	sales_person = frappe.db.get_value(
		"User Permission",
		{
			"user": user,
			"allow": "Sales Person"
		},
		"for_value",

	)

	# if sales_person:
	# 	filters["sales_head"] = sales_person

	# Step 2: Get Customers linked via Sales Team
	customer_names = []
	if sales_person:
		customer_names = list(set(frappe.get_all(
			"Sales Team",
			filters={
				"parenttype": "Customer",
				"sales_person": sales_person
			},
			pluck="parent"
		)))

	# Step 3: Apply filter
	if customer_names:
		filters["customer"] = customer_names
		
	data = AccountsReceivablePrimaryCustomer(filters).run(args)
	# frappe.throw(str(data[:10]))
	return data


class AccountsReceivablePrimaryCustomer(ReceivablePayableReport):
	def run(self, args):
		self.party_type = args.get('party_type')
		self.party_naming_by = frappe.db.get_value(args.get("naming_by")[0], None, args.get("naming_by")[1])
		self.get_columns()
		self.get_data(args)
		
		return self.columns, self.data

	def get_data(self, args):
		filter_company = self.filters.company[0] if self.filters.company else None

		self.data = []
		self.receivables = ReceivablePayableReport(self.filters).run(args)[1]
		self.get_party_total(args)

		for party, party_dict in iteritems(self.party_total):
			if party_dict.outstanding == 0 and party_dict.bank_outstanding == 0 and party_dict.cash_outstanding ==0:
				continue
			row = frappe._dict()

			if self.party_naming_by == "Naming Series":
				row.party_name = frappe.get_cached_value(self.party_type, party, scrub(self.party_type) + "_name")

			row.update(party_dict)

			self.data.append(row)
			self.data = sorted(self.data, key = lambda i: (i['primary_customer'], i['party']))

		last_remark_map_data, second_last_remark_map_data = self.remark_map()
		reco_map_data = self.get_account_reco_details()
		
		self.get_range_wise_data()

		for row in self.data:
			row["customer_name"]=frappe.db.get_value("Customer",row.primary_customer,"customer_name")
			row["pri_cus_name"] = frappe.db.get_value("Customer",row.party,"primary_customer")
			filters = json.dumps({
				'primary_customer': row.primary_customer,
				'from_date': self.filters.get('from_date'),
				'to_date': self.filters.get('to_date'),
				'customer': self.filters.get('customer'),
				'company': self.filters.get('company'),
				'range1': self.filters.get('range1'),
				'range2': self.filters.get('range2'),
				'range3': self.filters.get('range3'),
				'range4': self.filters.get('range4'),
			})
			row.quick_ledger = f"""<button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;'
			target="_blank" primary_customer='{row.primary_customer}' company='{filter_company}' 
			onClick=view_quick_ledger(this.getAttribute('primary_customer'),this.getAttribute('company'))>View Quick Ledger</button>"""

			row.view_receivable = f"""<button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;'
			target="_blank" primary_customer='{row.primary_customer}' company='{filter_company}' 
			onClick=view_receivable_report(this.getAttribute('primary_customer'),this.getAttribute('company'))>View Receivable</button>"""

			row.add_remark = f"""<button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;'
			type='button' primary_customer='{row.primary_customer}'
			onClick=new_remark(this.getAttribute('primary_customer'))>Add Remark</button>"""

			row.view_remark = f"""<button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;'
			type='button' primary_customer='{row.primary_customer}'
			onClick=view_remark(this.getAttribute('primary_customer'))>View Remark</button>"""

			row.view_details = f"""<button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
			type='button' filters='{filters}'
			onClick='get_payment_remark_details(this.getAttribute("filters"))'>View Details</button>"""

			if last_remark_map_data.get(row.primary_customer):
				row.last_remark_date = last_remark_map_data[row.primary_customer].date
				row.last_remark = last_remark_map_data[row.primary_customer].remark
				row.follow_up_by = last_remark_map_data[row.primary_customer].follow_up_by
				row.next_follow_up_date = last_remark_map_data[row.primary_customer].next_follow_up_date
			else:
				row.next_follow_up_date = dt.datetime.strptime("2100-10-10", '%Y-%m-%d').date()

			if second_last_remark_map_data.get(row.primary_customer):
				row.second_last_remark_date = second_last_remark_map_data[row.primary_customer].date
				row.second_last_remark = second_last_remark_map_data[row.primary_customer].remark

			if reco_map_data.get(row.primary_customer):
				row.reco_date = reco_map_data[row.primary_customer].reco_date
				row.reco_amount = reco_map_data[row.primary_customer].reco_amount

		self.data = sorted(self.data, key = lambda i: (i['next_follow_up_date'], i['primary_customer'], i['party']))
		# if row.next_follow_up_date == dt.datetime.strptime("2100-10-10", '%Y-%m-%d').date():
		# 	row.next_follow_up_date = None
		# d = [item for item in self.data if 'next_follow_up_date' != dt.datetime.strptime("2023-05-05", '%Y-%m-%d').date()]
		# self.data = sorted(d, key=lambda i: (i['next_follow_up_date'], i['primary_customer'], i['party']))
		for row in self.data:
			if row.next_follow_up_date == dt.datetime.strptime("2100-10-10", '%Y-%m-%d').date():
				row.next_follow_up_date = None
				
			party_wise_balance_dict = self.party_wise_balance_data.get(row.primary_customer)
			party_wise_credit_debit_dict = self.party_wise_credit_debit_data.get(row.primary_customer)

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

			# total_balance = flt(total_balance[0][0]) if total_balance else 0
			# credit_or_debit = flt(credit_or_debit[0][0]) if credit_or_debit else 0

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

	def remark_map(self):
		cond = ""
		values = {}
		if self.filters.get("company"):
			cond += " AND company IN %(company)s"
			values["company"] = tuple(self.filters.get("company"))

		data = frappe.db.sql(f"""
			SELECT customer, remark, next_follow_up_date, follow_up_by, date
			FROM `tabPayment Followup Remarks`
			WHERE 1=1 {cond}
			ORDER BY date DESC
		""", values, as_dict=True)

		last_remark_map = {}
		second_last_remark_map = {}
		for row in data:
			if row.customer not in last_remark_map:
				last_remark_map[row.customer] = row
			elif row.customer not in second_last_remark_map:
				second_last_remark_map[row.customer] = row
		return last_remark_map, second_last_remark_map

	def get_account_reco_details(self):
		data = frappe.db.sql("""SELECT parent as customer,account_reco_date as reco_date,reconciled_amount as reco_amount
		from `tabSales Team` where account_reco_date is not null and reconciled_amount != 0 and parenttype = 'Customer'""", as_dict = True)

		reco_map = {}
		for row in data:
			reco_map[row.customer] = row
		return reco_map

	def get_party_total(self, args):
		self.party_total = frappe._dict()

		for d in self.receivables:
			self.init_party_total(d)

			# Add all amount columns
			for k in list(self.party_total[d.primary_customer]):
				if k not in ["currency", "sales_person", "party", "primary_customer","regional_sales_manager","sales_manager","territory","customer_group","size_of_business","payment_performance","one","two","three"]:
					self.party_total[d.primary_customer][k] += d.get(k, 0.0)
					if k == 'bank_outstanding':
						self.party_total[d.primary_customer]['one'] = round(self.party_total[d.primary_customer][k]/1000)
					if k == 'cash_outstanding':
						self.party_total[d.primary_customer]['two'] = round(self.party_total[d.primary_customer][k]/1000)
					if k == 'outstanding':
						self.party_total[d.primary_customer]['three'] = round(self.party_total[d.primary_customer][k]/1000)

				# if k in ["invoiced", "billed_amount", "cash_amount", "paid","cash_paid","bank_paid","credit_note","outstanding","bank_outstanding","cash_outstanding","range1","range2","range3","range4","range5"]:
				# 	self.party_total[d.primary_customer][k] += d.get(k, 0.0)

			# set territory, customer_group, sales person etc
			self.set_party_details(d)

	def init_party_total(self, row):
		self.party_total.setdefault(row.primary_customer, frappe._dict({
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
			"one": 0.0,
			"two": 0.0,
			"three": 0.0,
			"range1": 0.0,
			"range2": 0.0,
			"range3": 0.0,
			"range4": 0.0,
			"range5": 0.0,
			"sales_person": row.sales_person or '',
			"regional_sales_manager": row.regional_sales_manager or '',
			"sales_manager": row.sales_manager or ''
		}))

	def set_party_details(self, row):
		self.party_total[row.primary_customer].currency = row.currency

		for key in ('territory', 'customer_group', 'supplier_group','size_of_business','payment_performance'):
			if row.get(key):
				self.party_total[row.primary_customer][key] = row.get(key)

		if row.sales_person:
			self.party_total[row.primary_customer].sales_person = row.sales_person
		if row.regional_sales_manager:
			self.party_total[row.primary_customer].regional_sales_manager = row.regional_sales_manager
		if row.sales_manager:
			self.party_total[row.primary_customer].sales_manager = row.sales_manager

	def get_columns(self):
		self.columns = []
		self.add_column(_('Customer'), fieldname='primary_customer', fieldtype='Data')
		# self.add_column(_('Customer Name'), fieldname='customer_name', fieldtype='Data')
		self.add_column(_('Primary Customer (From Doc)'), fieldname='pri_cus_name', fieldtype='Data')
		self.add_column(_('Sales Head'), fieldname='sales_person', fieldtype='Data')
		self.add_column(_('RSM'), fieldname='regional_sales_manager', fieldtype='Data')
		self.add_column(_('Sales Manager'), fieldname='sales_manager', fieldtype='Data')
		self.add_column(_('Size of Business'), fieldname='size_of_business', fieldtype='Data')
		self.add_column(_('Payment Performance'), fieldname='payment_performance', fieldtype='Data')
		if self.filters.get('ceramic'):
			self.add_column(_('Bank Outstanding Amount'), fieldname='bank_outstanding')
			self.add_column(_('Cash Outstanding Amount'), fieldname='cash_outstanding')
		self.add_column(_('Total Outstanding Amount'), fieldname='outstanding')
		if self.filters.get('ceramic'):
			self.add_column(_('One'), fieldname='one',fieldtype='Int')
			self.add_column(_('Two'), fieldname='two',fieldtype='Int')
		self.add_column(_('Three'), fieldname='three',fieldtype='Int')


		if self.party_naming_by == "Naming Series":
			self.add_column(_('{0} Name').format(self.party_type),
				fieldname = 'party_name', fieldtype='Data')

		credit_debit_label = "Credit Note" if self.party_type == 'Customer' else "Debit Note"

		self.setup_ageing_columns()

		self.add_column(label=_('Currency'), fieldname='currency', fieldtype='Link', options='Currency', width=80)
		self.add_column(label=_('Reco Date'), fieldname='reco_date', fieldtype='Date', width=100)
		self.add_column(label=_('Reco Amount'), fieldname='reco_amount', fieldtype='Currency', width=100)
		self.add_column(label=_('Last Remark'), fieldname='last_remark', fieldtype='Small Text', width=100)
		self.add_column(label=_('Last Remark Date'), fieldname='last_remark_date', fieldtype='Date', width=100)
		self.add_column(label=_('Next Followup Date'), fieldname='next_follow_up_date', fieldtype='Date', width=100)
		self.add_column(label=_('Follow up By'), fieldname='follow_up_by', fieldtype='button', width=100)
		self.add_column(label=_('Second Last Remark'), fieldname='second_last_remark', fieldtype='Small Text', width=100)
		self.add_column(label=_('Second Last Remark Date'), fieldname='second_last_remark_date', fieldtype='Date', width=100)
		self.add_column(label=_('Quick Ledger'), fieldname='quick_ledger', fieldtype='button', width=110)
		self.add_column(label=_('View Receivable'), fieldname='view_receivable', fieldtype='button', width=110)
		self.add_column(label=_('Add Remark'), fieldname='add_remark', fieldtype='button', width=100)
		self.add_column(label=_('View Remark'), fieldname='view_remark', fieldtype='button', width=100)
		self.add_column(label=_('View Details'), fieldname='view_details', fieldtype='button', width=100)

	def setup_ageing_columns(self):
		for i, label in enumerate(["{range1}".format(range1=self.filters["range1"]),
			"{range2}".format(range1=cint(self.filters["range1"])+ 1, range2=self.filters["range2"]),
			"{range3}".format(range2=cint(self.filters["range2"])+ 1, range3=self.filters["range3"]),
			"{range4}".format(range3=cint(self.filters["range3"])+ 1, range4=self.filters["range4"])]):
				self.add_column(label=label, fieldname='range' + str(i+1))