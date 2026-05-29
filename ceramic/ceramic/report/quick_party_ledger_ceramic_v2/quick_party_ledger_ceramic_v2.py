from collections import OrderedDict

import frappe
from frappe import _, _dict
from frappe.utils import cstr, getdate, flt

from erpnext import get_company_currency, get_default_company
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
    get_accounting_dimensions,
    get_dimension_with_children,
)
from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
from erpnext.accounts.utils import get_account_currency

import frappe, os, time, json, shutil
from frappe.utils import flt, now
from frappe import _, _dict
from frappe.utils import add_to_date
from frappe.utils import getdate
from frappe.utils import get_url_to_form
from frappe.utils.pdf import get_pdf
from frappe.utils.file_manager import save_file
from datetime import datetime
from frappe.utils import cint
from erpnext import get_company_currency

TRANSLATIONS = frappe._dict()


def execute(filters=None):
    if not filters:
        return [], []
    account_details = {}

    filters.update({"group_by": "Group by Voucher (Consolidated)"})
    filters.update({"include_default_book_entries": 1})
    filters.update({"include_dimensions": 1})

    if filters and filters.get("print_in_account_currency") and not filters.get("account"):
        frappe.throw(_("Select an account to print in account currency"))

    for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
        account_details.setdefault(acc.name, acc)

    reco = get_account_reco(filters)
    account_reco_date = reco.get("account_reco_date")
    reconciled_amount = reco.get("reconciled_amount", 0.0)
    ignore_flag = cint(filters.get("ignore_acc_tally_date"))

    original_from_date = filters.from_date
    original_from_date_obj = getdate(original_from_date)
    account_reco_date_obj = getdate(account_reco_date) if account_reco_date else None

    if ignore_flag == 1:
        effective_from_date_obj = original_from_date_obj
    else:
        if account_reco_date_obj:
            effective_from_date_obj = max(original_from_date_obj, account_reco_date_obj)
        else:
            effective_from_date_obj = original_from_date_obj

    filters.original_from_date = original_from_date
    filters.from_date = effective_from_date_obj

    if filters.get("party") and filters.get("include_sub_party"):
        filters.party = expand_party_list(filters.party)
    elif filters.get("party") and not filters.get("include_sub_party"):
        lst = []
        lst.append(filters.party)
        filters.party = lst

    validate_filters(filters, account_details)
    validate_party(filters)
    filters = set_account_currency(filters)
    columns = get_columns(filters)
    update_translations()
    res = get_result(filters, account_details)

    if filters.get('print_with_item'):
        sales_invoice_map, total_taxes_and_charges, additional_details = get_sales_invoice_data(filters)
        for d in res:
            try:
                if d.get('gl_entry') and d.get('voucher_type') == 'Sales Invoice':
                    d.si_details = html_sales_invoice_data(
                        {d.name: sales_invoice_map.get(d.gl_entry, [])},
                        {d.name: total_taxes_and_charges.get(d.gl_entry, 0)},
                        {d.name: additional_details.get(d.gl_entry, {})}
                    )
            except KeyError as e:
                frappe.log_error("errror in fetching si details for gl entry {0}".format(d.name), str(e))
                d.si_details = ''

    opening_bal = 0.0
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
        opening_bal = result[0].sum
        res[0]['balance'] = result[0].sum
        res[0]['total_debit'] = result[0].total_debit
        res[0]['total_credit'] = result[0].total_credit
        res[0]['total_balance'] = result[0].sum
        res[0]['billed_balance'] = result[0].sum
        res[0]['cash_balance'] = 0
        res[0]['billed_debit'] = result[0].total_debit
        res[0]['cash_debit'] = 0
        res[0]['billed_credit'] = result[0].total_credit
        res[0]['cash_credit'] = 0
        res[0]['currency'] = filters.get("presentation_currency") or filters.get("account_currency") or ""
        res[0]['voucher_no_trim'] = ""
        res[0]['remark'] = ""
        res[0]['qty'] = 0
        res[0]['posting_date'] = filters.get("from_date")

    closing_balance = 0.00

    if len(res) > 2:
        res[-2]["party"] = "Difference BTW Opening AND Closing"
        res[-1]["party"] = "Total Balance"
        res[-1]['posting_date'] = filters.get("to_date")

        if not filters.get("party"):
            res[-1]["total_debit"] = flt(res[-1].get("total_debit", 0)) + flt(res[0].get('total_debit', 0))
            res[-1]["total_credit"] = flt(res[-1].get("total_credit", 0)) + flt(res[0].get('total_credit', 0))
            for i in range(1, len(res) - 2):
                res[i]["balance"] = flt(res[0].get('balance', 0)) + flt(res[i].get("balance", 0))
            res[-1]["balance"] = flt(res[len(res) - 3].get("balance", 0))

        res[-1]["create_journal_entry"] = f"""
        <button style="border:none;;background:#5e64ff;color:#fff;
        padding:4px 8px;border-radius:6px;cursor:pointer"
        onclick='confirm_create_journal_entry(
            "{filters.party or ""}",
            "{filters.company}",
            "{filters.to_date}",
            {flt(res[-1]["balance"])}
        )'>
        Create Journal Entry
        </button>
        """
        res[-1]["create_account_reco_entry"] = f"""
        <button style="border:none;background:#5e64ff;color:#fff;
        padding:4px 8px;border-radius:6px;cursor:pointer"
        onclick='create_account_reco_entry(
            "{filters.party or ""}",
            "{filters.company}",
            "{filters.to_date}",
            {flt(res[-1]["balance"])},
            "{filters.party_type}"
        )'>
        Account Tallied
        </button>
        """

        for idx in [len(res) - 2, len(res) - 1]:
            res[idx]['total_balance'] = res[idx].get('balance', 0)
            res[idx]['billed_balance'] = res[idx].get('balance', 0)
            res[idx]['cash_balance'] = 0
            res[idx]['billed_debit'] = res[idx].get('total_debit', 0)
            res[idx]['cash_debit'] = 0
            res[idx]['billed_credit'] = res[idx].get('total_credit', 0)
            res[idx]['cash_credit'] = 0
            res[idx]['currency'] = filters.get("presentation_currency") or filters.get("account_currency") or ""
            res[idx]['voucher_no_trim'] = ""
            res[idx]['remark'] = ""
            res[idx]['qty'] = 0

    if res:
        closing_balance = res[-1].get("balance")

    res.append({})

    if filters.get("show_party_wise_closing") and filters.get("party"):
        party_filter = filters.get("party")

        if isinstance(party_filter, list):
            customer_filters = {"primary_customer": ["in", party_filter]}
        else:
            customer_filters = {"primary_customer": party_filter}

        customer_list = frappe.get_all("Customer", filters=customer_filters, pluck="name")
        party_filter = filters.get("party")

        if isinstance(party_filter, list):
            customer_list.extend(party_filter)
        else:
            if party_filter not in customer_list:
                customer_list.append(party_filter)

        res.extend(get_outstanding_amount_customer_wise(filters, customer_list, res))
        if res:
            res[-1]["balance"] = flt(closing_balance) - flt(res[-1].get("balance", 0.00))

        res.append({
            "party": "Closing",
            "balance": closing_balance,
            "total_balance": closing_balance,
        })
        res[-1]["__expanded_list__"] = customer_list

    else:
        res.append({
            "party": "Closing",
            "balance": closing_balance,
            "total_balance": closing_balance,
        })

    if reconciled_amount != 0:
        res.append({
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
        if outstanding_amount != 0:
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

    if getdate(filters.from_date) > getdate(filters.to_date):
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
            gle.against, gle.is_opening, gle.creation, pe.pe_ref {select_fields}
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

        if isinstance(parties, str):
            try:
                parties = frappe.parse_json(parties)
            except Exception:
                parties = [parties]

        if not isinstance(parties, list):
            parties = [parties]

        parties = [p for p in parties if p]

        if parties:
            if len(parties) == 1:
                filters["party"] = parties[0]
                conditions.append("gle.party = %(party)s")
            else:
                placeholders = []
                for i, party in enumerate(parties):
                    key = f"party_{i}"
                    filters[key] = party
                    placeholders.append(f"%({key})s")
                conditions.append(f"gle.party IN ({', '.join(placeholders)})")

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
            if filters.get("company_fb") and cstr(filters.get("finance_book")) != cstr(filters.get("company_fb")):
                frappe.throw(_("To use a different finance book, please uncheck 'Include Default Book Entries'"))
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

    data.append(totals.opening)

    if filters.get("group_by") != "Group by Voucher (Consolidated)":
        for acc, acc_dict in gle_map.items():
            if acc_dict.entries:
                data.append({})
                if filters.get("group_by") != "Group by Voucher":
                    data.append(acc_dict.totals.opening)
                data += acc_dict.entries
                data.append(acc_dict.totals.total)
                if filters.get("group_by") != "Group by Voucher":
                    data.append(acc_dict.totals.closing)
        data.append({})
    else:
        data += entries

    data.append(totals.total)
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

        d["total_debit"] = flt(d.get("debit", 0))
        d["total_credit"] = flt(d.get("credit", 0))
        d["account_currency"] = filters.account_currency
        d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

        d["total_balance"] = d["balance"]
        d["billed_balance"] = d["balance"]
        d["cash_balance"] = 0

        if d.get("voucher_type") == "Sales Invoice":
            if flt(d.get("total_debit", 0)) == 0:
                d["other_amount"] = 0
                d["bill_amount"] = 0
            else:
                d["billed_debit"] = flt(d.get("bill_amount", 0))
                d["cash_debit"] = flt(d.get("other_amount", 0))
            d["billed_debit"] = flt(d.get("bill_amount", 0))
            d["cash_debit"] = flt(d.get("other_amount", 0))
            d["billed_credit"] = 0
            d["cash_credit"] = 0
            d["qty"] = d.get("quantity", 0)
        elif d.get("voucher_type") == "Payment Entry":
            d["billed_debit"] = 0
            d["cash_debit"] = 0
            d["billed_credit"] = 0
            d["cash_credit"] = flt(d.get("credit", 0))
            d["qty"] = 0
        elif d.get("voucher_type") == "Journal Entry":
            if flt(d.get("debit", 0)) > 0:
                d["billed_debit"] = 0
                d["cash_debit"] = flt(d.get("debit", 0))
                d["billed_credit"] = 0
                d["cash_credit"] = 0
            else:
                d["billed_debit"] = 0
                d["cash_debit"] = 0
                d["billed_credit"] = 0
                d["cash_credit"] = flt(d.get("credit", 0))
            d["qty"] = 0
        else:
            d["billed_debit"] = flt(d.get("debit", 0))
            d["cash_debit"] = 0
            d["billed_credit"] = flt(d.get("credit", 0))
            d["cash_credit"] = 0
            d["qty"] = d.get("quantity", 0)

        if d.get("voucher_no"):
            d["voucher_no_trim"] = str(d["voucher_no"])[-4:]
        else:
            d["voucher_no_trim"] = ""

        d["currency"] = filters.get("presentation_currency") or filters.get("account_currency") or ""
        d["remark"] = d.get("remarks", "")

        if d.get("party") and d.get("party_type"):
            if d.get("party_type") == "Customer":
                d["party_name"] = frappe.db.get_value("Customer", d.get("party"), "customer_name") or d.get("party")
            elif d.get("party_type") == "Supplier":
                d["party_name"] = frappe.db.get_value("Supplier", d.get("party"), "supplier_name") or d.get("party")
            else:
                d["party_name"] = d.get("party")
        else:
            d["party_name"] = d.get("party", "")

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
        {"label": _("Quantity"), "fieldname": "quantity", "fieldtype": "Float", "width": 120},
        {"label": _("Bill Amount"), "fieldname": "bill_amount", "fieldtype": "Float", "width": 120},
        {"label": _("Other Amount"), "fieldname": "other_amount", "fieldtype": "Float", "width": 120},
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
        {"label": _("Remarks"), "fieldname": "remarks", "width": 160},
        {"label": _("Si Ref"), "fieldname": "si_ref", "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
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
            "label": _("Create Journal Entry"),
            "fieldname": "create_journal_entry",
            "fieldtype": "button",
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


def expand_party_list(selected_parties):
    if isinstance(selected_parties, str):
        try:
            selected_parties = frappe.parse_json(selected_parties)
        except Exception:
            selected_parties = [selected_parties]

    if not isinstance(selected_parties, list):
        selected_parties = [selected_parties]

    expanded_parties = set(selected_parties)

    for party in selected_parties:
        if not frappe.db.exists("Customer", party):
            continue

        primary_customer = frappe.db.get_value("Customer", party, "primary_customer")
        reference_customer = primary_customer or party

        related_customers = frappe.get_all(
            "Customer",
            filters={"primary_customer": reference_customer},
            pluck="name"
        )

        expanded_parties.add(reference_customer)
        expanded_parties.update(related_customers)

    return list(expanded_parties)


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

    if filters.get("party"):
        if isinstance(filters.party, (list, tuple)):
            party_placeholder = ", ".join(f"'{p}'" for p in filters.party)
            conditions += f" AND gle.`party` IN ({party_placeholder})"
        else:
            conditions += f" AND gle.`party` = '{filters.party}'"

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


@frappe.whitelist()
def save_report(filters, data):
    import os
    import re
    from frappe.utils import now_datetime
    import frappe
    import json

    filters = frappe.parse_json(filters)
    data = frappe.parse_json(data)
    parties = []

    def get_party_name(party_type, party):
        if not party_type or not party:
            return ""
        fieldname_map = {
            "Customer": "customer_name",
            "Supplier": "supplier_name"
        }
        fieldname = fieldname_map.get(party_type, "name")
        return frappe.db.get_value(party_type, party, fieldname) or party

    if filters.get("party_type") and filters.get("party"):
        filter_party_name = get_party_name(filters.get("party_type").strip(), filters.get("party").strip())
        if filter_party_name and filter_party_name.strip():
            parties.append(filter_party_name.strip())

    added = set(parties)
    for row in data:
        party_type = (row.get("party_type") or "").strip()
        party = (row.get("party") or "").strip()
        if party and party_type:
            name = get_party_name(party_type, party)
            if name and name.strip() and name.strip() not in added:
                parties.append(name.strip())
                added.add(name.strip())

    party_list = "<br>".join(parties)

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

	body, .print-format {
		font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
		font-size: 12px;
		color: #000;
	}

	h2, h4, h5, h6 {
		font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
		font-weight: 500;
		text-align: center;
		margin: 7px 10px;
	}

	table, td, th {
		border: 2px solid black;
		border-collapse: collapse;
        margin: 7px 10px;
	}

	.tbspace > tbody > tr > td {
		margin: 0 !important;
		border-spacing: 0 !important;
	}

	tbody tr:nth-child(even) {
		background-color: rgb(247, 246, 248);
	}

    td, th {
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
			{% elif loop.index0 == (data|length - 2) %}
				<td width="16%" valign="top" colspan="2">
					<p align="center">
						<b><strong>Total Balance</strong></b>
					</p>
				</td>
			{% elif loop.index0 == (data|length - 1) %}
				<td width="16%" valign="top" colspan="2">
					<p align="center">
						<b><strong>Closing Balance</strong></b>
					</p>
				</td>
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

							{% if entry.voucher_no == "Total Balance" %}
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
                <p align="right"><span style="float:left;font-weight:bold">Bill:</span> {{ frappe.utils.fmt_money(entry.billed_balance or 0) }}</p>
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
        "frappe": frappe
    }

    html = frappe.render_template(template, context)

    folder_path = os.path.join(
        frappe.get_site_path("public", "files"),
        "HTML Reports"
    )
    os.makedirs(folder_path, exist_ok=True)

    company = filters.get("company", "All")
    party_name = filters.get("party_name", "All")
    current_datetime = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    raw_filename = f"{company} - {party_name} - {current_datetime}"
    safe_filename = re.sub(r'[^a-zA-Z0-9_\- ]', "_", raw_filename) + ".html"
    file_path = os.path.join(folder_path, safe_filename)

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)

    folder_doc = frappe.db.get_value("File", {"file_name": "HTML Reports", "is_folder": 1}, "name")
    if not folder_doc:
        folder_doc = frappe.get_doc({
            "doctype": "File",
            "file_name": "HTML Reports",
            "is_folder": 1,
            "folder": "Home",
            "is_private": 0
        }).insert(ignore_permissions=True).name

    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": safe_filename,
        "folder": folder_doc,
        "is_private": 0,
        "content": None,
        "attached_to_doctype": None,
        "attached_to_name": None,
    })
    file_doc.file_url = f"/files/HTML Reports/{safe_filename}"
    file_doc.insert(ignore_permissions=True)
    frappe.db.commit()

    shareable_link = f"https://amzn-s3-millenium.s3.eu-north-1.amazonaws.com/{file_doc.dfp_external_storage_s3_key}"

    return {
        "status": "success",
        "file_url": shareable_link
    }


@frappe.whitelist()
def create_account_reco_entry(posting_date, company, alternate_company, account, alternate_account, reconciled_amount, alternate_reconciled_amount, party_type, party):
    try:
        if not all([party, company, posting_date, party_type]):
            return {"status": "error", "message": _("Missing required parameters")}

        total_balance = flt(total_balance)
        if total_balance == 0:
            return {"status": "error", "message": _("Cannot create Journal Entry for zero amount")}

        if not debit_account or not credit_account:
            default_accounts = get_journal_entry_accounts(company, party_type)
            if not default_accounts:
                return {"status": "error", "message": _("Default accounts not found for company")}

            party_account = default_accounts.get("party_account")
            write_off_account = default_accounts.get("write_off_account")

            if total_balance > 0:
                debit_account = write_off_account
                credit_account = party_account
            else:
                debit_account = party_account
                credit_account = write_off_account

        for acc in [debit_account, credit_account]:
            if not frappe.db.exists("Account", acc):
                return {"status": "error", "message": _(f"Account {acc} does not exist")}

        amount = abs(total_balance)

        if total_balance > 0:
            accounts = [
                {"account": debit_account, "debit_in_account_currency": amount, "credit_in_account_currency": 0, "party_type": None, "party": None},
                {"account": credit_account, "debit_in_account_currency": 0, "credit_in_account_currency": amount, "party_type": party_type, "party": party}
            ]
        else:
            accounts = [
                {"account": debit_account, "debit_in_account_currency": amount, "credit_in_account_currency": 0, "party_type": party_type, "party": party},
                {"account": credit_account, "debit_in_account_currency": 0, "credit_in_account_currency": amount, "party_type": None, "party": None}
            ]

        journal_entry = frappe.get_doc({
            "doctype": "Journal Entry",
            "posting_date": getdate(posting_date),
            "company": company,
            "accounts": accounts,
            "voucher_type": "Journal Entry",
            "user_remark": f"Outstanding Balance Settlement for {party}",
            "docstatus": 0
        })

        journal_entry.insert(ignore_permissions=True)

        return {
            "status": "success",
            "journal_entry_name": journal_entry.name,
            "message": _("Draft Journal Entry created successfully"),
            "amount": amount,
            "debit_account": debit_account,
            "credit_account": credit_account,
            "party": party
        }

    except Exception as e:
        return {"status": "error", "message": f"Error creating Journal Entry: {str(e)}"}


def get_account_reco(filters):
    try:
        party = filters.get("party") or filters.get("customer") or filters.get("primary_customer")
        company = filters.get("company")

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
        acct_date = row.get("account_reco_date") or None
        if acct_date:
            acct_date = getdate(acct_date)

        reco_amt = flt(row.get("reconciled_amount") or 0.0)
        return {"account_reco_date": acct_date, "reconciled_amount": reco_amt}

    except Exception as e:
        return {"account_reco_date": None, "reconciled_amount": 0.0}


@frappe.whitelist()
def make_account_reco_entry(posting_date, company, reconciled_amount, party_type, party, remarks):
    doc = frappe.new_doc("Account Reco")
    doc.posting_date = posting_date
    doc.company = company
    doc.reconciled_amount = reconciled_amount
    doc.party_type = party_type
    doc.party = party
    doc.remark = remarks
    doc.save(ignore_permissions=True)
    doc.submit()


@frappe.whitelist()
def create_account_reco_entry_backend(party, company, posting_date, total_balance, party_type, remarks):
    from frappe.utils import flt

    if not (party and company):
        frappe.throw("Customer and Company are required")

    company_clean = company.strip().lower()
    main_customer = frappe.get_doc("Customer", party)
    customers_to_update = set([party])

    if main_customer.primary_customer:
        primary = main_customer.primary_customer
        linked_customers = frappe.get_all("Customer", filters={"primary_customer": primary}, pluck="name")
        for c in linked_customers:
            customers_to_update.add(c)
    else:
        linked_customers = frappe.get_all("Customer", filters={"primary_customer": party}, pluck="name")
        if linked_customers:
            for c in linked_customers:
                customers_to_update.add(c)

    customers_to_update = list(customers_to_update)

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

        customer_doc.flags.ignore_mandatory = True
        customer_doc.flags.ignore_permissions = True
        customer_doc.flags.ignore_version = True
        customer_doc.flags.ignore_audit = True
        customer_doc.flags.no_notify = True
        customer_doc.save(ignore_permissions=True, ignore_version=True)

        frappe.db.set_value("Customer", customer_doc.name, {
            "modified": customer_doc.modified,
            "modified_by": customer_doc.modified_by
        }, update_modified=False)

    frappe.db.commit()
    make_account_reco_entry(posting_date, company, total_balance, party_type, party, remarks)

    frappe.msgprint(f"✅ Account reconciliation updated for {', '.join(customers_to_update)}")

    return f"Updated: {customers_to_update}"