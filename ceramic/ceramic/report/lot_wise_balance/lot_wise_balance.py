# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

from __future__ import unicode_literals

import frappe
from frappe.query_builder.functions import Sum
from frappe import _
from frappe.utils import cint, flt, getdate, get_url_to_form


def execute(filters=None):
    if not filters:
        filters = {}

    float_precision = cint(frappe.db.get_default("float_precision")) or 3

    columns = get_columns(filters)
    item_pick_map = get_picked_qty(filters, float_precision)
    iwb_map = get_item_warehouse_batch_map(filters, float_precision)
    conditions = ''
    if filters.get("to_date"):
        conditions += " AND pl.posting_date <= '%s'" % filters["to_date"]

    data = []
    if filters.get('warehouse'):
        for item in sorted(iwb_map):
            if not filters.get("item") or filters.get("item") == item:
                for wh in sorted(iwb_map[item]):
                    for batch in sorted(iwb_map[item][wh]):
                        qty_dict = iwb_map[item][wh][batch]
                        try:
                            picked_qty = item_pick_map[item][batch].pickedqty
                            unlocked_qty = item_pick_map[item][batch].unlocked_qty
                        except KeyError:
                            picked_qty = 0.0
                            unlocked_qty = 0.0

                        detail_button = """
                            <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                                type='button' item-code='{}' batch-no='{}' company='{}' from-date='{}' to-date='{}' bal-qty='{}', total-picked-qty = '{}' total-remaining-qty='{}' lot-no='{}'
                                onClick='get_picked_item_details(this.getAttribute("item-code"), this.getAttribute("batch-no"), this.getAttribute("company"), this.getAttribute("from-date"), this.getAttribute("to-date"), this.getAttribute("bal-qty"), this.getAttribute("total-picked-qty"), this.getAttribute("total-remaining-qty"), this.getAttribute("lot-no"))'>View</button>""".format(item, batch, filters.get('company'), filters.get('from_date'), filters.get('to_date'), flt(qty_dict.bal_qty, float_precision), picked_qty, flt(qty_dict.bal_qty, float_precision) - picked_qty, qty_dict.lot_no)

                        if qty_dict.opening_qty or qty_dict.in_qty or qty_dict.out_qty or qty_dict.bal_qty:
                            if filters.get('sales_order'):
                                so_picked_qty = get_so_picked_qty(filters.sales_order, item, batch) or 0.0
                            else:
                                so_picked_qty = 0.0
                            row = {
                                'item_code': item,
                                'lot_no': qty_dict.lot_no,
                                'packing_type': qty_dict.packing_type,
                                'balance_qty': flt(qty_dict.bal_qty, float_precision),
                                'picked_qty': picked_qty,
                                'unlocked_qty': unlocked_qty + (flt(qty_dict.bal_qty, float_precision) - picked_qty),
                                'remaining_qty': flt(qty_dict.bal_qty, float_precision) - picked_qty,
                                'picked_detail': detail_button,
                                'opening_qty': flt(qty_dict.opening_qty, float_precision),
                                'in_qty': flt(qty_dict.in_qty, float_precision),
                                'out_qty': flt(qty_dict.out_qty, float_precision),
                                'batch_no': batch,
                                'item_group': qty_dict.item_group,
                                'tile_quality': qty_dict.tile_quality,
                                'item_design': qty_dict.item_design,
                                'punch_no': qty_dict.punch_no,
                                'image': qty_dict.image,
                                'posting_date': qty_dict.posting_date,
                                'so_picked_qty': so_picked_qty,
                                'warehouse': wh,
                                'company': frappe.db.get_value("Warehouse", wh, "company"),
                                'location': qty_dict.location,
                                'change_location': f"""
                                    <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                                        type='button' item-code='{item}' batch-no='{batch}' current-location='{qty_dict.location or ""}'
                                        onClick='change_location(this.getAttribute("item-code"), this.getAttribute("batch-no"), this.getAttribute("current-location"))'>Change Location</button>"""
                            }

                            data.append(row)
    else:
        for item in iwb_map:
            if not filters.get("item") or filters.get("item") == item:
                for batch in sorted(iwb_map[item]):
                    qty_dict = iwb_map[item][batch]
                    try:
                        picked_qty = item_pick_map[item][batch].pickedqty
                        unlocked_qty = item_pick_map[item][batch].unlocked_qty
                    except KeyError:
                        picked_qty = 0.0
                        unlocked_qty = 0.0

                    detail_button = """
                        <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                            type='button' item-code='{}' batch-no='{}' company='{}' from-date='{}' to-date='{}' bal-qty='{}', total-picked-qty = '{}' total-remaining-qty='{}' lot-no='{}'
                            onClick='get_picked_item_details(this.getAttribute("item-code"), this.getAttribute("batch-no"), this.getAttribute("company"), this.getAttribute("from-date"), this.getAttribute("to-date"), this.getAttribute("bal-qty"), this.getAttribute("total-picked-qty"), this.getAttribute("total-remaining-qty"), this.getAttribute("lot-no"))'>View</button>""".format(item, batch, filters.get('company'), filters.get('from_date'), filters.get('to_date'), flt(qty_dict.bal_qty, float_precision), picked_qty, flt(qty_dict.bal_qty, float_precision) - picked_qty, qty_dict.lot_no)

                    if qty_dict.opening_qty or qty_dict.in_qty or qty_dict.out_qty or qty_dict.bal_qty:
                        if filters.get('sales_order'):
                            so_picked_qty = frappe.db.sql("""
                                SELECT SUM(pli.qty - pli.delivered_qty - pli.wastage_qty) 
                                FROM `tabPick List Item` as pli
                                LEFT JOIN `tabPick List` as pl on pli.parent = pl.name
                                WHERE pli.sales_order = %s AND pli.item_code = %s AND pli.batch_no = %s AND pl.docstatus = 1
                            """, (filters.sales_order, item, batch))[0][0] or 0.0

                        else:
                            so_picked_qty = 0.0
                        row = {
                            'item_code': item,
                            'lot_no': qty_dict.lot_no,
                            'packing_type': qty_dict.packing_type,
                            'balance_qty': flt(qty_dict.bal_qty, float_precision),
                            'picked_qty': picked_qty,
                            'unlocked_qty': unlocked_qty + (flt(qty_dict.bal_qty, float_precision) - picked_qty),
                            'remaining_qty': flt(qty_dict.bal_qty, float_precision) - picked_qty,
                            'picked_detail': detail_button,
                            'tile_qc_status': qty_dict.tile_qc_status,
                            'other_comments': qty_dict.other_comments,
                            'mor': qty_dict.mor,
                            'location': qty_dict.location,
                            'opening_qty': flt(qty_dict.opening_qty, float_precision),
                            'in_qty': flt(qty_dict.in_qty, float_precision),
                            'out_qty': flt(qty_dict.out_qty, float_precision),
                            'batch_no': batch,
                            'item_group': qty_dict.item_group,
                            'tile_quality': qty_dict.tile_quality,
                            'item_design': qty_dict.item_design,
                            'image': qty_dict.image,
                            'punch_no': qty_dict.punch_no,
                            'posting_date': qty_dict.posting_date,
                            'so_picked_qty': so_picked_qty,
                            'change_location': f"""
                                <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                                    type='button' item-code='{item}' batch-no='{batch}' current-location='{qty_dict.location or ""}'
                                    onClick='change_location(this.getAttribute("item-code"), this.getAttribute("batch-no"), this.getAttribute("current-location"))'>Change Location</button>"""
                        }

                        data.append(row)

    production_prices = {}
    for row in data:
        if row.get('item_code') and filters.get('warehouse'):
            item_grp = row.get('item_group') or ""
            if item_grp not in production_prices:
                production_prices[item_grp] = frappe.db.get_value("Item Group", item_grp, 'production_price') or 0.0
            prod_price = production_prices[item_grp]
            company = row.get('company') or filters.get('company') or ""
            item_code = row.get('item_code') or ""
            balance_qty = flt(row.get('balance_qty'), float_precision)
            warehouse = row.get('warehouse') or ""
            batch_no = row.get('batch_no') or ""
            lot_no = row.get('lot_no') or ""
            packing_type = row.get('packing_type') or ""

            row['new_qty'] = """
                    <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                        type='button' company='{company}' item-code='{item_code}' item-group='{item_group}' balance_qty='{balance_qty}' warehouse='{warehouse}' buying_unit_price='{buying_unit_price}' batch_no='{batch_no}' lot_no='{lot_no}' packing_type='{packing_type}'
                        onClick='new_qty_details(this.getAttribute("company"),this.getAttribute("item-code"),this.getAttribute("item-group"),this.getAttribute("balance_qty"),this.getAttribute("warehouse"),this.getAttribute("buying_unit_price"),this.getAttribute("batch_no"),this.getAttribute("lot_no"),this.getAttribute("packing_type"))'>Change Qty</button>""".format(
                company=frappe.utils.escape_html(str(company)),
                item_code=frappe.utils.escape_html(str(item_code)),
                item_group=frappe.utils.escape_html(str(item_grp)),
                balance_qty=balance_qty,
                warehouse=frappe.utils.escape_html(str(warehouse)),
                buying_unit_price=prod_price,
                batch_no=frappe.utils.escape_html(str(batch_no)),
                lot_no=frappe.utils.escape_html(str(lot_no)),
                packing_type=frappe.utils.escape_html(str(packing_type))
            )
    # NewV16: restored from v14 (Group Item Qty filter)
    if filters.get("group_item_qty"):
        grouped_totals = {}

        # First pass: calculate grouped sums per item and packing type
        for row in data:
            key = (row.get("item_code"), row.get("packing_type"))
            if key not in grouped_totals:
                grouped_totals[key] = {"balance_qty": 0, "remaining_qty": 0}
            grouped_totals[key]["balance_qty"] += flt(row.get("balance_qty"))
            grouped_totals[key]["remaining_qty"] += flt(row.get("remaining_qty"))

        # Second pass: assign grouped totals to every row
        for row in data:
            key = (row.get("item_code"), row.get("packing_type"))
            row["total_balance_qty"] = grouped_totals[key]["balance_qty"]
            row["total_remaining_qty"] = grouped_totals[key]["remaining_qty"]

    # frappe.msgprint(str(data))
    return columns, data


def get_columns(filters):
    """return columns based on filters"""

    columns = [
        {
            "label": _("Item Code"),
            "fieldname": "item_code",
            "fieldtype": "link",
            "options": "Item",
            "width": 300
        },
        {
            "label": _("Lot No"),
            "fieldname": "lot_no",
            "fieldtype": "Data",
            "width": 100
        },
        {
            "label": _("Packing Type"),
            "fieldname": "packing_type",
            "fieldtype": "link",
            "options": "Packing Type",
            "width": 110
        },
        {
            "label": _("Balance Qty"),
            "fieldname": "balance_qty",
            "fieldtype": "Float",
            "width": 80
        },
    ]

    # NewV16: restored from v14 (Group Item Qty filter columns)
    if filters.get('group_item_qty'):
        columns += [
            {
                "label": _("Total Balance Qty"),
                "fieldname": "total_balance_qty",
                "fieldtype": "Float",
                "width": 100
            }
        ]

    columns += [
        {
            "label": _("Picked Qty"),
            "fieldname": "picked_qty",
            "fieldtype": "Float",
            "width": 80
        },
    ]

    if not filters.get('warehouse'):
        columns += [
            {
                "label": _("Remaining Qty"),
                "fieldname": "remaining_qty",
                "fieldtype": "Float",
                "width": 80
            },
        ]

    if filters.get('group_item_qty'):
        columns += [
            {
                "label": _("Total Remaining Qty"),
                "fieldname": "total_remaining_qty",
                "fieldtype": "Float",
                "width": 100
            }
        ]

    if not filters.get('warehouse'):
        columns += [
            {
                "label": _("Details"),
                "fieldname": "picked_detail",
                "fieldtype": "Data",
                "width": 70
            }
        ]

    columns += [
        {
            "label": _("Location"),
            "fieldname": "location",
            "fieldtype": "Data",
            "width": 85
        }
    ]

    if filters.get('show_location'):
        columns += [
            {
                "label": _("Change Location"),
                "fieldname": "change_location",
                "fieldtype": "Data",
                "width": 120
            }
        ]
    if filters.get('sales_order'):
        columns += [
            {
                "label": _("Sales Order Picked Qty"),
                "fieldname": "so_picked_qty",
                "fieldtype": "Float",
                "width": 70,
                "default": 0
            }
        ]

    if not filters.get('warehouse'):
        columns += [
            # {
            #     "label": _("Tile QC Status"),
            #     "fieldname": "tile_qc_status",
            #     "fieldtype": "Link",
            #     "options": "Tile QC status",
            #     "width": 70
            # },

            # {
            #     "label": _("MOR"),
            #     "fieldname": "mor",
            #     "fieldtype": "Data",
            #     "width": 70
            # }
        ]

    columns += [
        {
            "label": _("Quality"),
            "fieldname": "tile_quality",
            "fieldtype": "Data",
            "width": 70
        },
        {
            "label": _("Item Group"),
            "fieldname": "item_group",
            "fieldtype": "Link",
            "options": "Item Group",
            "width": 250
        },
    ]

    if filters.get('warehouse'):
        columns += [
            {"label": _("Warehouse"), "fieldname": "warehouse",
             "fieldtype": "Link", "width": 80, "options": "Warehouse"},
            {"fieldname": "new_qty", "label": (
                "Change Qty"), "fieldtype": "button", "width": 100}
        ]

    columns += [
        {
            "label": _("Date"),
            "fieldname": "posting_date",
            "fieldtype": "Date",
            "width": 85
        },
        {
            "label": _("Batch"),
            "fieldname": "batch_no",
            "fieldtype": "Link",
            "options": "Batch",
            "width": 100
        },
        {
            "label": _("Other Comments"),
            "fieldname": "other_comments",
            "fieldtype": "Data",
            "width": 70
        },

        {
            "label": _("Item Design"),
            "fieldname": "item_design",
            "fieldtype": "Data",
            "width": 100
        }, {
            "label": _("Punch No"),
            "fieldname": "punch_no",
            "fieldtype": "Data",
            "width": 100
        },
        # {
        #     "label": _("Opening Qty"),
        #     "fieldname": "opening_qty",
        #     "fieldtype": "Float",
        #     "width": 80
        # },
        # {
        #     "label": _("In Qty"),
        #     "fieldname": "in_qty",
        #     "fieldtype": "Float",
        #     "width": 80
        # },
        # {
        #     "label": _("Out Qty"),
        #     "fieldname": "out_qty",
        #     "fieldtype": "Float",
        #     "width": 80
        # },
        # {
        #     "label": _("image"),
        #     "fieldname": "image",
        #     "fieldtype": "data",
        #     "width": 80
        # }
        {
            "label": _("Unlocked Qty"),
            "fieldname": "unlocked_qty",
            "fieldtype": "Float",
            "width": 80
        },

    ]

    return columns


def get_conditions(filters):
    conditions = ""
    if not filters.get("from_date"):
        frappe.throw(_("'From Date' is required"))

    if filters.get("to_date"):
        conditions += " and sle.posting_date <= '%s'" % filters["to_date"]
    else:
        frappe.throw(_("'To Date' is required"))

    if filters.get("item_group"):
        group_placeholder = ', '.join(f"'{i}'" for i in filters["item_group"])
        conditions += " and i.item_group in (%s)" % group_placeholder

    if filters.get("item_code"):
        item_placeholder = ', '.join(f"'{i}'" for i in filters["item_code"])
        conditions += " and sle.item_code in (%s)" % item_placeholder

    if filters.get("not_in_item_code"):
        not_in_item_placeholder = ', '.join(
            f"'{i}'" for i in filters["not_in_item_code"])
        conditions += " and sle.item_code not in (%s)" % not_in_item_placeholder

    if filters.get("tile_quality"):
        tile_quality_placeholder = ', '.join(
            f"'{i}'" for i in filters["tile_quality"])
        conditions += " and i.tile_quality in (%s)" % tile_quality_placeholder

    if filters.get("packing_type"):
        packing_type_placeholder = ', '.join(
            f"'{i}'" for i in filters["packing_type"])
        conditions += " and batch.packing_type in (%s)" % packing_type_placeholder

    if filters.get("not_in_packing_type"):
        not_in_packing_type_placeholder = ', '.join(
            frappe.db.escape(i) for i in filters["not_in_packing_type"])
        # IFNULL keeps batches that have no packing type (NULL NOT IN (...) would drop them)
        conditions += " and IFNULL(batch.packing_type, '') not in (%s)" % not_in_packing_type_placeholder

    if filters.get("company"):
        conditions += " and sle.company = '%s'" % filters["company"]

    if filters.get("sales_order"):
        so_doc = frappe.get_doc("Sales Order", filters.sales_order)
        so_item_list = [row.item_code for row in so_doc.items]

        so_item_list_placeholder = ', '.join(f"'{i}'" for i in so_item_list)
        conditions += " and sle.item_code in (%s)" % so_item_list_placeholder

    return conditions


# get all details
def get_stock_ledger_entries(filters):
    conditions = get_conditions(filters)
    if filters.get('warehouse'):
        return frappe.db.sql("""
            select 
                sle.item_code, 
                sle.warehouse, 
                i.item_group, 
                i.tile_quality, 
                i.item_design, 
                i.punch_no, 
                i.image as image, 
                batch.lot_no, 
                batch.packing_type, 
                COALESCE(sabb.batch_no, sle.batch_no) as batch_no, 
                MIN(sle.posting_date) as posting_date, 
                sum(COALESCE(sabb.qty, sle.actual_qty)) as actual_qty,
                batch.other_comments
            from `tabStock Ledger Entry` as sle 
            JOIN `tabItem` as i on i.item_code = sle.item_code
            LEFT JOIN `tabSerial and Batch Entry` as sabb on sabb.parent = sle.serial_and_batch_bundle
            JOIN `tabBatch` as batch on batch.name = COALESCE(sabb.batch_no, sle.batch_no)
            where sle.is_cancelled = 0 and sle.docstatus < 2 and ifnull(COALESCE(sabb.batch_no, sle.batch_no), '') != '' %s
            group by COALESCE(sabb.batch_no, sle.batch_no), sle.item_code, sle.warehouse
            having sum(actual_qty) != 0
            order by sle.item_code, sle.warehouse""" %
                             conditions, as_dict=1)
    else:
        return frappe.db.sql("""
            select 
                sle.item_code, 
                i.item_group, 
                i.tile_quality, 
                i.item_design,
                i.punch_no, 
                i.image as image, 
                batch.lot_no, 
                batch.packing_type, 
                COALESCE(sabb.batch_no, sle.batch_no) as batch_no, 
                MIN(sle.posting_date) as posting_date, 
                sum(COALESCE(sabb.qty, sle.actual_qty)) as actual_qty, 
                batch.tile_qc_status_item as tile_qc_status, 
                batch.other_comments,
                batch.mor,
                batch.location
            from `tabStock Ledger Entry` as sle 
            JOIN `tabItem` as i on i.item_code = sle.item_code
            LEFT JOIN `tabSerial and Batch Entry` as sabb on sabb.parent = sle.serial_and_batch_bundle
            JOIN `tabBatch` as batch on batch.name = COALESCE(sabb.batch_no, sle.batch_no)
            where sle.is_cancelled = 0 and sle.docstatus < 2 and ifnull(COALESCE(sabb.batch_no, sle.batch_no), '') != '' %s
            group by COALESCE(sabb.batch_no, sle.batch_no), sle.item_code
            having sum(actual_qty) != 0
            order by i.item_group, sle.item_code""" %
                             conditions, as_dict=1)


def get_item_warehouse_batch_map(filters, float_precision):
    sle = get_stock_ledger_entries(filters)
    iwb_map = {}

    from_date = getdate(filters["from_date"])
    to_date = getdate(filters["to_date"])
    for d in sle:
        if filters.get('warehouse'):
            iwb_map.setdefault(d.item_code, {}).setdefault(d.warehouse, {})\
                .setdefault(d.batch_no, frappe._dict({
                    "opening_qty": 0.0, "in_qty": 0.0, "out_qty": 0.0, "bal_qty": 0.0
                }))
            qty_dict = iwb_map[d.item_code][d.warehouse][d.batch_no]
        else:
            iwb_map.setdefault(d.item_code, {})\
                .setdefault(d.batch_no, frappe._dict({
                    "opening_qty": 0.0, "in_qty": 0.0, "out_qty": 0.0, "bal_qty": 0.0, "tile_qc_status": "", "other_comments": "", "mor": "", "location": ""
                }))
            qty_dict = iwb_map[d.item_code][d.batch_no]

        if d.posting_date < from_date:
            qty_dict.opening_qty = flt(qty_dict.opening_qty, float_precision) \
                + flt(d.actual_qty, float_precision)
        elif d.posting_date >= from_date and d.posting_date <= to_date:
            if flt(d.actual_qty) > 0:
                qty_dict.in_qty = flt(
                    qty_dict.in_qty, float_precision) + flt(d.actual_qty, float_precision)
            else:
                qty_dict.out_qty = flt(qty_dict.out_qty, float_precision) \
                    + abs(flt(d.actual_qty, float_precision))

        qty_dict.bal_qty = flt(
            qty_dict.bal_qty, float_precision) + flt(d.actual_qty, float_precision)
        qty_dict.lot_no = d.lot_no
        qty_dict.item_group = d.item_group
        qty_dict.tile_quality = d.tile_quality
        qty_dict.item_design = d.item_design
        qty_dict.punch_no = d.punch_no
        qty_dict.packing_type = d.packing_type
        qty_dict.image = d.image
        qty_dict.posting_date = d.posting_date
        qty_dict.tile_qc_status = d.tile_qc_status
        qty_dict.other_comments = d.other_comments
        qty_dict.mor = d.mor
        qty_dict.location = d.location
    return iwb_map


def get_picked_qty(filters, float_precision):
    picked = get_picked_items(filters)
    picked_map = {}
    for d in picked:
        picked_map.setdefault(d.item_code, {})\
            .setdefault(d.batch_no, frappe._dict({
                "pickedqty": 0.0, "unlocked_qty": 0.0
            }))
        picked_dict = picked_map[d.item_code][d.batch_no]
        picked_dict.pickedqty = flt(
            picked_dict.pickedqty, float_precision) + flt(d.pickedqty, float_precision)
        picked_dict.unlocked_qty += d.unlocked_qty
    return picked_map


def get_picked_items(filters):
    conditions = get_picked_conditions(filters)
    return frappe.db.sql(f"""
                SELECT pli.item_code, pli.batch_no, (pli.qty - (pli.wastage_qty + pli.delivered_qty)) as pickedqty,
                IF(so.lock_picked_qty=0,(pli.qty - (pli.wastage_qty + pli.delivered_qty)),0) as unlocked_qty
                FROM `tabPick List Item` as pli 
                JOIN `tabPick List` as pl on pli.parent = pl.name 
                JOIN `tabItem` as i on i.item_code = pli.item_code
                JOIN `tabSales Order`as so on so.name = pli.sales_order
                WHERE pl.docstatus = 1 {conditions}
                """, as_dict=1)


def get_picked_conditions(filters):
    conditions = ""

    if filters.get("to_date"):
        conditions += " and pl.posting_date <= '%s'" % filters["to_date"]
    else:
        frappe.throw(_("'To Date' is required"))

    if filters.get("item_group"):
        group_placeholder = ', '.join(f"'{i}'" for i in filters["item_group"])
        conditions += " and pli.item_group in (%s)" % group_placeholder

    if filters.get("item_code"):
        item_placeholder = ', '.join(f"'{i}'" for i in filters["item_code"])
        conditions += " and pli.item_code in (%s)" % item_placeholder

    if filters.get("not_in_item_code"):
        not_in_item_placeholder = ', '.join(
            f"'{i}'" for i in filters["not_in_item_code"])
        conditions += " and pli.item_code not in (%s)" % not_in_item_placeholder

    if filters.get("tile_quality"):
        tile_quality_placeholder = ', '.join(
            f"'{i}'" for i in filters["tile_quality"])
        conditions += " and i.tile_quality in (%s)" % tile_quality_placeholder

    if filters.get("company"):
        conditions += " and pl.company = '%s'" % filters["company"]

    if filters.get("sales_order"):
        so_doc = frappe.get_doc("Sales Order", filters.sales_order)
        so_item_list = [row.item_code for row in so_doc.items]

        so_item_list_placeholder = ', '.join(f"'{i}'" for i in so_item_list)

        conditions += " and i.item_code in (%s)" % so_item_list_placeholder

    return conditions

@frappe.whitelist()
def create_stock_entry(company, warehouse, item_code, balance_qty, buying_unit_price, new_qty, date=None, time=None, batch_no=None, lot_no=None, packing_type=None):

    if float(new_qty) < 0:
        frappe.throw("Please Don't Enter Negative Qty")

    abbr = frappe.db.get_value('Company', company, 'abbr')
    cost_center = frappe.get_cached_value('Company', company, "cost_center") or f"Main - {abbr}"
    se = None

    # 🔻 Material Issue
    if float(balance_qty) > float(new_qty):
        se_qty = abs(float(balance_qty) - float(new_qty))

        se = frappe.new_doc("Stock Entry")
        se.company = company
        se.stock_entry_type = "Material Issue"
        se.purpose = "Material Issue"
        se.set_posting_time = 1
        se.posting_date = date or frappe.utils.nowdate()
        se.posting_time = time or frappe.utils.nowtime()
        se.from_warehouse = warehouse

        se.append("items", {
            "item_code": item_code,
            "s_warehouse": warehouse,
            "qty": se_qty,
            "batch_no": batch_no,
            "lot_no": lot_no,
            "packing_type": packing_type,
            "cost_center": cost_center
        })

    # 🔺 Material Receipt
    elif float(balance_qty) < float(new_qty):
        se_qty = abs(float(balance_qty) - float(new_qty))

        se = frappe.new_doc("Stock Entry")
        se.company = company
        se.stock_entry_type = "Material Receipt"
        se.purpose = "Material Receipt"
        se.set_posting_time = 1
        se.posting_date = date or frappe.utils.nowdate()
        se.posting_time = time or frappe.utils.nowtime()
        se.to_warehouse = warehouse

        rate = flt(buying_unit_price) if buying_unit_price not in (None, "", "None") else 0.0

        se.append("items", {
            "item_code": item_code,
            "t_warehouse": warehouse,
            "qty": se_qty,
            "basic_rate": rate,
            "batch_no": batch_no,
            "lot_no": lot_no,
            "packing_type": packing_type,
            "cost_center": cost_center
        })

    else:
        frappe.throw("No quantity difference found")

    try:
        se.save(ignore_permissions=True)
        return se.name   # 🔥 RETURN DOCNAME
    except Exception as e:
        frappe.throw(str(e))


@frappe.whitelist()
def update_batch_location(item_code, batch_no, new_location):
    if not frappe.has_permission("Batch", "write"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)

    batch = frappe.get_doc("Batch", batch_no)
    batch.location = new_location
    batch.save()
    return True


def get_so_picked_qty(sales_order, item_code, batch_no):
	pli = frappe.qb.DocType("Pick List Item")
	return (
		frappe.qb.from_(pli)
		.select(Sum(pli.qty - pli.delivered_qty - pli.wastage_qty))
		.where((pli.sales_order == sales_order) & (pli.item_code == item_code) & (pli.batch_no == batch_no))
		.run()[0][0]
	)
