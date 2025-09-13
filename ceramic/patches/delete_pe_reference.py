import frappe

def execute():
        company='Millennia Ceramica Pvt Ltd'
        payment_entry_list=frappe.get_all("Payment Entry", filters={"company": company, "posting_date": ["<=", '2024-08-31']},fields=['name','party','posting_date'])
        print(str(payment_entry_list))
        for p in payment_entry_list:
            print(str(p))
            print(str(p.party))
            frappe.db.set_value("Payment Entry",p.name, "pe_ref", '')
                # payment_entry=frappe.get_doc("Payment Entry",p.name)
                # payment_entry.pe_ref=''
                # payment_entry.flags.ignore_permissions=True
                # payment_entry.save()
