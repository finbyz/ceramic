import frappe, erpnext, json
from frappe import _, scrub
from frappe.model.mapper import get_mapped_doc
from frappe.utils import flt, comma_or, nowdate, getdate,date_diff
from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_bank_cash_account
from erpnext.accounts.doctype.payment_entry.payment_entry import get_party_details #, get_negative_outstanding_invoices , get_orders_to_be_billed
from erpnext.setup.utils import get_exchange_rate
from erpnext.accounts.utils import update_reference_in_payment_entry
from erpnext.accounts.utils import reconcile_against_document,get_account_currency, get_held_invoices # ,get_outstanding_invoices
from erpnext.controllers.accounts_controller import AccountsController, get_supplier_block_status
from six import string_types, iteritems
from ceramic.api import naming_series_name, get_fiscal
import datetime


def validate(self,method):
    if self.authority == "Unauthorized" and not self.pe_ref and self.mode_of_payment not in ['Shroff / Hawala', 'Cash']:
        frappe.throw(f"You can not select mode of payment other than Cash or Shroff / Hawala. for company {self.company}")
    get_sales_person(self)
    for item in self.references:
        if self.payment_type == "Pay":
            if item.reference_doctype == 'Purchase Invoice':
                item.ref_invoice = frappe.db.get_value("Purchase Invoice", item.reference_name, 'pi_ref')
        
        if self.payment_type == "Receive":
            if item.reference_doctype == 'Sales Invoice':
                item.ref_invoice = frappe.db.get_value("Sales Invoice", item.reference_name, 'si_ref')
    
    if not self.primary_customer and self.party_type == "Customer":
        self.primary_customer = self.party
    set_status(self)

def before_namming(self , method):
    authority = frappe.db.get_value("Company", self.company, "authority")

    if authority == "Authorized":
        name = self.naming_series
        date = self.posting_date
        company_series = self.company_series

        if not date:
            date = datetime.date.today()
    
        fiscal = get_fiscal(date)
        
        name = naming_series_name(name, fiscal, company_series)
        
        check = frappe.db.get_value('Series', name, 'current', order_by="name")
        
        if check == 0:
            self.series_value = 1
        elif check == None:
            frappe.db.sql(f"insert into tabSeries (name, current) values ('{name}', 0)")
            self.series_value = 1
        else:
            self.series_value = int(frappe.db.get_value('Series', name, 'current', order_by="name")) + 1
def on_update_after_submit(self, method):
    # if self.pe_ref:
    # 	frappe.db.set_value("Payment Entry", self.pe_ref, 'primary_customer', self.primary_customer)
    update_payment_entries(self)
    reconcile_customer_credit_points(self)
    # if self.authority == "Unauthorized":
    # 	self.make_gl_entries(cancel=1)
    # 	self.make_gl_entries(cancel=0)	
    
def update_payment_entries(self):
    authority = frappe.db.get_value("Company", self.company, 'authority')
    
    if authority == "Unauthorized" and not self.pe_ref:
        for item in self.references:
            if item.reference_doctype == "Sales Invoice":
                pay_amount_left = real_difference_amount = frappe.db.get_value("Sales Invoice", item.reference_name, 'real_difference_amount')
                allocated_amount = frappe.get_value("Payment Entry Reference", {'reference_name': item.reference_name, 'docstatus': 1}, "sum(allocated_amount)")
                diff_value = pay_amount_left - allocated_amount
                if diff_value > real_difference_amount:
                    frappe.throw("Allocated Amount Cannot be Greater Than Difference Amount {}".format(diff_value))
                else:
                    frappe.db.set_value("Sales Invoice", item.reference_name, 'pay_amount_left', diff_value)
            
            if item.reference_doctype == "Purchase Invoice":
                pay_amount_left = real_difference_amount = frappe.db.get_value("Purchase Invoice", item.reference_name, 'real_difference_amount')
                allocated_amount = frappe.get_value("Payment Entry Reference", {'reference_name': item.reference_name, 'docstatus': 1}, "sum(allocated_amount)")
                diff_value = pay_amount_left - allocated_amount
                
                if diff_value > real_difference_amount:
                    frappe.throw("Allocated Amount Cannot be Greater Than Difference Amount {}".format(diff_value))
                else:
                    frappe.db.set_value("Purchase Invoice", item.reference_name, 'pay_amount_left', diff_value)


    if self.pe_ref and not self.get('dont_replicate') and authority == "Authorized":
        payment_doc = frappe.get_doc("Payment Entry", self.pe_ref)
        payment_doc.dont_replicate = 1
        # payment_doc.db_set('primary_customer',self.primary_customer)
        payment_doc_reference_list = [x.reference_name for x in payment_doc.references]

        for idx, row in enumerate(self.references):
            if row.reference_doctype != "Journal Entry" and self.paid_from_account_currency == 'INR' and self.paid_from_account_currency == 'INR':
                ref_field = "pi_ref" if row.reference_doctype == 'Purchase Invoice' else 'si_ref'
                row.against_voucher = frappe.db.get_value(row.reference_doctype, row.reference_name, ref_field)
                row.voucher_detail_no = None
                row.difference_amount = 0
                row.difference_account = None
                if row.against_voucher and row.against_voucher not in payment_doc_reference_list:
                    row.against_voucher_type = row.reference_doctype
                    row.grand_total = row.total_amount
                    update_reference_in_payment_entry(row, payment_doc)
                    
                    # ref_doc = frappe.get_doc(row.reference_doctype, row.reference_name)
                    # ref_doc.delink_advance_entries(payment_doc.name)

                    
                    # payment_doc.make_gl_entries(cancel=1)
                    # payment_doc.make_gl_entries(cancel=0)	

                    # if payment_doc.get('transaction_status'):
                    #     frappe.db.sql(f"""
                    #         update 
                    #             `tabGL Entry` as gle
                    #         SET
                    #             gle.transaction_status = '{payment_doc.transaction_status}'
                    #         where
                    #             gle.is_cancelled = 0 and gle.party_type in ('Customer','Supplier') and gle.party is not null
                    #             and gle.voucher_type = '{payment_doc.doctype}' and gle.voucher_no = '{payment_doc.name}'
                    #     """)

def on_submit(self, method):
    """On Submit Custom Function for Payment Entry"""
    if not self.dont_replicate and frappe.db.get_single_value("Data Sync Setting", "sync_enabled"):
        create_payment_entry(self)
    set_status(self)
    validation_for_pe(self,method)
    customer_credit_points(self, method)
    
def validation_for_pe(self,method):
    if self.authority == "Unauthorized" and self.party_type == "Customer" and self.primary_customer:
        if self.party != self.primary_customer:
            frappe.throw(f"Party and Primary Customer Must be Same")

        
def on_cancel(self, method):
    
    """On Cancel Custom Function for Payment Entry"""
    cancel_payment_entry(self)
    validate_primary_customer_payment_entry(self)
    set_status(self)
    


def before_cancel(self, method):
    cancel_customer_credit_points(self, method)

def on_trash(self, method):
    """On Delete Custom Function for Payment Entry"""
    delete_payment_entry(self)


def create_payment_entry(self):
    """Function to create Payment Entry

    This function is use to create Payment Entry from 
    one company to another company if company is authorized.

    Args:
        self (obj): The submited payment entry object
    """
    
    def get_payment_entry(source_name, target_doc=None, ignore_permissions= True):
        def set_missing_values(source, target):
            target_company = frappe.db.get_value("Company", source.company, "alternate_company")
            target.company = target_company
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")

            target.set_posting_time = 1
            target.pe_ref = source.name
            if target.payment_type == "Pay":
                # if target.mode_of_payment:
                # 	target.paid_from = get_bank_cash_account(target.mode_of_payment, target.company)['account']
                # else:
                target.paid_from = source.paid_from.replace(source_company_abbr, target_company_abbr)
                party_details = get_party_details(target.company, target.party_type, target.party, target.posting_date)
                target.paid_to = party_details['party_account']
                target.paid_to_account_currency = party_details['party_account_currency']
                target.paid_to_account_balance = party_details['account_balance']
            
            elif target.payment_type == "Receive":
                # if target.mode_of_payment:
                # 	target.paid_to = get_bank_cash_account(target.mode_of_payment, target.company)['account']
                # else:
                target.paid_to = source.paid_to.replace(source_company_abbr, target_company_abbr)
                party_details = get_party_details(target.company, target.party_type, target.party, target.posting_date)
                target.paid_from = party_details['party_account']
                target.paid_from_account_currency = party_details['party_account_currency']
                target.paid_from_account_balance = party_details['account_balance']
            else:
                target.paid_from = source.paid_from.replace(source_company_abbr, target_company_abbr)
                target.paid_to = source.paid_to.replace(source_company_abbr, target_company_abbr)
            
            if source.deductions:
                for index, i in enumerate(source.deductions):
                    # target.deductions[index].account.replace(source_company_abbr, target_company_abbr)
                    # target.deductions[index].cost_center.replace(source_company_abbr, target_company_abbr)
                    source_cost_center = target.deductions[index].cost_center
                    target_cost_center = source_cost_center.replace(source_company_abbr, target_company_abbr)
                    target.deductions[index].cost_center = target_cost_center

                    source_account = target.deductions[index].account
                    target_account = source_account.replace(source_company_abbr, target_company_abbr)
                    target.deductions[index].account = target_account

            if self.amended_from:
                target.amended_from = frappe.db.get_value("Payment Entry", self.amended_from, "pe_ref")			

        def payment_ref(source_doc, target_doc, source_parent):
            reference_name = source_doc.reference_name
            if source_parent.payment_type == 'Pay':
                if source_doc.reference_doctype == 'Purchase Invoice':

                    target_doc.reference_name = frappe.db.get_value("Purchase Invoice", reference_name, 'pi_ref')
                    target_doc.total_amount = frappe.db.get_value("Purchase Invoice", target_doc.reference_name, 'rounded_total') or frappe.db.get_value("Purchase Invoice", target_doc.reference_name, 'total')
                    target_doc.outstanding_amount = frappe.db.get_value("Purchase Invoice", target_doc.reference_name, 'outstanding_amount')
                    target_allocated_amount = min(target_doc.outstanding_amount - (frappe.db.get_value("Purchase Invoice", target_doc.reference_name, 'pay_amount_left')), source_doc.allocated_amount)
                    
                    if target_allocated_amount > target_doc.outstanding_amount:
                        target_allocated_amount = target_doc.outstanding_amount
                    
                    target_doc.allocated_amount = target_allocated_amount

            if source_parent.payment_type == 'Receive':
                if frappe.db.get_value("Data Sync Setting", "Data Sync Setting", "sync_enabled"):
                    if source_doc.reference_doctype == 'Sales Invoice':
                        target_doc.reference_name = frappe.db.get_value("Sales Invoice", reference_name, 'si_ref')
                        target_doc.total_amount = frappe.db.get_value("Sales Invoice", target_doc.reference_name, 'rounded_total') or frappe.db.get_value("Sales Invoice", target_doc.reference_name, 'total')
                        target_doc.outstanding_amount = frappe.db.get_value("Sales Invoice", target_doc.reference_name, 'outstanding_amount')
                        target_allocated_amount = min(target_doc.outstanding_amount - (frappe.db.get_value("Sales Invoice", target_doc.reference_name, 'pay_amount_left')), source_doc.allocated_amount)
                        if target_allocated_amount > target_doc.outstanding_amount:
                            target_allocated_amount = target_doc.outstanding_amount

                        target_doc.allocated_amount = target_allocated_amount

        fields = {
            "Payment Entry": {
                "doctype": "Payment Entry",
                "field_map": {
                    'primary_customer':'party'
                },
                "field_no_map": {
                    "party_balance",
                    "paid_to_account_balance",
                    "status",
                    "letter_head",
                    "print_heading",
                    "bank",
                    "remarks",
                    "bank_account_no",
                    "authority",
                    "pe_ref",
                    "series_value"
                },
            },
            "Payment Entry Reference": {
                "doctype": "Payment Entry Reference",
                "field_map": {},
                "field_no_map": {},
                "postprocess": payment_ref,
                "condition": lambda doc: doc.ref_invoice
            }
        }

        doclist = get_mapped_doc(
            "Payment Entry",
            source_name,
            fields,
            target_doc,
            set_missing_values,
            ignore_permissions=ignore_permissions
        )
        
        return doclist
    
    # getting authority of company
    authority = frappe.db.get_value("Company", self.company, "authority")

    if authority == "Authorized":
        pe = get_payment_entry(self.name)
        pe.naming_series = 'A' + str(self.company_series) + pe.naming_series
        if self.mode_of_payment!="Cash":
           pe.custom_remarks=1
           pe.remarks=self.party_name
        # pe.series_value = self.series_value
        pe.save(ignore_permissions= True)
        self.db_set('pe_ref', pe.name) 
        pe.submit()

    
    if authority == "Unauthorized":
        # get_authorized=frappe.get_doc("Payment Entry",self.pe_ref)
        # if get_authorized.mode_of_payment!="Cash":
        #     self.db_set('custom_remarks',1)
        #     self.db_set('remarks',get_authorized.party_name)
            # frappe.throw(str(self.remarks))
        if not self.pe_ref:
            for item in self.references:
                if item.reference_doctype == "Sales Invoice":
                    diff_value = frappe.db.get_value("Sales Invoice", item.reference_name, 'pay_amount_left')

                    if item.allocated_amount > diff_value:
                        frappe.throw("Allocated Amount Cannot be Greater Than Difference Amount {}".format(diff_value))
                    else:
                        frappe.db.set_value("Sales Invoice", item.reference_name, 'pay_amount_left', diff_value - item.allocated_amount)
                
                if item.reference_doctype == "Purchase Invoice":
                    diff_value = frappe.db.get_value("Purchase Invoice", item.reference_name, 'pay_amount_left')

                    if item.allocated_amount > diff_value:
                        frappe.throw("Allocated Amount Cannot be Greater Than Difference Amount {}".format(diff_value))
                    else:
                        frappe.db.set_value("Purchase Invoice", item.reference_name, 'pay_amount_left', diff_value - item.allocated_amount)


def validate_primary_customer_payment_entry(self):
    if self.reference_doctype == "Primary Customer Payment" and self.reference_docname and not self.get('cancel_it'):
        frappe.throw(_("Please cancel {0} before cancelling the payment entry".format(self.reference_docname)))

# Cancel Invoice on Cancel
def cancel_payment_entry(self):
    if self.pe_ref:
        pe = frappe.get_doc("Payment Entry", {'pe_ref':self.name})
    else:
        pe = None
    authority = frappe.get_value("Company", self.company, 'authority')
    if authority == "Unauthorized":
        if not self.pe_ref:
            for item in self.references:
                if item.reference_doctype == "Sales Invoice":
                    diff_value = frappe.db.get_value("Sales Invoice", item.reference_name, 'pay_amount_left')

                    frappe.db.set_value("Sales Invoice", item.reference_name, 'pay_amount_left', diff_value + item.allocated_amount)
                
                if item.reference_doctype == "Purchase Invoice":
                    diff_value = frappe.db.get_value("Purchase Invoice", item.reference_name, 'pay_amount_left')

                    frappe.db.set_value("Purchase Invoice", item.reference_name, 'pay_amount_left', diff_value + item.allocated_amount)


    if pe:
        if pe.docstatus == 1:
            pe.flags.ignore_permissions = True
            try:
                pe.cancel()
            except Exception as e:
                frappe.db.rollback()
                frappe.throw(e)
    
    

def delete_payment_entry(self):
    ref_name = self.pe_ref
    try:
        frappe.db.set_value("Payment Entry", self.name, 'pe_ref', '')    
        frappe.db.set_value("Payment Entry", ref_name, 'pe_ref', '')
        frappe.delete_doc("Payment Entry", ref_name, force = 1)
    except Exception as e:
        frappe.db.rollback()
        frappe.throw(e)
    

def get_sales_person(self):
    for row in self.references:
        if row.reference_doctype == "Sales Invoice":
            row.sales_person = frappe.db.get_value(row.reference_doctype,row.reference_name,'sales_partner')

@frappe.whitelist()
def get_outstanding_reference_document(args):

    if isinstance(args, string_types):
        args = json.loads(args)

    if args.get('party_type') == 'Member':
        return

    # confirm that Supplier is not blocked
    if args.get('party_type') == 'Supplier':
        supplier_status = get_supplier_block_status(args['party'])
        if supplier_status['on_hold']:
            if supplier_status['hold_type'] == 'All':
                return []
            elif supplier_status['hold_type'] == 'Payments':
                if not supplier_status['release_date'] or getdate(nowdate()) <= supplier_status['release_date']:
                    return []

    party_account_currency = get_account_currency(args.get("party_account"))
    company_currency = frappe.get_cached_value('Company',  args.get("company"),  "default_currency")

    # Get negative outstanding sales /purchase invoices
    negative_outstanding_invoices = []
    if args.get("party_type") not in ["Student", "Employee"] and not args.get("voucher_no"):
        negative_outstanding_invoices = get_negative_outstanding_invoices(args.get("party_type"), args.get("party"),
            args.get("party_account"), args.get("company"), party_account_currency, company_currency, args.get("primary_customer"))
    # Get positive outstanding sales /purchase invoices/ Fees
    condition = ""
    if args.get("voucher_type") and args.get("voucher_no"):
        condition = " and voucher_type={0} and voucher_no={1}"\
            .format(frappe.db.escape(args["voucher_type"]), frappe.db.escape(args["voucher_no"]))

    # Add cost center condition
    if args.get("cost_center"):
        condition += " and cost_center='%s'" % args.get("cost_center")

    date_fields_dict = {
        'posting_date': ['from_posting_date', 'to_posting_date'],
        'due_date': ['from_due_date', 'to_due_date']
    }

    for fieldname, date_fields in date_fields_dict.items():
        if args.get(date_fields[0]) and args.get(date_fields[1]):
            condition += " and {0} between '{1}' and '{2}'".format(fieldname,
                args.get(date_fields[0]), args.get(date_fields[1]))

    if args.get("company"):
        condition += " and company = {0}".format(frappe.db.escape(args.get("company")))

    outstanding_invoices = get_outstanding_invoices(args.get("party_type"), args.get("party"),
        args.get("party_account"), args.get("primary_customer"), filters=args, condition=condition)
    for d in outstanding_invoices:
        d["exchange_rate"] = 1
        if party_account_currency != company_currency:
            if d.voucher_type in ("Sales Invoice", "Purchase Invoice", "Expense Claim"):
                d["exchange_rate"] = frappe.db.get_value(d.voucher_type, d.voucher_no, "conversion_rate")
            elif d.voucher_type == "Journal Entry":
                d["exchange_rate"] = get_exchange_rate(
                    party_account_currency,	company_currency, d.posting_date
                )
        if d.voucher_type in ("Purchase Invoice"):
            d["bill_no"] = frappe.db.get_value(d.voucher_type, d.voucher_no, "bill_no")

    # Get all SO / PO which are not fully billed or aginst which full advance not paid
    orders_to_be_billed = []
    if (args.get("party_type") != "Student"):
        orders_to_be_billed =  get_orders_to_be_billed(args.get("posting_date"),args.get("party_type"),
            args.get("party"), args.get("company"), party_account_currency, company_currency, args.get("primary_customer"), filters=args)
    data = negative_outstanding_invoices + outstanding_invoices + orders_to_be_billed

    if not data:
        frappe.msgprint(_("No outstanding invoices found for the {0} {1} which qualify the filters you have specified.")
            .format(args.get("party_type").lower(), frappe.bold(args.get("party"))))

    return data


def get_orders_to_be_billed(posting_date, party_type, party,
    company, party_account_currency, company_currency, primary_customer=None, cost_center=None, filters=None):
    if party_type == "Customer":
        voucher_type = 'Sales Order'
    elif party_type == "Supplier":
        voucher_type = 'Purchase Order'
    elif party_type == "Employee":
        voucher_type = None

    # Add cost center condition
    if voucher_type:
        doc = frappe.get_doc({"doctype": voucher_type})
        condition = ""
        select_condition = ""
        if doc and hasattr(doc, 'cost_center'):
            condition += " and cost_center='%s'" % cost_center
        if primary_customer and hasattr(doc, 'primary_customer'):
            select_condition += ", primary_customer"
            condition += " and primary_customer='%s'" % primary_customer

    orders = []
    if voucher_type:
        if party_account_currency == company_currency:
            grand_total_field = "base_grand_total"
            rounded_total_field = "base_rounded_total"
        else:
            grand_total_field = "grand_total"
            rounded_total_field = "rounded_total"

        orders = frappe.db.sql("""
            select
                name as voucher_no,
                if({rounded_total_field}, {rounded_total_field}, {grand_total_field}) as invoice_amount,
                (if({rounded_total_field}, {rounded_total_field}, {grand_total_field}) - advance_paid) as outstanding_amount,
                transaction_date as posting_date {select_condition}
            from
                `tab{voucher_type}`
            where
                {party_type} = %s
                and docstatus = 1
                and company = %s
                and ifnull(status, "") != "Closed"
                and if({rounded_total_field}, {rounded_total_field}, {grand_total_field}) > advance_paid
                and abs(100 - per_billed) > 0.01
                {condition}
            order by
                transaction_date, name
        """.format(**{
            "select_condition": select_condition,
            "rounded_total_field": rounded_total_field,
            "grand_total_field": grand_total_field,
            "voucher_type": voucher_type,
            "party_type": scrub(party_type),
            "condition": condition
        }), (party, company), as_dict=True)

    order_list = []
    for d in orders:
        if not (flt(d.outstanding_amount) >= flt(filters.get("outstanding_amt_greater_than"))
            and flt(d.outstanding_amount) <= flt(filters.get("outstanding_amt_less_than"))):
            continue

        d["voucher_type"] = voucher_type
        # This assumes that the exchange rate required is the one in the SO
        d["exchange_rate"] = get_exchange_rate(party_account_currency, company_currency, posting_date)
        order_list.append(d)

    return order_list

def get_negative_outstanding_invoices(party_type, party, party_account,
    company, party_account_currency, company_currency, primary_customer=None, cost_center=None):
    voucher_type = "Sales Invoice" if party_type == "Customer" else "Purchase Invoice"
    supplier_condition = ""
    if voucher_type:
        doc = frappe.get_doc({"doctype": voucher_type})
        select_condition = ""
        if primary_customer and hasattr(doc, 'primary_customer'):
            select_condition += ", primary_customer"
            supplier_condition += " and primary_customer='%s'" % primary_customer

    if voucher_type == "Purchase Invoice":
        supplier_condition += "and (release_date is null or release_date <= CURDATE())"
    if party_account_currency == company_currency:
        grand_total_field = "base_grand_total"
        rounded_total_field = "base_rounded_total"
    else:
        grand_total_field = "grand_total"
        rounded_total_field = "rounded_total"

    return frappe.db.sql("""
        select
            "{voucher_type}" as voucher_type, name as voucher_no,
            if({rounded_total_field}, {rounded_total_field}, {grand_total_field}) as invoice_amount,
            outstanding_amount, posting_date,
            due_date, conversion_rate as exchange_rate {select_condition}
        from
            `tab{voucher_type}`
        where
            {party_type} = %s and {party_account} = %s and docstatus = 1 and
            company = %s and outstanding_amount < 0
            {supplier_condition}
        order by
            posting_date, name
        """.format(**{
            "select_condition":select_condition,
            "supplier_condition": supplier_condition,
            "rounded_total_field": rounded_total_field,
            "grand_total_field": grand_total_field,
            "voucher_type": voucher_type,
            "party_type": scrub(party_type),
            "party_account": "debit_to" if party_type == "Customer" else "credit_to",
            "cost_center": cost_center
        }), (party, party_account, company), as_dict=True)

def get_outstanding_invoices(party_type, party, account, primary_customer=None, condition=None, filters=None):
    outstanding_invoices = []
    precision = frappe.get_precision("Sales Invoice", "outstanding_amount") or 2

    if account:
        root_type, account_type = frappe.get_cached_value("Account", account, ["root_type", "account_type"])
        party_account_type = "Receivable" if root_type == "Asset" else "Payable"
        party_account_type = account_type or party_account_type
    else:
        party_account_type = erpnext.get_party_account_type(party_type)

    if party_account_type == 'Receivable':
        dr_or_cr = "debit_in_account_currency - credit_in_account_currency"
        payment_dr_or_cr = "credit_in_account_currency - debit_in_account_currency"
    else:
        dr_or_cr = "credit_in_account_currency - debit_in_account_currency"
        payment_dr_or_cr = "debit_in_account_currency - credit_in_account_currency"

    held_invoices = get_held_invoices(party_type, party)

    invoice_list = frappe.db.sql("""
        select
            voucher_no, voucher_type, posting_date, due_date,
            ifnull(sum({dr_or_cr}), 0) as invoice_amount,
            account_currency as currency
        from
            `tabGL Entry`
        where
            is_cancelled = 0 and party_type = %(party_type)s and party = %(party)s
            and account = %(account)s and {dr_or_cr} > 0
            {condition}
            and ((voucher_type = 'Journal Entry'
                    and (against_voucher = '' or against_voucher is null))
                or (voucher_type not in ('Journal Entry', 'Payment Entry')))
        group by voucher_type, voucher_no
        order by posting_date, name""".format(
            dr_or_cr=dr_or_cr,
            condition=condition or ""
        ), {
            "party_type": party_type,
            "party": party,
            "account": account,
        }, as_dict=True)

    payment_entries = frappe.db.sql("""
        select against_voucher_type, against_voucher,
            ifnull(sum({payment_dr_or_cr}), 0) as payment_amount
        from `tabGL Entry`
        where is_cancelled = 0 and party_type = %(party_type)s and party = %(party)s
            and account = %(account)s
            and {payment_dr_or_cr} > 0
            and against_voucher is not null and against_voucher != ''
        group by against_voucher_type, against_voucher
    """.format(payment_dr_or_cr=payment_dr_or_cr), {
        "party_type": party_type,
        "party": party,
        "account": account
    }, as_dict=True)

    pe_map = frappe._dict()
    for d in payment_entries:
            pe_map.setdefault((d.against_voucher_type, d.against_voucher), d.payment_amount)

    for d in invoice_list:
        doc = frappe.get_doc({"doctype": d.voucher_type})
        if hasattr(doc, 'primary_customer'):
            primary_customer_value = frappe.db.get_value(d.voucher_type,d.voucher_no,"primary_customer")
        else:
            primary_customer_value = ''
        payment_amount = pe_map.get((d.voucher_type, d.voucher_no), 0)
        outstanding_amount = flt(d.invoice_amount - payment_amount, precision)
        if outstanding_amount > 0.5 / (10**precision):
            if (filters and filters.get("outstanding_amt_greater_than") and
                not (outstanding_amount >= filters.get("outstanding_amt_greater_than") and
                outstanding_amount <= filters.get("outstanding_amt_less_than"))):
                continue

            if not d.voucher_type == "Purchase Invoice" or d.voucher_no not in held_invoices:
                doc = frappe.get_doc(d.voucher_type,d.voucher_no)
                if not hasattr(doc, 'primary_customer') or not primary_customer:
                    outstanding_invoices.append(
                        frappe._dict({
                            'voucher_no': d.voucher_no,
                            'voucher_type': d.voucher_type,
                            'posting_date': d.posting_date,
                            'primary_customer': primary_customer_value,
                            'invoice_amount': flt(d.invoice_amount),
                            'payment_amount': payment_amount,
                            'outstanding_amount': outstanding_amount,
                            'due_date': d.due_date,
                            'currency': d.currency
                        })
                    )
                elif primary_customer == primary_customer_value:
                    outstanding_invoices.append(
                        frappe._dict({
                            'voucher_no': d.voucher_no,
                            'voucher_type': d.voucher_type,
                            'posting_date': d.posting_date,
                            'primary_customer': primary_customer_value,
                            'invoice_amount': flt(d.invoice_amount),
                            'payment_amount': payment_amount,
                            'outstanding_amount': outstanding_amount,
                            'due_date': d.due_date,
                            'currency': d.currency
                        })
                    )
    outstanding_invoices = sorted(outstanding_invoices, key=lambda k: k['due_date'] or getdate(nowdate()))
    return outstanding_invoices

def set_status(self):
        if self.docstatus == 2:
            self.status = 'Cancelled'
            self.db_set("status","Cancelled")
        elif self.docstatus == 1:
            self.status = 'Submitted'
            self.db_set("status","Submitted")
        else:
            self.status = 'Draft'
            self.db_set("status","Draft")


# @frappe.whitelist()
# def unallocate_payment(child_doc_name,parent_doc_name,reference_doctype,reference_name,adv_adj=False, update_outstanding="Yes"):
# # def unallocate_payment(child_doc_name,parent_doc_name,reference_doctype,reference_name):
#     try:
#         if reference_doctype in ['Sales Invoice','Purchase Invoice']:
#             doc = frappe.get_doc("Payment Entry",parent_doc_name)
#             gl_map = doc.build_gl_map()
#             create_payment_ledger_entry(gl_map, cancel = 1, adv_adj = adv_adj)
#             frappe.db.sql(f"delete from `tabPayment Entry Reference` where name = '{child_doc_name}'")
#             doc = frappe.get_doc("Payment Entry",parent_doc_name)
#             doc.set_amounts()
#             doc.db_update()
#             gl_map = doc.build_gl_map()
#             create_payment_ledger_entry(gl_map, cancel = 0, adv_adj = adv_adj)

#             # doc.make_gl_entries(cancel=1)
#             # doc.make_gl_entries(cancel=0)	
            
#             # make_reverse_gl_entries()

#             authority = frappe.get_value("Company", doc.company, 'authority')
#             if authority == "Unauthorized" and not doc.pe_ref:
#                 diff_value = frappe.db.get_value(reference_doctype, reference_name, 'pay_amount_left')
#                 frappe.db.set_value(reference_doctype, reference_name, 'pay_amount_left', diff_value + deleted_row[0].allocated_amount)

#             if doc.pe_ref:
#                 ref_field = "si_ref" if reference_doctype == 'Sales Invoice' else 'pi_ref'
#                 ref_field_voucher = frappe.db.get_value(reference_doctype, reference_name, ref_field)
#                 if ref_field_voucher:
#                     ref_child_name= frappe.db.get_value("Payment Entry Reference",{'reference_name': ref_field_voucher, 'parent':doc.pe_ref, 'docstatus': 1},'name')
#                     if ref_child_name:
#                         unallocate_payment(ref_child_name, doc.pe_ref, reference_doctype, ref_field_voucher, adv_adj, update_outstanding)

#             # update_outstanding_amt(
#             #     doc.paid_from if doc.payment_type == "Receive" else doc.paid_to,
#             #     doc.party_type,
#             #     doc.party,
#             #     reference_doctype,
#             #     reference_name
#             # )

#             ref_doc = frappe.get_doc(reference_doctype, reference_name)
#             ref_doc.delink_advance_entries(doc.name)


#             return "Payment Unallocated Successfully"
#         else:
#             return "Not able to Unallocate the Payment"
#     except:
#         frappe.throw(str(frappe.get_traceback()))

# def unallocate_payment(child_doc_name,parent_doc_name,reference_doctype,reference_name):
#     if reference_doctype in ['Sales Invoice','Purchase Invoice']:

#         deleted_row = frappe.db.sql(f"select allocated_amount from `tabPayment Entry Reference` where name = '{child_doc_name}'",as_dict=True)

#         frappe.db.sql(f"delete from `tabPayment Entry Reference` where name = '{child_doc_name}'")

#         frappe.flags.ignore_party_validation = True

#         doc = frappe.get_doc("Payment Entry",parent_doc_name)
#         doc.set_amounts()
#         doc.db_update()
#         doc.make_gl_entries(cancel=1)
#         doc.make_gl_entries(cancel=0)	
        
#         frappe.flags.ignore_party_validation = False

#         authority = frappe.get_value("Company", doc.company, 'authority')
#         if authority == "Unauthorized" and not doc.pe_ref:
#             diff_value = frappe.db.get_value(reference_doctype, reference_name, 'pay_amount_left')
#             frappe.db.set_value(reference_doctype, reference_name, 'pay_amount_left', diff_value + deleted_row[0].allocated_amount)

#         if doc.pe_ref:
#             ref_field = "si_ref" if reference_doctype == 'Sales Invoice' else 'pi_ref'
#             ref_field_voucher = frappe.db.get_value(reference_doctype, reference_name, ref_field)
#             if ref_field_voucher:
#                 ref_child_name= frappe.db.get_value("Payment Entry Reference",{'reference_name': ref_field_voucher, 'parent':doc.pe_ref, 'docstatus': 1},'name')
#                 if ref_child_name:
#                     unallocate_payment(ref_child_name, doc.pe_ref, reference_doctype, ref_field_voucher)


#         update_outstanding_amt(
#             doc.paid_from if doc.payment_type == "Receive" else doc.paid_to,
#             doc.party_type,
#             doc.party,
#             reference_doctype,
#             reference_name
#         )

#         ref_doc = frappe.get_doc(reference_doctype, reference_name)
#         ref_doc.delink_advance_entries(doc.name)


#         return "Payment Unallocated Successfully"
#     else:
#         return "Not able to Unallocate the Payment"
    
from erpnext.accounts.utils import create_payment_ledger_entry
def update_outstanding_amt(account, party_type, party, against_voucher_type, against_voucher):
    if party_type and party:
        party_condition = " and party_type={0} and party={1}"\
            .format(frappe.db.escape(party_type), frappe.db.escape(party))
    else:
        party_condition = ""

    if against_voucher_type == "Sales Invoice":
        party_account = frappe.db.get_value(against_voucher_type, against_voucher, "debit_to")
        account_condition = "and account in ({0}, {1})".format(frappe.db.escape(account), frappe.db.escape(party_account))
    else:
        account_condition = " and account = {0}".format(frappe.db.escape(account))

    # get final outstanding amt
    bal = flt(frappe.db.sql("""
        select sum(debit_in_account_currency) - sum(credit_in_account_currency)
        from `tabGL Entry`
        where is_cancelled = 0 and against_voucher_type=%s and against_voucher=%s
        and voucher_type != 'Invoice Discounting'
        {0} {1}""".format(party_condition, account_condition),
        (against_voucher_type, against_voucher))[0][0] or 0.0)

    if against_voucher_type == 'Purchase Invoice':
        bal = -bal

    if against_voucher_type in ["Sales Invoice", "Purchase Invoice"]:
        ref_doc = frappe.get_doc(against_voucher_type, against_voucher)

        # Didn't use db_set for optimisation purpose
        ref_doc.outstanding_amount = bal
        frappe.db.set_value(against_voucher_type, against_voucher, 'outstanding_amount', bal)

        ref_doc.set_status(update=True)

def cancel_customer_credit_points(self, method):
    credit_point_docs = frappe.get_all(
        "Customer Credit Points",
        filters={
            "voucher_type": self.doctype,
            "voucher_no": self.name
        },
        pluck="name"
    )

    for cc_name in credit_point_docs:
        try:
            cc_doc = frappe.get_doc("Customer Credit Points", cc_name)
            if cc_doc.docstatus == 1:
                cc_doc.cancel()
                cc_doc.delete()
        except Exception as e:
            frappe.log_error(f"Error cancelling Customer Credit Points {cc_name}: {str(e)}")

    if credit_point_docs:
        frappe.msgprint("❌ Linked Customer Credit Points entries have been cancelled.")


# def get_discount_percent(days_between, discount_slabs, fallback_discount=None):
#     for slab in discount_slabs:
#         if days_between <= int(slab.days_in_range or 0):
#             return float(slab.discount or 0)
#     return float(fallback_discount or 0)


# def customer_credit_points(doc, method):
#     settings = frappe.get_single("Customer Credit Points Setting")
#     if not settings.enable_credit_points_calculation:
#         return

#     discount_slabs = sorted(
#         settings.payment_entry_based_discount_days_count,
#         key=lambda d: int(d.days_in_range or 0)
#     )

#     payment_items = []
#     total_credit_points = 0

#     for ref in doc.references:
#         if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
#             try:
#                 sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)
#                 if not sales_invoice.get("promotional_scheme_applicable"):
#                     continue
#                 # if sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
#                 #     continue
                
#                 days_between = date_diff(doc.posting_date, sales_invoice.posting_date)
#                 discount_percent = get_discount_percent(
#                     days_between,
#                     discount_slabs,
#                     fallback_discount=settings.discount_if_paid_within_payment_terms
#                 )

#                 allocated_amount = ref.allocated_amount or 0
#                 net_total = sales_invoice.net_total or 0
#                 grand_total = sales_invoice.grand_total or 1

#                 base_amount = (allocated_amount * net_total) / grand_total
#                 credit_point = round((base_amount * discount_percent) / 100, 2)

#                 total_credit_points += credit_point

#                 payment_items.append({
#                     "sales_invoice": ref.reference_name,
#                     "date": doc.posting_date,
#                     "payment_allocation": allocated_amount,
#                     "age": days_between,
#                     "discount": discount_percent,
#                     "credit_points": credit_point
#                 })

#             except frappe.DoesNotExistError:
#                 frappe.log_error(f"Sales Invoice {ref.reference_name} not found")

#     if payment_items:
#         try:
#             cc_doc = frappe.new_doc("Customer Credit Points")
#             cc_doc.credit_points_type = "Payment Terms Discount"
#             cc_doc.customer_name = doc.party
#             cc_doc.date = doc.posting_date
#             cc_doc.voucher_type = doc.doctype
#             cc_doc.voucher_no = doc.name
#             cc_doc.paid_amount = doc.paid_amount

#             first_invoice = frappe.get_doc("Sales Invoice", payment_items[0]["sales_invoice"])
#             cc_doc.sales_head = first_invoice.sales_head
#             cc_doc.sales_representative = first_invoice.dispatch_person
#             cc_doc.place_of_supply = first_invoice.place_of_supply

#             for item in payment_items:
#                 cc_doc.append("payment_entry_items", item)

#             cc_doc.total_credit_points = total_credit_points
#             cc_doc.submit()
#         except Exception as e:
#             frappe.log_error(f"Error creating Customer Credit Points: {str(e)}")

            
# def reconcile_customer_credit_points(doc):
#     if doc.docstatus != 1:
#         return

#     settings = frappe.get_single("Customer Credit Points Setting")
#     if not settings.enable_credit_points_calculation:
#         return

#     discount_slabs = sorted(
#         settings.payment_entry_based_discount_days_count,
#         key=lambda d: int(d.days_in_range or 0)
#     )

#     expected_entries = []
#     total_credit_points = 0

#     for ref in doc.references:
#         if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
#             try:
#                 sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)
#                 if not sales_invoice.get("promotional_scheme_applicable"):
#                     continue
#                 # if sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
#                 #     continue

#                 days_between = date_diff(doc.posting_date, sales_invoice.due_date)
#                 discount_percent = get_discount_percent(days_between, discount_slabs)

#                 allocated_amount = ref.allocated_amount or 0
#                 net_total = sales_invoice.net_total or 0
#                 grand_total = sales_invoice.grand_total or 1

#                 base_amount = (allocated_amount * net_total) / grand_total
#                 credit_point = round((base_amount * discount_percent) / 100, 2)
#                 total_credit_points += credit_point

#                 expected_entries.append({
#                     "sales_invoice": ref.reference_name,
#                     "date": doc.posting_date,
#                     "payment_allocation": allocated_amount,
#                     "age": days_between,
#                     "discount": discount_percent,
#                     "credit_points": credit_point
#                 })

#             except frappe.DoesNotExistError:
#                 continue

#     # Cancel all existing CCPs for this payment entry
#     existing_docs = frappe.get_all(
#         "Customer Credit Points",
#         filters={
#             "voucher_type": doc.doctype,
#             "voucher_no": doc.name,
#             "credit_points_type": "Payment Terms Discount"
#         },
#         fields=["name"]
#     )
#     for d in existing_docs:
#         try:
#             cc_doc = frappe.get_doc("Customer Credit Points", d.name)
#             if cc_doc.docstatus == 1:
#                 cc_doc.cancel(ignore_permissions=True )
#                 # cc_doc.delete()
#         except Exception as e:
#             frappe.log_error(f"Error cancelling existing CCP: {str(e)}")

#     # Create one new CCP document with all expected items
#     if expected_entries:
#         try:
#             cc_doc = frappe.new_doc("Customer Credit Points")
#             cc_doc.credit_points_type = "Payment Terms Discount"
#             cc_doc.customer_name = doc.party
#             cc_doc.date = doc.posting_date
#             cc_doc.voucher_type = doc.doctype
#             cc_doc.voucher_no = doc.name
#             cc_doc.paid_amount = doc.paid_amount

#             # Use first invoice to get sales head & dispatch person (if exists)
#             first_invoice = frappe.get_doc("Sales Invoice", expected_entries[0]["sales_invoice"])
#             cc_doc.sales_head = first_invoice.sales_head
#             cc_doc.sales_representative = first_invoice.dispatch_person
#             cc_doc.place_of_supply = first_invoice.place_of_supply

#             for entry in expected_entries:
#                 cc_doc.append("payment_entry_items", entry)

#             cc_doc.total_credit_points = round(total_credit_points,2)
#             cc_doc.submit()

#             frappe.msgprint("✅ Customer Credit Points reconciled successfully.")
#         except Exception as e:
#             frappe.log_error(f"Error creating reconciled CCP: {str(e)}")

# def unreconcile_customer_credit_points(doc):
#     if doc.docstatus != 1:
#         return

#     settings = frappe.get_single("Customer Credit Points Setting")
#     if not settings.enable_credit_points_calculation:
#         return

#     discount_slabs = sorted(
#         settings.payment_entry_based_discount_days_count,
#         key=lambda d: int(d.days_in_range or 0)
#     )

#     valid_entries = []
#     total_credit_points = 0

#     for ref in doc.references:
#         if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
#             try:
#                 sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)

#                 if not sales_invoice.get("promotional_scheme_applicable"):
#                     continue
#                 # if sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
#                 #     continue
#                 days_between = date_diff(getdate(doc.creation), getdate(sales_invoice.due_date))
#                 discount_percent = get_discount_percent(
#                     days_between,
#                     discount_slabs,
#                     fallback_discount=settings.discount_if_paid_within_payment_terms
#                 )

#                 allocated_amount = ref.allocated_amount or 0
#                 net_total = sales_invoice.net_total or 0
#                 grand_total = sales_invoice.grand_total or 1

#                 base_amount = (allocated_amount * net_total) / grand_total
#                 credit_point = round((base_amount * discount_percent) / 100, 2)

#                 total_credit_points += credit_point

#                 valid_entries.append({
#                     "sales_invoice": ref.reference_name,
#                     "date": getdate(doc.creation),
#                     "payment_allocation": allocated_amount,
#                     "age": days_between,
#                     "discount": discount_percent,
#                     "credit_points": credit_point
#                 })

#             except frappe.DoesNotExistError:
#                 continue

#     # Cancel existing CCPs
#     existing_ccps = frappe.get_all(
#         "Customer Credit Points",
#         filters={
#             "voucher_type": doc.doctype,
#             "voucher_no": doc.name,
#             "credit_points_type": "Payment Terms Discount"
#         },
#         pluck="name"
#     )

#     for name in existing_ccps:
#         try:
#             cc_doc = frappe.get_doc("Customer Credit Points", name)
#             if cc_doc.docstatus == 1:
#                 cc_doc.cancel()
#                 cc_doc.delete()
#         except Exception as e:
#             frappe.log_error(f"Error cancelling unreconciled CCP {name}: {str(e)}")

#     # Recreate CCP only for still-linked invoices
#     if valid_entries:
#         try:
#             cc_doc = frappe.new_doc("Customer Credit Points")
#             cc_doc.credit_points_type = "Payment Terms Discount"
#             cc_doc.customer_name = doc.party
#             cc_doc.date = doc.posting_date
#             cc_doc.voucher_type = doc.doctype
#             cc_doc.voucher_no = doc.name
#             cc_doc.paid_amount = doc.paid_amount

#             first_invoice = frappe.get_doc("Sales Invoice", valid_entries[0]["sales_invoice"])
#             cc_doc.sales_head = first_invoice.sales_head
#             cc_doc.sales_representative = first_invoice.dispatch_person
#             cc_doc.place_of_supply = first_invoice.place_of_supply

#             for entry in valid_entries:
#                 cc_doc.append("payment_entry_items", entry)

#             cc_doc.total_credit_points = total_credit_points
#             cc_doc.submit()

#             frappe.msgprint("✅ Customer Credit Points updated after unreconcile.")
#         except Exception as e:
#             frappe.log_error(f"Error recreating CCP on unreconcile: {str(e)}")


#  new code working for sales invoice date 

def get_discount_percent(days_between, discount_slabs, fallback_discount=None):
    for slab in discount_slabs:
        if days_between <= int(slab.days_in_range or 0):
            return float(slab.discount or 0)
    return float(fallback_discount or 0)

def customer_credit_points(doc, method):
    settings = frappe.get_single("Customer Credit Points Setting")
    if not settings.enable_credit_points_calculation:
        return

    discount_slabs = sorted(
        settings.payment_entry_based_discount_days_count,
        key=lambda d: int(d.days_in_range or 0)
    )

    payment_items = []
    total_credit_points = 0

    for ref in doc.references:
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
            try:
                sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)
                if not sales_invoice.get("promotional_scheme_applicable"):
                    continue
                if not sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
                    continue
                days_between = date_diff(doc.posting_date, sales_invoice.posting_date)
                discount_percent = get_discount_percent(days_between, discount_slabs)

                allocated_amount = ref.allocated_amount or 0
                net_total = sales_invoice.net_total or 0
                grand_total = sales_invoice.grand_total or 1

                base_amount = (allocated_amount * net_total) / grand_total
                credit_point = (base_amount * discount_percent) / 100

                total_credit_points += credit_point

                payment_items.append({
                    "sales_invoice": ref.reference_name,
                    "date": doc.posting_date,
                    "payment_allocation": allocated_amount,
                    "age": days_between,
                    "discount": discount_percent,
                    "credit_points": credit_point
                })

            except frappe.DoesNotExistError:
                frappe.log_error(f"Sales Invoice {ref.reference_name} not found")

    if payment_items:
        try:
            cc_doc = frappe.new_doc("Customer Credit Points")
            cc_doc.credit_points_type = "Payment Terms Discount"
            cc_doc.customer_name = doc.party
            cc_doc.date = doc.posting_date
            cc_doc.voucher_type = doc.doctype
            cc_doc.voucher_no = doc.name
            cc_doc.paid_amount = doc.paid_amount

            # Get sales rep details from the first valid invoice
            first_invoice = frappe.get_doc("Sales Invoice", payment_items[0]["sales_invoice"])
            cc_doc.sales_head = first_invoice.sales_head
            cc_doc.sales_representative = first_invoice.dispatch_person
            cc_doc.place_of_supply = first_invoice.place_of_supply

            for item in payment_items:
                cc_doc.append("payment_entry_items", item)

            cc_doc.total_credit_points = total_credit_points
            cc_doc.submit()
        except Exception as e:
            frappe.log_error(f"Error creating Customer Credit Points: {str(e)}")

def reconcile_customer_credit_points(doc):
    if doc.docstatus != 1:
        return

    settings = frappe.get_single("Customer Credit Points Setting")
    if not settings.enable_credit_points_calculation:
        return

    discount_slabs = sorted(
        settings.payment_entry_based_discount_days_count,
        key=lambda d: int(d.days_in_range or 0)
    )

    expected_entries = []
    total_credit_points = 0

    for ref in doc.references:
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
            try:
                sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)
                if not sales_invoice.get("promotional_scheme_applicable"):
                    continue
                if not sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
                    continue
                days_between = date_diff(doc.posting_date, sales_invoice.posting_date)
                discount_percent = get_discount_percent(days_between, discount_slabs)

                allocated_amount = ref.allocated_amount or 0
                net_total = sales_invoice.net_total or 0
                grand_total = sales_invoice.grand_total or 1

                base_amount = (allocated_amount * net_total) / grand_total
                credit_point = (base_amount * discount_percent) / 100
                total_credit_points += credit_point

                expected_entries.append({
                    "sales_invoice": ref.reference_name,
                    "date": doc.posting_date,
                    "payment_allocation": allocated_amount,
                    "age": days_between,
                    "discount": discount_percent,
                    "credit_points": credit_point
                })

            except frappe.DoesNotExistError:
                continue

    # Cancel all existing CCPs for this payment entry
    existing_docs = frappe.get_all(
        "Customer Credit Points",
        filters={
            "voucher_type": doc.doctype,
            "voucher_no": doc.name,
            "credit_points_type": "Payment Terms Discount"
        },
        fields=["name"]
    )
    for d in existing_docs:
        try:
            cc_doc = frappe.get_doc("Customer Credit Points", d.name)
            if cc_doc.docstatus == 1:
                cc_doc.cancel()
                cc_doc.delete()
        except Exception as e:
            frappe.log_error(f"Error cancelling existing CCP: {str(e)}")

    # Create one new CCP document with all expected items
    if expected_entries:
        try:
            cc_doc = frappe.new_doc("Customer Credit Points")
            cc_doc.credit_points_type = "Payment Terms Discount"
            cc_doc.customer_name = doc.party
            cc_doc.date = doc.posting_date
            cc_doc.voucher_type = doc.doctype
            cc_doc.voucher_no = doc.name
            cc_doc.paid_amount = doc.paid_amount

            # Use first invoice to get sales head & dispatch person (if exists)
            first_invoice = frappe.get_doc("Sales Invoice", expected_entries[0]["sales_invoice"])
            cc_doc.sales_head = first_invoice.sales_head
            cc_doc.sales_representative = first_invoice.dispatch_person
            cc_doc.place_of_supply = first_invoice.place_of_supply

            for entry in expected_entries:
                cc_doc.append("payment_entry_items", entry)

            cc_doc.total_credit_points = total_credit_points
            cc_doc.submit()

            frappe.msgprint("✅ Customer Credit Points reconciled successfully.")
        except Exception as e:
            frappe.log_error(f"Error creating reconciled CCP: {str(e)}")
def unreconcile_customer_credit_points(doc):
    if doc.docstatus != 1:
        return

    settings = frappe.get_single("Customer Credit Points Setting")
    if not settings.enable_credit_points_calculation:
        return

    discount_slabs = sorted(
        settings.payment_entry_based_discount_days_count,
        key=lambda d: int(d.days_in_range or 0)
    )

    valid_entries = []
    total_credit_points = 0

    for ref in doc.references:
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name:
            try:
                sales_invoice = frappe.get_doc("Sales Invoice", ref.reference_name)

                if not sales_invoice.get("promotional_scheme_applicable"):
                    continue
                if not sales_invoice.status in ["Overdue", "Overdue and Discounted"]:
                    continue
                days_between = date_diff(getdate(doc.creation), getdate(sales_invoice.posting_date))
                discount_percent = get_discount_percent(
                    days_between,
                    discount_slabs,
                    fallback_discount=settings.discount_if_paid_within_payment_terms
                )

                allocated_amount = ref.allocated_amount or 0
                net_total = sales_invoice.net_total or 0
                grand_total = sales_invoice.grand_total or 1

                base_amount = (allocated_amount * net_total) / grand_total
                credit_point = round((base_amount * discount_percent) / 100, 2)

                total_credit_points += credit_point

                valid_entries.append({
                    "sales_invoice": ref.reference_name,
                    "date": getdate(doc.creation),
                    "payment_allocation": allocated_amount,
                    "age": days_between,
                    "discount": discount_percent,
                    "credit_points": credit_point
                })

            except frappe.DoesNotExistError:
                continue
            except Exception as e:
                frappe.log_error(f"[CCP Unreconcile] Error processing invoice {ref.reference_name}: {frappe.get_traceback()}")

    # Cancel and delete existing CCPs
    existing_ccps = frappe.get_all(
        "Customer Credit Points",
        filters={
            "voucher_type": doc.doctype,
            "voucher_no": doc.name,
            "credit_points_type": "Payment Terms Discount",
            "docstatus": 1
        },
        pluck="name"
    )

    for name in existing_ccps:
        try:
            cc_doc = frappe.get_doc("Customer Credit Points", name)

            if cc_doc.docstatus == 1:
                cc_doc.cancel()

            if cc_doc.docstatus == 2:
                cc_doc.delete()

        except Exception as e:
            frappe.log_error(f"[CCP Unreconcile] Error cancelling/deleting CCP {name}: {frappe.get_traceback()}")

    # Recreate new CCP entry if needed
    if valid_entries:
        try:
            cc_doc = frappe.new_doc("Customer Credit Points")
            cc_doc.credit_points_type = "Payment Terms Discount"
            cc_doc.customer_name = doc.party
            cc_doc.date = doc.posting_date
            cc_doc.voucher_type = doc.doctype
            cc_doc.voucher_no = doc.name
            cc_doc.paid_amount = doc.paid_amount

            first_invoice = frappe.get_doc("Sales Invoice", valid_entries[0]["sales_invoice"])
            cc_doc.sales_head = first_invoice.sales_head
            cc_doc.sales_representative = first_invoice.dispatch_person
            cc_doc.place_of_supply = first_invoice.place_of_supply

            for entry in valid_entries:
                cc_doc.append("payment_entry_items", entry)

            cc_doc.total_credit_points = total_credit_points
            cc_doc.submit()

            frappe.msgprint("✅ Customer Credit Points updated after unreconcile.")
        except Exception as e:
            frappe.log_error(f"[CCP Unreconcile] Error creating new CCP: {frappe.get_traceback()}")
