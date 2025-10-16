frappe.query_reports["Sales Order Consolidated Dashboard"] = {
  filters: [
    {
      fieldname: "from_date",
      label: "From Date",
      fieldtype: "Date",
    },
    {
      fieldname: "to_date",
      label: "To Date",
      fieldtype: "Date",
      default: frappe.datetime.get_today(),
      reqd: 1,
    },
    {
      fieldname: "item_group",
      label: __("Item Group"),
      fieldtype: "MultiSelectList",
      get_data: function (text) {
        //if (!frappe.query_report.item_group) return;
        return frappe.db.get_link_options("Item Group", text);
      },
    },
    {
      fieldname: "item",
      label: "Item",
      fieldtype: "Link",
      options: "Item",
      get_query: function () {
        const item_groups = frappe.query_report.get_filter_value("item_group");
        return {
          filters: {
            item_group:
              item_groups && item_groups.length
                ? ["in", item_groups]
                : undefined,
          },
        };
      },
    },
    {
      fieldname: "company",
      label: "Company",
      fieldtype: "Link",
      options: "Company",
      get_query: function () {
        return {
          filters: {
            authority: "Unauthorized",
          },
        };
      },
    },
    {
      fieldname: "customer_group",
      label: __("Customer Group"),
      fieldtype: "MultiSelectList",
      get_data: function (text) {
        //if (!frappe.query_report.item_group) return;
        return frappe.db.get_link_options("Customer Group", text, {
          is_group: 0,
        });
      },
    },
    {
      fieldname: "party",
      label: "Customer",
      fieldtype: "Link",
      options: "Customer",
    },
    {
      fieldname: "sales_head",
      label: "Sales Head",
      fieldtype: "Link",
      options: "Sales Person",
      get_query: function () {
        return {
          query:
            "ceramic.ceramic.report.sales_order_consolidated_dashboard.sales_order_consolidated_dashboard.get_sales_persons",
        };
      },
    },
    {
      fieldname: "regional_manager",
      label: "Sales Representative Central",
      fieldtype: "Link",
      options: "Sales Person",
      get_query: function () {
        return {
          query:
            "ceramic.ceramic.report.sales_meeting_dashboard.sales_meeting_dashboard.get_sales_persons",
        };
      },
    },
    {
      fieldname: "dispatch_person",
      label: "Dispatch Person",
      fieldtype: "Link",
      options: "Sales Person",
      // get_query: function () {
      //   return {
      //     query:
      //       "ceramic.ceramic.report.sales_meeting_dashboard.sales_meeting_dashboard.get_sales_persons",
      //   };
      // },
    },
  ],

  onload_post_render: function (report) {
    console.log("Set");

    // Use delegation on a stable parent element
    report.$body.on("click", ".view-details-btn", function () {
      let order = $(this).data("order");
      frappe.msgprint("Clicked order: " + order);
      console.log("Pressed", order);

      // Example: open Sales Order form directly
      // frappe.set_route("Form", "Sales Order", order);
    });
  },

  onload: function (report) {
    let me = this;
    me.setup_charts(report);
    this.button_action(report);
    // Insert chart container just after filters (.page-form)
    if (!report.page.wrapper.find("#charts-container").length) {
      report.page.wrapper.find(".page-form").after(`
        <div id="charts-container"
            style="display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr; height: 100vh; gap: 2px;">

          <!-- Box 1 (spans 2 rows) -->
          <div style="grid-row: span 2; ">
            <div id="meeting-chart1" style="height: 100%; padding: 10px;"></div>
          </div>

          <!-- Box 2 (custom-chart, top-right) -->
          <div>
            <div id="custom-chart" style="height: 100%;"></div>
          </div>

          <!-- Box 3 (custom-stack-chart, bottom-right) -->
          <div >
            <div id="custom-stack-chart" style="height: 100%;"></div>
          </div>
        </div>
        <br><br>
      `);
    }
    frappe.call({
      method:
        "ceramic.ceramic.report.sales_order_consolidated.sales_order_consolidated.get_custom_data",
      args: { filters: report.get_values() },
      callback: function (r) {
        console.log("response recieved");
        console.log(r.message);
        if (!r.message) return;

        let item_rows = r.message.data2 || [];

        create_pending_qty_region_chart(item_rows);
        // Render charts
        frappe.query_reports["Sales Order Consolidated"].render_sales_chart(
          item_rows,
          report.get_values()
        );
        frappe.query_reports[
          "Sales Order Consolidated"
        ].render_customer_group_stack_chart(item_rows);
      },
    });
    setup_data_watcher(report);
  },

  setup_charts: function (report) {
    $("#custom-chart").empty();
    $("#custom-stack-chart").empty();
    $("#custom-stack-chart-balance_qty").empty();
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
  },

  formatter: function (value, row, column, data, default_formatter) {
    if (column.fieldname == "picked_after_delivery") {
      let percentage = value || 0;
      return `
        <div class="progress" style="height:14px;">
          <div class="progress-bar bg-${
            percentage >= 80
              ? "success"
              : percentage >= 50
              ? "warning"
              : "danger"
          }" role="progressbar" style="width:${percentage}%">
            ${percentage}%
          </div>
        </div>`;
    }
    return default_formatter(value, row, column, data);
  },

  refresh: function (report) {
    this.button_action(report);
    console.log("refreshed");
    // Clear charts before re-rendering
    $("#custom-chart").empty();
    $("#custom-stack-chart").empty();
    $("#custom-stack-chart-balance_qty").empty();

    // Fetch report data
    frappe.call({
      method:
        "ceramic.ceramic.report.sales_order_consolidated.sales_order_consolidated_dashboard.get_custom_data",
      args: { filters: report.get_values() },
      callback: function (r) {
        console.log("response recieved");
        console.log(r.message);
        if (!r.message) return;

        let item_rows = r.message[0] || [];
        frappe.require(
          [
            "https://cdn.jsdelivr.net/npm/chart.js",
            "https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels",
          ],
          function () {
            Chart.register(ChartDataLabels);
            create_pending_qty_region_chart(report.data);
          }
        );

        // Render charts
        frappe.query_reports["Sales Order Consolidated"].render_sales_chart(
          item_rows,
          report.get_values()
        );
        frappe.query_reports[
          "Sales Order Consolidated"
        ].render_customer_group_stack_chart(item_rows);
      },
    });
  },

  button_action(report) {
    report.page.wrapper.off("click", ".view-details-btn");

    report.page.wrapper.on("click", ".view-details-btn", function () {
      let order = $(this).data("order");
      console.log("Pressed", order);

      frappe.call({
        method:
          "ceramic.ceramic.report.sales_order_consolidated_dashboard.sales_order_consolidated_dashboard.get_sales_order_details",
        args: {
          so_ref: order,
        },
        callback: function (r) {
          console.log(r);
          if (r.message && r.message.length > 0) {
            let grand_total = {
              qty: 0,
              delivered: 0,
              remaining: 0,
              picked_qty: 0,
              picked_weight: 0,
              pending_pick: 0,
            };

            r.message.sort((a, b) => a.name.localeCompare(b.name));

            let all_orders_html = r.message
              .map((so) => {
                let rows = so.items
                  .map((item) => {
                    let delivered_qty = item.total_qty - item.pending_order_qty;
                    let progress = item.picked_to_be_delivered_qty
                      ? Math.round(
                          (item.picked_to_be_delivered_qty /
                            item.pending_order_qty || 1) * 100
                        )
                      : 0;

                    // ✅ Progress color logic (same as Frappe)
                    let progressColor = "bg-danger"; // 0–39
                    if (progress >= 75) {
                      progressColor = "bg-success"; // 75–100
                    } else if (progress >= 40) {
                      progressColor = "bg-warning"; // 40–74
                    }

                    return `
                    <style>
                      .first-column {
                        width: 400px; /* adjust this to match your content */
                      }
                      .numeric-column {
                        text-align: right; /* right-align numbers */
                      }
                    </style>
                  <tr>
                    <td>${item.item_group}</td>
                    <td class="numeric-column" >${item.total_qty}</td>
                    <td class="numeric-column" >${delivered_qty}</td>
                    <td class="numeric-column" >${item.pending_order_qty}</td>
                    <td class="numeric-column" >${
                      item.picked_to_be_delivered_qty
                    }</td>
                    <td class="numeric-column" >${item.picked_to_be_delivered_weight.toFixed(
                      1
                    )}</td>
                    <td class="numeric-column" >${item.current_to_pick_qty}</td>
                    <td>
                      <div class="progress" style="height: 18px;">
                        <div class="progress-bar ${progressColor}" role="progressbar"
                          style="width: ${progress}%;"
                          aria-valuenow="${progress}"
                          aria-valuemin="0"
                          aria-valuemax="100">
                          ${progress}%
                        </div>
                      </div>
                    </td>
                  </tr>
                `;
                  })
                  .join("");

                // 🔹 Table totals
                let total_qty = so.items.reduce((s, i) => s + i.total_qty, 0);
                let total_delivered = so.items.reduce(
                  (s, i) => s + (i.total_qty - i.pending_order_qty),
                  0
                );
                let total_remaining = so.items.reduce(
                  (s, i) => s + i.pending_order_qty,
                  0
                );
                let total_picked_qty = so.items.reduce(
                  (s, i) => s + i.picked_to_be_delivered_qty,
                  0
                );
                let total_picked_weight = so.items.reduce(
                  (s, i) => s + i.picked_to_be_delivered_weight,
                  0
                );
                let total_pending_pick = so.items.reduce(
                  (s, i) => s + i.current_to_pick_qty,
                  0
                );

                let table_progress = total_qty
                  ? Math.round((total_picked_qty / total_remaining) * 100)
                  : 0;

                // ✅ Progress color for table total
                let tableProgressColor = "bg-danger";
                if (table_progress >= 75) {
                  tableProgressColor = "bg-success";
                } else if (table_progress >= 40) {
                  tableProgressColor = "bg-warning";
                }

                rows += `
                <tr style="font-weight:bold; background:#f8f9fa;">
                  <td>Total</td>
                  <td class="numeric-column" >${total_qty}</td>
                  <td class="numeric-column" >${total_delivered}</td>
                  <td class="numeric-column" >${total_remaining}</td>
                  <td class="numeric-column" >${total_picked_qty}</td>
                  <td class="numeric-column" >${total_picked_weight.toFixed(
                    1
                  )}</td>
                  <td class="numeric-column" >${total_pending_pick}</td>
                  <td>
                    <div class="progress" style="height: 18px;">
                      <div class="progress-bar ${tableProgressColor}" role="progressbar"
                        style="width: ${table_progress}%;"
                        aria-valuenow="${table_progress}"
                        aria-valuemin="0"
                        aria-valuemax="100">
                        ${table_progress}%
                      </div>
                    </div>
                  </td>
                </tr>
              `;

                // 🔹 Update grand totals
                grand_total.qty += total_qty;
                grand_total.delivered += total_delivered;
                grand_total.remaining += total_remaining;
                grand_total.picked_qty += total_picked_qty;
                grand_total.picked_weight += total_picked_weight;
                grand_total.pending_pick += total_pending_pick;

                return `
              <div style="margin-bottom:2rem; border-bottom:1px solid #ccc; padding-bottom:1rem;">
                <div style="display:grid; grid-template-columns: 2fr 1fr; gap:1px; margin-bottom: 1rem;">
                  <p><b>Sales Order :</b> 
                    <a href="/app/sales-order/${so.name}" target="_blank">${
                  so.name
                }</a>
                  </p>
                  <p><b>Company :</b> 
                    <a href="/app/company/${so.company}" target="_blank">${
                  so.company
                }</a>
                  </p>
                  <p><b>Order Date :</b> ${so.order_date}</p>
                  <p><b>Delivery Date :</b> ${so.delivery_date || ""}</p>
                </div>
                <table class="table table-bordered table-sm">
                  <thead>
                    <tr>
                      <th class="first-column" >Item Group</th>
                      <th>Total Qty</th>
                      <th>Delivered Qty</th>
                      <th>Remaining Qty</th>
                      <th>Picked Qty</th>
                      <th>Picked Weight</th>
                      <th>Pending Pick Qty</th>
                      <th>% Picked</th>
                    </tr>
                  </thead>
                  <tbody>${rows}</tbody>
                </table>
              </div>
            `;
              })
              .join("");

            // 🔹 Grand total progress
            let grand_progress = grand_total.qty
              ? Math.round(
                  (grand_total.picked_qty / grand_total.remaining) * 100
                )
              : 0;

            // ✅ Progress color for grand total
            let grandProgressColor = "bg-danger";
            if (grand_progress >= 75) {
              grandProgressColor = "bg-success";
            } else if (grand_progress >= 40) {
              grandProgressColor = "bg-warning";
            }

            all_orders_html += `
              <div style="position: sticky; bottom: 0; background: white; z-index: 10; padding-top: 0.5rem;">
                <h5 style="margin:0 0 0.5rem 0;">Consolidated Total</h5>
                <table class="table table-bordered table-sm" style="margin-bottom:0;">
                  <thead>
                    <tr>
                      <th class="first-column"></th>
                      <th>Total Qty</th>
                      <th>Delivered Qty</th>
                      <th>Remaining Qty</th>
                      <th>Picked Qty</th>
                      <th>Picked Weight</th>
                      <th>Pending Pick Qty</th>
                      <th>% Picked</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr style="font-weight:bold; background:#e9ecef;">
                      <td><b>Total</b></td>
                      <td class="numeric-column" >${grand_total.qty}</td>
                      <td class="numeric-column" >${grand_total.delivered}</td>
                      <td class="numeric-column" >${grand_total.remaining}</td>
                      <td class="numeric-column" >${grand_total.picked_qty}</td>
                      <td class="numeric-column" >${grand_total.picked_weight.toFixed(
                        1
                      )}</td>
                      <td class="numeric-column" >${
                        grand_total.pending_pick
                      }</td>
                      <td>
                        <div class="progress" style="height: 18px;">
                          <div class="progress-bar ${grandProgressColor}" role="progressbar"
                            style="width: ${grand_progress}%;"
                            aria-valuenow="${grand_progress}"
                            aria-valuemin="0"
                            aria-valuemax="100">
                            ${grand_progress}%
                          </div>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            `;

            let dialog = new frappe.ui.Dialog({
              cssClass: "custom-dialog",
              title: `<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem 2rem; font-size: 0.85rem; line-height: 1.2; witdh:100%;">                        
                  <div>
                    
                    <p style="margin:0;"><b>Customer :</b> 
                      <a href="/app/customer/${r.message[0].customer_name}" target="_blank">${r.message[0].customer_name}</a>
                    </p>
                  </div>
                  <div style="text-align: right;">
                    <p style="margin:0;"><b>Customer Group :</b> ${r.message[0].customer_group}</p>
                  </div>
                  <div>
                    <p style="margin:0;"><b>Sales Head :</b> ${r.message[0].sales_head}</p>
                  </div>
                  <div style="text-align: right;">
                    <p style="margin:0;"><b>Sales Rep :</b> ${r.message[0].sales_representative_central}</p>
                  </div>
                  <div>
                    <p style="margin:0;"><b>Dispatch Person :</b> ${r.message[0].dispatch_person}</p>
                  </div>
                </div>`,
              size: "extra-large",
              fields: [
                {
                  fieldtype: "HTML",
                  fieldname: "order_table",
                  options: `<div style="max-height:800px; overflow:auto;">${all_orders_html}</div>`,
                },
              ],
              primary_action_label: "View Item-wise", // initial button text
              primary_action(values) {
                let btn = dialog.get_primary_btn();

                if (btn.text() === "View Item-wise") {
                  // ✅ Call for item-wise details
                  frappe.call({
                    method:
                      "ceramic.ceramic.report.sales_order_consolidated.sales_order_consolidated.get_sales_order_item_details",
                    args: { so_ref: order },
                    callback: function (r) {
                      console.log("get_sales_order_details", r.message);
                      if (r.message && r.message.length > 0) {
                        let all_orders_html = buildSalesOrderHtml(
                          r.message,
                          "code"
                        );

                        // ✅ update dialog content
                        dialog.set_value(
                          "order_table",
                          `<div>${all_orders_html}</div>`
                        );

                        // ✅ change button text
                        btn.text("View Item-group-wise");
                      }
                    },
                  });
                } else {
                  // ✅ Call for item-group-wise details
                  frappe.call({
                    method:
                      "ceramic.ceramic.report.sales_order_consolidated.sales_order_consolidated.get_sales_order_details",
                    args: { so_ref: order },
                    callback: function (r) {
                      console.log("get_sales_order_item_details", r.message);
                      if (r.message && r.message.length > 0) {
                        let all_orders_html = buildSalesOrderHtml(
                          r.message,
                          "group"
                        );

                        // ✅ update dialog content
                        dialog.set_value(
                          "order_table",
                          `<div>${all_orders_html}</div>`
                        );

                        // ✅ change button text
                        btn.text("View Item-wise");
                      }
                    },
                  });
                }
              },
            });

            // Apply styles directly to each element
            dialog.$wrapper.find(".modal-header").css({
              "background-color": "#e9e9e9",
            });

            dialog.$wrapper.find(".modal-title").css({
              width: "100%",
            });

            dialog.show();

            let $primary = dialog.get_primary_btn();
            let $delivered = $(`
              <button type="button" 
                      class="btn btn-sm"
                      style="margin-right:0.5rem; background-color:black; color:white;">
                Show Delivered Item
              </button>
            `);
            $delivered.insertBefore($primary);

            // 🔹 Initially hide delivered rows & columns (for all tables, including Consolidated Total)
            dialog.$wrapper.find("table").each(function () {
              let $table = $(this);

              // 🔹 Initially hide "Total Qty" & "Delivered Qty" columns (both header + body)
              $table
                .find(
                  "th:nth-child(2), th:nth-child(3), td:nth-child(2), td:nth-child(3)"
                )
                .hide();

              // Hide delivered rows (only for item tables)
              if ($table.prev("h5").text().trim() !== "Consolidated Total") {
                $table.find("tbody tr").each(function () {
                  let $row = $(this);
                  let remainingQty = parseFloat($row.find("td").eq(3).text()); // 4th column
                  if (!isNaN(remainingQty) && remainingQty <= 0) {
                    $row.hide();
                  }
                });

                // Add "All delivered" message if needed
                let hasRemaining = false;
                $table.find("tbody tr").each(function () {
                  let remainingQty = parseFloat(
                    $(this).find("td").eq(3).text()
                  );
                  if (!isNaN(remainingQty) && remainingQty > 0) {
                    hasRemaining = true;
                    return false;
                  }
                });
                if (!hasRemaining) {
                  $table.after(`
                    <div class="text-center text-muted mt-3 all-delivered-msg">
                      <b>All Items are Delivered</b>
                    </div>
                  `);
                }
              }
            });

            // click handler
            $delivered.on("click", function () {
              if ($delivered.text().trim() === "Hide Delivered Item") {
                $delivered.text("Show Delivered Item");

                dialog.$wrapper.find("table").each(function () {
                  let $table = $(this);

                  // 🔹 Hide "Total Qty" & "Delivered Qty" columns (index 1 & 2)
                  $table
                    .find(
                      "th:nth-child(2), th:nth-child(3), td:nth-child(2), td:nth-child(3)"
                    )
                    .hide();

                  // ❌ Skip Consolidated Total table
                  if (
                    $table.prev("h5").text().trim() === "Consolidated Total"
                  ) {
                    return;
                  }

                  $table.find("tbody tr").each(function () {
                    let $row = $(this);
                    let remainingQty = parseFloat($row.find("td").eq(3).text()); // 4th column
                    if (!isNaN(remainingQty) && remainingQty <= 0) {
                      $row.hide();
                    }
                  });

                  // ✅ Remove old message if any
                  $table.siblings(".all-delivered-msg").remove();

                  // ✅ Check if all rows delivered
                  let hasRemaining = false;
                  $table.find("tbody tr").each(function () {
                    let remainingQty = parseFloat(
                      $(this).find("td").eq(3).text()
                    );
                    if (!isNaN(remainingQty) && remainingQty > 0) {
                      hasRemaining = true;
                      return false;
                    }
                  });

                  if (!hasRemaining) {
                    $table.after(`
          <div class="text-center text-muted mt-3 all-delivered-msg">
            <b>All Items are Delivered</b>
          </div>
        `);
                  }
                });
              } else {
                $delivered.text("Hide Delivered Item");

                // 🔹 Show all rows back
                dialog.$wrapper.find("table tbody tr").show();

                // 🔹 Remove "All Items Delivered" message
                dialog.$wrapper.find(".all-delivered-msg").remove();

                // 🔹 Show "Total Qty" & "Delivered Qty" columns again
                dialog.$wrapper
                  .find(
                    "th:nth-child(2), th:nth-child(3), td:nth-child(2), td:nth-child(3)"
                  )
                  .show();
              }
            });
          } else {
            frappe.msgprint("No Sales Orders found for " + order);
          }
        },
      });
    });
  },

  // ====================
  // 📊 Chart Function (Grouped by Company)
  // ====================
  render_sales_chart(item_rows, filter) {
    console.log(item_rows, filter);

    $("#custom-chart").empty();
    $("#sales-chart-options").remove();

    // ✅ Insert checkbox (default unchecked, right-aligned)
    $("#custom-chart").before(`
    <div id="sales-chart-options" style="display: flex; justify-content: flex-end; margin-bottom: 10px;">
      <label style="font-size: 14px; cursor: pointer;">
        <input type="checkbox" id="toggle-sales-chart" style="margin-right: 5px;">
        Show Balance Qty
      </label>
    </div>
  `);

    // Step 1: get unique company names
    let companies = [...new Set(item_rows.map((row) => row.company))];
    console.log(companies);

    let abbrMap = {};
    let reverseMap = {};

    let promises = companies.map((comp) => {
      return frappe.db.get_value("Company", comp, "abbr").then((r) => {
        let abbr;

        if (r && r.message && r.message.abbr) {
          abbr = r.message.abbr;
          // Remove the last letter from the abbr
          abbr = abbr.slice(0, -1); // remove last "T"
        } else {
          abbr = comp;
        }

        abbrMap[comp] = abbr;
        reverseMap[abbr] = comp;
      });
    });

    Promise.all(promises).then(() => {
      let labels = companies.map((comp) => abbrMap[comp]);

      // ✅ Helper to build datasets (with/without Balance Qty)
      const buildDatasets = (balanceMap = null) => {
        let datasets = [];

        if (balanceMap) {
          datasets.push({
            name: "Balance Qty",
            values: labels.map((lbl) => {
              let comp = reverseMap[lbl];
              return balanceMap[comp] || 0;
            }),
          });
        }

        datasets.push(
          {
            name: "Remaining Order Qty",
            values: labels.map((lbl) => {
              let comp = reverseMap[lbl];
              return item_rows
                .filter((row) => row.company === comp)
                .reduce((sum, row) => sum + (row.pending_order_qty || 0), 0);
            }),
          },
          {
            name: "Picked Qty",
            values: labels.map((lbl) => {
              let comp = reverseMap[lbl];
              return item_rows
                .filter((row) => row.company === comp)
                .reduce(
                  (sum, row) => sum + (row.picked_to_be_delivered_qty || 0),
                  0
                );
            }),
          },
          {
            name: "To Pick Qty",
            values: labels.map((lbl) => {
              let comp = reverseMap[lbl];
              return item_rows
                .filter((row) => row.company === comp)
                .reduce((sum, row) => sum + (row.current_to_pick_qty || 0), 0);
            }),
          }
        );

        return datasets;
      };

      // ✅ Function to render chart
      const renderChart = (datasets) => {
        $("#custom-chart").empty(); // clear old chart
        new frappe.Chart("#custom-chart", {
          title: "Sales Orders by Company (Abbr)",
          data: { labels: labels, datasets: datasets },
          type: "bar",
          height: 400,
          colors: ["#76b7b2", "#4e79a7", "#f28e2b", "#e15759"], // consistent palette
          barOptions: { stacked: 0, spaceRatio: 0.4 },
          tooltipOptions: {
            formatTooltipX: (abbr) => reverseMap[abbr],
            formatTooltipY: (val) => val?.toLocaleString(),
          },
        });
      };

      // ✅ Default render → without Balance Qty
      renderChart(buildDatasets());

      // ✅ Checkbox handler
      // ✅ Checkbox handler
      $("#toggle-sales-chart").on("change", function () {
        if (this.checked) {
          // Replace label with loading spinner
          let $label = $(this).parent();
          $label.html(`
      <div id="loading-spinner" style="display: flex; align-items: center; gap: 6px; font-size: 14px; color: #666;">
        <div class="spinner" style="border: 2px solid #ccc; border-top: 2px solid #4e79a7; border-radius: 50%; width: 14px; height: 14px; animation: spin 0.8s linear infinite;"></div>
        Loading Balance Qty...
      </div>
    `);

          // Add CSS for spinner rotation
          if ($("#spinner-style").length === 0) {
            $("head").append(`
        <style id="spinner-style">
          @keyframes spin { 
            0% { transform: rotate(0deg); } 
            100% { transform: rotate(360deg); } 
          }
        </style>
      `);
          }

          // Make frappe call
          frappe.call({
            method:
              "ceramic.ceramic.report.sales_order_consolidated.sales_order_consolidated.get_company_wise_total_balance",
            args: { filters: filter, company_list: companies },
            callback: function (r) {
              let balanceMap = {};
              (r.message[0] || []).forEach((row) => {
                balanceMap[row.company] = row.balance_qty || 0;
              });
              renderChart(buildDatasets(balanceMap));

              // ✅ Restore checkbox after loading
              $label.html(`
          <label style="font-size: 14px; cursor: pointer;">
            <input type="checkbox" id="toggle-sales-chart" style="margin-right: 5px;" checked>
            Show Balance Qty
          </label>
        `);

              // Re-attach handler
              $("#toggle-sales-chart").on("change", checkboxHandler);
            },
          });
        } else {
          renderChart(buildDatasets()); // show only 3 datasets
        }
      });
    });
  },

  // ====================
  // 📊 Proper Stacked Chart (Company vs Customer Group, Pending Qty)
  // ====================
  render_customer_group_stack_chart(item_rows) {
    // Step 1: unique companies
    let companies = [...new Set(item_rows.map((row) => row.company))];

    // Step 2: fetch abbreviations
    let abbrMap = {}; // company -> abbr
    let reverseMap = {}; // abbr -> company

    let promises = companies.map((comp) => {
      return frappe.db.get_value("Company", comp, "abbr").then((r) => {
        let abbr;

        if (r && r.message && r.message.abbr) {
          abbr = r.message.abbr;
          // Remove the last letter from the abbr
          abbr = abbr.slice(0, -1); // remove last "T"
        } else {
          abbr = comp;
        }

        abbrMap[comp] = abbr;
        reverseMap[abbr] = comp;
      });
    });

    // Step 3: once all abbreviations are loaded
    Promise.all(promises).then(() => {
      // Build datasets (per customer group)
      let customer_groups = [
        ...new Set(item_rows.map((row) => row.customer_group)),
      ];

      let datasets = customer_groups.map((cg, i) => {
        return {
          label: cg,
          data: companies.map((comp) =>
            item_rows
              .filter(
                (row) => row.company === comp && row.customer_group === cg
              )
              .reduce((sum, row) => sum + (row.pending_order_qty || 0), 0)
          ),
          backgroundColor: getColor(i),
        };
      });

      function getColor(i) {
        const colors = [
          "#4e79a7",
          "#f28e2b",
          "#e15759",
          "#76b7b2",
          "#59a14f",
          "#edc948",
          "#af7aa1",
          "#ff9da7",
          "#9c755f",
          "#bab0ab",
        ];
        return colors[i % colors.length];
      }

      // Convert company list to abbr labels
      let labels = companies.map((comp) => abbrMap[comp]);

      // Render chart
      const container = $("#custom-stack-chart");
      container.empty();
      container.append(`<canvas id="custom-stack-chart-canvas"></canvas>`);

      const ctx = document
        .getElementById("custom-stack-chart-canvas")
        .getContext("2d");

      new Chart(ctx, {
        type: "bar",
        data: {
          labels: labels, // show abbr on X-axis
          datasets: datasets,
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: true, position: "bottom" },
            title: {
              display: true,
              text: "Remaining Order Qty by Company (Abbr) & Customer Group",
              font: { size: 16 },
            },
            tooltip: {
              callbacks: {
                title: (items) => {
                  // Tooltip should show full company name
                  let abbr = items[0].label;
                  return reverseMap[abbr] || abbr;
                },
                label: (item) => {
                  return `${item.dataset.label}: ${item.formattedValue}`;
                },
              },
            },
          },
          scales: {
            x: { stacked: true },
            y: { stacked: true, beginAtZero: true },
          },
        },
      });
    });
  },
};

function create_pending_qty_region_chart(data) {
  console.log("Creating Pending Qty Region");
  let region_customer_pending = {};

  // ✅ Aggregate pending_order_qty by place_of_supply + customer_group
  data.forEach((row) => {
    let region = row.place_of_supply || "Unknown";
    let customer_group = row.customer_group || "Other";
    let pending_qty = row.pending_order_qty || 0;

    if (!region_customer_pending[region]) {
      region_customer_pending[region] = {};
    }
    region_customer_pending[region][customer_group] =
      (region_customer_pending[region][customer_group] || 0) + pending_qty;
  });

  // ✅ Regions
  let regions = Object.keys(region_customer_pending).sort();

  // ✅ Collect all unique customer groups
  let customer_groups = [
    ...new Set(data.map((row) => row.customer_group || "Other")),
  ];

  // ✅ Prepare datasets (one per customer group)
  let datasets = customer_groups.map((cg, i) => {
    return {
      label: cg,
      data: regions.map((region) => region_customer_pending[region][cg] || 0),
      backgroundColor: getColor(i), // pick distinct colors
      borderRadius: 6,
    };
  });

  // ✅ Utility to assign colors
  function getColor(i) {
    const colors = [
      "rgba(66,133,244,0.8)", // Google Blue
      "rgba(234,67,53,0.8)", // Google Red
      "rgba(251,188,5,0.8)", // Google Yellow
      "rgba(52,168,83,0.8)", // Google Green
      "rgba(156,39,176,0.8)", // Purple
      "rgba(0,172,193,0.8)", // Cyan
      "rgba(255,87,34,0.8)", // Deep Orange
      "rgba(96,125,139,0.8)", // Blue Grey
    ];
    return colors[i % colors.length];
  }

  if (regions.length > 0) {
    const container = $("#meeting-chart1");
    container.empty();

    let chartHeight = Math.min(Math.max(regions.length * 40, 300), 600);

    container.append(
      `<canvas id="meeting-chart1-canvas" style="height: ${chartHeight}px; width: 47%"></canvas>`
    );

    const ctx = document
      .getElementById("meeting-chart1-canvas")
      .getContext("2d");

    new Chart(ctx, {
      type: "bar",
      data: { labels: regions, datasets },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "nearest", intersect: false },
        plugins: {
          legend: { display: true, labels: { boxWidth: 20, padding: 15 } },
          title: {
            display: true,
            text: "📊 Order Quantity by Place of Supply (Customer Group Split)",
            font: { size: 18, weight: "bold" },
            color: "#333",
            padding: { top: 10, bottom: 20 },
          },
          tooltip: {
            enabled: true,
            backgroundColor: "#222",
            titleColor: "#fff",
            bodyColor: "#fff",
            callbacks: {
              label: (ctx) =>
                `${ctx.dataset.label}: ${ctx.raw.toLocaleString()}`,
            },
          },
          datalabels: {
            color: "#fff",
            anchor: "center",
            align: "center",
            font: { weight: "bold" },
            formatter: (val) => (val > 0 ? val.toLocaleString() : ""),
          },
        },
        scales: {
          x: { stacked: true, beginAtZero: true, grid: { drawBorder: false } },
          y: { stacked: true, grid: { drawBorder: false } },
        },
      },
    });
  }
}

function generateDistinctColors(count) {
  const colors = [];
  const goldenRatio = 0.618033988749895;
  let hue = Math.random(); // Start with random hue

  for (let i = 0; i < count; i++) {
    hue = (hue + goldenRatio) % 1;
    const saturation = 0.5 + (i % 3) * 0.2; // 0.5, 0.7, 0.9
    const lightness = 0.4 + (i % 4) * 0.15; // 0.4, 0.55, 0.7, 0.85

    colors.push(
      `hsl(${Math.floor(hue * 360)}, ${Math.floor(
        saturation * 100
      )}%, ${Math.floor(lightness * 100)}%)`
    );
  }

  return colors;
}

function setup_data_watcher(report) {
  let old_data_json = "";

  // Watch every 1s for changes in report.data
  setInterval(() => {
    let new_data_json = JSON.stringify(report.data || []);

    if (new_data_json !== old_data_json) {
      console.log("📊 Report data changed → refreshing charts...");
      old_data_json = new_data_json;

      refresh_all_charts(report, report.data || []);
    }
  }, 1000);
}

function refresh_all_charts(report, item_rows) {
  if (!item_rows || !item_rows.length) return;

  // Clear old charts
  $("#meeting-chart1").empty();
  $("#custom-chart").empty();
  $("#custom-stack-chart").empty();
  $("#custom-stack-chart-balance_qty").empty();

  // Re-render all three charts
  if (!report.page.wrapper.find("#charts-container").length) {
    report.page.wrapper.find(".page-form").after(`
        <div id="charts-container" 
            style="display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr; height: 100vh; gap: 2px;">

          <!-- Box 1 (spans 2 rows) -->
          <div style="grid-row: span 2; ">
            <div id="meeting-chart1" style="height: 100%; padding: 10px;"></div>
          </div>

          <!-- Box 2 (custom-chart, top-right) -->
          <div>
            <div id="custom-chart" style="height: 100%;"></div>
          </div>

          <!-- Box 3 (custom-stack-chart, bottom-right) -->
          <div >
            <div id="custom-stack-chart" style="height: 100%;"></div>
          </div>
        </div>
        <br><br>
      `);
  }
  frappe.call({
    method:
      "ceramic.ceramic.report.sales_order_consolidated_dashboard.sales_order_consolidated_dashboard.get_custom_data",
    args: { filters: report.get_values() },
    callback: function (r) {
      console.log("response recieved");
      console.log(r.message);
      if (!r.message) return;

      let item_rows = r.message.data2 || [];

      create_pending_qty_region_chart(item_rows);
      // Render charts
      frappe.query_reports[
        "Sales Order Consolidated Dashboard"
      ].render_sales_chart(item_rows, report.get_values());
      frappe.query_reports[
        "Sales Order Consolidated Dashboard"
      ].render_customer_group_stack_chart(item_rows);
    },
  });
}

function buildSalesOrderHtml(data, mode) {
  let grand_total = {
    qty: 0,
    delivered: 0,
    remaining: 0,
    picked_qty: 0,
    picked_weight: 0,
    pending_pick: 0,
  };

  data.sort((a, b) => a.name.localeCompare(b.name));

  let all_orders_html = data
    .map((so) => {
      let rows = so.items
        .map((item) => {
          let delivered_qty = item.total_qty - item.pending_order_qty;
          let progress = item.total_qty
            ? Math.round(
                (item.picked_to_be_delivered_qty / item.total_qty) * 100
              )
            : 0;

          // ✅ Progress bar color
          let progressColor = "bg-danger";
          if (progress >= 75) progressColor = "bg-success";
          else if (progress >= 40) progressColor = "bg-warning";

          return `
            <style>
              .first-column {
                width: 400px; /* adjust this to match your content */
              }
              .numeric-column {
                text-align: right; /* right-align numbers */
              }
            </style>
            <tr>
              <td>${item.item_group}</td>
              <td class="numeric-column">${item.total_qty}</td>
              <td class="numeric-column">${delivered_qty}</td>
              <td class="numeric-column">${item.pending_order_qty}</td>
              <td class="numeric-column">${item.picked_to_be_delivered_qty}</td>
              <td class="numeric-column">${item.picked_to_be_delivered_weight.toFixed(
                1
              )}</td>
              <td class="numeric-column">${item.current_to_pick_qty}</td>
              <td>
                <div class="progress" style="height: 18px;">
                  <div class="progress-bar ${progressColor}" role="progressbar"
                    style="width: ${progress}%;"
                    aria-valuenow="${progress}"
                    aria-valuemin="0"
                    aria-valuemax="100">
                    ${progress}%
                  </div>
                </div>
              </td>
            </tr>`;
        })
        .join("");

      // 🔹 Per-order totals
      let total_qty = so.items.reduce((s, i) => s + i.total_qty, 0);
      let total_delivered = so.items.reduce(
        (s, i) => s + (i.total_qty - i.pending_order_qty),
        0
      );
      let total_remaining = so.items.reduce(
        (s, i) => s + i.pending_order_qty,
        0
      );
      let total_picked_qty = so.items.reduce(
        (s, i) => s + i.picked_to_be_delivered_qty,
        0
      );
      let total_picked_weight = so.items.reduce(
        (s, i) => s + i.picked_to_be_delivered_weight,
        0
      );
      let total_pending_pick = so.items.reduce(
        (s, i) => s + i.current_to_pick_qty,
        0
      );

      let table_progress = total_qty
        ? Math.round((total_picked_qty / total_qty) * 100)
        : 0;

      let tableProgressColor = "bg-danger";
      if (table_progress >= 75) tableProgressColor = "bg-success";
      else if (table_progress >= 40) tableProgressColor = "bg-warning";

      // ✅ Append order totals row
      rows += `
        <tr style="font-weight:bold; background:#f8f9fa;">
          <td>Total</td>
          <td class="numeric-column" >${total_qty}</td>
          <td class="numeric-column" >${total_delivered}</td>
          <td class="numeric-column" >${total_remaining}</td>
          <td class="numeric-column" >${total_picked_qty}</td>
          <td class="numeric-column" >${total_picked_weight.toFixed(1)}</td>
          <td class="numeric-column" >${total_pending_pick}</td>
          <td>
            <div class="progress" style="height: 18px;">
              <div class="progress-bar ${tableProgressColor}" role="progressbar"
                style="width: ${table_progress}%;"
                aria-valuenow="${table_progress}"
                aria-valuemin="0"
                aria-valuemax="100">
                ${table_progress}%
              </div>
            </div>
          </td>
        </tr>`;

      // 🔹 Update grand totals
      grand_total.qty += total_qty;
      grand_total.delivered += total_delivered;
      grand_total.remaining += total_remaining;
      grand_total.picked_qty += total_picked_qty;
      grand_total.picked_weight += total_picked_weight;
      grand_total.pending_pick += total_pending_pick;

      return `
        <div style="margin-bottom:2rem; border-bottom:1px solid #ccc; padding-bottom:1rem;">
          <div style="display:grid; grid-template-columns: 2fr 1fr; gap:1px; margin-bottom: 1rem;">
            <p><b>Sales Order :</b> 
              <a href="/app/sales-order/${so.name}" target="_blank">${
        so.name
      }</a>
            </p>
            <p><b>Company :</b> 
              <a href="/app/company/${so.company}" target="_blank">${
        so.company
      }</a>
            </p>
            <p><b>Order Date :</b> ${so.order_date}</p>
            <p><b>Delivery Date :</b> ${so.delivery_date || ""}</p>
          </div>
          <table class="table table-bordered table-sm">
            <thead>
              <tr>
                <th class="first-column">${
                  mode === "group" ? "Item Group" : "Item Code"
                }</th>
                <th>Total Qty</th>
                <th>Delivered Qty</th>
                <th>Remaining Qty</th>
                <th>Picked Qty</th>
                <th>Picked Weight</th>
                <th>Pending Pick Qty</th>
                <th>% Picked</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;
    })
    .join("");

  // 🔹 Grand Total Section
  let grand_progress = grand_total.qty
    ? Math.round((grand_total.picked_qty / grand_total.qty) * 100)
    : 0;

  let grandProgressColor = "bg-danger";
  if (grand_progress >= 75) grandProgressColor = "bg-success";
  else if (grand_progress >= 40) grandProgressColor = "bg-warning";

  all_orders_html += `
    <div style="position: sticky; bottom: 0; background: white; z-index: 10; padding-top: 0.5rem;">
      <h5 style="margin:0 0 0.5rem 0;">Consolidated Total</h5>
      <table class="table table-bordered table-sm" style="margin-bottom:0;">
        <thead>
          <tr>
            <th class="first-column">Consolidated</th>
            <th>Total Qty</th>
            <th>Delivered Qty</th>
            <th>Remaining Qty</th>
            <th>Picked Qty</th>
            <th>Picked Weight</th>
            <th>Pending Pick Qty</th>
            <th>Progress</th>
          </tr>
        </thead>
        <tbody>
          <tr style="font-weight:bold; background:#e9ecef;">
            <td><b>Total</b></td>
            <td class="numeric-column" >${grand_total.qty}</td>
            <td class="numeric-column" >${grand_total.delivered}</td>
            <td class="numeric-column" >${grand_total.remaining}</td>
            <td class="numeric-column" >${grand_total.picked_qty}</td>
            <td class="numeric-column" >${grand_total.picked_weight.toFixed(
              1
            )}</td>
            <td class="numeric-column" >${grand_total.pending_pick}</td>
            <td>
              <div class="progress" style="height: 18px;">
                <div class="progress-bar ${grandProgressColor}" role="progressbar"
                  style="width: ${grand_progress}%;"
                  aria-valuenow="${grand_progress}"
                  aria-valuemin="0"
                  aria-valuemax="100">
                  ${grand_progress}%
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>`;

  return all_orders_html;
}
