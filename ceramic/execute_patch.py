# Patch Start: Update outstanding amount if overallocated

from weakref import ref
import frappe
from frappe.utils import flt
from ceramic.ceramic.doc_events.payment_entry import unallocate_payment
from ceramic.payment_reconcillation import payment_reconcile


# Patch Start: Update outstanding amount if overallocated
def execute():
    exp_entries = []
    for doctype in ['Sales Invoice','Purchase Invoice']:
        if doctype == "Sales Invoice":
            party_type = "Customer"
            debit_credit = "debit_to"
        else:
            party_type = "Supplier"
            debit_credit = "credit_to"

        data = frappe.db.sql(f"""
                select
                    doctype.*
                from
                    `tab{doctype}` as doctype
                    JOIN `tabCompany` as company on company.name = doctype.company
                where
                    doctype.docstatus = 1
                order by company.authority ASC
                """,as_dict= True)


        for doc in data:
            bal = frappe.db.sql(f"""
                select sum(debit_in_account_currency) - sum(credit_in_account_currency)
                from `tabGL Entry`
                where is_cancelled = 0 and against_voucher_type = '{doctype}' and against_voucher = '{doc.name}'
                and party_type = '{party_type}' and party = '{doc.get(frappe.scrub(party_type))}' and account = '{doc.get(debit_credit)}'
                """)

            if bal:
                 bal = bal[0][0] or 0.0
            else:
                bal = 0.0

            if doctype == 'Purchase Invoice':
                bal = -bal


            if round(bal) != round(doc.outstanding_amount):
                print(doc.name)
                exp_entries.append(doc.name)

                # pe_ref_list = frappe.db.get_all("Payment Entry Reference",{'reference_name': doc.name, 'docstatus': 1},['name', 'parent', 'reference_doctype', 'reference_name'])
                # for pe_ref in pe_ref_list:
                #     unallocate_payment(pe_ref.name, pe_ref.parent, pe_ref.reference_doctype, pe_ref.reference_name)
                #     frappe.db.commit()
                
                # if not pe_ref_list:
                #     frappe.db.set_value(doctype, doc.name, 'outstanding_amount', bal, update_modified=False)
                #     frappe.db.commit()
                # # # payment_reconcile(si.company,'receivable',si.customer)


# Patch End

# Patch Start


data = frappe.db.sql("""
    select
        si.name
    from
        `tabPayment Entry Reference` as per
        JOIN `tabPayment Entry` as pe on pe.name = per.parent
        JOIN `tabSales Invoice` as si on si.name = per.reference_name
    where
        pe.docstatus = 1 and si.docstatus = 1
        and pe.party_type = 'Customer' and pe.party != si.customer
""")

# Patch End

# Patch Start

data = frappe.db.sql("""
    select
        pi.name
    from
        `tabPayment Entry Reference` as per
        JOIN `tabPayment Entry` as pe on pe.name = per.parent
        JOIN `tabPurchase Invoice` as pi on pi.name = per.reference_name
    where
        pe.docstatus = 1 and pi.docstatus = 1
        and pe.party_type = 'Supplier' and pe.party != pi.supplier
""")

# Patch End

# Patch Start


data = frappe.db.sql("""
    select
        pe1.name
    from
        `tabPayment Entry Reference` as pe1_ref
        JOIN `tabSales Invoice` as si1 on si1.name = pe1_ref.reference_name
        JOIN `tabPayment Entry` as pe1 on pe1.name = pe1_ref.parent
        JOIN `tabPayment Entry Reference` as pe2_ref on pe2_ref.parent = pe1.pe_ref
        JOIN `tabSales Invoice` as si2 on si2.name = pe2_ref.reference_name
        JOIN `tabPayment Entry` as pe2 on pe2.name = pe1.pe_ref
    where
        si1.docstatus = 1 and si2.docstatus = 1 and pe1.docstatus = 1 and pe2.docstatus = 1
        and pe1.party_type = 'Customer' and pe2.party_type = 'Customer' and
        (pe1.party != si1.customer or pe2.party != si2.customer)
""",as_dict=1)

# Patch End

# Patch Start: Overallocation Patch
bal = frappe.db.sql(f"""
    select 
        (SUM(gle.debit_in_account_currency) - SUM(gle.credit_in_account_currency)) as balance,
        gle.against_voucher, si.rounded_total
    from 
        `tabGL Entry` gle
        JOIN `tabSales Invoice` as si on si.name = gle.against_voucher
    where 
        gle.is_cancelled = 0 and (gle.against_voucher is not null and gle.against_voucher != '')
        and (gle.party is not null and gle.party != '') and gle.account = si.debit_to
        and gle.against_voucher_type = "Sales Invoice"
    group by gle.against_voucher
    HAVING
        balance > si.rounded_total
""")
# Patch End

# Patch Start:
data = frappe.db.sql("""
    select
        pe1.name
    from
        `tabPayment Entry Reference` as pe1_ref
        JOIN `tabSales Invoice` as si1 on si1.name = pe1_ref.reference_name
        JOIN `tabPayment Entry` as pe1 on pe1.name = pe1_ref.parent
        JOIN `tabPayment Entry Reference` as pe2_ref on pe2_ref.parent = pe1.pe_ref
        JOIN `tabSales Invoice` as si2 on si2.name = pe2_ref.reference_name
        JOIN `tabPayment Entry` as pe2 on pe2.name = pe1.pe_ref
    where
        si1.docstatus = 1 and si2.docstatus = 1 and pe1.docstatus = 1 and pe2.docstatus = 1
        and pe1.party_type = 'Customer' and pe2.party_type = 'Customer' and
        si1.name != si2.si_ref and pe1_ref.idx = pe2_ref.idx
""",as_dict=1)

# Patch End

import frappe
from erpnext.accounts.utils import create_payment_ledger_entry
from finbyzerp.finbyzerp.doc_events.payment_entry import update_outstanding_amt

def unallocate_payment(parent_doc_name="A1PAY-232421-3199",reference_doctype="Sales Invoice",reference_name="ASI232421-2091",adv_adj=False, update_outstanding="Yes"):
    if reference_doctype in ['Sales Invoice','Purchase Invoice']:
        doc = frappe.get_doc("Payment Entry",parent_doc_name)
        print(doc)
        gl_map = doc.build_gl_map()
        print(gl_map)
        create_payment_ledger_entry(gl_map, cancel = 1, adv_adj = adv_adj)
        doc = frappe.get_doc("Payment Entry",parent_doc_name)
        print(doc)
        doc.set_amounts()
        doc.db_update()
        gl_map = doc.build_gl_map()
        print(gl_map)
        create_payment_ledger_entry(gl_map, cancel = 0, adv_adj = adv_adj)

        update_outstanding_amt(
            doc.paid_from if doc.payment_type == "Receive" else doc.paid_to,
            doc.party_type,
            doc.party,
            reference_doctype,
            reference_name
        )

        ref_doc = frappe.get_doc(reference_doctype, reference_name)
        ref_doc.delink_advance_entries(doc.name)


        return "Payment Unallocated Successfully"
    else:
        return "Not able to Unallocate the Payment"