import frappe
def execute():

    sales_invoice_items = frappe.db.sql("""
        SELECT 
            si.name as invoice_name,
            sii.name as item_name,
            sii.item_group,
            sii.qty
        FROM 
            `tabSales Invoice` si
            JOIN `tabSales Invoice Item` sii ON si.name = sii.parent
    """, as_dict=1)
    

    invoice_items = {}
    for item in sales_invoice_items:
        if item.invoice_name not in invoice_items:
            invoice_items[item.invoice_name] = []
        invoice_items[item.invoice_name].append(item)
    

    unique_item_groups = list(set(item.item_group for item in sales_invoice_items))
    

    item_groups = { 
        ig.name: ig.area_per_box_in_sqm
        for ig in frappe.get_all(
            "Item Group",
            fields=['name', 'area_per_box_in_sqm'],
            filters=[['name', 'in', unique_item_groups]]  # Fixed filter syntax
        )
    }
    

    for invoice_name, items in invoice_items.items():
        total_area = 0.0
        
        for item in items:
            area_per_box = item_groups.get(item.item_group, 0.0)
            item_area = item.qty * area_per_box
            total_area += item_area
            
            frappe.db.set_value(
                "Sales Invoice Item",
                item.item_name,
                "area_in_sqm",
                item_area,
                update_modified=False
            )
            
        frappe.db.set_value(
            "Sales Invoice",
            invoice_name,
            "total_area_in_sqm",
            total_area,
            update_modified=False
        )
        
    frappe.db.commit()