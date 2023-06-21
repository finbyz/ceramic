import frappe

def validate(self, method):
	if frappe.get_meta(self.voucher_type).has_field('primary_customer') and not self.primary_customer:
		self.primary_customer = frappe.db.get_value(self.voucher_type, self.voucher_no, 'primary_customer') or self.party or None