import frappe

def submit_transaction_delete_record():
    try:
        name="TDL0019"
        tdr=frappe.get_doc("Transaction Deletion Record",name)
        tdr.flags.ignore_permissions=True
        tdr.save()
        tdr.submit()
        frappe.db.commit()
    except Exception as e:
        frappe.db.rollback()
        print(str(e))
        
        
        
# "ceramic.screen.submit_transaction_delete_record"
# screen -dmSL transaction bench execute "ceramic.screen.submit_transaction_delete_record"