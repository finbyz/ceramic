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
            workstation_doc = frappe.get_doc(
                "Workstation", workstation)

            kinal_cycle_speed = workstation_doc.kinal_cycle_speed or 0
            default_item_group_capacity = (
                workstation_doc.default_item_group_capacity or 1
            )

            # Capacity margin handling
            capacity_margin = workstation_doc.capacity_margin or 0
            margin_factor = (
                1 + (capacity_margin / 100)
                if capacity_margin > 0
                else 1
            )

            # Final calculation (safe from division by zero)
            plan.time_per_unit = (
                1440
                * (kinal_cycle_speed / max(default_item_group_capacity, 1))
                * margin_factor
            )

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
