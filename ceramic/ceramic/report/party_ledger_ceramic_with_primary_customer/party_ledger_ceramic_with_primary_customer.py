# Copyright (c) 2013, FinByz Tech Pvt Ltd and contributors
# For license information, please see license.txt


from __future__ import unicode_literals

import frappe, os, time, json, shutil
from frappe.utils import flt,now
from frappe import _, _dict
from frappe.utils import add_to_date
from frappe.utils import getdate
from frappe.utils import get_url_to_form
from frappe.utils.pdf import get_pdf
from frappe.utils.file_manager import save_file
from datetime import datetime
import hashlib
from erpnext import get_company_currency

def execute(filters=None):
    if not filters:
        return [], []
    
    account_details = {}
    validate_filters(filters, account_details)

    if filters.get('180_days'): filters.from_date = add_to_date(filters.to_date, days=-180)

    if filters.get("party"):
        if isinstance(filters.party, str):
            filters.party = [filters.party]
        filters.party = expand_party_list(filters.party)

    columns = get_columns(filters)
    res = get_result(filters, account_details)
    data = process_data(filters, res)
    return columns, data

def expand_party_list(selected_parties):
    """Expands the selected parties by including all customers related to the primary customer."""
    expanded_parties = set(selected_parties)

    for party in selected_parties:
        primary_customer = frappe.db.get_value("Customer", party, "primary_customer")
        
        if primary_customer:
            related_customers = frappe.get_all(
                "Customer", filters={"primary_customer": primary_customer}, pluck="name"
            )
            expanded_parties.update(related_customers)

    return list(expanded_parties)
	
def process_data(filters, res):
    result, closing, condition = [], [], []
    result += get_opening(filters)
    
    result += generate_data(filters, res)

    if filters.get('show_party_wise_closing'):
        closing = get_party_wise_closing(filters)
    
    result[0]['posting_date'] = getdate(filters.from_date)
    opening = result[0]
    total = result[-1]
    company_currency = get_company_currency(filters.company)
    # customer_currency = frappe.db.get_value("Customer", filters.get("primary_customer"), "default_currency")
    if filters.get('show_conditional_balance'):
        condition = get_conditional_balance(filters, result)
        result += [{}]
        result += condition
        result += [{}]

    if closing:
        result += [{}]
        result += closing
        result += [{}]

    result.append({
        "posting_date": filters.to_date,
        "party": "",
        "voucher_no": "Closing (Opening + Total)",
        "total_debit": total['total_debit'] + opening['total_debit'],
        "total_credit": total['total_credit'] + opening['total_credit'],
        "total_balance": total['total_balance'],
        "billed_debit": total['billed_debit'] + opening['billed_debit'],
        "billed_credit": total['billed_credit'] + opening['billed_credit'],
        "billed_balance": total['billed_balance'],
        "cash_debit": total['cash_debit'] + opening['cash_debit'],
        "cash_credit": total['cash_credit'] + opening['cash_credit'],
        "cash_balance": total['cash_balance'],
        "party_type": "== Closing",
        "currency": company_currency 
    })

    return result

def generate_data(filters, res):
    opening = get_opening(filters)[0]
    data = []
    total_debit_total = billed_debit_total = cash_debit_total = 0
    total_credit_total = billed_credit_total = cash_credit_total = 0
    total_balance_total = opening['total_balance']
    billed_balance_total = opening['billed_balance']
    cash_balance_total = opening['cash_balance']
    qty_total = 0
    # customer_currency = frappe.db.get_value("Customer", filters.get("primary_customer"), "default_currency")
    company_currency = get_company_currency(filters.company)
    # if filters.get('print_with_item'):
    reference_doc_map = {(i.voucher_no): (i.credit, i.debit, i.balance,i.qty, i.si_details) for i in res if i.company == filters.company and i.reference_doc}
    # else:
    # 	reference_doc_map = {(i.party, i.voucher_no): (i.credit, i.debit, i.balance, i.qty) for i in res if i.company == filters.company and i.reference_doc}

    for d in res:
        # if filters.get('show_only_unlinked_transactions') and (d.authority == 'Authorized' and d.reference_doc):
        #     continue
        # elif filters.get('show_only_unlinked_transactions') and d.authority == 'Unauthorized':
        #     continue
        # elif not filters.get('show_unlinked_transactions') and d.authority == 'Authorized' and not d.reference_doc:
        #     continue
        flag = False
                     
        if d.company != filters.company:
            flag = True
            d.billed_credit = d.credit
            d.billed_debit = d.debit
            d.billed_balance = d.balance

            # Replace line 124 with:
            if d.reference_doc in reference_doc_map:
                d.total_credit, d.total_debit, d.total_balance, d.qty, d.si_details = reference_doc_map[(d.reference_doc)]
            else:
                # Handle missing reference doc case
                d.total_credit = d.total_debit = d.total_balance = d.qty = 0
                d.si_details = ''

            # if d.reference_doc and (frappe.db.exists("Sales Invoice",{"name":d.reference_doc}) or frappe.db.exists("Purchase Invoice",{"name":d.reference_doc}) or frappe.db.exists("Payment Entry",{"name":d.reference_doc})):
            #     # if filters.get('print_with_item'):
            #     d.total_credit, d.total_debit, d.total_balance,d.qty, d.si_details = reference_doc_map[(d.reference_doc)]
            #     # else:
            #         # d.total_credit, d.total_debit, d.total_balance,d.qty = reference_doc_map[(d.party, d.reference_doc)]

            # else:
            #     d.total_credit = d.total_debit = d.total_balance = 0

        elif d.company == filters.company and not d.reference_doc:
            flag = True
            d.total_debit = d.debit
            d.total_credit = d.credit
            d.total_balance = d.balance

            d.billed_debit = d.billed_credit = d.billed_balance = 0

        if flag:
            d.cash_debit = d.total_debit - d.billed_debit
            d.cash_credit = d.total_credit - d.billed_credit
            d.cash_balance = d.total_balance - d.billed_balance
    
            cash_debit_total += d.cash_debit
            cash_credit_total += d.cash_credit

            total_debit_total += d.total_debit
            total_credit_total += d.total_credit
            
            billed_debit_total += d.billed_debit
            billed_credit_total += d.billed_credit
            
            total_balance_total = d.total_balance = flt(d.total_balance) + flt(total_balance_total)
            cash_balance_total = d.cash_balance = flt(d.cash_balance) + flt(cash_balance_total)
            billed_balance_total = d.billed_balance = flt(d.billed_balance) + flt(billed_balance_total)

            d.voucher_no_trim = d.voucher_no[-4:]
            qty_total += d.qty
            data.append(d)

            abbr, authority, alternate_company = frappe.db.get_value('Company',d.company,['abbr','authority','alternate_company'])
            alternate_abbr, alternate_authority = frappe.db.get_value('Company',alternate_company,['abbr','authority'])
            
            reconciled_amount = d.total_balance if authority == "Unauthorized" else d.billed_balance
            alternate_reconciled_amount  = d.total_balance if alternate_authority == "Unauthorized" else d.billed_balance
            account = d.account
            alternate_account = account.replace(abbr,alternate_abbr)
            d['create_account_reco_entry'] = f"""
                    <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                        type='button' posting_date='{d.posting_date}' company='{d.company}' alternate_company='{alternate_company}' account='{d.account}' alternate_account='{alternate_account}' reconciled_amount='{reconciled_amount}' alternate_reconciled_amount='{alternate_reconciled_amount}' party_type='{d.party_type}' party='{d.primary_customer if d.party_type == "Customer" else d.party}'
                        onClick='create_account_reco(this.getAttribute("posting_date"),this.getAttribute("company"),this.getAttribute("alternate_company"),this.getAttribute("account"),this.getAttribute("alternate_account"),this.getAttribute("reconciled_amount"),this.getAttribute("alternate_reconciled_amount"),this.getAttribute("party_type"),this.getAttribute("party"))'>Clear Transactions</button>"""

    data += [{
        "voucher_no": "Total",
        "qty":qty_total,
        "billed_debit": billed_debit_total,
        "billed_credit": billed_credit_total,
        "billed_balance": billed_balance_total,
        "cash_debit": cash_debit_total,
        "cash_credit": cash_credit_total,
        "cash_balance": cash_balance_total,
        "total_debit": total_debit_total,
        "total_credit": total_credit_total,
        "total_balance": total_balance_total,
        "currency":  company_currency 
    }]
    return data

def get_opening_query(primary_customer_select, company, from_date, conditions, group_by_having_conditions):
    data = frappe.db.sql(f"""
        SELECT 
            SUM(gle.debit) as debit, SUM(gle.credit) as credit, SUM(gle.debit - gle.credit) as balance{primary_customer_select}
        FROM
            `tabGL Entry` as gle
            LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
            LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
            LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
            LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
        WHERE 
            gle.is_cancelled = 0 and gle.`company` = '{company}' AND
            (gle.`posting_date` < '{from_date}' or gle.transaction_status = 'Old') {conditions} {group_by_having_conditions}
    """, as_dict = True)

    if not data:
        data = {'debit': 0, 'credit': 0, 'balance': 0, 'primary_customer': None}
    else:
        data = data[0]
    
    return data

def get_closing_query(primary_customer_select, company, to_date, conditions, group_by_having_conditions):
    data = frappe.db.sql(f"""
        SELECT 
            gle.party as party, SUM(gle.debit) as debit, SUM(gle.credit) as credit, SUM(gle.debit - gle.credit) as balance{primary_customer_select}
        FROM
            `tabGL Entry` as gle
            LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
            LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
            LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
            LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
        WHERE 
            gle.is_cancelled = 0 and gle.`company` = '{company}' AND gle.docstatus < 2 AND (gle.party is not null and gle.party != '') AND
            (gle.`posting_date` <= '{to_date}') {conditions} {group_by_having_conditions}
    """, as_dict = True)
    
    # if not data:
    # 	data = {'debit': 0, 'credit': 0, 'balance': 0, 'primary_customer': None,'party':None}
    if data:
        return data

def get_opening(filters):
    conditions = f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += " AND gle.`party` in {}".format("(" + ", ".join([f'"{l}"' for l in filters.get('party')]) + ")") if filters.get('party') else ''

    
    alternate_company = frappe.db.get_value("Company", filters.company, 'alternate_company')

    # customer_currency = frappe.db.get_value("Customer", filters.get("primary_customer"), "default_currency")
    company_currency = get_company_currency(filters.company)
    group_by_having_conditions = primary_customer_select = ''
    if filters.get('primary_customer'):
        # primary_customer_select = ", IFNULL(jv.primary_customer, IFNULL(si.primary_customer, IFNULL(pe.primary_customer, gle.party))) as primary_customer"
        primary_customer_select = ", IFNULL(IF(jv.primary_customer = '', null, jv.primary_customer), IFNULL(IF(si.primary_customer = '', null, si.primary_customer), IFNULL(IF(pe.primary_customer = '', null, pe.primary_customer), gle.party))) as primary_customer"
        group_by_having_conditions = f" GROUP BY primary_customer HAVING primary_customer = '{filters.primary_customer}'"
    
    total_data = get_opening_query(primary_customer_select, filters.company, filters.from_date, conditions, group_by_having_conditions)
    authorized_data = get_opening_query(primary_customer_select, alternate_company, filters.from_date, conditions, group_by_having_conditions)

    data = [{
        "voucher_no": 'Opening',
        "billed_debit": flt(authorized_data['debit'], 2),
        "cash_debit": flt(total_data['debit'], 2) - flt(authorized_data['debit'], 2),
        "total_debit": flt(total_data['debit'], 2),
        "billed_credit": flt(authorized_data['credit'], 2),
        "cash_credit": flt(total_data['credit'], 2) - flt(authorized_data['credit'], 2),
        "total_credit": flt(total_data['credit'], 2),
        "billed_balance": flt(authorized_data['balance'], 2),
        "cash_balance": flt(total_data['balance'], 2) - flt(authorized_data['balance'], 2),
        "total_balance": flt(total_data['balance'], 2),
        "currency": company_currency 
    }]

    return data

def get_party_wise_closing(filters):
    conditions = f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''
    
    alternate_company = frappe.db.get_value("Company", filters.company, 'alternate_company')

    group_by_having_conditions = primary_customer_select = ''
    if filters.get('primary_customer'):
        primary_customer_select = ", IFNULL(jv.primary_customer, IFNULL(si.primary_customer, IFNULL(pe.primary_customer, gle.party))) as primary_customer"
        group_by_having_conditions = f" AND IFNULL(jv.primary_customer, IFNULL(si.primary_customer, IFNULL(pe.primary_customer, gle.party))) = '{filters.primary_customer}' GROUP BY party"
    
    total_data_list = get_closing_query(primary_customer_select, filters.company, filters.to_date, conditions, group_by_having_conditions)
    authorized_data_list = get_closing_query(primary_customer_select, alternate_company, filters.to_date, conditions, group_by_having_conditions)
    authorized_data_map, total_data_map = {},{}

    party_list = []
    if authorized_data_list:
        for d in authorized_data_list:
            authorized_data_map[d['party']] = d
            if d['party'] not in party_list:
                party_list.append(d['party'])

    if total_data_list:
        for d in total_data_list:
            total_data_map[d['party']] = d
            if d['party'] not in party_list:
                party_list.append(d['party'])
    
    data = []

    for party in party_list:
        auth_debit = flt(authorized_data_map.get(party).get('debit'), 2) if authorized_data_map.get(party) else 0
        auth_credit = flt(authorized_data_map.get(party).get('credit'), 2) if authorized_data_map.get(party) else 0
        auth_balance = flt(authorized_data_map.get(party).get('balance'), 2) if authorized_data_map.get(party) else 0

        total_debit = flt(total_data_map.get(party).get('debit'), 2) if total_data_map.get(party) else 0
        total_credit = flt(total_data_map.get(party).get('credit'), 2) if total_data_map.get(party) else 0
        total_balance = flt(total_data_map.get(party).get('balance'), 2) if total_data_map.get(party) else 0

        if auth_balance:
            # Determine the name field based on party type
            if filters.get("party_type") == "Customer":
                name_field = "customer_name"
            elif filters.get("party_type") == "Supplier":
                name_field = "supplier_name"
            elif filters.get("party_type") == "Employee":
                name_field = "employee_name"
            else:
                name_field = "party_name"

            # Fetch the display name safely
            party_display_name = frappe.db.get_value(filters.party_type, party, name_field) or party

            data += [{
                "voucher_no": "Closing",
                "party": party,
                name_field: party_display_name,
                "billed_balance": auth_balance
            }]

            # data += [{
            # 	"voucher_no": 'Closing',
            # 	"party": party,
            # 	"billed_debit": auth_debit,
            # 	"cash_debit": total_debit - auth_debit,
            # 	"total_debit": total_debit,
            # 	"billed_credit": auth_credit,
            # 	"cash_credit": total_credit - auth_credit,
            # 	"total_credit": total_credit,
            # 	"billed_balance": auth_balance,
            # 	"cash_balance": total_balance - auth_balance,
            # 	"total_balance": total_balance,
            # }]

    return data

def get_conditional_balance(filters, res):
    data = []
    today = getdate(filters.to_date)
    d30_before = add_to_date(today, days=-30)
    d60_before = add_to_date(today, days=-60)
    d90_before = add_to_date(today, days=-90)
    d120_before = add_to_date(today, days=-120)
    d150_before = add_to_date(today, days=-150)
    d180_before = add_to_date(today, days=-180)

    if len(res) < 3 : 
        return data

    def add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer):
        if is_customer:
            billed = max(0, i['billed_balance'] - bill_credit)
            total =  max(0, i['total_balance'] - total_credit)
            #total =  max(0, billed, i['total_balance'] - total_credit)
            cash = max(0, total-billed)
        else : 
            billed = min(0, i['billed_balance'] + bill_debit)
            total =  min(0, i['total_balance'] + total_debit)
            cash = min(0, total-billed)

        return {
            "billed_debit": bill_debit,	
            "total_debit": total_debit,
            "billed_credit": bill_credit,
            "total_credit": total_credit,
            "billed_balance": billed,
            "cash_balance": cash,
            "total_balance": total
        }

    is_customer = filters.get("party_type") == "Customer" 
    got30 = got60 = got90 = got120 = got150 = got180 = False
    bill_debit = total_debit = bill_credit = total_credit = 0
    for i in res[-2::-1]:
        if not got30 and i['posting_date'] <= d30_before :
            got30 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d30_before
            item["voucher_no"] = "30 days"
            item["party_type"] = ">= 30 days"
            data.append(item)

        if not got60 and i['posting_date'] <= d60_before :
            got60 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d60_before
            item["voucher_no"] = "60 days"
            item["party_type"] = ">= 60 days"
            data.append(item)

        if not got90 and i['posting_date'] <= d90_before :
            got90 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d90_before
            item["voucher_no"] = "90 days"
            item["party_type"] = ">= 90 days"
            data.append(item)

        if not got120 and i['posting_date'] <= d120_before :
            got120 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d120_before
            item["voucher_no"] = "120 days"
            item["party_type"] = ">= 120 days"
            data.append(item)

        if not got150 and i['posting_date'] <= d150_before :
            got150 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d150_before
            item["voucher_no"] = "150 days"
            item["party_type"] = ">= 150 days"
            data.append(item)

        if not got180 and i['posting_date'] <= d180_before :
            got180 = True
            item = add_data(i,bill_debit,total_debit,bill_credit,total_credit,is_customer)
            item["posting_date"] = d180_before
            item["voucher_no"] = "180 days"
            item["party_type"] = ">= 180 days"
            data.append(item)

        total_debit += i['total_debit']
        bill_debit += i['billed_debit']
        total_credit += i['total_credit']
        bill_credit += i['billed_credit']

    return data[::-1]


# def get_closing(data):
# 	debit = credit = balance = qty = 0

# 	for item in data:
# 		debit += item.debit	 	
# 		credit += item.credit
# 		balance += item.balance
# 		qty += item.qty
    
# 	return [{'account': 'Closing', 'debit': debit, 'credit': credit, 'balance': balance, 'qty':qty}]

def validate_filters(filters, account_details):
    if not filters.get('company'):
        frappe.throw(_('{0} is mandatory').format(_('Company')))

def validate_party(filters):
    party_type, party = filters.get("party_type"), filters.get("party")

    if party:
        if not party_type:
            frappe.throw(_("To filter based on Party, select Party Type first"))
        else:
            for d in party:
                if not frappe.db.exists(party_type, d):
                    frappe.throw(_("Invalid {0}: {1}").format(party_type, d))

def get_result(filters, account_details):
    conditions =" AND "
    company_placeholder_list = []
    if filters.company:
        company_placeholder_list.append(filters.company)
        alternate_company = [x.name for x in frappe.get_list("Company", {'alternate_company': filters.company}, 'name')]
        company_placeholder_list += alternate_company

        company_placeholder= ', '.join(f"'{i}'" for i in company_placeholder_list)
        conditions += (f"gle.company in ({company_placeholder})")

    conditions += f" AND gle.`posting_date` >= '{filters.from_date}'"	
    conditions += f" AND gle.`posting_date` <= '{filters.to_date}'"
    conditions += f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += " AND gle.`party` in {}".format("(" + ", ".join([f'"{l}"' for l in filters.get('party')]) + ")") if filters.get('party') else ''
    having_cond = f" HAVING primary_customer = '{filters.primary_customer}'" if filters.get('primary_customer') else ''
    primary_customer_pe_fields = f", pe.reference_doctype as pe_ref_doctype, pe.reference_docname as pe_ref_doc" if filters.get('primary_customer') else ''
    # IFNULL(jv.primary_customer, IFNULL(si.primary_customer, IFNULL(pe.primary_customer, gle.party))) as primary_customer,
    data = frappe.db.sql(f"""
        SELECT 
            gle.name, gle.posting_date, gle.account, gle.party_type, gle.party, sum(gle.debit) as debit, sum(gle.credit) as credit,
            gle.voucher_type, gle.voucher_no, SUM(gle.debit - gle.credit) AS balance, gle.cost_center, gle.company,
            IFNULL(IF(jv.primary_customer = '', null, jv.primary_customer), IFNULL(IF(si.primary_customer = '', null, si.primary_customer), IFNULL(IF(pe.primary_customer = '', null, pe.primary_customer), gle.party))) as primary_customer,
            IFNULL(pi.total_qty, IFNULL(si.total_qty, 0)) as qty,
            IFNULL(si.is_return, 0) as is_return, jv.user_remark as remark,
            IFNULL(si.authority, IFNULL(pi.authority, IFNULL(pe.authority,jv.authority))) as authority,
            si.sales_head, si.regional_sales_manager,
            IFNULL(si.si_ref, IFNULL(pi.pi_ref, pe.pe_ref), IFNULL(jv.jv_ref, jv.jv_ref)) as reference_doc{primary_customer_pe_fields}
            
        FROM
            `tabGL Entry` as gle
            LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
            LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
            LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
            LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
        WHERE
            gle.is_cancelled = 0 and (gle.transaction_status = 'New' or gle.transaction_status IS NULL)
            {conditions}
        GROUP BY
            gle.voucher_no, gle.party {having_cond}
        ORDER BY
            gle.posting_date, gle.party
    """, as_dict = True)
    company_currency = get_company_currency(filters['company'])
    currency_symbol = frappe.db.get_value("Currency", company_currency, "symbol")

    if filters.get('primary_customer'):
        data_map = {}
        new_data = []
        for i in data:
            # i["currency"] = frappe.db.get_value("Customer", i.party, "default_currency")
            
            if i.voucher_type == "Payment Entry" and i.pe_ref_doctype == "Primary Customer Payment":
                if not data_map.get(i.pe_ref_doc):
                    data_map[i.pe_ref_doc] = i
                else:
                    data_map[i.pe_ref_doc]['debit'] = flt(data_map[i.pe_ref_doc].get('debit')) + flt(i.debit)
                    data_map[i.pe_ref_doc]['credit'] = flt(data_map[i.pe_ref_doc].get('credit')) + flt(i.credit)
                    data_map[i.pe_ref_doc]['balance'] = flt(data_map[i.pe_ref_doc].get('balance')) + flt(i.balance)
            else:
                new_data.append(i)
            
        if data_map:
            for key, value in data_map.items():
                value.voucher_type = "Primary Customer Payment"
                value.voucher_no = key
                value.party = filters.get('primary_customer')
                new_data.append(value)
        
        data = sorted(new_data, key = lambda i: i['posting_date'])
    if filters.get('print_with_item'):
        sales_invoice_map, total_taxes_and_charges, additional_details = get_sales_invoice_data(filters)
        for d in data:
            try:
                d.si_details = html_sales_invoice_data(
                    {d.name: sales_invoice_map.get(d.name, [])},
                    {d.name: total_taxes_and_charges.get(d.name, 0)},
                    {d.name: additional_details.get(d.name, {})}
                )
            except KeyError:
                d.si_details = ''

    for i in data:
        i['currency'] = company_currency
        i['currency_symbol'] = currency_symbol
    return data


def get_sales_invoice_data(filters):
    conditions = "gle.is_cancelled = 0"
    company_placeholder_list = []
    if filters.company:
        company_placeholder_list.append(filters.company)
        alternate_company = [x.name for x in frappe.get_list("Company", {'alternate_company': filters.company}, 'name')]
        company_placeholder_list += alternate_company

        company_placeholder = ', '.join(f"'{i}'" for i in company_placeholder_list)
        conditions += f" AND gle.company in ({company_placeholder})"

    conditions += f" AND gle.`posting_date` >= '{filters.from_date}'"
    conditions += f" AND gle.`posting_date` <= '{filters.to_date}'"
    conditions += " AND gle.voucher_type = 'Sales Invoice'"
    conditions += (
        f" AND gle.`party_type` = '{filters.party_type}'"
        if filters.get("party_type")
        else " AND gle.`party_type` in ('Customer', 'Supplier')"
    )

    # Party filter handling
    if filters.get("party"):
        if isinstance(filters.party, (list, tuple)):
            party_placeholder = ", ".join(f"'{p}'" for p in filters.party)
            conditions += f" AND gle.`party` IN ({party_placeholder})"
        else:
            conditions += f" AND gle.`party` = '{filters.party}'"

    frappe.log_error("query", f"""
        SELECT 
            gle.name, 
            sii.parent as si_name, 
            sii.item_name, 
            sii.item_group, 
            sii.item_series_description as item_series_description, 
            ig.print_value as print_value, 
            IF(sii.sqf_rate > 0, sii.sqf_rate, sii.rate) as rate, 
            sii.qty, 
            IF(sii.sqf_rate > 0, 'Yes', 'No') as sqf_exists, 
            IF(ig.sqf_calculation > 0, ig.sqf_calculation, 1) as sqf_calculation,
            sii.discount_percentage,
            sii.sqf_price_list_rate,
            sii.amount,
            si.apply_for_customer_credit_point_amount,
            si.apply_for_advance_payment_discount_amount,
            si.discount_amount,
            si.tax_paid,
            si.total_taxes_and_charges,
            si.grand_total,
            si.rounded_total,
            si.total
        FROM
            `tabGL Entry` as gle
            JOIN `tabSales Invoice Item` as sii ON sii.parent = gle.voucher_no
            JOIN `tabSales Invoice` as si ON si.name = gle.voucher_no
            LEFT JOIN `tabItem Group` as ig ON sii.item_group = ig.name
        WHERE
            {conditions}
    """)
    si_data = frappe.db.sql(f"""
        SELECT 
            gle.name, 
            sii.parent as si_name, 
            sii.item_name, 
            sii.item_group, 
            sii.item_series_description as item_series_description, 
            ig.print_value as print_value, 
            IF(sii.sqf_rate > 0, sii.sqf_rate, sii.rate) as rate, 
            sii.qty, 
            IF(sii.sqf_rate > 0, 'Yes', 'No') as sqf_exists, 
            IF(ig.sqf_calculation > 0, ig.sqf_calculation, 1) as sqf_calculation,
            sii.discount_percentage,
            sii.sqf_price_list_rate,
            sii.amount,
            si.apply_for_customer_credit_point_amount,
            si.apply_for_advance_payment_discount_amount,
            si.discount_amount,
            si.tax_paid,
            si.total_taxes_and_charges,
            si.grand_total,
            si.rounded_total,
            si.total
        FROM
            `tabGL Entry` as gle
            JOIN `tabSales Invoice Item` as sii ON sii.parent = gle.voucher_no
            JOIN `tabSales Invoice` as si ON si.name = gle.voucher_no
            LEFT JOIN `tabItem Group` as ig ON sii.item_group = ig.name
        WHERE
            {conditions}
    """, as_dict=True)

    sales_invoice_map = {}
    total_taxes_and_charges = {}
    additional_details = {}
    for row in si_data:
        # Store taxes and additional details per GL Entry (name)
        total_taxes_and_charges[row.name] = row.rounded_total - row.total
        additional_details[row.name] = {
            "apply_for_customer_credit_point_amount": row.apply_for_customer_credit_point_amount or 0,
            "apply_for_advance_payment_discount_amount": row.apply_for_advance_payment_discount_amount or 0,
            "discount_amount": row.discount_amount or 0,
            "tax_paid": row.tax_paid,
            "total_taxes_and_charges": row.total_taxes_and_charges or 0,
            "grand_total": row.grand_total,
            "total": row.total
        }
        # Map items by GL Entry (name)
        sales_invoice_map.setdefault(row.name, []).append({
            "item_name": row.item_name,
            "item_series_description": row.item_series_description,
            "print_value": row.print_value,
            "rate": row.rate,
            "qty": row.qty,
            "sqf_exists": row.sqf_exists,
            "sqf_calculation": row.sqf_calculation,
            "discount_percentage": row.discount_percentage,
            "sqf_price_list_rate": row.sqf_price_list_rate,
            "amount": row.amount
        })

    return sales_invoice_map, total_taxes_and_charges, additional_details

def html_sales_invoice_data(sales_invoice_map, total_taxes_and_charges, additional_details):
    table = ""
    for gl_entry, items in sales_invoice_map.items():
        for item in items:
            # Format all values first
            formatted_sqf_rate = frappe.format(item["sqf_price_list_rate"], {'fieldtype': 'Currency', 'precision': 2})
            formatted_discount = frappe.format(item["discount_percentage"], {'fieldtype': 'Float', 'precision': 1})
            formatted_rate = frappe.format(item["rate"], {'fieldtype': 'Currency', 'precision': 2})
            formatted_amount = frappe.format(item["amount"], {'fieldtype': 'Currency', 'precision': 2})
            
            item_name = item["item_name"]
            item_series_description = item["item_series_description"]
            print_value = item["print_value"]
            base_description = item_series_description if item_series_description else item_name
            item_description = f"{base_description} [{print_value}]" if print_value else base_description
            
            qty = item["qty"]
            sqf_exists = item["sqf_exists"]
            sqf_calculation = item["sqf_calculation"]

            table += f"""<p style="font-size:13px;font-weight:bold;">{item_description}</p>"""
            
            if sqf_exists == "Yes":
                if item["discount_percentage"] and item["discount_percentage"] > 0 and item["sqf_price_list_rate"] > 0:
                    table += f"""
                        <p style="font-size:12px">
                            {qty} x [{formatted_sqf_rate}-{formatted_discount}% = {formatted_rate}] × {sqf_calculation} = 
                            <span><strong>{formatted_amount}</strong></span>
                        </p>
                    """
                else:
                    table += f"""
                        <p style="font-size:12px">
                            {qty} x {formatted_rate} × {sqf_calculation} = 
                            <span><strong>{formatted_amount}</strong></span>
                        </p>
                    """
            else:
                table += f"""
                    <p style="font-size:12px">
                        {qty} x {formatted_rate} = 
                        <span><strong>{formatted_amount}</strong></span>
                    </p>
                """

        # Format discount and tax values
        details = additional_details.get(gl_entry, {})
        if details.get("apply_for_customer_credit_point_amount"):
            credit_point = frappe.format(details['apply_for_customer_credit_point_amount'], {'fieldtype': 'Currency', 'precision': 2})
            table += f"""
                <p style="font-size:13px;font-weight:bold;">
                    <span><strong>Credit Point Discount = {credit_point}</strong></span>
                </p>
            """
        if details.get("apply_for_advance_payment_discount_amount"):
            advance_discount = frappe.format(details['apply_for_advance_payment_discount_amount'], {'fieldtype': 'Currency', 'precision': 2})
            table += f"""
                <p style="font-size:13px;font-weight:bold;">
                    <span><strong>Advance Payment Discount = {advance_discount}</strong></span>
                </p>
            """
        if details.get("discount_amount"):
            total_discount = frappe.format(details['discount_amount'], {'fieldtype': 'Currency', 'precision': 2})
            table += f"""
                <p style="font-size:13px;font-weight:bold;">
                    <span><strong>Total Discount = {total_discount}</strong></span>
                </p>
            """
        if not details.get("tax_paid"):
            taxes = frappe.format(details['total_taxes_and_charges'], {'fieldtype': 'Currency', 'precision': 2})
            table += f"""
                <p style="font-size:13px;font-weight:bold;">
                    <span><strong>Taxes & Charges = {taxes}</strong></span>
                </p>
            """

    return table


def get_purchase_invoice_data(filters):
    conditions = "gle.is_cancelled = 0"
    company_placeholder_list = []
    if filters.company:
        company_placeholder_list.append(filters.company)
        alternate_company = [x.name for x in frappe.get_list("Company", {'alternate_company': filters.company}, 'name')]
        company_placeholder_list += alternate_company

        company_placeholder = ', '.join(f"'{i}'" for i in company_placeholder_list)
        conditions += f" AND gle.company in ({company_placeholder})"

    conditions += f" AND gle.`posting_date` >= '{filters.from_date}'"
    conditions += f" AND gle.`posting_date` <= '{filters.to_date}'"
    conditions += " AND gle.voucher_type = 'Purchase Invoice'"
    conditions += f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''

    pi_data = frappe.db.sql(f"""
        SELECT 
            gle.name, 
            pii.parent AS si_name,
            SUBSTRING_INDEX(pii.item_code, ':', 1) AS item_code,
            pii.item_name,
            pii.item_group,
            pii.description AS item_series_description,
            pii.rate,
            pii.qty,
            pii.base_net_amount AS amount,
            pii.tile_quality,

            pi_final.total,
            pi_final.taxes_and_charges_added AS taxes,

            ig.sqf_calculation,
            item.is_tile

        FROM `tabGL Entry` AS gle

        -- Base PI (from GLE)
        JOIN `tabPurchase Invoice` AS pi 
            ON pi.name = gle.voucher_no

        -- Possible reference PI
        LEFT JOIN `tabPurchase Invoice` AS pi_ref 
            ON pi_ref.name = pi.pi_ref

        -- Choose which PI is effective (pi_ref if exists, else pi)
        JOIN `tabPurchase Invoice` AS pi_final
            ON pi_final.name = COALESCE(pi.pi_ref, gle.voucher_no)

        -- Items from that effective PI
        JOIN `tabPurchase Invoice Item` AS pii 
            ON pii.parent = pi_final.name

        LEFT JOIN `tabItem Group` AS ig 
            ON pii.item_group = ig.name
        LEFT JOIN `tabItem` AS item 
            ON pii.item_code = item.item_code
        WHERE {conditions};
    """, as_dict=True)

    
    purchase_invoice_map = {}
    total_taxes_and_charges = {}
    additional_details = {}
    for row in pi_data:
        # Store taxes and additional details per GL Entry (name)
        total_taxes_and_charges[row.name] = row.taxes
        # additional_details[row.name] = {
        #     "apply_for_customer_credit_point_amount": row.apply_for_customer_credit_point_amount or 0,
        #     "apply_for_advance_payment_discount_amount": row.apply_for_advance_payment_discount_amount or 0,
        #     "discount_amount": row.discount_amount or 0,
        #     "tax_paid": row.tax_paid,
        #     "total_taxes_and_charges": row.total_taxes_and_charges or 0,
        #     "grand_total": row.grand_total,
        #     "total": row.total
        # }
        # Map items by GL Entry (name)
        purchase_invoice_map.setdefault(row.name, []).append({
            "item_name": row.item_name,
            "item_series_description": row.item_series_description,
            "rate": row.rate,
            "qty": row.qty,
            "amount": row.amount,
            "area":row.sqf_calculation,
            "is_tile":row.is_tile,
            "tile_quality":row.tile_quality
        })
    return purchase_invoice_map, total_taxes_and_charges, additional_details

def html_purchase_invoice_data(purchase_invoice_map, total_taxes_and_charges, additional_details):
    table = ""
    for gl_entry, items in purchase_invoice_map.items():
        for item in items:
            # format values
            item_name = item.get("item_name", "")
            rate = float(item.get("rate", 0))       # numeric rate
            amount = float(item.get("amount", 0))   # numeric amount
            area = float(item.get("area", 0)) or 1  # avoid division by zero
            qty = float(item.get("qty", 1))         # default 1 if missing
            tile_quality = item.get("tile_quality")
            # raw math
            per_area_rate = rate / area

            # formatted display
            formatted_rate = frappe.format(rate, {'fieldtype': 'Currency', 'precision': 2})
            formatted_amount = frappe.format(amount, {'fieldtype': 'Currency', 'precision': 2})
            formatted_per_area = frappe.format(per_area_rate, {'fieldtype': 'Currency', 'precision': 2})
            is_tile = item.get("is_tile",0)
            # add row
            if is_tile:
                table += f"""
                    <span style="display:block;font-size:13px;font-weight:400 !important;">
                        {f"{tile_quality} - " if tile_quality else ""}{item_name}
                    </span>
                    <span style="display:block;font-size:12px;">
                        {qty} × {formatted_per_area} × {area} = <strong>{formatted_amount}</strong>
                    </span>
                """
            else:
                table += f"""
                    <span style="display:block;font-size:13px;font-weight:400 !important;">
                        {f"{tile_quality} - " if tile_quality else ""}{item_name}
                    </span>
                    <span style="display:block;font-size:12px;">
                        {is_tile}
                        {qty} × {formatted_rate} = <strong>{formatted_amount}</strong>
                    </span>
                """

        # show taxes if any
        details = additional_details.get(gl_entry, {})
        if not details.get("tax_paid"):
            taxes = frappe.format(total_taxes_and_charges.get(gl_entry, 0), {'fieldtype': 'Currency', 'precision': 2})
            table += f"""
                <span style="display:block;font-size:13px;font-weight:bold;">
                    Taxes & Charges = <strong>{taxes}</strong>
                </span>
            """

    return table



def get_columns(filters):
    currency = get_company_currency(filters.company)
    columns = [
        {
            "label": _("Posting Date"),
            "fieldname": "posting_date",
            "fieldtype": "Date",
            "width": 90
        },
        {
            "fieldname": "currency",
            "label": _("Currency"),
            "fieldtype": "Link",
            "options": "Currency",
            "hidden": 1
        },
        {
            "fieldname": "currency_symbol",
            "label": _("Currency Symbol"),
            "fieldtype": "Data",
            "hidden": 1
        },
        {
            "label": _("Voucher Type"),
            "fieldname": "voucher_type",
            "width": 100
        },
        {
            "label": _("Voucher No"),
            "fieldname": "voucher_no",
            "fieldtype": "Dynamic Link",
            "options": "voucher_type",
            "width": 120
        },
                {
            "label": _("Link No"),
            "fieldname": "reference_doc",
            "fieldtype": "Dynamic Link",
            "options": "voucher_type",
            "width": 120
        },
        {
            "label": _("Party"),
            "fieldname": "party",
            "fieldtype": "Dynamic Link",
            "options": "party_type",
            "width": 120
        },
        {
            "label": _("Account"),
            "fieldname": "account",
            "fieldtype": "Link",
            "options": "Account",
            "width": 180,
            "hidden": 1
        },
        {
            "label": _("Qty"),
            "fieldname": "qty",
            "fieldtype": "Float",
            "width": 80
        },
        {
            "label": _("Billed Debit ({0})".format(currency)),
            "fieldname": "billed_debit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Cash Debit ({0})".format(currency)),
            "fieldname": "cash_debit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Total Debit ({0})".format(currency)),
            "fieldname": "total_debit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Billed Credit ({0})".format(currency)),
            "fieldname": "billed_credit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Cash Credit ({0})".format(currency)),
            "fieldname": "cash_credit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Total Credit ({0})".format(currency)),
            "fieldname": "total_credit",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 100
        },
        {
            "label": _("Billed Balance ({0})".format(currency)),
            "fieldname": "billed_balance",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 130
        },
        {
            "label": _("Cash Balance ({0})".format(currency)),
            "fieldname": "cash_balance",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 130
        },
        {
            "label": _("Total Balance ({0})".format(currency)),
            "fieldname": "total_balance",
            "fieldtype": "Currency",
            "options": "currency",
            "width": 130
        },
        {
            "label": _("Party Type"),
            "fieldname": "party_type",
            "fieldtype": "Link",
            "options": "Party Type",
            "width": 100
        },
        {
            "label": _("GL Entry"),
            "fieldname": "name",
            "fieldtype": "Link",
            "options": "GL Entry",
            "width": 100
        },
        {
            "label": _("Primary Customer"),
            "fieldname": "primary_customer",
            "fieldtype": "Link",
            "options": "Customer",
            "width": 120
        },	
        {
            "label": _("Sales Head"),
            "fieldname": "sales_head",
            "fieldtype": "Link",
            "options": "Sales Person",
            "width": 120
        },
        {
            "label": _("Regional Sales Manager"),
            "fieldname": "regional_sales_manager",
            "fieldtype": "Link",
            "options": "Sales Person",
            "width": 120
        },	
        {
            "label": _("Remark"),
            "fieldname": "remark",
            "fieldtype": "data",
            "width": 120
        },
        {
            "label": _("Create Account Reco Entry"),
            "fieldname": "create_account_reco_entry",
            "fieldtype": "button",
            "width": 120
        },
    ]
    return columns

@frappe.whitelist()
def create_account_reco_entry(posting_date,company,alternate_company,alternate_account,account,reconciled_amount,alternate_reconciled_amount,party_type,party):
    doc = frappe.new_doc("Account Reco")
    doc.posting_date = posting_date
    doc.company = company
    doc.account = account
    doc.reconciled_amount = reconciled_amount
    doc.party_type = party_type
    doc.party = party
    doc.save(ignore_permissions=True)
    doc.submit()

    doc2 = frappe.new_doc("Account Reco")
    doc2.posting_date = posting_date
    doc2.company = alternate_company
    doc2.reconciled_amount = alternate_reconciled_amount
    doc2.account = alternate_account
    doc2.party_type = party_type
    doc2.party = party
    doc2.save(ignore_permissions=True)
    doc2.submit()

    frappe.msgprint('Transactions has been cancelled')


@frappe.whitelist()
def save_report(filters, data):
    import os
    import re
    from frappe.utils import now_datetime
    import frappe
    import json

    filters = frappe.parse_json(filters)
    data = frappe.parse_json(data)  # convert JSON string to Python list/dict

    parties = []

    def get_party_name(party_type, party):
        """Return the readable name for the given party based on party_type."""
        if not party_type or not party:
            return ""
        fieldname_map = {
            "Customer": "customer_name",
            "Supplier": "supplier_name"
        }
        fieldname = fieldname_map.get(party_type, "name")
        return frappe.db.get_value(party_type, party, fieldname) or party

    # 1️⃣ Add party from filters first
    if filters.get("party_type") and filters.get("party"):
        filter_party_name = get_party_name(filters.get("party_type").strip(), filters.get("party").strip())
        if filter_party_name and filter_party_name.strip():
            parties.append(filter_party_name.strip())

    # 2️⃣ Add remaining unique parties from data
    added = set(parties)
    for row in data:
        party_type = (row.get("party_type") or "").strip()
        party = (row.get("party") or "").strip()
        if party and party_type:
            name = get_party_name(party_type, party)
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
	{{ frappe.utils.formatdate(filters.from_date) }}
	{{ _("to") }}
	{{ frappe.utils.formatdate(filters.to_date) }}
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
			{% elif loop.index0 == (data|length - 4) %}
				<td width="16%" valign="top" colspan="2">
					<p  align="center">
						<b><strong>Total</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 3) %}
				<td width="16%" valign="top" colspan="2">
					<p s align="center">
						<b><strong>Closing Balance</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 2) %}
			{% elif loop.index0 == (data|length - 1) %}
			{% else %}
				<td width="6%">
					<p >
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

            {% if loop.index0 not in [(data|length - 2), (data|length - 1)] %}
			<td width="8%" valign="top">
                    {% if loop.index0 not in [0, (data|length - 3)] %}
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
								{% if filters.print_with_item == 1 %}
									{{ entry.si_details }}
								{% endif %}
							{% endif %}
							{% if entry.voucher_no == "Total" %}
								<p ><strong>Qty: {{ entry.qty }}</strong></p>
							{% endif %}
							<p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_debit) }}</p>
							<p align="right"><span style="float:left;font-weight:bold">Other:</span> {{ frappe.utils.fmt_money(entry.cash_debit) }}</p>
						{% endif %}
					{% endif %}
				{% endif %}
				{% endif %}
			</td>

            {% if loop.index0 not in [(data|length - 2), (data|length - 1)] %}
			<td width="12%" valign="top">
                    {% if loop.index0 not in [0, (data|length - 3)] %}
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
				{% endif %}
			</td>

				{% if loop.index0 not in [ (data|length - 1), (data|length - 2)] %}
			<td width="5%" valign="top">
                <div style="font-size:16px;" align="right">
                    <strong>{{ frappe.utils.fmt_money(entry.total_balance or 0) }}</strong>
                </div>
                <p align="right"> <span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_balance or 0) }}</p>
                <p align="right"><span style="float:left;font-weight:bold">Cash:</span> {{ frappe.utils.fmt_money(entry.cash_balance or 0) }}</p>
                {% endif %}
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
        "frappe": frappe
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

    shareable_link = f"https://2b00.s3.eu-west-1.amazonaws.com/{safe_filename}"
    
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

    shareable_link = f"https://2b00.s3.eu-west-1.amazonaws.com/{file_doc.dfp_external_storage_s3_key}"

    return {
        "status": "success",
        "file_url": shareable_link
    }

import frappe
import re

@frappe.whitelist()
def save_direct_report(filters, data):
    filters = frappe.parse_json(filters)
    data = frappe.parse_json(data)

    template_path = frappe.get_app_path(
        "ceramic",
        "ceramic",
        "report",
        "party_ledger_ceramic_with_primary_customer",
        "party_ledger_ceramic_with_primary_customer.html"
    )

    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()

    # Wrap the whole template in raw block
    # Then selectively allow {{ ... }} expressions for context variables
    # For example, replace {{ filters }} and {{ data }} with placeholders first
    template = re.sub(r"\{\{\s*(filters|data)\s*\}\}", r"@@\1@@", template)

    # Wrap everything else in raw
    template = "{% raw %}" + template + "{% endraw %}"

    # Restore context placeholders as real Jinja expressions
    template = template.replace("@@filters@@", "{{ filters }}")
    template = template.replace("@@data@@", "{{ data }}")

    context = {
        "filters": filters,
        "data": data,
        "_": frappe._,
        "frappe": frappe
    }

    try:
        html = frappe.render_template(template, context)
    except Exception as e:
        frappe.throw("Nhi ho rha")
        frappe.log_error(f"Template rendering failed: {e}", "save_report")
        html = template  # fallback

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

    # Replace any unsafe characters with underscore
    safe_filename = re.sub(r'[^a-zA-Z0-9_\- ]', "_", raw_filename) + ".html"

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

    shareable_link = f"https://erp.millenniumtiles.com:51264/api/method/ceramic.api.serve_html_file?filename={safe_filename}"
    
    # Create the File DocType 
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": safe_filename,
        "folder": folder_doc,
        "is_private": 0,
        "content": None,
        "attached_to_doctype": None,
        "attached_to_name": None,
        "shareable_link":shareable_link
    })

    # Manually set the file path for Frappe to recognize
    file_doc.file_url = f"/files/HTML Reports/{safe_filename}"
    
    # Insert the document
    file_doc.insert(ignore_permissions=True)
    frappe.db.commit()

    return {
        "status": "success",
        "file_url": shareable_link
    }