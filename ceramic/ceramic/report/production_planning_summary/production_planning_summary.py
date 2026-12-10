# Copyright (c) 2013, FinByz Tech Pvt Ltd and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import today, cint


def execute(filters=None):
    columns, data = [], []
    filters = frappe._dict(filters or {})
    columns = get_columns(filters)
    data = get_data(filters)
    return columns, data


def get_columns(filters=None):
    filters = filters or frappe._dict()
    columns = get_base_columns()

    if filters.get("show_customer_group"):
        idx = next(i for i, c in enumerate(columns) if c["fieldname"] == "item_group") + 1
        columns.insert(idx, {
            "fieldname": "customer_group",
            "label": _("Customer Group"),
            "fieldtype": "Link",
            "options": "Customer Group",
            "width": 150
        })

    if filters.get("include_manufacturing_plans"):
        idx = next(i for i, c in enumerate(columns) if c["fieldname"] == "to_manufacture")
        columns.insert(idx, {
            "fieldname": "manufacturing_planned_qty",
            "label": _("Manufacturing Planned Qty"),
            "fieldtype": "Float",
            "width": 120
        })

    return columns


def get_base_columns():
    columns = [
        {
            "fieldname": "item_code",
            "label": _("Item Code"),
            "fieldtype": "Link",
            "options": "Item",
            "width": 165
        },
        {
            "fieldname": "item_name",
            "label": _("Item Name"),
            "fieldtype": "Data",
            "width": 164
        },
        {
            "label": _("Punch No"),
            "fieldname": "punch_no",
            "fieldtype": "Data",
            "width": 80
        },
        {
            "fieldname": "so_no",
            "label": _("No of Sales Order"),
            "fieldtype": "Int",
            "width": 164
        },
        {
            "fieldname": "packing_type",
            "label": _("Packing Type"),
            "fieldtype": "Link",
            "options": "Packing Type",
            "width": 164
        },
        {
            "fieldname": "item_group",
            "label": _("Item Group"),
            "fieldtype": "Link",
            "options": "Item Group",
            "width": 170
        },
        {
            "fieldname": "ordered_qty",
            "label": _("Ordered Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "delivered_qty",
            "label": _("Delivered Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "pending_qty",
            "label": _("Pending Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "total_pending_qty",
            "label": _("Total Pending Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "total_to_pick",
            "label": _("Total To Pick Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "to_pick",
            "label": _("To Pick Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "actual_qty",
            "label": _("Actual Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "picked_total",
            "label": _("Picked Total"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "to_remaining",
            "label": _("Remaining Qty"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "to_manufacture",
            "label": _("To Manufacture"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "product_after_stock",
            "label": _("Product After Stock"),
            "fieldtype": "Float",
            "width": 120
        },
        {
            "fieldname": "view_details",
            "label": _("View"),
            "fieldtype": "Data",
            "width": 120
        }
    ]

    return columns


def get_data(filters):
    conditions = get_conditions(filters)
    total_qty_data_conditions = get_conditions_total_qty(filters)
    # "Show Customer Group" splits each item / packing type row per customer group
    by_customer_group = bool(filters.get('show_customer_group'))
    cg_select = ", so.`customer_group` as customer_group" if by_customer_group else ""
    cg_group = ", so.`customer_group`" if by_customer_group else ""
    data = frappe.db.sql(f"""
        SELECT
            so.lock_picked_qty, soi.`item_code`, SUM(soi.delivered_qty) as delivered_qty, i.`item_name`, i.`item_group`, SUM(soi.`qty`) as `ordered_qty`, SUM(soi.`qty` - soi.delivered_qty) as `pending_qty`,
            SUM(soi.picked_qty - soi.delivered_qty - soi.wastage_qty) as picked_total, SUM(soi.qty - soi.picked_qty) as to_pick,
            SUM(soi.`picked_qty`) as `picked_qty`, soi.packing_type as packing_type, i.punch_no, COUNT(DISTINCT soi.parent) as so_no,
            SUM(IFNULL(soi.manufacturing_planned_qty, 0)) as manufacturing_planned_qty{cg_select}
        FROM
            `tabSales Order Item` as soi JOIN
            `tabSales Order` as so ON so.`name` = soi.`parent` AND so.`docstatus` = 1 JOIN
            `tabItem` as i on i.`name` = soi.`item_code`
        WHERE
            {conditions}
            AND so.docstatus = 1
            AND soi.`qty` != soi.delivered_qty
        GROUP BY
            soi.`item_code`, soi.packing_type{cg_group}
    """, as_dict=True)

    total_qty_data = frappe.db.sql(f"""
        SELECT
            so.lock_picked_qty, soi.`item_code`, SUM(soi.`qty` - soi.delivered_qty) as `total_pending_qty`, SUM(soi.qty - soi.picked_qty) as total_to_pick,
            soi.packing_type as packing_type{cg_select}
        FROM
            `tabSales Order Item` as soi JOIN
            `tabSales Order` as so ON so.`name` = soi.`parent` AND so.`docstatus` = 1 JOIN
            `tabItem` as i on i.`name` = soi.`item_code`
        WHERE
            {total_qty_data_conditions}
            AND so.docstatus = 1
            AND soi.`qty` != soi.delivered_qty
        GROUP BY
            soi.`item_code`, soi.packing_type{cg_group}
    """, as_dict=True)

    total_qty_data_map = {}
    for row in total_qty_data:
        total_qty_data_map[row.item_code, row.packing_type, row.get('customer_group')] = row

    for item in data:
        actual_qty = frappe.db.sql(f"""
        SELECT
            SUM(sle.`actual_qty`) AS `actual_qty`
        FROM
            `tabStock Ledger Entry` as sle
            JOIN `tabBatch` as batch on batch.name = sle.batch_no
        WHERE
            sle.is_cancelled = 0 and sle.`item_code`='{item['item_code']}'
            and sle.`company` = '{filters['company']}'
            and batch.`packing_type` = '{item['packing_type']}'
        """)

        item['actual_qty'] = actual_qty[0][0] or 0.0
        item['to_manufacture'] = item['pending_qty'] - \
            item['actual_qty'] if item['pending_qty'] > item['actual_qty'] else 0

        if filters.get('include_manufacturing_plans'):
            # qty already planned in Manufacturing Plans no longer needs to be manufactured
            item['to_manufacture'] = max(
                item['to_manufacture'] - (item['manufacturing_planned_qty'] or 0), 0)

        total_row = total_qty_data_map.get(
            (item.item_code, item.packing_type, item.get('customer_group')))
        item['total_pending_qty'] = total_row.total_pending_qty if total_row else 0
        item['total_to_pick'] = total_row.total_to_pick if total_row else 0
        item['product_after_stock'] = item['to_pick'] - item['actual_qty']
        item['to_remaining'] = item['actual_qty'] - item['picked_total']
        view_details_html = f"""
        <div style="background-color: #D3D3D3; color: white; padding: 5px 10px; text-decoration: none; border-radius: 4px;">
            <a href="#" data-item-code="{item['item_code']}" data-item-group="{item['item_group']}" data-packing-type="{item['packing_type']}" onclick="showItemDetails(this,{filters})">
                View
            </a>
        </div>
        """
        item["view_details"] = view_details_html

    return data


def get_conditions(filters):
    conditions = ''
    if filters.get('company'):
        conditions += f"so.`company` = '{filters.get('company')}'"

    if filters.get('item_group'):
        conditions += f" AND i.`item_group` = '{filters.get('item_group')}'"

    if filters.get('show_locked_qty'):
        conditions += f" AND so.`lock_picked_qty` = '{filters.get('show_locked_qty')}'"

    if filters.get('item_code'):
        conditions += f" AND soi.`item_code` = '{filters.get('item_code')}'"

    if filters.get('order_priority'):
        conditions += f" AND soi.`order_item_priority` >= '{cint(filters.get('order_priority'))}'"

    if filters.get('sales_head'):
        conditions += f" AND so.`sales_head` = '{filters.get('sales_head')}'"

    if filters.get('opening_date'):
        conditions += f" AND so.transaction_date  between  '{filters.get('opening_date')[0]}' and '{filters.get('opening_date')[1]}'"

    if filters.get('date'):
        conditions += f" AND so.`delivery_date` <= '{filters.get('date')}'"

    conditions += get_customer_group_condition(filters)

    if filters.get('include_only_locked_so'):
        conditions += " AND so.`lock_picked_qty` = 1"

    conditions += " AND so.status not in ('On Hold', 'Completed' , 'Closed')"

    return conditions


def get_customer_group_condition(filters):
    # includes child customer groups of the selected group
    if not filters.get('customer_group'):
        return ""
    lft, rgt = frappe.db.get_value(
        "Customer Group", filters.get('customer_group'), ["lft", "rgt"]) or (0, 0)
    return f""" AND so.`customer_group` IN (
        SELECT name FROM `tabCustomer Group` WHERE lft >= {cint(lft)} AND rgt <= {cint(rgt)})"""


def get_conditions_total_qty(filters):
    conditions = ''
    if filters.get('company'):
        conditions += f"so.`company` = '{filters.get('company')}'"

    if filters.get('item_group'):
        conditions += f" AND i.`item_group` = '{filters.get('item_group')}'"

    if filters.get('item_code'):
        conditions += f" AND soi.`item_code` = '{filters.get('item_code')}'"

    conditions += get_customer_group_condition(filters)

    conditions += " AND so.status not in ('On Hold', 'Completed' , 'Closed')"

    return conditions
