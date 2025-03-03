import frappe


@frappe.whitelist()
def get_authorised_contacts(doctype, txt, searchfield, start, page_len, filters):
    party_name = filters.get("party_name")
    return frappe.db.sql("""
        SELECT 
            contact.name 
        FROM 
            `tabContact` AS contact
        INNER JOIN 
            `tabDynamic Link` AS links ON links.parent = contact.name
        WHERE 
            links.link_name = %s
    """, (party_name,))

def on_submit(self, method):
    if self.party_type == "Customer":
        frappe.db.set_value("Customer", self.party_name, "contract_start_date", self.start_date)
        frappe.db.set_value("Customer", self.party_name, "contract_no", self.name)
        frappe.db.set_value("Customer", self.party_name, "contract_end_date", self.end_date)
        frappe.db.set_value("Customer", self.party_name, "contract_status", self.contract_completion_status)

        frappe.msgprint(f"Updated contract dates and status for Customer: {self.party_name}")

def on_cancel(self, method):
    if self.party_type == "Customer":
        frappe.db.set_value("Customer", self.party_name, "contract_start_date", None)
        frappe.db.set_value("Customer", self.party_name, "contract_no", None)
        frappe.db.set_value("Customer", self.party_name, "contract_end_date", None)
        frappe.db.set_value("Customer", self.party_name, "contract_status", None)

        frappe.msgprint(f"Cleared contract details for Customer: {self.party_name}")
