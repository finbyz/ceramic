import frappe
from frappe.model.mapper import get_mapped_doc
from frappe.model.document import Document

# Keep your existing whitelisted function for the button
@frappe.whitelist()
def create_journal_entry_test(source_name):
    """
    Replicate an existing Journal Entry into the alternate company,
    keeping the original series but prefixing with 'A'.
    Called from button click in UI.
    """
    return _create_alternate_journal_entry(source_name)




# Add this on_submit method to your Journal Entry DocType class
def on_submit(self, method=None):
    """
    Automatically create Journal Entry in alternate company on submit
    """
    # Check if alternate company is configured
    company_authority = frappe.db.get_value("Company", self.company, "authority")
    company_abbr = frappe.db.get_value("Company", self.company, "abbr")
    if company_authority == "Unauthorized":
        self.primary_customer = None

    alt_company = frappe.db.get_value("Company", self.company, "alternate_company")
    
    # Only proceed if alternate company exists and JV ref is not already set
    if alt_company and not self.jv_ref:
        try:
            # Create the alternate JV automatically
            if not self.dont_replicate:
                alternate_je = _create_alternate_journal_entry(self.name)
                
                if alternate_je:
                    frappe.msgprint(
                        f"Journal Entry {alternate_je.get('name')} created automatically in {alt_company}",
                        alert=True,
                        indicator='green'
                    )
        except Exception as e:
            frappe.log_error(
                message=frappe.get_traceback(),
                title=f"Error creating alternate JV for {self.name}"
            )
            frappe.throw(f"Failed to create alternate company Journal Entry: {str(e)}")


# Common function used by both button and on_submit

def _create_alternate_journal_entry(source_name):
#     """
#     Replicate an existing Journal Entry into the alternate company,
#     keeping the original series but prefixing with 'A'.
#     """
#     source_doc = frappe.get_doc("Journal Entry", source_name)

#     # Get alternate company
#     alt_company = frappe.db.get_value("Company", source_doc.company, "alternate_company")
#     if not alt_company:
#         frappe.throw(f"No alternate company defined for {source_doc.company}")

#     def set_target_values(source, target):
#         target.company = alt_company
        target.jv_ref = source.name
#         if source.naming_series:
#             target.naming_series = "A" + source.naming_series

#         # Copy other key fields
#         target.voucher_type = source.voucher_type
#         target.posting_date = source.posting_date
#         target.user_remark = source.get("user_remark")
#         target.title = source.get("title")
#         target.set_missing_values()

#     def map_with_abbr(value, doctype, source_abbr, target_abbr, target_company):
#         """Generic mapper for fields that depend on company abbreviation (Account, Cost Center, etc.)"""
#         if not value:
#             return value

#         if source_abbr and target_abbr:
#             if value.endswith(f" - {source_abbr}"):
#                 base_val = value.replace(f" - {source_abbr}", "")
#                 mapped_val = f"{base_val} - {target_abbr}"
#                 if frappe.db.exists(doctype, mapped_val):
#                     return mapped_val
#                 else:
#                     frappe.throw(f"Mapped {doctype} '{mapped_val}' does not exist in company {target_company}")
#         return value
    
#     def account_details(source_doc, target_doc, source_parent):
#         # Get company abbreviations
#         source_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
#         target_abbr = frappe.db.get_value("Company", alt_company, "abbr")

#         # Map account
#         target_doc.account = map_with_abbr(source_doc.account, "Account", source_abbr, target_abbr, alt_company)

#         # Copy amounts
#         target_doc.debit = source_doc.debit
#         target_doc.credit = source_doc.credit

#         # Copy party details
#         target_doc.party_type = source_doc.party_type
#         target_doc.party = source_doc.party
        
#         # Map cost center if exists
#         if source_doc.cost_center:
#             target_doc.cost_center = map_with_abbr(source_doc.cost_center, "Cost Center", source_abbr, target_abbr, alt_company)

#         # Map 'against' field (comma-separated accounts)
#         if source_doc.get("against"):
#             against_accounts = []
#             for acc in str(source_doc.against).split(","):
#                 acc = acc.strip()
#                 if acc:
#                     mapped_acc = map_with_abbr(acc, "Account", source_abbr, target_abbr, alt_company)
#                     against_accounts.append(mapped_acc)
#             target_doc.against = ", ".join(against_accounts) if against_accounts else None
#         else:
#             target_doc.against = source_doc.get("against")

#     # Define mapping
#     fields = {
#         "Journal Entry": {
#             "doctype": "Journal Entry"
#         },
#         "Journal Entry Account": {
#             "doctype": "Journal Entry Account",
#             "postprocess": account_details
#         }
#     }

#     # Create mapped doc
#     je = get_mapped_doc(
#         "Journal Entry",
#         source_name,
#         fields,
#         target_doc=None,
#         postprocess=set_target_values,
#         ignore_permissions=True
#     )

#     je.flags.ignore_permissions = True
#     je.save(ignore_permissions=True)
    
#     # Update the source document with reference to the new journal entry
#     source_doc.db_set("jv_ref", je.name)
    
#     return je.as_dict()

# Common function used by both button and on_submit
def _create_alternate_journal_entry(source_name):
    """
    Core logic to create Journal Entry in alternate company.
    Used by both manual button click and automatic on_submit trigger.
    """
    source_doc = frappe.get_doc("Journal Entry", source_name)

    # Get alternate company
    alt_company = frappe.db.get_value("Company", source_doc.company, "alternate_company")
    if not alt_company:
        frappe.throw(f"No alternate company defined for {source_doc.company}")

    def set_target_values(source, target):
        target.company = alt_company
        target.jv_ref = source.name
        if source.naming_series:
            target.naming_series = "A" + source.naming_series

        # Copy other key fields
        target.voucher_type = source.voucher_type
        target.posting_date = source.posting_date
        target.user_remark = source.get("user_remark")
        target.title = source.get("title")
        target.set_missing_values()

    def map_with_abbr(value, doctype, source_abbr, target_abbr, target_company):
        """Generic mapper for fields that depend on company abbreviation (Account, Cost Center, etc.)"""
        if not value:
            return value

        if source_abbr and target_abbr:
            if value.endswith(f" - {source_abbr}"):
                base_val = value.replace(f" - {source_abbr}", "")
                mapped_val = f"{base_val} - {target_abbr}"
                if frappe.db.exists(doctype, mapped_val):
                    return mapped_val
                else:
                    frappe.throw(f"Mapped {doctype} '{mapped_val}' does not exist in company {target_company}")
        return value
    
    def account_details(source_doc, target_doc, source_parent):
        source_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
        target_abbr = frappe.db.get_value("Company", alt_company, "abbr")

        # Map account
        target_doc.account = map_with_abbr(source_doc.account, "Account", source_abbr, target_abbr, alt_company)

        # Copy amounts
        target_doc.debit = source_doc.debit
        target_doc.credit = source_doc.credit

        # Copy party details
        target_doc.party_type = source_doc.party_type
        
        # Use primary_customer if available and account is receivable/payable type
        if (source_parent.get("primary_customer") and 
            source_doc.party_type == "Customer" and
            source_doc.party):
            # Only override if the original party was set and matches customer type
            target_doc.party = source_parent.primary_customer
        else:
            target_doc.party = source_doc.party
        
        # Map cost center if exists
        if source_doc.cost_center:
            target_doc.cost_center = map_with_abbr(source_doc.cost_center, "Cost Center", source_abbr, target_abbr, alt_company)

        # Map 'against' field (comma-separated accounts)
        if source_doc.get("against"):
            against_accounts = []
            for acc in str(source_doc.against).split(","):
                acc = acc.strip()
                if acc:
                    mapped_acc = map_with_abbr(acc, "Account", source_abbr, target_abbr, alt_company)
                    against_accounts.append(mapped_acc)
            target_doc.against = ", ".join(against_accounts) if against_accounts else None
        else:
            target_doc.against = source_doc.get("against")
    # def account_details(source_doc, target_doc, source_parent):
    #     # Get company abbreviations
    #     source_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
    #     target_abbr = frappe.db.get_value("Company", alt_company, "abbr")

    #     # Map account
    #     target_doc.account = map_with_abbr(source_doc.account, "Account", source_abbr, target_abbr, alt_company)

    #     # Copy amounts
    #     target_doc.debit = source_doc.debit
    #     target_doc.credit = source_doc.credit

    #     # Copy party details
    #     target_doc.party_type = source_doc.party_type
    #     target_doc.party = source_doc.party
        
    #     # Map cost center if exists
    #     if source_doc.cost_center:
    #         target_doc.cost_center = map_with_abbr(source_doc.cost_center, "Cost Center", source_abbr, target_abbr, alt_company)

    #     # Map 'against' field (comma-separated accounts)
    #     if source_doc.get("against"):
    #         against_accounts = []
    #         for acc in str(source_doc.against).split(","):
    #             acc = acc.strip()
    #             if acc:
    #                 mapped_acc = map_with_abbr(acc, "Account", source_abbr, target_abbr, alt_company)
    #                 against_accounts.append(mapped_acc)
    #         target_doc.against = ", ".join(against_accounts) if against_accounts else None
    #     else:
    #         target_doc.against = source_doc.get("against")

    # Define mapping
    fields = {
        "Journal Entry": {
            "doctype": "Journal Entry"
        },
        "Journal Entry Account": {
            "doctype": "Journal Entry Account",
            "postprocess": account_details
        }
    }

    # Create mapped doc
    je = get_mapped_doc(
        "Journal Entry",
        source_name,
        fields,
        target_doc=None,
        postprocess=set_target_values,
        ignore_permissions=True
    )

    je.flags.ignore_permissions = True
    je.save(ignore_permissions=True)
    je.submit()  # Auto-submit the alternate JV
    
    # Update the source document with reference to the new journal entry
    source_doc.db_set("jv_ref", je.name, update_modified=False)
    
    return je.as_dict()

def validate_links(doc, method):
    """
    Override link validation for Journal Entry during cancellation.
    Allows main Journal Entry to cancel even if linked to A+ JE.
    """
    if doc.doctype != "Journal Entry":
        return
    company_authority = frappe.db.get_value("Company", doc.company, "authority")
    if company_authority == "Unauthorized":
        doc.primary_customer = None
    # Only for cancel action
    if hasattr(doc, "_action") and doc._action == "cancel":
        if not hasattr(doc, "ignore_linked_doctypes"):
            doc.ignore_linked_doctypes = []

        # Ignore all A+ JEs linked to this main JE
        linked_aplus = frappe.db.get_list(
            "Journal Entry",
            filters={
                "jv_ref": doc.name,
                "naming_series": ("like", "A%")
            },
            pluck="name"
        )
        for jv in linked_aplus:
            if jv not in doc.ignore_linked_doctypes:
                doc.ignore_linked_doctypes.append(jv)

def before_cancel(doc, method):
    """
    Simple cancel logic for Journal Entry:
    - Main JE cancels linked A+ JE (if any)
    - A+ JE cancels only itself
    """
    if doc.doctype != "Journal Entry":
        return

    # Check if this is an A+ series JE
    is_aplus = doc.naming_series and doc.naming_series.startswith('A')

    if is_aplus:
        # A+ series: cancel only itself
        return

    # Main JE: cancel linked A+ JE if it exists and is submitted
    if doc.jv_ref:
        try:
            linked_je = frappe.get_doc("Journal Entry", doc.jv_ref)
            if linked_je.docstatus == 1:
                linked_je.ignore_linked_doctypes = ["Journal Entry"]
                linked_je.flags.ignore_permissions = True
                linked_je.cancel()
        except Exception:
            pass  # ignore if linked JE not found or already cancelled

def on_trash(doc, method):
    """
    Delete logic for Journal Entry:
    - A+ JE: remove jv_ref from main JV and delete itself only
    - Main JE: delete linked A+ JEs first, then delete itself
    """
    if doc.doctype != "Journal Entry":
        return

    is_aplus = doc.naming_series and doc.naming_series.startswith('A')

    if is_aplus:
        # A+ series: remove reference from main JV
        if doc.jv_ref:
            try:
                frappe.db.set_value("Journal Entry", doc.jv_ref, "jv_ref", None)
                frappe.db.commit()
            except Exception as e:
                frappe.log_error(f"Error clearing jv_ref in main JE {doc.jv_ref}: {str(e)}", "JE Delete Error")

        # Clear own jv_ref and delete itself
        doc.db_set("jv_ref", None)
        doc.flags.ignore_links = True
        doc.ignore_linked_doctypes = ["Journal Entry"]
        doc.flags.ignore_permissions = True
        return

    # Main JE: delete linked A+ JEs first
    linked_aplus = frappe.get_all(
        "Journal Entry",
        filters={"jv_ref": doc.name, "naming_series": ("like", "A%")},
        pluck="name"
    )

    for aplus_name in linked_aplus:
        try:
            linked_je = frappe.get_doc("Journal Entry", aplus_name)
            # Remove circular reference
            linked_je.db_set("jv_ref", None)
            doc.db_set("jv_ref", None)

            linked_je.flags.ignore_links = True
            linked_je.ignore_linked_doctypes = ["Journal Entry"]
            linked_je.flags.ignore_permissions = True

            if linked_je.docstatus == 1:
                linked_je.cancel()

            linked_je.delete()
        except Exception as e:
            frappe.log_error(f"Error deleting linked A+ JE {aplus_name}: {str(e)}", "JE Delete Error")

    # Delete main JE safely
    doc.flags.ignore_links = True
    doc.ignore_linked_doctypes = ["Journal Entry"]
    doc.flags.ignore_permissions = True
