# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class Meeting(Document):
	def validate(self):
		if self.party_type == "Lead" and self.party:
			lead = frappe.get_doc("Lead", self.party)
			self.company_name = lead.company_name
			self.territory = lead.territory
		if self.party_type == "Customer" and self.party:
			customer = frappe.get_doc("Customer",self.party)
			self.company_name = customer.customer_name
			self.territory = customer.territory
		if self.meeting_company_representative:
			self.sales_person = self.meeting_company_representative[0].sales_person or None
		else:
			self.sales_person = None
	def before_insert(self):
		if self.party_type == "Lead" and self.party:
			lead = frappe.get_doc("Lead", self.party)
			self.company_name = lead.company_name
			self.territory = lead.territory
		if self.party_type == "Customer" and self.party:
			customer = frappe.get_doc("Customer",self.party)
			self.company_name = customer.customer_name
			self.territory = customer.territory
		if self.meeting_company_representative:
			self.sales_person = self.meeting_company_representative[0].sales_person or None
		else:
			self.sales_person = None