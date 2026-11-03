# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from datetime import date
from frappe.utils import cint, flt, getdate, get_url_to_form
from frappe.utils.nestedset import get_descendants_of


def execute(filters=None):
    # Define columns (required by Frappe's query report system)

    columns = [
        {
            "fieldname": "sales_order",
            "label": "Sales Order",
            "fieldtype": "Link",
            "options": "Sales Order",
            "width": 120
        },
        {
            "fieldname": "customer_name",
            "label": "Customer Name",
            "fieldtype": "Link",
            "options": "Customer",
            "width": 200
        },
        {
            "fieldname": "customer_group",
            "label": "Customer Group",
            "fieldtype": "Link",
            "options": "Customer Group",
            "width": 200
        },
        {
            "fieldname": "order_date",
            "label": "Order Date",
            "fieldtype": "Date",
            "width": 100
        },
        {
            "fieldname": "delivery_date",
            "label": "Delivery Date",
            "fieldtype": "Date",
            "width": 100
        },
        {
            "fieldname": "sales_head",
            "label": "Sales Head",
            "fieldtype": "Link",
            "options": "Sales Person",
            "width": 150
        },
        {
            "fieldname": "sales_representative_central",
            "label": "Sales Representative Central",
            "fieldtype": "Link",
            "options": "Sales Person",
            "width": 150
        },
        {
            "fieldname": "dispatch_person",
            "label": "Dispatch Person",
            "fieldtype": "Data",
            # "options": "Sales Person",
            "width": 150
        },
        {
            "fieldname": "view_details",
            "label": "View Details",
            "fieldtype": "Data",
            "width": 70
        },
        {
            "fieldname": "pending_order_qty",
            "label": "Order Qty (remaining)",
            "fieldtype": "Float",
            "precision": 1,
            "width": 100
        },
        {
            "fieldname": "picked_to_be_delivered_qty",
            "label": "Picked Qty (Ready to Deliver)",
            "fieldtype": "Float",
            "precision": 1,
            "width": 100
        },
        {
            "fieldname": "picked_to_be_delivered_weight",
            "label": "Picked Weight in Tonne (Ready to Deliver)",
            "fieldtype": "Float",
            "precision": 1,
            "width": 100
        },
        {
            "fieldname": "current_to_pick_qty",
            "label": "Pending to Pick",
            "fieldtype": "Float",
            "precision": 1,
            "width": 100
        },
        {
            "fieldname": "picked_after_delivery",
            "label": "% Picked After Delivery",
            "fieldtype": "Percent",
            "width": 100,
            "precision": 2
        }
    ]

    if isinstance(filters, str):
        import json
        try:
            filters = json.loads(filters)
        except:
            filters = {}

    if not filters:
        filters = {}

    # Apply date filters if provided
    values = {}

    # Apply date filters if provided
    date_condition = ""
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    if from_date and to_date:
        date_condition = "AND so.transaction_date BETWEEN %(from_date)s AND %(to_date)s"
        values["from_date"] = from_date
        values["to_date"] = to_date
    elif from_date:
        date_condition = "AND so.transaction_date >= %(from_date)s"
        values["from_date"] = from_date
    elif to_date:
        date_condition = "AND so.transaction_date <= %(to_date)s"
        values["to_date"] = to_date

    # Apply item filter
    item_condition = ""
    if filters.get("item"):
        item_condition = "AND soi.item_code = %(item)s"
        values["item"] = filters["item"]

    # Apply item group filter
    item_group_condition = ""

    if filters.get("item_group"):
        if isinstance(filters["item_group"], (list, tuple)):
            item_groups = []
            for ig in filters["item_group"]:
                item_groups.extend(get_item_group_descendants(ig))
        else:
            item_groups = get_item_group_descendants(filters["item_group"])
        item_group_condition = "AND i.item_group IN %(item_group)s"
        values["item_group"] = filters["item_group"]

    # Apply customer group filter
    customer_group_condition = ""
    if filters.get("customer_group"):
        # Support both single and multiple item groups
        if isinstance(filters["customer_group"], (list, tuple)):
            customer_group = []
            for ig in filters["customer_group"]:
                customer_group.extend(get_item_group_descendants(ig))
        else:
            customer_group = get_item_group_descendants(
                filters["customer_group"])

        # Remove duplicates
        customer_group = list(set(customer_group))

        # Prepare for SQL or frappe.db.sql usage
        customer_group_condition = "AND so.customer_group IN %(customer_group)s"
        values["customer_group"] = tuple(customer_group)

    # Apply party_type and party filter
    party_condition = ""
    if filters.get("party"):
        party_condition = "AND so.customer = %(party)s"
        values["party"] = filters["party"]

    # Apply sales head filter
    sales_head_condition = ""

    territory_condition = ""
    user = frappe.session.user
    root_territory = frappe.db.get_value(
        "User Permission", {"user": user, "allow": "Territory"}, "for_value")
    if root_territory:
        territory_condition = " AND so.territory = %(territory)s"
        values["territory"] = root_territory

    sales_head_users = ["frappe.erpnext+mayur.b@gmail.com"]

    if user in sales_head_users:
        sales_head_condition = " AND so.sales_head = %(sales_head)s"
        values["sales_head"] = user

    if filters.get("sales_head"):
        sales_head_condition = " AND so.sales_head = %(sales_head)s"
        values["sales_head"] = filters["sales_head"]

    else:
        user = frappe.session.user
        root_sales_person = frappe.db.get_value(
            "User Permission", {"user": user,
                                "allow": "Sales Person"}, "for_value"
        )

        if root_sales_person:
            descendants = get_descendants_of(
                "Sales Person", root_sales_person) or []
            descendants.append(root_sales_person)  # always include root

            if len(descendants) > 1:
                # multiple sale
                #
                # s heads
                sales_head_condition = "AND so.sales_head IN %(sales_head)s"
                values["sales_head"] = tuple(descendants)
            else:
                # only root
                sales_head_condition = "AND so.sales_head = %(sales_head)s"
                values["sales_head"] = root_sales_person

    # Regional manager

    regional_manager_condition = ""
    if filters.get("regional_manager"):
        regional_manager_condition = "AND so.regional_sales_manager = %(regional_manager)s"
        values["regional_manager"] = filters["regional_manager"]

    # Dispatch person
    dispatch_person_condition = ""
    if filters.get("dispatch_person"):
        dispatch_person_condition = "AND so.dispatch_person = %(dispatch_person)s"
        values["dispatch_person"] = filters["dispatch_person"]

    # Company
    company_condition = ""
    if filters.get("company"):
        company_condition = "AND so.company = %(company)s"
        values["company"] = filters["company"]

    # 1️⃣ Grouped by Sales Order

    frappe.flags.ignore_permissions = True
    data = frappe.db.sql(f"""
        SELECT
            so.name AS sales_order,
            so.customer_name,
            so.customer_group,
            so.transaction_date AS order_date,
            so.delivery_date,
            so.sales_head,
            so.regional_sales_manager AS sales_representative_central,
            so.dispatch_person as dispatch_person,
            ROUND(so.pending_order_qty, 1) AS pending_order_qty,
            ROUND(so.picked_to_be_delivered_qty, 1) AS picked_to_be_delivered_qty,
            ROUND((so.picked_to_be_delivered_weight / 1000), 1) AS picked_to_be_delivered_weight,
            ROUND((so.pending_order_qty - so.picked_to_be_delivered_qty), 1) AS current_to_pick_qty,
            ROUND((so.picked_to_be_delivered_qty / so.pending_order_qty) * 100, 0) AS picked_after_delivery
        FROM `tabSales Order` AS so
        INNER JOIN `tabSales Order Item` AS soi ON soi.parent = so.name
        INNER JOIN `tabItem` AS i ON soi.item_code = i.name
        WHERE so.docstatus = 1
        AND so.status NOT IN ('Completed', 'Cancelled', 'Closed', 'To bill')
        {date_condition}
        {party_condition}
        {item_condition}
        {item_group_condition}
        {customer_group_condition}
        {sales_head_condition}
        {company_condition}
        {dispatch_person_condition}
        {regional_manager_condition}
        {territory_condition}
        GROUP BY so.name
    """, values, as_dict=True)
    # Return columns and data in the format Frappe expects
    data = [
        {
            "sales_order": i.sales_order,
            "customer_name": i.customer_name,
            "customer_group": i.customer_group,
            "order_date": i.order_date,
            "delivery_date": i.delivery_date,
            "sales_head": str(i.sales_head),
            "sales_representative_central": str(i.sales_representative_central),
            "dispatch_person": str(i.dispatch_person),
            "view_details": f"""
            <button class="btn btn-xs btn-primary view-details-btn"
                    data-order="{i.sales_order}">
                View
            </button>
        """,  # static or computed value
            "pending_order_qty": i.pending_order_qty,
            "picked_to_be_delivered_qty": i.picked_to_be_delivered_qty,
            "picked_to_be_delivered_weight": i.picked_to_be_delivered_weight,
            "current_to_pick_qty": i.current_to_pick_qty,
            "picked_after_delivery": i.picked_after_delivery
        } for i in data
    ]

    return columns, data


@frappe.whitelist()
def get_custom_data(filters=None):
    """Separate method for your custom JS tables"""

    # Parse filters if they come as string (common in Frappe API calls)
    if isinstance(filters, str):
        import json
        try:
            filters = json.loads(filters)
        except:
            filters = {}

    if not filters:
        filters = {}

    # Apply date filter
    date_condition = ""

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    if from_date and to_date:
        date_condition = "AND so.transaction_date BETWEEN %(from_date)s AND %(to_date)s"
    elif from_date:
        date_condition = "AND so.transaction_date >= %(from_date)s"
    elif to_date:
        date_condition = "AND so.transaction_date <= %(to_date)s"

    # Apply item filter
    item_condition = ""
    if filters.get("item"):
        item_condition = "AND soi.item_code = %(item)s"

    # Apply item group filter
    item_group_condition = ""
    if filters.get("item_group"):
        # Support both single and multiple item groups
        if isinstance(filters["item_group"], (list, tuple)):
            item_groups = []
            for ig in filters["item_group"]:
                item_groups.extend(get_item_group_descendants(ig))
        else:
            item_groups = get_item_group_descendants(filters["item_group"])

        # Remove duplicates
        item_groups = list(set(item_groups))

        # Prepare for SQL or frappe.db.sql usage
        item_group_condition = "AND i.item_group IN %(item_group)s"
        filters["item_group"] = tuple(item_groups)

    # Apply customer group filter
    customer_group_condition = ""
    if filters.get("customer_group"):
        if isinstance(filters["customer_group"], (list, tuple)):
            filters["customer_group"] = tuple(filters["customer_group"])
        else:
            filters["customer_group"] = (filters["customer_group"],)
        customer_group_condition = "AND so.customer_group IN %(customer_group)s"
    # Apply party_type and party filter
    party_condition = ""
    if filters.get("party"):
        party_condition = "AND so.customer = %(party)s"

    sales_head_condition = ""
    if filters.get("sales_head"):
        sales_head_condition = "AND so.sales_head = %(sales_head)s"

    regional_manager_condition = ""
    if filters.get("regional_manager"):
        regional_manager_condition = "AND so.regional_sales_manager = %(regional_manager)s"

    dispatch_person_condition = ""
    if filters.get("dispatch_person"):
        dispatch_person_condition = "AND so.dispatch_person = %(dispatch_person)s"

    company_condition = ""
    if filters.get("company"):
        company_condition = "AND so.company = %(company)s"

    # 1️⃣ Grouped by Sales Order
    data1 = frappe.db.sql(f"""
        SELECT 
            so.name AS sales_order,
            so.customer_name,
            so.customer_group,
            so.transaction_date AS order_date,
            so.delivery_date,
            so.sales_head,
            so.regional_sales_manager AS sales_representative_central,
            so.dispatch_person,
            so.pending_order_qty,
            so.picked_to_be_delivered_qty,
            so.picked_to_be_delivered_weight,
            (so.pending_order_qty - so.picked_to_be_delivered_qty ) AS current_to_pick_qty,
            ((so.picked_to_be_delivered_qty / so.pending_order_qty) * 100) AS picked_after_delivery
        FROM `tabSales Order` AS so
        INNER JOIN `tabSales Order Item` AS soi ON soi.parent = so.name
        INNER JOIN `tabItem` AS i ON soi.item_code = i.name
        WHERE so.docstatus = 1
        AND so.status NOT IN ('Completed', 'Cancelled', 'Closed', 'To bill')
        {date_condition}
        {party_condition}
        {item_condition}
        {item_group_condition}
        {customer_group_condition}
        {sales_head_condition}
        {regional_manager_condition}
        {dispatch_person_condition}
        {company_condition}
        GROUP BY so.name
    """, filters, as_dict=True)

    # 2️⃣ Grouped by Item in Sales Order Items
    data2 = frappe.db.sql(f"""
        SELECT  
            so.name AS sales_order,
            so.customer,
            so.customer_name,
            so.customer_group,
            so.company,
            so.place_of_supply,
            so.transaction_date,
            soi.delivery_date,
            so.sales_head,
            so.regional_sales_manager,
            so.dispatch_person,
            i.item_group,
            soi.item_code,
            soi.item_name,
            SUM(soi.qty) AS total_qty,
            SUM(soi.amount) AS total_amount,

            -- Pending after delivery
            SUM(soi.qty - IFNULL(soi.delivered_qty, 0)) AS pending_order_qty,

            -- Picked but not delivered
            SUM(IFNULL(soi.picked_qty, 0) - IFNULL(soi.delivered_qty, 0)) AS picked_to_be_delivered_qty,

            -- Picked weight
            SUM(soi.weight_per_unit * (soi.qty - IFNULL(soi.delivered_qty, 0))) AS picked_to_be_delivered_weight,

            -- Current to pick
            SUM(soi.qty - IFNULL(soi.picked_qty, 0)) AS current_to_pick_qty

        FROM `tabSales Order Item` soi
        INNER JOIN `tabSales Order` so ON so.name = soi.parent
        LEFT JOIN `tabItem` i ON i.name = soi.item_code

        WHERE so.docstatus = 1
        AND so.status NOT IN ('Completed', 'Cancelled', 'Closed', 'To bill')
        {date_condition}
        {item_condition}
        {item_group_condition}
        {customer_group_condition}
        {party_condition}
        {sales_head_condition}
        {regional_manager_condition}
        {dispatch_person_condition}
        {company_condition}
        GROUP BY so.name, i.item_group

        ORDER BY total_qty DESC
    """, filters, as_dict=True)

    return {"data1": data1, "data2": data2}


@frappe.whitelist()
def get_company_wise_total_balance(filters=None, company_list=None):
    # Parse filters if they come as string (common in Frappe API calls)
    if isinstance(filters, str):
        import json
        try:
            filters = json.loads(filters)
        except:
            filters = {}

    if not filters:
        filters = {}
    float_precision = cint(frappe.db.get_default("float_precision")) or 3
    item_pick_map = get_picked_qty(filters, float_precision)
    iwb_map = get_item_warehouse_batch_map(filters, float_precision)
    data = []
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
                        'company': qty_dict.company,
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
                        'posting_date': qty_dict.posting_date,
                        'so_picked_qty': so_picked_qty,
                        'change_location': f"""
                            <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                                type='button' item-code='{item}' batch-no='{batch}' current-location='{qty_dict.location or ""}'
                                onClick='change_location(this.getAttribute("item-code"), this.getAttribute("batch-no"), this.getAttribute("current-location"))'>Change Location</button>"""
                    }

                    data.append(row)

    for row in data:
        if row['item_code'] and filters.get('warehouse'):
            row['new_qty'] = """
                    <button style='margin-left:5px;border:none;color: #fff; background-color: #5e64ff; padding: 3px 5px;border-radius: 5px;' 
                        type='button' company='{}' item-code='{}' item-group='{}' balance_qty='{}' warehouse='{}' buying_unit_price='{}' batch_no='{}' lot_no='{}' packing_type='{}'
                        onClick='new_qty_details(this.getAttribute("company"),this.getAttribute("item-code"),this.getAttribute("item-group"),this.getAttribute("balance_qty"),this.getAttribute("warehouse"),this.getAttribute("buying_unit_price"),this.getAttribute("batch_no"),this.getAttribute("lot_no"),this.getAttribute("packing_type"))'>Change Qty</button>""".format(row['company'], row['item_code'], row['item_group'], row['balance_qty'], row['warehouse'], frappe.db.get_value("Item Group", row['item_group'], 'production_price'), row['batch_no'], row['lot_no'], row['packing_type'])
    # frappe.msgprint(str(data))
    import pandas as pd
    df = pd.DataFrame(data)

    # Group by company and sum balance_qty
    result = (
        df.groupby("company", as_index=False)["balance_qty"].sum()
        .to_dict(orient="records")
    )
    return result, data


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
        conditions += " and pl.posting_date <= '2000-01-01'"

    if filters.get("item_group"):
        group_placeholder = ', '.join(f"'{i}'" for i in filters["item_group"])
        conditions += " and pli.item_group in (%s)" % group_placeholder

    if filters.get("item"):
        item_placeholder = ', '.join(f"'{i}'" for i in filters["item"])
        conditions += " and pli.item_code in (%s)" % item_placeholder

    if filters.get("company"):
        conditions += " and pl.company = '%s'" % filters["company"]
    return conditions


def get_item_warehouse_batch_map(filters, float_precision):
    sle = get_stock_ledger_entries(filters)
    iwb_map = {}

    from_date = getdate(filters.get("from_date")
                        ) if filters.get("from_date") else getdate("01-01-2000")
    to_date = getdate(filters.get("to_date")) if filters.get(
        "to_date") else getdate("01-01-2050")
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
        qty_dict.company = d.company
        qty_dict.item_group = d.item_group
        qty_dict.tile_quality = d.tile_quality
        qty_dict.item_design = d.item_design
        qty_dict.packing_type = d.packing_type
        qty_dict.image = d.image
        qty_dict.posting_date = d.posting_date
        qty_dict.tile_qc_status = d.tile_qc_status
        qty_dict.other_comments = d.other_comments
        qty_dict.mor = d.mor
        qty_dict.location = d.location
    return iwb_map


def get_stock_ledger_entries(filters):
    conditions = get_conditions(filters)
    if filters.get('warehouse'):
        return frappe.db.sql("""
            select 
                sle.item_code, sle.company, sle.warehouse, i.item_group, i.tile_quality, i.item_design, i.image as image, 
                batch.lot_no, batch.packing_type, COALESCE(sabb.batch_no, sle.batch_no) as batch_no, 
                MIN(sle.posting_date) as posting_date, sum(COALESCE(sabb.qty, sle.actual_qty)) as actual_qty, batch.other_comments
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
                sle.item_code, sle.company, i.item_group, i.tile_quality, i.item_design, i.image as image, 
                batch.lot_no, batch.packing_type, COALESCE(sabb.batch_no, sle.batch_no) as batch_no, 
                MIN(sle.posting_date) as posting_date, sum(COALESCE(sabb.qty, sle.actual_qty)) as actual_qty, 
                batch.tile_qc_status_item as tile_qc_status, batch.other_comments, batch.mor, batch.location
            from `tabStock Ledger Entry` as sle 
            JOIN `tabItem` as i on i.item_code = sle.item_code
            LEFT JOIN `tabSerial and Batch Entry` as sabb on sabb.parent = sle.serial_and_batch_bundle
            JOIN `tabBatch` as batch on batch.name = COALESCE(sabb.batch_no, sle.batch_no)
            where sle.is_cancelled = 0 and sle.docstatus < 2 and ifnull(COALESCE(sabb.batch_no, sle.batch_no), '') != '' %s
            group by COALESCE(sabb.batch_no, sle.batch_no), sle.item_code
            having sum(actual_qty) != 0
            order by i.item_group, sle.item_code""" %
                             conditions, as_dict=1)


def get_conditions(filters):
    conditions = ""

    # today = date.today().strftime("%Y-%m-%d")

    # conditions += " AND sle.posting_date BETWEEN '{0}' AND '{0}'".format(today)

    if filters.get("item_group"):
        group_placeholder = ', '.join(f"'{i}'" for i in filters["item_group"])
        conditions += " and i.item_group in (%s)" % group_placeholder

    if filters.get("item"):
        item_placeholder = ', '.join(f"'{i}'" for i in filters["item"])
        conditions += " and i.item_code in (%s)" % item_placeholder

    if filters.get("company"):
        conditions += " and sle.company = '%s'" % filters["company"]
    return conditions


@frappe.whitelist()
def get_sales_order_details(so_ref):
    rows = frappe.db.sql("""
        SELECT
            so.name,
            so.company,
            so.customer_name,
            so.customer_group,
            so.transaction_date AS order_date,
            so.delivery_date,
            so.sales_head,
            so.regional_sales_manager AS sales_representative_central,
            so.dispatch_person,
            i.item_group,
            soi.item_code,
            soi.item_name,
            SUM(soi.qty) AS total_qty,
            SUM(soi.amount) AS total_amount,

            -- Pending after delivery
            SUM(soi.qty - IFNULL(soi.delivered_qty, 0)) AS pending_order_qty,

            -- Picked but not delivered
            SUM(IFNULL(soi.picked_qty, 0) - IFNULL(soi.delivered_qty, 0)) AS picked_to_be_delivered_qty,

            -- Picked weight
            (SUM(soi.weight_per_unit * (IFNULL(soi.picked_qty, 0) - IFNULL(soi.delivered_qty, 0))) / 1000) AS picked_to_be_delivered_weight,

            -- Current to pick
            SUM(soi.qty - IFNULL(soi.picked_qty, 0)) AS current_to_pick_qty
                         
        FROM `tabSales Order Item` soi
        INNER JOIN `tabSales Order` so ON so.name = soi.parent
        LEFT JOIN `tabItem` i ON i.name = soi.item_code
        WHERE so.so_ref = %s
        GROUP BY so.name, i.item_group
        ORDER BY so.transaction_date DESC   
    """, (so_ref,), as_dict=True)

    sales_orders = {}
    for row in rows:
        name = row["name"]
        if name not in sales_orders:
            sales_orders[name] = {
                "name": name,
                "company": row["company"],
                "customer_name": row["customer_name"],
                "customer_group": row["customer_group"],
                "order_date": row["order_date"],
                "delivery_date": row["delivery_date"],
                "sales_head": row["sales_head"],
                "sales_representative_central": row["sales_representative_central"],
                "dispatch_person": row["dispatch_person"],
                "items": []
            }
        sales_orders[name]["items"].append({
            "item_group": row["item_group"],
            "total_qty": row["total_qty"],
            "total_amount": row["total_amount"],
            "pending_order_qty": row["pending_order_qty"],
            "picked_to_be_delivered_qty": row["picked_to_be_delivered_qty"],
            "picked_to_be_delivered_weight": row["picked_to_be_delivered_weight"],
            "current_to_pick_qty": row["current_to_pick_qty"]
        })

    return list(sales_orders.values())


@frappe.whitelist()
def get_sales_order_item_details(so_ref):
    rows = frappe.db.sql("""
        SELECT
            so.name,
            so.company,
            so.customer_name,
            so.customer_group,
            so.transaction_date AS order_date,
            so.delivery_date,
            so.sales_head,
            so.regional_sales_manager AS sales_representative_central,
            so.dispatch_person,
            i.item_group,
            soi.item_code,
            soi.item_name,
            SUM(soi.qty) AS total_qty,
            SUM(soi.amount) AS total_amount,

            -- Pending after delivery
            SUM(soi.qty - IFNULL(soi.delivered_qty, 0)) AS pending_order_qty,

            -- Picked but not delivered
            SUM(IFNULL(soi.picked_qty, 0) - IFNULL(soi.delivered_qty, 0)) AS picked_to_be_delivered_qty,

            -- Picked weight
            (SUM(soi.weight_per_unit * (IFNULL(soi.picked_qty, 0) - IFNULL(soi.delivered_qty, 0))) / 1000) AS picked_to_be_delivered_weight,

            -- Current to pick
            SUM(soi.qty - IFNULL(soi.picked_qty, 0)) AS current_to_pick_qty
                         
        FROM `tabSales Order Item` soi
        INNER JOIN `tabSales Order` so ON so.name = soi.parent
        LEFT JOIN `tabItem` i ON i.name = soi.item_code
        WHERE so.so_ref = %s
        GROUP BY so.name, i.item_code
        ORDER BY so.transaction_date DESC   
    """, (so_ref,), as_dict=True)

    sales_orders = {}
    for row in rows:
        name = row["name"]
        if name not in sales_orders:
            sales_orders[name] = {
                "name": name,
                "company": row["company"],
                "customer_name": row["customer_name"],
                "customer_group": row["customer_group"],
                "order_date": row["order_date"],
                "delivery_date": row["delivery_date"],
                "sales_head": row["sales_head"],
                "sales_representative_central": row["sales_representative_central"],
                "dispatch_person": row["dispatch_person"],
                "items": []
            }
        sales_orders[name]["items"].append({
            "item_group": row["item_code"],
            "total_qty": row["total_qty"],
            "total_amount": row["total_amount"],
            "pending_order_qty": row["pending_order_qty"],
            "picked_to_be_delivered_qty": row["picked_to_be_delivered_qty"],
            "picked_to_be_delivered_weight": row["picked_to_be_delivered_weight"],
            "current_to_pick_qty": row["current_to_pick_qty"]
        })

    return list(sales_orders.values())


@frappe.whitelist()
def get_sales_persons(doctype, txt, searchfield, start, page_len, filters):
    user = frappe.session.user
    root_sales_person = frappe.db.get_value(
        "User Permission", {"user": user, "allow": "Sales Person"}, "for_value")

    if not root_sales_person:
        # show all sales persons if no root is set
        sales_persons = frappe.get_all(
            "Sales Person",
            filters={searchfield: ["like", f"%{txt}%"], "name": [
                "like", "%Head%"]} if txt else {"name": ["like", "%Head%"]},
            pluck="name"
        )
        return [(sp,) for sp in sales_persons]

    # get all descendants
    descendants = get_descendants(root_sales_person)

    # filter by search text
    return [(d,) for d in descendants if txt.lower() in d.lower()]


def get_descendants(sales_person):
    """Recursively fetch all child sales persons"""
    names = [sales_person]

    children = frappe.get_all(
        "Sales Person",
        filters={
            "parent_sales_person": sales_person,
            "name": ["like", "%Head%"]
        },
        pluck="name"
    )

    for child in children:
        names.extend(get_descendants(child))

    return names


def get_item_group_descendants(item_group):
    """Recursively fetch all child item groups, including the given one."""
    names = [item_group]

    children = frappe.get_all(
        "Item Group",
        filters={"parent_item_group": item_group},
        pluck="name"
    )

    for child in children:
        names.extend(get_item_group_descendants(child))

    return names
