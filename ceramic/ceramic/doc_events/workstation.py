import frappe
from ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d import update_estimated_date_time_full_workstation


@frappe.whitelist()
def update_manufacturing_plans(workstation, item_group_capacity):
    """
    Update time_per_unit for all active Manufacturing Plans
    based on latest Item Group Capacity from Workstation.
    """

    # Convert JSON string to list (important when called from JS)
    if isinstance(item_group_capacity, str):
        item_group_capacity = frappe.parse_json(item_group_capacity)

    # Fetch all non-completed plans for the workstation
    all_plans = frappe.db.get_all(
        "Manufacturing Plan",
        filters={
            "workstation": workstation,
            "status": ["!=", "Completed"],
        },
        pluck="name"
    )

    if not all_plans:
        return {
            "updated": 0,
            "message": "No active Manufacturing Plans found."
        }

    # Build item_group → time_per_unit map
    item_capacity_map = {
        row.get("item_group"): row.get("time_per_unit")
        for row in item_group_capacity
        if row.get("item_group")
    }

    updated_count = 0

    for plan_name in all_plans:
        plan = frappe.get_doc("Manufacturing Plan", plan_name)

        new_time_per_unit = item_capacity_map.get(plan.item_group)
        if not new_time_per_unit:
            default_item_group_capacity = frappe.db.get_value(
                "Workstation", workstation, "default_item_group_capacity")
            if plan.time_per_unit != default_item_group_capacity:
                plan.time_per_unit = default_item_group_capacity

                # # Optional: recalculate estimated times if method exists
                # if hasattr(plan, "check_esitmated_datetimes"):
                #     plan.check_esitmated_datetimes()

                plan.save(ignore_permissions=True)
                updated_count += 1

        else:
            if plan.time_per_unit != new_time_per_unit:
                plan.time_per_unit = new_time_per_unit

                # # Optional: recalculate estimated times if method exists
                # if hasattr(plan, "check_esitmated_datetimes"):
                #     plan.check_esitmated_datetimes()

                plan.save(ignore_permissions=True)
                updated_count += 1

    update_estimated_date_time_full_workstation(workstation)

    return {
        "updated": updated_count,
        "total_plans": len(all_plans),
        "message": "Manufacturing Plans updated successfully."
    }
