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

from erpnext import get_company_currency

# Whatsapp Import Start:
from PIL import Image
from io import BytesIO
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support.ui import Select
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
#Ritik's code changes start
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager, ChromeType
#Ritik's code changes end
# from selenium.webdriver.firefox.options import Options
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException

# Whatapp Import End

def execute(filters=None):
    if not filters:
        return [], []
    
    account_details = {}
    validate_filters(filters, account_details)

    if filters.get('180_days'): filters.from_date = add_to_date(filters.to_date, days=-180)

    columns = get_columns(filters)
    res = get_result(filters, account_details)
    # frappe.msgprint(str(res))
    data = process_data(filters, res)
    return columns, data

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
    # reference_doc_map = {(i.voucher_no): (i.credit, i.debit, i.balance,i.qty, i.si_details) for i in res if i.company == filters.company and i.reference_doc}
    reference_doc_map = {
        i.voucher_no: (i.credit, i.debit, i.balance, i.qty, i.bill_no)
        for i in res
            if i.company == filters.company and i.reference_doc
    }

    # else:
    # 	reference_doc_map = {(i.party, i.voucher_no): (i.credit, i.debit, i.balance, i.qty) for i in res if i.company == filters.company and i.reference_doc}

    for d in res:
        if filters.get('show_only_unlinked_transactions') and (d.authority == 'Authorized' and d.reference_doc):
            continue
        elif filters.get('show_only_unlinked_transactions') and d.authority == 'Unauthorized':
            continue
        elif not filters.get('show_unlinked_transactions') and d.authority == 'Authorized' and not d.reference_doc:
            continue
        flag = False
                     
        if d.company != filters.company:
            flag = True
            d.billed_credit = d.credit
            d.billed_debit = d.debit
            d.billed_balance = d.balance

            # Replace line 124 with:
            if d.reference_doc in reference_doc_map:
                # d.total_credit, d.total_debit, d.total_balance, d.qty, d.si_details = reference_doc_map[(d.reference_doc)]
                d.total_credit, d.total_debit, d.total_balance, d.qty, d.bill_no = reference_doc_map[(d.reference_doc)]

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
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''
    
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
            data += [{
                "voucher_no": 'Closing',
                "party": party,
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
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''
    having_cond = f" HAVING primary_customer = '{filters.primary_customer}'" if filters.get('primary_customer') else ''
    primary_customer_pe_fields = f", pe.reference_doctype as pe_ref_doctype, pe.reference_docname as pe_ref_doc" if filters.get('primary_customer') else ''
    # IFNULL(jv.primary_customer, IFNULL(si.primary_customer, IFNULL(pe.primary_customer, gle.party))) as primary_customer,
    data = frappe.db.sql(f"""
        SELECT 
            gle.name, gle.posting_date, gle.account, gle.party_type, gle.party, sum(gle.debit) as debit, sum(gle.credit) as credit,
            gle.voucher_type, gle.voucher_no, SUM(gle.debit - gle.credit) AS balance, gle.cost_center, gle.company,jv.total_credit,
            IFNULL(IF(jv.primary_customer = '', null, jv.primary_customer), IFNULL(IF(si.primary_customer = '', null, si.primary_customer), IFNULL(IF(pe.primary_customer = '', null, pe.primary_customer), gle.party))) as primary_customer,
            IFNULL(pi.total_qty, IFNULL(si.total_qty, 0)) as qty,
            IFNULL(si.is_return, 0) as is_return, jv.user_remark as remark,
            IFNULL(si.authority, IFNULL(pi.authority, IFNULL(pe.authority,jv.authority))) as authority,
            si.sales_head, si.regional_sales_manager,
            IFNULL(pi.bill_no) as bill_no,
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
    if filters.get('print_with_item') and filters.get('party_type') == "Customer" : #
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
    if filters.get('print_with_item') and filters.get('party_type') == "Supplier":
        purchase_invoice_map, total_taxes_and_charges, additional_details = get_purchase_invoice_data(filters)
        for d in data:
            
            try:
                d.pi_details = html_purchase_invoice_data(
                    {d.name: purchase_invoice_map.get(d.name, [])},
                    {d.name: total_taxes_and_charges.get(d.name, 0)},
                    {d.name: additional_details.get(d.name, {})}
                )
            except KeyError as e:
                d.pi_details = ''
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
    conditions += f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''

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

# def html_purchase_invoice_data(purchase_invoice_map, total_taxes_and_charges, additional_details):
#     table = ""
#     for gl_entry, items in purchase_invoice_map.items():
#         for item in items:
#             # Format all values first
#             # formatted_sqf_rate = frappe.format(item["sqf_price_list_rate"], {'fieldtype': 'Currency', 'precision': 2})
#             # formatted_discount = frappe.format(item["discount_percentage"], {'fieldtype': 'Float', 'precision': 1})
#             formatted_rate = frappe.format(item.get("rate", 0), {'fieldtype': 'Currency', 'precision': 2})
#             # formatted_amount = frappe.format(item["amount"], {'fieldtype': 'Currency', 'precision': 2})
            
#             item_name = item.get("item_name", "")
#             # item_series_description = item["item_series_description"]
#             # print_value = item["print_value"]
#             # base_description = item_series_description if item_series_description else item_name
#             # item_description = f"{base_description} [{print_value}]" if print_value else base_description
            
#             qty = item.get("qty", 0)
#             table += f"""
#                 <tr>
#                     <td>{item_name}</td>
#                     <td>{qty}</td>
#                     <td>{formatted_rate}</td>
#                 </tr>
#             """
#             # sqf_exists = item["sqf_exists"]
#             # sqf_calculation = item["sqf_calculation"]

#         #     table += f"""<p style="font-size:13px;font-weight:bold;">{item_description}</p>"""
            
#         #     if sqf_exists == "Yes":
#         #         if item["discount_percentage"] and item["discount_percentage"] > 0 and item["sqf_price_list_rate"] > 0:
#         #             table += f"""
#         #                 <p style="font-size:12px">
#         #                     {qty} x [{formatted_sqf_rate}-{formatted_discount}% = {formatted_rate}] × {sqf_calculation} = 
#         #                     <span><strong>{formatted_amount}</strong></span>
#         #                 </p>
#         #             """
#         #         else:
#         #             table += f"""
#         #                 <p style="font-size:12px">
#         #                     {qty} x {formatted_rate} × {sqf_calculation} = 
#         #                     <span><strong>{formatted_amount}</strong></span>
#         #                 </p>
#         #             """
#         #     else:
#         #         table += f"""
#         #             <p style="font-size:12px">
#         #                 {qty} x {formatted_rate} = 
#         #                 <span><strong>{formatted_amount}</strong></span>
#         #             </p>
#         #         """

#         # # Format discount and tax values
#         # details = additional_details.get(gl_entry, {})
#         # if details.get("apply_for_customer_credit_point_amount"):
#         #     credit_point = frappe.format(details['apply_for_customer_credit_point_amount'], {'fieldtype': 'Currency', 'precision': 2})
#         #     table += f"""
#         #         <p style="font-size:13px;font-weight:bold;">
#         #             <span><strong>Credit Point Discount = {credit_point}</strong></span>
#         #         </p>
#         #     """
#         # if details.get("apply_for_advance_payment_discount_amount"):
#         #     advance_discount = frappe.format(details['apply_for_advance_payment_discount_amount'], {'fieldtype': 'Currency', 'precision': 2})
#         #     table += f"""
#         #         <p style="font-size:13px;font-weight:bold;">
#         #             <span><strong>Advance Payment Discount = {advance_discount}</strong></span>
#         #         </p>
#         #     """
#         # if details.get("discount_amount"):
#         #     total_discount = frappe.format(details['discount_amount'], {'fieldtype': 'Currency', 'precision': 2})
#         #     table += f"""
#         #         <p style="font-size:13px;font-weight:bold;">
#         #             <span><strong>Total Discount = {total_discount}</strong></span>
#         #         </p>
#         #     """
#         # if not details.get("tax_paid"):
#         #     taxes = frappe.format(details['total_taxes_and_charges'], {'fieldtype': 'Currency', 'precision': 2})
#         #     table += f"""
#         #         <p style="font-size:13px;font-weight:bold;">
#         #             <span><strong>Taxes & Charges = {taxes}</strong></span>
#         #         </p>
#         #     """

#     return table

# def html_sales_invoice_data(sales_invoice_map, total_taxes_and_charges, additional_details):
#     table = ""
#     for gl_entry, items in sales_invoice_map.items():
#         # Total quantity for the invoice
#         total_qty = sum(item["qty"] for item in items)
#         # table += f"<p><strong>Qty: {total_qty}</strong></p>"
        
#         # Item details
#         for item in items:
#             item_name = item["item_name"]
#             item_series_description = item["item_series_description"]
#             print_value = item["print_value"]
#             # Combine item_series_description and print_value
#             base_description = item_series_description if item_series_description else item_name
#             item_description = f"{base_description} ({print_value})" if print_value else base_description
            
#             qty = item["qty"]
#             rate = item["rate"]
#             amount = item["amount"]
#             sqf_exists = item["sqf_exists"]
#             sqf_calculation = item["sqf_calculation"]
#             discount_percentage = item["discount_percentage"]
#             sqf_price_list_rate = item["sqf_price_list_rate"]

#             table += f"""<p style="font-size:13px;font-weight:bold;">{item_description}</p>"""
#             if sqf_exists == "Yes":
#                 if discount_percentage and discount_percentage > 0:
#                    table += f"""
#                     <p style="font-size:12px">
#                         {qty} x  [{frappe.format(sqf_price_list_rate, {{'fieldtype': 'Currency','precision': 2}})}-{frappe.format(discount_percentage, {{'fieldtype': 'Float', 'precision': 1}})}% = {frappe.format(rate, {{'fieldtype': 'Currency','precision': 2}})}] 
#                         × {sqf_calculation} = <span><strong>{frappe.format(amount, {{'fieldtype': 'Currency','precision': 2}})}</strong></span>
#                     </p>
#                 """
#                 else:
#                     table += f"""
#                         <p style="font-size:12px">
#                             {qty} x  {frappe.format(rate, {'fieldtype': 'Currency','precision': 2})} × {sqf_calculation} = 
#                             <span><strong>{frappe.format(amount, {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                         </p>
#                     """
#             else:
#                 table += f"""
#                     <p style="font-size:12px">
#                         {qty} x  {frappe.format(rate, {'fieldtype': 'Currency','precision': 2})} = 
#                         <span><strong>{frappe.format(amount, {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                     </p>
#                 """

#         # Discounts and taxes
#         details = additional_details.get(gl_entry, {})
#         if details.get("apply_for_customer_credit_point_amount"):
#             table += f"""
#                 <p style="font-size:13px;font-weight:bold>
#                     <span><strong>Credit Point Discount = {frappe.format(details['apply_for_customer_credit_point_amount'], {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                 </p>
#             """
#         if details.get("apply_for_advance_payment_discount_amount"):
#             table += f"""
#                 <p style="font-size:13px;font-weight:bold>
#                     <span><strong>Advance Payment Discount = {frappe.format(details['apply_for_advance_payment_discount_amount'], {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                 </p>
#             """
#         if details.get("discount_amount"):
#             table += f"""
#                 <p style="font-size:13px;font-weight:bold>
#                     <span><strong>Total Discount = {frappe.format(details['discount_amount'], {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                 </p>
#             """
#         if not details.get("tax_paid"):
#             table += f"""
#                 <p style="font-size:13px;font-weight:bold>
#                     <span><strong>Taxes & Charges = {frappe.format(details['total_taxes_and_charges'], {'fieldtype': 'Currency','precision': 2})}</strong></span>
#                 </p>
#             """

#     return table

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

# Whatsapp Manager Start:

@frappe.whitelist()
def get_report_data_pdf(filters):
    report = frappe.get_doc("Report","Party Ledger Ceramic")
    filters = frappe.parse_json(filters) if filters else {}

    columns, data = report.get_data(user = frappe.session.user,
        filters = filters, as_dict=True, ignore_prepared_report=True)

    return columns, data


@frappe.whitelist()
def generate_report_pdf(html,filters):
    filters = json.loads(filters)
    filecontent = get_pdf(html,{"orientation":"Portrait"})
    pdf_hash = frappe.utils.generate_hash(length=10)
    try:
        primary_customer = filters['primary_customer']
    except:
        primary_customer = None
    if not primary_customer:
        file_name = "party_ledger_ceramic" + pdf_hash + ".pdf"
    else:
        file_name = primary_customer + pdf_hash + ".pdf"
    file_data = save_file(file_name, filecontent, "Report","Party Ledger Ceramic",is_private=1)
    return {"file_name":file_name,"file_url":file_data.file_url,'filters':filters}

@frappe.whitelist()
def whatsapp_login_check():
    user = frappe.db.get_value("User",{'default_user':1},'name')

    profiledir = os.path.join("./profiles/", "{}".format(user))
    if not os.path.exists(profiledir):
        os.makedirs(profiledir)

    options = webdriver.ChromeOptions()
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/66.0.3359.139 Safari/537.36")
    options.add_argument("--headless=new")
    options.add_argument("user-data-dir={}".format(os.path.join("./profiles/", "{}".format(frappe.session.user))))
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-crash-reporter")
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-gpu')
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--remote-debugging-port=9222")
    options.add_argument("--user-data-dir=/tmp/chrome-profile")
    options.binary_location = "/snap/bin/chromium"
    # options.binary_location = "/snap/bin/chromium"   # 👈 ensure this path is correct    
    service = Service(ChromeDriverManager().install())

    # Create driver instance
    driver = webdriver.Chrome(service=service, options=options)

    driver.get("https://web.whatsapp.com/")
    loggedin = False

    try:
        WebDriverWait(driver, 180).until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.two' + ',' + 'canvas')))
    except:
        ss_name_first =  'whatsapp error ' + frappe.session.user + 'first' +  frappe.generate_hash(length=5) +'.png'
        f_first = save_file(ss_name_first, '', '','')
        driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ f_first.file_name)
        error_log_first = frappe.log_error(frappe.get_traceback(),"Unable to connect your whatsapp")
        f_first.db_set('attached_to_doctype','Error Log')
        f_first.db_set('attached_to_name',error_log_first.name)
        frappe.db.commit()
        driver.quit()
        return False

    try:
        driver.find_element_by_css_selector('.two')
        loggedin = True
    except NoSuchElementException:
        element = driver.find_element_by_css_selector('canvas')
    except:
        ss_name_second =  'whatsapp error ' + frappe.session.user + 'second' + frappe.generate_hash(length=5) + '.png'
        f_second = save_file(ss_name_second, '', '','')
        driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ f_second.file_name)
        error_log_second = frappe.log_error(frappe.get_traceback(),"Unable to connect your whatsapp")
        f_second.db_set('attached_to_doctype','Error Log')
        f_second.db_set('attached_to_name',error_log_second.name)
        frappe.db.commit()
        driver.quit()
        return False

    if not loggedin:
        qr_hash = frappe.generate_hash(length = 15)
        path_private_files = frappe.get_site_path('public','files') + '/{}.png'.format(user + qr_hash)
        try:
            driver.find_element_by_css_selector('._1a-np')
            driver.find_element_by_name('rememberMe').click()
        except:
            pass
        try:
            WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.CSS_SELECTOR, 'canvas')))
        except:
            ss_name_third =  'whatsapp error ' + frappe.session.user + 'third' + frappe.generate_hash(length=5) +'.png'
            f_third = save_file(ss_name_third, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ f_third.file_name)
            error_log_third = frappe.log_error(frappe.get_traceback(),"Unable to generate QRCode")
            f_third.db_set('attached_to_doctype','Error Log')
            f_third.db_set('attached_to_name',error_log_third.name)
            frappe.db.commit()
            driver.quit()
            return False

        try:
            driver.find_element_by_css_selector("div[data-ref] > span > div").click()
        except:
            pass

        element = driver.find_element_by_css_selector('canvas')
        png = driver.get_screenshot_as_png()
        qr = Image.open(BytesIO(png))
        qr = qr.crop((element.location['x'], element.location['y'], element.location['x'] + element.size['width'], element.location['y'] + element.size['height']))
        qr.save(path_private_files)
        msg = "<img src='/files/{}.png' alt='No Image' data-pagespeed-no-transform>".format(user + qr_hash)
        event = str('Party Ledger Ceramic' + frappe.session.user)
        frappe.publish_realtime(event=event, message=msg,user=frappe.session.user)


        try:
            WebDriverWait(driver, 180).until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.two')))
            driver.quit()
            remove_qr_code(user,qr_hash)
            frappe.db.set_value("System Settings","System Settings","default_login",1)
            # return [driver,user,qr_hash]
        except:
            ss_name_fourth =  'whatsapp error ' + frappe.session.user + 'fourth' + frappe.generate_hash(length=5) + '.png'
            f_fourth = save_file(ss_name_fourth, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ f_fourth.file_name)
            error_log_fourth = frappe.log_error(frappe.get_traceback(),"Unable to Save Profile.")
            f_fourth.db_set('attached_to_doctype','Error Log')
            f_fourth.db_set('attached_to_name',error_log_fourth.name)
            frappe.db.commit()
            driver.quit()
            remove_qr_code(user,qr_hash)
            return False
    else:
        # return [driver,user]
        driver.quit()
        frappe.db.set_value("System Settings","System Settings","default_login",1)


@frappe.whitelist()
def get_report_pdf_whatsapp(mobile_number,content,file_url,file_name,filters):
    if mobile_number.find(" ") != -1:
        mobile_number = mobile_number.replace(" ","")
    if mobile_number.find("+") != -1:
        mobile_number = mobile_number.replace("+","")
    if mobile_number[0] == '9' and mobile_number[1] == '1':
        mobile_number = mobile_number[2:]
    if len(mobile_number) != 10:
        frappe.throw("Please Enter Only 10 Digit Contact Number.")

    # if frappe.db.get_value("System Settings","System Settings","default_login") == '0':
        # whatsapp_login_check()
    # send_msg_background(mobile_number, content, file_url,file_name,filters)
    frappe.enqueue(send_whatsapp_report,queue= "short",mobile_number = mobile_number, content = content, file_url = file_url, file_name = file_name, filters = filters)

def send_whatsapp_report(mobile_number, content, file_url,file_name,filters):
    try:
        filters = json.loads(filters)
        path = frappe.get_site_path('private','files') + "/" + file_name
        path_url = frappe.utils.get_bench_path() + "/sites" + path[1:]

        send_msg = send_media_whatsapp(mobile_number, content, path_url, filters)

        if send_msg == True:
            comment_whatsapp = frappe.new_doc("Comment")
            comment_whatsapp.comment_type = "Info"
            comment_whatsapp.subject = "Whatsapp"
            comment_whatsapp.mobile_no = mobile_number
            comment_whatsapp.comment_email = frappe.session.user
            comment_whatsapp.reference_doctype = "Customer"
            comment_whatsapp.reference_name = filters.get('primary_customer')

            comment_whatsapp.content = "You Have Sent the Whatsapp Message To: " + str(mobile_number) + " At: " + now()

            comment_whatsapp.save(ignore_permissions=True)

            doc = frappe.new_doc("Whatsapp Details")
            message_info = "You Have Sent the Whatsapp Message To: " + str(mobile_number) + " At: " + now()
            doc.primary_customer = filters.get('primary_customer')
            doc.company = filters.get('company')
            doc.status = "Success"
            doc.mobile_no = mobile_number
            doc.from_date = filters.get('from_date')
            doc.to_date = filters.get('to_date')
            doc.message_info = message_info
            doc.message = str(content)
            
            doc.save(ignore_permissions=True)

        
        if not send_msg == True and send_msg:

            doc = frappe.new_doc("Whatsapp Details")
            doc.primary_customer = filters.get('primary_customer')
            doc.company = filters.get('company')
            doc.status = "Fail"
            doc.mobile_no = mobile_number
            doc.from_date = filters.get('from_date')
            doc.to_date = filters.get('to_date')
            doc.message_info = "Failed to Send Message, Please Check Error Log For More Info"
            doc.error_log = send_msg[0]
            doc.message = str(content)

            doc.save(ignore_permissions=True)
            if send_msg[1]:
                error_file = frappe.new_doc("File")
                error_file.file_url = send_msg[1]
                error_file.attached_to_doctype = 'Whatsapp Details'
                error_file.attached_to_name = doc.name
                error_file.flags.ignore_permissions = True
                error_file.insert()

        remove_file_from_os(path)

        frappe.db.sql("delete from `tabFile` where file_name='{}'".format(file_name))
        frappe.db.sql("delete from `tabComment` where reference_doctype='{}' and reference_name='{}' and comment_type='Attachment' and content LIKE '%{}%'"
            .format('Report','Party Ledger Ceramic',file_name))

        frappe.db.commit()
    except Exception as e:
        frappe.log_error(frappe.get_traceback(),"Error in Sending Whatsapp")
        return str(e)
    # if not send_msg == True and send_msg:
    # 	return str(get_url_to_form("Error Log", str(send_msg)))


def send_media_whatsapp(mobile_number, content, path_url, filters):
    # user = frappe.db.get_value("User",{'default_user':1},'name')
    user = frappe.db.get_value("Company",filters.get("company"),"abbr")
    if len(mobile_number) == 10:
        mobile_number = "91" + mobile_number

    profiledir = os.path.join("./profiles/", "{}".format(user))
    if not os.path.exists(profiledir):
        os.makedirs(profiledir)

    options = webdriver.ChromeOptions()
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/66.0.3359.139 Safari/537.36")
    options.add_argument("--headless")
    options.add_argument("user-data-dir={}".format(os.path.join("./profiles/", "{}".format(user))))
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-crash-reporter")
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-gpu')
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-default-browser-check")
    options.binary_location = "/usr/bin/chromium-browser"
    # ✅ Use Service for Selenium 4+
    service = Service("/usr/bin/chromedriver")

    driver = webdriver.Chrome(service=service, options=options)
    driver.get('https://web.whatsapp.com/')
    time.sleep(5)
    try:
        loading = wait.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Loading your chats')]"))
        )
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Loading chats', 'indicator': 'green'},
            user=frappe.session.user
        )
    except:
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Your chats might be already loaded.', 'indicator': 'green'},
            user=frappe.session.user
        )
    loggedin = False

    try:
        WebDriverWait(driver, 180).until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.two' + ',' + 'canvas')))
    except:
        ss_name_first =  'whatsapp error ' + frappe.session.user + 'first' +  frappe.generate_hash(length=5) +'.png'
        # f_first = save_file(ss_name_first, '', '','')
        driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_first)
        error_log_first = frappe.log_error(frappe.get_traceback(),"Unable to connect your whatsapp")
        f_first = frappe.new_doc("File")
        f_first.file_url = "/files/"+ss_name_first
        f_first.attached_to_doctype = 'Error Log'
        f_first.attached_to_name = error_log_first.name
        f_first.flags.ignore_permissions = True
        f_first.insert()
        frappe.db.set_value("System Settings","System Settings","default_login",0)
        frappe.db.commit()
        driver.quit()
        return [error_log_first.name, f_first.file_url]

    try:
        driver.find_element(By.CSS_SELECTOR, '.two')
        loggedin = True
    except NoSuchElementException:
        element = driver.find_element(By.CSS_SELECTOR, 'canvas')
    except:
        ss_name_second =  'whatsapp error ' + frappe.session.user + 'second' + frappe.generate_hash(length=5) + '.png'
        # f_second = save_file(ss_name_second, '', '','')
        driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_second)
        error_log_second = frappe.log_error(frappe.get_traceback(),"Unable to connect your whatsapp")
        f_first = frappe.new_doc("File")
        f_first.file_url = "/files/"+ss_name_second
        f_first.attached_to_doctype = 'Error Log'
        f_first.attached_to_name = error_log_second.name
        f_first.flags.ignore_permissions = True
        f_first.insert()
        frappe.db.set_value("System Settings","System Settings","default_login",0)
        frappe.db.commit()
        driver.quit()
        return [error_log_second.name, f_first.file_url]
    
    if not loggedin:
        frappe.publish_realtime(
            event='whatsapp_error',
            message={'message': 'No Login Found', 'indicator': 'red'},
            user=frappe.session.user
        )
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Generating QR for Login', 'indicator': 'green'},
            user=frappe.session.user
        )
        qr_hash = frappe.generate_hash(length = 15)
        path_private_files = frappe.get_site_path('public','files') + '/{}.png'.format(user + qr_hash)
        try:
            driver.find_element_by_css_selector('._1a-np')
            driver.find_element_by_name('rememberMe').click()
        except:
            pass
        try:
            WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.CSS_SELECTOR, 'canvas')))
        except:
            ss_name_third =  'whatsapp error ' + frappe.session.user + 'third' + frappe.generate_hash(length=5) +'.png'
            # f_third = save_file(ss_name_third, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_third)
            error_log_third = frappe.log_error(frappe.get_traceback(),"Unable to generate QRCode in whatsapp.")
            f_first = frappe.new_doc("File")
            f_first.file_url = "/files/"+ss_name_third
            f_first.attached_to_doctype = 'Error Log'
            f_first.attached_to_name = error_log_third.name
            f_first.flags.ignore_permissions = True
            f_first.insert()
            frappe.db.commit()
            driver.quit()
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Failed to Create Login QR', 'indicator': 'red'},
                user=frappe.session.user
            )
            return [error_log_third.name, f_first.file_url]

        try:
            driver.find_element_by_css_selector("div[data-ref] > span > div").click()
        except:
            pass
        
        # try:
        # 	WebDriverWait(driver, 60).until(EC.visibility_of_element_located((By.XPATH, '//canvas[@aria-label="Scan me!"]')))
        # except:
        # 	frappe.log_error("Error in whatsapp")

        png = driver.get_screenshot_as_png()
        page_for_login = Image.open(BytesIO(png))

        # Create consistent paths
        filename = user + qr_hash + "whatsapp.png"
        qr_filename = user + qr_hash + ".png"  # For cropped QR

        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Saving QR Image', 'indicator': 'red'},
            user=frappe.session.user
        )
        # Use Frappe's public files directory
        public_files_path = frappe.get_site_path("public", "files")
        if not os.path.exists(public_files_path):
            os.makedirs(public_files_path)

        # Full paths
        full_page_path = os.path.join(public_files_path, filename)
        qr_crop_path = os.path.join(public_files_path, qr_filename)

        # Save full page screenshot
        page_for_login.save(full_page_path)

        # Create and save cropped QR
        qr = Image.open(BytesIO(png))
        qr = qr.crop((element.location['x'], element.location['y'], 
                    element.location['x'] + element.size['width'], 
                    element.location['y'] + element.size['height']))
        qr.save(qr_crop_path)  # Use consistent path
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'QR Image Saved', 'indicator': 'red'},
            user=frappe.session.user
        )

        msg = f"<img src='/files/{qr_filename}' alt='No Image' data-pagespeed-no-transform>"
        error_log_test = frappe.log_error(title="QR Image For WhatsApp", 
                                        message=f"Publish realtime qr code whatsapp {qr_crop_path}")

        f_first = frappe.new_doc("File")
        f_first.file_url = f"/files/{filename}"
        f_first.attached_to_doctype = 'Error Log'
        f_first.attached_to_name = error_log_test.name
        f_first.flags.ignore_permissions = True
        f_first.insert()
        frappe.db.commit()

        event = str('Party Ledger Ceramic' + frappe.session.user)
        frappe.publish_realtime(event=event, message=msg, user=frappe.session.user)
        # frappe.log_error(f"publish_realtime {msg}")


        try:
            try:
                WebDriverWait(driver, 120).until(EC.visibility_of_element_located((By.CSS_SELECTOR, '.two')))
            except:
                WebDriverWait(driver, 20).until(EC.visibility_of_element_located((By.XPATH, '//canvas[@aria-label="Scan me!"]')))
            login = frappe.db.set_value("System Settings","System Settings","default_login",1)
        except:
            ss_name_fourth =  'whatsapp error ' + frappe.session.user + 'fourth' + frappe.generate_hash(length=5) + '.png'
            # f_fourth = save_file(ss_name_fourth, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_fourth)
            error_log_fourth = frappe.log_error(frappe.get_traceback(),"Unable to Save Profile in whatsapp.")
            f_first = frappe.new_doc("File")
            f_first.file_url = "/files/"+ss_name_fourth
            f_first.attached_to_doctype = 'Error Log'
            f_first.attached_to_name = error_log_fourth.name
            f_first.flags.ignore_permissions = True
            f_first.insert()
            frappe.db.commit()
            driver.quit()
            remove_qr_code(user,qr_hash)
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Error while Opening Whatsapp', 'indicator': 'green'},
                user=frappe.session.user
            )
            return [error_log_fourth.name, f_first.file_url]

    frappe.publish_realtime(
        event='whatsapp_alert',
        message={'message': 'Authenticated Successfully', 'indicator': 'green'},
        user=frappe.session.user
    )


    link = "https://web.whatsapp.com/send?phone='{}'&text&source&data&app_absent".format(mobile_number)
    driver.get(link)
    try:
        loading = wait.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(),'Loading your chats')]"))
        )
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Loading chats', 'indicator': 'green'},
            user=frappe.session.user
        )
    except:
        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Your chats might be already loaded.', 'indicator': 'green'},
            user=frappe.session.user
        )
    attach_list = []

    frappe.publish_realtime(
        event='whatsapp_alert',
        message={'message': 'Opening Whatsapp', 'indicator': 'green'},
        user=frappe.session.user
    )
    
    try:
        disappearing_msg = driver.find_element_by_css_selector('._2Zdgs')
        disappearing_msg.click()
    except:
        pass

    if content:
        try:
            WebDriverWait(driver, 60).until(EC.visibility_of_element_located((By.XPATH, '//div[@role="textbox" and @contenteditable="true"]')))	
        except:
            ss_name_sixth_1 = 'whatsapp error ' + frappe.session.user + 'sixth 1' + frappe.generate_hash(length=5) +  '.png'
            # f_sixth_1 = save_file(ss_name_sixth_1, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_sixth_1)
            error_log_sixth_1 = frappe.log_error(frappe.get_traceback(),"Unable to send the whatsapp message")
            f_first = frappe.new_doc("File")
            f_first.file_url = "/files/"+ss_name_sixth_1
            f_first.attached_to_doctype = 'Error Log'
            f_first.attached_to_name = error_log_sixth_1.name
            f_first.flags.ignore_permissions = True
            f_first.insert()
            frappe.db.commit()
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Error While Opening chat', 'indicator': 'green'},
                user=frappe.session.user
            )
        try:
            driver.find_element(By.XPATH, '//div[@role="textbox" and @contenteditable="true"]')
        except:
            ss_name_sixth_1 = 'whatsapp error ' + frappe.session.user + 'sixth 1' + frappe.generate_hash(length=5) +  '.png'
            # f_sixth_1 = save_file(ss_name_sixth_1, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_sixth_1)
            error_log_sixth_1 = frappe.log_error(frappe.get_traceback(),"Unable to send the whatsapp message")
            f_first = frappe.new_doc("File")
            f_first.file_url = "/files/"+ss_name_sixth_1
            f_first.attached_to_doctype = 'Error Log'
            f_first.attached_to_name = error_log_sixth_1.name
            f_first.flags.ignore_permissions = True
            f_first.insert()
            frappe.db.commit()
            driver.refresh()
            driver.quit()
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Error While Opening chat', 'indicator': 'green'},
                user=frappe.session.user
            )
            return [error_log_sixth_1.name, f_first.file_url]

        try:
            disappearing_msg = driver.find_element_by_css_selector('._2Zdgs')
            disappearing_msg.click()
        except:
            pass

        frappe.publish_realtime(
            event='whatsapp_alert',
            message={'message': 'Sending Text Message', 'indicator': 'green'},
            user=frappe.session.user
        )
        
        try:
            # input_box = driver.find_element_by_css_selector('.fd365im1')
            #find text box for message conent by title = "Type a message" and role = "role" and contenteditable = "true"
            # input_box = driver.find_element_by_css_selector('.fd365im1')
            input_box = driver.find_element(By.XPATH, '//div[@role="textbox" and @contenteditable="true"]')
            input_box.send_keys(content)
        except:
            ss_name_sixth =  'whatsapp error ' + frappe.session.user + 'sixth' + frappe.generate_hash(length=5) +  '.png'
            # f_sixth = save_file(ss_name_sixth, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_sixth)
            error_log_sixth = frappe.log_error(frappe.get_traceback(),"Error while trying to send the media file in whatsapp.")
            f_first = frappe.new_doc("File")
            f_first.file_url = "/files/"+ss_name_sixth
            f_first.attached_to_doctype = 'Error Log'
            f_first.attached_to_name = error_log_sixth.name
            f_first.flags.ignore_permissions = True
            f_first.insert()
            frappe.db.commit()
            driver.quit()
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Error While Typing Message', 'indicator': 'green'},
                user=frappe.session.user
            )
            return [error_log_sixth.name, f_first.file_url]

        try:
            disappearing_msg = driver.find_element_by_css_selector('._2Zdgs')
            disappearing_msg.click()
        except:
            pass

        try:
            WebDriverWait(driver, 60).until(
                EC.presence_of_all_elements_located((By.XPATH, '//div[@contenteditable="true" and @data-tab]'))
            )

            # Get all matching elements
            input_boxes = driver.find_elements(By.XPATH, '//div[@contenteditable="true" and @data-tab]')

            # Select the second one (index 1)
            input_box = input_boxes[1]

            # 2. Send message text
            input_box.send_keys(content)

            # 3. Press ENTER to send
            input_box.send_keys(Keys.ENTER)
            
        except:
            ss_name_sixth_1 =  'whatsapp error ' + frappe.session.user + 'sixth_1' + frappe.generate_hash(length=5) +  '.png'
            # f_sixth = save_file(ss_name_sixth_1, '', '','')
            driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_sixth_1)
            error_log_sixth_1 = frappe.log_error(frappe.get_traceback(),"Error while trying to send the media file in whatsapp")
            f_sixth_1 = frappe.new_doc("File")
            f_sixth_1.file_url = "/files/"+ss_name_sixth_1
            f_sixth_1.attached_to_doctype = 'Error Log'
            f_sixth_1.attached_to_name = error_log_sixth_1.name
            f_sixth_1.flags.ignore_permissions = True
            f_sixth_1.insert()
            frappe.db.commit()
            driver.quit()
            frappe.publish_realtime(
                event='whatsapp_error',
                message={'message': 'Error While Sending Message', 'indicator': 'green'},
                user=frappe.session.user
            )
            return [error_log_sixth_1.name, f_sixth_1.file_url]

    try:
        disappearing_msg = driver.find_element_by_css_selector('._2Zdgs')
        disappearing_msg.click()
    except:
        pass

    frappe.publish_realtime(
        event='whatsapp_alert',
        message={'message': 'Attaching Report PDF', 'indicator': 'green'},
        user=frappe.session.user
    )
    try:
        input_box = WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.XPATH, '//div[@contenteditable="true" and @data-tab]'))
        )

        # Locate and click the attachment button (paperclip icon)
        attach_button = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'span[data-icon="plus-rounded"]'))
        )
        driver.execute_script("arguments[0].click();", attach_button)

        # Wait for the file input to appear
        file_input = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="file"]'))
        )

        # Upload the file
        frappe.log_error(path_url, "Path Url")
        file_input.send_keys(path_url)
        time.sleep(2) 
        send_button = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.XPATH, '//div[@role="button" and @aria-label="Send" and @aria-disabled="false"]'))
        )

        # Click it safely
        driver.execute_script("arguments[0].click();", send_button)

    except:
        ss_name_eight =  'whatsapp error ' + frappe.session.user + 'eight' + frappe.generate_hash(length=5) +  '.png'
        # f_eight = save_file(ss_name_eight, '', '','')
        driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_eight)
        error_log_eight = frappe.log_error(frappe.get_traceback(),"Error while trying to send the whatsapp message.")
        f_first = frappe.new_doc("File")
        f_first.file_url = "/files/"+ss_name_eight
        f_first.attached_to_doctype = 'Error Log'
        f_first.attached_to_name = error_log_eight.name
        f_first.flags.ignore_permissions = True
        f_first.insert()
        frappe.db.commit()
        driver.quit()
        frappe.publish_realtime(
            event='whatsapp_error',
            message={'message': 'Error While Sending PDF', 'indicator': 'green'},
            user=frappe.session.user
        )
        return [error_log_eight.name, f_first.file_url]

    try:
        disappearing_msg = driver.find_element_by_css_selector('._2Zdgs')
        disappearing_msg.click()
    except:
        pass

    # try:
    #     WebDriverWait(driver, 60).until(EC.visibility_of_element_located((By.CSS_SELECTOR, '._33pCO')))
    #     driver.find_element_by_css_selector('._33pCO').click()

    # except:
    #     ss_name_nine =  'whatsapp error ' + frappe.session.user + 'nine' + frappe.generate_hash(length=5) +  '.png'
    #     # f_eight = save_file(ss_name_nine, '', '','')
    #     driver.save_screenshot(frappe.get_site_path('public','files') + '/'+ ss_name_nine)
    #     error_log_nine = frappe.log_error(frappe.get_traceback(),"Error while trying to send the whatsapp message.")
    #     f_first = frappe.new_doc("File")
    #     f_first.file_url = "/files/"+ss_name_nine
    #     f_first.attached_to_doctype = 'Error Log'
    #     f_first.attached_to_name = error_log_nine.name
    #     f_first.flags.ignore_permissions = True
    #     f_first.insert()
    #     frappe.db.commit()
    #     driver.quit()
    #     return [error_log_nine.name, f_first.file_url]

    frappe.publish_realtime(
        event='whatsapp_alert',
        message={'message': 'Message Sent Successfully 👍', 'indicator': 'green'},
        user=frappe.session.user
    )
    time.sleep(30)
    driver.quit()
    return True


def remove_file_from_os(path):
    if os.path.exists(path):
        os.remove(path)

def remove_qr_code(user,qr_hash):
    qr_path = frappe.get_site_path('public','files') + "/{}.png".format(user + qr_hash)
    remove_file_from_os(qr_path)

# Whatsapp Manager End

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
