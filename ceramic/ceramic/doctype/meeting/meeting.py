# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class Meeting(Document):
	def validate(self):
		if self.party_type == "Lead" and self.party:
			lead = frappe.get_doc("Lead", self.party)
			self.company_name = lead.company_name
		if self.party_type == "Customer" and self.party:
			customer = frappe.get_doc("Customer",self.party)
			self.company_name = customer.customer_name
	def before_insert(self):
		if self.party_type == "Lead" and self.party:
			lead = frappe.get_doc("Lead", self.party)
			self.company_name = lead.company_name
		if self.party_type == "Customer" and self.party:
			customer = frappe.get_doc("Customer",self.party)
			self.company_name = customer.customer_name