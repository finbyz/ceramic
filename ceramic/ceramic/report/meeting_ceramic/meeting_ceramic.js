frappe.query_reports["Meeting Ceramic"] = {
  filters: [
    {
      fieldname: "from_date",
      label: "From Date",
      fieldtype: "Date",
      default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
      reqd: 1,
    },
    {
      fieldname: "to_date",
      label: "To Date",
      fieldtype: "Date",
      default: frappe.datetime.get_today(),
      reqd: 1,
    },
    {
      fieldname: "sales_person",
      label: "Sales Person",
      fieldtype: "Link",
      options: "Sales Person",
      get_query: function () {
        return {
          query:
            "ceramic.ceramic.report.meeting_ceramic.meeting_ceramic.get_sales_persons",
        };
      },
    },
    {
      fieldname: "territory",
      label: "Territory",
      fieldtype: "Link",
      options: "Territory",
      get_query: () => {
        return {
          filters: {
            is_group: 1,
          },
        };
      },
    },
    {
      fieldname: "party_type",
      label: "Party Type",
      fieldtype: "Select",
      options: "\nCustomer\nLead",
    },
    {
      fieldname: "party",
      label: "Party",
      fieldtype: "Link",
      options: "Customer", // default
      get_query: function () {
        console.log("Requested for Data");
        var party_type = frappe.query_report.get_filter_value("party_type");
        return {
          query:
            "ceramic.ceramic.report.meeting_ceramic.meeting_ceramic.party_query",
          filters: {
            party_type: party_type || "",
          },
        };
      },
    },
  ],
  // Centralized data access
  get_report_data: function (report) {
    return (
      report.data ||
      report.report_data ||
      report.raw_data ||
      (report.datatable && report.datatable.data) ||
      []
    );
  },

  display_avg_meeting_time_card: function (report) {
    if (!report || !report.page || !report.page.wrapper) {
      console.warn("Report or page wrapper not ready yet:", report);
      return;
    }

    // Create a container for both cards if it doesn't exist
    if (!report.page.wrapper.find("#meeting_cards_container").length) {
      $(`<div id="meeting_cards_container" 
                style="display: flex; flex-wrap: wrap; gap: 20px; margin: 20px;">
          </div>`).insertBefore(report.page.wrapper.find(".report-wrapper"));
    }

    // Add average meeting time card
    if (!report.page.wrapper.find("#avg_meeting_card").length) {
      $(`<div id="avg_meeting_card" class="frappe-card" 
             style="
                 flex: 1; 
                 min-width: 250px;
                 padding: 20px 24px; 
                 background: #e3f0ff;
                 border: 1px solid #0073e6;
                 border-radius: 12px; 
                 box-shadow: 0 4px 12px rgba(0,0,0,0.08);
                 transition: transform 0.2s;
             ">
        </div>`).appendTo("#meeting_cards_container");

      $("#avg_meeting_card").hover(
        function () {
          $(this).css("transform", "translateY(-3px)");
        },
        function () {
          $(this).css("transform", "translateY(0)");
        }
      );
    }

    // Render data
    if (
      report.raw_data.message &&
      report.raw_data.message.report_summary.length
    ) {
      let avg_time = report.raw_data.message.report_summary[0].value;

      $("#avg_meeting_card").html(`
            <h5 style="margin: 0; color: #005bb5; font-weight: 600;">
                Average Meeting Time
            </h5>
            <p style="margin: 8px 0 0 0; font-size: 1.4em; font-weight: 500; color: #1a1a1a;">
                ${avg_time}
            </p>
        `);
    } else {
      $("#avg_meeting_card").html(`
            <p style="margin: 0; font-size: 1em; color: #555;">
                No meetings to calculate average.
            </p>
        `);
    }
  },

  display_meeting_count_card: function (report) {
    if (!report || !report.page || !report.page.wrapper) {
      console.warn("Report or page wrapper not ready yet:", report);
      return;
    }

    // Add meeting count card
    if (!report.page.wrapper.find("#meeting_count_card").length) {
      $(`<div id="meeting_count_card" class="frappe-card" 
             style="
                 flex: 1;
                 min-width: 250px;
                 padding: 20px 24px; 
                 background: #f0fff4;
                 border: 1px solid #28a745;
                 border-radius: 12px; 
                 box-shadow: 0 4px 12px rgba(0,0,0,0.08);
                 transition: transform 0.2s;
             ">
        </div>`).appendTo("#meeting_cards_container");

      $("#meeting_count_card").hover(
        function () {
          $(this).css("transform", "translateY(-3px)");
        },
        function () {
          $(this).css("transform", "translateY(0)");
        }
      );
    }

    if (
      report.raw_data.message &&
      report.raw_data.message.report_summary.length
    ) {
      let customer_count = report.raw_data.message.report_summary[1].value;
      let lead_count = report.raw_data.message.report_summary[2].value;
      let supplier_count = report.raw_data.message.report_summary[3].value;

      $("#meeting_count_card").html(`
        <h5 style="margin: 0 0 8px 0; color: #005bb5; font-weight: 600;">
            Meeting Type
        </h5>
        <div style="
            display: grid; 
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); 
            text-align: center; 
            gap: 20px;
            font-family: 'Segoe UI', sans-serif;
        ">
            <div>
                <p style="margin: 0; font-weight: 600;">Customer</p>
                <p style="margin: 4px 0 0 0; font-size: 1.2em; color: #1a1a1a;">${customer_count}</p>
            </div>
            <div>
                <p style="margin: 0; font-weight: 600;">Lead</p>
                <p style="margin: 4px 0 0 0; font-size: 1.2em; color: #1a1a1a;">${lead_count}</p>
            </div>
        </div>
      `);
    } else {
      $("#meeting_count_card").html(`
            <p style="margin: 0; font-size: 1em; color: #555;">
                No meetings found.
            </p>
        `);
    }
  },

  display_distinct_party_card: function (report) {
    if (!report || !report.page || !report.page.wrapper) {
      console.warn("Report or page wrapper not ready yet:", report);
      return;
    }

    // Add meeting count card
    if (!report.page.wrapper.find("#distinct_party_card").length) {
      $(`<div id="distinct_party_card" class="frappe-card" 
           style="
               flex: 1;
               min-width: 250px;
               padding: 20px 24px; 
               background: #f0fff4;
               border: 1px solid #28a745;
               border-radius: 12px; 
               box-shadow: 0 4px 12px rgba(0,0,0,0.08);
               transition: transform 0.2s;
           ">
      </div>`).appendTo("#meeting_cards_container");

      $("#distinct_party_card").hover(
        function () {
          $(this).css("transform", "translateY(-3px)");
        },
        function () {
          $(this).css("transform", "translateY(0)");
        }
      );
    }

    if (report.raw_data.result && report.raw_data.result.length) {
      let customers = new Set();
      let leads = new Set();

      // Assuming each row has `party_type` and `party_name`
      report.raw_data.result.forEach((row) => {
        if (row.party_type === "Customer") customers.add(row.company_name);
        if (row.party_type === "Lead") leads.add(row.company_name);
      });

      $("#distinct_party_card").html(`
      <h5 style="margin: 0 0 8px 0; color: #005bb5; font-weight: 600;">
          Distinct Party
      </h5>
      <div style="
          display: grid; 
          grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); 
          text-align: center; 
          gap: 20px;
          font-family: 'Segoe UI', sans-serif;
      ">
          <div>
              <p style="margin: 0; font-weight: 600;">Customer</p>
              <p style="margin: 4px 0 0 0; font-size: 1.2em; color: #1a1a1a;">${customers.size}</p>
          </div>
          <div>
              <p style="margin: 0; font-weight: 600;">Lead</p>
              <p style="margin: 4px 0 0 0; font-size: 1.2em; color: #1a1a1a;">${leads.size}</p>
          </div>
      </div>
    `);
    } else {
      $("#distinct_party_card").html(`
      <p style="margin: 0; font-size: 1em; color: #555;">
          No meetings found.
      </p>
    `);
    }
  },

  onload: function (report) {
    this.load_charts_library(report);
    this.display_avg_meeting_time_card(report);
    this.display_meeting_count_card(report);
    this.display_distinct_party_card(report);
    this.load_map_library(report);
  },

  after_datatable_render: function (report) {
    this.display_avg_meeting_time_card(report);
    this.display_meeting_count_card(report);
    this.display_distinct_party_card(report);
    this.load_charts_library(report);
    this.load_map_library(report);
  },

  refresh: function (report) {
    this.load_charts_library(report);
    this.display_avg_meeting_time_card(report);
    this.display_meeting_count_card(report);
    this.display_distinct_party_card(report);
    this.load_map_library(report);
  },

  // Centralized library loading
  load_charts_library: function (report) {
    const self = this;

    if (typeof frappe.Chart === "undefined") {
      frappe.require(
        ["/assets/frappe/js/lib/frappe-charts.min.iife.js"],
        () => {
          self.setup_charts(report);
        }
      );
    } else {
      self.setup_charts(report);
    }
  },

  load_map_library: function (report) {
    const self = this;

    // Load CSS if not already present
    if (!document.querySelector("link[href*='leaflet.css']")) {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = "https://unpkg.com/leaflet/dist/leaflet.css";
      document.head.appendChild(link);
    }

    // Load JS if not already present
    if (typeof window.L === "undefined") {
      const script = document.createElement("script");
      script.src = "https://unpkg.com/leaflet/dist/leaflet.js";
      script.onload = function () {
        self.setup_map(report);
      };
      document.head.appendChild(script);
    } else {
      self.setup_map(report);
    }
  },

  setup_map: function (report) {
    if (!report || !report.page || !report.page.wrapper) {
      console.warn("Report or page wrapper not ready yet:", report);
      return;
    }

    // Add checkbox container above the map (only once)
    if (!report.page.wrapper.find("#map-toggle-container").length) {
      $(`
    <style>
      /* Container styling */
      #map-settings-container {
        border: 2px solid #333;
        border-bottom: none; 
        border-radius: 8px;
        padding: 15px 20px;
        margin: 0;
        width: 100%; /* Full width minus horizontal margins */
        box-shadow: 2px 2px 8px rgba(0,0,0,0.2);
        font-family: Arial, sans-serif;
      }
      #map-settings-container h2 {
        margin-top: 0;
        margin-bottom: 10px;
        font-size: 16px;
        color: #333;
      }

      /* Switch styling */
      .switch {
        position: relative;
        display: inline-block;
        width: 50px;
        height: 24px;
        margin-right: 10px;
      }

      .switch input { 
        opacity: 0;
        width: 0;
        height: 0;
      }

      .slider {
        position: absolute;
        cursor: pointer;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background-color: #ccc;
        transition: .4s;
        border-radius: 24px;
      }

      .slider:before {
        position: absolute;
        content: "";
        height: 20px;
        width: 20px;
        left: 2px;
        bottom: 2px;
        background-color: white;
        transition: .4s;
        border-radius: 50%;
      }

      input:checked + .slider {
        background-color: #8ce600;
      }

      input:checked + .slider:before {
        transform: translateX(26px);
      }
    </style>

    <div id="map-settings-container">
      <h2>Map Settings</h2>
      <div id="map-toggle-container">
        <label class="switch">
          <input type="checkbox" id="show-map" checked>
          <span class="slider round"></span>
        </label>
        Consolidate Meetings
      </div>
    </div>
    `).insertBefore(report.page.wrapper.find(".report-wrapper"));
    }

    // Add map container if not already there
    if (!report.page.wrapper.find("#mapid").length) {
      $(`<div id="mapid" 
              style="height: 500px; margin: 2px 0; 
                  border: 2px solid #ddd; 
                  border-radius: 10px; 
                  box-shadow: 0 2px 6px rgba(0,0,0,0.1);">
        </div>`).insertBefore(report.page.wrapper.find(".report-wrapper"));
    }

    const self = this;
    $("#show-map")
      .off("change")
      .on("change", function () {
        self.create_map(report);
      });

    this.create_map(report);
  },

  create_map: function (report) {
    // Reset map if it already exists
    if (this._map) {
      this._map.remove();
    }

    // Initialize map
    this._map = L.map("mapid").setView([20.5937, 78.9629], 5);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(this._map);

    // Bounds to auto-fit markers
    const bounds = [];

    // Use the centralized data access method
    const data = this.get_report_data(report);

    if (!data || !data.length) {
      return;
    }

    // Process the data directly (no need for get_data() promise)
    let partyMap = new Map(); // Track parties and their counts

    const show_map = $("#show-map").is(":checked");

    if (show_map) {
      data.forEach((row) => {
        if (row.latitude_start && row.longitude_start) {
          // Decide party key (Lead → company_name, else party)
          let partyKey =
            row.party_type === "Lead"
              ? row.company_name || "Unknown"
              : row.party || "Unknown";

          if (partyMap.has(partyKey)) {
            // If party exists → increment count
            let partyData = partyMap.get(partyKey);
            partyData.meeting_count += 1;

            // Store this meeting's details
            partyData.details.push({
              meeting_date: row.meeting_date,
              discussion: row.discussion,
              duration: row.duration,
            });

            // Calculate total duration (sum of all meetings)
            let totalMins = partyData.details.reduce(
              (sum, d) => sum + parseInt(d.duration || 0, 10),
              0
            );

            let hrs = Math.floor(totalMins / 60);
            let remMins = totalMins % 60;
            let totalDurationStr = "";
            if (hrs > 0) totalDurationStr += `${hrs} hr${hrs > 1 ? "s" : ""} `;
            if (remMins > 0) totalDurationStr += `${remMins} min`;
            if (!totalDurationStr) totalDurationStr = "0 min";

            // Build meeting history list
            let historyHtml = partyData.details
              .map((d) => {
                // Format date as dd/mm/yyyy
                let dateStr = "";
                if (d.meeting_date) {
                  let dt = new Date(d.meeting_date);
                  let day = String(dt.getDate()).padStart(2, "0");
                  let month = String(dt.getMonth() + 1).padStart(2, "0");
                  let year = dt.getFullYear();
                  dateStr = `${day}/${month}/${year}`;
                }

                let mins = parseInt(d.duration || 0, 10);
                let hrs = Math.floor(mins / 60);
                let remMins = mins % 60;

                let durationStr = "";
                if (hrs > 0) durationStr += `${hrs} hr${hrs > 1 ? "s" : ""} `;
                if (remMins > 0) durationStr += `${remMins} min`;
                if (!durationStr) durationStr = "0 min";

                return `<li><b>${dateStr}- [${durationStr || "0"}] : </b> ${
                  d.discussion || "No discussion Added"
                }</li>`;
              })
              .join("");

            // Update popup with new count + history
            partyData.marker.setPopupContent(`
        
        <b>Meeting Count:</b> ${partyData.meeting_count}<br/>
        
        ${row.company_name ? `<b>Party Name:</b> ${row.company_name}` : ""} ${
              row.party_type ? ` - [${row.party_type}]<br/>` : ""
            } 
        <b>Sales Person:</b> ${row.sales_person || ""}<br/>
        <b>Total Duration:</b> ${totalDurationStr || ""}<br/>
        <b>Discussions:</b>
        <ul style="padding-left:15px;margin:5px 0;">${historyHtml}</ul>
      `);

            partyMap.set(partyKey, partyData);
          } else {
            // First time this party appears → add marker with count = 1
            let marker = L.marker([
              row.latitude_start,
              row.longitude_start,
            ]).addTo(this._map);

            let details = [
              {
                meeting_date: row.meeting_date,
                discussion: row.discussion,
                duration: row.duration,
              },
            ];

            // Calculate total duration (sum of all meetings)
            let totalMins = details.reduce(
              (sum, d) => sum + parseInt(d.duration || 0, 10),
              0
            );

            let hrs = Math.floor(totalMins / 60);
            let remMins = totalMins % 60;
            let totalDurationStr = "";
            if (hrs > 0) totalDurationStr += `${hrs} hr${hrs > 1 ? "s" : ""} `;
            if (remMins > 0) totalDurationStr += `${remMins} min`;
            if (!totalDurationStr) totalDurationStr = "0 min";

            // Build initial history list
            let historyHtml = details
              .map((d) => {
                // Format date as dd/mm/yyyy
                let dateStr = "";
                if (d.meeting_date) {
                  let dt = new Date(d.meeting_date);
                  let day = String(dt.getDate()).padStart(2, "0");
                  let month = String(dt.getMonth() + 1).padStart(2, "0");
                  let year = dt.getFullYear();
                  dateStr = `${day}/${month}/${year}`;
                }

                let mins = parseInt(d.duration || 0, 10);
                let hrs = Math.floor(mins / 60);
                let remMins = mins % 60;

                let durationStr = "";
                if (hrs > 0) durationStr += `${hrs} hr${hrs > 1 ? "s" : ""} `;
                if (remMins > 0) durationStr += `${remMins} min`;
                if (!durationStr) durationStr = "0 min";

                return `<li><b>${dateStr}- [${durationStr || "0"}] : </b> ${
                  d.discussion || "No discussion Added"
                }</li>`;
              })
              .join("");

            marker.bindPopup(`
        <b>${row.name}</b><br/>
        <b>Meeting Count:</b> 1<br/>
        ${
          row.company_name
            ? `<b>Party Name:</b> ${row.company_name} - [${row.party_type}] <br/>`
            : ""
        }
        <b>Sales Person:</b> ${row.sales_person || ""}<br/>
        <b>Total Duration:</b> ${totalDurationStr || ""}<br/>
        <b>Discussions:</b>
        <ul style="padding-left:15px;margin:5px 0;">${historyHtml}</ul>
      `);

            partyMap.set(partyKey, {
              marker: marker,
              meeting_count: 1,
              details: details,
            });
          }

          bounds.push([row.latitude_start, row.longitude_start]);
        }
      });
    } else {
      data.forEach((row) => {
        console.log("Processing row:", row);

        // Start Location marker
        if (row.latitude_start && row.longitude_start) {
          L.marker([row.latitude_start, row.longitude_start]).addTo(this._map)
            .bindPopup(`
                <b>${row.name}</b><br/>
                ${row.party ? `<b>Party:</b> ${row.party}<br/>` : ""}
                ${
                  row.company_name
                    ? `<b>Party Name:</b> ${row.company_name}<br/>`
                    : ""
                }
                <b>Sales Person:</b> ${row.sales_person || ""}<br/>
                <b>Discussion:</b> ${row.discussion || ""}<br/>
                <b>Duration:</b> ${row.duration || ""}
            `);

          bounds.push([row.latitude_start, row.longitude_start]);
        }
      });
    }

    // Fit map to show all markers
    if (bounds.length > 0) {
      this._map.fitBounds(bounds, { padding: [30, 30] });
    }
  },

  setup_charts: function (report) {
    // Create charts container only once
    if (!report.page.wrapper.find(".custom-charts").length) {
      $(`
                <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
                <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels"></script>
                <div class="custom-charts" style="margin: 20px 0;">
                    <div style="display: flex; gap: 20px;">
                        <div id="meeting-chart1" style="margin-bottom: 30px;flex: 1;"></div>
                        <div id="meeting-chart4" style="margin-bottom: 30px;flex: 1;"></div>
                    </div>
                    <div style="display: flex; gap: 20px;">
                        <div id="meeting-chart2" style="flex: 1;"></div>
                        <div id="meeting-chart3" style="flex: 1;"></div>
                    </div>
                </div>
            `).insertBefore(report.page.wrapper.find(".report-wrapper"));
    }

    // Store reference
    this.report_instance = report;

    // Create charts immediately if data is available
    this.create_charts(report);

    // Set up data watcher for future updates
    this.setup_data_watcher(report);
  },

  // Enhanced data watcher
  setup_data_watcher: function (report) {
    const self = this;

    // Clear any existing watcher
    if (this.dataWatcher) {
      clearInterval(this.dataWatcher);
    }

    // Watch for data changes
    this.dataWatcher = setInterval(() => {
      const currentData = this.get_report_data(report);
      const currentDataString = JSON.stringify(currentData);

      // Check if data has changed
      if (this.lastDataString !== currentDataString) {
        this.lastDataString = currentDataString;
        this.setup_charts(report);
        // this.create_charts(report);
        this.display_avg_meeting_time_card(report);
        this.display_meeting_count_card(report);
        this.display_distinct_party_card(report);
        this.setup_map(report);
      }
    }, 1000);
  },

  create_charts: function (report) {
    const data = this.get_report_data(report);

    if (!data || !data.length) {
      // Show empty state
      this.show_empty_state();
      return;
    }

    // Clear existing charts
    $("#meeting-chart1, #meeting-chart2, #meeting-chart3").empty();

    try {
      this.create_sales_person_chart(data);
      this.create_top_vististed_party_chart(data);
      this.create_purpose_chart(data);
      this.create_timeline_chart(data);
    } catch (error) {
      console.error("Error creating charts:", error);
      frappe.msgprint("Error creating charts: " + error.message);
    }
  },

  create_sales_person_chart: function (data) {
    let sales_persons = {};

    data.forEach((row) => {
      let sp =
        row.sales_person ||
        row["Sales Person"] ||
        row.owner ||
        row.sales_person_name ||
        row.user ||
        "Unknown";
      sales_persons[sp] = (sales_persons[sp] || 0) + 1;
    });

    // ✅ Sort data by value (descending)
    let sortedEntries = Object.entries(sales_persons).sort(
      (a, b) => b[1] - a[1]
    );
    let labels = sortedEntries.map((e) => e[0]);
    let values = sortedEntries.map((e) => e[1]);

    if (labels.length > 0) {
      // Clear old chart if re-rendering
      $("#meeting-chart1").empty();

      // ✅ Dynamically calculate height (30px per bar, min 300px)
      let chartHeight = Math.max(labels.length * 30, 300);
      $("#meeting-chart1").append(
        `<canvas id="salesChart" height="${chartHeight}"></canvas>`
      );

      const ctx = document.getElementById("salesChart");

      new Chart(ctx, {
        type: "bar",
        title: "Meetings by Sales Person",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Meetings",
              data: values,
              backgroundColor: "#4285F4",
            },
          ],
        },
        options: {
          indexAxis: "y", // ✅ horizontal bars
          responsive: true,
          maintainAspectRatio: false, // ✅ allow custom height
          plugins: {
            legend: { display: false },
            datalabels: {
              anchor: "end",
              align: "end",
              formatter: (val) => val,
            },
          },
          scales: {
            x: {
              beginAtZero: true,
            },
          },
        },
      });
    }
  },

  create_top_vististed_party_chart: function (data) {
    let parties = {};

    // Count visits per party and store extra info
    data.forEach((row) => {
      // Choose party name based on party_type
      let party;
      if (row.party_type === "Lead") {
        party = row.company_name || "Unknown";
      } else {
        party = row.party_name || row.customer || row.party || "Unknown";
      }

      if (!parties[party]) {
        parties[party] = {
          count: 0,
          details: [],
        };
      }

      parties[party].count += 1;

      // Store meeting_date and discussion for reference
      parties[party].details.push({
        meeting_date: row.meeting_date,
        discussion: row.discussion,
      });
    });

    // Sort by visits descending
    let sortedEntries = Object.entries(parties).sort(
      (a, b) => b[1].count - a[1].count
    );

    // Take top 10
    let topEntries = sortedEntries.slice(0, 10);
    console.log(topEntries);

    // Prepare chart data
    let labels = topEntries.map((e) => e[0]); // party names
    let values = topEntries.map((e) => e[1].count); // visit counts

    if (labels.length > 0) {
      // Clear old chart if re-rendering
      $("#meeting-chart4").empty();

      // Dynamically calculate height (30px per bar, min 300px)
      let chartHeight = Math.max(labels.length * 30, 300);

      $("#meeting-chart4").append(
        `<canvas id="partyChart" height="${chartHeight}"></canvas>`
      );

      const ctx = document.getElementById("partyChart");

      new Chart(ctx, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Visits",
              data: values,
              backgroundColor: "#34A853",
            },
          ],
        },
        options: {
          indexAxis: "y", // horizontal bars
          responsive: true,
          maintainAspectRatio: false, // allow custom height
          plugins: {
            legend: { display: false },
            datalabels: {
              anchor: "end",
              align: "end",
              formatter: (val) => val,
            },
            title: {
              display: true,
              text: "Top 10 Most Visited Parties",
              font: { size: 16 },
            },
            tooltip: {
              callbacks: {
                title: function (context) {
                  // Add count to the title (party name)
                  let partyName = context[0].label;
                  let partyData = topEntries.find((e) => e[0] === partyName);
                  let count = partyData ? partyData[1].count : 0;
                  return `${partyName} - [ ${count} Visits]`;
                },
                label: function (context) {
                  let partyName = context.label;
                  let partyData = topEntries.find((e) => e[0] === partyName);
                  if (!partyData) return "No details available";

                  let details = partyData[1].details;

                  // Show multiple lines: date + discussion
                  let lines = details.map(
                    (d) => `${d.meeting_date}: ${d.discussion}`
                  );

                  return lines; // Returning an array makes tooltip multiline
                },
              },
            },
          },
          scales: {
            x: {
              beginAtZero: true,
            },
          },
        },
      });
    }
  },

  create_purpose_chart: function (data) {
    let purposes = {};

    data.forEach((row) => {
      let purpose =
        row.purpose || row["Purpose"] || row.meeting_purpose || "Unknown";
      purposes[purpose] = (purposes[purpose] || 0) + 1;
    });

    if (Object.keys(purposes).length > 0) {
      let container = document.querySelector("#meeting-chart2");
      container.innerHTML = ""; // clear old chart

      // Create a canvas with fixed height
      let ctx = document.createElement("canvas");
      ctx.height = 230; // 👈 chart height
      container.appendChild(ctx);

      new Chart(ctx, {
        type: "pie",
        data: {
          labels: Object.keys(purposes),
          datasets: [
            {
              label: "Meetings",
              data: Object.values(purposes),
              backgroundColor: [
                "#f78fb3", // Regular Visit
                "#778beb", // New Lead
                "#63cdda", // Other
                "#f6b93b", // Follow-up
                "#e77f67", // Cold Lead
              ],
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false, // 👈 ensures height = 230
          plugins: {
            legend: {
              display: true,
              position: "right",
              labels: {
                font: { size: 12 },
                padding: 15,
              },
            },
            tooltip: {
              callbacks: {
                label: function (context) {
                  return `${context.label}: ${context.parsed}`;
                },
              },
            },
          },
        },
      });
    }
  },

  create_timeline_chart: function (data) {
    let by_date = {};

    data.forEach((row) => {
      let date =
        row.meeting_date ||
        row["Meeting Date"] ||
        row.date ||
        row.creation ||
        row.modified;
      if (date) {
        // Normalize date format (keep only YYYY-MM-DD)
        if (typeof date === "string" && date.includes(" ")) {
          date = date.split(" ")[0];
        }
        by_date[date] = (by_date[date] || 0) + 1;
      }
    });

    if (Object.keys(by_date).length > 0) {
      let sortedDates = Object.keys(by_date).sort();

      // Get full range of dates
      let startDate = new Date(sortedDates[0]);
      let endDate = new Date(sortedDates[sortedDates.length - 1]);

      let allDates = [];
      let currentDate = new Date(startDate);

      while (currentDate <= endDate) {
        let d = currentDate.toISOString().split("T")[0]; // format YYYY-MM-DD
        allDates.push(d);
        if (!by_date[d]) {
          by_date[d] = 0; // fill missing date with 0
        }
        currentDate.setDate(currentDate.getDate() + 1);
      }

      new frappe.Chart("#meeting-chart3", {
        title: "Meetings by Date",
        data: {
          labels: allDates,
          datasets: [
            {
              name: "Meetings",
              values: allDates.map((date) => by_date[date]),
            },
          ],
        },
        type: "line",
        height: 250,
        colors: ["#5e64ff"],
        lineOptions: {
          hideDots: 0,
          heatline: 0,
          regionFill: 0,
        },
        axisOptions: {
          xIsSeries: true,
        },
        tooltipOptions: {
          formatTooltipX: (d) => d,
          formatTooltipY: (d) => d + " meetings",
        },
      });
    }
  },

  show_empty_state: function () {
    const emptyMessage = `
            <div style="text-align: center; padding: 40px; color: #8D99AE;">
                <p>No data available for charts</p>
                <p><small>Apply filters to see visualizations</small></p>
            </div>
        `;

    $("#meeting-chart1").html(emptyMessage);
    $("#meeting-chart2, #meeting-chart3").empty();
  },

  // Cleanup method
  cleanup: function () {
    if (this.dataWatcher) {
      clearInterval(this.dataWatcher);
      this.dataWatcher = null;
    }
  },
};
