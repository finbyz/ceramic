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
from frappe.utils import cint , nowdate
from erpnext import get_company_currency
from frappe.utils import nowdate
from frappe.utils import getdate, cint, flt, add_to_date

from ceramic.api import get_salesperson_permissions
from ceramic.salesperson_permission import validate_party_for_salesperson

def _enforce_salesperson_access(filters: dict):
    #  Reuse your existing function — no duplicate DB query
    permissions = get_salesperson_permissions()

    if not permissions:
        return  # Unrestricted user — let through

    allowed_sps = [p["for_value"] for p in permissions]
    party = filters.get("party") or filters.get("primary_customer")

    if not party:
        return
        

    is_valid = validate_party_for_salesperson(
        party=party,
        salespersons=json.dumps(allowed_sps),
    )

    if not is_valid:
        frappe.throw(
            msg=f"You don't have permission to view data for <b>{party}</b>.",
            title="Access Denied",
            exc=frappe.PermissionError,
        )


def execute(filters=None):
    if not filters:
        return [], []

    _enforce_salesperson_access(filters)


    account_details = {}
    validate_filters(filters, account_details)
    company_currency = get_company_currency(filters.company)

    # Get account reconciliation info
    reco = get_account_reco(filters)
    account_reco_date = reco.get("account_reco_date")
    reconciled_amount = reco.get("reconciled_amount", 0.0)

    ignore_flag = cint(filters.get("ignore_acc_tally_date"))

    # ------------------------------------------
    # Determine effective from_date
    # ------------------------------------------
    original_from_date = filters.from_date
    original_from_date_obj = getdate(original_from_date)
    account_reco_date_obj = getdate(account_reco_date) if account_reco_date else None

    if ignore_flag == 1:
        effective_from_date_obj = original_from_date_obj
    else:
        # Use the earliest date between original_from_date and account_reco_date
        if account_reco_date_obj:
            effective_from_date_obj = max(original_from_date_obj, account_reco_date_obj)
        else:
            effective_from_date_obj = original_from_date_obj

    # Set effective from_date for the report
    filters.original_from_date = original_from_date
    filters.from_date = effective_from_date_obj

    # Apply 180 days filter if selected
    if filters.get('180_days'):
        filters.from_date = add_to_date(filters.to_date, days=-180)

    # Normalize party filter
    if filters.get("party"):
        filters.party = [filters.party] if isinstance(filters.party, str) else list(filters.party)
        if cint(filters.get("show_primary_customers")) == 1:
            filters.party = expand_party_list(filters.party)

    columns = get_columns(filters)

    # Fetch result using effective from_date
    res = get_result(filters, account_details)
    data = process_data(filters, res)
    data = group_by_reference_docname(data)


    # frappe.throw(str(data))
    
    # Append "Account Tallied" row
    if reconciled_amount !=0:
        data.append({
            "voucher_type": f'<button class="btn btn-success btn-xs" data-amount="{reconciled_amount}">{reconciled_amount}</button>',
            "posting_date": account_reco_date_obj,
            "voucher_no": '<button class="btn btn-success btn-xs">Account Tallied</button>',
            "total_debit": "",
            "total_credit": "",
            "total_balance": "",
            "billed_debit": "",
            "billed_credit": "",
            "billed_balance": "",
            "cash_debit": "",
            "cash_credit": "",
            "cash_balance": "",
            "party_type": "Account Tallied",
            "currency": company_currency
        })
    # frappe.throw(str(data))
    return columns, data

def get_opening(filters):
    conditions = (
        f" AND gle.`party_type` = '{filters.party_type}'"
        if filters.get('party_type')
        else " AND gle.`party_type` in ('Customer', 'Supplier')"
    )

    if filters.get("party"):
        party_list = ", ".join(frappe.db.escape(p) for p in filters.party)
        conditions += f" AND gle.`party` IN ({party_list})"

    alternate_company = frappe.db.get_value("Company", filters.company, 'alternate_company')
    company_currency = get_company_currency(filters.company)

    primary_customer_select = group_by_having_conditions = ""
    if filters.get('primary_customer'):
        primary_customer_select = """
            , IFNULL(
                IF(jv.primary_customer='', NULL, jv.primary_customer),
                IFNULL(
                    IF(si.primary_customer='', NULL, si.primary_customer),
                    IFNULL(IF(pe.primary_customer='', NULL, pe.primary_customer), gle.party)
                )
            ) AS primary_customer
        """
        group_by_having_conditions = f"""
            GROUP BY primary_customer
            HAVING primary_customer = '{filters.primary_customer}'
        """

    total_data = get_opening_query(
        primary_customer_select,
        filters.company,
        filters.from_date,
        conditions,
        group_by_having_conditions
    )

    authorized_data = get_opening_query(
        primary_customer_select,
        alternate_company,
        filters.from_date,
        conditions,
        group_by_having_conditions
    )

    # ---- Reco logic (CORRECT ORDER) ----
    reco = get_account_reco(filters)
    account_reco_date = reco.get("account_reco_date")
    account_reco_date_obj = getdate(account_reco_date) if account_reco_date else None

    original_from_date_obj = getdate(filters.from_date)
    ignore_flag = cint(filters.get("ignore_acc_tally_date"))

    show_account_tallied = (
        account_reco_date_obj
        and (ignore_flag == 1 or account_reco_date_obj >= original_from_date_obj)
    )

    return [{
        "voucher_no": "Opening",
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


# def process_data(filters, res):
#     result, closing, condition = [], [], []
#     result += get_opening(filters)
    
#     result += generate_data(filters, res)

#     if filters.get('show_party_wise_closing'):
#         closing = get_party_wise_closing(filters)
    
#     # Use the effective from_date for the opening row display
#     result[0]['posting_date'] = getdate(filters.from_date)
    
#     opening = result[0]
#     total = result[-1]
#     company_currency = get_company_currency(filters.company)
    
#     if filters.get('show_conditional_balance'):
#         condition = get_conditional_balance(filters, result)
#         result += [{}]
#         result += condition
#         result += [{}]

#     if closing:
#         result += [{}]
#         result += closing
#         result += [{}]

#     result.append({
#         "posting_date": filters.to_date,
#         "party": "",
#         "voucher_no": "Closing (Opening + Total)",
#         "total_debit": total['total_debit'] + opening['total_debit'],
#         "total_credit": total['total_credit'] + opening['total_credit'],
#         "total_balance": total['total_balance'],
#         "billed_debit": total['billed_debit'] + opening['billed_debit'],
#         "billed_credit": total['billed_credit'] + opening['billed_credit'],
#         "billed_balance": total['billed_balance'],
#         "cash_debit": total['cash_debit'] + opening['cash_debit'],
#         "cash_credit": total['cash_credit'] + opening['cash_credit'],
#         "cash_balance": total['cash_balance'],
#         "party_type": "== Closing",
#         "currency": company_currency 
#     })
#     return result


def process_data(filters, res):
    result, closing, condition = [], [], []

    result += get_opening(filters)
    result += generate_data(filters, res)

    if filters.get('show_party_wise_closing'):
        closing = get_party_wise_closing(filters)

    # Set opening posting date
    result[0]['posting_date'] = getdate(filters.from_date)

    opening = result[0]
    total = result[-1]
    closing_total = result[-2]
    company_currency = get_company_currency(filters.company)

    if filters.get('show_conditional_balance'):
        condition = get_conditional_balance(filters, result)
        result += [{}]
        result += condition
        result += [{}]

    if closing:
        result += [{}]
        result += closing
        result += [{}]

    # ✅ Closing (Opening + Total) row WITH BUTTONS
    result.append({
        "posting_date": filters.to_date,
        "party": "",
        "voucher_no": "Closing (Opening + Total)",

        "total_debit": total['total_debit'] + opening['total_debit'],
        "total_credit": total['total_credit'] + opening['total_credit'],
        "total_balance": closing_total['total_balance'],

        "billed_debit": total['billed_debit'] + opening['billed_debit'],
        "billed_credit": total['billed_credit'] + opening['billed_credit'],
        "billed_balance": closing_total['billed_balance'],

        "cash_debit": total['cash_debit'] + opening['cash_debit'],
        "cash_credit": total['cash_credit'] + opening['cash_credit'],
        "cash_balance": closing_total['cash_balance'],

        "party_type": "== Closing",
        "currency": company_currency,

        # ✅ Create Journal Entry button
        "create_journal_entry": f"""
        <button style="border:none;background:#5e64ff;color:#fff;
        padding:4px 8px;border-radius:6px;cursor:pointer"
        onclick='confirm_create_journal_entry(
            "{filters.get("party")[0] if filters.get("party") else ""}",
            "{filters.company}",
            "{filters.to_date}",
            {flt(closing_total['total_balance'])}
        )'>
        Create Journal Entry
        </button>
        """,

        # ✅ Account Tallied button
        "create_account_reco_entry": f"""
        <button style="border:none;background:#5e64ff;color:#fff;
        padding:4px 8px;border-radius:6px;cursor:pointer"
        onclick='create_account_reco_entry(
            "{filters.get("party")[0] if filters.get("party") else ""}",
            "{filters.company}",
            "{filters.to_date}",
            {flt(total['total_balance'])}
        )'>
        Account Tallied
        </button>
        """
    })

    return result


def expand_party_list(selected_parties):
    """Expand selected customers to include their primary and sub customers."""

    expanded_parties = set()

    for party in selected_parties:

        # Get primary of selected party
        primary_customer = frappe.db.get_value("Customer", party, "primary_customer")

        if primary_customer:
            # Selected is sub customer → add primary
            expanded_parties.add(primary_customer)

            # Add all customers under same primary
            related_customers = frappe.get_all(
                "Customer",
                filters={"primary_customer": primary_customer},
                pluck="name"
            )
            expanded_parties.update(related_customers)

        else:
            # Selected is primary customer
            expanded_parties.add(party)

            # Add all sub customers
            related_customers = frappe.get_all(
                "Customer",
                filters={"primary_customer": party},
                pluck="name"
            )
            expanded_parties.update(related_customers)

    return list(expanded_parties)

def get_account_reco(filters):
    """
    Returns: dict with keys:
      - account_reco_date -> a date object or None
      - reconciled_amount -> a float (0.0 if not found)
    Notes:
      - If filters.party is a list, uses the first member.
      - If no data found returns {'account_reco_date': None, 'reconciled_amount': 0.0}
    """
    try:
        party = filters.get("party") or filters.get("customer") or filters.get("primary_customer")
        company = filters.get("company")

        # if party is a list, use the first element (you can adapt this behavior if you want something else)
        if isinstance(party, (list, tuple)):
            party = party[0] if party else None

        if not party:
            return {"account_reco_date": None, "reconciled_amount": 0.0}

        if company:
            data = frappe.db.sql("""
                SELECT account_reco_date, reconciled_amount
                FROM `tabSales Team`
                WHERE parent = %s
                AND parenttype = 'Customer'
                AND company = %s
                LIMIT 1
            """, (party, company), as_dict=1)
        else:
            data = frappe.db.sql("""
                SELECT account_reco_date, reconciled_amount
                FROM `tabSales Team`
                WHERE parent = %s
                AND parenttype = 'Customer'
                LIMIT 1
            """, (party,), as_dict=1)

        if not data:
            return {"account_reco_date": None, "reconciled_amount": 0.0}

        row = data[0]

        # account_reco_date may be null/empty
        acct_date = row.get("account_reco_date") or None
        if acct_date:
            acct_date = getdate(acct_date)

        # reconciled_amount should be numeric; default to 0.0 if missing
        reco_amt = flt(row.get("reconciled_amount") or 0.0)

        return {"account_reco_date": acct_date, "reconciled_amount": reco_amt}

    except Exception as e:
        frappe.log_error(f"Error in get_account_reco: {str(e)}", "Account Reco Error")
        return {"account_reco_date": None, "reconciled_amount": 0.0}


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
            # d["create_journal_entry"] = f"""
            # <button style='margin-left:5px;border:none;color:#fff;background-color:#28a745;
            # padding:3px 5px;border-radius:5px;'
            # type='button'
            # onClick='confirm_create_journal_entry("{d.get("party")}", "{filters.get("company")}", "{d.get("posting_date")}", {flt(d.get("total_balance", 0))})'>
            # Create Journal Entry
            # </button>
            # """
        #     d['create_account_reco_entry'] = f"""
        #     <button style='margin-left:5px;border:none;color:#fff;background-color:#5e64ff;
        #     padding:3px 5px;border-radius:5px;'
        #     type='button'
        #     onClick='create_account_reco_entry("{d.get("party")}", "{filters.get("company")}", "{d.get("posting_date")}", {flt(d.get("total_balance", 0))})'>
        #     Account Tallied
        #     </button>
        # """
    data += [{
        "voucher_no": "Total",
        "qty":qty_total,
        "billed_debit": billed_debit_total,
        "billed_credit": billed_credit_total,
        # "billed_balance": billed_balance_total,
        "billed_balance": billed_debit_total - billed_credit_total,
        "cash_debit": cash_debit_total,
        "cash_credit": cash_credit_total,
        # "cash_balance": cash_balance_total,
        "cash_balance": cash_debit_total - cash_credit_total,
        "total_debit": total_debit_total,
        "total_credit": total_credit_total,
        # "total_balance": total_balance_total,
        "total_balance": total_debit_total - total_credit_total,
        "currency":  company_currency,
        "party_type": "== Total"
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
    # Add HAVING clause to filter out zero balances
    having_clause = " HAVING ABS(SUM(gle.debit - gle.credit)) > 0"
    
    data = frappe.db.sql(f"""
        SELECT 
            gle.party as party, 
            SUM(gle.debit) as debit, 
            SUM(gle.credit) as credit, 
            SUM(gle.debit - gle.credit) as balance
            {primary_customer_select}
        FROM
            `tabGL Entry` as gle
            LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
            LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
            LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
            LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
        WHERE 
            gle.is_cancelled = 0 
            AND gle.`company` = '{company}' 
            AND gle.docstatus < 2 
            AND (gle.party is not null and gle.party != '') 
            AND (gle.`posting_date` <= '{to_date}') 
            {conditions} 
        GROUP BY gle.party {group_by_having_conditions}
        {having_clause}
    """, as_dict=True)
    
    return data if data else []

def get_party_wise_closing(filters):
    conditions = f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += " AND gle.`party` in {}".format("(" + ", ".join([f'"{l}"' for l in filters.get('party')]) + ")") if filters.get('party') else ''
    
    alternate_company = frappe.db.get_value("Company", filters.company, 'alternate_company')
    company_currency = get_company_currency(filters.company)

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

        # Calculate draft invoices amount (similar to your template logic)
        draft_amount = frappe.db.sql("""
            SELECT SUM(grand_total) 
            FROM `tabSales Invoice` 
            WHERE customer = %s AND company = %s AND status = 'Draft' AND docstatus = 0
        """, (party, filters.company))
        
        draft_value = flt(draft_amount[0][0]) if draft_amount and draft_amount[0][0] else 0

        # Calculate total outstanding including draft invoices
        total_outstanding = draft_value + total_balance

        # Calculate billed_debit, cash_debit, billed_credit, cash_credit based on your logic
        billed_debit = auth_debit
        billed_credit = auth_credit
        billed_balance = auth_balance
        
        cash_debit = total_debit - billed_debit
        cash_credit = total_credit - billed_credit
        cash_balance = total_balance - billed_balance

        # Only show if total_outstanding is non-zero OR draft_value is non-zero
        if abs(total_outstanding) > 0 or abs(draft_value) > 0 or abs(billed_balance) > 0:
            data += [{
                "voucher_no": "Party Closing",
                "party": party,
                "posting_date": filters.to_date,
                "draft_amount": draft_value,
                
                # Debit fields
                # "billed_debit": billed_debit,
                # "cash_debit": cash_debit,
                # "total_debit": total_debit,
                
                # Credit fields
                # "billed_credit": billed_credit,
                # "cash_credit": cash_credit,
                # "total_credit": total_credit,
                
                # Balance fields
                "billed_balance": billed_balance,
                "cash_balance": cash_balance,
                "total_balance": total_balance,
                "total_outstanding": total_outstanding,
                "currency": company_currency
            }]
    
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
    # party_list = ", ".join(
    #     frappe.db.escape(p) for p in filters.get("party")
    # )
    if filters.get("party"):
        party_list = ", ".join(frappe.db.escape(p) for p in filters.party)
        conditions += f" AND gle.party IN ({party_list})"

    having_cond = f" HAVING primary_customer = '{filters.primary_customer}'" if filters.get('primary_customer') else ''
    primary_customer_pe_fields = f", pe.reference_doctype as pe_ref_doctype, pe.reference_docname as pe_ref_doc" if filters.get('primary_customer') else ''
    
    data = frappe.db.sql(f"""
        SELECT 
            gle.name, gle.posting_date, gle.account, gle.party_type, gle.party, 
            CASE 
                WHEN gle.party_type = 'Customer' THEN cust.customer_name
                WHEN gle.party_type = 'Supplier' THEN supp.supplier_name
                ELSE gle.party
            END as party_name,
            sum(gle.debit) as debit, sum(gle.credit) as credit,
            gle.voucher_type, gle.voucher_no, SUM(gle.debit - gle.credit) AS balance, gle.cost_center, gle.company,
            IFNULL(IF(jv.primary_customer = '', null, jv.primary_customer), IFNULL(IF(si.primary_customer = '', null, si.primary_customer), IFNULL(IF(pe.primary_customer = '', null, pe.primary_customer), gle.party))) as primary_customer,
            IFNULL(pi.total_qty, IFNULL(si.total_qty, 0)) as qty,
            IFNULL(si.is_return, 0) as is_return, jv.user_remark as remark,
            IFNULL(si.authority, IFNULL(pi.authority, IFNULL(pe.authority,jv.authority))) as authority,
            si.sales_head, si.regional_sales_manager, pe.reference_docname,
            IFNULL(si.si_ref, IFNULL(pi.pi_ref, pe.pe_ref), IFNULL(jv.jv_ref, jv.jv_ref)) as reference_doc{primary_customer_pe_fields}
            
        FROM
            `tabGL Entry` as gle
            LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
            LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
            LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
            LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
            LEFT JOIN `tabCustomer` as cust on cust.name = gle.party AND gle.party_type = 'Customer'
            LEFT JOIN `tabSupplier` as supp on supp.name = gle.party AND gle.party_type = 'Supplier'
        WHERE
            gle.is_cancelled = 0 and (gle.transaction_status = 'New' or gle.transaction_status IS NULL)
            {conditions}
        GROUP BY
            gle.voucher_no, gle.party {having_cond}
        ORDER BY
            gle.posting_date ASC,
            CASE 
                WHEN gle.voucher_type = 'Journal Entry' THEN jv.creation
                WHEN gle.voucher_type = 'Sales Invoice' THEN si.creation
                WHEN gle.voucher_type = 'Purchase Invoice' THEN pi.creation  
                WHEN gle.voucher_type = 'Payment Entry' THEN pe.creation
                ELSE gle.creation
            END ASC,
            gle.voucher_type ASC,
            gle.party ASC
    """, as_dict = True)
    
    company_currency = get_company_currency(filters['company'])
    currency_symbol = frappe.db.get_value("Currency", company_currency, "symbol")

    if filters.get('primary_customer'):
        data_map = {}
        new_data = []
        for i in data:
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
        
        # Re-sort the data after processing primary customer payments
        data = sorted(new_data, key=lambda i: (i['posting_date'], i.get('creation', '')))
    
    if filters.get('print_with_item'):
        if filters.get('party_type') != "Supplier":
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
        if filters.get('party_type') == "Supplier":
            purchase_invoice_map, purchase_total_taxes_and_charges, purchase_additional_details = get_purchase_invoice_data(filters)
            for d in data:
                try:
                    d.pi_details = html_purchase_invoice_data(
                        {d.name: purchase_invoice_map.get(d.name, [])},
                        {d.name: purchase_total_taxes_and_charges.get(d.name, 0)},
                        {d.name: purchase_additional_details.get(d.name, {})}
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
            sii.rate as main_rate,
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
            "main_rate":row.main_rate,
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
            # frappe.msgprint(str(item))0
            sqf_rate = item["main_rate"] / item["sqf_calculation"]
            new_formatted_rate = frappe.format(sqf_rate, {'fieldtype': 'Currency', 'precision': 2})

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
                            {qty} x [{formatted_sqf_rate}-{formatted_discount}% = {new_formatted_rate}] × {sqf_calculation}sqft = 
                            <span><strong>{formatted_amount}</strong></span>
                        </p>
                    """
                else:
                    table += f"""
                        <p style="font-size:12px">
                            {qty} x {new_formatted_rate} × {sqf_calculation}sqft = 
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
    values = {}
    
    company_placeholder_list = []
    if filters.company:
        company_placeholder_list.append(filters.company)
        alternate_company = [x.name for x in frappe.get_list("Company", {'alternate_company': filters.company}, 'name')]
        company_placeholder_list += alternate_company

        company_placeholder = ', '.join(f"'{i}'" for i in company_placeholder_list)
        conditions += f" AND gle.company in ({company_placeholder})"

    conditions += " AND gle.`posting_date` >= %(from_date)s"
    conditions += " AND gle.`posting_date` <= %(to_date)s"
    conditions += " AND gle.voucher_type = 'Purchase Invoice'"
    
    values['from_date'] = filters.from_date
    values['to_date'] = filters.to_date
    
    if filters.get('party_type'):
        conditions += " AND gle.`party_type` = %(party_type)s"
        values['party_type'] = filters.party_type
    else:
        conditions += " AND gle.`party_type` in ('Customer', 'Supplier')"
    
    if filters.get('party'):
        conditions += " AND gle.`party` = %(party)s"
        values['party'] = filters.party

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
        WHERE {conditions}
    """, values, as_dict=True)
    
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
            "label": _("Create Journal Entry"),
            "fieldname": "create_journal_entry",
            "fieldtype": "button",
            "width": 120
        },
        {
            "label": _("Create Account Tallied"),
            "fieldname": "create_account_reco_entry",
            "fieldtype": "button",
            "width": 120
        },
    ]
    return columns



# ----------------------------------------------
# This is a main code  

# start main code

# @frappe.whitelist()
# def create_account_reco_entry_backend(party, company, posting_date, total_balance):
#     """Update Customer.sales_team safely and save without tracking changes or version logs."""
#     from frappe.utils import flt

#     if not (party and company):
#         frappe.throw("Customer and Company are required")

#     company_clean = company.strip().lower()
#     customer_doc = frappe.get_doc("Customer", party)
#     found = False

#     for row in customer_doc.get("sales_team", []):
#         row_company_value = (row.company or "").strip().lower()
#         if row_company_value == company_clean:
#             row.account_reco_date = posting_date
#             row.reconciled_amount = flt(total_balance)
#             found = True
#             break

#     if not found:
#         customer_doc.append("sales_team", {
#             "company": company,
#             "account_reco_date": posting_date,
#             "reconciled_amount": flt(total_balance)
#         })

#     # ✅ Disable tracking/versioning just for this save
#     customer_doc.flags.ignore_mandatory = True
#     customer_doc.flags.ignore_permissions = True
#     customer_doc.flags.ignore_version = True  # prevents Version creation
#     customer_doc.flags.ignore_audit = True    # disables track_changes / audit trail
#     customer_doc.flags.no_notify = True       # disables notifications

#     # ✅ Save the doc normally (will run events, but not version logs)
#     customer_doc.save(ignore_permissions=True, ignore_version=True)

#     # ✅ Avoid updating "Modified" / "Modified By"
#     frappe.db.set_value("Customer", customer_doc.name, {
#         "modified": customer_doc.modified,
#         "modified_by": customer_doc.modified_by
#     }, update_modified=False)

#     frappe.db.commit()

#     frappe.msgprint(f"✅ Account reconciliation updated for {party} ({company}) without track changes.")
#     return f"Account reconciliation updated for {party}"


#  end of main code 
# -------------------------------------------


@frappe.whitelist()
def create_account_reco_entry_backend(party, company, posting_date, total_balance):
    """Update Customer.sales_team and related primary customers without versioning/audit."""
    from frappe.utils import flt

    if not (party and company):
        frappe.throw("Customer and Company are required")

    company_clean = company.strip().lower()
    main_customer = frappe.get_doc("Customer", party)

    # ------------------------------------------------------------
    # ✨ NEW LOGIC: Find related customers using primary_customer field
    # ------------------------------------------------------------
    customers_to_update = set([party])   # Always include the main party

    # Case 1: main customer HAS a primary_customer assigned
    if main_customer.primary_customer:
        primary = main_customer.primary_customer

        linked_customers = frappe.get_all(
            "Customer",
            filters={"primary_customer": primary},
            pluck="name"
        )

        for c in linked_customers:
            customers_to_update.add(c)

    else:
        # Case 2: main customer DOES NOT have primary_customer
        # Check if this customer appears as primary_customer in other customers
        linked_customers = frappe.get_all(
            "Customer",
            filters={"primary_customer": party},
            pluck="name"
        )

        if linked_customers:
            for c in linked_customers:
                customers_to_update.add(c)

    # Remove duplicates & ensure set
    customers_to_update = list(customers_to_update)

    # ------------------------------------------------------------
    # ✨ APPLY UPDATE TO ALL RELEVANT CUSTOMERS
    # ------------------------------------------------------------
    for cust_name in customers_to_update:
        customer_doc = frappe.get_doc("Customer", cust_name)
        found = False

        for row in customer_doc.get("sales_team", []):
            row_company_value = (row.company or "").strip().lower()
            if row_company_value == company_clean:
                row.account_reco_date = posting_date
                row.reconciled_amount = flt(total_balance)
                found = True
                break

        if not found:
            customer_doc.append("sales_team", {
                "company": company,
                "account_reco_date": posting_date,
                "reconciled_amount": flt(total_balance)
            })

        # Disable tracking/versioning
        customer_doc.flags.ignore_mandatory = True
        customer_doc.flags.ignore_permissions = True
        customer_doc.flags.ignore_version = True
        customer_doc.flags.ignore_audit = True
        customer_doc.flags.no_notify = True

        # Save without version increment
        customer_doc.save(ignore_permissions=True, ignore_version=True)

        # Avoid updating modified timestamp
        frappe.db.set_value("Customer", customer_doc.name, {
            "modified": customer_doc.modified,
            "modified_by": customer_doc.modified_by
        }, update_modified=False)

    frappe.db.commit()

    frappe.msgprint(f"✅ Account reconciliation updated for {', '.join(customers_to_update)}")

    return f"Updated: {customers_to_update}"



@frappe.whitelist()
def create_journal_entry_from_report(party, company, posting_date, total_balance, party_type, debit_account=None, credit_account=None):
    try:
        # Validate inputs
        if not all([party, company, posting_date, party_type, debit_account, credit_account]):
            return {"status": "error", "message": _("Missing required parameters")}

        total_balance = flt(total_balance)
        posting_date = getdate(posting_date)

        if total_balance == 0:
            return {"status": "error", "message": _("Cannot create Journal Entry for zero amount")}

        amount = abs(total_balance)
        is_positive = total_balance > 0

        # Validate account existence
        for acc in [debit_account, credit_account]:
            if not frappe.db.exists("Account", acc):
                return {"status": "error", "message": _(f"Account {acc} does not exist")}

        # Get account types to ensure proper party assignment
        debit_account_type = frappe.db.get_value("Account", debit_account, "account_type")
        credit_account_type = frappe.db.get_value("Account", credit_account, "account_type")
        
        # Debug logging
        frappe.logger().debug(f"Creating JE: amount={total_balance}, is_positive={is_positive}, debit_acc={debit_account}, credit_acc={credit_account}")
        
        # Prepare account lines based on amount sign
        accounts = []
        
        if is_positive:
            # Positive amount: Debit Write-off, Credit Party
            # For positive amounts, DEBIT account should be write-off (no party), CREDIT account should be party account
            accounts = [
                {
                    "account": debit_account,
                    "party_type": None,  # Write-off account (no party)
                    "party": None,
                    "debit_in_account_currency": amount,
                    "credit_in_account_currency": 0
                },
                {
                    "account": credit_account,
                    "party_type": party_type,  # Party account
                    "party": party,
                    "debit_in_account_currency": 0,
                    "credit_in_account_currency": amount
                }
            ]
        else:
            # Negative amount: Debit Party, Credit Write-off  
            # For negative amounts, DEBIT account should be party account, CREDIT account should be write-off (no party)
            accounts = [
                {
                    "account": debit_account,
                    "party_type": party_type,  # Party account
                    "party": party,
                    "debit_in_account_currency": amount,
                    "credit_in_account_currency": 0
                },
                {
                    "account": credit_account,
                    "party_type": None,  # Write-off account (no party)
                    "party": None,
                    "debit_in_account_currency": 0,
                    "credit_in_account_currency": amount
                }
            ]

        # Validate that party is assigned to the correct account
        for acc in accounts:
            if acc.get("party_type") and not acc.get("party"):
                return {"status": "error", "message": _("Party is required for account {0}").format(acc["account"])}
        
        # Create Journal Entry
        journal_entry = frappe.get_doc({
            "doctype": "Journal Entry",
            "posting_date": posting_date,
            "company": company,
            "accounts": accounts,
            "voucher_type": "Journal Entry",
            "user_remark": "Outstanding Balance Settlement",
            "docstatus": 0
        })

        journal_entry.insert(ignore_permissions=True)

        transaction_type = "Credit Party" if is_positive else "Debit Party"

        return {
            "status": "success",
            "journal_entry_name": journal_entry.name,
            "message": _("Draft Journal Entry created successfully"),
            "amount": amount,
            "transaction_type": transaction_type
        }

    except Exception as e:
        error_msg = f"Error creating Journal Entry: {str(e)}"
        frappe.log_error(error_msg)
        return {"status": "error", "message": error_msg}


@frappe.whitelist()
def get_account_options(company, party_type):

    try:
        company_abbr = get_company_abbreviation(company)
        party_accounts = []
        write_off_accounts = []

        # ---------------------------
        # Party accounts (Debtors/Creditors)
        # ---------------------------
        if party_type == "Customer":
            static_account = f"Debtors - {company_abbr}"
            filters = {"company": company, "account_type": "Receivable", "is_group": 0}
        else:
            static_account = f"Creditors - {company_abbr}"
            filters = {"company": company, "account_type": "Payable", "is_group": 0}

        # Fetch all matching accounts
        party_accounts = frappe.get_all(
            "Account",
            filters=filters,
            fields=["name", "account_name"],
            order_by="name"
        )

        # Add static account if exists
        if frappe.db.exists("Account", static_account):
            party_accounts.append({"name": static_account, "account_name": static_account})

        # Remove duplicates
        party_accounts = list({acc["name"]: acc for acc in party_accounts}.values())

        # ---------------------------
        # Write-off accounts
        # ---------------------------
        possible_writeoffs = [
            f"Write Off - {party_type} - {company_abbr}",
            f"Write Off - {company_abbr}",
            "Write Off"
        ]

        for acc in possible_writeoffs:
            if frappe.db.exists("Account", acc):
                write_off_accounts.append({"name": acc, "account_name": acc})

        # Fallback: get top expense accounts
        if not write_off_accounts:
            write_off_accounts = frappe.get_all(
                "Account",
                filters={"company": company, "root_type": "Expense", "is_group": 0},
                fields=["name", "account_name"],
                order_by="name",
                limit=10
            )

        # ---------------------------
        # Default selections
        # ---------------------------
        defaults = get_journal_entry_accounts(company, party_type)

        return {
            "party_accounts": party_accounts,
            "write_off_accounts": write_off_accounts,
            "default_party_account": defaults.get("party_account") if defaults else "",
            "default_write_off_account": defaults.get("write_off_account") if defaults else ""
        }

    except Exception as e:
        frappe.log_error(f"Error getting account options: {str(e)}")
        return {"party_accounts": [], "write_off_accounts": []}


def get_company_abbreviation(company):
    abbr_map = {
        "Millennium Tiles": "MVTT",
        "Millennium Tiles Pvt Ltd": "MVTT",
        "Company A": "A",
        "Company B": "B"
    }
    return abbr_map.get(company, company.replace(" ", "").upper()[:4])


def get_journal_entry_accounts(company, party_type):
    """
    Identify default Party and Write-off accounts based on company & party type
    """
    try:
        company_abbr = get_company_abbreviation(company)

        # Default party account
        if party_type == "Customer":
            party_account = f"Debtors - {company_abbr}"
            if not frappe.db.exists("Account", party_account):
                party_account = frappe.db.get_value(
                    "Account",
                    {"account_type": "Receivable", "company": company, "is_group": 0},
                    "name"
                )
        else:
            party_account = f"Creditors - {company_abbr}"
            if not frappe.db.exists("Account", party_account):
                party_account = frappe.db.get_value(
                    "Account",
                    {"account_type": "Payable", "company": company, "is_group": 0},
                    "name"
                )

        # Default write-off account
        write_off_account = None
        for acc in [
            f"Write Off - {party_type} - {company_abbr}",
            f"Write Off - {company_abbr}",
            "Write Off"
        ]:
            if frappe.db.exists("Account", acc):
                write_off_account = acc
                break

        # Fallback if no write-off account found
        if not write_off_account:
            write_off_account = frappe.db.get_value(
                "Account",
                {"root_type": "Expense", "company": company, "is_group": 0},
                "name",
                order_by="name"
            )

        if not party_account or not write_off_account:
            frappe.log_error(
                f"Missing account setup for {party_type} in {company}: "
                f"party={party_account}, write_off={write_off_account}"
            )
            return None

        return {
            "party_account": party_account,
            "write_off_account": write_off_account
        }

    except Exception as e:
        frappe.log_error(f"Error getting journal entry accounts: {str(e)}")
        return None

@frappe.whitelist()
def save_report(filters, data):
    import os
    import re
    from frappe.utils import now_datetime
    import frappe
    import json
    from datetime import datetime
    import hashlib
    from frappe.utils import cint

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

{% set first = data[0] %}

<h5 style="text-align: center;font-size: 15px;">
	{{ frappe.utils.formatdate(first.posting_date) }}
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
    {% set last = data[(data|length) - 2] %}
    {% if last.party_type == "== Closing" %}
		{% for entry in data %}
		<tr>
			{% if loop.index0 == 0 %}
				<td width="16%" valign="top" colspan="2">
					<p style="font-weight:bold" align="center">
						<strong>Opening Balance</strong>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 3) %}
				<td width="16%" valign="top" colspan="2">
					<p  align="center">
						<b><strong>Total</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 2) %}
				<td width="16%" valign="top" colspan="2">
					<p s align="center">
						<b><strong>Closing Balance</strong></b>
					</p>
				</td>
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
                    {% endif %}
				</td>

            {% if loop.index0 not in [(data|length - 1)] %}
			<td width="8%" valign="top">
            {% if loop.index0 not in [0, (data|length - 2)] %}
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
			</td>
            {% endif %}

            {% if loop.index0 not in [(data|length - 1)] %}
			<td width="12%" valign="top">
            {% if loop.index0 not in [0, (data|length - 2)] %}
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
            {% endif %}

				{% if loop.index0 not in [ (data|length - 1)] %}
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
    {% else %}
        {% for entry in data %}
		<tr>
			{% if loop.index0 == 0 %}
				<td width="16%" valign="top" colspan="2">
					<p style="font-weight:bold" align="center">
						<strong>Opening Balance</strong>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 4) and filters.show_party_wise_closing == 0 %}
				<td width="16%" valign="top" colspan="2">
					<p  align="center">
						<b><strong>Total</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 4) and filters.show_party_wise_closing == 1 %}
				<td width="16%" valign="top" colspan="2">
					<p  align="center">
						<b><strong> </strong></b>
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
								<strong>{{ entry.voucher_no }}</strong> <br>[{{ entry.party_name }}]
                            {% elif entry.voucher_no == "Party Closing" %}
                                <strong>Party Closing</strong> <br>[{{ entry.party }}]
                            {% elif entry.voucher_no == "Total" %}
                                <strong>Total</strong>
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
                    {% endif %}
				</td>

            {% if loop.index0 not in [(data|length - 2), (data|length - 1)] %}
			<td width="8%" valign="top">
            {% if loop.index0 not in [0, (data|length - 3),] %}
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
			</td>
            {% endif %}

            {% if loop.index0 not in [(data|length - 2), (data|length - 1)] %}
			<td width="12%" valign="top">
            {% if loop.index0 not in [0,(data|length - 3)] %}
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
            {% endif %}

				{% if loop.index0 not in [(data|length - 2), (data|length - 1)] %}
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
    {% endif %}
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



from numbers import Number
from datetime import datetime, date

def get_date(val):
    if isinstance(val, date):
        return val
    if isinstance(val, str) and val:
        return datetime.strptime(val, "%Y-%m-%d").date()
    return date.min


from numbers import Number

def group_by_reference_docname(data):
    grouped = {}
    first_index = {}

    # First pass → group values
    for i, row in enumerate(data):
        ref = row.get("reference_docname")

        if not ref:
            continue

        if ref not in grouped:
            primary_customer_name = frappe.db.get_value("Primary Customer Payment", {"name": ref}, "primary_customer") or ""
            new_row = row.copy()
            new_row["voucher_no"] = ref
            new_row["voucher_type"] = "Primary Customer Payment"
            new_row["party"] = primary_customer_name
            grouped[ref] = new_row
            first_index[ref] = i
        else:
            existing = grouped[ref]

            for key, value in row.items():
                if isinstance(value, Number):
                    existing[key] = existing.get(key, 0) + value

    # Second pass → rebuild list
    result = []
    skipped_refs = set()

    for i, row in enumerate(data):
        ref = row.get("reference_docname")

        if ref and ref in grouped:
            # only place grouped row at first occurrence
            if ref not in skipped_refs and first_index[ref] == i:
                result.append(grouped[ref])
                skipped_refs.add(ref)
            # skip other rows of same reference_docname
            continue

        result.append(row)

    return result


