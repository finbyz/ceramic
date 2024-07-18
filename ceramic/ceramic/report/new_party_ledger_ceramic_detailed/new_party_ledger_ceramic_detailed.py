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

# to cache translations
TRANSLATIONS = frappe._dict()


def execute(filters=None):
    if not filters:
        return [], []
    if not filters.get('show_party_wise_closing'):
        account_details = {}

        filters.update({"group_by":"Group by Voucher (Consolidated)"})
        filters.update({"include_default_book_entries":1})
        filters.update({"include_dimensions":1})


        if filters and filters.get("print_in_account_currency") and not filters.get("account"):
            frappe.throw(_("Select an account to print in account currency"))

        for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
            account_details.setdefault(acc.name, acc)

        if filters.get("party"):
            filters.party = filters.get("party")

        validate_filters(filters, account_details)

        validate_party(filters)

        filters = set_account_currency(filters)

        columns = get_columns(filters)

        update_translations()

        res = get_result(filters, account_details)

        return columns, res
    else:
        filters.update({"primary_customer":filters.get("party","")})
        filters.pop("party")
        account_details = {}
        validate_filters_for_show_party_wise_closing(filters, account_details)

        if filters.get('180_days'): filters.from_date = add_to_date(filters.to_date, days=-180)

        columns = get_columns_for_show_party_wise_closing(filters)
        res = get_result_for_show_party_wise_closing(filters, account_details)
        data = process_data(filters, res)
        return columns, data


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

    gl_entries = frappe.db.sql(
        """
        select
            gle.name as gl_entry, gle.posting_date, gle.account, gle.party_type, gle.party,
            gle.voucher_type, gle.voucher_no, {dimension_fields}
            gle.cost_center, gle.project,si.sales_head, si.regional_sales_manager,si.discounted_rounded_total as bill_amount,si.real_difference_amount as other_amount,si.total_qty as quantity,
            gle.against_voucher_type, gle.against_voucher, gle.account_currency,sum(gle.credit) as total_credit,sum(gle.debit) as total_debit,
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
            order_by_statement=order_by_statement,
        ),
        filters,
        as_dict=1,
    )

    if filters.get("presentation_currency"):
        return convert_to_presentation_currency(gl_entries, currency_map)
    else:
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
        conditions.append("gle.party = %(party)s")

    if not (
        filters.get("account")
        or filters.get("party")
        or filters.get("group_by") in ["Group by Account", "Group by Party"]
    ):
        conditions.append("(gle.posting_date >=%(from_date)s or gle.is_opening = 'Yes')")

    conditions.append("(gle.posting_date <=%(to_date)s or gle.is_opening = 'Yes')")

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
    balance += row.get(debit_field, 0) - row.get(credit_field, 0)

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
        {"label": _("Party"), "fieldname": "party", "width": 100},
		{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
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
    #     {
    #         "label": _("Account"),
    #         "fieldname": "account",
    #         "fieldtype": "Link",
    #         "options": "Account",
    #         "width": 180,
    #     },
    #     {
    #         "label": _("Debit ({0})").format(currency),
    #         "fieldname": "debit",
    #         "fieldtype": "Float",
    #         "width": 130,
    #     },
    #     {
    #         "label": _("Credit ({0})").format(currency),
    #         "fieldname": "credit",
    #         "fieldtype": "Float",
    #         "width": 130,
    #     },
    #     {
    #         "label": _("Voucher No"),
    #         "fieldname": "voucher_no",
    #         "fieldtype": "Dynamic Link",
    #         "options": "voucher_type",
    #         "width": 180,
    #     },
    #     {"label": _("Party Type"), "fieldname": "party_type", "width": 100},
    #     {"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
    # ]

    # if filters.get("include_dimensions"):
    #     for dim in get_accounting_dimensions(as_list=False):
    #         columns.append(
    #             {"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
    #         )
    #     columns.append(
    #         {"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
    #     )

    # columns.extend(
    #     [
    #         {"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
    #         {
    #             "label": _("Against Voucher"),
    #             "fieldname": "against_voucher",
    #             "fieldtype": "Dynamic Link",
    #             "options": "against_voucher_type",
    #             "width": 100,
    #         },
    #         {"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
    #     ]
    # )

    # if filters.get("show_remarks"):
    #     columns.extend([{"label": _("Remarks"), "fieldname": "remarks", "width": 400}])
	]
    return columns



#coding for show_party_wise_closing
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

            if d.reference_doc:
                # if filters.get('print_with_item'):
                d.total_credit, d.total_debit, d.total_balance,d.qty, d.si_details = reference_doc_map[(d.reference_doc)]
                # else:
                    # d.total_credit, d.total_debit, d.total_balance,d.qty = reference_doc_map[(d.party, d.reference_doc)]

            else:
                d.total_credit = d.total_debit = d.total_balance = 0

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

def validate_filters_for_show_party_wise_closing(filters, account_details):
    if not filters.get('company'):
        frappe.throw(_('{0} is mandatory').format(_('Company')))

# def validate_party(filters):
# 	party_type, party = filters.get("party_type"), filters.get("party")

# 	if party:
# 		if not party_type:
# 			frappe.throw(_("To filter based on Party, select Party Type first"))
# 		else:
# 			for d in party:
# 				if not frappe.db.exists(party_type, d):
# 					frappe.throw(_("Invalid {0}: {1}").format(party_type, d))

def get_result_for_show_party_wise_closing(filters, account_details):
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
            gle.voucher_type, gle.voucher_no, SUM(gle.debit - gle.credit) AS balance, gle.cost_center, gle.company,
            IFNULL(IF(jv.primary_customer = '', null, jv.primary_customer), IFNULL(IF(si.primary_customer = '', null, si.primary_customer), IFNULL(IF(pe.primary_customer = '', null, pe.primary_customer), gle.party))) as primary_customer,
            IFNULL(pi.total_qty, IFNULL(si.total_qty, 0)) as qty,
            IFNULL(si.is_return, 0) as is_return, gle.remarks as remark,
            IFNULL(si.authority, IFNULL(pi.authority, IFNULL(pe.authority,jv.authority))) as authority,
            si.sales_head, si.regional_sales_manager,
            IFNULL(si.si_ref, IFNULL(pi.pi_ref, pe.pe_ref)) as reference_doc{primary_customer_pe_fields}
            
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
        sales_invoice_map,total_taxes_and_charges = get_sales_invoice_data(filters)
        for d in data:
            try:
                d.si_details = html_sales_invoice_data(sales_invoice_map[d.name],total_taxes_and_charges[d.name])
            except KeyError:
                d.si_details = ''

    for i in data:
        i['currency'] = company_currency
        i['currency_symbol'] = currency_symbol
    return data

def html_sales_invoice_data(sales_invoice_map,total_taxes_and_charges):
    table = ""
    for item_group,value in sales_invoice_map.items():
        if item_group:
            if item_group.find('-'):
                i_group = item_group.split('-', 1)[0].strip()
            else:
                i_group = item_group

            table += f"""
                <p>
                    <strong>{i_group}</strong>
                </p>
            """
            for k,v in value.items():
                    # {frappe.format(v["qty"] * k,{'fieldtype': 'Currency'})}
                if v['sqf_exists'] == "Yes":
                    table+= f"""<p style="font-size:10px">
                        {v["qty"]} x {frappe.format(k,{'fieldtype': 'Currency'})} x [{v['sqf_calculation']}] = <span><strong> {frappe.format(v["qty"]*k*v['sqf_calculation'],{'fieldtype': 'Currency'})}</strong></span> 
                    </p>	
                """
                else:
                    table+= f"""<p style="font-size:10px">
                            {v["qty"]} x {frappe.format(k,{'fieldtype': 'Currency'})} = <span><strong>{frappe.format(v["qty"] * k,{'fieldtype': 'Currency'})}</strong></span>
                        </p>	
                    """
    if total_taxes_and_charges:
        table += f"""<p>
            <span><strong>Taxes & Charges = {frappe.format(total_taxes_and_charges,{'fieldtype': 'Currency'})}</strong></span>
        </p>
    """
    return table

def get_sales_invoice_data(filters):
    conditions = "gle.is_cancelled = 0"
    company_placeholder_list = []
    if filters.company:
        company_placeholder_list.append(filters.company)
        alternate_company = [x.name for x in frappe.get_list("Company", {'alternate_company': filters.company}, 'name')]
        company_placeholder_list += alternate_company

        company_placeholder= ', '.join(f"'{i}'" for i in company_placeholder_list)
        conditions += (f" AND gle.company in ({company_placeholder})")

    conditions += f" AND gle.`posting_date` >= '{filters.from_date}'"	
    conditions += f" AND gle.`posting_date` <= '{filters.to_date}'"
    conditions += " AND gle.voucher_type = 'Sales Invoice'"
    conditions += f" AND gle.`party_type` = '{filters.party_type}'" if filters.get('party_type') else f" AND gle.`party_type` in ('Customer', 'Supplier')"
    conditions += f" AND gle.`party` = '{filters.party}'" if filters.get('party') else ''
    
    si_data = frappe.db.sql(f"""
        SELECT 
            gle.name, sii.parent as si_name, si.total,si.rounded_total, sii.item_group,  IF(sii.sqf_rate > 0,sii.sqf_rate,sii.rate) as rate, sii.qty, IF(sii.sqf_rate > 0,'Yes','No') as sqf_exists,IF(ig.sqf_calculation>0,ig.sqf_calculation,1) as sqf_calculation
        FROM
            `tabGL Entry` as gle
            JOIN `tabSales Invoice Item` as sii ON sii.parent=gle.voucher_no
            JOIN `tabSales Invoice` as si ON si.name = gle.voucher_no
            Left join `tabItem Group` as ig on sii.item_group = ig.name
        WHERE
            {conditions}
    """, as_dict = True)
    
    sales_invoice_map = {}
    total_taxes_and_charges = {}
    for row in si_data:
        total_taxes_and_charges[row.name] = row.rounded_total - row.total
        sales_invoice_map.setdefault(row.name, {})\
            .setdefault(row.item_group, {})\
            .setdefault(row.rate, frappe._dict({
                "qty": 0.0,"sqf_exists":'','sqf_calculation':1
            }))
        sales_invoice_dict = sales_invoice_map[row.name][row.item_group][row.rate]
        sales_invoice_dict.qty += row.qty
        sales_invoice_dict.sqf_exists = row.sqf_exists
        sales_invoice_dict.sqf_calculation = row.sqf_calculation



    return sales_invoice_map,total_taxes_and_charges

def get_columns_for_show_party_wise_closing(filters):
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
        }
        # {
        #     "label": _("Create Account Reco Entry"),
        #     "fieldname": "create_account_reco_entry",
        #     "fieldtype": "button",
        #     "width": 120
        # },
    ]
    return columns