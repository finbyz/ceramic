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
