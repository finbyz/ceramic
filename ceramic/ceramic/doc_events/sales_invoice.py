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
import json
import re
from datetime import timedelta
from frappe.utils import cint,getdate

def on_update_after_submit(self, method):
    update_gl_entry(self)
    match = re.search(r"-(\d{6})(?:-\d+)?$", self.name)
    if match:
        series_num = match.group(1)

        # Update if empty / 0 / 1 / mismatch
        if cint(self.series_value) in [0, 1] or str(self.series_value) != series_num:
            self.series_value = series_num
            frappe.db.set_value("Sales Invoice", self.name, "series_value", str(self.series_value))   

def update_gl_entry(self):
    gl_pc = frappe.db.get_value("GL Entry", {'voucher_no' : self.name, "primary_customer" : ['is', 'NOT NULL']}, 'primary_customer')
    if gl_pc != self.primary_customer:
        frappe.db.sql(f"""
            UPDATE `tabGL Entry`
            SET primary_customer = '{self.primary_customer}'
            WHERE primary_customer != '' and primary_customer is NOT NULL and voucher_no = '{self.name}' and is_cancelled = 0
        """)

def before_submit(self, method):
    validate_taxes_and_charges(self)
    validate_si_ref_qty(self)
    

def before_validate(self, method):
    # if self.si_ref and frappe.session.user == "vinesh@mvt" or frappe.session.user == "frappe.erpnext+deep.mvt@gmail.com" or frappe.session.user == "Administrator" or frappe.session.user == "pradip.khambhaliya19922@gmail.com":
    copy_tax_amount_from_si_ref(self)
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
        alternate_company, invoice_net_total, total_qty = frappe.db.get_value("Sales Invoice",self.si_ref,["company","net_total","total_qty"])
        for item in self.items:
            if self.net_total and self.net_total != 0:
                item.discounted_amount = invoice_net_total * item.net_amount / self.net_total
            else:
                item.discounted_amount = 0.0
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

    update_sales_team(self)
    update_tax_paid_check_in_taxes(self) #comment when confirmed,commented to solve error in opening invoice
    match = re.search(r"-(\d{6})(?:-\d+)?$", self.name)
    if match:
        series_num = match.group(1)

        # Update if empty / 0 / 1 / mismatch
        if cint(self.series_value) in [0, 1] or str(self.series_value) != series_num:
            self.series_value = series_num
            frappe.db.set_value("Sales Invoice", self.name, "series_value", str(self.series_value))    

def before_naming(self, method):
    if self.is_opening == "Yes":
        if not self.get('name'):
            self.naming_series = 'O' + self.naming_series

def on_submit(self, test):
    payment_followup_remark_create_on_submit(self)
    update_amended_ref(self)
    validate_customer(self)
    validate_sales_team_company(self)
    company_authorization(self)
    update_invoice_status(self)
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


# from frappe.utils import getdate, add_days, date_diff

# def payment_followup_remark_create_on_submit(self):

#     # ----------------------------
#     # Basic Required Conditions
#     # ----------------------------

#     if not self.due_date:
#         return

#     if self.company != "Millennium Vitrified Tiles Pvt. Ltd. Testing":
#         return

#     if self.authority != "Unauthorized":
#         return

#     # Check Due Date - Posting Date > 2 days
#     if date_diff(self.due_date, self.posting_date) <= 2:
#         return

#     # Calculate next followup date (Due Date - 3)
#     next_followup_date = add_days(self.due_date, -3)

#     # ----------------------------
#     # Duplicate Prevention Logic
#     # ----------------------------

#     existing_entry = frappe.db.exists(
#         "Payment Followup Remarks",
#         {
#             "customer": self.customer,
#             "company": self.company,
#             "next_follow_up_date": ["<", next_followup_date]
#         }
#     )
#     # frappe.msgprint(str(existing_entry))
#     if existing_entry:
#         return  # Don't create if such record exists

#     # ----------------------------
#     # Create Document
#     # ----------------------------

#     frappe.get_doc({
#         "doctype": "Payment Followup Remarks",
#         "company": self.company,
#         "date": self.posting_date,
#         "customer": self.customer,
#         "remark": "Due Date Reminder",
#         "next_follow_up_date": next_followup_date,
#         "follow_up_by": self.sales_head
#     }).insert(ignore_permissions=True)


from frappe.utils import getdate, add_days, date_diff, today
import frappe

def payment_followup_remark_create_on_submit(self):

    # ----------------------------
    # Basic Required Conditions
    # ----------------------------

    if not self.due_date:
        return

    if self.company != "Millennium Vitrified Tiles Pvt. Ltd. Testing":
        return

    if self.authority != "Unauthorized":
        return

    # Check Due Date - Posting Date > 2 days
    if date_diff(self.due_date, self.posting_date) <= 2:
        return

    # Calculate next followup date (Due Date - 3)
    next_followup_date = add_days(self.due_date, -3)

    # ======================================================
    # 4TH CONDITION LOGIC START
    # ======================================================

    # Get Latest PFR Date (MAX follow_up_date)
    latest_pfr_date = frappe.db.sql("""
        SELECT MAX(next_follow_up_date)
        FROM `tabPayment Followup Remarks`
        WHERE customer = %s
        AND company = %s
    """, (self.customer, self.company))[0][0]

    create_new = False

    if latest_pfr_date:

        # Condition 1:
        # Latest PFR Date > (SI Due Date - 3)
        if getdate(latest_pfr_date) > getdate(next_followup_date):
            create_new = True

        # Condition 2:
        # Latest PFR Date < SI Posting Date
        elif getdate(latest_pfr_date) < getdate(self.posting_date):

            # Check if all previous SI are paid
            unpaid_previous_si = frappe.db.exists(
                "Sales Invoice",
                {
                    "customer": self.customer,
                    "company": self.company,
                    "posting_date": ["<", self.posting_date],
                    "status": ["!=", "Paid"],
                    "docstatus": 1
                }
            )

            if not unpaid_previous_si:
                create_new = True

    else:
        # No previous PFR exists
        create_new = True

    # ======================================================
    # CREATE DOCUMENT
    # ======================================================

    if not create_new:
        return

    frappe.get_doc({
        "doctype": "Payment Followup Remarks",
        "company": self.company,
        "date": self.posting_date,
        "customer": self.customer,
        "remark": "Due Date Reminder",
        "next_follow_up_date": next_followup_date,
        "follow_up_by": self.sales_head
    }).insert(ignore_permissions=True)


def update_invoice_status(self):

    if self.authority != "Unauthorized":
        return

    sales_invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "name": ["!=", self.name],
            "primary_customer": self.primary_customer,
            "company": self.company,
            "docstatus": 1,
            "posting_date": ["<", self.posting_date],
            "invoice_status": ["!=", "New Order Received"]
        },
        pluck="name"
    )

    for invoice_name in sales_invoices:
        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            "invoice_status",
            "New Order Received",
            update_modified=True
        )

def validate_sales_team_company(self):
    # 1️⃣ Fetch Company authority
    authority = frappe.db.get_value(
        "Company",
        self.company,
        "authority"
    )

    # If company is not Unauthorized → no validation
    if authority != "Unauthorized":
        return

    # 2️⃣ Fetch Customer sales_team child table
    sales_team = frappe.get_all(
        "Sales Team",
        filters={
            "parenttype": "Customer",
            "parent": self.customer
        },
        fields=["company","sales_person","regional_sales_manager"]
    )

    # If no sales team rows exist
    if not sales_team:
        frappe.throw(
            f"Customer <b>{self.customer}</b> has no Sales Team defined."
        )

    # 3️⃣ Check if invoice company exists in customer sales_team
    allowed_companies = [row.company for row in sales_team if row.company]
    allowed_sales_head = [row.sales_person for row in sales_team if row.sales_person]
    allowed_regional_sales_manager = [row.regional_sales_manager for row in sales_team if row.regional_sales_manager]

    frappe.log_error("  ",str(allowed_companies))
    frappe.log_error("  ",str(allowed_sales_head))
    frappe.log_error("  ",str(allowed_regional_sales_manager))

    if self.company not in allowed_companies  or self.sales_head not in allowed_sales_head or self.regional_sales_manager not in allowed_regional_sales_manager:
        # frappe.throw(
        #     f"""
        #     You are not allowed to submit this Sales Invoice.<br><br>
        #     <b>Company:</b> {self.company}<br>
        #     <b>Customer:</b> {self.customer}<br><br>
        #     Please add Sales Team detail in Customer.
        #     """
        # )
        frappe.throw("Sales Teams details not matching with Customer and Sales Invoice, please check")


def before_update_after_submit(self, method):
    """On Update after Submit Custom Function for Sales Invoice"""
    update_linked_invoice(self)

# def before_cancel(self,method):
#     # frappe.throw("Before Cancel Is working")
#     linked_invoice = frappe.db.get_value("Sales Invoice", {"si_ref": self.name}, "name")
#     if linked_invoice:
#         frappe.db.set_value("Sales Invoice", linked_invoice, "si_ref", "")
    
#     self.si_ref = ""
#     self.irn = ""
#     frappe.db.set_value("Sales Invoice", self.name, {
#         "si_ref": "",
#         "irn": ""
#     })



# def on_trash(self, test=None):
#     try:
#         if self.si_ref:
#             frappe.db.set_value("Sales Invoice", self.si_ref, "si_ref", "", update_modified=False)
#             # frappe.logger().info(f"[on_trash] Cleared si_ref in referenced invoice: {self.si_ref}")

#         linked_invoice = frappe.db.get_value("Sales Invoice", {"si_ref": self.name}, "name")
#         if linked_invoice:
#             frappe.db.set_value("Sales Invoice", linked_invoice, "si_ref", "")

#     except Exception as e:
#         frappe.log_error("Error in on_trash", frappe.get_traceback())
#         frappe.throw(_("Failed during on_trash: ") + str(e))



# def on_cancel(self, method):
#     on_cancel_sales_invoice(self, method)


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


def before_cancel(doc, method):
    if doc.authority == "Authorized":
        # Get current user roles
        user_roles = frappe.get_roles(frappe.session.user)

        # Check if "Local Admin" role is present
        if "Local Admin" not in user_roles:
            frappe.throw(
                "❌ Only users with the 'Local Admin' role can cancel an Authorized Sales Invoice."
            )
    try:
        # frappe.log_error(f"🚨 before_cancel triggered for {doc.name}, si_ref={doc.si_ref}", "Purchase Invoice Cancel Debug")

        if doc.si_ref:
            linked_invoice = frappe.get_doc("Sales Invoice", doc.si_ref)
            # frappe.log_error(f"Clearing si_ref of linked invoice {linked_invoice.name}", "Purchase Invoice Cancel Debug")

            frappe.db.set_value("Sales Invoice", linked_invoice.name, "si_ref", None)

    except Exception as e:
        frappe.log_error(f"❌ Error in before_cancel for {doc.name}: {str(e)}", "Purchase Invoice Cancel Error")


def on_amend(doc, method):
    try:
        # frappe.log_error(f"📝 on_amend triggered for {doc.name}, si_ref={doc.si_ref}, amended_from={doc.amended_from}", "Purchase Invoice Amend Debug")

        if doc.amended_from:
            old_doc = frappe.get_doc("Sales Invoice", doc.amended_from)

            if old_doc.si_ref:
                # Carry forward reference
                doc.si_ref = old_doc.si_ref
                frappe.log_error(f"Copied si_ref {old_doc.si_ref} → {doc.name}", "Purchase Invoice Amend Debug")

                # Update linked invoice to point to new amended doc
                frappe.db.set_value("Sales Invoice", old_doc.si_ref, "si_ref", doc.name)
                # frappe.log_error(f"Updated linked invoice {old_doc.si_ref} to point to {doc.name}", "Purchase Invoice Amend Debug")

    except Exception as e:
        frappe.log_error(f"❌ Error in on_amend for {doc.name}: {str(e)}", "Purchase Invoice Amend Error")


def on_cancel(self, method):
    # optional: only if ERPNext blocks cancel because of si_ref
    # doc.ignore_linked_doctypes = ("Sales Invoice", *getattr(doc, "ignore_linked_doctypes", []))
    self.ignore_linked_doctypes = tuple(["Sales Invoice", "Purchase Invoice", *getattr(self, "ignore_linked_doctypes", [])])
    # on_cancel_sales_invoice(self)



def on_cancel_sales_invoice(self, method):
    try:
        linked_invoice = frappe.db.get_value("Sales Invoice", {"si_ref": self.name}, "name")
        if linked_invoice:
            frappe.db.set_value("Sales Invoice", linked_invoice, "si_ref", "")
        
        frappe.db.sql("""
            UPDATE `tabSales Invoice`
            SET si_ref = '',irn = ''
            WHERE name = %s
        """, (self.name,), auto_commit=False)

        purchase_invoices = frappe.get_all(
            "Purchase Invoice",
            filters={"bill_no": self.name},
            fields=["name"]
        )

        if purchase_invoices:
            for pi in purchase_invoices:
                frappe.db.sql("""
                    UPDATE `tabPurchase Invoice`
                    SET bill_no = ''
                    WHERE name = %s
                """, (pi.name,), auto_commit=False)
        
        if getattr(self, 'authority', None) == "Authorized" and linked_invoice:
            linked_doc = frappe.get_doc("Sales Invoice", linked_invoice)
            
            if linked_doc.docstatus == 1:
                try:
                    linked_doc.cancel()
                    frappe.msgprint(f"Canceled linked Sales Invoice: {linked_invoice}", title="Info")
                    
                    linked_doc.delete()
                    frappe.msgprint(f"Deleted linked Sales Invoice: {linked_invoice}", title="Info")
                except Exception as e:
                    frappe.log_error(
                        f"Failed to cancel/delete linked Sales Invoice {linked_invoice}: {str(e)}",
                        "Sales Invoice Cancel"
                    )
                    raise frappe.ValidationError(
                        f"Cannot cancel/delete linked Sales Invoice {linked_invoice}: {str(e)}"
                    )
            elif linked_doc.docstatus == 2:
                try:
                    linked_doc.delete()
                    frappe.msgprint(f"Deleted already canceled linked Sales Invoice: {linked_invoice}", title="Info")
                except Exception as e:
                    frappe.log_error(
                        f"Failed to delete linked Sales Invoice {linked_invoice}: {str(e)}",
                        "Sales Invoice Cancel"
                    )
                    raise frappe.ValidationError(
                        f"Cannot delete linked Sales Invoice {linked_invoice}: {str(e)}"
                    )

        frappe.db.commit()

    except Exception as e:
        frappe.db.rollback()
        raise frappe.ValidationError(f"Failed to execute on_cancel: {str(e)}")

def on_trash(self, test):
    pass
    delete_sales_invoice(self)

def validate_customer(self):
    # Only run for unauthorized cases
    if self.authority == "Unauthorized" and self.customer != self.primary_customer:
        
        frappe.msgprint(
            msg=(
                f"Customer <b>{self.customer}</b> is different from "
                f"Primary Customer <b>{self.primary_customer}</b>. "
                "Updating Primary Customer to match Customer in both this document "
                "and the linked Sales Invoice."
            ),
            title="Correction",
            alert=True,
            indicator="orange"
        )

        # Update linked Sales Invoice's primary customer
        if self.si_ref:
            frappe.db.set_value(
                "Sales Invoice",
                self.si_ref,
                "primary_customer",
                self.customer
            )

        # Update current doc's primary customer (in memory)
        self.primary_customer = self.customer

        # Force DB update so any other checks see the new value immediately
        frappe.db.set_value(
            "Sales Invoice",
            self.name,
            "primary_customer",
            self.customer
        )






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
                    "rate": "rate",
                    "qty": "qty",
                    "rate": "rate",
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
    # calculate_rate(self)
    self.calculate_taxes_and_totals()
    update_discounted_net_total(self)
    calculate_gst_taxable_value(self)
    calculate_area(self)
    # if self.si_ref and frappe.session.user == "vinesh@mvt" or frappe.session.user == "frappe.erpnext+deep.mvt@gmail.com" or frappe.session.user == "Administrator" or frappe.session.user == "pradip.khambhaliya19922@gmail.com":
    copy_tax_amount_from_si_ref(self)
    # validate_payment_terms_template(self) # ISS-07735
    if self._action == "submit":
        validate_dn_tax(self)
    # if self._action == "submit":
    # 	validate_tax_template(self)
    if self.authority == "Unauthorized":
        set_remarks(self)
    
    # import re
    # from frappe.utils import cint
    # if cint(self.series_value) in [0, 1]:
    #     if "-" in self.name:
    #         parts = self.name.split("-")
    #         if parts[-1].isdigit() and len(parts) > 2:
    #             self.series_value = parts[-2]
    #         else:
    #             self.series_value = parts[-1]
    #     else:
    #         match = re.search(r"(\d+)$", self.name)
    #         if match:
    #             self.series_value = match.group(1)

    #     frappe.db.set_value("Sales Invoice", self.name, "series_value", self.series_value)

def copy_tax_amount_from_si_ref(target):
    """Copy tax amounts from si_ref invoice to current invoice by matching account_head.
       If target.is_return == 1, set all charge types to 'Actual'.
       If any source charge_type is 'On Previous Row Amount' or 'On Previous Row Total',
       clear row_id before setting charge_type to 'Actual'.
    """

    if not target.si_ref:
        return
    
    # Get source invoice (the original one referenced by si_ref)
    source = frappe.get_doc("Sales Invoice", target.si_ref)
    if not source.taxes:
        return

    target_company_abbr = frappe.db.get_value("Company", target.company, "abbr")
    source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")

    for target_tax in target.taxes:
        matched = False
        for source_tax in source.taxes:
            source_account_mapped = source_tax.account_head.replace(source_company_abbr, target_company_abbr)

            if target_tax.account_head == source_account_mapped:
                # ✅ Copy tax rate and amount
                target_tax.rate = source_tax.rate or 0
                target_tax.tax_amount = source_tax.tax_amount or 0
                target_tax.description = source_tax.description or target_tax.description

                # ✅ Adjust cost center abbreviation if needed
                if source_tax.cost_center:
                    target_tax.cost_center = source_tax.cost_center.replace(
                        source_company_abbr, target_company_abbr
                    )

                # ✅ Handle charge_type logic for return invoices
                if target.is_return == 1:
                    # If source was dependent on previous row, clear row_id
                    if source_tax.charge_type in ("On Previous Row Amount", "On Previous Row Total"):
                        target_tax.row_id = None
                    
                    # Force all to Actual
                    target_tax.charge_type = "Actual"

                matched = True
                break

    # ✅ As safety, if is_return == 1 ensure every row is Actual
    if target.is_return == 1:
        for t in target.taxes:
            t.charge_type = "Actual"
            if t.row_id:
                t.row_id = None

            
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
            
            <br>Customer: {{ customer }}<br>

            =====================<br>
            {% for row in ig_dict %}
            {% if loop.index != 1 %}
            ----------------------<br>
            {% endif %}
              <br>({{ row[0] }})<br>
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

            ===================<br>
            {% if not tax_paid %}
            Taxes & Charges: ₹ {{ "%.2f"|format(total_taxes_and_charges) }}<br>
            ===================<br>
            {% endif %}

            <br>Total Qty: {{ get_formatted(total_qty, self, 'total_qty') }}<br>
            Bill: {{ get_formatted(discounted_rounded_total, self, 'discounted_rounded_total')}}<br>
            Other: {{ get_formatted(real_difference_amount, self, 'real_difference_amount') }}<br>

            ===================<br>
            Payment Term: {{ payment_terms_template }}<br>
            Clossing Balance: 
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
# def cancel_main_sales_invoice(self):
#     if self.si_ref and frappe.db.exists("Sales Invoice", self.si_ref):
#         frappe.db.set_value("Sales Invoice", self.si_ref, "si_ref", '')
def cancel_main_sales_invoice(self):
    if self.si_ref and frappe.db.exists("Sales Invoice", self.si_ref):
        frappe.db.set_value("Sales Invoice", self.si_ref, "si_ref", '')

    # Bypass link validations
    self.ignore_linked_doctypes = ("Sales Invoice",)
    self.ignore_links = True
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
        

    # if self.authority == "Unauthorized":
    #     if self.si_ref:
    #         frappe.db.set_value('Sales Invoice',self.si_ref,'si_ref',None)
    #         self.flags.ignore_permissions = True
    #         # self.db_set('si_ref',None)

def delete_sales_invoice(self):
    if self.si_ref and frappe.db.exists("Sales Invoice", self.si_ref):
        frappe.db.set_value("Sales Invoice", self.si_ref, "si_ref", '')
    # if self.docstatus == 0 and self.si_ref:
    #     self.db_set('si_ref', '')
    #     # for item in self.items:
    #     # 	if item.delivery_docname:
    #     # 		item.db_set('delivery_docname',None,update_modified=False)

    # if self.si_ref:
    #     ref_name = self.si_ref
    #     frappe.db.set_value("Sales Invoice", self.name, 'si_ref', '')    
    #     frappe.db.set_value("Sales Invoice", ref_name, 'si_ref', '')
    #     if self.authority == "Authorized":
    #         frappe.delete_doc("Sales Invoice", ref_name, force = 1, ignore_permissions=True)  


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
# def validate_taxes_and_charges(self):
#     for row in self.taxes:
#         if "gst" in row.account_head.lower():
#             # Ensure GST taxes are calculated on net total
#             if row.charge_type != "On Net Total":
#                 frappe.throw(f"Row {row.idx}: GST taxes must have charge type 'On Net Total'")
#             if row.included_in_print_rate != self.tax_paid:
#                 frappe.throw("Tax inclusion setting doesn't match template")

def calculate_area(self):
    total_area = 0.0
    for row in self.items:
        sqf_calculation = frappe.db.get_value("Item Group", row.item_group, "sqf_calculation")
        if sqf_calculation:
            row.area = row.qty * sqf_calculation
            total_area += row.area
    self.total_area = total_area

@frappe.whitelist()
def create_test_invoices(source_names):
    """
    Bulk wrapper that reuses create_invoice_test for each Sales Invoice.
    Expects `source_names` as JSON array from JS; returns {created: [...], skipped: [...]}
    """
    import json
    # Accept either a JSON array or a single string
    if isinstance(source_names, str):
        try:
            source_names = json.loads(source_names)
        except Exception:
            source_names = [source_names]

    if not isinstance(source_names, (list, tuple)):
        source_names = [source_names]

    created, skipped = [], []

    for si_name in source_names:
        try:
            # Skip if already created for this source
            existing = frappe.db.get_value("Sales Invoice", {"si_ref": si_name}, "name")
            if existing:
                skipped.append({"source": si_name, "reason": f"already exists: {existing}"})
                continue

            # Reuse your working single-invoice function
            doc = create_invoice_test(si_name)
            created.append(doc.name if getattr(doc, "name", None) else si_name)

        except frappe.ValidationError as e:
            skipped.append({"source": si_name, "reason": str(e)})
        except Exception:
            # Log full traceback for debugging; return a simple reason to the UI
            frappe.log_error(frappe.get_traceback(), "Create Test Invoices (Bulk)")
            skipped.append({"source": si_name, "reason": "unexpected error (see error log)"})

    return {"created": created, "skipped": skipped}


@frappe.whitelist()
def create_invoice_test(source_name, target_doc=None):
    source_doc = frappe.get_doc('Sales Invoice', source_name)
    existing_invoice = frappe.db.get_value("Sales Invoice", {"si_ref": source_name}, "name")

    if existing_invoice:
        frappe.throw(f"Testing invoice already exists: {existing_invoice}")

    alternate_company = frappe.db.get_value("Company", source_doc.company, "alternate_company")
    if not alternate_company:
        frappe.throw(f"No Alternate Company set for Company: {source_doc.company}")
    
    def set_missing_values(source, target):
        target.is_pos = 0
        target.ignore_pricing_rule = 1
        alternate_company = frappe.db.get_value("Company", source.company, "alternate_company")
        target.expense_account = ""

        target.update_stock = 1

        if alternate_company:
            target.company = alternate_company
            target.authority = frappe.db.get_value("Company", alternate_company, 'authority')

        if len(target.get("items")) == 0:
            frappe.throw(_(f"You can not create invoice in company {target.company}"))

        target.run_method("calculate_taxes_and_totals")

        # set company address
        if source.company_address:
            target.update({'company_address': source.company_address})
        else:
            # set company address
            target.update(get_company_address(target.company))

        if target.company_address:
            target.update(get_fetch_values("Sales Invoice", 'company_address', target.company_address))

        target_company_abbr = frappe.db.get_value("Company", target.company, "abbr")
        source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")
        
        if source.set_warehouse:
            target.set_warehouse = source.set_warehouse.replace(source_company_abbr, target_company_abbr)
        if source.cost_center:
            target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)
        
        if source.taxes_and_charges:
            target_taxes_and_charges = source.taxes_and_charges.replace(source_company_abbr, target_company_abbr)
            if frappe.db.exists("Sales Taxes and Charges Template", target_taxes_and_charges):
                target.taxes_and_charges = target_taxes_and_charges
        if source.debit_to:
            target.debit_to = source.debit_to.replace(source_company_abbr, target_company_abbr)
        
        target.taxes = source.taxes
        if source.taxes:
            for index, value in enumerate(source.taxes):
                if not source.taxes[index].testing_only:
                    if source.taxes[index].tax_exclusive:
                        source.taxes[index].included_in_print_rate = 0
                    if source.taxes[index].cost_center:
                        target.taxes[index].cost_center = source.taxes[index].cost_center.replace(source_company_abbr, target_company_abbr)
                    if source.taxes[index].account_head:
                        target.taxes[index].account_head = source.taxes[index].account_head.replace(source_company_abbr, target_company_abbr)
        else:
            # If no tax rows found, remove any template reference
            target.taxes_and_charges = ''
        
        target.run_method("set_missing_values")
        target.run_method("set_po_nos")
       
        # ✅ Copy custom fields from source to target
        target.apply_for_customer_credit_point_amount = source.apply_for_customer_credit_point_amount
        target.apply_for_advance_payment_discount_amount = source.apply_for_advance_payment_discount_amount
        target.apply_for_advance_payment_discount = source.apply_for_advance_payment_discount
        target.apply_for_customer_credit_point = source.apply_for_customer_credit_point
        target.apply_for_advance_payment_discount_real_difference = source.apply_for_advance_payment_discount_real_difference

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

    def update_taxes(source_doc, target_doc, source_parent):
        target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")
        doc = frappe.get_doc("Company", target_company)
        target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
        source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
        
        target_doc.account_head = source_doc.account_head.replace(source_company_abbr, target_company_abbr)

        if source_doc.tax_exclusive:
            target_doc.included_in_print_rate = 0
        
        if source_doc.cost_center:
            target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)
        if source_doc.debit_to:
            target_doc.debit_to = source_doc.debit_to.replace(source_company_abbr, target_company_abbr)

    def update_item(source_doc, target_doc, source_parent):
        target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")
        doc = frappe.get_doc("Company", target_company)
        target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
        source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
        
        target_doc.income_account = doc.default_income_account
        target_doc.expense_account = doc.default_expense_account
        
        if source_doc.warehouse:
            target_doc.warehouse = source_doc.warehouse.replace(source_company_abbr, target_company_abbr)
        if source_doc.cost_center:
            target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)
        
    doc = get_mapped_doc("Sales Invoice", source_name, {
        "Sales Invoice": {
            "doctype": "Sales Invoice",
            "field_map": {
                "is_return": "is_return",
                "posting_date": "posting_date",       
                "posting_time": "posting_time",       
                "set_posting_time": "set_posting_time",
                "si_ref": "si_ref",
                "payment_terms_template": "payment_terms_template",
                "verify_mobile_no": "verify_mobile_no",
                "apply_for_customer_credit_point_amount": "apply_for_customer_credit_point_amount",
                "apply_for_advance_payment_discount_amount": "apply_for_advance_payment_discount_amount"
            },
            "validation": {
                "docstatus": ["=", 1]
            }
        },
        "Sales Invoice Item": {
            "doctype": "Sales Invoice Item",
            "field_map": {
                "cost_center": "cost_center",
                "serial_no": "serial_no",
                "delivery_note": "delivery_note",
                "dn_detail": "dn_detail",
                "against_sales_order": "sales_order",
                "so_detail": "so_detail",
                "rate": "rate"

            },
            "postprocess": update_item,
            "add_if_empty": True
        },
        "Sales Taxes and Charges": {
            "doctype": "Sales Taxes and Charges",
            "add_if_empty": True
        },
        "Sales Team": {
            "doctype": "Sales Team",
            "add_if_empty": True
        }
    }, target_doc, set_missing_values)
    doc.return_against = None
    for d in doc.items:
        d.sqf_price_list_rate = 0
        d.price_list_rate = 0
        d.discount_percentage = 0
    doc.apply_for_customer_credit_point_amount = source_doc.apply_for_customer_credit_point_amount or 0
    doc.apply_for_advance_payment_discount_amount = source_doc.apply_for_advance_payment_discount_amount or 0
    doc.apply_for_advance_payment_discount = source_doc.apply_for_advance_payment_discount or 0
    doc.apply_for_customer_credit_point = source_doc.apply_for_customer_credit_point or 0
    doc.apply_for_advance_payment_discount_real_difference = source_doc.apply_for_advance_payment_discount_real_difference or 0
    
    # Optional: Copy naming series logic if original invoice had si_ref
    if doc.si_ref:
        si_company_series, si_naming_series, si_series_value = frappe.db.get_value(
            "Sales Invoice", doc.si_ref, ["company_series", "naming_series", "series_value"]
        )
        doc.naming_series = 'A' + si_naming_series
        doc.series_value = si_series_value
        if frappe.session.user == "Administator":
            frappe.throw(str(doc))
        doc.save(ignore_permissions=True)
    
    return doc


@frappe.whitelist()
def unlink_sales_invoice_refs(sales_invoice_name):
    # Unlink Sales Invoice referencing this one
    linked_invoice = frappe.db.get_value("Sales Invoice", {"si_ref": sales_invoice_name}, "name")
    if linked_invoice:
        frappe.db.set_value("Sales Invoice", linked_invoice, "si_ref", "")

    # Unlink Purchase Invoice with bill_no = this Sales Invoice
    pi_invoice_linked = frappe.db.get_value("Purchase Invoice", {"bill_no": sales_invoice_name}, "name")
    if pi_invoice_linked:
        frappe.db.set_value("Purchase Invoice", pi_invoice_linked, "bill_no", "")

    # Unlink Purchase Invoice with inter_company_invoice_reference = this Sales Invoice
    pi_invoice_inter_linked = frappe.db.get_value("Purchase Invoice", {"inter_company_invoice_reference": sales_invoice_name}, "name")
    if pi_invoice_inter_linked:
        frappe.db.set_value("Purchase Invoice", pi_invoice_inter_linked, "inter_company_invoice_reference", "")

    # Clear fields from current Sales Invoice
    frappe.db.set_value("Sales Invoice", sales_invoice_name, {
        "si_ref": "",
        "irn": ""
    })



def update_amended_ref(self):
    if not self.amended_from or self.authority != "Unauthorized" or self.si_ref:
        return
    version_logs = frappe.get_all(
        "Version",
        filters={
            "ref_doctype": self.doctype,
            "docname": self.amended_from
        },
        fields=["name", "data"],
        order_by="creation desc"
    )

    old_si_ref = None

    for version in version_logs:
        try:
            version_data = json.loads(version["data"])
        except Exception as e:
            frappe.log_error(f"Version parsing failed: {e}")
            continue

        for fieldname, old_val, new_val in version_data.get("changed", []):            
            if fieldname == "si_ref" and (old_val or new_val):
                old_si_ref = old_val or new_val
                break

        if old_si_ref:
            break

    if old_si_ref and frappe.db.exists("Sales Invoice", old_si_ref):
        self.si_ref = old_si_ref
        frappe.db.set_value("Sales Invoice", old_si_ref, "si_ref", self.name)
        frappe.db.set_value("Sales Invoice", self.name, "si_ref", old_si_ref)
        frappe.msgprint({
            "message": f"Linked {self.name} ↔ {old_si_ref}",
            "title": "SI Reference Updated",
            "indicator": "green"
        })



@frappe.whitelist()
def save_report(doc, data, start, end):
    import os
    import re
    from frappe.utils import now_datetime
    import frappe
    import json
    from datetime import datetime
    import hashlib

    filters = frappe.parse_json(doc)
    data = frappe.parse_json(data)  # convert JSON string to Python list/dict
    parties = []

    def get_party_name( party):
        """Return the readable name for the given party based on party_type."""
        if not party:
            return ""
        return frappe.db.get_value("Customer", party, "customer_name") or party

    # 1️⃣ Add party from filters first
    if filters.get("party_type") and filters.get("party"):
        filter_party_name = get_party_name( filters.get("party").strip())
        if filter_party_name and filter_party_name.strip():
            parties.append(filter_party_name.strip())

    # 2️⃣ Add remaining unique parties from data
    added = set(parties)
    for row in data:
        party_type = (row.get("party_type") or "").strip()
        party = (row.get("party") or "").strip()
        if party:
            name = get_party_name(party)
            if name and name.strip() and name.strip() not in added:
                parties.append(name.strip())
                added.add(name.strip())

    # 3️⃣ Create final joined string (optional)
    party_list = "<br>".join(parties)
    

    # Jinja template - CORRECTED SYNTAX
    template = """
    <head>
    <meta charset="UTF-8">
    </head>
    <style>
	@media print {
		@page {
			size: portrait;
		}
		.print-format {
			zoom: 70%;
			transform-origin: top;
			padding-top: 0px !important;
		}
	}

	/* Global font style */
	body, .print-format {
		font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
		font-size: 12px;
		color: #000;
	}

	/* Headings */
	h2, h4, h5, h6 {
		font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
		font-weight: 500;
		text-align: center;
		margin: 7px 10px;
	}

	/* Table borders */
	table, td, th {
		border: 2px solid black;
		border-collapse: collapse;
        margin: 7px 10px;
	}

	.tbspace > tbody > tr > td {
		margin: 0 !important;
		border-spacing: 0 !important;
	}

	/* Row striping */
	tbody tr:nth-child(even) {
		background-color: rgb(247, 246, 248);
	}

    td,
    th {
    padding: 4px 8px;
    }

	.print-format {
		padding: 5px !important;
	}

    p {
        font-size: 12px;
    }

	span {
		font-weight: bold;
		font-size: 12px;
	}

	.print-format.landscape {
		font-size: 9.0pt !important;
	}
</style>

<h2 style="text-align: center;font-size: 25px;">{{ _("Statement of Account") }}</h2>

<h4 style="text-align: center;">
    {%- set seen = [] -%}
    {%- for entry in data -%}
        {%- if entry.party_name and entry.party_name not in seen -%}
            <strong>{{ entry.party_name }}<strong><br>
            {%- set _ = seen.append(entry.party_name) -%}
        {%- endif -%}
    {%- endfor -%}
</h4>

<h5 style="text-align: center;font-size: 15px;">
	{{ frappe.utils.formatdate(start) }}
	{{ _("to") }}
	{{ frappe.utils.formatdate(end) }}
</h5>

<hr>

<table border="2px" cellspacing="0" cellpadding="0" width="100%">
	<thead>
		<tr style="background-color: rgb(247, 246, 248);">
			<th width="55%" colspan="2" valign="top"></th>
			
			{% if filters.party_type == "Customer" %}
				<th width="22%" valign="top">
			{% else %}
				<th width="13%" valign="top">
			{% endif %}
				<p style="font-size: 14px;margin-top: 7px; margin-bottom: 7px;" align="center">
					<b><strong>Debit ({{ data[0].currency }})</strong></b>
				</p>
			</th>

			{% if filters.party_type == "Supplier" %}
				<th width="22%" valign="top">
			{% else %}
				<th width="13%" valign="top">
			{% endif %}
				<p style="font-size: 14px;margin-top: 7px; margin-bottom: 7px; " align="center">
					<b><strong>Credit ({{ data[0].currency }})</strong></b>
				</p>
			</th>

			<th width="15%" valign="top">
				<p style="font-size: 14px; margin-top: 7px; margin-bottom: 7px;" align="center">
					<strong>Balance ({{ data[0].currency }})</strong>
				</p>
			</th>
		</tr>

		<tr style="background-color: rgb(247, 246, 248);">
			<th valign="top">
				<p style="font-size: 14px;font-weight:bold margin-top: 7px; margin-bottom: 7px;" align="center">
					<b><strong>Date</strong></b>
				</p>
			</th>
			<th valign="top">
				<p style="font-size: 14px;margin-top: 7px; margin-bottom: 7px;" align="center">
					<b><strong>Voucher Type</strong></b>
				</p>
			</th>
			<th valign="top"><p><strong></strong></p></th>
			<th valign="top"><p><strong></strong></p></th>
			<th valign="top"><p><strong></strong></p></th>
		</tr>
	</thead>

	<tbody >
		{% for entry in data %}
		<tr>
			{% if loop.index0 == 0 %}
				<td width="16%" valign="top" colspan="2">
					<p style="font-weight:bold" align="center">
						<strong>Opening Balance</strong>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 2) %}
				<td width="16%" valign="top" colspan="2">
					<p  align="center">
						<b><strong>Total</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 1) %}
				<td width="16%" valign="top" colspan="2">
					<p s align="center">
						<b><strong>Closing Balance</strong></b>
					</p>
				</td>
			
			{% else %}
				<td width="6%">
					<p>
						<strong>{{ frappe.utils.formatdate(entry.posting_date) }}</strong>
					</p>
				</td>
				<td width="16%" valign="top">
					{% if entry.voucher_no != "Closing (Opening + Total)" %}
						<p style="font-size: 16px;">
							{% if entry.voucher_type in ["Payment Entry", "Primary Customer Payment"] %}
								<strong>Payment</strong>
							{% elif entry.voucher_type == "Journal Entry" %}
								<strong>Cr/Db-Note</strong>
							{% elif entry.is_return == 1 %}
								<strong>RateChange</strong>
							{% elif entry.voucher_type == "Sales Invoice" %}
								<strong>Sales</strong>
							{% elif entry.voucher_type == "Purchase Invoice" %}
								<strong>Purchase</strong>
							{% endif %}

							{% if entry.voucher_no == "Closing" %}
								<strong>{{ entry.voucher_no }}</strong> <br>[{{ entry.party }}]
							{% else %}
								[{{ entry.voucher_no_trim if entry.voucher_no_trim else '' }}]
							{% endif %}

							{% if (entry.billed_credit or entry.billed_debit) and entry.voucher_type in ["Payment Entry", "Journal Entry", "Primary Customer Payment", "Sales Invoice", "Purchase Invoice"] %}
								<br>[{{ entry.party_name }}]
							{% endif %}

							{% if entry.voucher_type == "Journal Entry" and entry.remark %}
								<br>[{{ entry.remark }}]
							{% endif %}
						</p>
					{% endif %}
				</td>
			{% endif %}

            
			<td width="8%" valign="top">
                    {% if loop.index0 not in [0, (data|length - 1)] %}
					{% if entry.voucher_type in ["Payment Entry", "Journal Entry"] %}
						{% if entry.billed_debit %}
							<p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_debit) }}</p>
						{% endif %}
						{% if entry.cash_debit %}
							<p align="right"><span style="float:left;font-weight:bold">Other:</span> {{ frappe.utils.fmt_money(entry.cash_debit) }}</p>
						{% endif %}
					{% else %}
						{% if entry.billed_debit or entry.cash_debit %}
							<p align="right"><strong style="font-size:16px;">{{ frappe.utils.fmt_money(entry.total_debit) }}</strong></p>
							{% if entry.qty and entry.qty != 0 and entry.voucher_type == "Sales Invoice" %}
								<p><strong>Qty: {{ entry.qty }}</strong></p>
									{{ entry.si_details }}
							{% endif %}
							{% if entry.voucher_no == "Total" %}
								<p ><strong>Qty: {{ entry.qty }}</strong></p>
							{% endif %}
							<p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_debit) }}</p>
							<p align="right"><span style="float:left;font-weight:bold">Other:</span> {{ frappe.utils.fmt_money(entry.cash_debit) }}</p>
						{% endif %}
					{% endif %}
				{% endif %}
			</td>

            
			<td width="12%" valign="top">
                    {% if loop.index0 not in [0, (data|length - 1)] %}
					{% if entry.voucher_type in ["Payment Entry", "Journal Entry"] %}
						{% if entry.cash_credit %}
							<p align="right"><span style="float:left;font-weight:bold">Other:</span> {{ frappe.utils.fmt_money(entry.cash_credit) }}</p>
						{% endif %}
						{% if entry.billed_credit %}
							<p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_credit) }}</p>
						{% endif %}
					{% elif entry.voucher_type == "Primary Customer Payment" %}
						<p><strong>Other: {{ frappe.utils.fmt_money(entry.total_credit) }}</strong></p>
					{% else %}
						{% if entry.billed_credit or entry.cash_credit %}
							<p align="right"><strong style="font-size:16px;">{{ frappe.utils.fmt_money(entry.total_credit) }}</strong></p>
							{% if entry.qty and entry.qty != 0 and entry.voucher_type == "Purchase Invoice" %}
								<p><span style="float:left;font-weight:bold">Qty:</span> {{ entry.qty }}</p>
								{% if filters.print_with_item == 1 %}
									{{ entry.pi_details }}
								{% endif %}
							{% endif %}
							<p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_credit) }}</p>
							<p align="right"><span style="float:left;font-weight:bold">Other:</span> {{ frappe.utils.fmt_money(entry.cash_credit) }}</p>
						{% endif %}
					{% endif %}
				{% endif %}

			</td>

				
			<td width="5%" valign="top">
                <div style="font-size:16px;" align="right">
                    <strong>{{ frappe.utils.fmt_money(entry.total_balance or 0) }}</strong>
                </div>
                <p align="right"> <span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_balance or 0) }}</p>
                <p align="right"><span style="float:left;font-weight:bold">Cash:</span> {{ frappe.utils.fmt_money(entry.cash_balance or 0) }}</p>
			</td>
		</tr>
		{% endfor %}
	</tbody>
</table>

<p class="text-right text-muted">
	{{ _("Printed On") }} {{ frappe.utils.formatdate(frappe.utils.now_datetime()) }}
</p>

"""

    context = {
        "filters": filters,
        "data": data,
        "_": frappe._,
        "frappe": frappe,
        "start":start,
        "end":end
    }

    html = frappe.render_template(template, context)

    # Save into public/files/party_ledger_ceramic_reports
    folder_path = os.path.join(
        frappe.get_site_path("public", "files"),
        "HTML Reports"
    )
    os.makedirs(folder_path, exist_ok=True)

    # Get filter parameters
    company = filters.get("company", "All")
    party_name = filters.get("party_name", "All")  # This will act as customer
    # Get current date and time in a safe format
    current_datetime = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    # Create a raw filename
    raw_filename = f"{company} - {party_name} - {current_datetime}"

    hash_code = hashlib.sha256(raw_filename.encode()).hexdigest()[:10]

    # Replace any unsafe characters with underscore
    safe_filename = re.sub(r'[^a-zA-Z0-9_\- ]', "_", hash_code) + ".html"

    # Define full file path
    file_path = os.path.join(folder_path, safe_filename)

    # Write HTML content to disk
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)

    # Ensure "HTML Reports" folder exists in File Manager
    folder_doc = frappe.db.get_value("File", {"file_name": "HTML Reports", "is_folder": 1}, "name")
    if not folder_doc:
        folder_doc = frappe.get_doc({
            "doctype": "File",
            "file_name": "HTML Reports",
            "is_folder": 1,
            "folder": "Home",
            "is_private": 0
        }).insert(ignore_permissions=True).name

    shareable_link = f"https://amzn-s3-millenium.s3.eu-north-1.amazonaws.com/{safe_filename}"
    
    # Create the File DocType 
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": safe_filename,
        "folder": folder_doc,
        "is_private": 0,
        "content": None,
        "attached_to_doctype": None,
        "attached_to_name": None,
    })

    # Manually set the file path for Frappe to recognize
    file_doc.file_url = f"/files/HTML Reports/{safe_filename}"
    
    # Insert the document
    file_doc.insert(ignore_permissions=True)
    frappe.db.commit()

    shareable_link = f"https://amzn-s3-millenium.s3.eu-north-1.amazonaws.com/{file_doc.dfp_external_storage_s3_key}"

    return {
        "status": "success",
        "file_url": shareable_link
    }


@frappe.whitelist()
def force_delete_invoice(invoice_name):
    if not invoice_name:
        return "❌ No invoice name provided."

    if not frappe.db.exists("Sales Invoice", invoice_name):
        return f"❌ Sales Invoice <b>{invoice_name}</b> not found."

    try:
        si = frappe.get_doc("Sales Invoice", invoice_name)

        # --- 1. Cancel Sales Invoice ---
        if si.docstatus == 1:
            si.cancel()
        
        # --- 2. Cancel & Delete Customer Credit Points ---
        linked_ccps = frappe.get_all(
            "Customer Credit Points",
            filters={"voucher_no": invoice_name},
            fields=["name", "docstatus"]
        )

        for ccp in linked_ccps:
            ccp_doc = frappe.get_doc("Customer Credit Points", ccp.name)
            if ccp_doc.docstatus == 1:
                ccp_doc.cancel()
            frappe.delete_doc("Customer Credit Points", ccp.name, force=1)

        # --- 3. Delete GL Entries ---
        frappe.db.sql("""
            DELETE FROM `tabGL Entry`
            WHERE voucher_no=%s
        """, (invoice_name,))

        # --- 4. Force Delete the Sales Invoice itself ---
        frappe.db.sql("""
            DELETE FROM `tabSales Invoice`
            WHERE name=%s
        """, (invoice_name,))

        frappe.db.commit()

        return f"✅ Successfully deleted <b>{invoice_name}</b> along with GL Entries and Customer Credit Points."

    except Exception as e:
        frappe.log_error(message=str(e), title="Force Delete Invoice Error")
        return f"❌ Error: {frappe.get_traceback()}"



def validate_si_ref_qty(self):
    if  self.submit_invoice_without_matching_qty != 1 and self.authority == "Unauthorized":
        if self.total_qty != self.total_si_qty:
            frappe.throw("Total Qty must be equal to Total SI Qty for linked Sales Invoice.")