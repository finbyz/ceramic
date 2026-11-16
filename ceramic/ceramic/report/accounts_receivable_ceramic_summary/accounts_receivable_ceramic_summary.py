# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors and contributors
# For license information, please see license.txt

import frappe
from frappe import _, scrub
from frappe.utils import cint, flt,add_months,today
from frappe.query_builder import DocType
from frappe.query_builder.functions import Sum

from erpnext.accounts.party import get_partywise_advanced_payment_amount
from erpnext.accounts.report.accounts_receivable.accounts_receivable import ReceivablePayableReport


def execute(filters=None):
	args = {
		"account_type": "Receivable",
		"naming_by": ["Selling Settings", "cust_master_name"],
	}

	return AccountsReceivableSummary(filters).run(args)


class AccountsReceivableSummary(ReceivablePayableReport):
	def run(self, args):
		self.account_type = args.get("account_type")
		self.party_type = frappe.db.get_all(
			"Party Type", {"account_type": self.account_type}, pluck="name"
		)
		self.party_naming_by = frappe.db.get_value(
			args.get("naming_by")[0], None, args.get("naming_by")[1]
		)
		self.get_columns()
		self.get_data(args)
		return self.columns, self.data

	def get_ccp_balance_map(self, party_list,report_date):
		CCP = DocType("Customer Credit Points")

		query = (
			frappe.qb.from_(CCP)
			.select(
				CCP.customer,
				Sum(CCP.total_credit_points).as_("total_credit_points"),
			)
			.where((CCP.docstatus != 2) & (CCP.customer.isin(party_list)) & (CCP.posting_date <= report_date))
			.groupby(CCP.customer)
		)

		result = query.run(as_dict=True)

		# Return a dictionary: {customer: total_credit_points}
		return {row["customer"]: row["total_credit_points"] for row in result}

	def get_data(self, args):
		self.data = []
		self.receivables = ReceivablePayableReport(self.filters).run(args)[1]

		self.get_party_total(args)

		party = None
		for party_type in self.party_type:
			if self.filters.get(scrub(party_type)):
				party = self.filters.get(scrub(party_type))

		party_advance_amount = (
			get_partywise_advanced_payment_amount(
				self.party_type,
				self.filters.report_date,
				self.filters.show_future_payments,
				self.filters.company,
				party=party,
			)
			or {}
		)

		if self.filters.show_gl_balance:
			gl_balance_map = get_gl_balance(self.filters.report_date, self.filters.company)
		party_list = list(self.party_total.keys())
		
		report_date = self.filters.get("report_date")
		ccp_balance_map = self.get_ccp_balance_map(party_list,report_date)

		sales_data = frappe.db.get_values("Customer", party_list, ["name", "sales_head", "sales_representative", "primary_customer", "name as customer"], as_dict=True)
		primary_customer_list = [entry["primary_customer"] for entry in sales_data ]
		primary_customer_list = list(set([*primary_customer_list,*party_list]))
		primary_customer_data = frappe.db.get_values("Customer", primary_customer_list, ["name", "sales_head", "sales_representative", "name as customer"], as_dict=True)
		sales_dict = {entry["name"]: entry for entry in sales_data}
		primary_customers_dict = {entry["name"]: entry for entry in primary_customer_data}
		for party, party_dict in self.party_total.items():
			if party_dict.outstanding == 0:
				continue

			row = frappe._dict()

			row.party = party
			row.customer_name = frappe.get_cached_value("Customer", party, "customer_name")
			if self.party_naming_by == "Naming Series":
				if self.account_type == "Payable":
					doctype = "Supplier"
					fieldname = "supplier_name"
				else:
					doctype = "Customer"
					fieldname = "customer_name"
				row.party_name = frappe.get_cached_value(doctype, party, fieldname)

			row.update(party_dict)

			# Advance against party
			row.advance = party_advance_amount.get(party, 0)

			# In AR/AP, advance shown in paid columns,
			# but in summary report advance shown in separate column
			row.paid -= row.advance

			if self.filters.show_gl_balance:
				row.gl_balance = gl_balance_map.get(party)
				row.diff = flt(row.outstanding) - flt(row.gl_balance)

			if self.filters.show_future_payments:
				row.remaining_balance = flt(row.outstanding) - flt(row.future_amount)
			if self.filters.get("show_ccp"):
				row.ccp_balance = ccp_balance_map.get(row.party, 0.0)
				row.expected_outstanding = flt(row.outstanding) - flt(row.ccp_balance)
			sales_entry = sales_dict.get(row.party)
			if sales_entry:
				row.sales_head = sales_entry.get("sales_head")
				row.sales_representative_central = sales_entry.get("sales_representative")
				row.primary_customer = sales_entry.get("primary_customer") or sales_entry.get('customer')
				primary_customer = primary_customers_dict.get(sales_entry.get("primary_customer") or sales_entry.get("customer"))
				if primary_customer:
					row.primary_sales_head = primary_customer.get('sales_head')
					row.primary_sales_representative_central = primary_customer.get('sales_representative')
			row.party_ledger =  f"""
					<button style="margin-left:5px; border:none; color:#fff; background-color:#5e64ff; padding: 3px 5px; border-radius: 5px;"
							type="button"
							onclick="window.open('/app/query-report/Party%20Ledger?company={self.filters.get('company')}&from_date={add_months(today(), -1)}&to_date={today()}&party_type={row.party_type}&party={row.party}&group_by=Group%20by%20Voucher%20(Consolidated)&print_with_description=1', '_blank')">
						Party Ledger
					</button>
				"""
			self.data.append(row)

	def get_party_total(self, args):
		self.party_total = frappe._dict()

		for d in self.receivables:
			self.init_party_total(d)

			# Add all amount columns
			for k in list(self.party_total[d.party]):
				if isinstance(self.party_total[d.party][k], float):
					self.party_total[d.party][k] += d.get(k) or 0.0

			# set territory, customer_group, sales person etc
			self.set_party_details(d)

	def init_party_total(self, row):
		self.party_total.setdefault(
			row.party,
			frappe._dict(
				{
					"invoiced": 0.0,
					"paid": 0.0,
					"credit_note": 0.0,
					"outstanding": 0.0,
					"range1": 0.0,
					"range2": 0.0,
					"range3": 0.0,
					"range4": 0.0,
					"range5": 0.0,
					"total_due": 0.0,
					"future_amount": 0.0,
					"sales_person": [],
					"party_type": row.party_type,
				}
			),
		)

	def set_party_details(self, row):
		self.party_total[row.party].currency = row.currency

		for key in ("territory", "customer_group", "supplier_group"):
			if row.get(key):
				self.party_total[row.party][key] = row.get(key, "")
		if row.sales_person:
			self.party_total[row.party].sales_person.append(row.get("sales_person", ""))

		if self.filters.sales_partner:
			self.party_total[row.party]["default_sales_partner"] = row.get("default_sales_partner", "")

	def get_columns(self):
		self.columns = []
		self.add_column(
			label="Party Ledger",
			fieldname="party_ledger",
			fieldtype="button",
			width=180,
		)
		self.add_column(
				label=_("Customer Group"),
				fieldname="customer_group",
				fieldtype="Link",
				options="Customer Group",
			)
		# self.add_column(
		# 	label=_("Party Type"),
		# 	fieldname="party_type",
		# 	fieldtype="Data",
		# 	width=100,
		# )
		self.add_column(
			label=_("Party"),
			fieldname="party",
			fieldtype="Dynamic Link",
			options="party_type",
			width=180,
		)
		
		self.add_column(
			_("Party Name"),
			fieldname="customer_name",
			fieldtype="Link",
			options="Customer",
		)
		
		self.add_column(
			label=_("Primary Customer"),
			fieldname="primary_customer",
			fieldtype="Dynamic Link",
			options="party_type",
			width=180,
		)
		self.add_column(
			label="Primary Customer Name",
			fieldname="customer_name",
			fieldtype="Link",
			options="Customer",
			width=180,
		)
		self.add_column(label=_("Primary Sales Head"), fieldname="primary_sales_head", fieldtype="Link",options='Sales Person')
		self.add_column(label=_("Primary Sales Representative Central"), fieldname="primary_sales_representative_central", fieldtype="Link",options='Sales Person')
		if self.party_naming_by == "Naming Series":
			self.add_column(
				label=_("Supplier Name") if self.account_type == "Payable" else _("Customer Name"),
				fieldname="party_name",
				fieldtype="Data",
			)
		self.add_column(_("Outstanding Amount"), fieldname="outstanding")
		# self.add_column(_("Credit Point Balance"), fieldname="ccp_balance")
		# self.add_column(_("Expected Outstanding Amount"), fieldname="expected_outstanding")

		if self.filters.get("show_ccp"):
			self.add_column(_("Credit Point Balance"), fieldname="ccp_balance")
			# self.add_column(_("Expected Outstanding Amount"), fieldname="expected_outstanding")

		self.setup_ageing_columns()
		

		self.add_column(_("Advance Amount"), fieldname="advance")
		self.add_column(_("Invoiced Amount"), fieldname="invoiced")
		self.add_column(_("Paid Amount"), fieldname="paid")
		credit_debit_label = "Credit Note" if self.account_type == "Receivable" else "Debit Note"
		self.add_column(_(credit_debit_label), fieldname="credit_note")

		if self.filters.show_gl_balance:
			self.add_column(_("GL Balance"), fieldname="gl_balance")
			self.add_column(_("Difference"), fieldname="diff")
		if self.account_type == "Receivable":
			self.add_column(
				label=_("Territory"), fieldname="territory", fieldtype="Link", options="Territory"
			)
		

		if self.filters.show_future_payments:
			self.add_column(label=_("Future Payment Amount"), fieldname="future_amount")
			self.add_column(label=_("Remaining Balance"), fieldname="remaining_balance")

		
			
			self.add_column(label=_("Sales Head"), fieldname="sales_head", fieldtype="Data")
			self.add_column(label=_("Sales Representative Central"), fieldname="sales_representative_central", fieldtype="Data")
			
			if self.filters.show_sales_person:
				self.add_column(label=_("Sales Person"), fieldname="sales_person", fieldtype="Data")

			if self.filters.sales_partner:
				self.add_column(label=_("Sales Partner"), fieldname="default_sales_partner", fieldtype="Data")

		else:
			pass
			# self.add_column(
			# 	label=_("Supplier Group"),
			# 	fieldname="supplier_group",
			# 	fieldtype="Link",
			# 	options="Supplier Group",
			# )

		# self.add_column(
		# 	label=_("Currency"), fieldname="currency", fieldtype="Link", options="Currency", width=80
		# )

	def setup_ageing_columns(self):
		for i, label in enumerate(
			[
				"0-{range1}".format(range1=self.filters["range1"]),
				"{range1}-{range2}".format(
					range1=cint(self.filters["range1"]) + 1, range2=self.filters["range2"]
				),
				"{range2}-{range3}".format(
					range2=cint(self.filters["range2"]) + 1, range3=self.filters["range3"]
				),
				"{range3}-{range4}".format(
					range3=cint(self.filters["range3"]) + 1, range4=self.filters["range4"]
				),
				"{range4}-{above}".format(range4=cint(self.filters["range4"]) + 1, above=_("Above")),
			]
		):
			self.add_column(label=label, fieldname="range" + str(i + 1))

		# Add column for total due amount
		self.add_column(label="Total Amount Due", fieldname="total_due")
	


def get_gl_balance(report_date, company):
	gle = frappe.qb.DocType("GL Entry")
	return frappe._dict(
		frappe.qb.from_(gle)
		.select(gle.party, Sum(gle.debit - gle.credit))
		.where((gle.posting_date <= report_date) & (gle.is_cancelled == 0) & (gle.company == company))
		.groupby(gle.party)
		.run()
	)
