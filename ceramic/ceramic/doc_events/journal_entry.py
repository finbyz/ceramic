import frappe

def on_submit(self,method):
    if frappe.db.get_value("Company", self.company, "authority") == "Unauthorized":
        if self.primary_customer:
            frappe.throw("Primary Customer Must be Blank for Unauthorized Company")