# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from pypika.terms import ExistsCriterion


class ManufacturingPlanning(Document):

    @frappe.whitelist()
    def get_open_sales_orders(self):
        """Pull sales orders  which are pending to deliver based on criteria selected"""
        open_so = get_sales_orders(self)

        if open_so:
            self.add_so_in_table(open_so)
        else:
            frappe.msgprint("Sales orders are not available for production")

    @frappe.whitelist()
    def get_unplanned_sales_orders(item_code):
        sales_order = frappe.db.sql("""
		SELECT so.name, so.transaction_date, so.customer, so.base_grand_total, soi.qty
		FROM `tabSales Order` so
		JOIN `tabSales Order Item` soi ON soi.parent = so.name
		WHERE so.docstatus = 1
			AND so.status NOT IN ('Stopped', 'Closed')
			AND soi.item_code = %s
			AND soi.qty > soi.custom_planned_qty		
		GROUP BY so.name""", item_code, as_dict=1)
        return sales_order


def get_sales_orders(self):
    bom = frappe.qb.DocType("BOM")
    pi = frappe.qb.DocType("Packed Item")
    so = frappe.qb.DocType("Sales Order")
    so_item = frappe.qb.DocType("Sales Order Item")

    open_so_subquery1 = frappe.qb.from_(bom).select(
        bom.name).where(bom.is_active == 1)

    open_so_subquery2 = (
        frappe.qb.from_(pi)
        .select(pi.name)
        .where(
            (pi.parent == so.name)
            & (pi.parent_item == so_item.item_code)
            & (
                ExistsCriterion(
                    frappe.qb.from_(bom).select(bom.name).where(
                        (bom.item == pi.item_code) & (bom.is_active == 1))
                )
            )
        )
    )

    open_so_query = (
        frappe.qb.from_(so)
        .from_(so_item)
        .select(so.name, so.transaction_date, so.customer, so.base_grand_total)
        .distinct()
        .where(
            (so_item.parent == so.name)
            & (so.docstatus == 1)
            & (so.status.notin(["Stopped", "Closed"]))
            & (so.company == self.company)
            & (so_item.qty > so_item.production_plan_qty)
        )
    )

    date_field_mapper = {
        # "from_date": self.from_date >= so.transaction_date,
        # "to_date": self.to_date <= so.transaction_date,
        # "from_delivery_date": self.from_delivery_date >= so_item.delivery_date,
        # "to_delivery_date": self.to_delivery_date <= so_item.delivery_date,
    }

    for field, value in date_field_mapper.items():
        if self.get(field):
            open_so_query = open_so_query.where(value)

    for field in ("customer", "project", "sales_order_status"):
        if self.get(field):
            so_field = "status" if field == "sales_order_status" else field
            open_so_query = open_so_query.where(
                so[so_field] == self.get(field))

    if self.item_code and frappe.db.exists("Item", self.item_code):
        open_so_query = open_so_query.where(
            so_item.item_code == self.item_code)
        open_so_subquery1 = open_so_subquery1.where(
            get_bom_item_condition(self) or bom.item == so_item.item_code
        )

    # open_so_query = open_so_query.where(
    #     ExistsCriterion(open_so_subquery2)
    # )

    open_so = open_so_query.run(as_dict=True)
    frappe.msgprint(
        ("Total {0} sales orders found").format(len(open_so)))
    return open_so


def add_so_in_table(self, open_so):
    """Add sales orders in the table"""
    self.set("sales_orders", [])

    for data in open_so:
        self.append(
            "sales_orders",
            {
                "sales_order": data.name,
                "sales_order_date": data.transaction_date,
                "customer": data.customer,
                "grand_total": data.base_grand_total,
            },
        )


def get_bom_item_condition(self):
    """Check if Item or if its Template has a BOM."""
    bom_item_condition = None
    has_bom = frappe.db.exists(
        {"doctype": "BOM", "item": self.item_code, "docstatus": 1})

    if not has_bom:
        bom = frappe.qb.DocType("BOM")
        template_item = frappe.db.get_value(
            "Item", self.item_code, ["variant_of"])
        bom_item_condition = bom.item == template_item or None

    return bom_item_condition


@frappe.whitelist()
def get_unplanned_sales_orders(item_code):

    sales_order = frappe.db.sql("""
		SELECT so.name, so.transaction_date, so.customer, so.base_grand_total, soi.qty
		FROM `tabSales Order` so
		JOIN `tabSales Order Item` soi ON soi.parent = so.name
		WHERE so.docstatus = 1
			AND so.status NOT IN ('Stopped', 'Closed')
			AND soi.item_code = %s
			AND soi.qty > soi.custom_planned_qty		
		GROUP BY so.name""", item_code, as_dict=1)
    return sales_order
