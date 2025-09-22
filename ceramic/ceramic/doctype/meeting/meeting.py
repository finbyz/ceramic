# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import cint, getdate, get_fullname, get_url_to_form,now_datetime, get_datetime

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

	def on_submit(self):
		user_name = frappe.db.get_value("Employee",{"user_id":frappe.session.user},"employee_name")
		url = get_url_to_form("Meeting", self.name)
		# url = "http://erp.finbyz.in/desk#Form/Lead%20Meeting/" + self.name
		if user_name:
			discussed = "<strong><a href="+url+">"+self.name+"</a>: </strong>"+ user_name + " Met "+ str(self.contact_person) + " On "+ self.meeting_from +"<br>" + self.discussion.replace('\n', "<br>")
		else:
			discussed = "<strong><a href="+url+">"+self.name+"</a>: </strong>"+ frappe.session.user + " Met "+ str(self.contact_person)+ " On "+ self.meeting_from +"<br>" + self.discussion.replace('\n', "<br>")

		cm = frappe.new_doc("Comment")
		cm.subject = self.name
		cm.comment_type = "Comment"
		cm.content = discussed
		cm.reference_doctype = self.party_type
		cm.reference_name = self.party
		cm.comment_email = frappe.session.user
		cm.comment_by = user_name
		cm.save(ignore_permissions=True)
		
		# # When submit the Meeting then will create the Event
		# for d in self.get('actionables'):
		# 	if d.expected_completion_date:
		# 		date_obj = get_datetime(d.expected_completion_date)
		# 		starts_on = date_obj.replace(hour=0, minute=0, second=0, microsecond=0)
		# 		ends_on = date_obj.replace(hour=23, minute=59, second=59, microsecond=999999)
		# 		new_event = frappe.get_doc(dict(
		# 			doctype = 'Event',
		# 			subject = d.actionable +' - '+ d.responsible,
		# 			event_category = "Meeting",
		# 			event_type = d.event_type,
		# 			starts_on = starts_on,
		# 			ends_on = ends_on,
		# 			description = self.discussion
		# 		))
		# 		new_event.append('event_participants', {
		# 			'reference_doctype': "Meeting", 'reference_docname': self.name
		# 			})
		# 		new_event.save(ignore_permissions=True)