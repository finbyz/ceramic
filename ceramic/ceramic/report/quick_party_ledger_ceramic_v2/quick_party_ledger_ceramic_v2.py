# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt


from collections import OrderedDict

import frappe
from frappe import _, _dict
from frappe.utils import cstr, getdate,flt

from erpnext import get_company_currency, get_default_company
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
    get_accounting_dimensions,
    get_dimension_with_children,
)
from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
from erpnext.accounts.utils import get_account_currency
from frappe.utils import flt

import frappe, os, time, json, shutil
from frappe.utils import flt,now
from frappe import _, _dict
from frappe.utils import add_to_date
from frappe.utils import getdate
from frappe.utils import get_url_to_form
from frappe.utils.pdf import get_pdf
from frappe.utils.file_manager import save_file
from datetime import datetime
from frappe.utils import cint
from erpnext import get_company_currency

# to cache translations
TRANSLATIONS = frappe._dict()


def execute(filters=None):
    if not filters:
        return [], []
    account_details = {}

    filters.update({"group_by":"Group by Voucher (Consolidated)"})
    filters.update({"include_default_book_entries":1})
    filters.update({"include_dimensions":1})


    if filters and filters.get("print_in_account_currency") and not filters.get("account"):
        frappe.throw(_("Select an account to print in account currency"))

    for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
        account_details.setdefault(acc.name, acc)

    if filters.get("party"):
        filters.party = expand_party_list(filters.party)
    # frappe.throw(str(filters.party))

    validate_filters(filters, account_details)

    validate_party(filters)

    filters = set_account_currency(filters)

    columns = get_columns(filters)

    update_translations()

    res = get_result(filters, account_details)
    
    opening_bal=0.0
    # #getting the opening balance
    if filters.get('show_opening_entries'):
        condition = []
        if filters.get("party_type"):
            condition.append(f"gle.party_type='{filters.get('party_type')}'")
        if filters.get("company"):
            condition.append(f"gle.company='{frappe.get_doc('Company', filters.get('company')).name}'")
        if filters.get("party"):
            party = filters.get("party")
            if isinstance(party, list):
                if len(party) == 1:
                    condition.append(f"gle.party = '{party[0]}'")
                else:
                    parties = "', '".join(party)
                    condition.append(f"gle.party IN ('{parties}')")
            else:
                condition.append(f"gle.party = '{party}'")
        if filters.get("from_date"):
            condition.append(f"gle.posting_date < '{filters.get('from_date')}'")
        
        condition = ' AND '.join(condition)
        
        query = f"""
            SELECT SUM(gle.debit - gle.credit) as sum,SUM(gle.debit) as total_debit,SUM(gle.credit) as total_credit
            FROM `tabGL Entry` as gle
            WHERE gle.is_cancelled = 0
            {' AND ' + condition if condition else ''}
        """
        result = frappe.db.sql(query, as_dict=1)
        opening_bal=result[0].sum
        res[0]['balance']=result[0].sum
        res[0]['total_debit']=result[0].total_debit
        res[0]['total_credit']=result[0].total_credit
    closing_balance=0.00
        
    if len(res) > 2:
        res[-2]["party"] = "Difference BTW Opening AND Closing"
        res[-1]["party"] = "Closing"
        if not filters.get("party"):
            res[-1]["total_debit"] = flt(res[-1].get("total_debit", 0)) + flt(res[0].get('total_debit', 0))
            res[-1]["total_credit"] = flt(res[-1].get("total_credit", 0)) + flt(res[0].get('total_credit', 0))
            for i in range(1, len(res) - 2):
                res[i]["balance"] = flt(res[0].get('balance', 0)) + flt(res[i].get("balance", 0))
            res[-1]["balance"] = flt(res[len(res) - 3].get("balance", 0))
            
    if res:
        closing_balance=res[-1].get("balance")
          
    res.append({})#adding for seperate line
    
    if filters.get("show_party_wise_closing") and filters.get("party"):#getting balance of the customer
        party_filter = filters.get("party")

        if isinstance(party_filter, list):
            customer_filters = {
                "primary_customer": ["in", party_filter]
            }
        else:
            customer_filters = {
                "primary_customer": party_filter
            }

        customer_list = frappe.get_all(
            "Customer",
            filters=customer_filters,
            pluck="name"
        )
        party_filter = filters.get("party")

        if isinstance(party_filter, list):
            customer_list.extend(party_filter)
        else:
            if party_filter not in customer_list:
                customer_list.append(party_filter)
        # customer_list.extend(frappe.get_all("Payment Entry",{"primary_customer":filters.get("party"),"company":frappe.get_doc("Company", filters.get('company')).alternate_company,"docstatus":1},pluck="party"))
        res.extend(get_outstanding_amount_customer_wise(filters,customer_list,res))
        if res:
            res[-1]["balance"]=flt(closing_balance)-flt(res[-1].get("balance",0.00))
    res.append({
            "party": "Total Balance",
            "balance":closing_balance
        })
    
        
    return columns, res

def get_outstanding_amount_customer_wise(filters, customer_list, res):
    outstanding_amount_list = []
    total_out_standing_balance = 0.00
    flat_customers = []

    for c in customer_list:
        if isinstance(c, list):
            flat_customers.extend(c)
        elif c:
            flat_customers.append(c)

    for customer in set(flat_customers):
        query = """
            SELECT SUM(gle.debit - gle.credit)
            FROM `tabGL Entry` as gle
            WHERE gle.is_cancelled = 0
            AND gle.party_type = 'Customer'
            AND gle.company = %s
            AND gle.party in %s
            AND gle.posting_date <= %s
        """
        result = frappe.db.sql(query, (
            frappe.get_doc("Company", filters.get('company')).alternate_company,
            (customer,),
            filters.get('to_date')
        ))
        outstanding_amount = result[0][0] if result and result[0][0] else 0
        if outstanding_amount != 0:  # Only include non-zero amounts
            formatted_amount = frappe.utils.fmt_money(outstanding_amount)
            party_data_dict = {
                "party": customer,
                "balance": formatted_amount
            }
            total_out_standing_balance += flt(formatted_amount)
            outstanding_amount_list.append(party_data_dict)
    outstanding_amount_list.append({
            "party": "Cash Balance",
            "balance": total_out_standing_balance
    })
    return outstanding_amount_list
def update_translations():
    TRANSLATIONS.update(
        dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
    )


def validate_filters(filters, account_details):
    if not filters.get("company"):
        frappe.throw(_("{0} is mandatory").format(_("Company")))

    if not filters.get("from_date") and not filters.get("to_date"):
        frappe.throw(
            _("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
        )

    if filters.get("account"):
        filters.account = frappe.parse_json(filters.get("account"))
        for account in filters.account:
            if not account_details.get(account):
                frappe.throw(_("Account {0} does not exists").format(account))

    if filters.get("account") and filters.get("group_by") == "Group by Account":
        filters.account = frappe.parse_json(filters.get("account"))
        for account in filters.account:
            if account_details[account].is_group == 0:
                frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

    if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
        frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

    if filters.from_date > filters.to_date:
        frappe.throw(_("From Date must be before To Date"))

    if filters.get("project"):
        filters.project = frappe.parse_json(filters.get("project"))

    if filters.get("cost_center"):
        filters.cost_center = frappe.parse_json(filters.get("cost_center"))


def validate_party(filters):
    party_type, party = filters.get("party_type"), filters.get("party")

    if party and party_type:
            if not frappe.db.exists(party_type, party):
                frappe.throw(_("Invalid {0}: {1}").format(party_type, party))


def set_account_currency(filters):
    if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
        filters["company_currency"] = frappe.get_cached_value(
            "Company", filters.company, "default_currency"
        )
        account_currency = None

        if filters.get("account"):
            if len(filters.get("account")) == 1:
                account_currency = get_account_currency(filters.account[0])
            else:
                currency = get_account_currency(filters.account[0])
                is_same_account_currency = True
                for account in filters.get("account"):
                    if get_account_currency(account) != currency:
                        is_same_account_currency = False
                        break

                if is_same_account_currency:
                    account_currency = currency

        elif filters.get("party") and filters.get("party_type"):
            gle_currency = frappe.db.get_value(
                "GL Entry",
                {"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
                "account_currency",
            )

            if gle_currency:
                account_currency = gle_currency
            else:
                account_currency = (
                    None
                    if filters.party_type in ["Employee", "Shareholder", "Member"]
                    else frappe.get_cached_value(filters.party_type, filters.party[0], "default_currency")
                )

        filters["account_currency"] = account_currency or filters.company_currency
        if filters.account_currency != filters.company_currency and not filters.presentation_currency:
            filters.presentation_currency = filters.account_currency

    return filters


def get_result(filters, account_details):
    accounting_dimensions = []
    if filters.get("include_dimensions"):
        accounting_dimensions = get_accounting_dimensions()

    gl_entries = get_gl_entries(filters, accounting_dimensions)

    data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

    result = get_result_as_list(data, filters)

    return result


def get_gl_entries(filters, accounting_dimensions):
    currency_map = get_currency(filters)
    select_fields = """, gle.debit, gle.credit, gle.debit_in_account_currency,
        gle.credit_in_account_currency """

    if filters.get("show_remarks"):
        select_fields += """,gle.remarks"""

    order_by_statement = "order by gle.posting_date, gle.account, gle.creation"

    if filters.get("include_dimensions"):
        order_by_statement = "order by gle.posting_date, gle.creation"

    if filters.get("group_by") == "Group by Voucher":
        order_by_statement = "order by gle.posting_date, gle.voucher_type, gle.voucher_no"
    if filters.get("group_by") == "Group by Account":
        order_by_statement = "order by gle.account, gle.posting_date, gle.creation"

    if filters.get("include_default_book_entries"):
        filters["company_fb"] = frappe.db.get_value(
            "Company", filters.get("company"), "default_finance_book"
        )

    dimension_fields = ""
    if accounting_dimensions:
        dimension_fields = ", ".join(accounting_dimensions) + ","

    having_cond = f" HAVING primary_customer = '{filters.primary_customer}'" if filters.get('primary_customer') else ''
    

    gl_entries = frappe.db.sql(
        """
        select
            gle.name as gl_entry, gle.posting_date, gle.account, gle.party_type, gle.party,
            gle.voucher_type, gle.voucher_no, {dimension_fields}
            gle.cost_center, gle.project,si.sales_head, si.regional_sales_manager,
            si.discounted_rounded_total as bill_amount,si.real_difference_amount as other_amount,
            si.total_qty as quantity,si.si_ref,
            gle.against_voucher_type, gle.against_voucher,
            gle.debit, gle.credit,
            gle.against, gle.is_opening, gle.creation {select_fields}
        from `tabGL Entry` as gle
        LEFT JOIN `tabJournal Entry` as jv on jv.name = gle.voucher_no
        LEFT JOIN `tabSales Invoice` as si on si.name = gle.voucher_no
        LEFT JOIN `tabPurchase Invoice` as pi on pi.name = gle.voucher_no
        LEFT JOIN `tabPayment Entry` as pe on pe.name = gle.voucher_no
        where gle.company=%(company)s {conditions}
        {order_by_statement}
    """.format(
            dimension_fields=dimension_fields,
            select_fields=select_fields,
            conditions=get_conditions(filters),
            order_by_statement=order_by_statement
        ),
        filters,
        as_dict=1,
    )

    return gl_entries

def get_conditions(filters):
    conditions = []

    if filters.get("account"):
        filters.account = get_accounts_with_children(filters.account)
        conditions.append("gle.account in %(account)s")

    if filters.get("cost_center"):
        filters.cost_center = get_cost_centers_with_children(filters.cost_center)
        conditions.append("gle.cost_center in %(cost_center)s")

    if filters.get("voucher_no"):
        conditions.append("gle.voucher_no=%(voucher_no)s")

    if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
        conditions.append("gle.party_type in ('Customer', 'Supplier')")

    if filters.get("party_type"):
        conditions.append("gle.party_type=%(party_type)s")

    if filters.get("party"):

        parties = filters.get("party")

        # Parse JSON string
        if isinstance(parties, str):
            try:
                parties = frappe.parse_json(parties)
            except Exception:
                parties = [parties]

        # Ensure list
        if not isinstance(parties, list):
            parties = [parties]

        # Remove empty values
        parties = [p for p in parties if p]

        if parties:

            # Single party
            if len(parties) == 1:
                filters["party"] = parties[0]
                conditions.append("gle.party = %(party)s")

            # Multiple parties
            else:

                placeholders = []

                for i, party in enumerate(parties):
                    key = f"party_{i}"
                    filters[key] = party
                    placeholders.append(f"%({key})s")

                conditions.append(
                    f"gle.party IN ({', '.join(placeholders)})"
                )

	

    # if not (
    #     filters.get("account")
    #     or filters.get("party")
    #     or filters.get("group_by") in ["Group by Account", "Group by Party"]
    # ):
    #     conditions.append("(gle.posting_date >=%(from_date)s or gle.is_opening = 'Yes')")

    # conditions.append("(gle.posting_date <=%(to_date)s or gle.is_opening = 'Yes')")
    
    #changing some condition for filteration
    if not (
        filters.get("account")
        or filters.get("party")
        or filters.get("group_by") in ["Group by Account", "Group by Party"]
    ):
        conditions.append("(gle.posting_date >=%(from_date)s)")

    conditions.append("(gle.posting_date <=%(to_date)s)")

    if filters.get("project"):
        conditions.append("gle.project in %(project)s")

    if filters.get("include_default_book_entries"):
        if filters.get("finance_book"):
            if filters.get("company_fb") and cstr(filters.get("finance_book")) != cstr(
                filters.get("company_fb")
            ):
                frappe.throw(
                    _("To use a different finance book, please uncheck 'Include Default Book Entries'")
                )
            else:
                conditions.append("(gle.finance_book in (%(finance_book)s, '') OR gle.finance_book IS NULL)")
        else:
            conditions.append("(gle.finance_book in (%(company_fb)s, '') OR gle.finance_book IS NULL)")
    else:
        if filters.get("finance_book"):
            conditions.append("(gle.finance_book in (%(finance_book)s, '') OR gle.finance_book IS NULL)")
        else:
            conditions.append("(gle.finance_book in ('') OR gle.finance_book IS NULL)")

    if not filters.get("show_cancelled_entries"):
        conditions.append("gle.is_cancelled = 0")

    from frappe.desk.reportview import build_match_conditions

    match_conditions = build_match_conditions("GL Entry")

    if match_conditions:
        conditions.append(match_conditions)

    accounting_dimensions = get_accounting_dimensions(as_list=False)

    if accounting_dimensions:
        for dimension in accounting_dimensions:
            if not dimension.disabled:
                if filters.get(dimension.fieldname):
                    if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
                        filters[dimension.fieldname] = get_dimension_with_children(
                            dimension.document_type, filters.get(dimension.fieldname)
                        )
                        conditions.append("{0} in %({0})s".format(dimension.fieldname))
                    else:
                        conditions.append("{0} in %({0})s".format(dimension.fieldname))

    return "and {}".format(" and ".join(conditions)) if conditions else ""


def get_accounts_with_children(accounts):
    if not isinstance(accounts, list):
        accounts = [d.strip() for d in accounts.strip().split(",") if d]

    all_accounts = []
    for d in accounts:
        if frappe.db.exists("Account", d):
            lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
            children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
            all_accounts += [c.name for c in children]
        else:
            frappe.throw(_("Account: {0} does not exist").format(d))

    return list(set(all_accounts))


def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
    data = []

    gle_map = initialize_gle_map(gl_entries, filters)

    totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

    # Opening for filtered account
    data.append(totals.opening)

    if filters.get("group_by") != "Group by Voucher (Consolidated)":
        for acc, acc_dict in gle_map.items():
            # acc
            if acc_dict.entries:
                # opening
                data.append({})
                if filters.get("group_by") != "Group by Voucher":
                    data.append(acc_dict.totals.opening)

                data += acc_dict.entries

                # totals
                data.append(acc_dict.totals.total)

                # closing
                if filters.get("group_by") != "Group by Voucher":
                    data.append(acc_dict.totals.closing)
        data.append({})
    else:
        data += entries

    # totals
    data.append(totals.total)

    # closing
    data.append(totals.closing)

    return data


def get_totals_dict():
    def _get_debit_credit_dict(label):
        return _dict(
            account="'{0}'".format(label),
            debit=0.0,
            credit=0.0,
            debit_in_account_currency=0.0,
            credit_in_account_currency=0.0,
        )

    return _dict(
        opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
        total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
        closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
    )


def group_by_field(group_by):
    if group_by == "Group by Party":
        return "party"
    elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
        return "account"
    else:
        return "voucher_no"


def initialize_gle_map(gl_entries, filters):
    gle_map = OrderedDict()
    group_by = group_by_field(filters.get("group_by"))

    for gle in gl_entries:
        gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
    return gle_map


def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
    totals = get_totals_dict()
    entries = []
    consolidated_gle = OrderedDict()
    group_by = group_by_field(filters.get("group_by"))
    group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

    if filters.get("show_net_values_in_party_account"):
        account_type_map = get_account_type_map(filters.get("company"))

    def update_value_in_dict(data, key, gle):
        data[key].debit += gle.debit
        data[key].credit += gle.credit

        data[key].debit_in_account_currency += gle.debit_in_account_currency
        data[key].credit_in_account_currency += gle.credit_in_account_currency

        if filters.get("show_net_values_in_party_account") and account_type_map.get(
            data[key].account
        ) in ("Receivable", "Payable"):
            net_value = data[key].debit - data[key].credit
            net_value_in_account_currency = (
                data[key].debit_in_account_currency - data[key].credit_in_account_currency
            )

            if net_value < 0:
                dr_or_cr = "credit"
                rev_dr_or_cr = "debit"
            else:
                dr_or_cr = "debit"
                rev_dr_or_cr = "credit"

            data[key][dr_or_cr] = abs(net_value)
            data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
            data[key][rev_dr_or_cr] = 0
            data[key][rev_dr_or_cr + "_in_account_currency"] = 0

        if data[key].against_voucher and gle.against_voucher:
            data[key].against_voucher += ", " + gle.against_voucher

    from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
    show_opening_entries = filters.get("show_opening_entries")

    for gle in gl_entries:
        group_by_value = gle.get(group_by)

        if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
            if not group_by_voucher_consolidated:
                update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
                update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

            update_value_in_dict(totals, "opening", gle)
            update_value_in_dict(totals, "closing", gle)

        elif gle.posting_date <= to_date or (cstr(gle.is_opening) == "Yes" and show_opening_entries):
            if not group_by_voucher_consolidated:
                update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
                update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
                update_value_in_dict(totals, "total", gle)
                update_value_in_dict(totals, "closing", gle)

                gle_map[group_by_value].entries.append(gle)

            elif group_by_voucher_consolidated:
                keylist = [
                    gle.get("voucher_type"),
                    gle.get("voucher_no"),
                    gle.get("account"),
                    gle.get("party_type"),
                    gle.get("party"),
                ]
                if filters.get("include_dimensions"):
                    for dim in accounting_dimensions:
                        keylist.append(gle.get(dim))
                    keylist.append(gle.get("cost_center"))

                key = tuple(keylist)
                if key not in consolidated_gle:
                    consolidated_gle.setdefault(key, gle)
                else:
                    update_value_in_dict(consolidated_gle, key, gle)

    for key, value in consolidated_gle.items():
        update_value_in_dict(totals, "total", value)
        update_value_in_dict(totals, "closing", value)
        entries.append(value)

    return totals, entries


def get_account_type_map(company):
    account_type_map = frappe._dict(
        frappe.get_all(
            "Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
        )
    )

    return account_type_map


def get_result_as_list(data, filters):
    balance, balance_in_account_currency = 0, 0
    inv_details = get_supplier_invoice_details()

    for d in data:
        if not d.get("posting_date"):
            balance, balance_in_account_currency = 0, 0

        balance = get_balance(d, balance, "debit", "credit")
        d["balance"] = balance

        # Calculate total debit and credit
        d["total_debit"] = flt(d.get("debit", 0))
        d["total_credit"] = flt(d.get("credit", 0))

        d["account_currency"] = filters.account_currency
        d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

    return data


def get_supplier_invoice_details():
    inv_details = {}
    for d in frappe.db.sql(
        """ select name, bill_no from `tabPurchase Invoice`
        where docstatus = 1 and bill_no is not null and bill_no != '' """,
        as_dict=1,
    ):
        inv_details[d.name] = d.bill_no

    return inv_details


def get_balance(row, balance, debit_field, credit_field):
    balance += flt(row.get(debit_field, 0)) - flt(row.get(credit_field, 0))
    return balance


def get_columns(filters):
    if filters.get("presentation_currency"):
        currency = filters["presentation_currency"]
    else:
        if filters.get("company"):
            currency = get_company_currency(filters["company"])
        else:
            company = get_default_company()
            currency = get_company_currency(company)

    columns = [
        {
            "label": _("GL Entry"),
            "fieldname": "gl_entry",
            "fieldtype": "Link",
            "options": "GL Entry",
            "hidden": 1,
        },
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
		{"label": _("Quantity"), "fieldname": "quantity","fieldtype": "Float", "width": 120},
		{"label": _("Bill Amount"), "fieldname": "bill_amount","fieldtype": "Float", "width": 120},
		{"label": _("Other Amount"), "fieldname": "other_amount","fieldtype": "Float", "width": 120},
        {
            "label": _("Total Debit ({0})".format(currency)),
            "fieldname": "total_debit",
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
            "label": _("Balance ({0})").format(currency),
            "fieldname": "balance",
            "fieldtype": "Float",
            "width": 130,
        },
        {"label": _("Against Account"), "fieldname": "against", "width": 120},
        {
            "label": _("Voucher No"),
            "fieldname": "voucher_no",
            "fieldtype": "Dynamic Link",
            "options": "voucher_type",
            "width": 180,
        },
        {"label": _("Party"), "fieldname": "party", "width": 180},
		{"label": _("Remarks"), "fieldname": "remarks", "width":160},
		{"label": _("Si Ref"), "fieldname": "si_ref","fieldtype":"Link","options":"Sales Invoice", "width": 150},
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
        }
	]
    return columns



def expand_party_list(selected_parties):
    """Expand selected customers by including all customers
    linked with the same primary customer.
    """

    # Handle JSON string input
    if isinstance(selected_parties, str):
        try:
            selected_parties = frappe.parse_json(selected_parties)
        except Exception:
            selected_parties = [selected_parties]

    # Ensure list
    if not isinstance(selected_parties, list):
        selected_parties = [selected_parties]

    expanded_parties = set(selected_parties)

    for party in selected_parties:

        # Skip invalid customer
        if not frappe.db.exists("Customer", party):
            continue

        primary_customer = frappe.db.get_value(
            "Customer",
            party,
            "primary_customer"
        )

        # If current customer itself is primary
        reference_customer = primary_customer or party

        related_customers = frappe.get_all(
            "Customer",
            filters={
                "primary_customer": reference_customer
            },
            pluck="name"
        )

        # Add primary customer itself
        expanded_parties.add(reference_customer)

        # Add all related customers
        expanded_parties.update(related_customers)

    return list(expanded_parties)