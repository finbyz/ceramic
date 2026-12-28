import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.mapper import get_mapped_doc
from frappe.model.utils import get_fetch_values
from erpnext.stock.doctype.delivery_note.delivery_note import get_returned_qty_map,get_invoiced_qty_map
from frappe.contacts.doctype.address.address import get_company_address
from ceramic.ceramic.doc_events.sales_order import calculate_rate, get_tax_template
from ceramic.api import company_authorization
import jinja2
import re
from frappe.utils import cint
from frappe.model.rename_doc import rename_doc
from frappe.model.naming import make_autoname
from erpnext.accounts.utils import get_fiscal_year
from frappe.utils import nowdate
import datetime
# from erpnext.stock.doctype.serial_no.serial_no import get_delivery_note_serial_no
from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_received_items,validate_inter_company_transaction,get_inter_company_details,update_address,update_taxes,set_purchase_references


def on_update_after_submit(self, method):
    update_gl_entry(self)
    update_invoice_status(self)
    # Default series_value from last 4 digits before optional -X suffix
    if not self.name:
        return

    # Split invoice name by dash
    # SI252605-2254-10 → ['SI252605', '2254', '10']
    parts = self.name.split("-")

    # Safety check
    if len(parts) < 2:
        return

    base_series = parts[1]

    # Must be numeric
    if not base_series.isdigit():
        return

    # DO NOT change base series on cancel/amend
    if cint(self.series_value) != cint(base_series):
        self.series_value = base_series

        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "series_value",
            base_series,
            update_modified=False
        )

        # redeem_customer_credit_points(self)

def update_gl_entry(self):
    gl_pc = frappe.db.get_value("GL Entry", {'voucher_no' : self.name, "primary_customer" : ['is', 'set']}, 'primary_customer')
    if gl_pc != self.primary_customer:
        frappe.db.sql(f"""
            UPDATE `tabGL Entry`
            SET primary_customer = '{self.primary_customer}'
            WHERE primary_customer != '' and primary_customer is NOT NULL and voucher_no = '{self.name}' and is_cancelled = 0
        """)

def before_submit(self, method):
    validate_taxes_and_charges(self)
    validate_verify_mobile_no_and_email(self)
    create_contact(self)
    set_letter_head(self)
    update_invoice_status(self)
    custom_make_inter_company_purchase_invoice(self.customer,self.company,self.name,None)
    
    
def update_invoice_status(self):
    # Get all sales invoices
    sales_invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "name": ["!=", self.name],
            "primary_customer": self.primary_customer,
            "invoice_status": ["!=", "New Order Received"],
            "company":self.company,
            "docstatus":1
        },
        pluck="name"
    )

    # Update invoice status
    for invoice_name in sales_invoices:
        # Using db_set is good for single field updates
        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            "invoice_status",
            "New Order Received",
            update_modified=True
        )

    # Single commit at the end
    # NewV16: commit removed - disabled inside submit/cancel doc_events; writes persist via the enclosing transaction

def check_verify_mobile_no(self):
    if not self.verify_mobile_no:
        frappe.throw("Verify Mobile No cannot be vaccant")

def validate_verify_mobile_no_and_email(self):
    if self.verify_mobile_no:
        if self.verify_mobile_no.startswith('+91'):
            # +91 followed by 10 digits starting with 6-9
            pattern = r'^\+91[6-9]\d{9}$'
        elif self.verify_mobile_no.startswith('+997'):
            # +997 followed by exactly 10 digits
            pattern = r'^\+997\d{10}$'
        elif self.verify_mobile_no.startswith('+977'):
            # +977 followed by 10 digits starting with 9
            pattern = r'^\+9779\d{9}$'
        else:
            frappe.throw('Mobile number must start with +91, +997, or +977')

        if not re.match(pattern, self.verify_mobile_no):
            frappe.throw('Please enter a valid mobile number for the selected country code.')
    # Verify Mobile No is optional on submit; the format is checked only when it is filled.

    # Validate Email Address
    if self.contact_email:
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, self.contact_email):
            frappe.throw('Please enter a valid Email Address')

# def create_contact(self):
#     if self.contact_person:
#         if self.verify_mobile_no and not frappe.db.exists("Contact Phone",
#             {"parent": self.contact_person, "phone": self.verify_mobile_no}):
#             new_contact_details = frappe.get_doc({
#                 "doctype": "Contact",
#                 "first_name": self.billing_address_title,
#                 "email_ids": [{
#                     "email_id": self.contact_email,
#                     "is_primary": 1
#                 }] if self.contact_email else [],
#                 "phone_nos": [{
#                     "phone": self.verify_mobile_no,
#                     "is_primary_phone": 1,
#                     "is_primary_mobile_no": 1
#                 }] if self.verify_mobile_no else [],
#                 "links": [{
#                     "link_doctype": "Customer",
#                     "link_name": self.customer,
#                     "link_title": self.customer
#                 }],
#                 "is_primary_contact": 1
#             })
            
#             new_contact_details.flags.ignore_permissions = True
#             new_contact_details.insert(ignore_mandatory=True)
#         else:
#             contact_person_data = frappe.get_doc("Contact", self.contact_person)
            
#             if self.contact_email and not frappe.db.exists("Contact Email", 
#                 {"parent": self.contact_person, "email_id": self.contact_email}):
#                 contact_person_data.append("email_ids", {
#                     "email_id": self.contact_email,
#                     "is_primary": 0
#                 })
                
#             contact_person_data.flags.ignore_permissions = True
#             contact_person_data.save()
#             frappe.db.commit()
        
#     else:
#         # Create new contact
#         new_contact_details = frappe.get_doc({
#             "doctype": "Contact",
#             "first_name": self.billing_address_title,
#             "email_ids": [{
#                 "email_id": self.contact_email,
#                 "is_primary": 1
#             }] if self.contact_email else [],
#             "phone_nos": [{
#                 "phone": self.verify_mobile_no,
#                 "is_primary_phone": 1,
#                 "is_primary_mobile_no": 1
#             }] if self.verify_mobile_no else [],
#             "links": [{
#                 "link_doctype": "Customer",
#                 "link_name": self.customer,
#                 "link_title": self.customer
#             }],
#             "is_primary_contact": 1
#         })
        
#         new_contact_details.flags.ignore_permissions = True
#         new_contact_details.insert(ignore_mandatory=True)

@frappe.whitelist()
def delink_sales_invoices(frm):
    try:
        # Ensure doc is always a Frappe document
        if isinstance(frm, str):
            doc = frappe.get_doc("Sales Invoice", frm)

        if doc.si_ref:
            linked_invoice = frappe.get_doc("Sales Invoice", doc.si_ref)
            frappe.db.set_value("Sales Invoice", linked_invoice.name, "si_ref", None)
            return "Success"

    except Exception as e:
        # fallback: use str(doc) if .name doesn't exist
        doc_name = getattr(doc, "name", doc)
        frappe.log_error(f"❌ Error in before_cancel for {doc_name}: {str(e)}", "Purchase Invoice Cancel Error")
        return str(e)


def create_contact(self):
    def generate_unique_contact_name(base_name, customer):
        """Helper function to generate a unique contact name"""
        counter = 1
        while True:
            proposed_name = f"{base_name}-{counter}-{customer}"
            if not frappe.db.exists("Contact", proposed_name):
                return proposed_name, counter
            counter += 1

    if self.contact_person:
        is_phone_no_exist=False
        excute_query=frappe.db.sql(f""" select contact.name from `tabContact` as contact
                                    LEFT JOIN `tabDynamic Link` as dl on dl.parent=contact.name
                                    LEFT JOIN `tabContact Phone` as cp on cp.parent=contact.name
                                    where dl.link_name='{self.customer}' and cp.phone='{self.verify_mobile_no}' """,as_dict=1)
        if excute_query:
            is_phone_no_exist=True
        if self.verify_mobile_no and not frappe.db.exists("Contact Phone",
            {"parent": self.contact_person, "phone": self.verify_mobile_no}) and not is_phone_no_exist:
            
            # Generate unique contact name
            unique_name, counter = generate_unique_contact_name(
                self.billing_address_title, 
                self.customer
            )
            
            # Create new contact using new_doc()
            new_contact = frappe.new_doc("Contact")
            new_contact.name = unique_name  # Set the name explicitly
            new_contact.first_name = f"{self.billing_address_title}-{counter}"
            
            # Add email if exists
            if self.contact_email:
                new_contact.append("email_ids", {
                    "email_id": self.contact_email,
                    "is_primary": 1
                })
            
            # Add phone if exists
            if self.verify_mobile_no:
                new_contact.append("phone_nos", {
                    "phone": self.verify_mobile_no,
                    "is_primary_phone": 1,
                    "is_primary_mobile_no": 1
                })
            
            # Add customer link
            new_contact.append("links", {
                "link_doctype": "Customer",
                "link_name": self.customer,
                "link_title": self.customer
            })
            
            new_contact.is_primary_contact = 1
            new_contact.flags.ignore_permissions = True
            try:
                new_contact.insert(ignore_mandatory=True)
            except frappe.DuplicateEntryError:
                # In case of race condition, retry with a new name
                unique_name, counter = generate_unique_contact_name(
                    self.billing_address_title, 
                    self.customer
                )
                new_contact.name = unique_name
                new_contact.first_name = f"{self.billing_address_title}-{counter}"
                new_contact.latest_update=datetime.datetime.now().date()
                new_contact.insert(ignore_mandatory=True)
            
        else:
            contact_person_data = frappe.get_doc("Contact", self.contact_person)
            
            if self.contact_email and not frappe.db.exists("Contact Email", 
                {"parent": self.contact_person, "email_id": self.contact_email}):
                contact_person_data.append("email_ids", {
                    "email_id": self.contact_email,
                    "is_primary": 0
                })
            contact_person_data.latest_update=datetime.datetime.now().date()  
            contact_person_data.flags.ignore_permissions = True
            contact_person_data.save()
            # NewV16: commit removed - disabled inside submit/cancel doc_events; writes persist via the enclosing transaction

    else:
        # Contact Person is no longer filled from the customer, so it is empty on most invoices.
        # Only make a new contact for a Verify Mobile No that is not already one of the customer's contacts.
        if not self.verify_mobile_no:
            return
        if frappe.db.sql("""select 1 from `tabContact Phone` cp
                join `tabDynamic Link` dl on dl.parent = cp.parent and dl.parenttype = 'Contact'
                where dl.link_doctype = 'Customer' and dl.link_name = %s and cp.phone = %s limit 1""",
                (self.customer, self.verify_mobile_no)):
            return
        # Generate unique contact name
        unique_name, counter = generate_unique_contact_name(
            self.billing_address_title, 
            self.customer
        )
        
        # Create new contact using new_doc()
        new_contact = frappe.new_doc("Contact")
        new_contact.name = unique_name  # Set the name explicitly
        new_contact.first_name = f"{self.billing_address_title}-{counter}"
        
        # Add email if exists
        if self.contact_email:
            new_contact.append("email_ids", {
                "email_id": self.contact_email,
                "is_primary": 1
            })
        
        # Add phone if exists
        if self.verify_mobile_no:
            new_contact.append("phone_nos", {
                "phone": self.verify_mobile_no,
                "is_primary_phone": 1,
                "is_primary_mobile_no": 1
            })
        
        # Add customer link
        new_contact.append("links", {
            "link_doctype": "Customer",
            "link_name": self.customer,
            "link_title": self.customer
        })
        
        new_contact.is_primary_contact = 1
        new_contact.flags.ignore_permissions = True
        try:
            new_contact.insert(ignore_mandatory=True)
        except frappe.DuplicateEntryError:
            # In case of race condition, retry with a new name
            unique_name, counter = generate_unique_contact_name(
                self.billing_address_title, 
                self.customer
            )
            new_contact.name = unique_name
            new_contact.first_name = f"{self.billing_address_title}-{counter}"
            new_contact.latest_update=datetime.datetime.now().date()
            new_contact.insert(ignore_mandatory=True)
     

# Delivery Note only: its Sales Team is one row for the document company, built from
# Sales Head, Sales Representative Central / Area Sales Manager and Dispatch Person.
# Sales Invoice uses get_sales_persons_from_sales_team / before_validate below instead.
SALES_TEAM_FROM_HEADER_DOCTYPES = ("Delivery Note",)

EMPTY_SALES_PERSONS = frappe._dict(sales_head=None, regional_sales_manager=None, dispatch_person=None)


def get_customer_sales_persons(customer, primary_customer, company):
    """Return sales_head, regional_sales_manager and dispatch_person from the
    first Customer Sales Team row whose company matches, checking the customer
    first and then the primary customer. None if no row matches."""
    if not company:
        return None

    for party in (customer, primary_customer):
        if not party:
            continue
        rows = frappe.get_all(
            "Sales Team",
            filters={"parenttype": "Customer", "parent": party},
            fields=["sales_person", "regional_sales_manager", "sales_manager", "company", "company_"],
            order_by="idx asc",
        )
        for row in rows:
            if company in ((row.company or "").strip(), (row.company_ or "").strip()):
                return frappe._dict(
                    sales_head=row.sales_person,
                    regional_sales_manager=row.regional_sales_manager,
                    dispatch_person=row.sales_manager,
                )
    return None


@frappe.whitelist()
def get_sales_persons_for_invoice(customer, company, primary_customer=None):
    """Used by the Delivery Note form when the customer or company changes,
    so the header fields and Sales Team row show before saving."""
    frappe.has_permission("Customer", "read", customer, throw=True)
    if not primary_customer:
        primary_customer = frappe.db.get_value("Customer", customer, "primary_customer")
    return get_customer_sales_persons(customer, primary_customer, company)


@frappe.whitelist()
def get_party_details(
    party=None,
    account=None,
    party_type="Customer",
    company=None,
    posting_date=None,
    bill_date=None,
    price_list=None,
    currency=None,
    doctype=None,
    ignore_permissions=False,
    fetch_payment_terms_template=True,
    party_address=None,
    company_address=None,
    shipping_address=None,
    dispatch_address=None,
    pos_profile=None,
):
    """Override of erpnext.accounts.party.get_party_details (see hooks.py).
    ERPNext copies every Customer Sales Team row (one per company) into the
    document. For Delivery Note, return instead the single
    row for the document company plus the header fields, the same as
    set_sales_team_from_header. Other doctypes are unchanged."""
    from erpnext.accounts.party import get_party_details as erpnext_get_party_details

    # Same parameters as ERPNext's method, so request fields such as cmd are
    # not passed on. ignore_permissions is accepted but not forwarded: the
    # whitelisted ERPNext method always runs with permission checks.
    out = erpnext_get_party_details(
        party=party,
        account=account,
        party_type=party_type,
        company=company,
        posting_date=posting_date,
        bill_date=bill_date,
        price_list=price_list,
        currency=currency,
        doctype=doctype,
        fetch_payment_terms_template=fetch_payment_terms_template,
        party_address=party_address,
        company_address=company_address,
        shipping_address=shipping_address,
        dispatch_address=dispatch_address,
        pos_profile=pos_profile,
    )
    if not out or doctype not in SALES_TEAM_FROM_HEADER_DOCTYPES or (party_type or "Customer") != "Customer" or not party:
        return out

    customer = party
    primary_customer = frappe.db.get_value("Customer", customer, "primary_customer")
    # Only a Sales Team row whose company matches is used. No match: all empty.
    values = get_customer_sales_persons(customer, primary_customer, company) or EMPTY_SALES_PERSONS
    out.update(values)
    out["sales_team"] = (
        [
            {
                "sales_person": values.sales_head,
                "allocated_percentage": 100,
                "regional_sales_manager": values.regional_sales_manager,
                "sales_manager": values.dispatch_person,
                "company": company,
            }
        ]
        if values.sales_head
        else []
    )
    return out


def set_sales_persons_from_customer(self):
    """Set sales_head, regional_sales_manager and dispatch_person from the
    Customer's Sales Team row whose company matches the document company.
    Runs server side because fetch_from (customer.sales_head etc.) overwrites
    the values set by the form on save. No matching row clears them."""
    # No matching row: clear the fields, so the Customer-level values that
    # fetch_from (customer.sales_head etc.) put there are not used.
    values = get_customer_sales_persons(self.customer, self.get("primary_customer"), self.company)
    self.update(values or EMPTY_SALES_PERSONS)


def set_sales_team_from_header(self):
    """Rebuild the Sales Team table as one row from the header fields
    Sales Head, Sales Representative Central (regional_sales_manager) and
    Dispatch Person, the same layout invoices had before Jan 2026.
    Runs in before_validate so ERPNext's validate_sales_team and
    calculate_contribution fill commission rate and contribution amount."""
    self.sales_team = []
    if not self.sales_head:
        return

    self.append("sales_team", {
        "sales_person": self.sales_head,
        "allocated_percentage": 100,
        "regional_sales_manager": self.regional_sales_manager,
        "sales_manager": self.dispatch_person,
        "company": self.company,
    })


SALES_TEAM_FIELD_MAP = (
    ("sales_person", "sales_head"),
    ("regional_sales_manager", "regional_sales_manager"),
    ("sales_manager", "dispatch_person"),
)


@frappe.whitelist()
def get_sales_persons_from_sales_team(customer, company, primary_customer=None):
    """Sales Head, Regional Sales Manager and Dispatch Person for an invoice, read from the
    Customer's Sales Team row whose Company is the invoice company's Alternate Company
    (set on the Company master). Falls back to the Primary Customer's Sales Team.
    A company with no Alternate Company matches its own name, as before.
    The Customer's own Sales Head / Sales Representative / Dispatch Person
    fields are not used."""
    if not company:
        return {}

    company = company.strip()
    alternate_company = (frappe.db.get_value("Company", company, "alternate_company") or "").strip()
    for party in (customer, primary_customer):
        if not party:
            continue
        rows = frappe.get_all(
            "Sales Team",
            filters={"parenttype": "Customer", "parent": party},
            fields=["sales_person", "regional_sales_manager", "sales_manager", "company", "company_"],
            order_by="idx asc",
        )
        for row in rows:
            if alternate_company:
                matched = (row.company or "").strip() == alternate_company
            else:
                matched = company in ((row.company or "").strip(), (row.company_ or "").strip())
            if matched:
                return {target: row.get(source) for source, target in SALES_TEAM_FIELD_MAP}
    return {}


def set_sales_persons_from_sales_team(self):
    """Fill the three fields from the Sales Team row. A blank value in the row
    leaves the invoice value as it is."""
    values = get_sales_persons_from_sales_team(self.customer, self.company, self.get("primary_customer"))
    for fieldname, value in values.items():
        if value:
            self.set(fieldname, value)


CONTACT_FIELDS = ("contact_person", "contact_display", "contact_mobile", "contact_email",
                  "contact_phone", "contact_designation", "contact_department")


@frappe.whitelist()
def get_party_details(party=None, account=None, party_type="Customer", company=None, posting_date=None,
        bill_date=None, price_list=None, currency=None, doctype=None, ignore_permissions=False,
        fetch_payment_terms_template=True, party_address=None, company_address=None,
        shipping_address=None, dispatch_address=None, pos_profile=None):
    """Override of erpnext.accounts.party.get_party_details: on a Sales Invoice, selecting the
    customer no longer sets the customer's default contact. The user picks one if needed."""
    from erpnext.accounts.party import get_party_details as erpnext_get_party_details

    details = erpnext_get_party_details(party=party, account=account, party_type=party_type,
        company=company, posting_date=posting_date, bill_date=bill_date, price_list=price_list,
        currency=currency, doctype=doctype, ignore_permissions=ignore_permissions,
        fetch_payment_terms_template=fetch_payment_terms_template, party_address=party_address,
        company_address=company_address, shipping_address=shipping_address,
        dispatch_address=dispatch_address, pos_profile=pos_profile)
    if doctype == "Sales Invoice" and details:
        for field in CONTACT_FIELDS:
            if field in details:
                details[field] = None
    return details


def keep_contact_person_empty(self):
    """ERPNext refills an empty Contact Person from the customer on every save; undo that."""
    if self.flags.get("contact_person_left_empty"):
        for field in CONTACT_FIELDS:
            if self.meta.has_field(field):
                self.set(field, None)


def before_validate(self, method):
    self.flags.contact_person_left_empty = not self.contact_person
    self.sales_team = []
    set_sales_persons_from_sales_team(self)
    # customer_credit_points_fetch(self)
    self.flags.ignore_permissions = True
    if self.amended_from and self.authority == "Authorized":
        for item in self.items:
            if item.delivery_docname:
                item.delivery_docname = None
                item.delivery_childname = None
    if self.is_opening == "No":	
        self.dont_replicate = 1
    else:
        self.dont_replicate = 0
    if self.si_ref:
        invoice_company, invoice_net_total, total_qty = frappe.db.get_value("Sales Invoice",self.si_ref,["company","net_total","total_qty"])

        for item in self.items:
            item.discounted_amount = invoice_net_total * item.net_amount / self.net_total
            item.discounted_net_amount = item.discounted_amount

            # if not item.rate and item.delivery_childname:
            # 	item.rate = frappe.db.get_value("Delivery Note Item", item.delivery_childname, 'discounted_rate')
        if self.authority == "Unauthorized":
            self.total_si_qty = flt(total_qty)

    if self.authority == "Unauthorized":
        for item in self.items:
            item.full_rate = 0
            item.full_qty = 0
        
    if self.authority == "Authorized":
        for item in self.items:
            if not item.delivery_docname:
                if not item.full_rate:
                    item.full_rate = item.rate

                if not item.full_qty:
                    item.full_qty = item.qty
    
    if not self.primary_customer:
        self.primary_customer = self.customer
    
    if self.is_return:
        for item in self.items:
            item.full_qty = item.qty

    # if company is authorized then update_stock should be 1
    if self.authority == "Authorized" and not (self.items[0].delivery_note or self.items[0].delivery_docname):
        self.update_stock = 1

    # a credit note with only non-stock items (e.g. VQD Quality Discount) moves no stock
    unset_update_stock_for_non_stock_returns(self)

    # update_sales_team(self)

    if not self.name:
        return

    # Split invoice name by dash
    # SI252605-2254-10 → ['SI252605', '2254', '10']
    parts = self.name.split("-")

    # Safety check
    if len(parts) < 2:
        return

    base_series = parts[1]

    # Must be numeric
    if not base_series.isdigit():
        return

    # DO NOT change base series on cancel/amend
    if cint(self.series_value) != cint(base_series):
        self.series_value = base_series

        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "series_value",
            base_series,
            update_modified=False
        )
    # update_tax_paid_check_in_taxes(self) #comment when confirmed,commented to solve error in opening invoice

def before_naming(self, method):
    if self.is_opening == "Yes":
        if not self.get('name'):
            self.naming_series = 'O' + self.naming_series

def on_submit(self, test):
    company_authorization(self)
    contract_status_validation(self)
    validate_credit_note_amount(self)
    contract_status_validate(self)
    credit_limit_exceeded_validation(self)
    # check_verify_mobile_no(self)  # Verify Mobile No is no longer mandatory on submit
    # match = re.search(r"-(\d{4})(?:-\d+)?$", self.name)
    # if match:
    #     series_num = match.group(1)

    #     # Update if empty / 0 / 1 / mismatch
    #     if cint(self.series_value) in [0, 1] or str(self.series_value) != series_num:
    #         self.series_value = series_num
    #         frappe.db.set_value("Sales Invoice", self.name, "series_value", str(self.series_value))
    if not self.name:
        return

    # Split invoice name by dash
    # SI252605-2254-10 → ['SI252605', '2254', '10']
    parts = self.name.split("-")

    # Safety check
    if len(parts) < 2:
        return

    base_series = parts[1]

    # Must be numeric
    if not base_series.isdigit():
        return

    # DO NOT change base series on cancel/amend
    if cint(self.series_value) != cint(base_series):
        self.series_value = base_series

        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "series_value",
            base_series,
            update_modified=False
        )
    # import re
    # from frappe.utils import cint
   
    # if cint(self.series_value) in [0, 1]:
    #     if "-" in self.name:
    #         parts = self.name.split("-")
            
    #         if len(parts) >= 3 and parts[-2].isdigit():
    #             self.series_value = parts[-2]
    #         else:
    #             self.series_value = parts[-1]
    #     else:
    #         match = re.search(r"(\d+)$", self.name)
    #         if match:
    #             self.series_value = match.group(1)

       
    #     frappe.db.set_value("Sales Invoice", self.name, "series_value", str(self.series_value))

    # cond=""
    # ig_dict = {}
    # for i in self.items:
    # 	rate = i.sqf_rate if i.sqf_rate else i.rate
    # 	if ((i.item_group, rate) not in ig_dict.keys()) :
    # 		ig_dict.update({(i.item_group, rate) : {'qty' : i.qty, 'sqf_rate': i.sqf_rate}})
    # 	else:
    # 		ig_dict.update({(i.item_group, rate) : {'qty' : ig_dict[(i.item_group, rate)]['qty'] + i.qty, 'sqf_rate': i.sqf_rate}})
    # for row in ig_dict:
    # 	sqf_calculation = frappe.db.get_value("Item Group", row[0], "sqf_calculation")
    # 	# cond+=f"<p>item Name:{i.item_name}</p><p>{i.qty} * {i.rate} = {i.amount}<p>"
    # 	cond+=f"<p>{row[0]}</p>"
    # 	if ig_dict[row]['sqf_rate'] == 0:
    # 		cond+=f"<p>{ig_dict[row]['qty']} * {row[1]} = {ig_dict[row]['qty'] * row[1]}</p>"
    # 	else:
    # 		if sqf_calculation:
    # 			cond+=f" <p>{ ig_dict[row]['qty'] } * { (row[1]) } *{sqf_calculation} = { ig_dict[row]['qty'] * row[1] * sqf_calculation}</p>"
    # 		else:
    # 			 cond+=f"<p>{ ig_dict[row]['qty'] } * { (row[1]) } ={ ig_dict[row]['qty'] * row[1]}</p>"
    # if self.authority == "Unauthorized":
    # 	remarks=f"""<p>Customer: {self.billing_customer if self.billing_customer else self.customer}</p>
    # 	<p>{cond}</p>
    # 	<p>Taxes & Charges: {self.total_taxes_and_charges}</p>
    # 	<p>Bill : {self.discounted_rounded_total}</p>
    # 	<p>Other: {self.real_difference_amount}</p>
    # 	<p> Total Quantity: {self.total_qty}</p>
    # 	"""
    # 	self.db_set("remarks", remarks)

    
    if self.authority == "Unauthorized":
        if self.real_difference_amount > 0:
            self.db_set("pay_amount_left", self.real_difference_amount)
        elif self.real_difference_amount < 0:
            self.db_set("pay_amount_left", 0)

    create_main_sales_invoice(self)
    if self.si_ref:
        si_ref = frappe.db.get_value("Sales Invoice",self.si_ref,"si_ref")
        if not si_ref:
            frappe.db.set_value("Sales Invoice",self.si_ref,"si_ref",self.name)
        elif si_ref != self.name:
            frappe.throw("Sales Invoice already generated for: {}".format(frappe.bold(self.si_ref)))
    if self.customer_group == "All Customer Groups":
        frappe.throw("Please Select Valid Customer Group")
    if self.selling_price_list == "Discounted Price List" and not self.old_customers:
        frappe.throw(_("Please select Old Customer for this party, or select different price list"))



# def validate_credit_note_amount(self):
#     if self.is_return and self.return_against:
#         # Get outstanding amount of original Sales Invoice
#         outstanding_amount = frappe.db.get_value(
#             "Sales Invoice", self.return_against, "outstanding_amount"
#         ) or 0
#         # frappe.throw(str(outstanding_amount))
#         # Current CN amount (negative → use absolute)
#         cn_amount = abs(self.grand_total)


#         # Sum of already submitted CNs against same invoice
#         total_existing_cns = frappe.db.sql(
#             """
#             SELECT COALESCE(SUM(ABS(grand_total)), 0)
#             FROM `tabSales Invoice`
#             WHERE is_return = 1
#               AND docstatus = 1
#               AND return_against = %s
#               AND name != %s
#             """,
#             (self.return_against, self.name),
#         )[0][0] or 0

#         total_cn_with_current = total_existing_cns + cn_amount

#         if total_cn_with_current >= outstanding_amount:
#             frappe.throw(
#                 f"Total Credit Notes ({total_cn_with_current}) cannot be greater than "
#                 f"the outstanding amount ({outstanding_amount}) of the original Sales Invoice {self.return_against}. "
#                 f"Existing CNs = {total_existing_cns}, Current CN = {cn_amount}."
#             )

# def validate_credit_note_amount(self):
#     if self.is_return and self.return_against:
#         # Original Sales Invoice amounts
#         original_grand_total = frappe.db.get_value(
#             "Sales Invoice", self.return_against, "grand_total"
#         ) or 0

#         outstanding_amount = frappe.db.get_value(
#             "Sales Invoice", self.return_against, "outstanding_amount"
#         ) or 0

#         cn_amount = abs(self.grand_total)

#         # Sum of already submitted CNs against same invoice
#         total_existing_cns = frappe.db.sql(
#             """
#             SELECT COALESCE(SUM(ABS(grand_total)), 0)
#             FROM `tabSales Invoice`
#             WHERE is_return = 1
#               AND docstatus = 1
#               AND return_against = %s
#               AND name != %s
#             """,
#             (self.return_against, self.name),
#         )[0][0] or 0

#         total_cn_with_current = total_existing_cns + cn_amount

#         # Allow full CN if it matches original invoice total
#         if total_cn_with_current > outstanding_amount and cn_amount != original_grand_total:
#             frappe.throw(
#                 f"Total Credit Notes ({total_cn_with_current}) cannot be greater than "
#                 f"the outstanding amount ({outstanding_amount}) of the original Sales Invoice {self.return_against}. "
#                 f"Existing CNs = {total_existing_cns}, Current CN = {cn_amount}."
#             )

def credit_limit_exceeded_validation(self):
    """Validate if the customer's credit limit has been exceeded."""
    if self.company == "Millennium Inframarket TBS Pvt Ltd":
        customer_credit_limit = frappe.db.get_value("Customer", self.customer, "credit_limit_exceeded")

        if not self.bypass_credit_limit_exceeded:
            if customer_credit_limit:
                frappe.throw(f"Credit limit for customer <b>{self.customer}</b> has been exceeded.")


def validate_credit_note_amount(self):
    if self.is_return and self.return_against:
        # Original Sales Invoice amounts
        original_grand_total = frappe.db.get_value(
            "Sales Invoice", self.return_against, "grand_total"
        ) or 0

        outstanding_amount = frappe.db.get_value(
            "Sales Invoice", self.return_against, "outstanding_amount"
        ) or 0

        cn_amount = abs(self.grand_total)

        # Sum of already submitted CNs against same invoice
        total_existing_cns = frappe.db.sql(
            """
            SELECT COALESCE(SUM(ABS(grand_total)), 0)
            FROM `tabSales Invoice`
            WHERE is_return = 1
              AND docstatus = 1
              AND return_against = %s
              AND name != %s
            """,
            (self.return_against, self.name),
        )[0][0] or 0

        total_cn_with_current = total_existing_cns + cn_amount

        # Throw if total CN exceeds original invoice
        if total_cn_with_current > original_grand_total:
            frappe.throw(
                f"Total Credit Notes ({total_cn_with_current}) cannot be greater than "
                f"the original Sales Invoice total ({original_grand_total}) "
                f"of {self.return_against}. Existing CNs = {total_existing_cns}, Current CN = {cn_amount}."
            )

            
def customer_credit_points_fetch(self):
    discount = 0
    advance_discount = 0
    total_credit_points = 0

    if not frappe.db.exists("DocType", "Customer Credit Points Setting"):
        return
    settings = frappe.get_single("Customer Credit Points Setting")

    if self.apply_for_customer_credit_point == 1 or self.apply_for_advance_payment_discount == 1:
        # Get total available (submitted) credit points
        result = frappe.db.sql("""
            SELECT SUM(total_credit_points) AS total_points
            FROM `tabCustomer Credit Points`
            WHERE customer_name = %s AND docstatus = 1
        """, (self.customer,), as_dict=True)

        total_credit_points = result[0].total_points or 0

    # --- Apply Customer Credit Points ---
    if self.apply_for_customer_credit_point == 1:
        # Calculate eligible discount as a % of invoice total
        eligible_discount = (self.total * settings.net_total_percent_of_sales_invoice) / 100

        # Apply min of calculated discount or available credit points
        discount = min(eligible_discount, total_credit_points)

        self.apply_for_customer_credit_point_amount = discount
    else:
        self.apply_for_customer_credit_point_amount = 0

    # --- Apply Advance Payment Discount ---
    if self.apply_for_advance_payment_discount == 1:
        advance_discount = (self.total * settings.advance_payment_discount_in_sales_invoice) / 100
        self.apply_for_advance_payment_discount_amount = advance_discount
    else:
        self.apply_for_advance_payment_discount_amount = 0

    # --- Total Discount ---
    self.discount_amount = discount + advance_discount


# def customer_credit_points_fetch(self):
#     discount = 0
#     advance_discount = 0
#     total_credit_points = 0
#     settings = frappe.get_single("Customer Credit Points Setting")

#     if self.apply_for_customer_credit_point == 1 or self.apply_for_advance_payment_discount == 1:
#         results = frappe.db.sql("""
#             SELECT SUM(ccp.total_credit_points) AS total_points
#             FROM `tabCustomer Credit Points` ccp
#             WHERE ccp.customer_name = %s
            
#         """, (self.customer,), as_dict=True)
#         total_credit_points = results[0].total_points or 0

#     if self.apply_for_customer_credit_point == 1:
#         # Calculate of total (or whatever is defined in settings)
#         eligible_discount = (self.total * settings.net_total_percent_of_sales_invoice) / 100

#         # Apply minimum of eligible discount or available credit points
#         discount = min(eligible_discount, total_credit_points)

#         self.apply_for_customer_credit_point_amount = discount

#     if self.apply_for_advance_payment_discount == 1:
#         advance_discount = (self.total * settings.advance_payment_discount_in_sales_invoice) / 100
#         self.apply_for_advance_payment_discount_amount = advance_discount

#     self.discount_amount = discount + advance_discount

#     # frappe.msgprint(f"Set Discount Amount to: {self.discount_amount}")


# def redeem_customer_credit_points(self):
#     settings = frappe.get_single("Customer Credit Points Setting")
#     ccp_doc = frappe.new_doc("Customer Credit Points")
#     ccp_doc.credit_points_type = "Redeem Customer Credit Point"
#     ccp_doc.customer_name = self.customer
#     ccp_doc.date = self.posting_date
#     ccp_doc.voucher_type = "Sales Invoice"
#     ccp_doc.voucher_no = self.name
#     ccp_doc.paid_amount = self.total or 0
#     ccp_doc.sales_head = self.sales_head
#     ccp_doc.sales_representative = self.dispatch_person
#     ccp_doc.place_of_supply = self.place_of_supply
#     ccp_doc.territory = self.territory

#     if self.apply_for_customer_credit_point == 1:
#         if not self.discount_amount:
#             frappe.throw("Discount amount is missing. Cannot redeem credit points.")
        
#         discount_amount = flt(self.discount_amount)
#         if discount_amount <= 0:
#             frappe.throw("Discount amount must be greater than zero.")

#         ccp_doc.append("payment_entry_items", {
#             "sales_invoice": self.name,
#             "credit_points": -1 * discount_amount
#         })

#     elif self.credit_note_redeem_points == 1:
#         if not self.get("items"):
#             frappe.throw("No turnover items found for credit point redemption.")

#         for item in self.items:
#             # category = item.get("item_category") or ""  # fallback if missing
#             ccp_doc.append("turnover_items", {
#                 "item_code": item.item_code,
#                 # "item_category": category,
#                 # "net_rate": item.rate,
#                 # "qty": item.qty,
#                 # "amount": item.amount,
#                 # "discount": item.get("discount", 0),
#                 "credit_points": flt(item.amount)
#             })
#         if settings.submit_payment_credit_entries == 1:
#             ccp_doc.submit()
#         else:
#             ccp_doc.save(ignore_permissions=True)

# def redeem_customer_credit_points(self):
#     settings = frappe.get_single("Customer Credit Points Setting")
#     ccp_doc = frappe.new_doc("Customer Credit Points")
#     ccp_doc.credit_points_type = "Redeem Customer Credit Point"
#     ccp_doc.customer_name = self.customer
#     ccp_doc.date = self.posting_date
#     ccp_doc.voucher_type = "Sales Invoice"
#     ccp_doc.voucher_no = self.name
#     ccp_doc.paid_amount = self.total or 0
#     ccp_doc.sales_head = self.sales_head
#     ccp_doc.sales_representative = self.dispatch_person
#     ccp_doc.place_of_supply = self.place_of_supply
#     ccp_doc.territory = self.territory

#     if self.apply_for_customer_credit_point == 1:
#         if not self.discount_amount:
#             frappe.throw("Discount amount is missing. Cannot redeem credit points.")
        
#         discount_amount = flt(self.discount_amount)
#         if discount_amount <= 0:
#             frappe.throw("Discount amount must be greater than zero.")

#         ccp_doc.append("payment_entry_items", {
#             "sales_invoice": self.name,
#             "credit_points": -1 * discount_amount
#         })

#     elif self.credit_note_redeem_points == 1:
#         if not self.get("items"):
#             frappe.throw("No turnover items found for credit point redemption.")

#         for item in self.items:
#             ccp_doc.append("turnover_items", {
#                 "item_code": item.item_code,
#                 "credit_points": flt(item.amount)
#             })


#     # Final step: Save or submit only if data added
#     if ccp_doc.payment_entry_items or ccp_doc.turnover_items:
#         if settings.submit_payment_credit_entries == 1:
#             ccp_doc.submit()
#         else:
#             ccp_doc.save(ignore_permissions=True)

# def redeem_customer_credit_points(self):
#     settings = frappe.get_single("Customer Credit Points Setting")

#     # Exit if none of the checkboxes are selected
#     if not (
#         self.apply_for_customer_credit_point
#         or self.apply_for_advance_payment_discount
#         or self.credit_note_redeem_points
#     ):
#         return

#     # Create the main Customer Credit Points document
#     ccp_doc = frappe.new_doc("Customer Credit Points")
#     ccp_doc.credit_points_type = "Redeem Customer Credit Point"
#     ccp_doc.customer_name = self.customer
#     ccp_doc.date = self.posting_date
#     ccp_doc.voucher_type = "Sales Invoice"
#     ccp_doc.voucher_no = self.name
#     ccp_doc.paid_amount = self.total or 0
#     ccp_doc.sales_head = self.sales_head
#     ccp_doc.sales_representative = self.dispatch_person
#     ccp_doc.place_of_supply = self.place_of_supply
#     ccp_doc.territory = self.territory

#     # 1️⃣ Add redeem_customer_credit_point_item if applicable
#     if self.apply_for_customer_credit_point == 1:
#         if settings.redeem_customer_credit_point_item:
#             ccp_doc.append("turnover_items", {
#                 "item_code": settings.redeem_customer_credit_point_item,
#                 "credit_points": -1 * flt(self.apply_for_customer_credit_point_amount)
#             })

#     # 2️⃣ Add advance_payment_discount_item if applicable
#     if self.apply_for_advance_payment_discount == 1:
#         if settings.advance_payment_discount_item:
#             ccp_doc.append("turnover_items", {
#                 "item_code": settings.advance_payment_discount_item,
#                 "credit_points": -1 * flt(self.apply_for_advance_payment_discount_amount)
#             })

#     # 3️⃣ Add items from Sales Invoice if credit_note_redeem_points is checked
#     if self.credit_note_redeem_points == 1:
#         for item in self.items:
#             ccp_doc.append("turnover_items", {
#                 "item_code": item.item_code,
#                 "credit_points": -1 * flt(self.total)
#             })

#     # Submit or save the document only if at least one item was added
#     if ccp_doc.turnover_items:
#         if settings.submit_redeem_credit_points_entries == 1:
#             ccp_doc.submit()
#         else:
#             ccp_doc.save(ignore_permissions=True)

def redeem_customer_credit_points(self):
    settings = frappe.get_single("Customer Credit Points Setting")

    # Exit if none of the checkboxes are selected
    if not (
        self.promotional_scheme_applicable or
        self.apply_for_customer_credit_point
        or self.apply_for_advance_payment_discount
        or self.credit_note_redeem_points
    ):
        return

    # Create the main Customer Credit Points document
    ccp_doc = frappe.new_doc("Customer Credit Points")
    ccp_doc.credit_points_type = "Redeem Customer Credit Point"
    ccp_doc.customer_name = self.customer
    ccp_doc.date = self.posting_date
    ccp_doc.posting_date = self.posting_date
    ccp_doc.voucher_type = "Sales Invoice"
    ccp_doc.voucher_no = self.name
    ccp_doc.paid_amount = self.total or 0
    ccp_doc.sales_head = self.sales_head
    ccp_doc.sales_representative = self.dispatch_person
    ccp_doc.place_of_supply = self.place_of_supply
    ccp_doc.territory = self.territory

    # 1️⃣ Add redeem_customer_credit_point_item if applicable
    if self.apply_for_customer_credit_point == 1:
        if settings.redeem_customer_credit_point_item:
            ccp_doc.append("turnover_items", {
                "item_code": settings.redeem_customer_credit_point_item,
                "credit_points": -1 * flt(self.apply_for_customer_credit_point_amount)
            })

    # 2️⃣ Add advance_payment_discount_item if applicable
    if self.apply_for_advance_payment_discount == 1:
        if settings.advance_payment_discount_item:
            ccp_doc.append("turnover_items", {
                "item_code": settings.advance_payment_discount_item,
                "credit_points": -1 * flt(self.apply_for_advance_payment_discount_amount)
            })

    # 3️⃣ Add items from Sales Invoice if credit_note_redeem_points is checked
    if self.credit_note_redeem_points == 1:
        for item in self.items:
            ccp_doc.append("turnover_items", {
                "item_code": item.item_code,
                "credit_points": -1 * flt(self.total)
            })

    # Submit or save the document only if at least one item was added
    if ccp_doc.turnover_items:
        if settings.submit_redeem_credit_points_entries == 1:
            ccp_doc.submit()
        else:
            ccp_doc.save(ignore_permissions=True)


def before_update_after_submit(self, method):
    """On Update after Submit Custom Function for Sales Invoice"""
    update_linked_invoice(self)

def on_cancel(self, test):
    """On Cancel Custom Function for Sales Invoice"""
    # delink_purchase_invoice(self)
    cancel_main_sales_invoice(self)
    update_invoice_status_on_cancel(self)
    remove_delivery_note_ref(self)
    remove_contract_no_ref(self)


    
def remove_delivery_note_ref(self):
    if self.delivery_note:
        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "delivery_note",
            "",
            update_modified=True
        )
    # NewV16: commit removed - disabled inside submit/cancel doc_events; writes persist via the enclosing transaction
    
def update_invoice_status_on_cancel(self):
    # Get all sales invoices
    sales_invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "name": ["!=", self.name],
            "primary_customer": self.primary_customer,
            "company": self.company,
            "docstatus":1
        },
        order_by="creation desc",
        limit=1,
        pluck="name"
    )

    # Update invoice status
    for invoice_name in sales_invoices:
        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            "invoice_status",
            "Unpaid",
            update_modified=True
        )

    # Single commit at the end
    # NewV16: commit removed - disabled inside submit/cancel doc_events; writes persist via the enclosing transaction

def on_trash(self, test):
    delete_sales_invoice(self)

def update_sales_team(self):
    if (self.customer and not self.primary_customer):
        self.sales_team = []
        alternate_company = frappe.db.get_value("Company",self.company,"alternate_company")
        
        customer_sales_team = frappe.db.get_all("Sales Team",{"parent":self.customer},['*'])

        for row in customer_sales_team:
            if row.company in [self.company, alternate_company] and row.sales_person:
                self.append("sales_team",{
                    "sales_person": row.sales_person,
                    "contact_no": row.contact_no,
                    "allocated_percentage": row.allocated_percentage,
                    "allocated_amount": row.allocated_amount,
                    "commission_rate": row.commission_rate,
                    "incentives": row.incentives,
                    "company": row.company,
                    "regional_sales_manager": self.regional_sales_manager,
                    "sales_manager": row.sales_manager
                })


    elif (self.customer and self.primary_customer):
        self.sales_team = []
        alternate_company = frappe.db.get_value("Company",self.company,"alternate_company")
        
        customer_sales_team = frappe.db.get_all("Sales Team",{"parent":self.primary_customer},['*'])

        for row in customer_sales_team:
            if row.company in [self.company, alternate_company] and row.sales_person:
                self.append("sales_team",{
                    "sales_person": row.sales_person,
                    "contact_no": row.contact_no,
                    "allocated_percentage": row.allocated_percentage,
                    "allocated_amount": row.allocated_amount,
                    "commission_rate": row.commission_rate,
                    "incentives": row.incentives,
                    "company": row.company,
                    "regional_sales_manager": self.regional_sales_manager,
                    "sales_manager": row.sales_manager
                })

def update_tax_paid_check_in_taxes(self):
    tax_dict = {}
    get_tax_template_details = get_tax_template(self.tax_category, self.company, self.tax_paid, self.is_opening)
    if get_tax_template_details:
        if self.taxes_and_charges != get_tax_template_details:
            self.taxes_and_charges = get_tax_template_details
        data = frappe.get_all("Sales Taxes and Charges",{"parent":get_tax_template_details},["charge_type","account_head","included_in_print_rate","tax_exclusive"])
        if data:
            for row in data:
                tax_dict[(row.charge_type, row.account_head)] = row
    if tax_dict:
        for tax in self.taxes:
            tax_template_data = tax_dict.get((tax.charge_type, tax.account_head))
            if tax_template_data:
                tax.included_in_print_rate = tax_template_data.included_in_print_rate
                tax.tax_exclusive = tax_template_data.tax_exclusive
            else:
                tax.tax_exclusive = self.tax_paid
                
def change_delivery_authority(name):
    dn_status = frappe.get_value("Delivery Note", name, "status")
    if dn_status == 'Completed':
        frappe.db.set_value("Delivery Note",name, "authority", "Unauthorized")
    else:
        frappe.db.set_value("Delivery Note",name, "authority", "Authorized")
    
# Create New Invouice on Submit
def create_main_sales_invoice(self):
    
    # Getting authority of company
    authority = frappe.db.get_value("Company", self.company, "authority")
    

    def get_sales_invoice_entry(source_name, target_doc=None, ignore_permissions= True):
        def set_target_values(source, target):
            target_company = frappe.db.get_value("Company", source.company, "alternate_company")
            target.company = target_company
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")
            target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)
            target.si_ref = self.name
            target.authority = "Unauthorized"
            
            if source.is_return:
                target.is_return = source.is_return
                target.return_against = frappe.db.get_value("Sales Invoice", source.return_against, 'si_ref')

            if source.customer and source.primary_customer and source.is_opening == "Yes":
                target.customer = source.primary_customer
            else:
                target.customer = source.customer

            if source.debit_to:
                target.debit_to = source.debit_to.replace(source_company_abbr, target_company_abbr)
            if source.taxes_and_charges:
                taxes_and_charges = source.taxes_and_charges.replace(source_company_abbr, target_company_abbr)
                if frappe.db.exists("Sales Taxes and Charges Template", taxes_and_charges):
                    target.taxes_and_charges = taxes_and_charges
                else:
                    target.taxes_and_charges = ''

            if source.taxes:
                for index, i in enumerate(source.taxes):
                    target.taxes[index].charge_type = source.taxes[index].charge_type
                    target.taxes[index].included_in_print_rate = source.taxes[index].included_in_print_rate
                    if source.taxes[index].cost_center:
                        target.taxes[index].cost_center = source.taxes[index].cost_center.replace(source_company_abbr, target_company_abbr)
                    if source.taxes[index].account_head:
                        target.taxes[index].account_head = source.taxes[index].account_head.replace(source_company_abbr, target_company_abbr)
            if self.amended_from:
                name = frappe.db.get_value("Sales Invoice", {"si_ref": source.amended_from}, "name")
                target.amended_from = name

            target.set_missing_values()

        def account_details(source_doc, target_doc, source_parent):
            target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")

            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
            doc = frappe.get_doc("Company", target_company)

            target_doc.real_qty = source_doc.qty

            if source_doc.income_account:
                target_doc.income_account = source_doc.income_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.expense_account:
                target_doc.expense_account = source_doc.expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.cost_center:
                target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)

        fields = {
            "Sales Invoice": {
                "doctype": "Sales Invoice",
                "field_map": {
                    "si_ref": "name",
                    "is_opening": "is_opening",
                    "currency" : "currency"
                },
                "field_no_map":{
                    "authority",
                    "update_stock",
                    "customer"
                }
            },
            "Sales Invoice Item": {
                "doctype": "Sales Invoice Item",
                "field_map": {
                    "item_design": "item_code",
                    "item_code": "item_design",
                    "full_rate": "rate",
                    "full_qty": "qty",
                    "rate": "discounted_rate",
                    "qty": "real_qty",
                    "delivery_docname": "delivery_note",
                    "delivery_childname": "dn_detail",
                    "so_childname": "so_detail",
                    "so_docname": "sales_order",
                    "real_batch_no": "batch_no",
                    "is_opening": "is_opening"
                },
                "field_no_map": {
                    "full_rate",
                    "full_qty",
                    "series",
                    "real_batch_no"
                },
                "postprocess": account_details,
            }
        }

        doclist = get_mapped_doc(
            "Sales Invoice",
            source_name,
            fields,
            target_doc,
            set_target_values,
            ignore_permissions=ignore_permissions
        )

        return doclist
        
    def make_si_from_dn(source_name, target_doc=None):
        doc = frappe.get_doc('Delivery Note', source_name)

        to_make_invoice_qty_map = {}
        returned_qty_map = get_returned_qty_map(source_name)
        invoiced_qty_map = get_invoiced_qty_map(source_name)

        def set_missing_values(source, target):
            source_company_abbr = frappe.db.get_value("Company", self.company, "abbr")
            target_company_abbr = frappe.db.get_value("Company", source.company, "abbr")
            target.ignore_pricing_rule = 1
            target.run_method("set_missing_values")
            target.run_method("set_po_nos")
            target.cost_center = self.cost_center.replace(source_company_abbr, target_company_abbr)
            if len(target.get("items")) == 0:
                frappe.throw(_("All these items have already been invoiced"))

            target.run_method("calculate_taxes_and_totals")

            # set company address
            if source.company_address:
                target.update({'company_address': source.company_address})
            else:
                # set company address
                target.update(get_company_address(target.company))

            if target.company_address:
                target.update(get_fetch_values("Sales Invoice", 'company_address', target.company_address))

        def update_item(source_doc, target_doc, source_parent):
            target_company_income_account = frappe.db.get_value("Company", source_parent.company, "default_income_account")
            if target_company_income_account:
                target_doc.income_account = target_company_income_account

            target_doc.qty = to_make_invoice_qty_map[source_doc.name]
            
            if source_doc.serial_no and source_parent.per_billed > 0 and not source_parent.is_return:
                target_doc.serial_no = get_delivery_note_serial_no(source_doc.item_code,
                    target_doc.qty, source_parent.name)

        def get_pending_qty(item_row):
            pending_qty = item_row.qty - invoiced_qty_map.get(item_row.name, 0)

            returned_qty = 0
            if returned_qty_map.get(item_row.item_code, 0) > 0:
                returned_qty = flt(returned_qty_map.get(item_row.item_code, 0))
                returned_qty_map[item_row.item_code] -= pending_qty

            if returned_qty:
                if returned_qty >= pending_qty:
                    pending_qty = 0
                    returned_qty -= pending_qty
                else:
                    pending_qty -= returned_qty
                    returned_qty = 0

            to_make_invoice_qty_map[item_row.name] = pending_qty

            return pending_qty

        doc = get_mapped_doc("Delivery Note", source_name, {
            "Delivery Note": {
                "doctype": "Sales Invoice",
                "field_map": {
                    "is_return": "is_return"
                },
                "validation": {
                    "docstatus": ["=", 1]
                }
            },
            "Delivery Note Item": {
                "doctype": "Sales Invoice Item",
                "field_map": {
                    "name": "dn_detail",
                    "parent": "delivery_note",
                    "so_detail": "so_detail",
                    "against_sales_order": "sales_order",
                    "serial_no": "serial_no",
                    "cost_center": "cost_center",
                },
                "postprocess": update_item,
                "filter": lambda d: get_pending_qty(d) <= 0 if not doc.get("is_return") else get_pending_qty(d) > 0
            },
            "Sales Taxes and Charges": {
                "doctype": "Sales Taxes and Charges",
                "add_if_empty": True
            },
            "Sales Team": {
                "doctype": "Sales Team",
                "field_map": {
                    "incentives": "incentives"
                },
                "add_if_empty": True
            }
        }, target_doc, set_missing_values)

        return doc

    # If company is authorized then only cancel another invoice
    if self.items[0].delivery_docname:
        delivery_doc = frappe.get_doc("Delivery Note", self.items[0].delivery_docname)
        
    if authority == "Authorized" and not self.dont_replicate:
        if self.items[0].delivery_docname:
            if delivery_doc.discounted_grand_total == self.grand_total:
                si = make_si_from_dn(delivery_doc.name)
            else:
                si = get_sales_invoice_entry(self.name)
        else:
            si = get_sales_invoice_entry(self.name)
        si.naming_series = 'A' + str(self.company_series) + self.naming_series
        si.series_value = self.series_value
        si.flags.ignore_permissions = True
        si.si_ref = self.name
        si.set_posting_time = self.set_posting_time
        si.posting_date = self.posting_date
        si.posting_time = self.posting_time
        if self.amended_from:
            si.amended_from = frappe.db.get_value("Sales Invoice", {"si_ref": self.amended_from}, "name")
        si.flags.ignore_mandatory=True
        si.save(ignore_permissions = True)
        for tax in si.taxes:
            if tax.tax_exclusive and tax.charge_type != "Actual":
                tax.included_in_print_rate = 1
        si.save(ignore_permissions = True)
        si.pay_amount_left = si.rounded_total - self.rounded_total
        if si.pay_amount_left < 0:
            si.pay_amount_left = 0.0
        si.save(ignore_permissions = True)
        self.db_set('si_ref', si.name)
        si.submit()
    
    if authority == "Unauthorized" and not self.si_ref:
        self.db_set('pay_amount_left', self.rounded_total)

def validate(self, method):
    keep_contact_person_empty(self)
    self.sales_team = []
    calculate_rate(self)
    self.calculate_taxes_and_totals()
    update_discounted_net_total(self)
    calculate_gst_taxable_value(self)
    validate_credit_note_amount(self)
    calculate_area(self)
    calculate_sqm_area(self)
    contract_status_validate(self)
    if not self.tax_category and self.is_opening == "No":
        frappe.throw("Please Select Tax Category")
    # redeem_customer_credit_points(self)
    # customer_credit_points_fetch(self)
    # check_customer_credit_limit(customer=self.customer, company=self.company, draft_value=self.outstanding_amount)

    contract_no = frappe.get_value("Customer",self.customer,"contract_no")
    self.contract_no = contract_no
    # sales_person = frappe.get_value("Sales Person", self.regional_sales_manager, "employee")
    # if self.company == "Millennium Inframarket TBS Pvt Ltd":
    #     if not sales_person:
    #         frappe.msgprint("Please select an Employee in the Sales Person for the Regional Sales Manager: {}".format(self.regional_sales_manager))
    #     mo_no = frappe.get_value("Employee", sales_person, "cell_number")
    #     if not mo_no:
    #         frappe.msgprint("The selected Employee for Sales Person does not have a cell number. Please update the Employee record.")
    #     self.area_sales_manager_mo_no = mo_no
    if self.company == "Millennium Inframarket TBS Pvt Ltd":
        if not self.regional_sales_manager:
            frappe.msgprint("Please select a Regional Sales Manager.")
            return

        # First, check if a Sales Person with this name exists and has an Employee linked
        # Resolve employee ID for regional sales manager
        employee_id_rsm = frappe.get_value("Sales Person", self.regional_sales_manager, "employee")
        if not employee_id_rsm:
            employee_id_rsm = frappe.get_value("Employee", {"employee_name": self.regional_sales_manager}, "name")

        if not employee_id_rsm:
            frappe.msgprint(f"No Employee found for: {self.regional_sales_manager}")
        else:
            mo_no_rsm = frappe.get_value("Employee", employee_id_rsm, "cell_number")
            if not mo_no_rsm:
                frappe.msgprint(f"Employee '{self.regional_sales_manager}' does not have a cell number.")
            else:
                self.area_sales_manager_mo_no = mo_no_rsm

        # Resolve employee ID for sales head
        employee_id_head = frappe.get_value("Sales Person", self.sales_head, "employee")
        if not employee_id_head:
            employee_id_head = frappe.get_value("Employee", {"employee_name": self.sales_head}, "name")

        if not employee_id_head:
            frappe.msgprint(f"No Employee found for: {self.sales_head}")
        else:
            mo_no_head = frappe.get_value("Employee", employee_id_head, "cell_number")
            if not mo_no_head:
                frappe.msgprint(f"Employee '{self.sales_head}' does not have a cell number.")
            else:
                self.sales_head_mo_no = mo_no_head

    # for item in self.items:
    #     item.discount_percentage = (item.basic_disc or 0) + (item.additional_disc or 0)
    # for item in self.items:  # Loop through all rows in the child table
    #     if item.sqf_price_list_rate != 0:
    #         item.discount_amount = (item.sqf_price_list_rate * item.discount_percentage) / 100
    #         item.sqf_rate = item.sqf_price_list_rate - item.discount_amount
        # else:
        #     # If sqf_price_list_rate is 0, ensure sqf_rate and discount_amount are also 0
        #     item.sqf_rate = 0
        #     item.discount_amount = 0

    # validate_payment_terms_template(self) # ISS-07735
    if self._action == "submit":
        validate_dn_tax(self)
    # if self._action == "submit":
    # 	validate_tax_template(self)
    set_remarks(self)
    set_letter_head(self)
#     # contract_status_validation(self)
#     for row in self.items:
#         if not row.item_code:
#             continue

#         # fetch Item tile_quality
#         tile_quality = frappe.db.get_value("Item", row.item_code, "tile_quality")
#         if tile_quality:
#             row.tile_quality = tile_quality

#         # fetch Item Price (sqf_rate) for current selling_price_list
#         if self.selling_price_list:
#             sqf_rate = frappe.db.get_value(
#                 "Item Price",
#                 {
#                     "item_code": row.item_code,
#                     "price_list": self.selling_price_list
#                 },
#                 "sqf_rate"
#             )

#             if sqf_rate:
#                 row.sqf_price_list_rate = sqf_rate
#                 row.sqf_rate = sqf_rate
#         recalculate_sqf_rate_based_on_discount(row)

# def recalculate_sqf_rate_based_on_discount(row):
#     """Recalculate sqf_rate, discount_percentage, and rate for a Sales Invoice Item row."""
#     base_rate = flt(row.sqf_price_list_rate or row.price_list_rate or 0)

#     a = flt(row.basic_disc) or 0
#     b = flt(row.cmd_discount) or 0
#     c = flt(row.additional_disc) or 0
#     dp = flt(row.discount_percentage) or 0

#     # if any component discount exists -> compute sequentially (Excel-style)
#     if a > 0 or b > 0 or c > 0:
#         current = base_rate
#         if a > 0:
#             current *= (1 - a / 100)
#         if b > 0:
#             current *= (1 - b / 100)
#         if c > 0:
#             current *= (1 - c / 100)

#         final_rate = current
#         total_discount_value = base_rate - final_rate
#         effective_dp = (total_discount_value / base_rate * 100) if base_rate > 0 else 0

#         row.discount_percentage = effective_dp
#         row.sqf_rate = final_rate
#     else:
#         # no component discounts -> use discount_percentage directly
#         row.sqf_rate = base_rate * (1 - dp / 100)

#     # 🔹 fetch sqf_calculation factor from Item Group
#     if row.item_group:
#         factor = frappe.db.get_value("Item Group", row.item_group, "sqf_calculation") or 15.5
#         row.rate = flt(row.sqf_rate) * flt(factor)
#         row.sqf_price_list_rate = flt(row.price_list_rate) / flt(factor)

def set_letter_head(self):
    if (self.company):
        self.db_set("letter_head",frappe.get_doc("Company",self.company).default_letter_head)

def get_formatted(value, obj, field_name):
    """
    Helper function to format values in the Jinja template.
    """
    if field_name == 'rate':
        return f"₹ {value:.2f}"
    elif field_name == 'grand_total':
        return f"₹ {value:.2f}"
    elif field_name == 'total_qty':
        return f"{int(value)}"
    elif field_name == 'total_taxes_and_charges':
        return f"₹ {value:.2f}"
    elif field_name == 'real_difference_amount':
        return f"₹ {value:.2f}"
    elif field_name == 'discounted_rounded_total':
        return f"₹ {value:.2f}"
    else:
        return value

def set_remarks(self):
    if self.authority!='Authorized':
        customer = ""
        if self.billing_customer:
            customer = self.billing_customer
        else:
            customer = self.customer

        ig_dict = {}
        total_qty = 0
        for row in self.items:
            rate = row.sqf_rate or row.rate
            if (row.item_group, rate) not in ig_dict:
                ig_dict[(row.item_group, rate)] = {'qty': row.qty, 'sqf_rate': row.sqf_rate or 0}
            else:
                ig_dict[(row.item_group, rate)]['qty'] += row.qty
            total_qty += row.qty

        template = jinja2.Template("""
                Customer: {{ customer }}<br>

                ==================================
                {% for row in ig_dict %}
                {% if loop.index != 1 %}
                -----------------------------------------------<br>
                {% endif %}
                ({{ row[0] }})<br>
                <br>
                {% if ig_dict[row]['sqf_rate'] == 0 %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} = ₹ {{ ig_dict[row]['qty'] * row[1]}}<br>
                {% else %}
                {% if frappe.db.get_value("Item Group", row[0], "sqf_calculation") %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} * {{ "%.2f"|format(frappe.db.get_value("Item Group", row[0], "sqf_calculation")) }} = ₹ {{ ig_dict[row]['qty'] * row[1] * frappe.db.get_value("Item Group", row[0], "sqf_calculation")}}<br>
                {% else %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} = ₹ {{ ig_dict[row]['qty'] * row[1]}}<br>
                {% endif %}
                {% endif %}
                {% endfor %}

                ==================================
                {% if not tax_paid %}
                Taxes & Charges: ₹ {{ "%.2f"|format(total_taxes_and_charges) }}<br>
                ==================================<br>
                {% endif %}

                Total Qty: {{ get_formatted(total_qty, self, 'total_qty') }}<br>
                Bill: {{ get_formatted(discounted_rounded_total, self, 'discounted_rounded_total')}}<br>
                Other: {{ get_formatted(real_difference_amount, self, 'real_difference_amount') }}<br>

                ==================================
                Payment Terms: {{ payment_terms_template }}
                """)

        context = {
            "ig_dict": ig_dict,
            "doc": self,
            "frappe": frappe,
            "get_formatted": get_formatted,
            "customer": customer,
            "total_qty": total_qty,
            "real_difference_amount":self.real_difference_amount,
            "discounted_rounded_total":self.discounted_rounded_total,
            "_hasattr": hasattr,
            "tax_paid":self.tax_paid,
            "total_taxes_and_charges":self.total_taxes_and_charges,
            "payment_terms_template":self.payment_terms_template if self.payment_terms_template else "" ,
        }

        output = template.render(context)

        self.remarks = output

def validate_dn_tax(self):
    if self.items[0].delivery_note:
        diff = round(self.total_taxes_and_charges) - round(frappe.db.get_value("Delivery Note",self.items[0].delivery_note,"total_taxes_and_charges"))
        if diff > 1 or diff < -1:
            frappe.throw("Total Tax Amount doesn't match with tax amount of Delivery Note.")

def validate_payment_terms_template(self):
    if self._action == "submit" and self.is_opening == "No" and self.authority == "Unauthorized" and not self.payment_terms_template:
        frappe.throw("Please Enter Payment Terms")

def update_discounted_net_total(self):
    self.discounted_total = sum(x.discounted_amount for x in self.items)
    self.discounted_net_total = sum(x.discounted_net_amount for x in self.items)
    testing_only_tax = 0
    
    for tax in self.taxes:
        if tax.testing_only:
            testing_only_tax += tax.tax_amount
    
    self.discounted_grand_total = self.discounted_net_total + self.total_taxes_and_charges - testing_only_tax
    self.discounted_rounded_total = round(self.discounted_grand_total)
    self.real_difference_amount = flt(self.rounded_total) - flt(self.discounted_rounded_total)

def update_linked_invoice(self):
    self.flags.ignore_validate_update_after_submit = True
    if self.si_ref:
        si = frappe.get_doc("Sales Invoice",self.si_ref)
        si.db_set('sales_partner',self.sales_partner)
        si.db_set('primary_customer',self.primary_customer)
        if self.sales_team:
            for row in self.sales_team:
                si.append('sales_team',{
                    'sales_person': row.sales_person,
                    'contact_no': row.contact_no,
                    'allocated_percentage': row.allocated_percentage,
                    'allocated_amount': row.allocated_amount,
                    'commission_rate': row.commission_rate,
                    'incentives': row.incentives,
                    'company': row.company,
                    'regional_sales_manager': row.regional_sales_manager,
                    'sales_manager': row.sales_manager
                })

# Cancel Invoice on Cancel
def cancel_main_sales_invoice(self):
    # if self.authority == "Authorized":
    # 	if self.si_ref:
    # 		si = frappe.get_doc("Sales Invoice", {'si_ref':self.name})
    # 	else:
    # 		si = None
        
    # 	if si:
    # 		if si.docstatus == 1:
    # 			si.flags.ignore_permissions = True
    # 			try:
    # 				si.cancel()
    # 				for i in self.items:
    # 					change_delivery_authority(i.delivery_docname)
    # 			except Exception as e:
    # 				frappe.db.rollback()
    # 				frappe.throw(_(str(e)))
    # 	else:
    # 		for i in self.items:
    # 			change_delivery_authority(i.delivery_docname)
                
    # 	dn_ref_list = frappe.db.get_list('Delivery Note',
    # 		filters={
    # 			'si_ref':self.name
    # 		},
    # 		fields=['name'])
    # 	if dn_ref_list:
    # 		for dn in dn_ref_list:
    # 			dn_doc = frappe.get_doc("Delivery Note",dn)
    # 			dn_doc.db_set("si_ref",None)

    # 			if dn_doc.docstatus == 1:
    # 				dn_doc.flags.ignore_permissions = True
    # 				try:
    # 					dn_doc.cancel()
    # 				except Exception as e:
    # 					frappe.db.rollback()
    # 					frappe.throw(_(str(e)))
        

    if self.authority == "Unauthorized":
        if self.si_ref:
            frappe.db.set_value('Sales Invoice',self.si_ref,'si_ref',None)
            self.flags.ignore_permissions = True
            # self.db_set('si_ref',None)

def delete_sales_invoice(self): 
    if self.docstatus == 0 and self.si_ref:
        self.db_set('si_ref', '')
        # for item in self.items:
        # 	if item.delivery_docname:
        # 		item.db_set('delivery_docname',None,update_modified=False)

    if self.si_ref:
        ref_name = self.si_ref
        frappe.db.set_value("Sales Invoice", self.name, 'si_ref', '')    
        frappe.db.set_value("Sales Invoice", ref_name, 'si_ref', '')
        if self.authority == "Authorized":
            frappe.delete_doc("Sales Invoice", ref_name, force = 1, ignore_permissions=True)  


def validate_tax_template(self):
    if self.taxes_and_charges and self.taxes:
        if self.doctype in ["Sales Invoice","Delivery Note","Sales order"]:
            tax_template_doctype = "Sales Taxes and Charges Template"
        else:
            tax_template_doctype = "Purchase Taxes and Charges Template"
        tax_doc = frappe.get_doc(tax_template_doctype,self.taxes_and_charges)
        if self.tax_category != tax_doc.tax_category:
            frappe.throw("Tax Category is different from tax template")
        for row in self.taxes:
            for d in tax_doc.taxes:
                if row.idx == d.idx:
                    if row.charge_type != d.charge_type:
                        frappe.throw("Row {} : Type is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.account_head != d.account_head:
                        frappe.throw("Row {} : Account head is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.included_in_print_rate != d.included_in_print_rate:
                        frappe.throw("Row {} : Tax included in Basic Rate is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.tax_exclusive != d.tax_exclusive:
                        frappe.throw("Row {} : Tax Exclusive discount is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.testing_only != d.testing_only:
                        frappe.throw("Row {} : Testing Only is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))

def calculate_gst_taxable_value(self):
    account_list = []
    gst_setting = frappe.get_single("GST Settings")
    for row in gst_setting.gst_accounts:
        if row.company == self.company:
            account_list.append(row.cgst_account)
            account_list.append(row.sgst_account)
            account_list.append(row.igst_account)
            account_list.append(row.cess_account)
            account_list.append(row.tcs_account)
    for d in self.taxes:
        if d.account_head in account_list:
            self.gst_taxable_value = flt(d.base_total) - flt(d.base_tax_amount)
            break


def tcs_deduction(self):
    pass

def validate_taxes_and_charges(self):
    for row in self.taxes:
        if "gst" in row.account_head.lower() and row.included_in_print_rate != self.tax_paid:
            frappe.throw("Please Correct Sales Taxes and Charges Templete first.")

def calculate_area(self):
    total_area = 0.0
    for row in self.items:
        sqf_calculation = frappe.db.get_value("Item Group", row.item_group, "sqf_calculation")
        row.area = row.qty * sqf_calculation
        total_area += row.area
    self.total_area = total_area
    
    
def unset_update_stock_for_non_stock_returns(self):
    """A credit note with only non-stock items (e.g. VQD Quality Discount) moves no stock,
    so untick Update Stock: ERPNext v16 rejects 0 qty rows on returns that update stock."""
    if not (self.is_return and self.update_stock and self.docstatus == 0 and self.items):
        return
    if not all(row.item_code for row in self.items):
        return
    item_codes = list({row.item_code for row in self.items})
    if not frappe.get_all("Item", filters={"name": ["in", item_codes], "is_stock_item": 1}, pluck="name"):
        self.update_stock = 0


def calculate_sqm_area(self):
    total_area_in_sqm = 0.0
    for row in self.items:
        area_per_box_in_sqm = frappe.db.get_value("Item Group", row.item_group, "area_per_box_in_sqm")
        row.area_in_sqm = row.qty * area_per_box_in_sqm
        total_area_in_sqm += row.area_in_sqm
    self.total_area_in_sqm = total_area_in_sqm
    
    
# def custom_make_inter_company_purchase_invoice(customer_name,company,source_name, target_doc=None):
#     #checking wether the customer is internal customer and company is authorized
#     sales_invoice = frappe.get_doc("Sales Invoice", source_name)
#     # if sales_invoice.is_return: 
#     #     return

#     if customer_name and frappe.get_doc("Customer",customer_name).is_internal_customer and company and frappe.get_doc("Company",company).authority=="Authorized":
#         sales_invoice_items=frappe.get_doc("Sales Invoice", source_name).items  
#         for idx,item in enumerate(sales_invoice_items):
#             if not item.get("purchase_invoice_item",None):
#                 frappe.throw(f"Please enter value of  purchase_invoice_item in sales_invoice_item at Row {idx} ")
#         pi=make_inter_company_transaction("Sales Invoice", source_name, target_doc)
#         # current_fiscal_year = get_fiscal_year(nowdate(), as_dict=True)
#         # series_pattern = f'TPI.{fiscal}.{pi.company_series}-.####'
#         # pi.naming_series =series_pattern
#         # # Auto-increment the series
#         # pi.name = make_autoname(pi.naming_series)
#         # Save the changes
#         pi.posting_date = sales_invoice.posting_date
#         pi.save()
#         pi.submit()
#         return pi


# def make_inter_company_transaction(doctype, source_name, target_doc=None):
#     if doctype in ["Sales Invoice", "Sales Order"]:
#         source_doc = frappe.get_doc(doctype, source_name)
#         target_doctype = "Purchase Invoice" if doctype == "Sales Invoice" else "Purchase Order"
#         target_detail_field = "sales_invoice_item" if doctype == "Sales Invoice" else "sales_order_item"
#         source_document_warehouse_field = "target_warehouse"
#         target_document_warehouse_field = "from_warehouse"
#         received_items = get_received_items(source_name, target_doctype, target_detail_field)
#     else:
#         source_doc = frappe.get_doc(doctype, source_name)
#         target_doctype = "Sales Invoice" if doctype == "Purchase Invoice" else "Sales Order"
#         source_document_warehouse_field = "from_warehouse"
#         target_document_warehouse_field = "target_warehouse"
#         received_items = {}

#     validate_inter_company_transaction(source_doc, doctype)
#     details = get_inter_company_details(source_doc, doctype)

#     def set_missing_values(source, target):
#         target.run_method("set_missing_values")
#         set_purchase_references(target)

#     def update_details(source_doc, target_doc, source_parent):
#         target_doc.inter_company_invoice_reference = source_doc.name
#         if target_doc.doctype in ["Purchase Invoice", "Purchase Order"]:
#             currency = frappe.db.get_value("Supplier", details.get("party"), "default_currency")
#             target_doc.company = details.get("company")
#             target_doc.supplier = details.get("party")
#             target_doc.is_internal_supplier = 1
#             target_doc.ignore_pricing_rule = 1
#             target_doc.buying_price_list = source_doc.selling_price_list
#             target_doc.old_customers = source_doc.old_customers
#             target_doc.is_return = source_doc.is_return

#             # Invert Addresses
#             update_address(target_doc, "supplier_address", "address_display", source_doc.company_address)
#             update_address(
#                 target_doc, "shipping_address", "shipping_address_display", source_doc.customer_address
#             )
#             update_address(
#                 target_doc, "billing_address", "billing_address_display", source_doc.customer_address
#             )

#             if currency:
#                 target_doc.currency = currency

#             update_taxes(
#                 target_doc,
#                 party=target_doc.supplier,
#                 party_type="Supplier",
#                 company=target_doc.company,
#                 doctype=target_doc.doctype,
#                 party_address=target_doc.supplier_address,
#                 company_address=target_doc.shipping_address,
#             )

#         else:
#             currency = frappe.db.get_value("Customer", details.get("party"), "default_currency")
#             target_doc.company = details.get("company")
#             target_doc.customer = details.get("party")
#             target_doc.selling_price_list = source_doc.buying_price_list

#             update_address(
#                 target_doc, "company_address", "company_address_display", source_doc.supplier_address
#             )
#             update_address(
#                 target_doc, "shipping_address_name", "shipping_address", source_doc.shipping_address
#             )
#             update_address(target_doc, "customer_address", "address_display", source_doc.shipping_address)

#             if currency:
#                 target_doc.currency = currency

#             update_taxes(
#                 target_doc,
#                 party=target_doc.customer,
#                 party_type="Customer",
#                 company=target_doc.company,
#                 doctype=target_doc.doctype,
#                 party_address=target_doc.customer_address,
#                 company_address=target_doc.company_address,
#                 shipping_address_name=target_doc.shipping_address_name,
#             )

#     def update_item(source, target, source_parent):
#         target.qty = flt(source.qty) - received_items.get(source.name, 0.0)
#         if source.doctype == "Purchase Order Item" and target.doctype == "Sales Order Item":
#             target.purchase_order = source.parent
#             target.purchase_order_item = source.name
#             target.material_request = source.material_request
#             target.material_request_item = source.material_request_item

#         if (
#             source.get("purchase_order")
#             and source.get("purchase_order_item")
#             and target.doctype == "Purchase Invoice Item"
#         ):
#             target.purchase_order = source.purchase_order
#             target.po_detail = source.purchase_order_item

#     item_field_map = {
#         "doctype": target_doctype + " Item",
#         "field_no_map": ["income_account", "expense_account", "cost_center", "warehouse"],
#         "field_map": {  
#             "rate": "rate",
#             "purchase_invoice_item":"item_code",
#             "tile_quality":"tile_quality",
#             "sqf_rate":"sqf_rate",
#             "item_series_description":"item_series_description",
#             "area":"area"
#         },
#         "postprocess": update_item,
#         "condition": lambda doc: doc.qty > 0,
#     }

#     if doctype in ["Sales Invoice", "Sales Order"]:
#         item_field_map["field_map"].update(
#             {
#                 "name": target_detail_field,
#             } 
#         )

#     if source_doc.get("update_stock"):
#         item_field_map["field_map"].update(
#             {
#                 source_document_warehouse_field: target_document_warehouse_field,
#                 "batch_no": "batch_no",
#                 "serial_no": "serial_no",
#             }
#         )
#     elif target_doctype == "Sales Order":
#         item_field_map["field_map"].update(
#             {
#                 source_document_warehouse_field: "warehouse",
#             }
#         )

#     doclist = get_mapped_doc(
#         doctype,
#         source_name,
#         {
#             doctype: {
#                 "doctype": target_doctype,
#                 "postprocess": update_details,
#                 "set_target_warehouse": "set_from_warehouse",
#                 "field_no_map": ["taxes_and_charges", "set_warehouse", "shipping_address","series_value","name","naming_series"],
#             },
#             doctype + " Item": item_field_map,
#         },
#         target_doc,
#         set_missing_values,
#     )
    
#     doclist.cost_center=""
#     doclist.update_stock=1
#     doclist.insert()

#     return doclist

# def custom_make_inter_company_purchase_invoice(customer_name,company,source_name, target_doc=None):
#     #checking wether the customer is internal customer and company is authorized
#     sales_invoice = frappe.get_doc("Sales Invoice", source_name)
    
#     if customer_name and frappe.get_doc("Customer",customer_name).is_internal_customer and company and frappe.get_doc("Company",company).authority=="Authorized":
#         sales_invoice_items=frappe.get_doc("Sales Invoice", source_name).items  
#         for idx,item in enumerate(sales_invoice_items):
#             if not item.get("purchase_invoice_item",None):
#                 frappe.throw(f"Please enter value of  purchase_invoice_item in sales_invoice_item at Row {idx} ")
#         pi=make_inter_company_transaction("Sales Invoice", source_name, target_doc)
#         # current_fiscal_year = get_fiscal_year(nowdate(), as_dict=True)
#         # series_pattern = f'TPI.{fiscal}.{pi.company_series}-.####'
#         # pi.naming_series =series_pattern
#         # # Auto-increment the series
#         # pi.name = make_autoname(pi.naming_series)
#         # Save the changes
#         pi.posting_date = sales_invoice.posting_date
        
#         # If sales invoice is a return, mark purchase invoice as return (debit note)
#         if sales_invoice.is_return:
#             pi.is_return = 1
#             if sales_invoice.return_against:
#                 # Find the original purchase invoice that corresponds to the return_against sales invoice
#                 original_pi = frappe.db.get_value(
#                     "Purchase Invoice",
#                     {"inter_company_invoice_reference": sales_invoice.return_against},
#                     "name"
#                 )
#                 if original_pi:
#                     pi.return_against = original_pi
        
#         pi.save()
#         pi.submit()
#         return pi


# def make_inter_company_transaction(doctype, source_name, target_doc=None):
#     if doctype in ["Sales Invoice", "Sales Order"]:
#         source_doc = frappe.get_doc(doctype, source_name)
#         target_doctype = "Purchase Invoice" if doctype == "Sales Invoice" else "Purchase Order"
#         target_detail_field = "sales_invoice_item" if doctype == "Sales Invoice" else "sales_order_item"
#         source_document_warehouse_field = "target_warehouse"
#         target_document_warehouse_field = "from_warehouse"
#         received_items = get_received_items(source_name, target_doctype, target_detail_field)
#     else:
#         source_doc = frappe.get_doc(doctype, source_name)
#         target_doctype = "Sales Invoice" if doctype == "Purchase Invoice" else "Sales Order"
#         source_document_warehouse_field = "from_warehouse"
#         target_document_warehouse_field = "target_warehouse"
#         received_items = {}

#     validate_inter_company_transaction(source_doc, doctype)
#     details = get_inter_company_details(source_doc, doctype)

#     def set_missing_values(source, target):
#         target.run_method("set_missing_values")
#         set_purchase_references(target)

#     def update_details(source_doc, target_doc, source_parent):
#         target_doc.inter_company_invoice_reference = source_doc.name
#         if target_doc.doctype in ["Purchase Invoice", "Purchase Order"]:
#             currency = frappe.db.get_value("Supplier", details.get("party"), "default_currency")
#             target_doc.company = details.get("company")
#             target_doc.supplier = details.get("party")
#             target_doc.is_internal_supplier = 1
#             target_doc.ignore_pricing_rule = 1
#             target_doc.buying_price_list = source_doc.selling_price_list
#             target_doc.old_customers = source_doc.old_customers
#             target_doc.is_return = source_doc.is_return

#             # Invert Addresses
#             update_address(target_doc, "supplier_address", "address_display", source_doc.company_address)
#             update_address(
#                 target_doc, "shipping_address", "shipping_address_display", source_doc.customer_address
#             )
#             update_address(
#                 target_doc, "billing_address", "billing_address_display", source_doc.customer_address
#             )

#             if currency:
#                 target_doc.currency = currency

#             update_taxes(
#                 target_doc,
#                 party=target_doc.supplier,
#                 party_type="Supplier",
#                 company=target_doc.company,
#                 doctype=target_doc.doctype,
#                 party_address=target_doc.supplier_address,
#                 company_address=target_doc.shipping_address,
#             )

#         else:
#             currency = frappe.db.get_value("Customer", details.get("party"), "default_currency")
#             target_doc.company = details.get("company")
#             target_doc.customer = details.get("party")
#             target_doc.selling_price_list = source_doc.buying_price_list

#             update_address(
#                 target_doc, "company_address", "company_address_display", source_doc.supplier_address
#             )
#             update_address(
#                 target_doc, "shipping_address_name", "shipping_address", source_doc.shipping_address
#             )
#             update_address(target_doc, "customer_address", "address_display", source_doc.shipping_address)

#             if currency:
#                 target_doc.currency = currency

#             update_taxes(
#                 target_doc,
#                 party=target_doc.customer,
#                 party_type="Customer",
#                 company=target_doc.company,
#                 doctype=target_doc.doctype,
#                 party_address=target_doc.customer_address,
#                 company_address=target_doc.company_address,
#                 shipping_address_name=target_doc.shipping_address_name,
#             )

#     def update_item(source, target, source_parent):
#         target.qty = flt(source.qty) - received_items.get(source.name, 0.0)
        
#         # For return invoices, ensure quantities are negative
#         if source_doc.is_return and target.qty > 0:
#             target.qty = -1 * abs(target.qty)
        
#         if source.doctype == "Purchase Order Item" and target.doctype == "Sales Order Item":
#             target.purchase_order = source.parent
#             target.purchase_order_item = source.name
#             target.material_request = source.material_request
#             target.material_request_item = source.material_request_item

#         if (
#             source.get("purchase_order")
#             and source.get("purchase_order_item")
#             and target.doctype == "Purchase Invoice Item"
#         ):
#             target.purchase_order = source.purchase_order
#             target.po_detail = source.purchase_order_item

#     item_field_map = {
#         "doctype": target_doctype + " Item",
#         "field_no_map": ["income_account", "expense_account", "cost_center", "warehouse"],
#         "field_map": {  
#             "rate": "rate",
#             "purchase_invoice_item":"item_code",
#             "tile_quality":"tile_quality",
#             "sqf_rate":"sqf_rate",
#             "item_series_description":"item_series_description",
#             "area":"area"
#         },
#         "postprocess": update_item,
#         "condition": lambda doc: abs(doc.qty) > 0,
#     }

#     if doctype in ["Sales Invoice", "Sales Order"]:
#         item_field_map["field_map"].update(
#             {
#                 "name": target_detail_field,
#             } 
#         )

#     if source_doc.get("update_stock"):
#         item_field_map["field_map"].update(
#             {
#                 source_document_warehouse_field: target_document_warehouse_field,
#                 "batch_no": "batch_no",
#                 "serial_no": "serial_no",
#             }
#         )
#     elif target_doctype == "Sales Order":
#         item_field_map["field_map"].update(
#             {
#                 source_document_warehouse_field: "warehouse",
#             }
#         )

#     doclist = get_mapped_doc(
#         doctype,
#         source_name,
#         {
#             doctype: {
#                 "doctype": target_doctype,
#                 "postprocess": update_details,
#                 "set_target_warehouse": "set_from_warehouse",
#                 "field_no_map": ["taxes_and_charges", "set_warehouse", "shipping_address","series_value","name","naming_series"],
#             },
#             doctype + " Item": item_field_map,
#         },
#         target_doc,
#         set_missing_values,
#     )
    
#     doclist.cost_center=""
#     doclist.update_stock=1
    
#     # Ensure all items have required fields for validation
#     for item in doclist.items:
#         if not item.qty:
#             item.qty = 0
#         if source_doc.is_return and item.qty > 0:
#             item.qty = -1 * abs(item.qty)
    
#     doclist.insert()

#     return doclist

def custom_make_inter_company_purchase_invoice(customer_name,company,source_name, target_doc=None):
    #checking wether the customer is internal customer and company is authorized
    sales_invoice = frappe.get_doc("Sales Invoice", source_name)
    
    if customer_name and frappe.get_doc("Customer",customer_name).is_internal_customer and company and frappe.get_doc("Company",company).authority=="Authorized":
        sales_invoice_items=frappe.get_doc("Sales Invoice", source_name).items  
        for idx,item in enumerate(sales_invoice_items):
            if not item.get("purchase_invoice_item",None):
                frappe.throw(f"Please enter value of  purchase_invoice_item in sales_invoice_item at Row {idx} ")
        pi=make_inter_company_transaction("Sales Invoice", source_name, target_doc)
        # current_fiscal_year = get_fiscal_year(nowdate(), as_dict=True)
        # series_pattern = f'TPI.{fiscal}.{pi.company_series}-.####'
        # pi.naming_series =series_pattern
        # # Auto-increment the series
        # pi.name = make_autoname(pi.naming_series)
        # Save the changes
        pi.posting_date = sales_invoice.posting_date
        
        # If sales invoice is a return, mark purchase invoice as return (debit note)
        if sales_invoice.is_return:
            pi.is_return = 1
            if sales_invoice.return_against:
                # Find the original purchase invoice that corresponds to the return_against sales invoice
                original_pi = frappe.db.get_value(
                    "Purchase Invoice",
                    {"inter_company_invoice_reference": sales_invoice.return_against},
                    "name"
                )
                if original_pi:
                    pi.return_against = original_pi
        
        pi.save()
        pi.submit()
        return pi


def make_inter_company_transaction(doctype, source_name, target_doc=None):
    if doctype in ["Sales Invoice", "Sales Order"]:
        source_doc = frappe.get_doc(doctype, source_name)
        target_doctype = "Purchase Invoice" if doctype == "Sales Invoice" else "Purchase Order"
        target_detail_field = "sales_invoice_item" if doctype == "Sales Invoice" else "sales_order_item"
        source_document_warehouse_field = "target_warehouse"
        target_document_warehouse_field = "from_warehouse"
        received_items = get_received_items(source_name, target_doctype, target_detail_field)
    else:
        source_doc = frappe.get_doc(doctype, source_name)
        target_doctype = "Sales Invoice" if doctype == "Purchase Invoice" else "Sales Order"
        source_document_warehouse_field = "from_warehouse"
        target_document_warehouse_field = "target_warehouse"
        received_items = {}

    validate_inter_company_transaction(source_doc, doctype)
    details = get_inter_company_details(source_doc, doctype)

    def set_missing_values(source, target):
        target.run_method("set_missing_values")
        set_purchase_references(target)

    def update_details(source_doc, target_doc, source_parent):
        target_doc.inter_company_invoice_reference = source_doc.name
        if target_doc.doctype in ["Purchase Invoice", "Purchase Order"]:
            currency = frappe.db.get_value("Supplier", details.get("party"), "default_currency")
            target_doc.company = details.get("company")
            target_doc.supplier = details.get("party")
            target_doc.is_internal_supplier = 1
            target_doc.ignore_pricing_rule = 1
            target_doc.buying_price_list = source_doc.selling_price_list
            target_doc.old_customers = source_doc.old_customers
            target_doc.is_return = source_doc.is_return

            # Invert Addresses
            update_address(target_doc, "supplier_address", "address_display", source_doc.company_address)
            update_address(
                target_doc, "shipping_address", "shipping_address_display", source_doc.customer_address
            )
            update_address(
                target_doc, "billing_address", "billing_address_display", source_doc.customer_address
            )

            if currency:
                target_doc.currency = currency

            # Don't call update_taxes, we'll map them from source document
            update_taxes(
                target_doc,
                party=target_doc.supplier,
                party_type="Supplier",
                company=target_doc.company,
                doctype=target_doc.doctype,
                party_address=target_doc.supplier_address,
                company_address=target_doc.shipping_address,
            )

        else:
            currency = frappe.db.get_value("Customer", details.get("party"), "default_currency")
            target_doc.company = details.get("company")
            target_doc.customer = details.get("party")
            target_doc.selling_price_list = source_doc.buying_price_list

            update_address(
                target_doc, "company_address", "company_address_display", source_doc.supplier_address
            )
            update_address(
                target_doc, "shipping_address_name", "shipping_address", source_doc.shipping_address
            )
            update_address(target_doc, "customer_address", "address_display", source_doc.shipping_address)

            if currency:
                target_doc.currency = currency

            # Don't call update_taxes, we'll map them from source document
            update_taxes(
                target_doc,
                party=target_doc.customer,
                party_type="Customer",
                company=target_doc.company,
                doctype=target_doc.doctype,
                party_address=target_doc.customer_address,
                company_address=target_doc.company_address,
                shipping_address_name=target_doc.shipping_address_name,
            )

    def update_item(source, target, source_parent):
        target.qty = flt(source.qty) - received_items.get(source.name, 0.0)
        
        # For return invoices, ensure quantities are negative
        if source_doc.is_return and target.qty > 0:
            target.qty = -1 * abs(target.qty)
        
        if source.doctype == "Purchase Order Item" and target.doctype == "Sales Order Item":
            target.purchase_order = source.parent
            target.purchase_order_item = source.name
            target.material_request = source.material_request
            target.material_request_item = source.material_request_item

        if (
            source.get("purchase_order")
            and source.get("purchase_order_item")
            and target.doctype == "Purchase Invoice Item"
        ):
            target.purchase_order = source.purchase_order
            target.po_detail = source.purchase_order_item

    item_field_map = {
        "doctype": target_doctype + " Item",
        "field_no_map": ["income_account", "expense_account", "cost_center", "warehouse"],
        "field_map": {  
            "rate": "rate",
            "purchase_invoice_item":"item_code",
            "tile_quality":"tile_quality",
            "sqf_rate":"sqf_rate",
            "item_series_description":"item_series_description",
            "area":"area"
        },
        "postprocess": update_item,
        "condition": lambda doc: abs(doc.qty) > 0,
    }

    if doctype in ["Sales Invoice", "Sales Order"]:
        item_field_map["field_map"].update(
            {
                "name": target_detail_field,
            } 
        )

    if source_doc.get("update_stock"):
        item_field_map["field_map"].update(
            {
                source_document_warehouse_field: target_document_warehouse_field,
                "batch_no": "batch_no",
                "serial_no": "serial_no",
            }
        )
    elif target_doctype == "Sales Order":
        item_field_map["field_map"].update(
            {
                source_document_warehouse_field: "warehouse",
            }
        )

    # Define tax mapping for Sales Invoice to Purchase Invoice
    def update_tax(source, target, source_parent):
        # Copy tax details from source to target
        target.charge_type = source.charge_type
        target.row_id = source.row_id
        target.included_in_print_rate = source.included_in_print_rate
        target.included_in_paid_amount = source.included_in_paid_amount
        target.cost_center = source.cost_center
        
    tax_field_map = {
        "doctype": target_doctype + " Taxes and Charges",
        "field_map": {
            "charge_type": "charge_type",
            "account_head": "account_head",
            "description": "description",
            "rate": "rate",
            "tax_amount": "tax_amount",
            "total": "total",
            "cost_center": "cost_center",
            "row_id": "row_id",
            "included_in_print_rate": "included_in_print_rate",
            "included_in_paid_amount": "included_in_paid_amount",
        },
        "postprocess": update_tax,
    }

    mapping_dict = {
        doctype: {
            "doctype": target_doctype,
            "postprocess": update_details,
            "set_target_warehouse": "set_from_warehouse",
            "field_no_map": ["taxes_and_charges", "set_warehouse", "shipping_address","series_value","name","naming_series"],
        },
        doctype + " Item": item_field_map,
    }
    
    # Add tax mapping for Sales Invoice
    if doctype == "Sales Invoice":
        mapping_dict["Sales Invoice Taxes and Charges"] = tax_field_map

    doclist = get_mapped_doc(
        doctype,
        source_name,
        mapping_dict,
        target_doc,
        set_missing_values,
    )
    
    doclist.cost_center=""
    doclist.update_stock=1
    
    # Ensure all items have required fields for validation
    for item in doclist.items:
        if not item.qty:
            item.qty = 0
        if source_doc.is_return and item.qty > 0:
            item.qty = -1 * abs(item.qty)
    
    doclist.insert()

    return doclist

def get_received_items(reference_name, doctype, reference_fieldname):
    reference_field = "inter_company_invoice_reference"
    if doctype == "Purchase Order":
        reference_field = "inter_company_order_reference"

    filters = {
        reference_field: reference_name,
        "docstatus": 1,
    }

    target_doctypes = frappe.get_all(
        doctype,
        filters=filters,
        as_list=True,
    )

    if target_doctypes:
        target_doctypes = list(target_doctypes[0])

    received_items_map = frappe._dict(
        frappe.get_all(
            doctype + " Item",
            filters={"parent": ("in", target_doctypes)},
            fields=[reference_fieldname, "qty"],
            as_list=1,
        )
    )

    return received_items_map

def contract_status_validate(self):
    all_non_tile = all(not frappe.get_doc("Item", item.item_code).is_tile for item in self.items) if self.items else True

    needs_contract_validation = (
        self.submit_si_without_valid_contract == 0 and
        self.posting_date != self.due_date and
        self.items and
        any(item.tile_quality != "Sample (Premium)" for item in self.items) and
        not all_non_tile
    )

    if needs_contract_validation:
        if not self.contract_no:
            frappe.msgprint(
                "Please Select a Valid Contract",
                title="Customer Contract Check",
                indicator="orange",
                alert=True
            )
        else:
            co = frappe.get_doc("Contract", self.contract_no)
            if not (co.contract_completion_status == "Completed" and co.status == "Active"):
                frappe.msgprint(
                    "Please select a contract that is 'Completed' and 'Active'.",
                    title="Customer Contract Check", 
                    indicator="orange",
                    alert=True
                )

def contract_status_validation(self):
    all_non_tile = all(not frappe.get_doc("Item", item.item_code).is_tile for item in self.items) if self.items else True
    # Condition: Contract validation required
    needs_contract_validation = (
    self.submit_si_without_valid_contract == 0
    and self.posting_date != self.due_date
    and any(
        (item.tile_quality or "").strip() not in ["Sample (Premium)", ""]
        for item in (self.items or [])
    )and
        not all_non_tile
)
    # if self.company == "Millennium Inframarket TBS Pvt Ltd":
    #     if needs_contract_validation:
    #         if not self.contract_no:
    #             frappe.throw("Please select a valid contract.")
    #         else:
    #             co = frappe.get_doc("Contract", self.contract_no)
    #             if not (co.contract_completion_status == "Completed" and co.status == "Active"):
    #                 frappe.throw("Please select a contract that is 'Completed' and 'Active'.")

def remove_contract_no_ref(self):
    if self.contract_no:
        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "contract",
            "",
            update_modified=True
        )
    # NewV16: commit removed - disabled inside submit/cancel doc_events; writes persist via the enclosing transaction

import frappe
from frappe.utils import nowdate, fmt_money

def check_customer_credit_limit(customer, company, draft_value=0):
    # Step 1: Get credit limit from 'credit_limit' child table
    credit_limit = frappe.db.get_value(
        "Customer Credit Limit",
        filters={
            "parent": customer,
            "parenttype": "Customer",
            "company": company
        },
        fieldname="credit_limit"
    ) or 0

    # Step 2: Get current GL balance (debit - credit)
    gl_balance = frappe.db.sql("""
        SELECT SUM(gle.debit - gle.credit)
        FROM `tabGL Entry` AS gle
        WHERE gle.is_cancelled = 0
          AND gle.party_type = 'Customer'
          AND gle.party = %(customer)s
          AND gle.company = %(company)s
    """, values={"customer": customer, "company": company})[0][0] or 0

    # Step 3: Calculate total outstanding
    total_outstanding = draft_value + gl_balance

    # Step 4: Prepare result
    result = {
        "date": nowdate(),
        "total_outstanding": fmt_money(total_outstanding),
        "credit_limit": fmt_money(credit_limit),
        "within_limit": total_outstanding <= credit_limit
    }

    # Step 5: Only show message if over the limit
    if credit_limit:
        if total_outstanding > credit_limit:
            frappe.msgprint(f"""
                <b>Customer Credit Check</b><br>
                <span style='color:red; font-weight:bold;'>Over Limit ❌</span>
            """)

    return result

# @frappe.whitelist()
# def make_sales_invoice(source_name, target_doc=None):
#     from frappe.model.mapper import get_mapped_doc
#     def postprocess(source, target):
#         original_tax_category = target.get("tax_category")
#         target.represents_company = source.represents_company
#         # target.inter_company_invoice_reference = source.inter_company_invoice_reference
#         default_income_account = frappe.db.get_value("Company", target.company, "default_income_account")
#         default_expense_account = frappe.db.get_value("Company", target.company, "default_expense_account")
#         if original_tax_category:
#             target.tax_category = original_tax_category

#         for item in target.items:
#             item.company_of_origin = source.represents_company
#             item.supplier_si_reference = source.inter_company_invoice_reference
#             if default_income_account:
#                 item.income_account = default_income_account
#             if default_expense_account:
#                 item.expense_account = default_expense_account
            

#     return get_mapped_doc("Purchase Invoice", source_name, {
#         "Purchase Invoice": {
#             "doctype": "Sales Invoice",
#             "field_no_map": [
#                 "supplier", "supplier_name", "address_display",
#                 "taxes_and_charges", "terms", "supplier_address",
#                 "posting_date", "due_date", "billing_address", "shipping_address",
#                 "contact_person", "contact_email","place_of_supply","gst_category","tax_category"
#             ]
#         },
#         "Purchase Invoice Item": {
#             "doctype": "Sales Invoice Item",
#             "field_map": {
#                 "item_code": "item_code",
#                 "qty": "qty",
#                 "rate": "rate",
#                 "description": "description",
#                 "tile_quality": "tile_quality"
#             }
#         }
#     }, target_doc, postprocess)



import frappe
from frappe.utils import flt

@frappe.whitelist()
def make_sales_invoice(source_name, target_doc=None):
    def postprocess(source, target):
        original_tax_category = target.get("tax_category")
        target.represents_company = source.represents_company
        default_income_account = frappe.db.get_value("Company", target.company, "default_income_account")
        default_expense_account = frappe.db.get_value("Company", target.company, "default_expense_account")
        if original_tax_category:
            target.tax_category = original_tax_category

        # Get default selling price list (or define one if needed)
        price_list =  target.get("selling_price_list")

        # if price_list:
        #     frappe.msgprint(price_list)
        # else:
        #     frappe.msgptint("Not get any walue")

        for item in target.items:
            item.company_of_origin = source.represents_company
            item.supplier_si_reference = source.inter_company_invoice_reference
            if default_income_account:
                item.income_account = default_income_account
            if default_expense_account:
                item.expense_account = default_expense_account

            # --- Fetch rate from Item Price List ---
            price = frappe.db.get_value(
                "Item Price",
                {"item_code": item.item_code, "price_list": price_list},
                ["price_list_rate", "sqf_rate"]
            )
            if price:
                price_list_rate, sqf_rate = price
                if price_list_rate:
                    item.rate = flt(price_list_rate)
                    item.price_list_rate = flt(price_list_rate)
                if sqf_rate:
                    item.sqf_price_list_rate = flt(sqf_rate)
                    item.sqf_rate = flt(sqf_rate)

    return get_mapped_doc("Purchase Invoice", source_name, {
        "Purchase Invoice": {
            "doctype": "Sales Invoice",
            "field_no_map": [
                "supplier", "supplier_name", "address_display",
                "taxes_and_charges", "terms", "supplier_address",
                "posting_date", "due_date", "billing_address", "shipping_address",
                "contact_person", "contact_email", "place_of_supply",
                "gst_category", "tax_category"
            ]
        },
        "Purchase Invoice Item": {
            "doctype": "Sales Invoice Item",
            "field_map": {
                "item_code": "item_code",
                "qty": "qty",
                "rate": "rate",  # This will be overwritten in postprocess
                "description": "description",
                "tile_quality": "tile_quality",
                "sqf_rate":"sqf_rate"
            }
        }
    }, target_doc, postprocess)
