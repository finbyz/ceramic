# Copyright (c) 2023, Finbyz Tech Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
import traceback
from frappe.model.rename_doc import rename_doc
from frappe.model.rename_doc import update_document_title

class DoctypeRenameLogs(Document):
	def create_rename_log(doctype, old_name, new_name, merge = False):
		if not frappe.get_meta(doctype).is_submittable:
			doc = frappe.new_doc("Doctype Rename Logs")
			doc.flags.ignore_links = True
			doc.doctype_name = doctype
			doc.old_document_name = old_name
			doc.sync_time = frappe.utils.now()
			doc.merge = merge
			doc.save()
			doc.db_set("current_document_name"  , new_name)

	def before_validate(self):
		if not self.is_renamed and frappe.db.get_single_value("Data Sync Setting", "sync_enabled"):
			try:
				update_document_title(self.doctype_name, self.old_document_name, new_name = self.current_document_name, merge = self.merge)
				self.is_renamed = 1
			except Exception:
				self.db_set('error_log', traceback.format_exc())
				frappe.db.rollback()
				frappe.log_error(title = "Document Rename Error", message = traceback.format_exc())