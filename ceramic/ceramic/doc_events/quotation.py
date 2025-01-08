import frappe

@frappe.whitelist()
def get_items_from_item_group(parent_item_group):
    return frappe.get_list("Item Group",filters={'is_quotation_item':1, "parent_item_group": parent_item_group},fields=['name','quotation_index','tile_size','tile_thickness','net_weight_per_box','tile_per_box','uom'],order_by='quotation_index asc',ignore_permissions=True)

def validate(self,method):
    if self._action != "update":
        for row in self.items:
            if row.discount and row.custom_rate:
                row.rate = (row.custom_rate)-(row.discount*row.custom_rate/100)
            if not row.discount and row.custom_rate:
                row.rate = row.custom_rate