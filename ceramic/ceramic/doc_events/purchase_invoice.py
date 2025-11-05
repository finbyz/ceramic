import frappe
from frappe import _
from frappe.model.mapper import get_mapped_doc
from frappe.utils import flt
from ceramic.ceramic.doc_events.sales_invoice import validate_tax_template

def on_submit(self, test):
    """On Submit Custom Func	tion for Sales Invoice"""
    if self.authority == "Unauthorized":
        self.db_set("pay_amount_left", self.real_difference_amont)
    create_main_purchase_invoice(self)
    from frappe.utils import cint
    if cint(self.series_value) in [0, 1]:
        if "-" in self.name:
            parts = self.name.split("-")
            if parts[-1].isdigit() and len(parts) > 2:
                self.series_value = parts[-2]
            else:
                self.series_value = parts[-1]
        else:
            match = re.search(r"(\d+)$", self.name)
            if match:
                self.series_value = match.group(1)

        frappe.db.set_value("Purchase Invoice", self.name, "series_value", self.series_value)
    
def before_cancel(doc, method):
    try:
        # frappe.log_error(f"🚨 before_cancel triggered for {doc.name}, pi_ref={doc.pi_ref}", "Purchase Invoice Cancel Debug")

        if doc.pi_ref:
            linked_invoice = frappe.get_doc("Purchase Invoice", doc.pi_ref)
            # frappe.log_error(f"Clearing pi_ref of linked invoice {linked_invoice.name}", "Purchase Invoice Cancel Debug")

            frappe.db.set_value("Purchase Invoice", linked_invoice.name, "pi_ref", None)

    except Exception as e:
        frappe.log_error(f"❌ Error in before_cancel for {doc.name}: {str(e)}", "Purchase Invoice Cancel Error")


def on_amend(doc, method):
    try:
        # frappe.log_error(f"📝 on_amend triggered for {doc.name}, pi_ref={doc.pi_ref}, amended_from={doc.amended_from}", "Purchase Invoice Amend Debug")

        if doc.amended_from:
            old_doc = frappe.get_doc("Purchase Invoice", doc.amended_from)

            if old_doc.pi_ref:
                # Carry forward reference
                doc.pi_ref = old_doc.pi_ref
                frappe.log_error(f"Copied pi_ref {old_doc.pi_ref} → {doc.name}", "Purchase Invoice Amend Debug")

                # Update linked invoice to point to new amended doc
                frappe.db.set_value("Purchase Invoice", old_doc.pi_ref, "pi_ref", doc.name)
                # frappe.log_error(f"Updated linked invoice {old_doc.pi_ref} to point to {doc.name}", "Purchase Invoice Amend Debug")

    except Exception as e:
        frappe.log_error(f"❌ Error in on_amend for {doc.name}: {str(e)}", "Purchase Invoice Amend Error")


def on_cancel(doc, method):
    # optional: only if ERPNext blocks cancel because of pi_ref
    doc.ignore_linked_doctypes = ("Purchase Invoice", *getattr(doc, "ignore_linked_doctypes", []))

def on_trash(doc, method):
    if doc.pi_ref and frappe.db.exists("Purchase Invoice", doc.pi_ref):
        frappe.db.set_value("Purchase Invoice", doc.pi_ref, "pi_ref", '')
    doc.ignore_linked_doctypes = tuple(["Purchase Invoice", *getattr(doc, "ignore_linked_doctypes", [])])
    # doc.delete_purchase_invoice()

def change_purchase_reciept_authority(name):
    pass

# Create New Invouice on Submit
def create_main_purchase_invoice(self):
    
    # Getting authority of company
    authority = frappe.db.get_value("Company", self.company, "authority")

    def get_purchase_invoice_entry(source_name, target_doc=None, ignore_permissions= True):
        def set_target_values(source, target):
            target_company = frappe.db.get_value("Company", source.company, "alternate_company")
            target.company = target_company
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")

            target.pi_ref = self.name
            target.authority = "Unauthorized"
            target.update_stock = 1
            target.bill_no = self.bill_no
            target.bill_date = self.bill_date
            target.transporter = self.transporter
            target.gst_transporter_id = self.gst_transporter_id
            target.driver = self.driver
            target.lr_no = self.lr_no
            target.vehicle_no = self. vehicle_no
            target.distance = self.distance
            target.mode_of_transport = self.mode_of_transport
            target.driver_name = self.driver_name
            target.lr_date = self.lr_date
            target.old_customers = self.old_customers

            if source.cost_center:
                target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)	
            if source.credit_to:
                target.credit_to = source.credit_to.replace(source_company_abbr, target_company_abbr)
            if source.taxes_and_charges:
                target.taxes_and_charges = source.taxes_and_charges.replace(source_company_abbr, target_company_abbr)

            # if source.taxes:
            #     for index, i in enumerate(source.taxes):
            #         target.taxes[index].charge_type = "Actual"
            #         target.taxes[index].account_head = source.taxes[index].account_head.replace(source_company_abbr, target_company_abbr)
            #         if source.taxes[index].cost_center:
            #             target.taxes[index].cost_center = source.taxes[index].cost_center.replace(source_company_abbr, target_company_abbr)
            if source.taxes:
                for index, tax in enumerate(source.taxes):
                    target.taxes[index].charge_type = "Actual"

                    # Safe handling for account_head
                    if tax.account_head:
                        target.taxes[index].account_head = tax.account_head.replace(source_company_abbr, target_company_abbr)
                    else:
                        target.taxes[index].account_head = None  # or set a default account

                    # Safe handling for cost_center
                    if tax.cost_center:
                        target.taxes[index].cost_center = tax.cost_center.replace(source_company_abbr, target_company_abbr)

                        if self.amended_from:
                            name = frappe.db.get_value("Purchase Invoice", {"pi_ref": source.amended_from}, "name")
                            target.amended_from = name

            target.set_missing_values()

        def account_details(source_doc, target_doc, source_parent):
            target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")

            doc = frappe.get_doc("Company", target_company)

            # target_doc.income_account = doc.default_income_account
            # if source_doc.income_account:
            # 	target_doc.income_account = source_doc.income_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.expense_account:
                target_doc.expense_account = source_doc.expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.deferred_expense_account:
                target_doc.deferred_expense_account = source_doc.deferred_expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.cost_center:
                target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)
            if source_doc.warehouse:
                target_doc.warehouse = source_doc.warehouse.replace(source_company_abbr, target_company_abbr)
            if source_doc.rejected_warehouse:
                target_doc.rejected_warehouse = source_doc.rejected_warehouse.replace(source_company_abbr, target_company_abbr)

        fields = {
            "Purchase Invoice": {
                "doctype": "Purchase Invoice",
                "field_map": {
                    "pi_ref": "name",
                },
                "field_no_map":{
                    "authority",
                    "set_warehouse",
                    "rejected_warehouse"
                }
            },
            "Purchase Invoice Item": {
                "doctype": "Purchase Invoice Item",
                "field_map": {
                    # "item_design": "item_code",
                    # "item_code": "item_design",
                    # Rate
                    "rate": "rate",
                    # "full_rate": "rate",
                    # Quantity
                    "qty": "qty",
                    "received_full_qty": "received_qty",
                    "rejected_full_qty": "rejected_qty",
                    "qty": "qty",
                    "received_real_qty": "received_full_qty",
                    "rejected_real_qty": "rejected_full_qty",
                    # Ref Links
                    "purchase_receipt_docname": "purchase_receipt",
                    "purchase_receipt_childname": "pr_detail",
                    "po_docname": "purchase_order",
                    "po_childname": "po_detail",
                },
                "field_no_map": {
                    # "full_rate",
                    # "full_qty",
                    "series",
                    "expense_account"
                },
                "postprocess": account_details,
            }
        }

        doclist = get_mapped_doc(
            "Purchase Invoice",
            source_name,
            fields,
            target_doc,
            set_target_values,
            ignore_permissions=ignore_permissions
        )

        return doclist

    # If company is authorized then only cancel another invoice
    if authority == "Authorized" and (self.dont_replicate == 1 or self.dont_replicate is True):
        pi = get_purchase_invoice_entry(self.name)
        pi.naming_series = 'A' + str(self.company_series) + self.naming_series
        pi.company_series = self.company_series
        pi.flags.ignore_permissions = True

        pi.save(ignore_permissions= True)
        self.db_set('pi_ref', pi.name)
        pi.submit()
    
def validate(self,method):
    for item in self.items:
        sqf_calculation = frappe.db.get_value("Item Group", item.item_group, "sqf_calculation")
        item.area = item.qty * sqf_calculation
    # validate_tax_template(self)
    self.calculate_taxes_and_totals()
    self.taxes_and_charges = None
    # if self.authority == "Unauthorized":
    #     for item in self.items:
    #         if not item.full_qty or item.qty != item.full_qty:
    #             item.qty = item.full_qty  
    #         if not item.full_rate or item.rate != item.full_rate:
    #             item.full_rate = item.rate

    if self.authority == "Unauthorized" and self.pi_ref:
        
        source = frappe.get_doc("Purchase Invoice", self.pi_ref)
        self.discounted_grand_total = source.grand_total
        self.discounted_rounded_total = source.rounded_total
        self.real_difference_amount = self.rounded_total - self.discounted_rounded_total
        self.total_taxes_and_charges = source.total_taxes_and_charges
        self.taxes_and_charges_added = source.taxes_and_charges_added
        self.grand_total = self.net_total + self.total_taxes_and_charges
        self.discounted_grand_total = source.grand_total
        self.discounted_rounded_total = source.rounded_total
        # for i, tax in enumerate(source.taxes):
        #     try:
        #         self.taxes[i].tax_amount = tax.tax_amount
        #     except IndexError:
        #         # Add a new row if not exists
        #         self.append("taxes", {
        #             "tax_amount": tax.tax_amount
        #         })
        # cumulative_total = self.net_total  # start from net total
        # for i, tax in enumerate(source.taxes):
        #     cumulative_total += tax.tax_amount
        #     try:
        #         self.taxes[i].tax_amount = tax.tax_amount
        #         self.taxes[i].base_tax_amount = tax.base_tax_amount
        #         self.taxes[i].tax_amount_after_discount_amount = tax.tax_amount_after_discount_amount
        #         self.taxes[i].total = cumulative_total   # 👈 update running total
        #     except IndexError:
        #         self.append("taxes", {
        #             "tax_amount": tax.tax_amount,
        #             "base_tax_amount": tax.base_tax_amount,
        #             "tax_amount_after_discount_amount":tax.tax_amount_after_discount_amount,
        #             "total": cumulative_total           # 👈 set total also
        #         })
        
    
def before_validate(self, method):
    # pass
    # self.flags.ignore_permissions = True

    # if self.authority == "Authorized":
    #     for item in self.items:
    #         if not item.po_docname:
    #             if not item.full_rate:
    #                 item.rate = item.full_rate 

    #             if not item.full_qty:
    #                 item.full_qty = item.qty
    
    # if self.authority == "Unauthorized" and not self.pi_ref:
    #     for item in self.items:
    #         item.discounted_rate = 0
    #         item.real_qty = 0

    # for item in self.items:
    #     item.discounted_amount = (item.discounted_rate or 0)  * (item.real_qty or 0)
    #     item.discounted_net_amount = item.discounted_amount
    
    # if self.authority == "Unauthorized":
    #     for item in self.items:
    #         item.full_rate = 0
    #         item.full_qty = 0
    try:
        if self.amended_from:
            # get previous doc
            prev_doc = frappe.get_doc("Purchase Invoice", self.amended_from)

            if prev_doc.pi_ref:
                # carry forward pi_ref
                self.pi_ref = prev_doc.pi_ref

                # update linked invoice to point to new amended one
                frappe.db.set_value("Purchase Invoice", prev_doc.pi_ref, "pi_ref", self.name)

                frappe.log_error(
                    message=f"✅ Carry Forwarded pi_ref from {prev_doc.name} → {self.pi_ref} and updated {self.pi_ref} → {self.name}",
                    title="Purchase Invoice Amend Hook"
                )
    except Exception:
        frappe.log_error(
            message=f"❌ Error while carrying forward pi_ref for {self.name}\n{frappe.get_traceback()}",
            title="Purchase Invoice Amend Error"
        )    # update_discounted_net_total(self)

# def update_discounted_net_total(self):
#     self.discounted_total = sum(x.discounted_amount for x in self.items)
#     self.discounted_net_total = sum(x.discounted_net_amount for x in self.items)
#     testing_only_tax = 0
    
#     for tax in self.taxes:
#         if tax.testing_only:
#             testing_only_tax += tax.tax_amount
    
#     self.discounted_grand_total = flt(self.discounted_net_total) + flt(self.total_taxes_and_charges) - flt(testing_only_tax)
#     if self.rounded_total:
#         self.discounted_rounded_total = round(self.discounted_grand_total)
#     self.real_difference_amount = flt(self.rounded_total or self.grand_total) - (flt(self.discounted_rounded_total) or flt(self.discounted_grand_total))


def before_naming(self, method):
    if self.is_opening == "Yes":
        if not self.get('name'):
            self.naming_series = 'O' + self.naming_series

# Cancel Invoice on Cancel
# def cancel_main_purchase_invoice(self):
# 	if self.pi_ref:
# 		try:
# 			# Find the linked invoice where pi_ref = self.name
# 			linked_name = frappe.db.get_value("Purchase Invoice", {"pi_ref": self.name})

# 			if linked_name:
# 				pi = frappe.get_doc("Purchase Invoice", linked_name)
# 				# if pi.docstatus == 1:
# 				# 	pi.flags.ignore_permissions = True
# 				# 	pi.cancel()

# 				# Clear pi_ref from both sides
# 				frappe.db.set_value("Purchase Invoice", self.name, 'pi_ref', '')
# 				frappe.db.set_value("Purchase Invoice", pi.name, 'pi_ref', '')

# 		except Exception as e:
# 			frappe.db.rollback()
# 			frappe.throw(f"Error while cancelling linked Purchase Invoice: {e}")

def delete_purchase_invoice(self):
    ref_name = self.pi_ref
    try:
        # Clear pi_ref from current invoice
        frappe.db.set_value("Purchase Invoice", self.name, 'pi_ref', '')

        if ref_name:
            # Get the doc by name (not by filter)
            ref_doc = frappe.get_doc("Purchase Invoice", ref_name)

            # Cancel first if submitted
            # if ref_doc.docstatus == 1:
            # 	ref_doc.flags.ignore_permissions = True
            # 	ref_doc.cancel()

            # Clear pi_ref from linked invoice
            frappe.db.set_value("Purchase Invoice", ref_name, 'pi_ref', '')

            # Delete it
            frappe.delete_doc("Purchase Invoice", ref_name, force=1, ignore_permissions=True)

    except Exception as e:
        frappe.db.rollback()
        frappe.throw(f"Error while deleting linked Purchase Invoice: {e}")

def clear_linked_pi_ref(self):
    if self.pi_ref and frappe.db.exists("Purchase Invoice", self.pi_ref):
        frappe.db.set_value("Purchase Invoice", self.pi_ref, "pi_ref", '')


@frappe.whitelist()
def create_test_purchase_invoices(docnames):
    import json

    # Ensure docnames is a Python list
    docnames = json.loads(docnames) if isinstance(docnames, str) else docnames
    created_invoices = []

    for docname in docnames:
        doc = frappe.get_doc("Purchase Invoice", docname)
        authority = frappe.db.get_value("Company", doc.company, "authority")

        def copy_tax_amount(source, target):
            for i, tax in enumerate(source.taxes):
                try:
                    target.taxes[i].tax_amount = tax.tax_amount
                except IndexError:
                    target.append("taxes", {
                        "tax_amount": tax.tax_amount
                    })

        def get_purchase_invoice_entry(source_name, target_doc=None, ignore_permissions=True):
            def set_target_values(source, target):
                target_company = frappe.db.get_value("Company", source.company, "alternate_company")
                target.company = target_company
                target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
                source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")

                target.pi_ref = doc.name
                target.authority = "Unauthorized"
                target.update_stock = 1
                target.is_return = doc.is_return
                target.bill_no = doc.bill_no
                target.bill_date = doc.bill_date
                target.transporter = doc.transporter
                target.gst_transporter_id = doc.gst_transporter_id
                target.driver = doc.driver
                target.lr_no = doc.lr_no
                target.vehicle_no = doc.vehicle_no
                target.distance = doc.distance
                target.mode_of_transport = doc.mode_of_transport
                target.driver_name = doc.driver_name
                target.lr_date = doc.lr_date
                target.old_customers = doc.old_customers
                target.grand_total = doc.discounted_grand_total
                target.rounded_total = doc.discounted_rounded_total

                if source.cost_center:
                    target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)
                if source.credit_to:
                    target.credit_to = source.credit_to.replace(source_company_abbr, target_company_abbr)
                if source.taxes_and_charges:
                    target.taxes_and_charges = None
                if source.taxes_and_charges_added:
                    target.taxes_and_charges_added = source.taxes_and_charges_added
                for index, tax in enumerate(source.taxes):
                    target.taxes[index].charge_type = "Actual"
                    if tax.account_head:
                        target.taxes[index].account_head = tax.account_head.replace(source_company_abbr, target_company_abbr)
                    else:
                        target.taxes[index].account_head = None

                    if tax.cost_center:
                        target.taxes[index].cost_center = tax.cost_center.replace(source_company_abbr, target_company_abbr)

                if doc.amended_from:
                    name = frappe.db.get_value("Purchase Invoice", {"pi_ref": source.amended_from}, "name")
                    target.amended_from = name

                target.set_missing_values()
                copy_tax_amount(source, target)

            def account_details(source_doc, target_doc, source_parent):
                target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")
                target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
                source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")

                if source_doc.expense_account:
                    target_doc.expense_account = source_doc.expense_account.replace(source_company_abbr, target_company_abbr)
                if source_doc.deferred_expense_account:
                    target_doc.deferred_expense_account = source_doc.deferred_expense_account.replace(source_company_abbr, target_company_abbr)
                if source_doc.cost_center:
                    target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)
                if source_doc.warehouse:
                    target_doc.warehouse = source_doc.warehouse.replace(source_company_abbr, target_company_abbr)
                if source_doc.rejected_warehouse:
                    target_doc.rejected_warehouse = source_doc.rejected_warehouse.replace(source_company_abbr, target_company_abbr)

            fields = {
                "Purchase Invoice": {
                    "doctype": "Purchase Invoice",
                    "field_map": {"pi_ref": "name"},
                    "field_no_map": {"authority", "set_warehouse", "rejected_warehouse"}
                },
                "Purchase Invoice Item": {
                    "doctype": "Purchase Invoice Item",
                    "field_map": {
                        "rate": "rate",
                        "rate": "discounted_rate",
                        "qty": "qty",
                        "received_full_qty": "received_qty",
                        "rejected_full_qty": "rejected_qty",
                        "qty": "qty",
                        "received_real_qty": "received_full_qty",
                        "rejected_real_qty": "rejected_full_qty",
                        "purchase_receipt_docname": "purchase_receipt",
                        "purchase_receipt_childname": "pr_detail",
                        "po_docname": "purchase_order",
                        "po_childname": "po_detail",
                    },
                    "field_no_map": {"series", "expense_account"},
                    "postprocess": account_details,
                },
                "Purchase Taxes and Charges": {
                    "doctype": "Purchase Taxes and Charges",
                    "field_map": {}
                }
            }

            doclist = get_mapped_doc(
                "Purchase Invoice",
                source_name,
                fields,
                target_doc,
                set_target_values,
                ignore_permissions=ignore_permissions
            )
            return doclist

        # ✅ Only if Authorized
        if authority == "Authorized":
            existing_pi = frappe.db.exists("Purchase Invoice", {"pi_ref": doc.name})
            if existing_pi:
                continue

            pi = get_purchase_invoice_entry(doc.name)
            pi.naming_series = 'A' + str(doc.company_series) + doc.naming_series
            pi.company_series = doc.company_series
            pi.flags.ignore_permissions = True
            pi.save(ignore_permissions=True)
            doc.db_set('pi_ref', pi.name)

            created_invoices.append(pi.name)

    return created_invoices


@frappe.whitelist()
def create_test_purchase_invoice(docname):
    doc = frappe.get_doc("Purchase Invoice", docname)
    authority = frappe.db.get_value("Company", doc.company, "authority")
    def copy_tax_amount(source, target):
        for i, tax in enumerate(source.taxes):
            try:
                target.taxes[i].tax_amount = tax.tax_amount
            except IndexError:
                # Add a new row if not exists
                target.append("taxes", {
                    "tax_amount": tax.tax_amount
                })

    def get_purchase_invoice_entry(source_name, target_doc=None, ignore_permissions=True):
        def set_target_values(source, target):
            target_company = frappe.db.get_value("Company", source.company, "alternate_company")
            target.company = target_company
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")

            target.pi_ref = doc.name
            target.authority = "Unauthorized"
            target.update_stock = 1
            target.bill_no = doc.bill_no
            target.is_return = doc.is_return
            target.bill_date = doc.bill_date
            target.transporter = doc.transporter
            target.gst_transporter_id = doc.gst_transporter_id
            target.driver = doc.driver
            target.lr_no = doc.lr_no
            target.vehicle_no = doc. vehicle_no
            target.distance = doc.distance
            target.mode_of_transport = doc.mode_of_transport
            target.driver_name = doc.driver_name
            target.lr_date = doc.lr_date
            target.old_customers = doc.old_customers
            target.grand_total = doc.discounted_grand_total
            target.rounded_total = doc.discounted_rounded_total

            if source.cost_center:
                target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)
            if source.credit_to:
                target.credit_to = source.credit_to.replace(source_company_abbr, target_company_abbr)
            if source.taxes_and_charges:
                target.taxes_and_charges = None
            if source.taxes_and_charges_added:
                target.taxes_and_charges_added = source.taxes_and_charges_added
            if source.taxes:
                for index, tax in enumerate(source.taxes):
                    target.taxes[index].charge_type = "Actual"

                    # Safe handling for account_head
                    if tax.account_head:
                        target.taxes[index].account_head = tax.account_head.replace(source_company_abbr, target_company_abbr)
                    else:
                        target.taxes[index].account_head = None  # or set a default account

                    # Safe handling for cost_center
                    if tax.cost_center:
                        target.taxes[index].cost_center = tax.cost_center.replace(source_company_abbr, target_company_abbr)

                        if doc.amended_from:
                            name = frappe.db.get_value("Purchase Invoice", {"pi_ref": source.amended_from}, "name")
                            target.amended_from = name
            if doc.amended_from:
                name = frappe.db.get_value("Purchase Invoice", {"pi_ref": source.amended_from}, "name")
                target.amended_from = name

            target.set_missing_values()
            copy_tax_amount(source, target) 
        def account_details(source_doc, target_doc, source_parent):
            target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")

            doc_company = frappe.get_doc("Company", target_company)

            # target_doc.income_account = doc_company.default_income_account
            # if source_doc.income_account:
            # 	target_doc.income_account = source_doc.income_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.expense_account:
                target_doc.expense_account = source_doc.expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.deferred_expense_account:
                target_doc.deferred_expense_account = source_doc.deferred_expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.cost_center:
                target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)
            if source_doc.warehouse:
                target_doc.warehouse = source_doc.warehouse.replace(source_company_abbr, target_company_abbr)
            if source_doc.rejected_warehouse:
                target_doc.rejected_warehouse = source_doc.rejected_warehouse.replace(source_company_abbr, target_company_abbr)
            
        fields = {
            "Purchase Invoice": {
                "doctype": "Purchase Invoice",
                "field_map": {
                    "pi_ref": "name",
                    
                },
                "field_no_map": {
                    "authority",
                    "set_warehouse",
                    "rejected_warehouse"
                }
            },
            "Purchase Invoice Item": {
                "doctype": "Purchase Invoice Item",
                "field_map": {
                    "rate": "rate",
                    # "full_rate": "rate",
                    "qty": "qty",
                    "received_full_qty": "received_qty",
                    "rejected_full_qty": "rejected_qty",
                    "qty": "qty",
                    "received_real_qty": "received_full_qty",
                    "rejected_real_qty": "rejected_full_qty",
                    "purchase_receipt_docname": "purchase_receipt",
                    "purchase_receipt_childname": "pr_detail",
                    "po_docname": "purchase_order",
                    "po_childname": "po_detail",
                },
                "field_no_map": {
                    # "full_rate",
                    # "full_qty",
                    "series",
                    "expense_account"
                },
                "postprocess": account_details,
            },
            "Purchase Taxes and Charges": {
                "doctype": "Purchase Taxes and Charges",
                "field_map": {}  # We skip direct mapping and handle tax_amount manually
            }
        }

        doclist = get_mapped_doc(
            "Purchase Invoice",
            source_name,
            fields,
            target_doc,
            set_target_values,
            ignore_permissions=ignore_permissions
        )

        return doclist

    if authority == "Authorized":
        # ✅ Check if already created
        existing_pi = frappe.db.exists("Purchase Invoice", {"pi_ref": doc.name})
        if existing_pi:
            frappe.throw(f"Purchase Invoice {existing_pi} already created for this Purchase Invoice: {doc.name}")

        pi = get_purchase_invoice_entry(doc.name)
        pi.naming_series = 'A' + str(doc.company_series) + doc.naming_series
        pi.company_series = doc.company_series
        pi.flags.ignore_permissions = True
        pi.save(ignore_permissions=True)
        doc.db_set('pi_ref', pi.name)
        return pi.name


# @frappe.whitelist()
# def unlink_and_cancel_invoice(pi_name):
#     pi = frappe.get_doc("Purchase Invoice", pi_name)

#     if pi.authority == "Unauthorized":
#         doc = frappe.get_doc("Purchase Invoice",pi.pi_ref)
#         doc.db_set("pi_ref",None)
#         pi.db_set("pi_ref",None)


# @frappe.whitelist()
# def force_delete_purchase_invoice(invoice_name):
#     if not frappe.db.exists("Purchase Invoice", invoice_name):
#         return f"⚠️ Purchase Invoice {invoice_name} not found, skipping..."

#     pi = frappe.get_doc("Purchase Invoice", invoice_name)

#     # --- Cancel Purchase Invoice if submitted ---
#     if pi.docstatus == 1:
#         pi.cancel()
#         frappe.db.commit()
#         frappe.msgprint(f"Cancelled Purchase Invoice: {invoice_name}")

#     # --- Delete all related GL Entries ---
#     frappe.db.sql("DELETE FROM `tabGL Entry` WHERE voucher_no=%s", invoice_name)

#     # --- Force Delete Purchase Invoice ---
#     frappe.db.sql("DELETE FROM `tabPurchase Invoice` WHERE name=%s", invoice_name)

#     frappe.db.commit()
#     return f"✅ Force deleted Purchase Invoice {invoice_name} and its GL Entries."