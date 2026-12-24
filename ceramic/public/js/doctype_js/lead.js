// Pencil on each call in the Lead's Activity timeline, to edit the call's "Spoke About" without opening Employee Fincall.
// A call shows as an Info comment that links to its Employee Fincall (/app/... on older calls, /desk/... on newer ones).
const CERAMIC_FINCALL_LINK = /employee-fincall\/([^"'?#/]+)/;

frappe.ui.form.on("Lead", {
	refresh(frm) {
		ceramic_watch_lead_calls(frm);
	},
});

function ceramic_watch_lead_calls(frm) {
	const wrapper = frm.timeline && frm.timeline.timeline_items_wrapper;
	if (!wrapper || !wrapper.length) return;

	// the timeline redraws itself on refresh and adds items on "Load more", so watch it instead of decorating once
	if (!frm.timeline.ceramic_call_observer) {
		frm.timeline.ceramic_call_observer = new MutationObserver(() => ceramic_add_call_edit_buttons(frm));
		frm.timeline.ceramic_call_observer.observe(wrapper[0], { childList: true, subtree: true });
	}
	ceramic_add_call_edit_buttons(frm);
}

function ceramic_add_call_edit_buttons(frm) {
	const wrapper = frm.timeline.timeline_items_wrapper;
	wrapper.find(".timeline-content a[href*='employee-fincall/']").each(function () {
		const $content = $(this).closest(".timeline-content");
		if ($content.find(".ceramic-edit-spoke-about").length) return;

		const match = ($(this).attr("href") || "").match(CERAMIC_FINCALL_LINK);
		if (!match) return;
		const fincall = decodeURIComponent(match[1]);

		$(`<button class="btn btn-xs btn-link ceramic-edit-spoke-about" title="${__("Edit Spoke About")}">
				${frappe.utils.icon("edit", "xs")}
			</button>`)
			.on("click", (e) => {
				e.preventDefault();
				e.stopPropagation();
				ceramic_edit_spoke_about(frm, fincall);
			})
			.appendTo($content);
	});
}

function ceramic_edit_spoke_about(frm, fincall) {
	frappe.call({
		method: "ceramic.ceramic.doc_events.lead.get_call_spoke_about",
		args: { lead: frm.doc.name, fincall: fincall },
		callback(r) {
			const dialog = new frappe.ui.Dialog({
				title: __("Spoke About ({0})", [fincall]),
				fields: [
					{
						fieldname: "spoke_about",
						fieldtype: "Small Text",
						label: __("Spoke About"),
						default: r.message || "",
					},
				],
				primary_action_label: __("Update"),
				primary_action(values) {
					frappe.call({
						method: "ceramic.ceramic.doc_events.lead.update_call_spoke_about",
						args: { lead: frm.doc.name, fincall: fincall, spoke_about: values.spoke_about || "" },
						freeze: true,
						callback() {
							dialog.hide();
							frappe.show_alert({ message: __("Spoke About updated"), indicator: "green" });
							// reloads the timeline, which now shows the new "Discussed" text
							frm.reload_doc();
						},
					});
				},
			});
			dialog.show();
		},
	});
}
