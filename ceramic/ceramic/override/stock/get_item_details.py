import json
import frappe
from frappe.utils import add_days, cint, flt

#NewV16: 'get_so_reservation_for_item' and 'process_args' were removed from erpnext.stock.get_item_details in v16; removed from import and added missing 'add_days', 'get_default_bom'
# from erpnext.stock.get_item_details import get_party_item_code, set_valuation_rate, update_party_blanket_order, get_price_list_rate, get_pos_profile_item_details, get_bin_details, get_gross_profit, get_batch_qty, get_so_reservation_for_item, get_serial_no, process_args, validate_item_details, get_basic_details, get_item_tax_template, get_item_tax_map
from erpnext.stock.get_item_details import (
    get_basic_details,
    get_batch_qty,
    get_bin_details,
    get_default_bom,
    get_item_tax_map,
    get_item_tax_template,
    get_party_item_code,
    get_pos_profile_item_details,
    get_price_list_rate,
    get_serial_no,
    set_valuation_rate,
    update_party_blanket_order,
    validate_item_details,
)
from erpnext.accounts.doctype.pricing_rule.pricing_rule import get_pricing_rule_for_item

#NewV16: 'get_gross_profit' was removed from erpnext.stock.get_item_details in later v16 releases; defined locally with the same logic
def get_gross_profit(out):
    if out.valuation_rate:
        out.update({"gross_profit": ((out.base_rate - out.valuation_rate) * out.stock_qty)})

    return out

from ceramic.ceramic.override.stock.batch import get_batch_no
from six import string_types, iteritems


#NewV16: 'process_args' was removed from erpnext.stock.get_item_details in v16, defined locally to parse incoming arguments
def process_args(args):
    if isinstance(args, str):
        args = json.loads(args)

    args = frappe._dict(args)

    if not args.get("price_list"):
        args.price_list = args.get("selling_price_list") or args.get("buying_price_list")

    if not args.get("item_code") and args.get("barcode"):
        from erpnext.stock.get_item_details import get_item_code

        args.item_code = get_item_code(barcode=args.barcode)
    elif not args.get("item_code") and args.get("serial_no"):
        from erpnext.stock.get_item_details import get_item_code

        args.item_code = get_item_code(serial_no=args.serial_no)

    return args


#NewV16: 'get_so_reservation_for_item' was removed from erpnext.stock.get_item_details in v16, defined locally for serial reservation lookup
def get_so_reservation_for_item(args):
    reserved_so = None
    if args.get("against_sales_order"):
        reserved_so = args.get("against_sales_order")
    elif args.get("against_sales_invoice"):
        sales_order = frappe.db.get_value(
            "Sales Invoice Item",
            {"parent": args.get("against_sales_invoice"), "item_code": args.get("item_code")},
            "sales_order",
        )
        if sales_order:
            reserved_so = sales_order

    return reserved_so



@frappe.whitelist()
def get_item_details(ctx=None, doc=None, for_validate=False, overwrite_warehouse=True, args=None):
    """
            args = {
                    "item_code": "",
                    "warehouse": None,
                    "customer": "",
                    "conversion_rate": 1.0,
                    "selling_price_list": None,
                    "price_list_currency": None,
                    "plc_conversion_rate": 1.0,
                    "doctype": "",
                    "name": "",
                    "supplier": None,
                    "transaction_date": None,
                    "conversion_rate": 1.0,
                    "buying_price_list": None,
                    "is_subcontracted": "Yes" / "No",
                    "ignore_pricing_rule": 0/1
                    "project": ""
                    "set_warehouse": ""
            }
    """

    # NewV16: the v16 client sends `ctx` (was `args`); accept both
    args = process_args(ctx if ctx is not None else args)
    item = frappe.get_cached_doc("Item", args.item_code)
    validate_item_details(args, item)

    out = get_basic_details(args, item, overwrite_warehouse)

    if isinstance(doc, string_types):
        doc = json.loads(doc)

    if doc and doc.get('doctype') == 'Purchase Invoice':
        args['bill_date'] = doc.get('bill_date')

    if doc:
        args['posting_date'] = doc.get('posting_date')
        args['transaction_date'] = doc.get('transaction_date')

    get_item_tax_template(args, item, out)
    #NewV16: In ERPNext v16, get_item_tax_map requires keyword-only arguments doc=..., tax_template=...
    # out["item_tax_rate"] = get_item_tax_map(args.company, args.get("item_tax_template") if out.get("item_tax_template") is None
    #                                         else out.get("item_tax_template"), as_json=True)
    _tax_tmpl = args.get("item_tax_template") if out.get("item_tax_template") is None else out.get("item_tax_template")
    out["item_tax_rate"] = get_item_tax_map(doc=doc or args, tax_template=_tax_tmpl, as_json=True)

    get_party_item_code(args, item, out)

    set_valuation_rate(out, args)

    update_party_blanket_order(args, out)

    get_price_list_rate(args, item, out)

    if args.customer and cint(args.is_pos):
        out.update(get_pos_profile_item_details(args.company, args))

    if out.get("warehouse"):
        out.update(get_bin_details(args.item_code, out.warehouse))

    # update args with out, if key or value not exists
    for key, value in iteritems(out):
        if args.get(key) is None:
            args[key] = value

    # data = get_pricing_rule_for_item(
    #     args, out.price_list_rate, doc)

    # out.update(data)

    update_stock(args, out)

    if args.transaction_date and item.lead_time_days:
        out.schedule_date = out.lead_time_date = add_days(args.transaction_date,
                                                          item.lead_time_days)

    if args.get("is_subcontracted") == "Yes":
        out.bom = args.get('bom') or get_default_bom(args.item_code)

    get_gross_profit(out)
    if args.doctype == 'Material Request':
        out.rate = args.rate or out.price_list_rate
        out.amount = flt(args.qty * out.rate)

    # NewV16: same warehouse permission check as v16 core get_item_details
    import erpnext
    for warehouse in (out.get("warehouse"), args.get("warehouse"), args.get("from_warehouse")):
        if warehouse:
            erpnext.require_user_permission("Warehouse", warehouse)

    return out


def update_stock(args, out):
    if (args.get("doctype") == "Delivery Note" or
            (args.get("doctype") == "Sales Invoice" and args.get('update_stock'))) \
            and out.warehouse and out.stock_qty > 0:

        if out.has_batch_no and not args.get("batch_no"):
            out.batch_no = get_batch_no(out.item_code, out.warehouse, out.qty)
            # v16 enforces `batch_no: str` on get_batch_qty; get_batch_no returns None when
            # no batch has stock, so only look up the batch qty when a batch was found.
            if out.batch_no:
                actual_batch_qty = get_batch_qty(
                    out.batch_no, out.warehouse, out.item_code)
                if actual_batch_qty:
                    out.update(actual_batch_qty)

        if out.has_serial_no and args.get('batch_no'):
            reserved_so = get_so_reservation_for_item(args)
            out.batch_no = args.get('batch_no')
            out.serial_no = get_serial_no(
                out, args.serial_no, sales_order=reserved_so)

        elif out.has_serial_no:
            reserved_so = get_so_reservation_for_item(args)
            out.serial_no = get_serial_no(
                out, args.serial_no, sales_order=reserved_so)
