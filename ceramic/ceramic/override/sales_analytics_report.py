import frappe

def get_groups(self):
    if self.filters.tree_type == "Territory":
        parent = "parent_territory"
    if self.filters.tree_type == "Customer Group":
        parent = "parent_customer_group"
    if self.filters.tree_type == "Item Group":
        parent = "parent_item_group"
    if self.filters.tree_type == "Supplier Group":
        parent = "parent_supplier_group"

    self.depth_map = frappe._dict()

    self.group_entries = frappe.db.sql(
        """select name, lft, rgt , {parent} as parent
        from `tab{tree}` order by lft""".format(
            tree=self.filters.tree_type, parent=parent
        ),
        as_dict=1,
    )

    for d in self.group_entries:
        if d.parent:
            self.depth_map.setdefault(d.name, self.depth_map.get(d.parent,0) + 1)
        else:
            self.depth_map.setdefault(d.name, 0)