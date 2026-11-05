# Manufacturing Planning & Scheduling Guide
### Ceramic Production & Workstation Planning Dashboard (`manufacturing-plan-d`)
**Client & Operational User Manual — Millennium Tiles**

---

## 1. Executive Summary

In ceramic tile manufacturing, the kiln and digital printing lines are continuous, capital-intensive assets. Shutting down or leaving a kiln idle causes massive energy loss, temperature fluctuations, and delayed customer deliveries.

The **Manufacturing Plan** module and the **Manufacturing Plan Dashboard (`manufacturing-plan-d`)** provide Millennium Tiles with an automated, visual production scheduling system designed to:
- **Keep Kilns Continuously Loaded**: Ensure zero idle gaps between consecutive production runs.
- **Accurately Forecast Completion Times**: Calculate realistic production runtimes based on kiln speed and specific tile sizes.
- **Provide Visual Shop Floor Control**: Allow production managers to reorder batches and change dates using an intuitive drag-and-drop calendar board.
- **Connect Sales Orders to Machine Reality**: Give sales and dispatch teams reliable production dates.

---

## 2. Key Terms & Concepts

| Term | What it Means for Your Factory |
| :--- | :--- |
| **Manufacturing Plan** | A scheduled production batch for a specific tile item, linked directly to pending Sales Orders. |
| **Workstation** | A designated production line or kiln (e.g., Kiln 1, Digital Line 2). |
| **Time per Unit** | The exact time (in seconds/minutes) required to produce 1 box or unit of a tile design on a specific machine. |
| **Total Job Duration** | The total running time required to manufacture the full planned quantity. |
| **Sequence** | The physical order (Batch 1, Batch 2, Batch 3...) in which items enter the machine. |
| **Estimated Start Time** | When the batch is scheduled to begin entering the line. |
| **Estimated End Time** | When the last box of the batch is projected to exit the kiln/packing line. |
| **Planned Date** | The calendar date on which the batch runs. |

---

## 3. How Production Time is Calculated

The system calculates production timing automatically in three simple, logical steps:

```
[ Step 1: Unit Speed ]          [ Step 2: Total Duration ]        [ Step 3: Schedule Chaining ]
Workstation Speed & Tile Size   ───> Total Planned Boxes   ───> Batch 1 Ends = Batch 2 Starts
= Time per Box (e.g. 1.2 sec)        × Time per Box             (Zero Machine Idle Time)
                                     = Total Job Duration
```

### Step 1: Determining the Machine Speed (`Time per Unit`)
Not all tiles run at the same speed. Larger slabs (e.g., 600x1200 mm) run at different cycle speeds than standard floor or wall tiles (e.g., 300x600 mm).

The system determines unit speed using:
1. **Item Group Capacity Table**: The pre-configured speed for that tile size on the selected workstation.
2. **Standard Machine Speed Formula (Fallback)**: If a customized rate is not set, the system calculates speed based on:
   - **Kiln Cycle Speed**: The mechanical throughput of the line.
   - **Standard Daily Capacity**: The nominal daily box target.
   - **Buffer Margin (%)**: A safety allowance percentage (e.g., 5% or 10%) added to account for minor operator adjustments, thermal changes, or roller adjustments.

---

### Step 2: Calculating Total Run Duration (`Total Job Duration`)
Once the unit speed is known, the total duration for the entire batch is computed:

$$\textbf{Total Job Duration} = \textbf{Total Planned Quantity (Boxes)} \times \textbf{Time per Box}$$

*Example:*
- **Planned Quantity**: 5,000 Boxes
- **Production Speed**: 1.2 seconds per box
- **Total Duration**: $5,000 \times 1.2 = 6,000 \text{ seconds}$ (1 Hour, 40 Minutes).

---

### Step 3: Continuous Chaining (Zero Gap Scheduling)
Kilns must never sit empty. The system automatically links batches end-to-end:
- **Batch 1 (First in Queue)**: Starts at the scheduled start time (or right now). Runs until its calculated end time.
- **Batch 2 (Next in Queue)**: Its start time is **automatically locked** to the exact second Batch 1 finishes.
- **Batch 3**: Starts immediately when Batch 2 finishes.

If a batch takes 6 hours and finishes at 4:30 PM, the next batch in line automatically updates its start time to 4:30 PM. There are no manual calculations required by planners.

---

### Step 4: Real-Time Machine Status Adjustments
As jobs progress on the factory floor, the schedule automatically adapts:

- **When a batch starts (`Running (digital)`)**: The actual start time is locked to the current clock time, and all subsequent jobs are automatically recalculated from that live timestamp.
- **When a batch completes (`Kiln Out` / `Packing Completed`)**: The batch is marked complete, removed from the active queue, and the next waiting batch moves to the front of the line.

---

### Step 5: Automated Midnight Rollover
If production runs longer than expected or a batch was delayed during the day:
- Every night at **midnight (12:00 AM)**, the system reviews all uncompleted batches from previous dates.
- It automatically rolls them forward to start sequentially from today, ensuring that overdue batches never get lost in past calendar dates.

---

## 4. Using the Manufacturing Plan Dashboard (`manufacturing-plan-d`)

The **Manufacturing Plan Dashboard** is the central visual control center for plant managers, production supervisors, and kiln in-charges.

### Accessing the Dashboard
Navigate to: **Ceramic Module** $\rightarrow$ **Manufacturing Plan Dashboard** (`/app/manufacturing-plan-d`).

---

### Dashboard Features & Layout

```
+----------------------------------------------------------------------------------------------------+
|  Workstation: [ Kiln Line 1  ▼ ]    Start Date: [ 2026-11-05 📅 ]    [ < Prev ] [ Next > ] [ 🔄 ]  |
+----------------------------------------------------------------------------------------------------+
|   TODAY (Nov 05)      |     Nov 06           |     Nov 07           |     Nov 08           | ... |
+-----------------------+----------------------+----------------------+----------------------+-----+
| [ Batch MFP-00101 ]   | [ Batch MFP-00103 ]  | [ Batch MFP-00105 ]  |                      |     |
| Item: Royal Statuario | Item: Marquina Black | Item: Armani Grey    |                      |     |
| Qty: 3,200 Boxes      | Qty: 5,000 Boxes     | Qty: 4,500 Boxes     |                      |     |
| Status: Running       | Status: Planned      | Status: Planned      |                      |     |
| ────────────────────  |                      |                      |                      |     |
| [ Batch MFP-00102 ]   | [ Batch MFP-00104 ]  |                      |                      |     |
| Item: Carrara White   | Item: Crema Marfil   |                      |                      |     |
| Qty: 2,800 Boxes      | Qty: 3,000 Boxes     |                      |                      |     |
| Status: Planned       | Status: Planned      |                      |                      |     |
+-----------------------+----------------------+----------------------+----------------------+-----+
```

#### 1. Header Filters & Controls
- **Workstation Dropdown**: Switch between different production lines or kilns.
- **Start Date Selector**: Pick any calendar date to view upcoming production schedules.
- **Navigation Buttons**: Quick-jump forward or backward day-by-day.
- **Refresh Button**: Instantly refresh the board with live machine updates.

#### 2. Visual Multi-Day Calendar
- Each vertical column represents a production date.
- Today’s column is clearly highlighted with an accent banner.
- Batches are displayed as visual cards stacked top-to-bottom in the exact order they will run.

#### 3. Reading a Batch Card
Each card gives machine operators immediate, high-priority information:
- **Item Code & Tile Name**: What tile is being manufactured.
- **Status Pill**: Color-coded production stage:
  - 🔵 **Blue (`Running (digital)`)**: Currently printing or firing.
  - 🟡 **Yellow (`Sampling`)**: Pre-production trial in progress.
  - 🟠 **Orange (`Matching Completed`)**: Shade and glaze match verified.
  - ⚪ **Grey (`Planned`)**: Waiting in line.
  - 🟢 **Green (`Kiln Out` / `Packing Completed`)**: Firing/packing finished.
  - 🔴 **Red (`On Hold`)**: Paused by supervisor.
- **Total Planned Qty**: Total quantity scheduled.
- **Color Accent**: Cards are subtly color-coded by tile category so operators can spot size and glaze changeovers at a glance.

---

### Interactive Operations on the Dashboard

#### Action A: Rescheduling Batches (Drag and Drop Between Dates)
- **How to do it**: Simply click and drag a card from one day column to another (e.g., from Tuesday to Thursday).
- **What the system does automatically**:
  1. Moves the batch to the target day.
  2. Recalculates its start time based on the batches ahead of it.
  3. **Cascades all subsequent batches forward**, ensuring no jobs overlap and no machine capacity is double-booked.

#### Action B: Changing Priority (Drag and Drop Within the Same Day)
- **How to do it**: Drag an urgent batch above other cards in the same date column.
- **What the system does automatically**:
  1. Re-orders the batch sequence (e.g., moves from 3rd to 1st).
  2. Recalculates the start time so the priority batch runs first.
  3. Automatically pushes following batches back by the exact duration of the priority batch.

#### Action C: Viewing Full Batch & Packaging Details
- Click directly on any batch card to open the **Batch Detail Window**.
- **Inspection View**:
  - Exact **Start Date and Time**.
  - Total Planned Quantity & Excess Percentage Allowed.
  - **Design & Master Remarks** (File name, random face count).
  - **Glaze & Body Parameters** (Body weight, thickness, back-side logo).
  - **Packing Summary Table**: Breakdown of box packaging, pieces per box, side printing specifications, and associated customer Sales Orders.
  - **Quick Edit**: Supervisors can update the live status directly from this window without navigating away.

---

## 5. Where This Information is Used Across Millennium Tiles

| Department | How They Use Manufacturing Plan Time | Key Benefit |
| :--- | :--- | :--- |
| **Plant Management & In-Charge** | Monitors line throughput, identifies upcoming idle slots, balances capacity between lines. | Maximizes kiln efficiency and reduces energy waste. |
| **Kiln & Digital Operators** | Checks exact start time for the next tile design; prepares glaze, body, and digital print files ahead of time. | Eliminates line stoppages between design changeovers. |
| **Packaging & Sorting Floor** | Views the **Packing Summary** table to ready specific cartons, boxes, and side printing plates. | Ensures correct packaging materials are staged before tiles exit the kiln. |
| **Sales & Dispatch Team** | Views real-time estimated completion dates directly from linked Sales Orders. | Provides clients with reliable delivery commitments based on actual machine queues. |

---

## 6. Frequently Asked Questions (FAQ)

### Q1: What happens if an urgent sales order comes in?
> **Answer**: You can create a new Manufacturing Plan and assign it high priority, or drag its card to the top of today's column on the dashboard. The system automatically shifts all lower-priority jobs forward in time, so no schedules overlap.

### Q2: What happens if we increase or decrease the Kiln Cycle Speed?
> **Answer**: Updating the machine speed on the **Workstation** master automatically updates the unit time for all active batches on that line and re-projects completion times across the calendar.

### Q3: Why does dragging one card move the dates of other cards?
> **Answer**: Because a kiln operates as a single, continuous line. If a batch is inserted or lengthened, the jobs queued behind it cannot physically enter the kiln until the preceding batch finishes. The system prevents unrealistic overlapping schedules.

### Q4: Does the system handle jobs that run across midnight?
> **Answer**: Yes. If a 10-hour batch begins at 8:00 PM, the system calculates that it will run until 6:00 AM the following morning. The subsequent batch is automatically scheduled to begin at 6:00 AM on that next day.
