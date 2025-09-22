
# # api_key = "e4793ef26510683"
# # api_secret = "5f7b132c63dcd9e"
# in postman headers
# Authorization # token e4793ef26510683:5f7b132c63dcd9e


import frappe
import re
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
def get_contact_by_mobiles(phone):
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

@frappe.whitelist(allow_guest=False, methods=["POST"])
def meeting_create():
    data = frappe.local.form_dict
    try:
        visit_start_data_time = data.get("visit_start_data_time")
        meeting_date = datetime.strptime(visit_start_data_time, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d")
        purpose_field = frappe.get_meta("Meeting").get_field("purpose")
        valid_purposes = [p.strip() for p in purpose_field.options.split("\n")] if purpose_field and purpose_field.options else []

        # Use "Other" if provided purpose is invalid
        purpose = data.get("purpose")
        if purpose not in valid_purposes:
            purpose = "Other"

        meeting = frappe.get_doc({
            "doctype": "Meeting",
            "party_type": data.get("party_type"),
            "party": data.get("retailer_id"),
            "purpose": purpose,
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

        employees = data.get("employees")  # List of employee names
        if employees:
            matched_employee = None
            matched_sales_person = None

            for emp in employees:
                sales_person = frappe.db.get_value("Sales Person", {"employee": emp}, "name")
                if sales_person:
                    matched_employee = emp
                    matched_sales_person = sales_person
                    break  # stop at the first match

            if matched_employee and matched_sales_person:
                meeting.append("meeting_company_representative", {
                    "employee": matched_employee,
                    "sales_person": matched_sales_person
                })
            # else: no matching employee, so do not add any rows

        meeting.insert()
        meeting.submit()
        frappe.db.commit()
        return {"status": "success", "meeting_id": meeting.name}
    
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Create Meeting API")
        return {"status": "error", "message": str(e)}


   
@frappe.whitelist(allow_guest=False)
def territory_list():
    query = "SELECT name FROM `tabTerritory`"
    territories = frappe.db.sql(query, as_dict=True)
    return territories

def clean_phone_number(number):
    """Clean and validate phone number. Return empty string if invalid."""
    if not number:
        return ""
    number = number.strip()
    # Remove all characters except digits and '+'
    number = re.sub(r"[^\d+]", "", number)
    # Remove leading country code or zeros for validation
    number_digits = re.sub(r"^\+?91|^0+", "", number)
    if len(number_digits) < 7:
        return ""
    return number

@frappe.whitelist(allow_guest=False, methods=["POST"])
def lead_creation():
    data = frappe.local.form_dict
    full_name = data.get("contact_person_name", "").strip()
    name_parts = full_name.split(" ", 1)
    first_name = name_parts[0] if len(name_parts) > 0 else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    territory = data.get("territory")
    customer_group = data.get("customer_category") or ""

    # Fallback for missing Customer Group
    if not customer_group or not frappe.db.exists("Customer Group", customer_group):
        customer_group = "All Customer Groups"

    # Fallback for missing Territory
    territory_exists = frappe.db.sql(
        "SELECT COUNT(*) FROM `tabTerritory` WHERE name = %s", (territory,)
    )[0][0]
    if not territory_exists:
        if frappe.db.exists("Territory", "Unknown"):
            territory = "Unknown"

    # Clean phone numbers
    phone = clean_phone_number(data.get("phone"))
    alternate_phone = clean_phone_number(data.get("alternate_phone_number"))
    contact_mobile_number = clean_phone_number(data.get("contact_mobile_number"))

    # Determine primary phone/mobile
    if phone == alternate_phone:
        lead_phone = phone
        lead_mobile_no = ""
    else:
        lead_phone = phone
        lead_mobile_no = alternate_phone

    try:
        # Create Lead
        lead = frappe.get_doc({
            "doctype": "Lead",
            "company_name": data.get("company_name"),
            "customer_group": customer_group,
            "size_of_business": data.get("size_of_business"),
            "first_name": first_name,
            "last_name": last_name,
            "phone": lead_phone,
            "whatsapp_no": "",
            "mobile_no": lead_mobile_no,
            "email_id": data.get("email_id"),
            "territory": territory,
            "source": "MyCo",
            "status": "Lead"
        })
        lead.insert()

        # Attach image if available
        if data.get("shop_photo"):
            file_doc = frappe.get_doc({
                "doctype": "File",
                "file_name": "shop_photo.jpg",
                "attached_to_doctype": "Lead",
                "attached_to_name": lead.name,
                "content": data.get("shop_photo"),
                "is_private": 0
            })
            file_doc.insert()
            lead.image = file_doc.file_url
            lead.save()

        frappe.db.commit()

        # Handle address_line1 split
        full_address = (data.get("address_line1") or "").strip()
        if len(full_address) <= 90:
            address_line1 = full_address
            address_line2 = data.get("address_line2") or ""
        else:
            last_space = full_address[:90].rfind(" ")
            if last_space == -1:
                address_line1 = full_address[:90]
                address_line2 = full_address[90:].strip()
            else:
                address_line1 = full_address[:last_space].strip()
                address_line2 = full_address[last_space+1:].strip()
        # State name normalization map
        state_map = {
            "Pondicherry": "Puducherry",
            "Dadra and Nagar Haveli": "Dadra and Nagar Haveli and Daman and Diu",
            "Daman and Diu": "Dadra and Nagar Haveli and Daman and Diu"
        }

        # Normalize state name
        incoming_state = data.get("state")
        normalized_state = state_map.get(incoming_state, incoming_state)

        # Create Address
        address = frappe.get_doc({
            "doctype": "Address",
            "address_title": lead.name,
            "address_type": "Billing",
            "address_line1": address_line1,
            "address_line2": address_line2,
            "city": data.get("city"),
            "state": normalized_state,
            "country": data.get("country"),
            "pincode": data.get("pincode"),
            "latitude": data.get("latitude"),
            "longitude": data.get("longitude")
        })
        address.append("links", {
            "link_doctype": "Lead",
            "link_name": lead.name
        })
        address.insert()

        # Create Contact
        contact = frappe.get_doc({
            "doctype": "Contact",
            "first_name": data.get("contact_person_name_contact") or "",
            "last_name": data.get("last_name") or ""
        })
        contact.append("links", {
            "link_doctype": "Lead",
            "link_name": lead.name
        })

        # Add email if present
        email_id = data.get("email_id")
        if email_id:
            contact.append("email_ids", {
                "email_id": email_id,
                "is_primary": 1
            })

        # Build unique, valid phone list
        phones = []
        seen = set()

        def add_phone_entry(pn, is_primary_mobile, is_primary_phone, is_whatsapp):
            if pn and pn not in seen:
                phones.append({
                    "phone": pn,
                    "is_primary_mobile_no": is_primary_mobile,
                    "is_primary_phone": is_primary_phone,
                    "whatsapp_no": is_whatsapp
                })
                seen.add(pn)

        add_phone_entry(phone, 0, 1, 0)
        add_phone_entry(alternate_phone, 1, 0, 0)
        add_phone_entry(contact_mobile_number, 0, 0, 1)

        for p in phones:
            contact.append("phone_nos", p)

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

# @frappe.whitelist(allow_guest=False, methods=["GET"])
# def get_contact_by_mobile(phone):
#     """
#     Fetch contact by mobile or phone number from Contact and its linked Customer or Lead.
#     Matches both Contact.mobile_no and Contact Phone.phone with flexible pattern.
#     """
#     try:
#         # Clean the input phone number to retain only digits
#         clean_phone = re.sub(r'\D', '', phone)

#         if len(clean_phone) < 6:
#             return {
#                 "status": "error",
#                 "message": _("Please provide a valid phone number."),
#                 "phone": phone
#             }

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
#                 (
#                     REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') = '{clean_phone}'
#                     OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') = '{clean_phone}'
#                     OR REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') LIKE CONCAT('%', '{clean_phone}', '%')
#                     OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') LIKE CONCAT('%', '{clean_phone}', '%')
#                 )
#             ORDER BY 
#                 CASE dl.link_doctype
#                     WHEN 'Customer' THEN 1
#                     WHEN 'Lead' THEN 2
#                     ELSE 3
#                 END,
#                 c.modified DESC
#         """

#         # Execute the query
#         contact_details = frappe.db.sql(contact_query, as_dict=True)

#         if not contact_details:
#             return {
#                 "status": "error",
#                 "message": _("No contact found with this number."),
#                 "phone": phone
#             }

#         # Prepare response
#         contact = {
#             "phone": phone,
#             "territory": contact_details[0]["territory"],
#             "linked_to": []
#         }

#         seen_links = set()
#         for row in contact_details:
#             link_key = (row["link_doctype"], row["link_name"])
#             if link_key not in seen_links:
#                 seen_links.add(link_key)
#                 contact["linked_to"].append({
#                     "link_doctype": row["link_doctype"],
#                     "link_name": row["link_name"],
#                     "link_title": row["link_title"],
#                     "contact_name": row["contact_name"]
#                 })

#         return {
#             "status": "success",
#             "data": contact
#         }

#     except Exception as e:
#         frappe.log_error(frappe.get_traceback(), "Meeting API - Get Contact By Mobile/Phone")
#         return {
#             "status": "error",
#             "message": _("An error occurred while fetching contact."),
#             "error": str(e)
#         }



@frappe.whitelist(allow_guest=False, methods=["GET"])
def get_contact_by_mobile(phone):
    """
    Fetch contact by mobile or phone number from Contact and its linked Customer or Lead.
    Matches both Contact.mobile_no and Contact Phone.phone with flexible pattern.
    Skips Lead if it is already linked to a Customer (Customer.lead_name = Lead.name).
    """
    try:
        # Clean the input phone number to retain only digits
        clean_phone = re.sub(r'\D', '', phone)

        if len(clean_phone) < 6:
            return {
                "status": "error",
                "message": _("Please provide a valid phone number."),
                "phone": phone
            }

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
                (
                    REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') = '{clean_phone}'
                    OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') = '{clean_phone}'
                    OR REGEXP_REPLACE(c.mobile_no, '[^0-9]', '') LIKE CONCAT('%', '{clean_phone}', '%')
                    OR REGEXP_REPLACE(cp.phone, '[^0-9]', '') LIKE CONCAT('%', '{clean_phone}', '%')
                )
            ORDER BY 
                CASE dl.link_doctype
                    WHEN 'Customer' THEN 1
                    WHEN 'Lead' THEN 2
                    ELSE 3
                END,
                c.modified DESC
        """

        # Execute the query
        contact_details = frappe.db.sql(contact_query, as_dict=True)

        if not contact_details:
            return {
                "status": "error",
                "message": _("No contact found with this number."),
                "phone": phone
            }

        # Prepare response
        contact = {
            "phone": phone,
            "territory": contact_details[0]["territory"],
            "linked_to": []
        }

        seen_links = set()
        for row in contact_details:
            link_key = (row["link_doctype"], row["link_name"])

            if link_key in seen_links:
                continue

            # Skip Lead if already linked to a Customer
            if row["link_doctype"] == "Lead":
                exists_customer = frappe.db.exists("Customer", {"lead_name": row["link_name"]})
                if exists_customer:
                    continue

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
        frappe.log_error(frappe.get_traceback(), "Meeting API - Get Contact By Mobile/Phone")
        return {
            "status": "error",
            "message": _("An error occurred while fetching contact."),
            "error": str(e)
        }
