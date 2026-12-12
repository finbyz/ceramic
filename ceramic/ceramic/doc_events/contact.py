# import frappe
# from frappe import _
# from frappe.utils import cint
# import re

# def validate(self,method):
#     validate_contact_number(self)

# def validate_contact_number(self):
#     pattern = r'^\+91[1-9]\d{9}$'
#     if self.get('phone_nos'):
#         for contact in self.phone_nos:
#             if contact.phone:
#                 if not  re.match(pattern, contact.phone):
#                     frappe.throw('Please Enter Correct Phone Number followed by +91 and 10 digit')


import frappe
from frappe import _
import re
from typing import Optional

class ContactValidator:
    def __init__(self):
        self.PHONE_PATTERN = r'^\+(91|977)[1-9]\d{9}$'
        self.PHONE_ERROR_MSG = _('Please enter a valid phone number starting with +91 or +977 followed by 10 digits')

    def validate_phone_format(self, phone: str) -> bool:
        """Validate if phone number matches the required format."""
        return bool(re.match(self.PHONE_PATTERN, phone))

    def get_invalid_phone_message(self, phone: str) -> str:
        """Generate specific error message based on phone number issues."""
        if not phone.startswith('+91') and not phone.startswith('+977') :
            return _('Phone number must start with +91 or +977')
        if not len(phone) == 13:
            return _('Phone number must be exactly 10 digits after +91')
        if not phone[3:].isdigit():
            return _('Phone number must contain only digits after +91')
        if phone[3] == '0':
            return _('Phone number cannot start with 0 after +91 or +977')
        return self.PHONE_ERROR_MSG

    def validate_contact(self, doc) -> None:
        """Validate phone numbers in a contact."""
        if doc.get('phone_nos'):
            for contact in doc.phone_nos:
                phone = contact.get('phone')
                if phone and not self.validate_phone_format(phone):
                    frappe.throw(
                        self.get_invalid_phone_message(phone),
                        title=_('Invalid Phone Number')
                    )
            

def validate(doc, method):
    """Validate document."""
    validator = ContactValidator()
    validator.validate_contact(doc)

# A Contact linked to a Lead belongs to that Lead's owner: other users do not see it.
# System Manager and Local Admin see every Contact and Lead. Contacts of Customers, Suppliers or nothing keep
# their usual permissions.
ALL_CONTACTS_ROLES = {"System Manager", "Local Admin"}


def sees_all_contacts(user):
    return user == "Administrator" or bool(ALL_CONTACTS_ROLES.intersection(frappe.get_roles(user)))


def get_permission_query_conditions(user=None, doctype=None):
    user = user or frappe.session.user
    if sees_all_contacts(user):
        return ""

    return """not exists (
        select 1 from `tabDynamic Link` lead_link
        join `tabLead` lead on lead.name = lead_link.link_name
        where lead_link.parenttype = 'Contact' and lead_link.parent = `tabContact`.name
            and lead_link.link_doctype = 'Lead' and ifnull(lead.lead_owner, '') != {user}
    )""".format(user=frappe.db.escape(user))


def has_permission(doc, ptype=None, user=None, debug=False):
    user = user or frappe.session.user
    if sees_all_contacts(user):
        return True

    leads = [d.link_name for d in doc.get("links") or [] if d.link_doctype == "Lead" and d.link_name]
    if not leads:
        return True

    owners = frappe.get_all("Lead", filters={"name": ["in", leads]}, pluck="lead_owner")
    return all(owner == user for owner in owners)
