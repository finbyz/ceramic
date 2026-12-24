import frappe
from frappe import _

def validate(self,method):
	validate_customer_group(self)
	# validate_phone(self)

def validate_customer_group(self):
	pass
	# if self.customer_group:
	# 	if frappe.db.get_value("Customer Group",self.customer_group,'is_group'):
	# 		frappe.throw(_("Please select proper customer group"))
	# if self.territory:
	# 	if frappe.db.get_value("Territory",self.territory,'is_group'):
	# 		frappe.throw(_("Please select proper territory"))

def validate_phone(self):
	if self.phone:
		#frappe.throw(len(self.phone))
		number = self.phone[:3]
		if number != '+91':
			frappe.throw("Enter valid mobile number")
		#frappe.throw(str(len(self.phone)))
		if str(len(self.phone)) != '13':
			frappe.throw("Enter valid number")

# A Lead is only for its Lead Owner; System Manager and Local Admin see every Lead (see contact.py for the Lead's Contacts)
def get_permission_query_conditions(user=None, doctype=None):
    from ceramic.ceramic.doc_events.contact import sees_all_contacts

    user = user or frappe.session.user
    if sees_all_contacts(user):
        return ""
    return "ifnull(`tabLead`.lead_owner, '') = {user}".format(user=frappe.db.escape(user))


def has_permission(doc, ptype=None, user=None, debug=False):
    from ceramic.ceramic.doc_events.contact import sees_all_contacts

    user = user or frappe.session.user
    if sees_all_contacts(user) or ptype == "create":
        return True
    # the saved Lead Owner decides, so an owner can hand the Lead over to someone else
    lead_owner = None if doc.is_new() else frappe.db.get_value("Lead", doc.name, "lead_owner")
    return (lead_owner or doc.get("lead_owner")) == user


# "Spoke about" of a call, edited from the pencil on the call in the Lead's Activity timeline (public/js/doctype_js/lead.js).
# Anyone who can open the Lead may edit its calls; the call must be linked to this Lead.
def _get_lead_call(lead, fincall):
    frappe.has_permission("Lead", "read", lead, throw=True)
    call = frappe.db.get_value("Employee Fincall", fincall, ["name", "link_to", "link_name", "spoke_about"], as_dict=True)
    if not call or call.link_to != "Lead" or call.link_name != lead:
        frappe.throw(_("Call {0} is not linked to Lead {1}").format(fincall, lead))
    return call


@frappe.whitelist()
def get_call_spoke_about(lead, fincall):
    return _get_lead_call(lead, fincall).spoke_about or ""


@frappe.whitelist()
def update_call_spoke_about(lead, fincall, spoke_about=None):
    _get_lead_call(lead, fincall)
    call = frappe.get_doc("Employee Fincall", fincall)
    call.spoke_about = (spoke_about or "").strip()
    call.flags.ignore_permissions = True
    # older calls can miss mandatory fields; Productify's own comment job saves them the same way
    call.flags.ignore_mandatory = True
    # Employee Fincall.before_save rewrites the call's timeline comment with the new "Discussed" text
    call.save()
    return call.spoke_about
