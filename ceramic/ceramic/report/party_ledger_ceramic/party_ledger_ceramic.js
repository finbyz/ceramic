// Copyright (c) 2018, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

var d = new Date();
var dt = new Date(d.getFullYear(),d.getMonth(),1);
// function getUrlParameter(name) {
//     name = name.replace(/[\[]/, '\\[').replace(/[\]]/, '\\]');
//     var regex = new RegExp('[\\?&]' + name + '=([^&#]*)');
//     var results = regex.exec(location.search);
//     return results === null ? '' : decodeURIComponent(results[1].replace(/\+/g, ' '));
// };

frappe.query_reports["Party Ledger Ceramic"] = {
	"filters": [
		{
			"fieldname":"company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1,
			get_query: () => {
				var company = frappe.query_report.get_filter_value('company');
				return {
					filters: {
						'authority': 'Unauthorized'
					}
				}
			}
		},
		{
			"fieldname":"from_date",
			"label": __("From Date"),
			"fieldtype": "Date",	
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -3),
			"reqd": 1,
			"width": "40px"
		},
		{
			"fieldname":"to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.get_today(),
			"reqd": 1,
			"width": "40px"
		},
		{
			"fieldname":"party_type",
			"label": __("Party Type"),
			"fieldtype": "Link",
			"options": "Party Type",
			"default": "Customer",
			get_query: () => {
				return {
					filters: {
						name : ['in', ['Customer', 'Supplier']]
					}
				}
			},
			"on_change": function(){
				if (frappe.query_report.get_filter_value('party_type') == 'Customer'){
					frappe.query_report.get_filter('primary_customer').toggle(true)
					frappe.query_report.get_filter('party').toggle(false)
				}
				else{
					frappe.query_report.get_filter('party').toggle(true)
					frappe.query_report.get_filter('primary_customer').toggle(false)
				}
				frappe.query_report.refresh();				
			}
		},
		{
			"fieldname":"party",
			"label": __("Party"),
			"fieldtype": "Dynamic Link",
			"options": "party_type",
			"width": "80px",
			"hidden":1,
		},
		{
			"fieldname":"primary_customer",
			"label": __("Primary Customer"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": "80px",
			get_query: () => {
				return { query: "ceramic.controllers.queries.new_customer_query" }
			},
			"hidden":1,
		},
		{
			"label": __("Print With Item"),
			"fieldname": "print_with_item",
			"fieldtype": "Check"
		},	
		{
			"label": __("Show Unlinked Transactions"),
			"fieldname": "show_unlinked_transactions",
			"fieldtype": "Check",
			"default":1,
		},	
		{
			"label": __("Show Only Unlinked Transactions"),
			"fieldname": "show_only_unlinked_transactions",
			"fieldtype": "Check"
		},	
		{
			"label": __("Show Partywise Closing"),
			"fieldname": "show_party_wise_closing",
			"fieldtype": "Check"
		},	
		{
			"label": __("Show Conditional Balance"),
			"fieldname": "show_conditional_balance",
			"fieldtype": "Check",
		},	
		{
			"label": __("180 Days"),
			"fieldname": "180_days",
			"fieldtype": "Check"
		},	
	],
	onload: function(report){
		report.page.add_inner_button(__("Save Report"), function () {
      const button = report.page.inner_toolbar.find(`button:contains("${__("Save Report")}")`);
      
      // Disable the button immediately
      button.prop('disabled', true);

	  frappe.show_alert({ 
          message: __("Saving Report..."), 
          indicator: "green" 
        });
      
      // Set a timeout to show alert after 5 seconds
      const timeoutId = setTimeout(function() {
        frappe.show_alert({ 
          message: __("Working on report link..."), 
          indicator: "green" 
        });
      }, 5000);
      
      const report_data = report.data || []; // get the already loaded report data
	  const filters = report.get_values(); 

      frappe.call({
        method:
          "ceramic.ceramic.report.party_ledger_ceramic.party_ledger_ceramic.save_report",
        args: {
          filters: report.get_values(),
          data: report_data, // pass rows to server
        },
        callback: function (r) {

			if (r.exc) {
				frappe.msgprint(r.exc);
			}
          // Clear the timeout since we got a response
          clearTimeout(timeoutId);

		  frappe.show_alert({ 
			message: __("Report Saved"), 
			indicator: "green" 
			});
          
          console.log(r);
          if (!r.exc && r.message && r.message.status === "success") {
            const file_url = r.message.file_url;
			let partyValue = filters.party_type === "Customer" 
					? filters.primary_customer 
					: filters.party;
				 getPartyName(filters.party_type, partyValue).then(function(partyName) {
            console.log("Party Name:", partyName);

            // ✅ FIXED: use the fetched partyName instead of filters.primary_customer
            const party_display = partyName 
                ? partyName 
                : `All ${filters.party_type}`;

            const expiry_raw = frappe.datetime.add_days(frappe.datetime.get_today(), 2);
            const expiry_date = frappe.datetime.str_to_obj(expiry_raw);

            // Format as DD-MM-YYYY
            const formatted_expiry = `${String(expiry_date.getDate()).padStart(2, '0')}-${String(expiry_date.getMonth() + 1).padStart(2, '0')}-${expiry_date.getFullYear()}`;

            const message_html = `
                <div>
                    <p>${__("Report saved successfully!")}<br><br></p>
                    <p>Party: ${party_display}</p>
                    <p>Expiry: ${formatted_expiry}</p>
                    <p><a href="${file_url}" target="_blank">${file_url}</a></p>
                    <br>
                    <button class="btn btn-primary copy-url-btn">${__("Copy Details")}</button>
                </div>
            `;

            const d = frappe.msgprint({
                title: __("Success"),
                indicator: "green",
                message: message_html,
            });

            // Add event listener for the copy button after rendering
            d.$wrapper.find(".copy-url-btn").on("click", function () {
                const copy_text = `Party: ${party_display}\nExpiry: ${formatted_expiry}\nLink: ${file_url}`;

                navigator.clipboard.writeText(copy_text)
                    .then(() => {
                        frappe.show_alert({ message: __("Details copied to clipboard!"), indicator: "green" });
                    })
                    .catch((err) => {
                        console.error("Clipboard copy failed", err);
                        frappe.show_alert({ message: __("Failed to copy details"), indicator: "red" });
                    });
            });

            // Re-enable the button after msgprint is shown
            button.prop('disabled', false);
        })
        .catch(function(err) {
            console.error("Failed to get party name:", err);
            frappe.show_alert({ message: __("Failed to get party name"), indicator: "red" });
            button.prop('disabled', false);
        });

    } else {
        // Re-enable button even if message status is not success
        button.prop('disabled', false);
    }
},
		error: function() {
          // Clear the timeout on error too
          clearTimeout(timeoutId);
          
          // Re-enable button even if there's an error
          button.prop('disabled', false);
        }
      });
    });



		// var party_type = getUrlParameter("party_type");
		// var primary_customer = getUrlParameter("primary_customer");
		// console.log(party_type)
		// if(party_type){
		// 	setTimeout(()=>{
		// 		frappe.query_report.set_filter_value('party_type', party_type);
		// 	},300)
		// }
		// if(primary_customer){
			
		// 	setTimeout(()=>{
		// 		frappe.query_report.set_filter_value('party', primary_customer);
		// 	},300)
		// }
		if (frappe.query_report.get_filter_value('party_type') == 'Customer'){
			frappe.query_report.get_filter('primary_customer').toggle(true)
			frappe.query_report.get_filter('party').toggle(false)
		}
		else{
			frappe.query_report.get_filter('party').toggle(true)
			frappe.query_report.get_filter('primary_customer').toggle(false)
		}

		display_qr()
		frappe.call({
			method:"finbyzwhatsapp.whatsapp_manager.get_whatsapp_settings",
			args:{},
			callback: function(r){
				if (r.message ==true){
					report.page.add_menu_item(__('Send WhatsApp'), function() {
						whatsapp_dialog(report)
					});
				}
			}
		})
	
	}
};
function whatsapp_dialog(report){
    var dialog = new frappe.ui.Dialog({
        title: 'Send Whatsapp',
        no_submit_on_enter: true,
        width: 400,
        fields: [
            {label:'Mobile Number', fieldtype:'Data', fieldname:'number', reqd:1},
			{
				label:__("Message"),
				fieldtype:"Small Text",
				fieldname:"content",
				default:"**Do Not Reply Here** this is an unattended account"
			},
			{fieldtype: "Section Break"},
            {label:'',fieldtype:'Read Only',default:" Note : Please ensure that Internet Connection is available on your Whatsapp device."},
        ],
        primary_action_label: 'Send',
        primary_action(values) {
			
			var filters={};
			report.filters.forEach(function(lst){
				if (lst.value){
					filters[lst.fieldname] = lst.value
					}
					if (lst.fieldname=='print_with_item' && lst.last_value==1){
						filters[lst.fieldname] = lst.last_value
					}
				});
				frappe.call({
					method:"ceramic.ceramic.report.party_ledger_ceramic.party_ledger_ceramic.get_report_data_pdf",
					args:{
						"filters":filters
					},
					callback: function(d){
						let data = d.message[1]
						let columns = d.message[0]
						let print_settings = {"with_letter_head":0,"orientation":"Landscape"}
						const custom_format = report.report_settings.html_format
						const content = frappe.render_template(custom_format, {
							'title': "Party Ledger Ceramic",
							'subtitle':"Filters",
							'data': data,
							'columns': columns,
							'filters':filters,
							'can_use_smaller_font': false
						});
						const base_url = frappe.urllib.get_base_url();
						const print_css = frappe.boot.print_css;
						const html = frappe.render_template('print_template', {
							title: "Party Ledger Ceramic",
							content: content,
							base_url: base_url,
							print_css: print_css,
							print_settings:{"with_letter_head":0,"orientation":"Landscape"},
							landscape:true,
							lang: frappe.boot.lang,
							layout_direction: frappe.utils.is_rtl() ? "rtl" : "ltr",
							columns: d.message[0],
							can_use_smaller_font: false 
					});
					
					frappe.call({
						method:"ceramic.ceramic.report.party_ledger_ceramic.party_ledger_ceramic.generate_report_pdf",
						args:{
							"html":html,
							'filters':filters
						},
						callback: function(p){
							var v = dialog.get_values();
							frappe.show_alert({message:__("Starting Whatsapp..."), indicator:'green'})
							frappe.call({
								method:"ceramic.ceramic.report.party_ledger_ceramic.party_ledger_ceramic.get_report_pdf_whatsapp",
								args:{
									mobile_number:v.number,
									content:String(v.content) || false,
									file_url:p.message.file_url,
									file_name:p.message.file_name,
									filters:p.message.filters
								},
								callback: function(r){
									if (r.message){
										frappe.show_alert({message:__("Please Check Whatsapp Error Here: "+ "<a href = " +r.message + ">Click Here</a>"), indicator:'red'})
									}
								}
							})
						}
					})
				}
			})
		dialog.hide()
    }
    });
    dialog.show();
};

function display_qr(){
	let event = String('Party Ledger Ceramic' + frappe.session.user)
    frappe.realtime.on(event, function(data) {
        var d = frappe.msgprint({
            title: __('Scan below QR Code in Whatsapp Web'),
            message: data,
            // "<img src='/private/files/'"+frappe.session.user + "'.png' alt='No Image'>",
            primary_action:{
                action(values) {
                    d.hide()
                }
            }
        });    
        setTimeout(function(){$(".modal.fade.in").modal('hide');},10000)    
    })
};

function create_account_reco(posting_date,company,alternate_company,account,alternate_account,reconciled_amount,alternate_reconciled_amount,party_type,party) {
	frappe.confirm(
		__('<h4><b>Are you sure you want to Create Account Reco Entry ?</b></h4>' +'<br/>\
		Posting Date: <b>' + posting_date + '</b><br/>' + 
		'Company: <b>' + alternate_company + '</b><br/>' + 
		'Account: <b>' + alternate_account + '</b><br/>' + 
		'Reconciled Amount: <b>' + alternate_reconciled_amount + '</b><br/>' + 
		'Party Type: <b>'+ party_type + '</b><br/>' + 
		'Party: <b>'+ party + '</b>'),
		function(){
			frappe.call({
				method:"ceramic.ceramic.report.party_ledger_ceramic.party_ledger_ceramic.create_account_reco_entry",
				freeze:true,
				args:{
					"posting_date":posting_date,
					"company":company,
					"alternate_company":alternate_company,
					"account":account,
					"alternate_account":alternate_account,
					"reconciled_amount":reconciled_amount,
					"alternate_reconciled_amount":alternate_reconciled_amount,
					"party_type":party_type,
					"party":party
				}
			})
		}
	)

	
}

frappe.realtime.on("whatsapp_alert", (data) => {
    frappe.show_alert({
        message: __(data.message),
        indicator: data.indicator || 'green'
    });
});

frappe.realtime.on("whatsapp_error", (data) => {
    frappe.show_alert({
        message: __(data.message),
        indicator: data.indicator || 'green'
    });
});

async function getPartyName(party_type, party_id) {
    let doctype, name_field;

	console.log(party_id);

    if (party_type === "Customer") {
        doctype = "Customer";
        name_field = "customer_name";
    } else if (party_type === "Supplier") {
        doctype = "Supplier";
        name_field = "supplier_name";
    } else {
        throw new Error("Invalid party type");
    }

    try {
        const r = await frappe.call({
            method: "frappe.client.get",
            args: {
                doctype: doctype,
                name: party_id
            }
        });

        if (r.message && r.message[name_field]) {
            return r.message[name_field];
        } else {
            return null;
        }
    } catch (error) {
        console.error("Error fetching party name:", error);
        return null;
    }
}
