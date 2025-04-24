
# # api_key = "e4793ef26510683"
# # api_secret = "5f7b132c63dcd9e"
# in postman headers
# Authorization # token e4793ef26510683:5f7b132c63dcd9e


import frappe
from frappe import _
from frappe.utils import now
from datetime import datetime
@frappe.whitelist(allow_guest=False, methods=["GET"])
def get_all_contacts():
    """
    Fetch all contacts and their linked Customer or Lead using SQL.
    """
    try:
        # SQL query to fetch contacts with their linked Customer or Lead
        query = """
            SELECT 
                c.name AS contact_name, 
                c.email_id, 
                c.phone, 
                c.mobile_no,
                dl.link_doctype, 
                dl.link_name,
                cu.territory
            FROM 
                `tabContact` c
            LEFT JOIN 
                `tabDynamic Link` dl ON dl.parent = c.name AND dl.parenttype = 'Contact'
            LEFT JOIN
                `tabCustomer` cu ON cu.name = dl.link_name
            WHERE 
                dl.link_doctype IN ('Customer', 'Lead') OR dl.link_doctype IS NULL
        """
        
        # Execute the SQL query
        data = frappe.db.sql(query, as_dict=True)

        # Organize the data into a grouped format for better readability
        contacts = {}
        for row in data:
            contact_name = row["contact_name"]
            if contact_name not in contacts:
                contacts[contact_name] = {
                    "name": contact_name,
                    # "email_id": row["email_id"],
                    "phone": row["phone"],
                    "mobile_no": row["mobile_no"],
                    "territory":row["territory"],
                    "linked_to": []
                }
            if row["link_doctype"] and row["link_name"]:
                contacts[contact_name]["linked_to"].append({
                    "link_doctype": row["link_doctype"],
                    "link_name": row["link_name"]
                })

        return {
            "status": "success",
            "data": list(contacts.values())
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Meeting API - Get All Contacts")
        return {
            "status": "error",
            "message": _("An error occurred while fetching contacts."),
            "error": str(e)
        }

@frappe.whitelist(allow_guest=False, methods=["GET"])
def get_contact_by_mobile(phone):
    """
    Fetch contact by mobile number and its linked Customer or Lead.
    Ensures the mobile number is processed correctly and removes duplicate records.
    """
    try:
        contact_query = f"""
            SELECT 
                c.name AS contact_name,  
                dl.link_doctype, 
                dl.link_name,
                dl.link_title,
                COALESCE(cu.territory, l.territory) AS territory 
            FROM 
                `tabContact` AS c 
            LEFT JOIN 
                `tabContact Phone` AS cp 
            ON 
                cp.parent = c.name 
            JOIN 
                `tabDynamic Link` AS dl 
            ON 
                dl.parent = c.name 
            LEFT JOIN 
                `tabCustomer` cu 
            ON 
                cu.name = dl.link_name AND dl.link_doctype = 'Customer'
            LEFT JOIN 
                `tabLead` l 
            ON 
                l.name = dl.link_name AND dl.link_doctype = 'Lead'
            WHERE 
                LENGTH(REGEXP_REPLACE(COALESCE(c.mobile_no, cp.phone), '[^0-9]', '')) >= 10 
                AND (
                    REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') = REGEXP_REPLACE('{phone}', '[^0-9]', '') 
                    OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') = REGEXP_REPLACE('{phone}', '[^0-9]', '')  
                    OR REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') LIKE CONCAT('%', REGEXP_REPLACE('{phone}', '[^0-9]', ''), '%')
                    OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') LIKE CONCAT('%', REGEXP_REPLACE('{phone}', '[^0-9]', ''), '%')
                )
            ORDER BY 
                CASE dl.link_doctype
                    WHEN 'Customer' THEN 1
                    WHEN 'Lead' THEN 2
                    ELSE 3
                END,
                c.modified DESC
        """

        # Execute the SQL query to fetch contact details
        contact_details = frappe.db.sql(contact_query, as_dict=True)

        if not contact_details:
            return {
                "status": "error",
                "message": _("No contact found with this mobile number."),
                "phone": phone
            }

        # Prepare the response structure
        contact = {
            "phone": phone,
            "territory": contact_details[0]["territory"],
            "linked_to": []
        }

        # Use a set to avoid duplicate (link_doctype, link_name) combinations
        seen_links = set()
        for row in contact_details:
            link_key = (row["link_doctype"], row["link_name"])
            if link_key not in seen_links:
                seen_links.add(link_key)
                contact["linked_to"].append({
                    "link_doctype": row["link_doctype"],
                    "link_name": row["link_name"],
                    "link_title": row["link_title"],
                    "contact_name": row["contact_name"]
                })

        return {
            "status": "success",
            "data": contact
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Meeting API - Get Contact By Mobile")
        return {
            "status": "error",
            "message": _("An error occurred while fetching contact."),
            "error": str(e)
        }


# @frappe.whitelist(allow_guest=False, methods=["GET"])
# def get_contact_by_mobile(phone):
#     """
#     Fetch contact by mobile number and its linked Customer or Lead.
#     This function ensures the mobile number has a +91 country code, 
#     if not, it adds +91 and proceeds.
#     """
#     try:
#         contact_query = f"""
#             SELECT 
#                 c.name AS contact_name,  
#                 dl.link_doctype, 
#                 dl.link_name,
#                 dl.link_title,
#                 COALESCE(cu.territory, l.territory) AS territory 
#             FROM 
#                 `tabContact` AS c 
#             LEFT JOIN 
#                 `tabContact Phone` AS cp 
#             ON 
#                 cp.parent = c.name 
#             JOIN 
#                 `tabDynamic Link` AS dl 
#             ON 
#                 dl.parent = c.name 
#             LEFT JOIN 
#                 `tabCustomer` cu 
#             ON 
#                 cu.name = dl.link_name AND dl.link_doctype = 'Customer'
#             LEFT JOIN 
#                 `tabLead` l 
#             ON 
#                 l.name = dl.link_name AND dl.link_doctype = 'Lead'
#             WHERE 
#                 LENGTH(REGEXP_REPLACE(COALESCE(c.mobile_no, cp.phone), '[^0-9]', '')) >= 10 
#                 AND (
#                     REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') = REGEXP_REPLACE('{phone}', '[^0-9]', '') 
#                     OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') = REGEXP_REPLACE('{phone}', '[^0-9]', '')  
#                     OR REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') LIKE CONCAT('%', REGEXP_REPLACE('{phone}', '[^0-9]', ''), '%')
#                     OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') LIKE CONCAT('%', REGEXP_REPLACE('{phone}', '[^0-9]', ''), '%')
#                 )
#             ORDER BY 
#                 CASE dl.link_doctype
#                     WHEN 'Customer' THEN 1
#                     WHEN 'Lead' THEN 2
#                     ELSE 3
#                 END,
#                 c.modified DESC
#             ;
#         """


#         # Execute the SQL query to fetch contact details
#         contact_details = frappe.db.sql(contact_query, as_dict=True)

#         # If still no data found, return an error
#         if not contact_details:
#             return {
#                 "status": "error",
#                 "message": _("No contact found with this mobile number."),
#                 "phone": phone
#             }

#         # Prepare the response structure with the contact and linked information
#         contact = {
#             "phone": phone,
#             # "contact_name": contact_details[0]["contact_name"],  # Use the contact_name from the query result
#             "territory":contact_details[0]["territory"],
#             "linked_to": []
#         }

#         # Add linked Customer or Lead details from the `tabContact` query
#         for row in contact_details:
#             contact["linked_to"].append({
#                 "link_doctype": row["link_doctype"],
#                 "link_name": row["link_name"],
#                 "link_title":row["link_title"],
#                 "contact_name":row["contact_name"]
#             })

#         return {
#             "status": "success",
#             "data": contact
#         }

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Meeting API - Get Contact By Mobile")
#         return {
#             "status": "error",
#             "message": _("An error occurred while fetching contact."),
#             "error": str(e)
#         }

@frappe.whitelist(allow_guest=False, methods=["POST"])
def meeting_create():
    data = frappe.local.form_dict
    try:
        visit_start_data_time = data.get("visit_start_data_time")
        meeting_date = datetime.strptime(visit_start_data_time, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d")
        meeting = frappe.get_doc({
            "doctype": "Meeting",
            "party_type": data.get("party_type"),
            "party": data.get("retailer_id"),
            "purpose": data.get("purpose"),
            "meeting_date": meeting_date,
            "meeting_from": data.get("visit_start_data_time"),
            "meeting_to": data.get("visit_end_data_time"),
            "posting_date": now().split(" ")[0],
            "contact_person": data.get("contact_person"),
            "phone_no": data.get("contact_person_mobile_number"),
            "meeting_start_location": data.get("visit_start_location"),
            "longitude_start": data.get("visit_start_lng"),
            "longitude_end": data.get("visit_end_lng"),
            "meeting_end_location": data.get("visit_end_location"),
            "latitude_start": data.get("visit_start_lat"),
            "latitude_end": data.get("visit_end_lat"),
            "discussion": data.get("discussion"),
        })
        employees = data.get("employees")  # List of employee names/IDs
        if employees:
            for emp in employees:
                meeting.append("meeting_company_representative", {
                    "employee": emp
                })
        meeting.insert()
        frappe.db.commit()
        return {"status": "success", "meeting_id": meeting.name}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Create Meeting API")
        return {"status": "error", "message": str(e)}


# from datetime import datetime
# import frappe
# from frappe import _

# @frappe.whitelist(allow_guest=False, methods=["POST"])
# def meeting_create():
#     data = frappe.local.form_dict
#     # visit_start_data_time = data.get("visit_start_data_time")
#     # frappe.throw(str(visit_start_data_time))


#     # if not visit_start_data_time:
#     #     return {"status": "error", "message": _("Missing visit_start_data_time")}

#     try:
#         visit_start_data_time = data.get("visit_start_data_time")
#         meeting_date = datetime.strptime(visit_start_data_time, "%Y-%m-%d %H:%M:%S")
#         # frappe.throw(str(meeting_date))

#         meeting = frappe.get_doc({
#             "doctype": "Meeting",
#             "party_type": data.get("party_type"),
#             "party": data.get("retailer_id"),
#             "purpose": data.get("purpose"),
#             "meeting_date": meeting_date,
#             "meeting_from": visit_start_data_time,
#             "meeting_to": data.get("visit_end_data_time"),
#             "posting_date": now().split(" ")[0],
#             "contact_person": data.get("visit_by_name"),
#             "phone_no": data.get("visit_by_mobile_number"),
#             "meeting_start_location": data.get("visit_start_location"),
#             "longitude_start": data.get("visit_start_lng"),
#             "longitude_end": data.get("visit_end_lng"),
#             "meeting_end_location": data.get("visit_end_location"),
#             "latitude_start": data.get("visit_start_lat"),
#             "latitude_end": data.get("visit_end_lat"),
#             "discussion": data.get("discussion"),
#         })

#         employees = data.get("employees")
#         if employees:
#             for emp in employees:
#                 meeting.append("meeting_company_representative", {"employee": emp})

#         meeting.insert()
#         frappe.db.commit()
        
#         return {"status": "success", "meeting_id": meeting.name}

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Create Meeting API")
#         return {"status": "error", "message": str(e)}


@frappe.whitelist(allow_guest=False, methods=["POST"])
def lead_creation():
    data = frappe.local.form_dict
    full_name = data.get("contact_person_name", "").strip()
    territory_list = frappe.get_all("Territory")
    name_parts = full_name.split(" ", 1)
    first_name = name_parts[0] if len(name_parts) > 0 else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    territory = data.get("territory")

    # Query the database to check if the provided territory exists
    territory_exists = frappe.db.sql(
        "SELECT COUNT(*) FROM `tabTerritory` WHERE name = %s", (territory,)
    )[0][0]  # Fetch the first column from the first row

    # If the provided territory does not exist, fallback to "All Territories"
    if not territory_exists:
        all_territory_exists = frappe.db.sql(
            "SELECT COUNT(*) FROM `tabTerritory` WHERE name = %s", ("Unknown",)
        )[0][0]

        if all_territory_exists:
            territory = "Unknown"
    try:
        lead = frappe.get_doc({
            "doctype": "Lead",
            "company_name": data.get("company_name"),
            "customer_group": data.get("customer_category"),
            "size_of_business": data.get("size_of_business"),
            "first_name": first_name,
            "last_name": last_name,
            "whatsapp_no": data.get("contact_mobile_number"),
            "mobile_no": data.get("alternate_phone_number"),
            "email_id": data.get("email_id"),
            "phone": data.get("phone"),
            "territory":territory,
            "source":"MyCo",
            "status":"Lead"
            })
        lead.insert()

        # Step 2: Upload and attach the image after the Lead is created
        if data.get("shop_photo"):
            file_doc = frappe.get_doc({
                "doctype": "File",
                "file_name": "shop_photo.jpg",
                "attached_to_doctype": "Lead",
                "attached_to_name": lead.name,  # Now lead.name exists
                "content": data.get("shop_photo"),  # If this is a base64 string
                "is_private": 0  # Set to 1 for private images
            })
            file_doc.insert()
            
            # Step 3: Update the Lead with the file URL
            lead.image = file_doc.file_url
            lead.save()


        frappe.db.commit()

        # Create Address Linked to Lead
        address = frappe.get_doc({
            "doctype": "Address",
            "address_title": lead.name,
            "address_type": "Billing",
            "address_line1": data.get("address_line1"),
            "address_line2": data.get("address_line2"),
            "city": data.get("city"),
            "state": data.get("state"),
            "country": data.get("country"),
            "pincode": data.get("pincode"),
            "latitude":data.get("latitude"),
            "longitude":data.get("longitude")
        })
        address.append("links", {
            "link_doctype": "Lead",
            "link_name": lead.name
        })
        address.insert()
        
        # Create Contact Linked to Lead
        contact = frappe.get_doc({
            "doctype": "Contact",
            "first_name": data.get("contact_person_name_contact") or "",
            "last_name": data.get("last_name") or ""
        })
        contact.append("links", {
            "link_doctype": "Lead",
            "link_name": lead.name
        })

        # Add email only if provided
        email_id = data.get("email_id")
        if email_id:
            contact.append("email_ids", {
                "email_id": email_id,
                "is_primary": 1
            })

        # Add phone only if provided
        phone = data.get("phone")
        if phone:
            contact.append("phone_nos", {
                "phone": phone,
                "is_primary_mobile_no": 1,
                "is_primary_phone":1,
                "whatsapp_no":1
            })
        contact_mobile_number = data.get("contact_mobile_number","")
        if contact_mobile_number:
            contact.append("phone_nos",{
                "phone": contact_mobile_number,
                "is_primary_mobile_no": 0,
                "is_primary_phone": 0,
                "whatsapp_no": 0
            })


        contact.insert()
        frappe.db.commit()

        return {
            "status": "success",
            "lead_id": lead.name,
            "address_id": address.name,
            "contact_id": contact.name
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Create Lead API")
        return {"status": "error", "message": str(e)}
    
@frappe.whitelist(allow_guest=False)
def territory_list():
    query = "SELECT name FROM `tabTerritory`"
    territories = frappe.db.sql(query, as_dict=True)
    return territories


# @frappe.whitelist(allow_guest=False, methods=["GET"])
# def get_all_contacts_address():
#     try:
#         query = """
#             SELECT DISTINCT
#                 c.name AS contact_name, 
#                 c.email_id, 
#                 c.phone, 
#                 c.mobile_no,
#                 dl.link_doctype, 
#                 dl.link_name,
#                 ad.city,
#                 ad.state,
#                 ad.country
#             FROM 
#                 `tabContact` c
#             LEFT JOIN 
#                 `tabDynamic Link` dl ON dl.parent = c.name AND dl.link_doctype IN ('Customer', 'Lead')
#             LEFT JOIN 
#                 `tabDynamic Link` adl ON adl.link_name = dl.link_name AND adl.link_doctype = 'Customer'
#             LEFT JOIN 
#                 `tabAddress` ad ON ad.name = adl.parent
#         """

#         data = frappe.db.sql(query, as_dict=True)

#         contacts = {}
#         for row in data:
#             contact_name = row["contact_name"]
#             if contact_name not in contacts:
#                 contacts[contact_name] = {
#                     "name": contact_name,
#                     "email_id": row.get("email_id"),
#                     "phone": row.get("phone"),
#                     "mobile_no": row.get("mobile_no"),
#                     "linked_to": set(),
#                     "addresses": set()
#                 }
            
#             if row["link_doctype"] and row["link_name"]:
#                 contacts[contact_name]["linked_to"].add((row["link_doctype"], row["link_name"]))
            
#             if row.get("city") or row.get("state") or row.get("country"):
#                 address_key = (row.get("city"), row.get("state"), row.get("country"))
#                 contacts[contact_name]["addresses"].add(address_key)

#         # Convert sets back to lists for JSON serialization
#         for contact in contacts.values():
#             contact["linked_to"] = [{"link_doctype": l[0], "link_name": l[1]} for l in contact["linked_to"]]
#             contact["addresses"] = [
#                 {
#                     "city": addr[0],
#                     "state": addr[1],
#                     "country": addr[2]
#                 } for addr in contact["addresses"]
#             ]

#         return {
#             "status": "success",
#             "data": list(contacts.values())
#         }

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Get All Contacts with Address Error")
#         return {
#             "status": "error",
#             "message": _("An error occurred while fetching contacts."),
#             "error": str(e)
#         }

# @frappe.whitelist(allow_guest=False, methods=["GET"])
# def get_contact_by_mobile_and_address(phone):
#     """
#     Fetch contact by mobile number and its linked Customer or Lead with address details.
#     Ensures the mobile number has a +91 country code if not present.
#     """
#     try:
#         # Remove spaces from the phone number
#         phone = phone.replace(" ", "")

#         # Ensure the phone number starts with +91, else add it
#         if phone[0] == "0":
#             phone = "+91" + phone[1:]  # If starts with '0', add '+91' and remove leading zero
#         elif phone[:2] == "91" and phone[0] != "+":
#             phone = "+" + phone  # If starts with "91" but doesn't have "+", add "+"
#         elif phone[0] != "+":
#             phone = "+91" + phone  # If it doesn't start with '+' or '0', add '+91'

#         # SQL query to fetch contact details along with linked addresses
#         query = f"""
#             SELECT DISTINCT
#                 c.name AS contact_name,
#                 dl.link_doctype,
#                 dl.link_name,
#                 ad.city,
#                 ad.state,
#                 ad.country
#             FROM 
#                 `tabContact` c
#             JOIN 
#                 `tabContact Phone` cp ON cp.parent = c.name
#             LEFT JOIN 
#                 `tabDynamic Link` dl ON dl.parent = c.name AND dl.link_doctype IN ('Customer', 'Lead')
#             LEFT JOIN 
#                 `tabDynamic Link` adl ON adl.link_name = dl.link_name AND adl.link_doctype = 'Customer'
#             LEFT JOIN 
#                 `tabAddress` ad ON ad.name = adl.parent
#             WHERE 
#                 LENGTH(cp.phone) >= 10
#                 AND (cp.phone = '{phone}' 
#                 OR cp.phone LIKE '%{phone}' 
#                 OR '{phone}' LIKE CONCAT("%", cp.phone))
#             ORDER BY 
#                 CASE dl.link_doctype
#                     WHEN 'Customer' THEN 1
#                     WHEN 'Lead' THEN 2
#                     ELSE 3
#                 END,
#                 c.modified DESC
#             LIMIT 1;
#         """

#         # Execute the query
#         data = frappe.db.sql(query, as_dict=True)

#         # If no data found, return an error response
#         if not data:
#             return {
#                 "status": "error",
#                 "message": _("No contact found with this mobile number."),
#                 "phone": phone
#             }

#         # Prepare the response structure
#         contact_name = data[0]["contact_name"]
#         contact = {
#             "phone": phone,
#             "contact_name": contact_name,
#             "linked_to": set(),
#             "addresses": set()
#         }

#         for row in data:
#             if row["link_doctype"] and row["link_name"]:
#                 contact["linked_to"].add((row["link_doctype"], row["link_name"]))

#             if row.get("city") or row.get("state") or row.get("country"):
#                 address_key = (row.get("city"), row.get("state"), row.get("country"))
#                 contact["addresses"].add(address_key)

#         # Convert sets back to lists for JSON serialization
#         contact["linked_to"] = [{"link_doctype": l[0], "link_name": l[1]} for l in contact["linked_to"]]
#         contact["addresses"] = [
#             {
#                 "city": addr[0],
#                 "state": addr[1],
#                 "country": addr[2]
#             } for addr in contact["addresses"]
#         ]

#         return {
#             "status": "success",
#             "data": contact
#         }

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Get Contact By Mobile Error")
#         return {
#             "status": "error",
#             "message": _("An error occurred while fetching contact."),
#             "error": str(e)
#         }
