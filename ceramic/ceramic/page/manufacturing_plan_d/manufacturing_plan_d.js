frappe.pages["manufacturing-plan-d"].on_page_load = function (wrapper) {
  var page = frappe.ui.make_app_page({
    parent: wrapper,
    title: "Manufacturing Plan Dashboard",
    single_column: true,
  });

  page.main.html(`
    <div class="p-4">
      <!-- Header -->
      <div style="display:flex; align-items:flex-end; justify-content:space-between; margin-bottom:16px;">

        <!-- Left: Filters -->
        <div id="field-area" style="display:flex; gap:16px; align-items:flex-end; flex-wrap:wrap;"></div>

        <!-- Right: Actions -->
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:8px;">
          <button class="btn btn-default btn-sm" id="btn-prev" title="Previous"
            style="min-width:34px; height:34px; padding:0; display:inline-flex; align-items:center; justify-content:center;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="15 18 9 12 15 6"></polyline>
            </svg>
          </button>

          <button class="btn btn-default btn-sm" id="btn-next" title="Next"
            style="min-width:34px; height:34px; padding:0; display:inline-flex; align-items:center; justify-content:center;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="9 18 15 12 9 6"></polyline>
            </svg>
          </button>

          <div style="width:16px;"></div>

          <button class="btn btn-primary btn-sm" id="btn-refresh" title="Refresh"
            style="min-width:34px; height:34px; padding:0; display:inline-flex; align-items:center; justify-content:center;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 12a9 9 0 1 1-3-6.7"></path>
              <polyline points="21 3 21 9 15 9"></polyline>
            </svg>
          </button>
        </div>
      </div>

      <!-- Kanban -->
      <div id="kanban-wrapper">
        <div id="kanban-container" class="p-4 bg-white rounded shadow-sm">
          <div class="text-muted">Select the Workstation.</div>
        </div>
      </div>
    </div>
  `);

  page.main.append(`
    <style>

/* ===== Highlighted date row ===== */
#kanban-container .calendar-header {
  background: #1f2937;                 /* dark slate */
  color: #ffffff;
  font-weight: 700;
  font-size: 14px;
  letter-spacing: 0.5px;
  border-bottom: 3px solid #4f46e5;    /* accent line */
  box-shadow: 0 3px 8px rgba(0,0,0,0.15);
}

#kanban-container .calendar-header div {
  padding: 14px 0;
  border-right: 1px solid rgba(255,255,255,0.15);
}
#kanban-container .calendar-header div:last-child { border-right: none; }

/* Today's column header */
#kanban-container .calendar-header div.is-today {
  background: #4f46e5;
  color: #ffffff;
}

/* Subtle tint on today's column body */
.calendar-cell.is-today { background: rgba(79, 70, 229, 0.06); }


      #kanban-wrapper {
        height: calc(100vh - 140px);
        overflow-y: auto;
        overflow-x: hidden;
      }
      #kanban-container { overflow: visible !important; }

      /* Filters must sit above the sticky header so the dropdown isn't hidden */
      #field-area { position: relative; z-index: 100; }
      #field-area .awesomplete > ul { z-index: 1100; }

      .calendar-header {
        position: sticky;
        top: 0;
        z-index: 2;              /* was 20 */
        background: #f8f9fb;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06);
      }
    </style>
  `);


  const field_area = $("#field-area").addClass("flex flex-wrap gap-4");

  // frappe.db.get_value("Item", doc.item_code, "item_design", function (res) {
  //   const item_design = res?.item_design || "-";
  //   const item_group = doc.item_group || "-";

  //   d.$wrapper
  //     .find("#item-design-header")
  //     .text(`${item_design} [${item_group}]`);
  // });

  const workstation_field = frappe.ui.form.make_control({
    parent: $('<div class="w-1/3 min-w-[250px] p-2"></div>').appendTo("#field-area"),
    df: {
      fieldtype: "Link",
      fieldname: "workstation",
      label: "Workstation",
      options: "Workstation",
      reqd: 1,
    },
  });

  workstation_field.make_input();

  // Part A: Link Query Filter
  workstation_field.get_query = () => {
    return {
      query: "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.get_workstations_by_company",
    };
  };

  // Part B: Fetch and Set Default
  frappe.call({
    method: "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.get_workstations_by_company",
    args: {
      txt: "" // Pass empty string to get all allowed workstations
    },
    callback: function (r) {
      if (r.message && r.message.length === 1) {
        // result is usually [['Workstation Name']]
        let value = Array.isArray(r.message[0]) ? r.message[0][0] : r.message[0];
        workstation_field.set_value(value);
        workstation_field.refresh();
        let start_date = start_date_field.get_value();
        load_dashboard_data(page, value, start_date);
      }
    }
  });

  workstation_field.refresh();

  // ✅ Refresh button → reload dashboard data
  $("#btn-refresh").on("click", function () {
    refresh_dashboard();
  });

  // ⬅ Previous button
  $("#btn-prev").on("click", function () {
    const workstation = workstation_field.get_value();
    if (!workstation) return; // must have workstation

    let start_date = start_date_field.get_value();

    // ✅ If no start_date, use today's date
    let dateObj;
    if (start_date) {
      dateObj = frappe.datetime.str_to_obj(start_date);
    } else {
      dateObj = frappe.datetime.now_date
        ? frappe.datetime.str_to_obj(frappe.datetime.now_date())
        : new Date();
    }

    // Safety check
    if (!(dateObj instanceof Date) || isNaN(dateObj)) {
      console.warn("Invalid start date");
      return;
    }

    // ⬅ Move backward by 1 day
    dateObj.setDate(dateObj.getDate() - 1);

    // Format back to yyyy-mm-dd
    const new_start_date = frappe.datetime.obj_to_str(dateObj);

    // Update field value (UI + internal state)
    start_date_field.set_value(new_start_date);

    // Reload dashboard with new date
    load_dashboard_data(page, workstation, new_start_date);
  });

  // ➡ Next button
  $("#btn-next").on("click", function () {
    const workstation = workstation_field.get_value();
    if (!workstation) return; // must have workstation

    let start_date = start_date_field.get_value();

    // ✅ If no start_date, use today's date
    let dateObj;
    if (start_date) {
      dateObj = frappe.datetime.str_to_obj(start_date);
    } else {
      dateObj = frappe.datetime.now_date
        ? frappe.datetime.str_to_obj(frappe.datetime.now_date())
        : new Date();
    }

    // Safety check
    if (!(dateObj instanceof Date) || isNaN(dateObj)) {
      console.warn("Invalid start date");
      return;
    }

    // ➡ Move forward by 1 day
    dateObj.setDate(dateObj.getDate() + 1);

    // Format back to yyyy-mm-dd
    const new_start_date = frappe.datetime.obj_to_str(dateObj);

    // Update field value (UI + internal state)
    start_date_field.set_value(new_start_date);

    // Reload dashboard with new date
    load_dashboard_data(page, workstation, new_start_date);
  });

  // Start Date field
  const start_date_field = frappe.ui.form.make_control({
    parent: $('<div class="w-1/3 min-w-[250px] p-2"></div>').appendTo(
      "#field-area"
    ),
    df: {
      fieldtype: "Date",
      fieldname: "start_date",
      label: "Start Date",
    },
  });
  start_date_field.make_input();
  start_date_field.refresh();

  // local cache to re-render on resize
  let last_dashboard_data = null;
  let last_start_date_value = null;
  let last_wrapper = null;

  // Debounce helper
  function debounce(fn, wait = 150) {
    let t;
    return function () {
      clearTimeout(t);
      const args = arguments;
      t = setTimeout(() => fn.apply(this, args), wait);
    };
  }

  // Determine visible columns (3-7) from available width
  function getVisibleColumns() {
    // Use the wrapper width if available, otherwise window width
    const container = document.querySelector("#kanban-wrapper");
    const width = container ? container.clientWidth : window.innerWidth;
    // Heuristic: aim ~220px per column; adjust as needed
    const approxColWidth = 220;
    let cols = Math.floor(width / approxColWidth);
    if (cols < 3) cols = 3;
    if (cols > 7) cols = 7;
    return cols;
  }

  // ✅ Function to trigger dashboard reload
  function refresh_dashboard() {
    const workstation = workstation_field.get_value();
    const start_date = start_date_field.get_value();

    if (workstation) {
      load_dashboard_data(page, workstation, start_date);
    }
  }

  // ✅ Event listeners for workstation field
  workstation_field.$input.on(
    "change blur awesomplete-selectcomplete",
    function () {
      refresh_dashboard();
    }
  );

  // ✅ Event listeners for start date field
  start_date_field.$input.on(
    "change blur awesomplete-selectcomplete",
    function () {
      refresh_dashboard();
    }
  );

  // ✅ Auto-load if value already exists
  if (workstation_field.get_value()) {
    refresh_dashboard();
  }


  function load_dashboard_data(
    page,
    workstation = null,
    start_date_value = null
  ) {
    const $wrapper = page.main.find("#kanban-wrapper");
    last_wrapper = $wrapper; // store for resize re-render

    // Add styling (kept your styles)
    if (!$wrapper.data("kanban-styles-added")) {
      $wrapper.append(`
        <style>
        
          :root {
            --bg-main: #f8f9fa;
            --bg-card: #ffffff;
            --bg-column: #f9fafb;
            --bg-hover: #eef2ff;

            --border-color: #e9ecef;
            --text-main: #212529;
            --text-muted: #6c757d;

            --shadow-sm: 0 1px 2px rgba(0,0,0,0.04);
            --shadow-lg: 0 4px 8px rgba(0,0,0,0.08);
          }

          [data-theme="dark"] {
            --bg-main: #1e1f22;
            --bg-card: #2b2d31;
            --bg-column: #26282c;
            --bg-hover: #32343a;

            --border-color: #3a3d42;
            --text-main: #e4e6eb;
            --text-muted: #a1a1aa;

            --shadow-sm: none;
            --shadow-lg: none;
          }


          /* ===== Overall Layout ===== */
          #kanban-container {
            display: flex;
            flex-direction: column;
            gap: 0;
            width: 100%;
            background: var(--bg-main);
            border-radius: 12px;
            overflow: hidden;
          }
          .p {font-size: 14px;}
          .kanban-header { display: grid; background: var(--bg-card); padding: 16px 0; font-weight: 600; border-bottom: 2px solid var(--border-color); text-align: center; font-size: 14px; border-color: var(--border-color);}
          .header-cell { padding: 8px; border-right: 1px solid var(--border-color); }
          .kanban-row { display: grid; background: var(--bg-card); border-bottom: 1px solid var(--border-color); min-height: 120px; border-color: var(--border-color);}
          .workstation-label { background: var(--bg-card); border-right: 1px solid var(--border-color); font-weight: 600; font-size: 14px; padding: 16px 8px; text-align: center; color: var(--text-main); display:flex; align-items:center; justify-content:center; border-color: var(--border-color);}
          .kanban-column { background: var(--bg-column); min-height: 120px; padding: 12px; display:flex; flex-direction:column; align-items:stretch; border-right:1px solid var(--border-color); transition:background .2s ease; }
          .kanban-column:last-child { border-right:none; }
          .kanban-column.drag-over { background:#e6f2ff; border:2px dashed #007bff; }
          .kanban-card {
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 6px 8px;          /* ⬅ smaller padding */
            margin-bottom: 6px;        /* ⬅ less gap */
            font-size: 12px;           /* ⬅ smaller text */
            box-shadow: var(--shadow-sm);
            color: var(--text-main);
          }
          .kanban-card:hover { background: var(--bg-hover); box-shadow: var(--shadow-lg); transform: translateY(-2px); }
          .kanban-card .card-title {
            font-weight: 600;
            font-size: 12px;
            margin-bottom: 2px;        /* ⬅ tighter */
          }
          .kanban-card .card-detail {
            font-size: 11px;
            margin-bottom: 1px;        /* ⬅ tighter */
            line-height: 1.2;
          }
          .status-pill { display:inline-block; padding:2px 6px; border-radius:12px; font-size:11px; font-weight:600; color:white; margin-top:4px; }
          /* ===== Status Pills (Frappe-style) ===== */
          .status-planned {
            color: #212529;
          }
          .status-sampling {
            background-color: #ffe082; /* cyan */
            color: #212529;
          }
          .status-matching-completed {
            background-color:  #fd7e14;  /* blue */
          }
          .status-running-on-line {
            background-color: #007bff; /* orange */
          }
          .status-packing-started {
            background-color:  #28a745;  /* light amber */
            
          }
          .status-completed {
            background-color: #28a745; /* green */
          }
          .status-on-hold {
            background-color: #FF3838; /* green */
          }
          .production-type{
            background-color: #85409D; /* purple */
          }
          .empty-column { color: var(--text-muted); font-size:12px; text-align:center; padding:20px; font-style:italic; }
          /* calendar specific */
          .calendar-header { display:grid; background:#f8f9fb; text-align:center; font-weight:600; border-bottom:1px solid #e0e0e0; color:#555; }
          .calendar-header div { padding:10px 0; }
          .calendar-grid { display:grid; border-left:1px solid var(--border-color); border-top:1px solid var(--border-color); }
          .calendar-cell { border-right:1px solid var(--border-color); border-bottom:1px solid var(--border-color); min-height:500px; padding:6px; vertical-align:top; overflow-y:auto; background: var(--bg-card); border-color: var(--border-color); }
          .calendar-date { font-size:13px; color: var(--text-muted); font-weight:500; margin-bottom:4px; }
        </style>
        `);
      $wrapper.data("kanban-styles-added", true);
    }

    let start_date_value_obj = null;
    try {
      const raw_date = start_date_value || start_date_field?.get_value?.();
      if (raw_date) {
        const parsed_date = frappe.datetime.str_to_obj(raw_date);
        if (parsed_date instanceof Date && !isNaN(parsed_date)) {
          start_date_value_obj = parsed_date;
        }
      }
    } catch (e) {
      console.warn("Invalid start_date value:", e);
      start_date_value_obj = null;
    }

    // decide date to compare
    let filter_date = start_date_value_obj
      ? start_date_value_obj
      : frappe.datetime.get_today();

    // build filters object
    let filters = {
      planned_date: [">=", start_date_value_obj || frappe.datetime.get_today()]
    };

    // add workstation filter if exists
    if (workstation) {
      filters.workstation = workstation;
    }

    // Fetch data from Manufacturing Plan
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "Manufacturing Plan",
        filters: filters,
        fields: [
          "name",
          "workstation",
          "planned_date",
          "status",
          "item_code",
          "item_group",
          "total_planned_qty",
          "total_job_duration",
          "estimated_end_date_time",
          "estimated_start_date_time",
          "sequence",
          "production_type",
          "excess_qty_allowed",
          "additional_qty",
          "design_remark",
          "glaze_and_body_remark",
          "remark",
          "packing_and_sorting_remark",
        ],
        limit_page_length: 500,
      },
      callback(r) {
        console.log("Fetched Manufacturing Plans:", r.message); // Debug log
        if (!r.message || !r.message.length) {
          $wrapper
            .find("#kanban-container")
            .html(
              "<div class='text-muted' style='padding: 20px;'>No manufacturing plans found</div>"
            );
          last_dashboard_data = [];
          last_start_date_value = start_date_value_obj;
          return;
        }
        last_dashboard_data = r.message;
        last_start_date_value = start_date_value_obj;
        render_kanban($wrapper, r.message, start_date_value_obj);
      },
    });
  }

  // Re-render on resize (debounced)
  window.addEventListener(
    "resize",
    debounce(function () {
      // only re-render if we have data
      if (last_dashboard_data && last_wrapper) {
        render_kanban(last_wrapper, last_dashboard_data, last_start_date_value);
      }
    }, 180)
  );

  function render_kanban($wrapper, data, start_date_value = null) {
    // how many columns to show
    const visibleColumns = getVisibleColumns();

    // Build the sequence of days starting at start_date (or today)
    const startDate = start_date_value || new Date();
    const all_dates = [];
    for (let i = 0; i < visibleColumns; i++) {
      const dateObj = new Date(startDate);
      dateObj.setDate(startDate.getDate() + i);
      const formatted = frappe.format(dateObj, { fieldtype: "Date" });
      all_dates.push({ obj: dateObj, formatted });
    }

    // Group data by planned_date — initialize keys for visible columns
    const grouped = {};
    all_dates.forEach(({ formatted }) => (grouped[formatted] = []));

    const todayFormatted = frappe.format(new Date(), { fieldtype: "Date" });

    data.forEach((d) => {
      let date = d.planned_date
        ? frappe.format(d.planned_date, { fieldtype: "Date" })
        : todayFormatted;
      // If the plan's date is within our visible window, put it there.
      if (grouped[date]) {
        grouped[date].push(d);
      } else {
        // optional: ignore plans outside the visible window
      }
    });

    Object.keys(grouped).forEach((date) => {
      grouped[date].sort((a, b) => {
        const s1 = a.sequence ?? 0;
        const s2 = b.sequence ?? 0;
        return s1 - s2;
      });
    });
    // Grid template based on visibleColumns
    const gridTemplateColumns = `repeat(${visibleColumns}, 1fr)`;

    // Insert calendar header & grid HTML
    const weekDays = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

    const headerHtml = all_dates
      .map(({ obj }) => {
        const dayName = weekDays[obj.getDay()];
        const label = `${dayName}, ${obj.toLocaleDateString("en-US", {
          month: "short",
          day: "numeric",
        })}`;
        return `<div>${label}</div>`;
      })
      .join("");

    let html = `<div class="calendar-header" style="grid-template-columns: ${gridTemplateColumns};">${headerHtml}</div><div class="calendar-grid" style="grid-template-columns: ${gridTemplateColumns};">`;

    all_dates.forEach(({ obj, formatted }) => {
      const dayNum = obj.getDate();
      const cards = grouped[formatted];

      html += `
        <div class="calendar-cell" data-date="${formatted}">
          <div class="calendar-date">${dayNum}</div>
          ${cards && cards.length
          ? cards.map(card_html).join("")
          : '<div class="empty-column">No plans</div>'
        }
        </div>
      `;
    });

    html += `</div>`; // end .calendar-grid

    $wrapper.find("#kanban-container").html(html);
    enable_drag_and_drop($wrapper);
  }

  function getStatusClass(status) {
    const map = {
      "Planned": "status-planned",
      "Sampling": "status-sampling",
      "Matching Completed": "status-matching-completed",
      "Running (digital)": "status-running-on-line",
      "Kiln Out": "status-packing-started",
      "Packing Completed": "status-completed",
      "On Hold": "status-on-hold",
    };

    return map[status] || "status-planned";
  }

  // Color pool (will shrink as colors are used)
  const availableColors = [
    "#f4f6ff", "#e3f2fd", "#e8f5e9", "#fff3e0", "#fce4ec",
    "#ede7f6", "#e0f7fa", "#f1f8e9", "#fffde7", "#eceff1",
    "#fbe9e7", "#e1f5fe", "#f9fbe7", "#dcedc8", "#e0f2f1",
    "#fff8e1", "#f3e5f5", "#e8eaf6", "#b2ebf2", "#c8e6c9"
  ];

  // Dictionary: string -> color
  const stringColorDict = {};


  function card_html(doc) {
    let statusClass = getStatusClass(doc.status);

    function stringToColor(str) {
      if (!str) return "#f4f6ff";

      // If already assigned → return same color
      if (stringColorDict[str]) {
        return stringColorDict[str];
      }

      // If no colors left → fallback
      if (availableColors.length === 0) {
        return "#f4f6ff"; // or any default
      }

      // Pop a color and assign
      const color = availableColors.pop();

      stringColorDict[str] = color;
      return color;
    }


    const cardColor = stringToColor(doc.item_group || "");

    const formatDateTime = (dt) => {
      if (!dt) return "-";
      const date = new Date(dt);
      return date.toLocaleString();
    };

    return `
      <div class="kanban-card" 
          draggable="true" 
          data-name="${doc.name}"
          data-workstation="${doc.workstation || ""}"
          style="background-color:${cardColor};">
        <div class="card-title">${doc.item_code || "(No Item Code)"}</div>
        <div class="card-detail">
          <span class="status-pill ${statusClass}">${doc.status || "-"}</span>
        </div>
        <div class="card-detail hidden"><b>Item Group:</b> ${doc.item_group || "-"
      }</div>
        <div class="card-detail"
            style="display:flex !important;
                    justify-content:space-between;
                    align-items:center;
                    width:100%;">

          <span style="text-align:left;">
            <b>Qty:</b> ${doc.total_planned_qty || "-"}
          </span>

         ${doc.production_type ? `
          <span class="status-pill production-type"
                style="text-align:right; font-weight:500;">
            ${doc.production_type}
          </span>
        ` : ""}

        </div>
        <div class="card-detail hidden"><b>Estimated Start:</b> ${formatDateTime(
        doc.estimated_start_date_time
      )}</div>
        <div class="card-detail hidden"><b>Estimated End:</b> ${formatDateTime(
        doc.estimated_end_date_time
      )}</div>
      </div>
    `;
  }

  function enable_drag_and_drop($wrapper) {
    let dragData = {};

    // === Open dialog on card click ===
    $wrapper.on("click", ".kanban-card", function (e) {
      e.preventDefault();
      e.stopImmediatePropagation();

      const cardName = $(this).data("name");
      if (!cardName) return;

      frappe.call({
        method: "frappe.client.get",
        args: {
          doctype: "Manufacturing Plan",
          name: cardName,
        },
        callback: function (r) {
          if (!r.message) {
            frappe.msgprint("Could not fetch Manufacturing Plan details.");
            return;
          }

          const doc = r.message;

          // 🔹 Dialog WITHOUT title
          const d = new frappe.ui.Dialog({
            title: "",
            size: "extra-large",
          });


          // =======================
          // HTML CONTENT
          // =======================
          let html = `
    <!-- 🔹 CUSTOM HEADER -->
    <div style="
      display:flex;
      justify-content:space-between;
      align-items:center;
      padding:12px 16px;
      border-bottom:1px solid #e5e7eb;
      margin:-15px -15px 16px -15px;
      background:#f9fafb;
    ">

    <div id="item-design-header"
           style="font-size:14px; font-weight:600;">
        Loading...
      </div>

    <div style="
        font-size:12px;
        font-weight:600;
        padding:4px 12px;
        border-radius:12px;
        background:#e5e7eb;
      ">
        ${editableRow("Status", doc.status || "-", "status", "select", [
            "Planned",
            "Sampling",
            "Matching Completed",
            "Running (digital)",
            "Kiln Out",
            "Packing Completed",
          ])} 
      </div>
    </div>

      <div style="padding:1px; font-size:13px;">
        <div style="
              display:flex;
              justify-content:space-between;
              align-items:center;
              width:100%;
            ">
          <div style="font-size: 15px;">
            <b>Production Type: </b> ${doc.production_type ?? "-"}
          </div>

          <div style="font-size: 15px;">
            <b>Start Time : </b>${doc.estimated_start_date_time
              ? frappe.format(doc.estimated_start_date_time, {
                fieldtype: "Datetime",
              })
              : "-"
            }
          </div>
        </div>
      </div>


          <hr>

      <div style="
        display:grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px 48px;
        align-items: start;
      ">

        <div>
            <div style="margin-bottom: 10px;"><b>Total Planned Qty: </b> ${doc.total_planned_qty ?? "-"}</div>
            <div style="margin-bottom: 20px;"><b>Excess Qty Allowed: </b> ${doc.excess_qty_allowed ?? "-"}</div>
            <div style="margin-bottom: 20px;" class = hidden><b>Additional Qty: </b> ${doc.additional_qty ?? "-"}</div>
            
            <label style="font-weight: bold; display: block; margin-bottom: 5px;">Design Remark:</label>
            <textarea readonly style="width: 100%; height: 100px; padding: 8px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; font-family: inherit; resize: vertical;">${doc.design_remark || ''}</textarea>

            <div style="margin-bottom: 10px;">${editableRow("Digital Box Status", doc.digital_box_status || "-", "digital_box_status", "select", ["", "Running", "On Hold", "Completed"])}</div>
            <div style="margin-bottom: 10px;">${editableRow("Digital Box Count", doc.digital_box_count ?? "-", "digital_box_count", "int")}</div>
            <div style="margin-bottom: 10px;"class = hidden><b>Planned Date:</b> ${doc.planned_date ? frappe.format(doc.planned_date, { fieldtype: "Date" }) : "-"}</div>
            <div class = hidden><b>Actual Start:</b> ${doc.actual_start_date_time ? frappe.format(doc.actual_start_date_time, { fieldtype: "Datetime" }) : "-"}</div>
        </div>

        <div>
          <label style="font-weight: bold; display: block; margin-bottom: 5px;">Glaze and Body Remark:</label>
            <textarea
              readonly
              style="
                width:100%;
                min-height:90px;
                padding:10px 12px;
                border:1px solid #d1d5db;
                border-radius:8px;
                background:#ffffff;
                font-size:13px;
                line-height:1.5;
                color:#111827;
                box-sizing:border-box;
                resize:vertical;
                outline:none;
              "
            >${doc.glaze_and_body_remark || "—"}</textarea>
        
            <label style="font-weight: bold; display: block; margin-bottom: 5px;">Other Remark:</label>
            <textarea readonly style="width: 100%; height: 100px; padding: 8px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; font-family: inherit; resize: vertical;">${doc.other_remark || ''}</textarea>
            <div style="margin-top: 10px;" class = hidden><b>Actual End:</b> ${doc.actual_end_date_time ? frappe.format(doc.actual_end_date_time, { fieldtype: "Datetime" }) : "-"}</div>
        </div>

      </div>
  `;

          // =======================
          // PACKING SUMMARY
          // =======================
          if (doc.sales_order?.length) {
            const packingTypeMap = {};

            doc.sales_order.forEach((row) => {
              // 1. Define your criteria for grouping
              const type = row.packing_type || "Not Specified";
              const pcs = row.pcs_per_box || 0;
              const sidePrint = row.side_printing || "None";

              // 2. Create a unique key by joining these values
              // We use a separator like "|" to ensure the values don't bleed into each other
              const uniqueKey = `${type}|${pcs}|${sidePrint}`;

              if (!packingTypeMap[uniqueKey]) {
                // 3. Initialize the object with all necessary metadata
                packingTypeMap[uniqueKey] = {
                  packing_type: type,
                  pcs_per_box: pcs,
                  side_printing: sidePrint,
                  total_qty: 0
                };
              }

              // 4. Sum the quantity for this specific combination
              packingTypeMap[uniqueKey].total_qty += (flt(row.to_plan_qty) || 0);
            });

            html += `
      <div style="margin-top:22px;">
        <div style="
      display: flex; 
      justify-content: space-between; 
      align-items: center; 
      margin-bottom: 10px;
    ">
      <h4 style="margin: 0;">Packing Summary</h4>
      
      <div style="font-size: 13px; font-weight: 600;">
        ${editableRow("Packing Status", doc.packing_box_status || "-", "packing_box_status", "select", [
              "",
              "Running",
              "Completed",
            ])}
      </div>
    </div>

        <table style="width:100%; border-collapse:collapse;">
          <thead>
            <tr style="background:#f7f7f7;">
              <th style="padding:8px; border:1px solid #e8e8e8;">
                Packing Type
              </th>
              <th style="
                padding:8px;
                border:1px solid #e8e8e8;
                text-align:right;
              ">
                To Plan Qty
              </th>
              <th style="
                padding:8px;
                border:1px solid #e8e8e8;
                text-align:right;
              ">
                Pcs Per Box
              </th>
              <th style="padding:8px; border:1px solid #e8e8e8;">
                Side Printing
              </th>
            </tr>
          </thead>
          <tbody>
            ${Object.values(packingTypeMap)
                .map((data, i) => `
                  
                    <tr style="background:${i % 2 ? "#fafafa" : "#fff"};">
                      <td style="padding:8px; border:1px solid #e8e8e8;">
                        ${data.packing_type}  </td>
                      <td style="padding:8px; border:1px solid #e8e8e8; text-align:right;">
                        ${data.total_qty}    </td>
                      <td style="padding:8px; border:1px solid #e8e8e8; text-align:right;">
                        ${data.pcs_per_box}  </td>
                      <td style="padding:8px; border:1px solid #e8e8e8; text-align:right;">
                        ${data.side_printing} </td>
                    </tr>
                  `).join("")}
          </tbody>
        </table>
      </div>
    `;
          } else {
            html += `<div>
            <div style="height: 55px;"></div> <label style="font-weight: bold; display: block; margin-bottom: 5px;">No Order in Sales Order Table</label></div>`}

          html += `
  <div style="width:50%;">
    <div style="height:55px;"></div>
    <label style="font-weight:bold; display:block; margin-bottom:5px;">
      Packing and Sorting Remark:
    </label>
    <textarea readonly
      style="
        width:100%;
        height:100px;
        padding:8px;
        border:1px solid #ccc;
        border-radius:4px;
        box-sizing:border-box;
        font-family:inherit;
        resize:vertical;
      ">
      ${doc.packing_and_sorting_remark || ""}
    </textarea>
  </div>
`;


          // =======================
          // FOOTER
          // =======================
          html += `
      <div style="
        margin-top:28px;
        padding-top:12px;
        border-top:1px solid #e5e7eb;
        display:flex;
        align-items:center;
        justify-content:space-between;
      ">
        <div style="font-size:12px; color:#374151;">
          Manufacturing Plan:
          <a href="javascript:void(0)"
            id="open-mp-link"
            style="color:#6b7280; font-weight:600; text-decoration:underline;">
            ${doc.name}
          </a>
          <span style="margin-left:16px;"></span>        
          Sequence:
          <span>${doc.sequence}</span>
        </div>

        <button class="btn btn-primary btn-sm" id="close-dialog-box">
          Close
        </button>
      </div>

    </div>
  `;

          d.show();
          d.$wrapper.find(".modal-body").html(html);

          frappe.db.get_value("Item", doc.item_code, "item_design", function (res) {
            const item_design = res?.item_design || "-";
            const item_group = doc.item_group || "-";

            d.$wrapper
              .find("#item-design-header")
              .text(`${item_design} [${item_group}]`);
          });

          // =======================
          // OPEN FULL FORM
          // =======================
          d.$wrapper.on("click", "#open-mp-link", function () {
            frappe.set_route("Form", "Manufacturing Plan", doc.name);
            d.hide();
          });

          d.$wrapper.on("click", "#close-dialog-box", function () {
            d.hide();   // 👈 closes the dialog
          });

          // =======================
          // ✏️ INLINE EDIT HANDLER
          // =======================
          d.$wrapper.on("click", ".editable", function () {
            const wrapper = $(this).closest(".editable");
            const field = wrapper.data("field");
            const type = wrapper.data("type");
            const options = wrapper.data("options")?.split("||") || [];
            const current = wrapper.find(".value").text().trim();

            let input;

            if (type === "select") {
              input = $(
                `<select class="form-control form-control-sm"></select>`
              );
              options.forEach((opt) => {
                input.append(
                  `<option value="${opt}" ${opt === current ? "selected" : ""
                  }>${opt}</option>`
                );
              });
            } else {
              input = $(`
        <input
          type="${type === "int" ? "number" : "text"}"
          class="form-control form-control-sm"
          value="${current}"
        >
      `);
            }

            wrapper.find(".value").replaceWith(input);
            input.focus();

            input.on("blur keydown", function (e) {
              if (e.type === "keydown" && e.key !== "Enter") return;

              const newValue = $(this).val();

              frappe.call({
                method: "frappe.client.set_value",
                args: {
                  doctype: "Manufacturing Plan",
                  name: doc.name,
                  fieldname: field,
                  value: newValue,
                },
                callback() {
                  d.hide(); // close dialog

                  // reopen dialog with fresh data
                  setTimeout(() => {
                    $wrapper.find(`.kanban-card[data-name="${doc.name}"]`).trigger("click");
                  }, 150);

                  // refresh kanban in background
                  refresh_dashboard();
                }

              });
            });
          });
        },
      });
    });

    // =======================
    // HELPER: EDITABLE ROW
    // =======================
    function editableRow(label, value, field, type, options = []) {
      return `
    <div class="editable"
         data-field="${field}"
         data-type="${type}"
         data-options="${options.join("||")}">
      <b>${label}:</b>
      <span class="value">${value}</span>
      <span class="edit-icon"
            title="Edit"
            style="cursor:pointer; color:#6b7280; margin-left:6px;">
        ✏️
      </span>
    </div>
  `;
    }

    // === Drag start ===
    $wrapper.on("dragstart", ".kanban-card", function (e) {
      const card = $(this);
      const sourceCell = card.closest(".calendar-cell");
      const sourceDate = sourceCell.data("date");
      const cardIndex = card.index();

      const sourceList = sourceCell
        .find(".kanban-card")
        .map(function () {
          return $(this).data("name");
        })
        .get();

      dragData = {
        name: card.data("name"),
        sourceDate,
        sourceIndex: cardIndex,
        sourceList,
      };

      e.originalEvent.dataTransfer.setData("text/plain", dragData.name);
      card.addClass("dragging");
    });

    // === Drag end ===
    $wrapper.on("dragend", ".kanban-card", function () {
      $(this).removeClass("dragging");
      $wrapper.find(".calendar-cell").removeClass("drag-over");
    });

    // === Drag over ===
    $wrapper.on("dragover", ".calendar-cell", function (e) {
      e.preventDefault();
      $(this).addClass("drag-over");
    });

    // === Drag leave ===
    $wrapper.on("dragleave", ".calendar-cell", function () {
      $(this).removeClass("drag-over");
    });

    // === Drop handler ===
    $wrapper.on("drop", ".calendar-cell", function (e) {
      e.preventDefault();
      $(this).removeClass("drag-over");

      const targetCell = $(this);
      const targetDate = targetCell.data("date");
      const cardName = e.originalEvent.dataTransfer.getData("text/plain");

      if (!dragData.name) return;

      const cardEl = $wrapper.find(`.kanban-card[data-name='${cardName}']`);
      const sourceCell = $wrapper.find(
        `.calendar-cell[data-date='${dragData.sourceDate}']`
      );

      const workstation = cardEl.data("workstation");

      const afterElement = getDragAfterElement(targetCell, e.clientY);

      if (afterElement == null) {
        // Drop at bottom
        targetCell.append(cardEl);
      } else {
        // Drop before hovered card
        cardEl.insertBefore(afterElement);
      }

      // Get new index after moving
      const newIndex = targetCell.find(".kanban-card").index(cardEl);

      // Determine movement direction
      const direction = detectMovementDirection(
        dragData,
        sourceCell,
        targetCell,
        $wrapper
      );

      const update_list = getUpdateListFromSnapshot(
        targetCell,
        dragData.name,
        dragData.sourceIndex,
        newIndex
      );

      if (!direction || direction === "none") {
        return;
      }

      const movementData = {
        card_name: dragData.name,
        from_date: dragData.sourceDate,
        to_date: targetDate,
        from_index: dragData.sourceIndex,
        to_index: newIndex,
        direction,
        workstation,
        update_list,
      };

      console.log("🧭 Movement detected:", movementData);

      frappe.call({
        method: `ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d.moved_${direction}`,
        args: movementData,
        callback(r) {
          // frappe.show_alert({
          //   message: `Moved ${movementData.card_name} ${direction} (from ${movementData.from_date} → ${movementData.to_date})`,
          //   indicator: "green",
          // });

          setTimeout(() => {
            const workstation = workstation_field.get_value();
            const start_date = start_date_field.get_value();
            load_dashboard_data(page, workstation, start_date);
          }, 300);
        },
      });
    });

    // === Detect movement direction ===
    function detectMovementDirection(
      dragData,
      sourceCell,
      targetCell,
      $wrapper
    ) {
      const allCells = $wrapper.find(".calendar-cell").toArray();
      const sourceIndex = allCells.indexOf(sourceCell[0]);
      const targetIndex = allCells.indexOf(targetCell[0]);

      if (sourceIndex > targetIndex) return "forward";
      if (sourceIndex < targetIndex) return "backward";

      // same column - detect up/down
      const cardEls = targetCell.find(".kanban-card").toArray();
      const newIndex = cardEls.indexOf(
        targetCell.find(`[data-name='${dragData.name}']`)[0]
      );
      if (newIndex > dragData.sourceIndex) return "upward";
      if (newIndex < dragData.sourceIndex) return "downward";

      return "none";
    }

    function getDragAfterElement(container, y) {
      const draggableElements = [
        ...container.find(".kanban-card:not(.dragging)"),
      ];

      return draggableElements.reduce(
        (closest, child) => {
          const box = child.getBoundingClientRect();
          const offset = y - box.top - box.height / 2;

          if (offset < 0 && offset > closest.offset) {
            return { offset: offset, element: child };
          } else {
            return closest;
          }
        },
        { offset: Number.NEGATIVE_INFINITY }
      ).element;
    }
  }

  // === Snapshot-based update list ===
  function getUpdateListFromSnapshot(
    targetCell,
    draggedCardName,
    sourceIndex,
    newIndex
  ) {
    const finalList = targetCell
      .find(".kanban-card")
      .map(function () {
        return $(this).data("name");
      })
      .get();

    const finalDraggedIndex = finalList.indexOf(draggedCardName);
    sourceIndex = sourceIndex - 1;

    console.log("getUpdateListFromSnapshot -> finalList:", finalList);
    console.log("draggedCardName:", draggedCardName);
    console.log("finalDraggedIndex:", finalDraggedIndex);
    console.log("sourceIndex (snapshot):", sourceIndex);

    if (finalDraggedIndex === -1 || sourceIndex === -1) {
      console.warn("Index missing — returning full finalList.");
      return finalList;
    }

    const start = Math.min(finalDraggedIndex, sourceIndex);
    const end = Math.max(finalDraggedIndex, sourceIndex);

    const s = Math.max(0, start);
    const e = Math.min(finalList.length - 1, end);

    const updateList = finalList.slice(s, e + 1);
    console.log("updateList:", updateList);

    return updateList;
  }
};
