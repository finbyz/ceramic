"""Fill Delivery Note Item.pick_list_item from pl_detail on the old Delivery Note rows that need it, and only those.

ERPNext v16 recalculates Pick List Item delivered_qty from rows linked by pick_list_item only. Rows made before the
upgrade have only ceramic's pl_detail, so their qty is dropped at the next delivery on the same pick row.

A row is changed only when it is submitted, has no link, matches its Pick List row, and that pick row is
  - still open (picked more than delivered), so another delivery can come, or
  - already mixed with a delivery that has the link, so its delivered_qty may already be wrong.
Fully delivered rows are left alone. Drafts need nothing, delivery_note.set_pick_list_item_link fills them on save.

Only the link is filled, never a quantity. Pick rows that already show a wrong delivered_qty are listed under
needs_correction. It can be run again at any time. Not in patches.txt on purpose: take a backup and run it by hand.
It is a dry run unless dry_run is 0. System Manager only.

From the browser console, for sites without a terminal (Frappe Cloud):
	frappe.call({method: "ceramic.patches.backfill_pick_list_item_link.execute", args: {dry_run: 1}})
	frappe.call({method: "ceramic.patches.backfill_pick_list_item_link.rollback", args: {file_name: "<undo file>"}})
From a terminal:
	bench --site <site> execute ceramic.patches.backfill_pick_list_item_link.execute --kwargs "{'dry_run': 1}"
"""

import json
import os

import frappe
from frappe import _
from frappe.utils import cint, flt

BATCH_SIZE = 5000
FILE_PREFIX = "Pick_List_Link_Undo_File_"

AFFECTED_ROWS = """
	SELECT dni.name, dni.parent, dni.pl_detail
	FROM `tabDelivery Note Item` dni
	STRAIGHT_JOIN `tabPick List Item` pli ON pli.name = dni.pl_detail
	LEFT JOIN (
		SELECT DISTINCT pick_list_item FROM `tabDelivery Note Item` WHERE docstatus = 1 AND pick_list_item > ''
	) linked ON linked.pick_list_item = pli.name
	WHERE dni.docstatus = 1 AND dni.pl_detail > '' AND IFNULL(dni.pick_list_item, '') = ''
		AND pli.docstatus = 1 AND pli.item_code = dni.item_code AND pli.parent = dni.against_pick_list
		AND (pli.qty - pli.delivered_qty - IFNULL(pli.wastage_qty, 0) > 0.001 OR linked.pick_list_item IS NOT NULL)
"""


@frappe.whitelist(methods=["POST"])
def execute(dry_run=1):
	frappe.only_for("System Manager")
	rows = frappe.db.sql(AFFECTED_ROWS, as_dict=True)
	pick_rows = {r.pl_detail for r in rows}
	summary = frappe._dict(
		dry_run=cint(dry_run),
		rows_to_fill=len(rows),
		delivery_notes=len({r.parent for r in rows}),
		pick_rows=len(pick_rows),
		needs_correction=get_pick_rows_to_correct(),
	)
	if summary.dry_run or not rows:
		return summary

	# saved before any change, so rollback() can empty exactly these links again
	names = [r.name for r in rows]
	path = write_undo_file(names, summary)
	for batch in frappe.utils.create_batch(names, BATCH_SIZE):
		frappe.db.sql("""
			UPDATE `tabDelivery Note Item` SET pick_list_item = pl_detail
			WHERE name IN %s AND IFNULL(pick_list_item, '') = ''""", (tuple(batch),))
	summary.file_url = add_to_file_list(path)
	summary.undo_file = os.path.basename(path)
	frappe.db.commit()
	return summary


@frappe.whitelist(methods=["POST"])
def rollback(file_name):
	"""Empty the links that the run of this undo file filled."""
	frappe.only_for("System Manager")
	file_name = os.path.basename(file_name)
	if not (file_name.startswith(FILE_PREFIX) and file_name.endswith(".json")):
		frappe.throw(_("Not a Pick List link undo file: {0}").format(file_name))
	names = read_undo_file(frappe.get_site_path("private", "files", file_name))
	for batch in frappe.utils.create_batch(names, BATCH_SIZE):
		frappe.db.sql("""
			UPDATE `tabDelivery Note Item` SET pick_list_item = NULL
			WHERE name IN %s AND pick_list_item = pl_detail""", (tuple(batch),))
	frappe.db.commit()
	return {"rows_in_file": len(names)}


def get_pick_rows_to_correct():
	"""Pick rows whose delivered_qty is lower than their submitted Delivery Notes show. Listed only, never changed."""
	return frappe.db.sql("""
		SELECT pli.sales_order, pli.parent AS pick_list, pli.name AS pick_list_row, pli.item_code,
			pli.qty AS picked_qty, pli.delivered_qty, dn.qty AS delivery_note_qty
		FROM (
			SELECT IF(pick_list_item > '', pick_list_item, pl_detail) AS pick_row, SUM(stock_qty) AS qty
			FROM `tabDelivery Note Item`
			WHERE docstatus = 1 AND (pick_list_item > '' OR (pl_detail > '' AND against_pick_list > ''))
			GROUP BY pick_row
		) dn
		STRAIGHT_JOIN `tabPick List Item` pli ON pli.name = dn.pick_row
		WHERE pli.docstatus = 1 AND dn.qty > pli.delivered_qty + 0.001""", as_dict=True)


def add_to_file_list(path):
	"""Show the undo file in the File list. Frappe keeps its own copy, so deleting it there leaves the original."""
	name = os.path.basename(path)
	return frappe.get_doc({
		"doctype": "File", "file_name": name, "file_url": f"/private/files/{name}", "is_private": 1, "folder": "Home",
	}).insert(ignore_permissions=True).file_url


def write_undo_file(names, summary):
	"""Undo list that people can read too: what changed, why, how to undo, then every Delivery Note changed."""
	run_on = frappe.utils.now()[:19]
	name = f"{FILE_PREFIX}{run_on.replace(':', '-').replace(' ', '_')}.json"
	path = frappe.get_site_path("private", "files", name)
	notes = {}
	for batch in frappe.utils.create_batch(names, BATCH_SIZE):
		for d in frappe.db.sql("""
			SELECT dni.name, dni.parent, dni.idx, dni.item_code, dni.stock_qty, dni.against_sales_order, dni.pl_detail,
				dn.posting_date, dn.is_return, pli.parent AS pick_list
			FROM `tabDelivery Note Item` dni
			JOIN `tabDelivery Note` dn ON dn.name = dni.parent
			LEFT JOIN `tabPick List Item` pli ON pli.name = dni.pl_detail
			WHERE dni.name IN %s""", (tuple(batch),), as_dict=True):
			note = notes.setdefault(d.parent, {
				"Delivery Note": d.parent,
				"Date": str(d.posting_date),
				"Status": "Submitted Return" if d.is_return else "Submitted",
				"Rows": [],
			})
			note["Rows"].append({
				"Row No": d.idx,
				"Item": d.item_code,
				"Qty": flt(d.stock_qty),
				"Sales Order": d.against_sales_order or "",
				"Pick List": d.pick_list or "",
				"Link Added (Pick List Row ID)": d.pl_detail,
				"Delivery Note Row ID": d.name,
			})

	about = {
		"Title": "Pick List link update on old Delivery Notes - undo file",
		"Site": frappe.local.site,
		"Run On": run_on,
		"What Was The Problem": "Old Delivery Note rows did not have the link that ERPNext v16 uses to count delivered qty "
			"on a Pick List. So delivered qty could become too low, and delivered boxes could be unpicked.",
		"What Was Changed": "Only the empty field 'Pick List Item' (pick_list_item) on the rows below was filled.",
		"What Was Not Changed": "Quantities, rates, stock entries and accounts entries. Fully delivered rows and drafts "
			"did not need this change, so they are not in this file.",
		"Value Before": "Empty, on every row below",
		"Value After": "See 'Link Added (Pick List Row ID)' on each row",
		"Summary": {
			"Delivery Notes Changed": len(notes),
			"Rows Changed": len(names),
		},
		"How To Check One Delivery Note": "Search this file for the Delivery Note number, for example with Ctrl + F.",
		"Pick Lists That Still Need Correction By Hand": [
			{
				"Sales Order": d.sales_order,
				"Pick List": d.pick_list,
				"Item": d.item_code,
				"Pick List Shows Delivered": flt(d.delivered_qty),
				"Delivery Notes Show Delivered": flt(d.delivery_note_qty),
			}
			for d in summary.needs_correction
		] or "None",
		"If There Is A Problem": [
			"1. Note the Delivery Note, Sales Order and Pick List numbers.",
			"2. Send them to your ERPNext support team with this file.",
			"3. Do not edit this file. The undo uses the 'Delivery Note Row ID' values.",
		],
		"How To Undo Everything (support team only)": [
			"Take a backup first. Undo empties the links again, so the old problem can come back.",
			"Log in as a System Manager, open the browser console (F12) and run:",
			"frappe.call({method: 'ceramic.patches.backfill_pick_list_item_link.rollback', args: {file_name: '" + name + "'}})",
		],
	}
	# one line for each row, so the file stays readable in a plain text editor
	dump = lambda value: json.dumps(value, ensure_ascii=False)
	with open(path, "w", encoding="utf-8") as f:
		f.write('{\n"About This File": ' + json.dumps(about, indent=2, ensure_ascii=False) + ',\n\n"Delivery Notes Changed": [\n')
		for i, key in enumerate(sorted(notes, key=lambda n: (notes[n]["Date"], n), reverse=True)):
			note = notes[key]
			rows = ",\n".join("    " + dump(row) for row in sorted(note["Rows"], key=lambda x: x["Row No"]))
			head = dump({k: v for k, v in note.items() if k != "Rows"})[:-1]
			f.write((",\n\n" if i else "") + "  " + head + ', "Rows": [\n' + rows + "\n  ]}")
		f.write("\n]\n}\n")
	if sorted(read_undo_file(path)) != sorted(names):
		frappe.throw("Undo file is not complete. Nothing was changed.")
	return path


def read_undo_file(path):
	with open(path, encoding="utf-8") as f:
		data = json.load(f)
	return [row["Delivery Note Row ID"] for note in data["Delivery Notes Changed"] for row in note["Rows"]]
