from frappe.utils import get_datetime, flt
from decimal import Decimal
from frappe.utils import nowdate, get_datetime
from datetime import datetime, date, timedelta
import json
from datetime import datetime
from frappe.utils import add_days, get_datetime, getdate
from frappe.utils import add_days, get_datetime
from datetime import timedelta
from frappe.utils import getdate, nowdate, add_to_date, get_datetime, time_diff_in_seconds, now
from collections import defaultdict
import frappe


@frappe.whitelist()
def moved_forward(card_name, from_date, to_date, from_index, to_index, direction, workstation, update_list=None):
    moved_forward_support(card_name, from_date, to_date,
                          from_index, to_index, direction, workstation)
    fix_workstation_time_and_sequence(workstation)


@frappe.whitelist()
def moved_backward(card_name, from_date, to_date, from_index, to_index, direction, workstation, update_list=None):
    moved_forward_support(card_name, from_date, to_date,
                          from_index, to_index, direction, workstation)
    fix_workstation_time_and_sequence(workstation)


@frappe.whitelist()
def moved_upward(card_name, from_date, to_date, from_index, to_index, direction, workstation, update_list=None):
    card_moved_up_down(
        card_name,
        to_index,
        workstation,
        to_date,
        update_list
    )
    fix_workstation_time_and_sequence(workstation)


@frappe.whitelist()
def moved_downward(card_name, from_date, to_date, from_index, to_index, direction, workstation, update_list=None):
    card_moved_up_down(
        card_name,
        to_index,
        workstation,
        to_date,
        update_list
    )
    fix_workstation_time_and_sequence(workstation)


@frappe.whitelist()
def assign_sequence_by_workstation():
    """
    Fetch all 'Manufacturing Plan' docs that are not completed,
    group them by workstation, sort each group by estimated_start_date_time,
    and assign sequence numbers within each workstation group.
    """

    # Step 1: Fetch Manufacturing Plan docs that are not completed
    docs = frappe.get_all(
        "Manufacturing Plan",
        filters={
            "status": ["not in", ["Packing Completed", "Kiln Out"]]
        },
        fields=["name", "workstation", "estimated_start_date_time"]
    )
    if not docs:
        frappe.logger().info("No Manufacturing Plan records found (not completed).")
        return

    # Step 2: Group by workstation
    grouped_docs = defaultdict(list)
    for doc in docs:
        ws = doc.get("workstation")
        if ws:
            grouped_docs[ws].append(doc)

    # Step 3: Sort and assign sequence
    for ws, items in grouped_docs.items():
        # Sort by estimated_start_date_time (None-safe)
        sorted_items = sorted(
            items,
            key=lambda x: x.get("estimated_start_date_time") or ""
        )

        # Step 4: Assign sequence numbers in database
        for idx, doc in enumerate(sorted_items, start=1):
            frappe.db.set_value("Manufacturing Plan",
                                doc["name"], "sequence", idx)
            frappe.logger().info(
                f"Set sequence {idx} for {doc['name']} (WS: {ws})")

    frappe.db.commit()
    frappe.logger().info("Manufacturing Plan sequences updated successfully.")
    frappe.log_error("Manufacturing Plan sequences updated successfully.")


def push_pending_plans_forward():
    """
    Reorder tasks:
        - Take all Manufacturing Plans with planned_date < today
        - Group them by workstation
        - For each workstation, schedule its plans sequentially starting from NOW.
    Duration is in SECONDS.
    """

    today = getdate(nowdate())

    # Fetch all active plans with planned_date < today
    plans = frappe.get_all(
        "Manufacturing Plan",
        filters={"status": ["not in", ["Packing Completed", "Kiln Out"]],
                 "planned_date": ["<", today]},
        fields=[
            "name",
            "workstation",
            "planned_date",
            "estimated_start_date_time",
            "estimated_end_date_time",
            "total_job_duration"
        ],
        order_by="planned_date asc"
    )
    print(len(plans))
    if not plans:
        frappe.logger().info("No pending Manufacturing Plans found (planned_date < today).")
        return

    for i in plans:
        print(i)

    # Group plans by workstation
    grouped_plans = group_plans_by_workstation(plans)

    # For each workstation, reschedule its queue sequentially from NOW
    for workstation, ws_plans in grouped_plans.items():
        current_start = get_datetime(now())
        frappe.logger().info(
            f"Rescheduling {len(ws_plans)} plan(s) for workstation: {workstation}")

        for plan in ws_plans:
            duration_seconds = float(plan.get("total_job_duration") or 0)

            # Duration is in SECONDS
            delay = timedelta(seconds=duration_seconds)

            new_start = current_start
            new_end = new_start + delay
            new_planned_date = new_start.date()

            frappe.db.set_value(
                "Manufacturing Plan",
                plan["name"],
                {
                    "planned_date": new_planned_date,
                    "estimated_start_date_time": new_start,
                    "estimated_end_date_time": new_end,
                },
            )

            frappe.logger().info(
                f"Rescheduled {plan['name']} (WS: {workstation}): {new_start} → {new_end}"
            )

            # Move start for next task on this workstation
            current_start = new_end

        fix_workstation_time_and_sequence(workstation)

    frappe.db.commit()
    frappe.logger().info(
        "Pending Manufacturing Plans reordered & rescheduled successfully by workstation.")


def group_plans_by_workstation(plans):
    """
    Group Manufacturing Plans by workstation.

    Input:
        plans: list of dicts from frappe.get_all for "Manufacturing Plan"
               Each item is expected to have at least a "workstation" key.

    Output:
        {
            "<workstation_1>": [plan1, plan2, ...],
            "<workstation_2>": [planX, planY, ...],
            ...
        }

    The order of plans within each workstation group is preserved
    (they are already ordered by planned_date asc in the query).
    """
    grouped = {}

    for plan in plans:
        ws = plan.get("workstation") or "_NO_WORKSTATION_"
        if ws not in grouped:
            grouped[ws] = []
        grouped[ws].append(plan)

    return grouped


def pull_future_plans_to_today():
    """
    Pull all future Manufacturing Plan tasks (status != 'Completed')
    so that the earliest one starts today, keeping their relative sequence.

    Fields updated:
        - planned_date
        - estimated_start_date_time
        - estimated_end_date_time
    """

    today = getdate(nowdate())

    # Step 1: Get all future (pending) plans
    plans = frappe.get_all(
        "Manufacturing Plan",
        filters={
            "status": ["not in", ["Packing Completed", "Kiln Out"]],
            "planned_date": [">", today]
        },
        fields=[
            "name",
            "planned_date",
            "estimated_start_date_time",
            "estimated_end_date_time"
        ],
        order_by="estimated_start_date_time asc"
    )

    if not plans:
        frappe.logger().info("No future Manufacturing Plans found.")
        return

    # Step 2: Find the earliest planned date
    first_plan_date = getdate(plans[0].planned_date)

    # Step 3: Calculate how much to pull backward
    shift_days = (first_plan_date - today).days
    shift_seconds = shift_days * 86400  # seconds

    if shift_seconds <= 0:
        frappe.logger().info("Earliest plan is already today or earlier.")
        return

    # Step 4: Shift all future plans backward by this duration
    delay = timedelta(seconds=shift_seconds)

    for plan in plans:
        planned_date = getdate(plan.planned_date)
        start_dt = get_datetime(plan.estimated_start_date_time)
        end_dt = get_datetime(plan.estimated_end_date_time)

        new_planned = add_to_date(planned_date, seconds=-delay.total_seconds())
        new_start = add_to_date(
            start_dt, seconds=-delay.total_seconds()) if start_dt else None
        new_end = add_to_date(
            end_dt, seconds=-delay.total_seconds()) if end_dt else None

        frappe.db.set_value("Manufacturing Plan", plan.name, {
            "planned_date": new_planned,
            "estimated_start_date_time": new_start,
            "estimated_end_date_time": new_end
        })

        frappe.logger().info(
            f"Pulled {plan.name} from {planned_date} → {new_planned} (Shift: -{delay})"
        )

    frappe.db.commit()
    frappe.logger().info(
        f"All future plans pulled to start from today ({today}).")

    # Optionally resequence again
    assign_sequence_by_workstation()


def moved_forward_support(card_name, from_date, to_date, from_index, to_index, direction, workstation=None):
    """Reorders Manufacturing Plans for a workstation and recalculates realistic schedule times.
       - Supports multiple plans per day (based on duration and available working hours).
       - Respects order movement (forward/backward).
       - Updates sequence, planned_date, start_time, and end_time accordingly.
    """

    from frappe.utils import get_datetime, add_to_date

    # --- Convert inputs
    from_index = int(from_index)
    to_index = int(to_index)
    from_date = normalize_date(str(from_date))
    to_date = normalize_date(str(to_date))

    filters = {}
    if workstation:
        filters["workstation"] = workstation
    filters["planned_date"] = to_date
    filters['status'] = ["not in", ["Packing Completed", "Kiln Out"]]

    # --- Fetch all cards for that date, ordered by start time
    existing_cards = frappe.get_all(
        "Manufacturing Plan",
        filters=filters,
        fields=["name", "estimated_start_date_time",
                "estimated_end_date_time", "total_job_duration"],
        order_by="estimated_start_date_time asc"
    )

    # --- Get current card details
    card_doc = frappe.get_doc("Manufacturing Plan", card_name)
    total_duration = card_doc.total_job_duration or 0  # seconds

    # --- CASE 1: No cards on to_date
    if not existing_cards:
        start_time = get_datetime(f"{to_date} 00:00:00")
        end_time = add_to_date(start_time, seconds=total_duration)

        card_doc.planned_date = to_date
        card_doc.estimated_start_date_time = start_time
        card_doc.estimated_end_date_time = end_time
        card_doc.save(ignore_permissions=True)
        recalculate_sequence(workstation)
        return

    # --- CASE 2: Cards exist on to_date
    # Bound index to avoid out-of-range issues
    to_index = max(0, min(to_index, len(existing_cards)))

    if to_index == 0:
        if getdate(to_date) == getdate():
            start_time = get_datetime(now())
        else:
            start_time = get_datetime(f"{to_date} 00:00:00")
    else:
        # Card just above the insertion point
        above_card = frappe.get_doc(
            "Manufacturing Plan", existing_cards[to_index - 1].name)
        start_time = above_card.estimated_end_date_time

    end_time = add_to_date(start_time, seconds=total_duration)

    # --- Update current card
    card_doc.planned_date = to_date
    card_doc.estimated_start_date_time = start_time
    card_doc.estimated_end_date_time = end_time
    card_doc.save(ignore_permissions=True)

    # --- Shift all cards after the inserted card
    overlapping_cards = frappe.get_all(
        "Manufacturing Plan",
        filters={
            "planned_date": to_date,
            "workstation": workstation,
            "estimated_start_date_time": [">=", start_time],
            "name": ["!=", card_name],
        },
        fields=["name", "estimated_start_date_time",
                "estimated_end_date_time"],
        order_by="estimated_start_date_time asc"
    )

    for c in overlapping_cards:
        c_doc = frappe.get_doc("Manufacturing Plan", c.name)
        c_doc.estimated_start_date_time = add_to_date(
            c_doc.estimated_start_date_time, seconds=total_duration)
        c_doc.estimated_end_date_time = add_to_date(
            c_doc.estimated_end_date_time, seconds=total_duration)
        c_doc.save(ignore_permissions=True)

    recalculate_sequence(workstation)
    assign_sequence_by_workstation()


def recalculate_sequence(workstation):

    all_plans = frappe.db.sql("""
        SELECT
            name,
            estimated_start_date_time,
            estimated_end_date_time,
            sequence
        FROM
            `tabManufacturing Plan`
        WHERE
            workstation = %s
        ORDER BY
            estimated_start_date_time
    """, (workstation,), as_dict=True)

    seq = 1
    for plan in all_plans:
        frappe.db.set_value("Manufacturing Plan",
                            plan.get('name'), "sequence", seq)
        seq += 1


@frappe.whitelist()
def card_moved_up_down(card_name, new_index, workstation, planned_date, update_list=None):
    # Convert string to list if needed
    if isinstance(update_list, str):
        update_list = json.loads(update_list)

    if not update_list:
        return

    # Get current sequences of all cards in update_list
    rows = frappe.get_all(
        "Manufacturing Plan",
        filters={"name": ["in", update_list]},
        fields=["name", "sequence"]
    )

    if not rows:
        return

    seq_map = {row.name: row.sequence for row in rows}

    # Find the smallest sequence in this block (starting point)
    start_seq = min(seq_map.values())

    # Reassign sequences in the NEW visual order given by update_list
    # update_list is assumed to be top-to-bottom after the drag
    for offset, nm in enumerate(update_list):
        new_seq = start_seq + offset
        frappe.db.set_value("Manufacturing Plan", nm, "sequence", new_seq)

    update_estimated_date_time(planned_date, workstation)


def update_estimated_date_time(planned_date, workstation):
    """
    Recalculate estimated_start_date_time and estimated_end_date_time for all
    Manufacturing Plan records for the given planned_date and workstation,
    ordered by sequence (asc).
    """
    import frappe
    from datetime import datetime, time, timedelta
    from frappe.utils import getdate, get_datetime

    # Ensure planned_date is a date object
    if isinstance(planned_date, str):
        planned_date = getdate(planned_date)

    # Fetch plans including required fields
    all_plans = frappe.get_all(
        "Manufacturing Plan",
        fields=[
            "name",
            "estimated_start_date_time",
            "estimated_end_date_time",
            "total_job_duration",
            "sequence",
        ],
        filters={"planned_date": planned_date, "workstation": workstation, "status": [
            "NOT IN", ["Packing Completed", "Kiln Out"]], },
        order_by="sequence asc"
    )

    for idx, plan in enumerate(all_plans):

        # Determine current_start
        if idx == 0:
            # First plan starts at 00:00 of planned_date
            current_start = datetime.combine(planned_date, time.min)
        else:
            prev_plan = all_plans[idx - 1]
            prev_end = prev_plan.get("estimated_end_date_time")

            if prev_end:
                current_start = get_datetime(prev_end)
            else:
                current_start = datetime.combine(planned_date, time.min)

        # Duration
        try:
            duration_seconds = int(plan.get("total_job_duration") or 0)
        except (ValueError, TypeError):
            duration_seconds = 0

        end_time = current_start + timedelta(seconds=duration_seconds)

        doc = frappe.get_doc("Manufacturing Plan", plan["name"])
        doc.estimated_start_date_time = current_start
        doc.estimated_end_date_time = end_time
        doc.db_update()


def Update_estimated_date_time_per_day(planned_date):

    # --- FIX: convert planned_date string to date (supports both DD-MM-YYYY and YYYY-MM-DD) ---
    if isinstance(planned_date, str):
        try:
            # Try YYYY-MM-DD
            planned_date = datetime.strptime(planned_date, "%Y-%m-%d").date()
        except ValueError:
            # Fallback to DD-MM-YYYY
            planned_date = datetime.strptime(planned_date, "%d-%m-%Y").date()

    # Fetch plans
    all_cards = frappe.get_all(
        "Manufacturing Plan",
        fields=["name", "total_job_duration"],
        filters={"planned_date": planned_date},
        order_by="sequence asc"
    )

    current_start = datetime.combine(planned_date, datetime.min.time())
    timeline_output = []

    for card in all_cards:
        duration_minutes = int(card.get("total_job_duration") or 0)

        start_time = current_start
        end_time = start_time + timedelta(minutes=duration_minutes)

        frappe.db.set_value(
            "Manufacturing Plan",
            card["name"],
            {
                "estimated_start_date_time": start_time,
                "estimated_end_date_time": end_time
            }
        )

        timeline_output.append(
            f"{card['name']}({start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')})"
        )

        current_start = end_time


def normalize_date(date_str):
    """Ensure date is always parsed as YYYY-MM-DD."""
    try:
        # Try ISO first
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        # Try DMY fallback
        return datetime.strptime(date_str, "%d-%m-%Y").date()


@frappe.whitelist()
def remove_gap(workstation):
    """
    Make estimated_start_date_time and estimated_end_date_time continuous
    across all Manufacturing Plan records (status != 'Completed') ordered by sequence.

    First plan starts at today's date 00:00:00. total_job_duration is treated as seconds.
    """
    # fetch plans including name so we can update them
    all_plans = frappe.db.sql("""
        SELECT
            name,
            planned_date,
            total_job_duration,
            sequence,
            estimated_start_date_time,
            estimated_end_date_time
        FROM
            `tabManufacturing Plan`
        WHERE
            status NOT IN ( "Packing Completed", "Kiln Out")
            AND workstation = %s
        ORDER BY
            sequence ASC
    """, (workstation), as_dict=True)

    if not all_plans:
        return

    # Start from today's date at 00:00:00
    today = nowdate()  # 'YYYY-MM-DD'
    # get_datetime will produce a datetime from string "YYYY-MM-DD HH:MM:SS"
    current_start = get_datetime(now())
    count = 0

    for plan in all_plans:
        name = plan.get("name")
        # Normalize/parse total_job_duration to int seconds (tolerant of None, Decimal, str)
        raw_duration = plan.get("total_job_duration") or 0
        try:
            # handle Decimal or string
            duration_seconds = int(Decimal(raw_duration))
        except Exception:
            # fallback if parsing fails
            try:
                duration_seconds = int(float(raw_duration))
            except Exception:
                duration_seconds = 0

        # Compute end datetime
        current_end = current_start + timedelta(seconds=duration_seconds)

        # Only write if there's a change (optional small optimization)
        write_start = True
        write_end = True
        # compare as strings to avoid timezone-datetime object mismatches
        existing_start = plan.get("estimated_start_date_time")
        existing_end = plan.get("estimated_end_date_time")
        if existing_start:
            try:
                existing_start_dt = get_datetime(str(existing_start))
                if existing_start_dt == current_start:
                    write_start = False
            except Exception:
                write_start = True
        if existing_end:
            try:
                existing_end_dt = get_datetime(str(existing_end))
                if existing_end_dt == current_end:
                    write_end = False
            except Exception:
                write_end = True

        if plan.get('name') == 'MFP-00018':
            pass
            # Update db (use set_value so we don't load full doc)
        if write_start:
            frappe.db.set_value("Manufacturing Plan", name,
                                "estimated_start_date_time", current_start, update_modified=False)
            frappe.db.set_value(
                "Manufacturing Plan",
                name,
                "planned_date",
                current_start.date(),
                update_modified=False
            )
        if write_end:
            frappe.db.set_value("Manufacturing Plan", name,
                                "estimated_end_date_time", current_end, update_modified=False)

        # next plan starts where this one ended
        count += 1
        current_start = current_end

    # persist changes
    # frappe.db.commit()
    # return "Completed: estimated datetimes updated"


def update_estimated_date_time_full_workstation(workstation):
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
            "NOT IN", ["Packing Completed", "Kiln Out"]], },
        order_by="sequence asc"
    )

    if not all_plans:
        return  # nothing to do

    previous_end = None

    for idx, plan in enumerate(all_plans):
        doc = frappe.get_doc("Manufacturing Plan", plan["name"])
        if doc.status in ["Packing Completed", "Kiln Out"]:
            doc.sequence = 0
            doc.db_update()
            continue  # skip completed plans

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

            current_start = datetime.now() + timedelta(hours=5, minutes=30)

        # Compute duration in seconds defensively
        try:
            duration_seconds = int(plan.get("total_job_duration") or 0)
        except (ValueError, TypeError):
            duration_seconds = 0

        end_time = current_start + timedelta(seconds=duration_seconds)
        planned_date = current_start.date()

        # Update the document (db_update saves without explicit commit)
        doc.estimated_start_date_time = current_start
        doc.estimated_end_date_time = end_time
        doc.planned_date = planned_date
        doc.db_update()

        # Set previous_end for next iteration (use the saved doc's end)
        previous_end = doc.estimated_end_date_time


def remove_completed_from_sequence(workstation):
    frappe.db.sql("""
        UPDATE `tabManufacturing Plan`
        SET sequence = 0
        WHERE workstation = %s
          AND status IN ('Packing Completed', 'Kiln Out')
    """, (workstation,))


@frappe.whitelist()
def fix_workstation_time_and_sequence(workstation):
    try:
        remove_completed_from_sequence(workstation)
        remove_gap(workstation)
        update_estimated_date_time_full_workstation(workstation)
        assign_sequence_by_workstation()
        frappe.publish_realtime(
            event="reload_open_docs",
            message={"doctype": "Manufacturing Plan"}
        )
    except Exception as e:
        frappe.log_error(
            f"Error in fix_workstation_time_and_sequence: {str(e)}")


@frappe.whitelist()
def update_estimated_datetime_inverted(workstation=None):
    """
    Update estimated_start_date_time and estimated_end_date_time
    in inverted order for Manufacturing Plans having status
    Kiln Out or Packing Completed.
    """

    if not workstation:
        frappe.throw("Workstation is required")

    # 1️⃣ Fetch plans in inverted order (last first)
    plans = frappe.get_all(
        "Manufacturing Plan",
        filters={
            "workstation": workstation,
            "status": ["in", ["Kiln Out", "Packing Completed"]],
        },
        fields=[
            "name",
            "estimated_start_date_time",
            "estimated_end_date_time",
            "total_job_duration",  # in minutes
        ],
        order_by="estimated_end_date_time desc",
    )

    if not plans:
        return "No records found"

    previous_start_time = get_datetime("2025-12-12 00:00:00")

    for i, row in enumerate(plans):
        doc = frappe.get_doc("Manufacturing Plan", row.name)

        duration_minutes = flt(doc.total_job_duration or 0)
        if duration_minutes <= 0:
            continue

        duration = timedelta(minutes=duration_minutes)

        # 2️⃣ First record → keep end time as-is
        if i == 0:
            if not doc.estimated_end_date_time:
                continue

            end_time = get_datetime(doc.estimated_end_date_time)
            start_time = end_time - duration

        # 3️⃣ Subsequent records → chain backwards
        else:
            end_time = previous_start_time
            start_time = end_time - duration

        # 4️⃣ Safety check (avoid inverted datetime)
        if start_time >= end_time:
            frappe.log_error(
                f"Inverted datetime prevented for {doc.name}",
                "Manufacturing Plan Time Fix",
            )
            continue

        # 5️⃣ Update document
        doc.db_set("estimated_start_date_time", start_time)
        doc.db_set("estimated_end_date_time", end_time)
        doc.db_set("planned_date", start_time.date())

        previous_start_time = start_time

    frappe.db.commit()
    return "Estimated datetime updated successfully"
