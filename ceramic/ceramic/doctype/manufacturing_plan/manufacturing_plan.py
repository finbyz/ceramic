# Copyright (c) 2025, Finbyz and contributors
# For license information, please see license.txt

from frappe.utils import flt
import frappe
from frappe.model.document import Document
from datetime import timedelta
from frappe import _
from datetime import datetime, timedelta
from frappe.utils import now_datetime, add_to_date, today
import json
from ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d import update_estimated_date_time_full_workstation, fix_workstation_time_and_sequence


class ManufacturingPlan(Document):
    def validate(self):
        # self.check_actual_date_time()
        self.set_plan_sequence()
        self.check_time_per_unit()
        self.check_esitmated_datetimes()
        self.update_manufacturing_plan()
        self.check_plan_status()
        self.set_pcs_per_box()
        frappe.enqueue(
            method="ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d.fix_workstation_time_and_sequence",
            queue="short",
            timeout=300,
            is_async=True,
            enqueue_after_commit=True,
            workstation=self.workstation
        )

    def before_save(self):
        # Check if the 'sequence' field has changed
        if self.has_value_changed("sequence") and not self.is_new() and self.sequence:
            self.update_sequence_on_change()

    def before_delete(self):
        frappe.throw("before_delete")
        try:
            frappe.log_error(
                f"ManufacturingPlan.before_delete called for {self.name}", "MP Debug")
            remove_sales_order_planned_qty(self.sales_order)
            # rearrange_manufacturing_plan(self.sequence, self.workstation)
        except Exception:
            frappe.log_error(frappe.get_traceback(),
                             "ManufacturingPlan.before_delete error")

    # Called when document is trashed (UI Delete/Trash)
    def on_trash(self):
        try:
            frappe.log_error(
                f"ManufacturingPlan.on_trash called for {self.name}", "MP Debug")
            rearrange_manufacturing_plan(self.sequence, self.workstation)
            remove_sales_order_planned_qty(self.sales_order)
        except Exception:
            frappe.log_error(frappe.get_traceback(),
                             "ManufacturingPlan.on_trash error")

    # Keep on_delete for completeness (may not be called in some flows)
    def on_delete(self):
        frappe.throw("on_delete")
        try:
            frappe.log_error(
                f"ManufacturingPlan.on_delete called for {self.name}", "MP Debug")
            remove_sales_order_planned_qty(self.sales_order)
        except Exception:
            frappe.log_error(frappe.get_traceback(),
                             "ManufacturingPlan.on_delete error")

    def update_manufacturing_plan(self):
        """
        For every NEW row in self.sales_order, add its planned_qty (or to_plan_qty)
        to the corresponding Sales Order Item.manufacturing_plan_qty.
        Aggregates updates per sales_order_item_ref to minimize DB calls.
        """
        # aggregate additions per Sales Order Item reference (name)
        additions = {}

        for row in self.sales_order:
            # In v14, get_doc_before_save() returns None for new child rows
            if not row.get_doc_before_save():
                ref = row.get("sales_order_item_ref")
                if not ref:
                    # skip rows without a reference
                    continue

                # prefer field planned_qty, fallback to to_plan_qty (adjust if your field name differs)
                qty = flt(row.get("planned_qty")
                          or row.get("to_plan_qty") or 0.0)

                if qty == 0.0:
                    continue

                additions[ref] = additions.get(ref, 0.0) + qty

        # apply aggregated updates
        for so_item_name, add_qty in additions.items():
            # read current value (could be None)
            current = flt(frappe.db.get_value("Sales Order Item",
                                              so_item_name, "manufacturing_planned_qty") or 0.0)
            new_value = current + add_qty

            # write back. set update_modified=False if you don't want to change parent doc's modified timestamp
            frappe.db.set_value(
                "Sales Order Item",
                so_item_name,
                "manufacturing_planned_qty",
                new_value,
                update_modified=False
            )

    def set_plan_sequence(self):
        if not self.sequence:

            # Run SQL query to get the document name and sequence with the highest value
            if self.is_new():
                result = frappe.db.sql("""
                    SELECT name, sequence, estimated_start_date_time, estimated_end_date_time
                    FROM `tabManufacturing Plan`
                    WHERE workstation = %s
                    AND status NOT IN ('Packing Completed', 'Kiln Out')
                    ORDER BY sequence DESC
                    LIMIT 1
                """, (self.workstation,), as_dict=True)

                if result:
                    highest_plan = result[0]
                    self.sequence = highest_plan.sequence + 1

                    if self.total_job_duration and highest_plan.estimated_end_date_time:
                        # Start after the last plan’s end time
                        self.estimated_start_date_time = highest_plan.estimated_end_date_time

                        # Convert total_job_duration (in seconds) to timedelta
                        duration = timedelta(seconds=self.total_job_duration)
                        self.estimated_end_date_time = highest_plan.estimated_end_date_time + duration

                    else:
                        # Fallback: start from current time
                        self.estimated_start_date_time = frappe.utils.now_datetime()
                        if self.total_job_duration:
                            duration = timedelta(
                                seconds=self.total_job_duration)
                            self.estimated_end_date_time = self.estimated_start_date_time + duration
                        else:
                            self.estimated_end_date_time = None

                    if self.estimated_end_date_time:
                        self.planned_date = self.estimated_end_date_time.date()
                    else:
                        self.planned_date = None

                    return

                else:
                    # No previous plan found
                    self.sequence = 1
                    self.estimated_start_date_time = frappe.utils.now_datetime()
                    if self.total_job_duration:
                        duration = timedelta(seconds=self.total_job_duration)
                        self.estimated_end_date_time = self.estimated_start_date_time + duration
                    else:
                        self.estimated_end_date_time = None

                    return

            fix_workstation_time_and_sequence(self.workstation)

    def set_pcs_per_box(self):
        try:
            # 1. Fetch the value
            pcs_per_box = frappe.db.get_value(
                "Item Group", self.item_group, "tile_per_box")

            # Log if the Item Group or value is missing
            if not self.item_group:
                frappe.log_error(
                    f"Item Group is missing for {self.name}", "set_pcs_per_box Error")
                return

            if pcs_per_box:
                rows = self.get("sales_order")

                if not rows:
                    frappe.log_error(
                        f"No rows found in sales_order child table for {self.name}", "set_pcs_per_box Warning")

                for order in rows:
                    # Checks for None, 0, or False
                    if not order.pcs_per_box:
                        order.pcs_per_box = pcs_per_box
            else:
                frappe.log_error(
                    f"No tile_per_box found for Item Group: {self.item_group}", "set_pcs_per_box Missing Value")

        except Exception as e:
            # This captures the full traceback and saves it to the Error Log DocType
            frappe.log_error(
                title="set_pcs_per_box Execution Failed", message=frappe.get_traceback())

    def check_time_per_unit(self):
        if not self.time_per_unit and self.workstation:
            workstation = frappe.get_doc("Workstation", self.workstation)
            for item in workstation.item_group_capacity:
                if item.item_group == self.item_group:
                    self.time_per_unit = item.time_per_unit
                    break
            if self.time_per_unit is None:
                kinal_cycle_speed = workstation.kinal_cycle_speed or 0
                default_item_group_capacity = (
                    workstation.default_item_group_capacity or 1
                )

                # Capacity margin handling
                capacity_margin = workstation.capacity_margin or 0
                margin_factor = (
                    1 + (capacity_margin / 100)
                    if capacity_margin > 0
                    else 1
                )

                # Final calculation (safe from division by zero)
                self.time_per_unit = (
                    1440
                    * (kinal_cycle_speed / max(default_item_group_capacity, 1))
                    * margin_factor
                )

    def check_plan_status(self):
        if self.digital_box_status == "Running":
            self.status = "Running (digital)"
        elif self.digital_box_status == "Completed":
            self.status = "Kiln Out"
        elif self.digital_box_status == "On Hold":
            self.status = "On Hold"
        if self.packing_box_status == "Completed":
            self.status = "Packing Completed"
        else:
            pass

        if self.status in ["Kiln Out", "Packing Completed"]:
            self.sequence = 0
            self.estimated_end_date_time = now_datetime()
            self.estimated_start_date_time = add_to_date(
                now_datetime(),
                seconds=-int(self.total_job_duration or 0)
            )
            self.planned_date = today()
            fix_workstation_time_and_sequence(self.workstation)
        if self.status == "Running (digital)":
            self.estimated_start_date_time = now_datetime()
            fix_workstation_time_and_sequence(self.workstation)

    def check_esitmated_datetimes(self):
        # calculate total duration
        if self.total_planned_qty and self.time_per_unit:
            self.total_job_duration = flt(
                self.total_planned_qty) * flt(self.time_per_unit)

        if self.estimated_start_date_time and self.total_job_duration:

            start = self.estimated_start_date_time

            # If Frappe gave string -> convert
            if isinstance(start, str):
                start = datetime.fromisoformat(start)

            duration = timedelta(seconds=self.total_job_duration)

            # self.estimated_start_date_time = start
            self.estimated_end_date_time = start + duration
            self.planned_date = start.date()

    def update_sequence_on_change(self):
        old_value = self.get_doc_before_save().sequence
        new_value = self.sequence

        # --- Validation checks ---
        # if new_value is None:
        #     frappe.throw(_("Sequence value cannot be empty."))

        # if new_value == 0:
        #     frappe.throw(_("Sequence value cannot be zero."))

        # if new_value < 0:
        #     frappe.throw(_("Sequence value must be positive."))

        # Get current highest sequence
        max_sequence = frappe.db.get_value(
            "Manufacturing Plan", {}, "MAX(sequence)"
        )

        if max_sequence and new_value > max_sequence:
            frappe.throw(_(
                f"Sequence value cannot be greater than the current highest ({max_sequence})."
            ))

        if old_value and new_value:
            if old_value < new_value:
                # Decrease sequence for records between old and new values
                frappe.db.sql("""
                    UPDATE `tabManufacturing Plan`
                    SET sequence = sequence - 1
                    WHERE sequence > %s AND sequence <= %s
                    AND name != %s
                    AND workstation = %s
                    AND status NOT IN ('Packing Completed', 'Kiln Out')
                """, (old_value, new_value, self.name, self.workstation))

            elif old_value > new_value:
                # Increase sequence for records between new and old values
                frappe.db.sql("""
                    UPDATE `tabManufacturing Plan`
                    SET sequence = sequence + 1
                    WHERE sequence >= %s AND sequence < %s
                    AND name != %s
                    AND workstation = %s
                    AND status NOT IN ('Packing Completed', 'Kiln Out')
                """, (new_value, old_value, self.name, self.workstation))

            # Commit changes to reflect in DB immediately
            frappe.db.commit()

    def check_actual_date_time(self):
        now = now_datetime()

        # 2️⃣ Set actual start time once when moving out of Planned
        if self.status == "Running (digital)":
            self.actual_start_date_time = now

        # 3️⃣ Set actual end time only once when Completed
        elif self.status == "Kiln Out":
            if not self.actual_end_date_time:
                self.actual_end_date_time = now

            # Change starts here
            if not self.actual_start_date_time:
                # Option A: Set start time to Now as well (Start/End same time)
                self.actual_start_date_time = now

                # Option B: Or simply do nothing, leaving start time empty
                # pass
            # Change ends here

            rearrange_after_completer(self)

        # 1️⃣ If status is Planned → reset everything
        elif self.status == "Planned":
            self.actual_start_date_time = None
            self.actual_end_date_time = None

        else:
            pass


def rearrange_manufacturing_plan(sequence, workstation):
    if not sequence:
        return
    sequence = int(sequence)

    frappe.db.sql("""
        UPDATE `tabManufacturing Plan`
        SET sequence = sequence - 1
        WHERE sequence > %s
        AND workstation = %s
        AND status NOT IN ('Packing Completed', 'Kiln Out')
    """, (sequence, workstation))
    update_estimated_date_time_full_workstation(workstation)


@frappe.whitelist()
def get_sales_orders_pending_to_plan(item_code, company):
    data = frappe.db.sql("""
        SELECT
            soi.parent AS sales_order,
            so.title AS sales_order_title,
            so.transaction_date,
            so.delivery_date,
            soi.packing_type,
            (soi.qty - soi.delivered_qty) AS pending_to_deliver_qty,
            soi.name AS sales_order_item,
            soi.item_code,
            soi.qty AS ordered_qty,
            soi.manufacturing_planned_qty,
            ((soi.qty - soi.picked_qty) - IFNULL(soi.manufacturing_planned_qty, 0)) AS pending_to_plan_qty
        FROM `tabSales Order Item` soi
        INNER JOIN `tabSales Order` so
            ON so.name = soi.parent
        WHERE
            soi.item_code = %s
            AND so.company = %s
            AND soi.docstatus = 1
            AND so.status != 'Closed'
            AND IFNULL(soi.manufacturing_planned_qty, 0) < (soi.qty - soi.picked_qty)
        ORDER BY soi.creation DESC
    """, (item_code, company), as_dict=True)

    return data


@frappe.whitelist()
def remove_sales_order_planned_qty(rows):
    rows = frappe.parse_json(rows)

    for row in rows:
        sales_order_item_ref = row.get("sales_order_item_ref")
        to_plan_qty = row.get("to_plan_qty", 0)

        if sales_order_item_ref:
            doc = frappe.get_doc("Sales Order Item", sales_order_item_ref)
            update_qty = (doc.manufacturing_planned_qty or 0) - to_plan_qty

            if update_qty > 0:
                frappe.db.set_value(
                    "Sales Order Item",
                    sales_order_item_ref,
                    "manufacturing_planned_qty",
                    update_qty,
                )
            else:
                # else set to zero (optional) or skip
                frappe.db.set_value(
                    "Sales Order Item",
                    sales_order_item_ref,
                    "manufacturing_planned_qty",
                    0,
                )

    return rows


# manufacturing_plan_scheduling.py
# Place this in your app's Python module


def rearrange_after_completer(self):
    rearrange_manufacturing_plan(self.sequence, self.workstation)
    self.sequence = 0


@frappe.whitelist()
def resequence_after_drop(plan_name, new_date, above_plan_name=None):
    """
    Resequence all manufacturing plans after a card is dropped.
    This handles all sequence updates, datetime recalculations, and planned_date updates.

    Args:
        plan_name: The plan that was dropped
        new_date: The new planned_date (YYYY-MM-DD format)
        above_plan_name: The plan directly above (None if dropped at top)
    """
    try:
        # Get the dropped plan details
        dropped_plan = frappe.get_doc("Manufacturing Plan", plan_name)
        workstation = dropped_plan.workstation
        old_date = dropped_plan.planned_date

        # Parse new_date to datetime object
        if new_date and new_date != "No Date":
            new_date_obj = datetime.strptime(new_date, "%Y-%m-%d").date()
        else:
            frappe.throw(_("Invalid date provided"))

        # Step 1: Determine the new sequence and start time
        if above_plan_name:
            # Get the plan above
            above_plan = frappe.get_doc("Manufacturing Plan", above_plan_name)
            new_sequence = above_plan.sequence + 1
            new_start_datetime = above_plan.estimated_end_date_time
        else:
            # No plan above - check for previous plans on earlier dates
            prev_plan = frappe.db.sql("""
                SELECT name, sequence, estimated_end_date_time
                FROM `tabManufacturing Plan`
                WHERE workstation = %(workstation)s
                AND planned_date < %(new_date)s
                AND status NOT IN ('Packing Completed', 'Kiln Out')
                ORDER BY sequence DESC
                LIMIT 1
            """, {
                'workstation': workstation,
                'new_date': new_date
            }, as_dict=True)

            if prev_plan:
                new_sequence = prev_plan[0].sequence + 1
                new_start_datetime = prev_plan[0].estimated_end_date_time
            else:
                # First plan for this workstation
                new_sequence = 1
                new_start_datetime = datetime.combine(
                    new_date_obj, datetime.min.time())

        # Step 2: Calculate new end time for dropped plan
        job_duration = dropped_plan.total_job_duration or 0
        new_end_datetime = new_start_datetime + timedelta(seconds=job_duration)

        # Extract planned_date from new_end_datetime if it crosses midnight
        final_planned_date = new_end_datetime.date(
        ) if new_end_datetime.date() > new_date_obj else new_date_obj

        # Step 3: Get all plans that need resequencing
        # This includes:
        # a) Plans in the old position (after where the card was picked from)
        # b) Plans in the new position (after where the card is dropped)

        # Get the old sequence
        old_sequence = dropped_plan.sequence

        # Update the dropped plan first
        frappe.db.sql("""
            UPDATE `tabManufacturing Plan`
            SET sequence = %(new_sequence)s,
                estimated_start_date_time = %(new_start)s,
                estimated_end_date_time = %(new_end)s,
                planned_date = %(planned_date)s,
                modified = NOW(),
                modified_by = %(user)s
            WHERE name = %(plan_name)s
            AND status NOT IN ('Packing Completed', 'Kiln Out')
        """, {
            'new_sequence': new_sequence,
            'new_start': new_start_datetime,
            'new_end': new_end_datetime,
            'planned_date': final_planned_date,
            'plan_name': plan_name,
            'user': frappe.session.user
        })

        # Step 4: Resequence all affected plans
        # We need to recalculate everything after the insertion point

        # Get all plans after the new sequence for this workstation
        plans_to_update = frappe.db.sql("""
            SELECT name, sequence, total_job_duration, planned_date
            FROM `tabManufacturing Plan`
            WHERE workstation = %(workstation)s
            AND sequence >= %(new_sequence)s
            AND name != %(plan_name)s
            AND status NOT IN ('Packing Completed', 'Kiln Out')
            ORDER BY sequence ASC
        """, {
            'workstation': workstation,
            'new_sequence': new_sequence,
            'plan_name': plan_name
        }, as_dict=True)

        # Also get plans from the old position if different
        if old_date != new_date or old_sequence != new_sequence:
            old_position_plans = frappe.db.sql("""
                SELECT name, sequence, total_job_duration, planned_date
                FROM `tabManufacturing Plan`
                WHERE workstation = %(workstation)s
                AND sequence > %(old_sequence)s
                AND name != %(plan_name)s
                AND status NOT IN ('Packing Completed', 'Kiln Out')
                ORDER BY sequence ASC
            """, {
                'workstation': workstation,
                'old_sequence': old_sequence
            }, as_dict=True)

            # Merge and deduplicate
            all_plans_dict = {p.name: p for p in plans_to_update}
            for plan in old_position_plans:
                if plan.name not in all_plans_dict:
                    all_plans_dict[plan.name] = plan

            plans_to_update = sorted(
                all_plans_dict.values(), key=lambda x: x.sequence)

        # Step 5: Cascade update all affected plans
        current_seq = new_sequence
        current_end = new_end_datetime

        for plan in plans_to_update:
            current_seq += 1
            current_start = current_end

            # Calculate new end time
            plan_duration = plan.total_job_duration or 0
            current_end = current_start + timedelta(seconds=plan_duration)

            # Determine planned_date based on end_datetime
            plan_planned_date = current_end.date()

            # Update this plan
            frappe.db.sql("""
                UPDATE `tabManufacturing Plan`
                SET sequence = %(sequence)s,
                    estimated_start_date_time = %(start_dt)s,
                    estimated_end_date_time = %(end_dt)s,
                    planned_date = %(planned_date)s,
                    modified = NOW(),
                    modified_by = %(user)s
                WHERE name = %(name)s
                AND status NOT IN ('Packing Completed', 'Kiln Out')
            """, {
                'sequence': current_seq,
                'start_dt': current_start,
                'end_dt': current_end,
                'planned_date': plan_planned_date,
                'name': plan.name,
                'user': frappe.session.user
            })

        # Commit the transaction
        frappe.db.commit()

        return {
            'success': True,
            'message': _('Successfully resequenced {0} plans').format(len(plans_to_update) + 1),
            'dropped_plan': {
                'name': plan_name,
                'sequence': new_sequence,
                'start': new_start_datetime.strftime('%Y-%m-%d %H:%M:%S'),
                'end': new_end_datetime.strftime('%Y-%m-%d %H:%M:%S'),
                'planned_date': str(final_planned_date)
            },
            'updated_count': len(plans_to_update)
        }

    except Exception as e:
        frappe.log_error(f"Error in resequence_after_drop: {str(e)}")
        frappe.db.rollback()
        return {
            'success': False,
            'message': str(e)
        }


@frappe.whitelist()
def get_workstation_sequence_info(workstation, date):
    """
    Get sequence information for a workstation on a specific date.
    Used to determine where a card should be placed.
    """
    try:
        # Get the last plan before this date
        prev_plan = frappe.db.sql("""
            SELECT name, sequence, estimated_end_date_time
            FROM `tabManufacturing Plan`
            WHERE workstation = %(workstation)s
            AND planned_date < %(date)s
            AND status NOT IN ('Packing Completed', 'Kiln Out')
            ORDER BY sequence DESC
            LIMIT 1
        """, {
            'workstation': workstation,
            'date': date
        }, as_dict=True)

        # Get plans on this date
        plans_on_date = frappe.db.sql("""
            SELECT name, sequence, estimated_start_date_time, estimated_end_date_time
            FROM `tabManufacturing Plan`
            WHERE workstation = %(workstation)s
            AND planned_date = %(date)s
            AND status NOT IN ('Packing Completed', 'Kiln Out')
            ORDER BY sequence ASC
        """, {
            'workstation': workstation,
            'date': date
        }, as_dict=True)

        return {
            'success': True,
            'prev_plan': prev_plan[0] if prev_plan else None,
            'plans_on_date': plans_on_date
        }

    except Exception as e:
        frappe.log_error(f"Error in get_workstation_sequence_info: {str(e)}")
        return {
            'success': False,
            'message': str(e)
        }


@frappe.whitelist()
def create_manufacturing_plan(sales_orders, workstation, merge_with_existing, high_priority, item_group):
    """
    Group Sales Order Items by item_code, sum their to-plan qty,
    and create / merge Manufacturing Plan(s) with child sales_order rows.
    """
    try:
        sales_orders_list = json.loads(sales_orders)
        created_plans = []

        # collect all sales order items that still need planning
        sales_order_items = []
        for order in sales_orders_list:
            conditions = """
                parent = %s
                AND manufacturing_planned_qty < (qty - picked_qty)
            """
            values = [order]

            if item_group:
                conditions += " AND item_group = %s"
                values.append(item_group)

            soi = frappe.db.sql(f"""
                SELECT name, parent, item_code, item_group, qty, picked_qty, packing_type
                FROM `tabSales Order Item`
                WHERE {conditions}
            """, tuple(values), as_dict=True)

            sales_order_items.extend(soi)

        # GROUPING: map item_code -> aggregated info
        grouped = {}
        for item in sales_order_items:
            customer = frappe.get_value(
                "Sales Order", item["parent"], "customer")
            code = item["item_code"]
            # calculate how much still needs to be planned for this SO item row
            to_plan_qty = int(float(item.get("qty", 0) or 0) -
                              float(item.get("picked_qty", 0) or 0))
            if to_plan_qty <= 0:
                continue

            if code not in grouped:
                grouped[code] = {
                    "item_code": code,
                    "item_group": item.get("item_group"),
                    "total_qty": 0,
                    "packing_type": item.get("packing_type"),
                    "customer": customer,
                    "parent_sales_orders": []  # list of dicts; include so_item_name for updates
                }

            grouped[code]["total_qty"] += to_plan_qty
            # store sales order item reference (name) so we can update manufacturing_planned_qty later
            grouped[code]["parent_sales_orders"].append({
                # Sales Order Item row name (for setting manufacturing_planned_qty)
                "so_item_name": item["name"],
                # Sales Order name (for child table 'sales_order' field)
                "parent": item["parent"],
                "ordered_qty": int(float(item.get("qty", 0) or 0)),
                "to_plan_qty": to_plan_qty,
                "packing_type": item.get("packing_type"),
                "customer": customer,
            })

        # Convert grouped dict to a list for iteration
        final_list = []
        for g in grouped.values():
            final_list.append({
                "item_code": g["item_code"],
                "item_group": g["item_group"],
                "total_qty": g["total_qty"],
                "parent_sales_orders": g["parent_sales_orders"],
                "packing_type": g['packing_type'],
                "customer": g["customer"],
            })

        if not final_list:
            return {
                'success': True,
                'message': 'No Pending Manufacturing Quantity to create Manufacturing Plan.'
            }

        # Process each grouped item (create or merge plans)
        for so in final_list:
            item_code = so.get("item_code")
            item_group = so.get("item_group")
            total_qty = int(so.get("total_qty") or 0)
            parent_sales_orders = so.get("parent_sales_orders") or []

            # MERGE WITH EXISTING PLAN
            if int(merge_with_existing) == 1:
                frappe.log_error("New Manufacting request",
                                 f"Merging With existing {str(so)}")
                existing_plan_name = get_existing_planned(
                    item_code, workstation, high_priority)
                if existing_plan_name:
                    existing_plan = frappe.get_doc(
                        "Manufacturing Plan", existing_plan_name)
                    existing_plan.total_planned_qty = int(
                        existing_plan.total_planned_qty or 0) + total_qty

                    for sales in parent_sales_orders:
                        existing_plan.append("sales_order", {
                            "sales_order": sales["parent"],
                            "sales_order_item_ref": sales["so_item_name"],
                            "ordered_qty": sales["ordered_qty"],
                            "to_plan_qty": sales["to_plan_qty"],
                            "packing_type": sales["packing_type"],
                            "customer": sales["customer"],
                        })

                    existing_plan.save()
                    # update the referenced Sales Order Item rows' manufacturing_planned_qty
                    # for sales in parent_sales_orders:
                    #     frappe.db.sql("""
                    #         UPDATE `tabSales Order Item`
                    #         SET manufacturing_planned_qty = manufacturing_planned_qty + %s
                    #         WHERE name = %s
                    #     """, (sales["to_plan_qty"], sales["so_item_name"]))
                    update_estimated_date_time(workstation)
                    # we merged into existing plan, no new plan name to add
                    continue

            # NOT MERGING — either push_after_plan or simple creation
            frappe.log_error("New Manufacting request",
                             f"Creating New MP {str(so)}")
            push_after_plan = get_push_after_plan(
                item_group, workstation, high_priority)

            if push_after_plan:
                frappe.log_error("New Manufacting request",
                                 f"Push After Plan Found {str(so)}")
                push_after = frappe.get_doc(
                    "Manufacturing Plan", push_after_plan)

                planned_date = frappe.utils.getdate(
                    push_after.estimated_end_date_time)
                new_sequence = int(push_after.sequence or 0) + 1

                # create new plan at intended sequence
                plan = frappe.get_doc({
                    'doctype': 'Manufacturing Plan',
                    'item_code': item_code,
                    'total_planned_qty': total_qty,
                    'workstation': workstation,
                    'sequence': new_sequence,
                    'planned_date': planned_date,
                    'estimated_start_date_time': push_after.estimated_end_date_time,
                    'company': frappe.get_value("Workstation", workstation, "company")
                })

                for sales in parent_sales_orders:
                    plan.append("sales_order", {
                        "sales_order": sales["parent"],
                        "sales_order_item_ref": sales["so_item_name"],
                        "ordered_qty": sales["ordered_qty"],
                        "to_plan_qty": sales["to_plan_qty"],
                        "packing_type": sales["packing_type"],
                        "customer": sales["customer"]
                    })

                try:
                    plan.insert()
                except Exception as e:
                    frappe.log_error("Error in pLan saving", str(e))

                # shift other sequences (increment those that are >= our new slot)
                frappe.db.sql("""
                    UPDATE `tabManufacturing Plan`
                    SET sequence = sequence + 1
                    WHERE workstation = %s AND sequence >= %s AND name != %s AND status NOT IN ('Packing Completed', 'Kiln Out')
                """, (workstation, new_sequence, plan.name))

                # update Sales Order Item planned qtys
                # for sales in parent_sales_orders:
                #     frappe.db.sql("""
                #         UPDATE `tabSales Order Item`
                #         SET manufacturing_planned_qty = manufacturing_planned_qty + %s
                #         WHERE name = %s
                #     """, (sales["to_plan_qty"], sales["so_item_name"]))

                created_plans.append(plan.name)
                update_estimated_date_time(workstation)
                continue

            # else: create a simple plan (no push_after)
            plan = frappe.get_doc({
                'doctype': 'Manufacturing Plan',
                'item_code': item_code,
                'total_planned_qty': total_qty,
                'workstation': workstation,
                'company': frappe.get_value("Workstation", workstation, "company")
            })

            for sales in parent_sales_orders:
                plan.append("sales_order", {
                    "sales_order": sales["parent"],
                    "sales_order_item_ref": sales["so_item_name"],
                    "ordered_qty": sales["ordered_qty"],
                    "to_plan_qty": sales["to_plan_qty"],
                    "packing_type": sales["packing_type"],
                    "customer": sales["customer"]
                })

            plan.insert()
            created_plans.append(plan.name)

            # update Sales Order Item planned qtys for this plan
            # for sales in parent_sales_orders:
            #     frappe.db.sql("""
            #         UPDATE `tabSales Order Item`
            #         SET manufacturing_planned_qty = manufacturing_planned_qty + %s
            #         WHERE name = %s
            #     """, (sales["to_plan_qty"], sales["so_item_name"]))

            update_estimated_date_time(workstation)

        fix_workstation_time_and_sequence(workstation)

        return {
            'success': True,
            'created_plans': created_plans,
            'message': 'Manufacturing Plans Created Successfully'
        }

    except Exception as e:
        frappe.log_error("New Manufacting request",
                         f"Error in create_manufacturing_plan: {str(e)}")
        return {
            'success': False,
            'message': f'Failded to Created Manufacturing Plan. Error {str(e)}'
        }


def get_existing_planned(item_code, workstation, high_priority):
    """
    Return the name of the Manufacturing Plan for the given item_code and workstation.
    If high_priority = 1 → return earliest (ASC)
    Else → return latest (DESC)
    """
    order = "ASC" if int(high_priority) == 1 else "DESC"

    result = frappe.db.sql(f"""
        SELECT name
        FROM `tabManufacturing Plan`
        WHERE item_code = %s
        AND workstation = %s
        AND status NOT IN ('Packing Completed', 'Kiln Out')
        ORDER BY sequence {order}
        LIMIT 1
    """, (item_code, workstation), as_dict=True)

    return result[0].name if result else None


def get_push_after_plan(item_group, workstation, high_priority):
    """
    Return the name of the Manufacturing Plan for the given item_group and workstation.
    If high_priority = 1 → return earliest (ASC)
    Else → return latest (DESC)
    """
    order = "ASC" if int(high_priority) == 1 else "DESC"

    result = frappe.db.sql(f"""
        SELECT name
        FROM `tabManufacturing Plan`
        WHERE item_group = %s
        AND workstation = %s
        AND status NOT IN ('Packing Completed', 'Kiln Out')
        ORDER BY estimated_start_date_time {order}
        LIMIT 1
    """, (item_group, workstation), as_dict=True)

    return result[0].name if result else None


@frappe.whitelist()
def bulk_sequence_update(selected_list, new_sequence):
    """
    Move the given selected_list of Manufacturing Plans so they start at new_sequence
    within their workstation, reassign sequences 1..N for that workstation.
    No commit here.
    """
    import json

    # normalize inputs
    if isinstance(selected_list, str):
        try:
            selected_list = json.loads(selected_list)
        except Exception:
            selected_list = [s.strip()
                             for s in selected_list.split(",") if s.strip()]

    if not isinstance(selected_list, (list, tuple)) or len(selected_list) == 0:
        frappe.throw(_("selected_list must be a non-empty list"))

    try:
        new_sequence = int(new_sequence)
    except Exception:
        frappe.throw(_("new_sequence must be an integer"))

    # fetch selected plans and their workstation
    placeholders_sel = ",".join(["%s"] * len(selected_list))
    query = f"""
        SELECT name, workstation
        FROM `tabManufacturing Plan`
        WHERE name IN ({placeholders_sel})
        AND status NOT IN ('Packing Completed', 'Kiln Out')
    """
    rows = frappe.db.sql(query, tuple(selected_list), as_dict=True)
    if not rows:
        frappe.throw(
            _("No Manufacturing Plan found for the given selected_list"))

    workstations = set([r['workstation'] for r in rows])
    if len(workstations) > 1:
        frappe.throw(
            _("All selected plans must belong to the same workstation"))
    workstation = rows[0]['workstation']

    # fetch full ordered list for workstation
    all_rows = frappe.db.sql(
        """
        SELECT name
        FROM `tabManufacturing Plan`
        WHERE workstation = %s
        AND status NOT IN ('Packing Completed', 'Kiln Out')
        ORDER BY sequence ASC, name ASC
        """,
        (workstation,), as_dict=True
    )
    all_names = [r['name'] for r in all_rows]

    # selected_in_order: preserve the order you passed; change to sorted by current sequence if you prefer
    selected_in_order = [n for n in selected_list if n in all_names]
    if len(selected_in_order) == 0:
        frappe.throw(
            _("None of the selected plans belong to workstation {0}").format(workstation))

    remaining = [n for n in all_names if n not in set(selected_in_order)]

    # clamp insertion index (sequences are 1-based)
    insert_index = max(0, new_sequence - 1)
    if insert_index > len(remaining):
        insert_index = len(remaining)

    new_order = remaining[:insert_index] + \
        selected_in_order + remaining[insert_index:]

    # Build CASE WHEN for every plan in this workstation (safe: will only affect rows matched in CASE)
    case_clauses = []
    case_params = []
    for idx, name in enumerate(new_order, start=1):
        case_clauses.append("WHEN %s THEN %s")
        case_params.extend([name, idx])
    case_sql = " ".join(case_clauses)

    # Update all plans of the workstation — CASE ensures only listed names get new sequences.
    update_sql = f"""
        UPDATE `tabManufacturing Plan`
        SET `sequence` = CASE `name` {case_sql} ELSE `sequence` END
        WHERE `workstation` = %s AND status NOT IN ('Packing Completed', 'Kiln Out')
    """

    final_params = tuple(case_params) + (workstation,)

    # Execute (no commit)
    frappe.db.sql(update_sql, final_params)

    fix_workstation_time_and_sequence(workstation)

    return {
        "status": "ok",
        "message": _("Sequences re-assigned (no commit)"),
        "workstation": workstation,
        "updated_count": len(new_order),
    }


def update_estimated_date_time(workstation):
    """
    Recalculate estimated_start_date_time and estimated_end_date_time for all
    Manufacturing Plan records for the given workstation, ordered by sequence (asc).

    Notes:
    - Do NOT assume a single planned_date for all plans (plans may span multiple days).
    - If a previous plan has an estimated_end_date_time, start the next plan from that.
    - If no previous end exists, keep the plan's existing estimated_start_date_time if present.
    - If neither exists, fall back to midnight of the plan's existing date (if any),
      otherwise midnight of today.
    - total_job_duration is expected in seconds; invalid values are treated as 0.
    """
    import frappe
    from datetime import datetime, time, timedelta
    from frappe.utils import get_datetime, getdate, now_datetime

    # Fetch plans including required fields
    all_plans = frappe.get_all(
        "Manufacturing Plan",
        fields=[
            "name",
            "estimated_start_date_time",
            "estimated_end_date_time",
            "total_job_duration",
            "planned_date",
            "sequence",
        ],
        filters={"workstation": workstation, "status": [
            "not in", ["Packing Completed", "Kiln Out"]], },
        order_by="sequence asc"
    )

    if not all_plans:
        return  # nothing to do

    previous_end = None

    for idx, plan in enumerate(all_plans):

        # Prefer chaining from previous plan's end if available
        if previous_end:
            # previous_end might be string/datetime; normalize with get_datetime
            try:
                current_start = get_datetime(previous_end)
            except Exception:
                # fallback if parsing fails
                current_start = get_datetime(plan.get("estimated_start_date_time")) if plan.get(
                    "estimated_start_date_time") else None
        else:
            # No previous end — try to keep the plan's existing start if present
            existing_start = plan.get("estimated_start_date_time")
            if existing_start:
                current_start = get_datetime(existing_start)
            else:
                # No existing start — try to derive midnight from estimated_end_date_time date
                existing_end = plan.get("estimated_end_date_time")
                if existing_end:
                    try:
                        end_dt = get_datetime(existing_end)
                        current_start = datetime.combine(
                            end_dt.date(), time.min)
                    except Exception:
                        current_start = datetime.combine(
                            now_datetime().date(), time.min)
                else:
                    # As a last resort, use today's midnight (server timezone)
                    current_start = datetime.combine(
                        now_datetime().date(), time.min)
                    frappe.throw(current_start)

            if idx == 0:
                current_start = datetime.combine(
                    now_datetime().date(), time.min)

        # Compute duration in seconds defensively
        try:
            duration_seconds = int(plan.get("total_job_duration") or 0)
        except (ValueError, TypeError):
            duration_seconds = 0

        end_time = current_start + timedelta(seconds=duration_seconds)

        # Update the document (db_update saves without explicit commit)
        doc = frappe.get_doc("Manufacturing Plan", plan["name"])
        doc.estimated_start_date_time = current_start
        doc.estimated_end_date_time = end_time
        doc.db_update()

        # Set previous_end for next iteration (use the saved doc's end)
        previous_end = doc.estimated_end_date_time


@frappe.whitelist()
def set_company():
    all_plans = frappe.db.sql("""
        SELECT name
        FROM `tabManufacturing Plan`
        WHERE company IS NULL OR company = ''
        AND status NOT IN ('Packing Completed', 'Kiln Out')
    """, as_dict=True)

    for plan in all_plans:
        doc = frappe.get_doc("Manufacturing Plan", plan.name)

        # safety check: sales_order child table exists
        if not doc.sales_order:
            continue

        so_name = doc.sales_order[0].sales_order
        if not so_name:
            continue

        sales_order = frappe.get_doc("Sales Order", so_name)

        doc.company = sales_order.company
        doc.save(ignore_permissions=True)

        print(str(doc.name))


def manufacturing_plan_query(user):
    # Admin can see all records
    if frappe.session.user == "Administrator":
        return ""

    user_companies = frappe.db.sql(
        """
        SELECT for_value
        FROM `tabUser Permission`
        WHERE user = %s
        AND allow = 'Company'
        """,
        (frappe.session.user,),
        as_list=True
    )

    # No company permission → no records
    if not user_companies:
        return ""

    # Flatten list [['A'], ['B']] → ['A', 'B']
    allowed_companies = [c[0] for c in user_companies]

    # Escape values safely
    companies = ", ".join(frappe.db.escape(c) for c in allowed_companies)

    return f"`tabManufacturing Plan`.company IN ({companies})"


@frappe.whitelist()
def sync_packing_type_from_sales_order_item():
    """
    Sync packing_type from Sales Order Item
    into Manufacturing Plan > Sales Order child table
    """
    plans = frappe.get_all(
        "Manufacturing Plan",
        fields=["name"]
    )

    updated_rows = 0

    for plan in plans:
        doc = frappe.get_doc("Manufacturing Plan", plan.name)
        changed = False

        for row in doc.sales_order:  # ⚠️ child table fieldname
            if not row.sales_order_item_ref:
                continue

            packing_type = frappe.db.get_value(
                "Sales Order Item",
                row.sales_order_item_ref,
                "packing_type"
            )

            if packing_type and row.packing_type != packing_type:
                row.packing_type = packing_type
                changed = True
                updated_rows += 1

        if changed:
            doc.save(ignore_permissions=True)

    frappe.db.commit()

    return {
        "manufacturing_plans": len(plans),
        "rows_updated": updated_rows
    }


@frappe.whitelist()
def fetch_manufacturing_plans(references):
    # Parse JSON safely
    references = frappe.parse_json(references) if references else []

    # Ensure references is always a list
    if isinstance(references, str):
        references = [references]

    # Handle no references
    if not references:
        return {
            "updated": 0,
            "total_plans": 0,
            "data": []
        }

    placeholders = ", ".join(["%s"] * len(references))

    data = frappe.db.sql(f"""
        SELECT 
            mp.name,
            mp.item_code,
            mp.workstation,
            mp.planned_date,
            mp.sequence,
            mp.total_planned_qty
        FROM `tabManufacturing Plan` mp
        WHERE mp.item_code IN ({placeholders})
          AND mp.status NOT IN ('Kiln out', 'Packing Completed')
    """, tuple(references), as_dict=True)

    return {
        "updated": len(data),
        "total_plans": len(data),
        "data": data
    }


@frappe.whitelist()
def fetch_combined_plan_so_data(sales_order):
    """
    Fetch data for Combined Item ↔ Manufacturing Plan table
    Source of to_plan_qty: Manufacturing Plan Sales Order (child table)
    """

    if not sales_order:
        return []

    data = frappe.db.sql("""
        SELECT
            mp.name AS manufacturing_plan,
            mp.item_code,
            mp.workstation,
            mp.planned_date,
            mp.sequence,
            mp.total_planned_qty,
            mps.to_plan_qty,
            mps.sales_order
        FROM `tabManufacturing Plan Sales Order` mps
        INNER JOIN `tabManufacturing Plan` mp
            ON mp.name = mps.parent
        WHERE
            mps.sales_order = %s
        ORDER BY
            mp.planned_date ASC,
            mp.sequence ASC
    """, (sales_order,), as_dict=True)

    return data


@frappe.whitelist()
def get_workstations_by_company(
    doctype=None,
    txt=None,
    searchfield=None,
    start=None,
    page_len=None,
    filters=None,
):
    # 1️⃣ Fetch user company permissions
    user_companies = frappe.get_all(
        "User Permission",
        filters={
            "user": frappe.session.user,
            "allow": "Company",
        },
        pluck="for_value",
    )

    query_filters = {}

    # 2️⃣ Apply company filter ONLY when:
    # - user is NOT Administrator
    # - AND user HAS company permissions
    if frappe.session.user != "Administrator" and user_companies:
        query_filters["company"] = ["in", user_companies]

    # 3️⃣ Handle search text
    if txt:
        query_filters["name"] = ["like", f"%{txt}%"]

    # 4️⃣ Fetch Workstations (Link field format)
    return frappe.get_all(
        "Workstation",
        filters=query_filters,
        fields=["name"],
        as_list=True,
        start=start,
        page_length=page_len,
    )


@frappe.whitelist()
def create_new_manufacturing_plan_from_sales_order(sales_orders, workstation, merge_with_existing, high_priority, item_group, sales_order_items):
    created_plans = []
    if isinstance(sales_order_items, str):
        sales_order_items = json.loads(sales_order_items)

    if not isinstance(sales_order_items, list):
        frappe.throw("sales_order_items must be a list")

    for item in sales_order_items:
        if not isinstance(item, dict):
            frappe.throw(f"Invalid item format: {item}")

    try:
        grouped = {}
        for item in sales_order_items:
            customer = frappe.get_value(
                "Sales Order", item["parent"], "customer")
            code = item["item_code"]
            # calculate how much still needs to be planned for this SO item row
            to_plan_qty = int(float(item.get("qty", 0) or 0) -
                              float(item.get("picked_qty", 0) or 0))
            if to_plan_qty <= 0:
                continue

            if code not in grouped:
                grouped[code] = {
                    "item_code": code,
                    "item_group": item.get("item_group"),
                    "total_qty": 0,
                    "packing_type": item.get("packing_type"),
                    "customer": customer,
                    "parent_sales_orders": []  # list of dicts; include so_item_name for updates
                }

            grouped[code]["total_qty"] += to_plan_qty
            # store sales order item reference (name) so we can update manufacturing_planned_qty later
            grouped[code]["parent_sales_orders"].append({
                "so_item_name": item["name"],
                "parent": item["parent"],
                "ordered_qty": int(float(item.get("qty", 0) or 0)),
                "to_plan_qty": to_plan_qty,
                "packing_type": item.get("packing_type"),
                "customer": customer,
            })

        # Convert grouped dict to a list for iteration
        final_list = []
        for g in grouped.values():
            final_list.append({
                "item_code": g["item_code"],
                "item_group": g["item_group"],
                "total_qty": g["total_qty"],
                "parent_sales_orders": g["parent_sales_orders"],
                "packing_type": g['packing_type'],
                "customer": g["customer"],
            })

        if not final_list:
            return {
                'success': True,
                'message': 'No Pending Manufacturing Quantity to create Manufacturing Plan.'
            }

        # Process each grouped item (create or merge plans)
        for so in final_list:
            item_code = so.get("item_code")
            item_group = so.get("item_group")
            total_qty = int(so.get("total_qty") or 0)
            parent_sales_orders = so.get("parent_sales_orders") or []
            sales_order = frappe.get_doc("Sales Order", parent_sales_orders)
            # MERGE WITH EXISTING PLAN
            if int(merge_with_existing) == 1:
                frappe.log_error("New Manufacting request",
                                 f"Merging With existing {str(so)}")
                existing_plan_name = get_existing_planned(
                    item_code, workstation, high_priority)
                if existing_plan_name:
                    existing_plan = frappe.get_doc(
                        "Manufacturing Plan", existing_plan_name)
                    existing_plan.total_planned_qty = int(
                        existing_plan.total_planned_qty or 0) + total_qty

                    for sales in parent_sales_orders:
                        existing_plan.append("sales_order", {
                            "sales_order": sales["parent"],
                            "sales_order_title": sales_order.title,
                            "date": sales_order.transaction_date,
                            "delivery_date": sales_order.delivery_date,
                            "sales_order_item_ref": sales["so_item_name"],
                            "ordered_qty": sales["ordered_qty"],
                            "to_plan_qty": sales["to_plan_qty"],
                            "packing_type": sales["packing_type"],
                            "customer": sales["customer"],
                        })

                    existing_plan.save()
                    update_estimated_date_time(workstation)
                    # we merged into existing plan, no new plan name to add
                    continue

            # NOT MERGING — either push_after_plan or simple creation
            frappe.log_error("New Manufacting request",
                             f"Creating New MP {str(so)}")
            push_after_plan = get_push_after_plan(
                item_group, workstation, high_priority)

            if push_after_plan:
                frappe.log_error("New Manufacting request",
                                 f"Push After Plan Found {str(so)}")
                push_after = frappe.get_doc(
                    "Manufacturing Plan", push_after_plan)

                planned_date = frappe.utils.getdate(
                    push_after.estimated_end_date_time)
                new_sequence = int(push_after.sequence or 0) + 1

                # create new plan at intended sequence
                plan = frappe.get_doc({
                    'doctype': 'Manufacturing Plan',
                    'item_code': item_code,
                    'total_planned_qty': total_qty,
                    'workstation': workstation,
                    'sequence': new_sequence,
                    'planned_date': planned_date,
                    'estimated_start_date_time': push_after.estimated_end_date_time,
                    'company': frappe.get_value("Workstation", workstation, "company")
                })

                for sales in parent_sales_orders:
                    plan.append("sales_order", {
                        "sales_order": sales["parent"],
                        "sales_order_title": sales_order.title,
                        "date": sales_order.transaction_date,
                        "delivery_date": sales_order.delivery_date,
                        "sales_order_item_ref": sales["so_item_name"],
                        "ordered_qty": sales["ordered_qty"],
                        "to_plan_qty": sales["to_plan_qty"],
                        "packing_type": sales["packing_type"],
                        "customer": sales["customer"]
                    })

                try:
                    plan.insert()
                except Exception as e:
                    frappe.log_error("Error in pLan saving", str(e))

                # shift other sequences (increment those that are >= our new slot)
                frappe.db.sql("""
                    UPDATE `tabManufacturing Plan`
                    SET sequence = sequence + 1
                    WHERE workstation = %s AND sequence >= %s AND name != %s AND status NOT IN ('Packing Completed', 'Kiln Out')
                """, (workstation, new_sequence, plan.name))

                created_plans.append(plan.name)
                update_estimated_date_time(workstation)
                continue

            # else: create a simple plan (no push_after)
            plan = frappe.get_doc({
                'doctype': 'Manufacturing Plan',
                'item_code': item_code,
                'total_planned_qty': total_qty,
                'workstation': workstation,
                'company': frappe.get_value("Workstation", workstation, "company")
            })

            for sales in parent_sales_orders:
                plan.append("sales_order", {
                    "sales_order": sales["parent"],
                    "sales_order_title": sales_order.title,
                    "date": sales_order.transaction_date,
                    "delivery_date": sales_order.delivery_date,
                    "sales_order_item_ref": sales["so_item_name"],
                    "ordered_qty": sales["ordered_qty"],
                    "to_plan_qty": sales["to_plan_qty"],
                    "packing_type": sales["packing_type"],
                    "customer": sales["customer"]
                })

            plan.insert()
            created_plans.append(plan.name)

            update_estimated_date_time(workstation)

        fix_workstation_time_and_sequence(workstation)

        return {
            'success': True,
            'created_plans': created_plans,
            'message': 'Manufacturing Plans Created Successfully'
        }

    except Exception as e:
        frappe.log_error("New Manufacting request",
                         f"Error in create_manufacturing_plan: {str(e)}")
        return {
            'success': False,
            'message': f'Failded to Created Manufacturing Plan. Error {str(e)}'
        }


@frappe.whitelist()
def merge_qty_with_existing_plan(item_list):
    updated_plan_list = []
    # Parse JSON if coming from JS
    if isinstance(item_list, str):
        item_list = frappe.parse_json(item_list)

    sales_order = frappe.get_doc("Sales Order", item_list[0].get("parent"))

    for item in item_list:
        plan = frappe.get_doc("Manufacturing Plan", item["manufacturing_plan"])

        plan.append("sales_order", {
            "sales_order": item.get("parent"),
            "sales_order_title": sales_order.title,
            "date": sales_order.transaction_date,
            "delivery_date": sales_order.delivery_date,
            "sales_order_item_ref": item.get("sales_order_item"),
            "to_deliver_qty": item.get("ordered_qty", 0),
            "ordered_qty": item.get("ordered_qty", 0),
            "to_plan_qty": item.get("planned_qty", 0),
            "packing_type": item.get("packing_type"),
        })

        # Handle submitted vs draft
        if plan.docstatus == 1:
            plan.db_update()
        else:
            plan.save(ignore_permissions=True)
        updated_plan_list.append(item["manufacturing_plan"])

    return updated_plan_list
