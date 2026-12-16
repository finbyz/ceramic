import frappe
from frappe import _
from frappe.utils import flt, cint
import json
from erpnext.controllers.accounts_controller import set_order_defaults, validate_and_delete_children
from ceramic.ceramic.doc_events.pick_list import unpick_item,unpick_qty_comment
from frappe.utils import get_url_to_form
from erpnext.buying.utils import update_last_purchase_rate  # NewV16: was used but never imported (NameError on PO)


def update_delivered_percent(self):
    qty = 0
    delivered_qty = 0
    if self.locations:
        for index, item in enumerate(self.locations):
            qty += item.qty
            delivered_qty += item.delivered_qty

            item.db_set('idx', index + 1)

        try:
            self.db_set('per_delivered', (delivered_qty / qty) * 100)
        except:
            self.db_set('per_delivered', 0)

@frappe.whitelist()
def update_child_price(tax_paid, tax_paid_from_si, parent_doctype, trans_items, parent_doctype_name, payment_terms_template_si, child_docname="items",sqf_price_list_rate=0,discount=0):
    data = json.loads(trans_items)
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows
    
    # Store the current taxes_and_charges value
    current_taxes_and_charges = parent.taxes_and_charges
    
    price_dict={}
    # discount_dict={}
    sqf_dict={}
    sqf_price_list_rate_dict={}
    discount_dict={}
    item_group_list=[]
    for item in data:
        if item.get("item_group") not in price_dict.keys():
            price_dict[item.get("item_group")]=item.get("rate")
            item_group_list.append(item.get("item_group"))
    for item in data:
        if item.get("item_group") not in sqf_dict.keys():
            sqf_dict[item.get("item_group")]=item.get("sqf_rate")
    # for item in data:
    #     if item.get("item_group") not in discount_dict.keys():
    #         discount_dict[item.get("item_group")]=item.get("discount_rate")
    for item in data:
        if item.get("item_group") not in sqf_price_list_rate_dict.keys():
            sqf_price_list_rate_dict[item.get("item_group")]=item.get("sqf_price_list_rate")
    for item in data:
        if item.get("item_group") not in discount_dict.keys():
            discount_dict[item.get("item_group")]=item.get("discount")

    comment = ''
    parent_table= frappe.db.get_all("Sales Order Item",{'parent':parent_doctype_name})
    for child_item in parent_table:
        child_doc=frappe.get_doc("Sales Order Item", child_item)
        if child_doc.item_group in item_group_list:
            if item.get('rate') != child_doc.rate:
                comment += f"Rate Changed in Item Group: {item.get('item_group')} , "
            if item.get('sqf_rate') != child_doc.sqf_rate :
                comment += f"SQF Rate Changed for Item Goups: {item.get('item_group')} , "
            # if item.get('discount_rate') != child_doc.discounted_rate :
            #     comment += f"Discounted Rate Changed for Item Goups: {item.get('item_group')} , "

            if item.get("item_group") not in item_group_list:
                item_group_list.append(child_doc.item_group)

            if not flt(price_dict[child_doc.item_group]):
                    price_dict[child_doc.item_group] = child_doc.rate
            precision = child_doc.precision("rate") or 2

            if flt(child_doc.billed_amt, precision) > flt(flt(price_dict[child_doc.item_group]) * flt(child_doc.get("qty")), precision):
                frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
                            .format(child_doc.idx, child_doc.item_code))
            else:
                child_doc.sqf_rate = flt(sqf_dict[child_doc.item_group])
                if child_doc.sqf_rate:
                    sqf_calculation=frappe.db.get_value("Item Group",child_doc.item_group,'sqf_calculation')
                    child_doc.rate = flt(sqf_dict[child_doc.item_group] * (sqf_calculation or 15.5))
                else:
                    child_doc.rate = flt(price_dict[child_doc.item_group])
                child_doc.discounted_rate = flt(discount_dict[child_doc.item_group])

            if price_dict[child_doc.item_group]:
                child_doc.rate = flt(price_dict[child_doc.item_group])
            if discount_dict[child_doc.item_group]:
                child_doc.discount_amount=flt(discount_dict[child_doc.item_group])
 
            child_doc.discounted_amount = child_doc.real_qty * child_doc.discounted_rate
            child_doc.discounted_net_amount = child_doc.discounted_amount
            if sqf_price_list_rate_dict.get(child_doc.item_group):
                child_doc.sqf_price_list_rate = flt(sqf_price_list_rate_dict[child_doc.item_group])
                # frappe.msgprint(f"SQF Price List Rate Changed for Item Goups: {child_doc.item_group} , ")
            if discount_dict.get(child_doc.item_group):
                child_doc.discount = flt(discount_dict[child_doc.item_group])
                # frappe.msgprint(f"Discount Changed for Item Goups: {child_doc.item_group} , ")
            if flt(child_doc.price_list_rate):
                if flt(child_doc.rate) > flt(child_doc.price_list_rate):
                    child_doc.discount_percentage = 0
                    child_doc.margin_type = "Amount"
                    child_doc.margin_rate_or_amount = flt(child_doc.rate - child_doc.price_list_rate,
                        child_doc.precision("margin_rate_or_amount"))
                    child_doc.rate_with_margin = child_doc.rate
                else:
                    child_doc.discount_percentage = flt((1 - flt(child_doc.rate) / flt(child_doc.price_list_rate)) * 100.0,
                        child_doc.precision("discount_percentage"))
                    child_doc.discount_amount = flt(child_doc.price_list_rate) - flt(child_doc.rate)
                    child_doc.margin_type = ""
                    child_doc.margin_rate_or_amount = 0
                    child_doc.rate_with_margin = 0

            child_doc.flags.ignore_validate_update_after_submit = True
            child_doc.save()
        else:
            frappe.throw("Not Permitted to change Item Group")

    if int(tax_paid):
        parent.db_set('tax_paid', tax_paid)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid)
    elif int(tax_paid_from_si):
        parent.db_set("tax_paid", tax_paid_from_si)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid_from_si)
    
    if comment:
        comment_doc = frappe.new_doc("Comment")
        comment_doc.comment_type = "Info"
        comment_doc.comment_email = frappe.session.user
        comment_doc.reference_doctype = "Sales Order"
        comment_doc.reference_name = parent_doctype_name
        comment_doc.content = ":" + comment
        comment_doc.save()
        
    parent.calculate_taxes_and_totals()
    
    # Restore the original taxes_and_charges value
    parent.taxes_and_charges = current_taxes_and_charges
    
    frappe.db.set_value("Sales Order", parent_doctype_name, "tax_paid", tax_paid_from_si)
 
    parent_doctype = "Sales Order"
    parent.reload()
    parent.flags.ignore_validate_update_after_submit = True
    parent.flags.ignore_permissions = True
    parent.set_qty_as_per_stock_uom()
    parent.calculate_taxes_and_totals()
    if parent_doctype == "Sales Order":
        parent.set_gross_profit()
    frappe.get_doc('Authorization Control').validate_approving_authority(parent.doctype,
        parent.company, parent.base_grand_total)

    parent.set_payment_schedule()
    if parent_doctype == 'Purchase Order':
        parent.validate_minimum_order_qty()
        parent.validate_budget()
        if parent.is_against_so():
            parent.update_status_updater()
    else:
        parent.check_credit_limit()
    parent.save()

    if parent_doctype == 'Purchase Order':
        update_last_purchase_rate(parent, is_submit = 1)
        parent.update_prevdoc_status()
        parent.update_requested_qty()
        parent.update_ordered_qty()
        parent.update_ordered_and_reserved_qty()
        parent.update_receiving_percentage()
        if parent.is_subcontracted == "Yes":
            parent.update_reserved_qty_for_subcontract()
    else:
        parent.update_reserved_qty()
        parent.update_project()
        parent.update_prevdoc_status('submit')
        parent.update_delivery_status()

    parent.update_blanket_order()
    parent.update_billing_percentage()
    parent.set_status()

@frappe.whitelist()
def update_child_price_sales_invoice(tax_paid, tax_paid_from_si, parent_doctype, trans_items, parent_doctype_name, payment_terms_template_si, child_docname="items"):
    data = json.loads(trans_items)
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows
    price_dict={}
    discount_dict={}
    sqf_dict={}
    item_group_list=[]
    for item in data:
        if item.get("item_group") not in price_dict.keys():
            price_dict[item.get("item_group")]=item.get("rate")
            item_group_list.append(item.get("item_group"))
    for item in data:
        if item.get("item_group") not in sqf_dict.keys():
            sqf_dict[item.get("item_group")]=item.get("sqf_rate")
    for item in data:
        if item.get("item_group") not in discount_dict.keys():
            discount_dict[item.get("item_group")]=item.get("discount_rate")

    comment = ''
    parent_table= frappe.db.get_all("Sales Invoice Item",{'parent':parent_doctype_name})
    for child_item in parent_table:
        child_doc=frappe.get_doc("Sales Invoice Item", child_item)
        if child_doc.item_group in item_group_list:
            if item.get('rate') != child_doc.rate:
                comment += f"Rate Changed in Item Group: {item.get('item_group')} , "
            if item.get('sqf_rate') != child_doc.sqf_rate :
                comment += f"SQF Rate Changed for Item Goups: {item.get('item_group')} , "
            if item.get('discount_rate') != child_doc.discounted_rate :
                comment += f"Discounted Rate Changed for Item Goups: {item.get('item_group')} , "
            # if item.get('item_group') != child_doc.item_code:
            # 	comment += f""" Item Change From {frappe.bold(child_doc.item_code)} to {item.get('item_group')}. """
                # href='{get_url_to_form("Item Group", child_doc.item_group)}'
                # href='{frappe.bold(get_url_to_form("Item Group", item.get("item_group")))}'

            if item.get("item_group") not in item_group_list:
                item_group_list.append(child_doc.item_group)

            if not flt(price_dict[child_doc.item_group]):
                    price_dict[child_doc.item_group] = child_doc.rate
            precision = child_doc.precision("rate") or 2

            # if flt(child_doc.billed_amt, precision) > flt(flt(price_dict[child_doc.item_group]) * flt(child_doc.get("qty")), precision):
            # 	frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
            # 				.format(child_doc.idx, child_doc.item_code))
            # else:
            child_doc.sqf_rate = flt(sqf_dict[child_doc.item_group])
            if child_doc.sqf_rate:
                sqf_calculation=frappe.db.get_value("Item Group",child_doc.item_group,'sqf_calculation')
                child_doc.rate = flt(sqf_dict[child_doc.item_group] * (sqf_calculation or 15.5))
            else:
                child_doc.rate = flt(price_dict[child_doc.item_group])
            child_doc.discounted_rate = flt(discount_dict[child_doc.item_group])

            if price_dict[child_doc.item_group]:
                child_doc.rate = flt(price_dict[child_doc.item_group])
            if discount_dict[child_doc.item_group]:
                child_doc.discount_amount=flt(discount_dict[child_doc.item_group])
            
            child_doc.discounted_amount = child_doc.real_qty * child_doc.discounted_rate
            child_doc.discounted_net_amount = child_doc.discounted_amount

            if flt(child_doc.price_list_rate):
                if flt(child_doc.rate) > flt(child_doc.price_list_rate):
                    #  if rate is greater than price_list_rate, set margin
                    #  or set discount
                    child_doc.discount_percentage = 0

                    child_doc.margin_type = "Amount"
                    child_doc.margin_rate_or_amount = flt(child_doc.rate - child_doc.price_list_rate,
                        child_doc.precision("margin_rate_or_amount"))
                    child_doc.rate_with_margin = child_doc.rate
                else:
                    child_doc.discount_percentage = flt((1 - flt(child_doc.rate) / flt(child_doc.price_list_rate)) * 100.0,
                        child_doc.precision("discount_percentage"))
                    child_doc.discount_amount = flt(child_doc.price_list_rate) - flt(child_doc.rate)

                    child_doc.margin_type = ""
                    child_doc.margin_rate_or_amount = 0
                    child_doc.rate_with_margin = 0


            child_doc.flags.ignore_validate_update_after_submit = True
            child_doc.save()
        else:
            frappe.throw("Not Permitted to change Item Group")
    # parent.db_set("payment_terms_template", payment_terms_template_si)
    if int(tax_paid):
        parent.db_set('tax_paid', tax_paid)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid)
    elif int(tax_paid_from_si):
        parent.db_set("tax_paid", tax_paid_from_si)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid_from_si)
    if comment :
        comment_doc = frappe.new_doc("Comment")
        comment_doc.comment_type = "Info"
        comment_doc.comment_email = frappe.session.user
        comment_doc.reference_doctype = "Sales Invoice"
        comment_doc.reference_name = parent_doctype_name

        comment_doc.content =  ":" +comment

        comment_doc.save()
    parent.calculate_taxes_and_totals()



    parent_doctype= "Sales Invoice"
    parent.reload()
    parent.flags.ignore_validate_update_after_submit = True
    parent.flags.ignore_permissions = True
    parent.set_qty_as_per_stock_uom()
    parent.calculate_taxes_and_totals()
    if parent_doctype == "Sales Invoice":
        parent.set_gross_profit()
    parent.calculate_taxes_and_totals()
    parent.save()
    # parent.update_blanket_order()
    # parent.update_billing_percentage()
    # parent.set_status()
@frappe.whitelist()
def update_child_price_sales_invoice_item(tax_paid, tax_paid_from_si, parent_doctype, trans_items, parent_doctype_name, payment_terms_template_si, child_docname="items"):
    data = json.loads(trans_items)
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows
    price_dict={}
    discount_dict={}
    sqf_dict={}
    item_code_list=[]
    for item in data:
        if item.get("item_code") not in price_dict.keys():
            price_dict[item.get("item_code")]=item.get("rate")
            item_code_list.append(item.get("item_code"))
    for item in data:
        if item.get("item_code") not in sqf_dict.keys():
            sqf_dict[item.get("item_code")]=item.get("sqf_rate")
    for item in data:
        if item.get("item_code") not in discount_dict.keys():
            discount_dict[item.get("item_code")]=item.get("discount_rate")

    comment = ''
    parent_table= frappe.db.get_all("Sales Invoice Item",{'parent':parent_doctype_name})
    for child_item in parent_table:
        child_doc=frappe.get_doc("Sales Invoice Item", child_item)
        if child_doc.item_code in item_code_list:
            if item.get('rate') != child_doc.rate:
                comment += f"Rate Changed in Item Code: {item.get('item_code')} , "
            if item.get('sqf_rate') != child_doc.sqf_rate :
                comment += f"SQF Rate Changed for Item Code: {item.get('item_code')} , "
            if item.get('discount_rate') != child_doc.discounted_rate :
                comment += f"Discounted Rate Changed for Item Code: {item.get('item_code')} , "
            # if item.get('item_group') != child_doc.item_code:
            # 	comment += f""" Item Change From {frappe.bold(child_doc.item_code)} to {item.get('item_group')}. """
                # href='{get_url_to_form("Item Group", child_doc.item_group)}'
                # href='{frappe.bold(get_url_to_form("Item Group", item.get("item_group")))}'

            if item.get("item_code") not in item_code_list:
                item_code_list.append(child_doc.item_code)

            if not flt(price_dict[child_doc.item_code]):
                    price_dict[child_doc.item_code] = child_doc.rate
            precision = child_doc.precision("rate") or 2

            # if flt(child_doc.billed_amt, precision) > flt(flt(price_dict[child_doc.item_group]) * flt(child_doc.get("qty")), precision):
            # 	frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
            # 				.format(child_doc.idx, child_doc.item_code))
            # else:
            child_doc.sqf_rate = flt(sqf_dict[child_doc.item_code])
            if child_doc.sqf_rate:
                sqf_calculation=frappe.db.get_value("Item Group",child_doc.item_group,'sqf_calculation')
                child_doc.rate = flt(sqf_dict[child_doc.item_code] * (sqf_calculation or 15.5))
            else:
                child_doc.rate = flt(price_dict[child_doc.item_code])
            child_doc.discounted_rate = flt(discount_dict[child_doc.item_code])

            if price_dict[child_doc.item_code]:
                child_doc.rate = flt(price_dict[child_doc.item_code])
            if discount_dict[child_doc.item_code]:
                child_doc.discount_amount=flt(discount_dict[child_doc.item_code])
            
            child_doc.discounted_amount = child_doc.real_qty * child_doc.discounted_rate
            child_doc.discounted_net_amount = child_doc.discounted_amount

            if flt(child_doc.price_list_rate):
                if flt(child_doc.rate) > flt(child_doc.price_list_rate):
                    #  if rate is greater than price_list_rate, set margin
                    #  or set discount
                    child_doc.discount_percentage = 0

                    child_doc.margin_type = "Amount"
                    child_doc.margin_rate_or_amount = flt(child_doc.rate - child_doc.price_list_rate,
                        child_doc.precision("margin_rate_or_amount"))
                    child_doc.rate_with_margin = child_doc.rate
                else:
                    child_doc.discount_percentage = flt((1 - flt(child_doc.rate) / flt(child_doc.price_list_rate)) * 100.0,
                        child_doc.precision("discount_percentage"))
                    child_doc.discount_amount = flt(child_doc.price_list_rate) - flt(child_doc.rate)

                    child_doc.margin_type = ""
                    child_doc.margin_rate_or_amount = 0
                    child_doc.rate_with_margin = 0


            child_doc.flags.ignore_validate_update_after_submit = True
            child_doc.save()
        else:
            frappe.throw("Not Permitted to change Item Code")
    if int(tax_paid):
        parent.db_set('tax_paid', tax_paid)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid)
    elif int(tax_paid_from_si):
        parent.db_set("tax_paid", tax_paid_from_si)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid_from_si)
    if comment :
        comment_doc = frappe.new_doc("Comment")
        comment_doc.comment_type = "Info"
        comment_doc.comment_email = frappe.session.user
        comment_doc.reference_doctype = "Sales Invoice"
        comment_doc.reference_name = parent_doctype_name

        comment_doc.content =  ":" +comment

        comment_doc.save()
    parent.calculate_taxes_and_totals()



    parent_doctype= "Sales Invoice"
    parent.reload()
    parent.flags.ignore_validate_update_after_submit = True
    parent.flags.ignore_permissions = True
    parent.set_qty_as_per_stock_uom()
    parent.calculate_taxes_and_totals()
    if parent_doctype == "Sales Invoice":
        parent.set_gross_profit()
    parent.calculate_taxes_and_totals()
    parent.db_set("payment_terms_template", payment_terms_template_si)
    parent.save()
    # parent.update_blanket_order()
    # parent.update_billing_percentage()
    # parent.set_status()


@frappe.whitelist()
def update_child_price_delivery_note(tax_paid, tax_paid_from_si, parent_doctype, trans_items, parent_doctype_name, payment_terms_template_si, child_docname="items"):
    data = json.loads(trans_items)
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows
    price_dict={}
    discount_dict={}
    sqf_dict={}
    item_group_list=[]
    for item in data:
        if item.get("item_group") not in price_dict.keys():
            price_dict[item.get("item_group")]=item.get("rate")
            item_group_list.append(item.get("item_group"))
    for item in data:
        if item.get("item_group") not in sqf_dict.keys():
            sqf_dict[item.get("item_group")]=item.get("sqf_rate")
    for item in data:
        if item.get("item_group") not in discount_dict.keys():
            discount_dict[item.get("item_group")]=item.get("discount_rate")

    comment = ''
    parent_table= frappe.db.get_all("Delivery Note Item",{'parent':parent_doctype_name})
    for child_item in parent_table:
        child_doc=frappe.get_doc("Delivery Note Item", child_item)
        if child_doc.item_group in item_group_list:
            if item.get('rate') != child_doc.rate:
                comment += f"Rate Changed in Item Group: {item.get('item_group')} , "
            if item.get('sqf_rate') != child_doc.sqf_rate :
                comment += f"SQF Rate Changed for Item Goups: {item.get('item_group')} , "
            if item.get('discount_rate') != child_doc.discounted_rate :
                comment += f"Discounted Rate Changed for Item Goups: {item.get('item_group')} , "
            # if item.get('item_group') != child_doc.item_code:
            # 	comment += f""" Item Change From {frappe.bold(child_doc.item_code)} to {item.get('item_group')}. """
                # href='{get_url_to_form("Item Group", child_doc.item_group)}'
                # href='{frappe.bold(get_url_to_form("Item Group", item.get("item_group")))}'

            if item.get("item_group") not in item_group_list:
                item_group_list.append(child_doc.item_group)

            if not flt(price_dict[child_doc.item_group]):
                    price_dict[child_doc.item_group] = child_doc.rate
            precision = child_doc.precision("rate") or 2

            # if flt(child_doc.billed_amt, precision) > flt(flt(price_dict[child_doc.item_group]) * flt(child_doc.get("qty")), precision):
            # 	frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
            # 				.format(child_doc.idx, child_doc.item_code))
            # else:
            child_doc.sqf_rate = flt(sqf_dict[child_doc.item_group])
            if child_doc.sqf_rate:
                sqf_calculation=frappe.db.get_value("Item Group",child_doc.item_group,'sqf_calculation')
                child_doc.rate = flt(sqf_dict[child_doc.item_group] * (sqf_calculation or 15.5))
            else:
                child_doc.rate = flt(price_dict[child_doc.item_group])
            child_doc.discounted_rate = flt(discount_dict[child_doc.item_group])

            if price_dict[child_doc.item_group]:
                child_doc.rate = flt(price_dict[child_doc.item_group])
            if discount_dict[child_doc.item_group]:
                child_doc.discount_amount=flt(discount_dict[child_doc.item_group])
            
            child_doc.discounted_amount = child_doc.real_qty * child_doc.discounted_rate
            child_doc.discounted_net_amount = child_doc.discounted_amount

            if flt(child_doc.price_list_rate):
                if flt(child_doc.rate) > flt(child_doc.price_list_rate):
                    #  if rate is greater than price_list_rate, set margin
                    #  or set discount
                    child_doc.discount_percentage = 0

                    child_doc.margin_type = "Amount"
                    child_doc.margin_rate_or_amount = flt(child_doc.rate - child_doc.price_list_rate,
                        child_doc.precision("margin_rate_or_amount"))
                    child_doc.rate_with_margin = child_doc.rate
                else:
                    child_doc.discount_percentage = flt((1 - flt(child_doc.rate) / flt(child_doc.price_list_rate)) * 100.0,
                        child_doc.precision("discount_percentage"))
                    child_doc.discount_amount = flt(child_doc.price_list_rate) - flt(child_doc.rate)

                    child_doc.margin_type = ""
                    child_doc.margin_rate_or_amount = 0
                    child_doc.rate_with_margin = 0


            child_doc.flags.ignore_validate_update_after_submit = True
            child_doc.save()
        else:
            frappe.throw("Not Permitted to change Item Group")
    for row in parent.items:
        row.image = None
    # parent.db_set("payment_terms_template", payment_terms_template_si)
    if int(tax_paid):
        parent.db_set('tax_paid', tax_paid)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid)
    elif int(tax_paid_from_si):
        parent.db_set("tax_paid", tax_paid_from_si)
        frappe.db.set_value("Delivery Note", parent_doctype_name, "tax_paid", tax_paid_from_si)
    if comment :
        comment_doc = frappe.new_doc("Comment")
        comment_doc.comment_type = "Info"
        comment_doc.comment_email = frappe.session.user
        comment_doc.reference_doctype = "Delivery Note"
        comment_doc.reference_name = parent_doctype_name

        comment_doc.content =  ":" +comment

        comment_doc.save()
    parent.calculate_taxes_and_totals()



    parent_doctype= "Delivery Note"
    parent.reload()
    parent.flags.ignore_validate_update_after_submit = True
    parent.flags.ignore_permissions = True
    parent.set_qty_as_per_stock_uom()
    parent.calculate_taxes_and_totals()
    if parent_doctype == "Delivery Note":
        parent.set_gross_profit()
    parent.calculate_taxes_and_totals()
    parent.save()
    # parent.update_blanket_order()
    # parent.update_billing_percentage()
    # parent.set_status()


# @frappe.whitelist()
# def update_child_qty_rate(parent_doctype, trans_items, parent_doctype_name, child_docname="items",from_js=None):
#     data = json.loads(trans_items)
#     if from_js:
#         frappe.flags.ignore_contract_status_submit = True
#     sales_doctypes = ['Sales Order', 'Sales Invoice', 'Delivery Note', 'Quotation']
#     parent = frappe.get_doc(parent_doctype, parent_doctype_name)

#     validate_and_delete_children(parent, data)

#     for d in data:
#         new_child_flag = False
#         if not d.get('item_code'):
#             frappe.throw("Please Enter Item Code Properly.")
            
#         if not d.get("docname"):
#             new_child_flag = True
#             child_doctype = "Sales Order Item" if parent_doctype == "Sales Order" else "Purchase Order Item" 
#             child_item = set_order_defaults(parent_doctype, parent_doctype_name, child_doctype, child_docname, d)
#             # if parent_doctype == "Sales Order":
#             # 	child_item  = set_sales_order_defaults(parent_doctype, parent_doctype_name, child_docname, d)
#             # if parent_doctype == "Purchase Order":
#             # 	child_item = set_purchase_order_defaults(parent_doctype, parent_doctype_name, child_docname, d)
    
#         else:
#             child_item = frappe.get_doc(parent_doctype + ' Item', d.get("docname"))
            
#             if child_item.item_code != d.get("item_code"):
#                 frappe.throw("Please delete old item row and add new row for item change")

#             if child_item.item_code == d.get("item_code") and (not d.get("rate") or flt(child_item.get("rate")) == flt(d.get("rate"))) and flt(child_item.get("qty")) == flt(d.get("qty")) and flt(child_item.get("discounted_rate")) == flt(d.get("discounted_rate")) and flt(child_item.get("real_qty")) == flt(d.get("real_qty")) and flt(child_item.get("sqf_rate")) == flt(d.get("sqf_rate")):
#                 continue
#         child_item.sqf_price_list_rate = flt(d.get("sqf_price_list_rate"))
#         child_item.discount = flt(d.get("discount"))
#         # frappe.msgprint(f"SQF Price List Rate: {child_item.sqf_price_list_rate} , Discount: {child_item.discount}")
#         comment = ''
        
#         if d.get('item_code') != child_item.item_code:
#             comment += f""" Item Change From <a href='{get_url_to_form("Item", child_item.item_code)}'>{frappe.bold(child_item.item_code)}</a> to <a href='{frappe.bold(get_url_to_form("Item", d.get("item_code")))}'>{d.get('item_code')}.</a>"""
#         if d.get('qty') != child_item.qty:
#             comment += f" Qty Change From {child_item.qty} to {d.get('qty')}."
#         if d.get('rate') != child_item.rate or d.get('discounted_rate') != child_item.discounted_rate:
#             comment += f" Rate Changed in Item: {d.get('item_code')}"
#         if d.get('sqf_rate') != child_item.sqf_rate or d.get('discounted_rate') != child_item.discounted_rate:
#             comment += f"SQF Rate Changed in Item: {d.get('item_code')}"

#         if parent_doctype == "Sales Order" and flt(d.get("qty")) < flt(child_item.delivered_qty):
#             frappe.throw(_("Cannot set quantity less than delivered quantity"))

#         if parent_doctype == "Purchase Order" and flt(d.get("qty")) < flt(child_item.received_qty):
#             frappe.throw(_("Cannot set quantity less than received quantity"))
        
#         # if parent_doctype == "Sales Order" and flt(d.get("real_qty")) < flt(child_item.delivered_real_qty):
#         # 	frappe.throw(_("Cannot set real quantity less than delivered real quantity"))

#         # if parent_doctype == "Sales Order" and (flt(d.get("real_qty")) - flt(child_item.delivered_real_qty)) > (flt(d.get("qty")) - flt(child_item.delivered_qty)):
#         # 	frappe.throw(_("Real Qty difference cannot be grater than Qty difference"))

#         if parent_doctype == "Sales Order" and d.get("item_code") != child_item.item_code and child_item.delivered_qty:
#             frappe.throw(_("Cannot change item as delivery note is already made"))

#         if parent_doctype == "Sales Order" and (d.get("rate") or d.get("discounted_rate")):
#             if (
#                 (d.get("rate") and flt(d.get("rate")) != child_item.rate and child_item.delivered_qty)
#                 or 
#                 (d.get("discounted_rate") and (flt(d.get("discounted_rate")) != child_item.discounted_rate) and child_item.delivered_qty)
#             ):
#                 frappe.throw(_("Cannot change rate as delivery note is already made"))
        
#         # if parent_doctype == "Sales Order" and flt(d.get("qty")) != flt(child_item.qty) and child_item.delivered_qty:
#         # 	frappe.throw(_("Cannot change qty as delivery note is already made"))
#         item_name, item_group, description,tile_quality = frappe.db.get_value("Item", d.get("item_code"), ["item_name","item_group","description","tile_quality"])
#         child_item.qty = flt(d.get("qty"))
#         child_item.item_name = item_name
#         child_item.item_group = item_group
#         child_item.description = description or item_name
#         child_item.tile_quality = tile_quality
#         child_item.parent_item_group = frappe.db.get_value("Item Group",item_group,"parent_item_group")
#         if parent_doctype == "Sales Order":
#             packing_type = frappe.db.get_value("Company",parent.company,"default_packing_type")
#             if packing_type and not child_item.packing_type:
#                 child_item.packing_type=packing_type
#         child_item.real_qty = flt(d.get("qty"))
#         child_item.sqf_rate = flt(d.get("sqf_rate"))
#         precision = child_item.precision("rate") or 2

        
#         if parent_doctype == "Sales Order" and d.get("item_code") != child_item.item_code:
#             for picked_item in frappe.get_all("Pick List Item", {'sales_order':child_item.parent, 'sales_order_item':child_item.name}):
#                 pl = frappe.get_doc("Pick List Item", picked_item.name)

#                 user = frappe.get_doc("User",frappe.session.user)
#                 role_list = [r.role for r in user.roles]
#                 if frappe.db.get_value("Sales Order",child_item.parent,'lock_picked_qty'):
#                     dispatch_person_user = frappe.db.get_value("Sales Person",frappe.db.get_value("Sales Order",child_item.parent,'dispatch_person'),'user')
#                     if dispatch_person_user:
#                         if user.name != dispatch_person_user and 'Local Admin' not in role_list and 'Sales Head' not in role_list:
#                             frappe.throw("Only {} is allowed to unpick".format(dispatch_person_user))
#                 pl.cancel()
#                 pl.delete()
            
#                 unpick_qty_comment(pl.parent, child_item.parent, f"Unpicked full Qty from item {child_item.item_code}")
                        
#             child_item.picked_qty = 0
#             frappe.msgprint(_(f"All Pick List For Item {child_item.item_code} has been deleted."))

#         if parent_doctype == "Sales Order" and (flt(d.get("qty")) < flt(child_item.picked_qty) and d.get("item_code") == child_item.item_code):
#             diff_qty = flt(child_item.picked_qty) - flt(d.get("qty"))
#             unpick_item(child_item.parent, child_item.name, sales_order_differnce_qty = diff_qty)
            
#             child_item.picked_qty = child_item.picked_qty - diff_qty
        
#         if not flt(d.get('rate')):
#             d['rate'] = child_item.rate

        
#         if flt(child_item.billed_amt, precision) > flt(flt(d.get("rate")) * flt(d.get("qty")), precision):
#             frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
#                          .format(child_item.idx, child_item.item_code))
#         else:
#             child_item.sqf_rate = flt(d.get("sqf_rate"))
#             if child_item.sqf_rate:
#                 sqf_calculation=frappe.db.get_value("Item Group",child_item.item_group,'sqf_calculation')
#                 child_item.rate = flt(d.get("sqf_rate") * (sqf_calculation or 15.5))
#             else:
#                 child_item.rate = flt(d.get("rate"))
#             child_item.discounted_rate = flt(d.get("discounted_rate"))
#         child_item.item_code = d.get('item_code')
        
        
#         child_item.discounted_amount = child_item.real_qty * child_item.discounted_rate
#         child_item.discounted_net_amount = child_item.discounted_amount
#         if flt(child_item.price_list_rate):
#             if flt(child_item.rate) > flt(child_item.price_list_rate):
#                 #  if rate is greater than price_list_rate, set margin
#                 #  or set discount
#                 child_item.discount_percentage = 0

#                 if parent_doctype in sales_doctypes:
#                     child_item.margin_type = "Amount"
#                     child_item.margin_rate_or_amount = flt(child_item.rate - child_item.price_list_rate,
#                         child_item.precision("margin_rate_or_amount"))
#                     child_item.rate_with_margin = child_item.rate
#             else:
#                 child_item.discount_percentage = flt((1 - flt(child_item.rate) / flt(child_item.price_list_rate)) * 100.0,
#                     child_item.precision("discount_percentage"))
#                 child_item.discount_amount = flt(
#                     child_item.price_list_rate) - flt(child_item.rate)

#                 if parent_doctype in sales_doctypes:
#                     child_item.margin_type = ""
#                     child_item.margin_rate_or_amount = 0
#                     child_item.rate_with_margin = 0

#         child_item.flags.ignore_validate_update_after_submit = True
#         if new_child_flag:
#             child_item.idx = len(parent.items) + 1
#             child_item.insert()
#         else:
#             child_item.save()

#         if comment and not new_child_flag:
#             comment_doc = frappe.new_doc("Comment")
#             comment_doc.comment_type = "Info"
#             comment_doc.comment_email = frappe.session.user
#             comment_doc.reference_doctype = "Sales Order"
#             comment_doc.reference_name = child_item.parent

#             comment_doc.content = f" changed Row: {child_item.idx}" + comment

#             comment_doc.save()



#     parent.reload()
#     parent.flags.ignore_validate_update_after_submit = True
#     parent.flags.ignore_permissions = True
#     parent.set_qty_as_per_stock_uom()
#     parent.calculate_taxes_and_totals()
#     if parent_doctype == "Sales Order":
#         parent.set_gross_profit()
#     frappe.get_doc('Authorization Control').validate_approving_authority(parent.doctype,
#         parent.company, parent.base_grand_total)

#     parent.set_payment_schedule()
#     if parent_doctype == 'Purchase Order':
#         parent.validate_minimum_order_qty()
#         parent.validate_budget()
#         if parent.is_against_so():
#             parent.update_status_updater()
#     else:
#         parent.check_credit_limit()
#     parent.save()
#     total_qty = flt(sum([flt(i.qty) for i in parent.get(child_docname)]))
#     # Use existing total_delivered_qty (fallback to 0 if None)
#     total_delivered_qty = flt(getattr(parent, "total_delivered_qty", 0))

#     pending_order_qty = flt(total_qty) - flt(total_delivered_qty)

#     # Write back to DB without re-running full save/validations
#     parent.db_set("total_qty", total_qty)
#     parent.db_set("pending_order_qty", pending_order_qty)

#     if parent_doctype == 'Purchase Order':
#         update_last_purchase_rate(parent, is_submit = 1)
#         parent.update_prevdoc_status()
#         parent.update_requested_qty()
#         parent.update_ordered_qty()
#         parent.update_ordered_and_reserved_qty()
#         parent.update_receiving_percentage()
#         if parent.is_subcontracted == "Yes":
#             parent.update_reserved_qty_for_subcontract()
#     else:
#         parent.update_reserved_qty()
#         parent.update_project()
#         parent.update_prevdoc_status('submit')
#         parent.update_delivery_status()

#     parent.update_blanket_order()
#     parent.update_billing_percentage()
#     parent.set_status()


def get_non_group_warehouse_for_new_row(parent, item_code, child_docname="items"):
    # NewV16: return None (keep standard behaviour) unless the default warehouse is a group
    from erpnext.stock.get_item_details import get_item_warehouse_

    item = frappe.get_cached_doc("Item", item_code)
    default_warehouse = get_item_warehouse_(parent, item, overwrite_warehouse=True)
    if not default_warehouse or not frappe.db.get_value("Warehouse", default_warehouse, "is_group"):
        return None

    for row in parent.get(child_docname) or []:
        if row.warehouse and not frappe.db.get_value("Warehouse", row.warehouse, "is_group"):
            return row.warehouse

    # NewV16: every row is in the group too; use the non-group warehouse under that group that is most often an item default for this company
    leaf = frappe.db.sql(
        """SELECT d.default_warehouse
        FROM `tabItem Default` d
        JOIN `tabWarehouse` w ON w.name = d.default_warehouse
        WHERE d.company = %(company)s AND w.parent_warehouse = %(group)s
            AND w.is_group = 0 AND w.disabled = 0
        GROUP BY d.default_warehouse
        ORDER BY COUNT(*) DESC
        LIMIT 1""",
        {"company": parent.company, "group": default_warehouse},
    )
    return leaf[0][0] if leaf else None


def sync_pick_list_so_qty(so_item, old_qty):
    """NewV16: keep "Sales Order Qty" on draft and submitted Pick List rows in step with the SO row.
    Without this they kept the qty from when they were picked, and submitting an old draft wrote
    that stale qty back onto the Sales Order (pick_list.update_item_so_qty).
    Remaining Qty is left alone: it is a snapshot from picking and drafts recalculate it on save."""
    frappe.db.sql(
        """UPDATE `tabPick List Item`
        SET so_qty = %(qty)s, so_real_qty = %(real_qty)s
        WHERE sales_order_item = %(soi)s AND docstatus < 2""",
        {"qty": flt(so_item.qty), "real_qty": flt(so_item.real_qty), "soi": so_item.name},
    )


@frappe.whitelist()
def update_child_qty_rate(parent_doctype, trans_items, parent_doctype_name, child_docname="items", from_js=None):
    data = json.loads(trans_items)
    
    if from_js:
        frappe.flags.ignore_contract_status_submit = True
    
    sales_doctypes = ['Sales Order', 'Sales Invoice', 'Delivery Note', 'Quotation']
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows
    
    validate_and_delete_children(parent, data)
    
    for d in data:
        new_child_flag = False
        
        if not d.get('item_code'):
            frappe.throw("Please Enter Item Code Properly.")
        
        if not d.get("docname"):
            new_child_flag = True
            child_doctype = "Sales Order Item" if parent_doctype == "Sales Order" else "Purchase Order Item"
            # NewV16: v16 rejects group warehouses on new rows; use the order's own warehouse when the item default is a group
            if not d.get("warehouse"):
                d["warehouse"] = get_non_group_warehouse_for_new_row(parent, d.get("item_code"), child_docname)
            child_item = set_order_defaults(parent_doctype, parent_doctype_name, child_doctype, child_docname, d)
        else:
            child_item = frappe.get_doc(parent_doctype + ' Item', d.get("docname"))
        
        if child_item.item_code != d.get("item_code"):
            frappe.throw("Please delete old item row and add new row for item change")
        
        # ✅ Check if packing_type changed
        packing_type_changed = (d.get("packing_type") != child_item.packing_type)
        
        # Check if anything has changed
        if (child_item.item_code == d.get("item_code") and 
            (not d.get("rate") or flt(child_item.get("rate")) == flt(d.get("rate"))) and 
            flt(child_item.get("qty")) == flt(d.get("qty")) and 
            flt(child_item.get("discounted_rate")) == flt(d.get("discounted_rate")) and 
            flt(child_item.get("real_qty")) == flt(d.get("real_qty")) and 
            flt(child_item.get("sqf_rate")) == flt(d.get("sqf_rate")) and
            not packing_type_changed):  # Don't skip if packing_type changed
            continue
        
        # Update SQF fields
        child_item.sqf_price_list_rate = flt(d.get("sqf_price_list_rate"))
        child_item.discount = flt(d.get("discount"))
        
        # Track changes for comment
        comment = ''
        
        if d.get('item_code') != child_item.item_code:
            comment += f" Item Change From {frappe.bold(child_item.item_code)} to {d.get('item_code')}."
        
        if d.get('qty') != child_item.qty:
            comment += f" Qty Change From {child_item.qty} to {d.get('qty')}."
        
        # ✅ TRACK PACKING TYPE CHANGES
        if packing_type_changed:
            old_packing = child_item.packing_type or "None"
            new_packing = d.get('packing_type') or "None"
            comment += f" Packing Type Changed From {old_packing} to {new_packing}."
        
        if d.get('rate') != child_item.rate or d.get('discounted_rate') != child_item.discounted_rate:
            comment += f" Rate Changed in Item: {d.get('item_code')}"
        
        if d.get('sqf_rate') != child_item.sqf_rate:
            comment += f" SQF Rate Changed in Item: {d.get('item_code')}"
        
        # Validation checks
        if parent_doctype == "Sales Order" and flt(d.get("qty")) < flt(child_item.delivered_qty):
            frappe.throw(_("Cannot set quantity less than delivered quantity"))
        
        if parent_doctype == "Purchase Order" and flt(d.get("qty")) < flt(child_item.received_qty):
            frappe.throw(_("Cannot set quantity less than received quantity"))
        
        if parent_doctype == "Sales Order" and d.get("item_code") != child_item.item_code and child_item.delivered_qty:
            frappe.throw(_("Cannot change item as delivery note is already made"))
        
        if parent_doctype == "Sales Order" and (d.get("rate") or d.get("discounted_rate")):
            if ((d.get("rate") and flt(d.get("rate")) != child_item.rate and child_item.delivered_qty) or
                (d.get("discounted_rate") and (flt(d.get("discounted_rate")) != child_item.discounted_rate) and child_item.delivered_qty)):
                frappe.throw(_("Cannot change rate as delivery note is already made"))
        
        # ✅ Get item details WITHOUT packing_type (it doesn't exist in Item doctype)
        item_name, item_group, description, tile_quality = frappe.db.get_value(
            "Item", 
            d.get("item_code"), 
            ["item_name", "item_group", "description", "tile_quality"]
        )
        
        old_so_qty = flt(child_item.qty)

        # Update child item fields
        child_item.qty = flt(d.get("qty"))
        child_item.item_name = item_name
        child_item.item_group = item_group
        child_item.description = description or item_name
        child_item.tile_quality = tile_quality
        child_item.parent_item_group = frappe.db.get_value("Item Group", item_group, "parent_item_group")
        
        # ✅ ✅ ✅ UPDATE PACKING TYPE FROM DIALOG - THE KEY FIX ✅ ✅ ✅
        if d.get("packing_type"):
            # User selected a value in dialog - use that
            child_item.packing_type = d.get("packing_type")
        elif d.get("packing_type") == "" and not new_child_flag:
            # User cleared the packing_type in dialog (new rows fall through to the company default)
            child_item.packing_type = None
        elif not child_item.packing_type and parent_doctype == "Sales Order":
            # No value in dialog and no existing value - try to set default from company
            default_packing = frappe.db.get_value("Company", parent.company, "default_packing_type")
            if default_packing:
                child_item.packing_type = default_packing
        # Otherwise keep existing packing_type value
        
        child_item.real_qty = flt(d.get("qty"))
        child_item.sqf_rate = flt(d.get("sqf_rate"))
        
        precision = child_item.precision("rate") or 2
        
        # Handle item change in Sales Order (unpick logic)
        if parent_doctype == "Sales Order" and d.get("item_code") != child_item.item_code:
            for picked_item in frappe.get_all("Pick List Item", {'sales_order': child_item.parent, 'sales_order_item': child_item.name}):
                pl = frappe.get_doc("Pick List Item", picked_item.name)
                user = frappe.get_doc("User", frappe.session.user)
                role_list = [r.role for r in user.roles]
                
                if frappe.db.get_value("Sales Order", child_item.parent, 'lock_picked_qty'):
                    dispatch_person_user = frappe.db.get_value(
                        "Sales Person",
                        frappe.db.get_value("Sales Order", child_item.parent, 'dispatch_person'),
                        'user'
                    )
                    if dispatch_person_user:
                        if user.name != dispatch_person_user and 'Local Admin' not in role_list and 'Sales Head' not in role_list:
                            frappe.throw("Only {} is allowed to unpick".format(dispatch_person_user))
                
                pl.cancel()
                pl.delete()
                unpick_qty_comment(pl.parent, child_item.parent, f"Unpicked full Qty from item {child_item.item_code}")
            
            child_item.picked_qty = 0
            frappe.msgprint(_(f"All Pick List For Item {child_item.item_code} has been deleted."))
        
        # Handle quantity decrease (unpick logic)
        if parent_doctype == "Sales Order" and (flt(d.get("qty")) < flt(child_item.picked_qty) and d.get("item_code") == child_item.item_code):
            diff_qty = flt(child_item.picked_qty) - flt(d.get("qty"))
            unpick_item(child_item.parent, child_item.name, sales_order_differnce_qty=diff_qty)
            child_item.picked_qty = child_item.picked_qty - diff_qty
        
        # Set rate
        if not flt(d.get('rate')):
            d['rate'] = child_item.rate
        
        if flt(child_item.billed_amt, precision) > flt(flt(d.get("rate")) * flt(d.get("qty")), precision):
            frappe.throw(_("Row #{0}: Cannot set Rate if amount is greater than billed amount for Item {1}.")
                        .format(child_item.idx, child_item.item_code))
        else:
            child_item.sqf_rate = flt(d.get("sqf_rate"))
            if child_item.sqf_rate:
                sqf_calculation = frappe.db.get_value("Item Group", child_item.item_group, 'sqf_calculation')
                child_item.rate = flt(d.get("sqf_rate") * (sqf_calculation or 15.5))
            else:
                child_item.rate = flt(d.get("rate"))
            
            child_item.discounted_rate = flt(d.get("discounted_rate"))
            child_item.item_code = d.get('item_code')
            child_item.discounted_amount = child_item.real_qty * child_item.discounted_rate
            child_item.discounted_net_amount = child_item.discounted_amount
        
        # Calculate discount/margin
        if flt(child_item.price_list_rate):
            if flt(child_item.rate) > flt(child_item.price_list_rate):
                child_item.discount_percentage = 0
                if parent_doctype in sales_doctypes:
                    child_item.margin_type = "Amount"
                    child_item.margin_rate_or_amount = flt(
                        child_item.rate - child_item.price_list_rate,
                        child_item.precision("margin_rate_or_amount")
                    )
                    child_item.rate_with_margin = child_item.rate
            else:
                child_item.discount_percentage = flt(
                    (1 - flt(child_item.rate) / flt(child_item.price_list_rate)) * 100.0,
                    child_item.precision("discount_percentage")
                )
                child_item.discount_amount = flt(child_item.price_list_rate) - flt(child_item.rate)
                if parent_doctype in sales_doctypes:
                    child_item.margin_type = ""
                    child_item.margin_rate_or_amount = 0
                    child_item.rate_with_margin = 0
        
        child_item.flags.ignore_validate_update_after_submit = True
        
        if new_child_flag:
            child_item.idx = len(parent.items) + 1
            child_item.insert()
        else:
            child_item.save()
            if parent_doctype == "Sales Order" and flt(child_item.qty) != old_so_qty:
                sync_pick_list_so_qty(child_item, old_so_qty)

        # Add comment for changes
        if comment and not new_child_flag:
            comment_doc = frappe.new_doc("Comment")
            comment_doc.comment_type = "Info"
            comment_doc.comment_email = frappe.session.user
            comment_doc.reference_doctype = parent_doctype
            comment_doc.reference_name = child_item.parent
            comment_doc.content = f"Row #{child_item.idx}:" + comment
            comment_doc.save()
    
    # Recalculate parent document
    parent.reload()
    parent.flags.ignore_validate_update_after_submit = True
    parent.flags.ignore_permissions = True
    parent.set_qty_as_per_stock_uom()
    parent.calculate_taxes_and_totals()
    
    if parent_doctype == "Sales Order":
        parent.set_gross_profit()
        frappe.get_doc('Authorization Control').validate_approving_authority(
            parent.doctype, parent.company, parent.base_grand_total
        )
        parent.set_payment_schedule()
    
    if parent_doctype == 'Purchase Order':
        parent.validate_minimum_order_qty()
        parent.validate_budget()
        if parent.is_against_so():
            parent.update_status_updater()
        else:
            parent.check_credit_limit()
    
    parent.save()
    
    # Update totals
    total_qty = flt(sum([flt(i.qty) for i in parent.get(child_docname)]))
    total_delivered_qty = flt(getattr(parent, "total_delivered_qty", 0))
    pending_order_qty = flt(total_qty) - flt(total_delivered_qty)
    
    parent.db_set("total_qty", total_qty)
    parent.db_set("pending_order_qty", pending_order_qty)
    
    # Update related documents
    if parent_doctype == 'Purchase Order':
        update_last_purchase_rate(parent, is_submit=1)
        parent.update_prevdoc_status()
        parent.update_requested_qty()
        parent.update_ordered_qty()
        parent.update_ordered_and_reserved_qty()
        parent.update_receiving_percentage()
        if parent.is_subcontracted == "Yes":
            parent.update_reserved_qty_for_subcontract()
        else:
            parent.update_reserved_qty()
        parent.update_project()
        parent.update_prevdoc_status('submit')
    
    parent.update_delivery_status()
    parent.update_blanket_order()
    parent.update_billing_percentage()
    parent.set_status()

@frappe.whitelist()
def update_child_rate(customer, trans_items, parent_doctype, parent_doctype_name, child_docname = "items"):
    data = json.loads(trans_items)
    parent = frappe.get_doc(parent_doctype, parent_doctype_name)
    parent.check_permission("write")  # NewV16: v16 core checks permission before updating submitted rows

    price_dict={}
    quo_price_dict={}
    qo_date_dict = {}
    item_group_list=[]
    quo_item_group_list = []
    qo_list = []
    qo_pt_dict = {}
    qo_sqf_dict = {}
    doctype = "Quotation"

    for item in data:	
        if item.get("item_group") not in price_dict.keys():
            price_dict[item.get("item_group")]=item.get("custom_rate")
            item_group_list.append(item.get("item_group"))

        qo_data = frappe.db.sql(f""" 
            SELECT 
                qo.name, qo.transaction_date, qoi.item_group, qoi.rate, qoi.sqf_rate
            FROM
                `tabQuotation` as qo
            LEFT JOIN
                `tabQuotation Item` as qoi ON qoi.parent = qo.name
            WHERE
                qo.docstatus = 1 AND
                qo.party_name = '{customer}' AND
                qoi.item_group = '{item.get("item_group")}'
            ORDER BY
                qo.transaction_date DESC
        """, as_dict = 1)

        if qo_data:
            qo_list.append(qo_data[0])
    
    if qo_list:
        for qo in qo_list:
            latest_qo_doc = frappe.get_doc("Quotation", qo.name)	

            tax_paid_from_qo = latest_qo_doc.tax_paid
            payment_terms_template_qo = latest_qo_doc.payment_terms_template
            # date_list.append(latest_si_doc.posting_date)

            for row in latest_qo_doc.items:
                if row.get("item_group") not in quo_price_dict.keys():
                    quo_price_dict[row.get("item_group")]=row.get("rate")
                    qo_date_dict[row.get('item_group')] = latest_qo_doc.transaction_date
                    qo_pt_dict[row.get('item_group')] = latest_qo_doc.payment_terms_template
                    qo_sqf_dict[row.get('item_group')] = row.get("sqf_rate")
                    quo_item_group_list.append(item.get("item_group"))
        return {'quo_price_dict': quo_price_dict, 'tax_paid_from_qo': tax_paid_from_qo, 'qo_date_dict': qo_date_dict, "payment_terms_template_qo": payment_terms_template_qo, "qo_sqf_dict": qo_sqf_dict}

    else:
        frappe.throw("Quotation not found.")
    # latest_quotation = frappe.get_all(
    #     doctype,
    #     fields=["name", "creation"],
    #     filters={"party_name": customer },  # Filter to get only submitted quotations
    #     order_by="creation DESC",  # Sort by creation date in descending order (latest first)
    #     limit_page_length=1,  # Get only the top 1 record (latest)
    # )
    # if latest_quotation:
    # 	latest_quotation_doc = frappe.get_doc("Quotation", latest_quotation[0].name)
    # 	tax_paid = latest_quotation_doc.tax_paid
    # 	date = latest_quotation_doc.transaction_date
    # 	payment_terms_template_qo = latest_quotation_doc.payment_terms_template

    # 	for row in latest_quotation_doc.items:
    # 		if row.get("item_group") not in quo_price_dict.keys():
    # 			quo_price_dict[row.get("item_group")]=row.get("custom_rate")
    # 			qo_date_dict[row.get("item_group")] = latest_si_doc.
    # 			quo_item_group_list.append(item.get("item_group"))

    # 	return {'quo_price_dict': quo_price_dict, 'tax_paid': tax_paid, 'date': date, 'payment_terms_template_qo': payment_terms_template_qo}
    # else: 
    # 	frappe.throw("Quotation is not found.")

@frappe.whitelist()
def update_rate_from_si(customer, trans_items, parent_doctype, parent_doctype_name, child_docname = "items"):
    data = json.loads(trans_items)

    price_dict={}
    si_price_dict={}
    si_dict = {}
    item_group_list=[]
    si_item_group_list = []
    si_list = []
    date_list = []
    si_date_dict = {}
    si_pt_dict = {}
    si_sqf_dict = {}
    for item in data:
        if item.get("item_group") not in price_dict.keys():
            price_dict[item.get("item_group")]=item.get("custom_rate")
            item_group_list.append(item.get("item_group"))

    # doctype = "Sales Invoice"
    # latest_si = frappe.get_all(
    #     doctype,
    #     fields=["name", "creation"],
    #     filters={"customer": customer },  # Filter to get only submitted quotations
    #     order_by="creation DESC",  # Sort by creation date in descending order (latest first)
    #     limit_page_length=1,  # Get only the top 1 record (latest)
    # )
        si_data = frappe.db.sql(f""" 
            SELECT 
                si.name, si.posting_date, sii.item_group, sii.rate, sii.sqf_rate
            FROM
                `tabSales Invoice` as si
            LEFT JOIN
                `tabSales Invoice Item` as sii ON sii.parent = si.name
            WHERE
                si.docstatus = 1 AND
                si.customer = '{customer}' AND
                sii.item_group = '{item.get("item_group")}'
            ORDER BY
                si.posting_date DESC
        """, as_dict = 1)
        if si_data:
            si_list.append(si_data[0])
    
    if si_list:
        for si in si_list:
            latest_si_doc = frappe.get_doc("Sales Invoice", si.name)	

            tax_paid_from_si = latest_si_doc.tax_paid
            payment_terms_template = latest_si_doc.payment_terms_template
            # date_list.append(latest_si_doc.posting_date)

            for row in latest_si_doc.items:
                if row.get("item_group") not in si_price_dict.keys():
                    si_price_dict[row.get("item_group")]=row.get("rate")
                    si_date_dict[row.get('item_group')] = latest_si_doc.posting_date
                    si_pt_dict[row.get('item_group')] = latest_si_doc.payment_terms_template
                    si_sqf_dict[row.get('item_group')] = row.get("sqf_rate")
                    si_item_group_list.append(item.get("item_group"))
        return {'si_price_dict': si_price_dict, 'tax_paid_from_si': tax_paid_from_si, 'si_date_dict': si_date_dict, "payment_terms_template": payment_terms_template, "si_sqf_dict":si_sqf_dict}

    else:
        frappe.throw("SI Rate not found.")
        
@frappe.whitelist()
def update_rate_from_si_item(customer, trans_items, parent_doctype, parent_doctype_name, child_docname = "items"):
    data = json.loads(trans_items)

    price_dict={}
    si_price_dict={}
    si_dict = {}
    item_code_list=[]
    si_item_code_list = []
    si_list = []
    date_list = []
    si_date_dict = {}
    si_pt_dict = {}
    si_sqf_dict = {}
    for item in data:
        if item.get("item_code") not in price_dict.keys():
            price_dict[item.get("item_code")]=item.get("custom_rate")
            item_code_list.append(item.get("item_code"))

    # doctype = "Sales Invoice"
    # latest_si = frappe.get_all(
    #     doctype,
    #     fields=["name", "creation"],
    #     filters={"customer": customer },  # Filter to get only submitted quotations
    #     order_by="creation DESC",  # Sort by creation date in descending order (latest first)
    #     limit_page_length=1,  # Get only the top 1 record (latest)
    # )
        si_data = frappe.db.sql(f""" 
            SELECT 
                si.name, si.posting_date, sii.item_code, sii.rate, sii.sqf_rate
            FROM
                `tabSales Invoice` as si
            LEFT JOIN
                `tabSales Invoice Item` as sii ON sii.parent = si.name
            WHERE
                si.docstatus = 1 AND
                si.customer = '{customer}' AND
                sii.item_code = '{item.get("item_code")}'
            ORDER BY
                si.posting_date DESC
        """, as_dict = 1)
        if si_data:
            si_list.append(si_data[0])
    
    if si_list:
        for si in si_list:
            latest_si_doc = frappe.get_doc("Sales Invoice", si.name)	

            tax_paid_from_si = latest_si_doc.tax_paid
            payment_terms_template = latest_si_doc.payment_terms_template
            # date_list.append(latest_si_doc.posting_date)

            for row in latest_si_doc.items:
                if row.get("item_code") not in si_price_dict.keys():
                    si_price_dict[row.get("item_code")]=row.get("rate")
                    si_date_dict[row.get('item_code')] = latest_si_doc.posting_date
                    si_pt_dict[row.get('item_code')] = latest_si_doc.payment_terms_template
                    si_sqf_dict[row.get('item_code')] = row.get("sqf_rate")
                    si_item_code_list.append(item.get("item_code"))
        return {'si_price_dict': si_price_dict, 'tax_paid_from_si': tax_paid_from_si, 'si_date_dict': si_date_dict, "payment_terms_template": payment_terms_template, "si_sqf_dict":si_sqf_dict}

    else:
        frappe.throw("SI Rate not found.")
        
@frappe.whitelist()      
def update_child_item_to_series(delivery_note_ref, parent_doctype, parent_doctype_name, company):
    try:
        if not delivery_note_ref:
            frappe.throw("Please Provide Delivery Note")
        if not frappe.db.exists("Delivery Note", {"name": delivery_note_ref}):
            frappe.throw("Please Provide valid Delivery Note")
            
        get_all_items_series_from_item_group = frappe.db.sql("""
            SELECT tqis.item_series as item_series, dni.item_group as item_group,dni.tile_quality as tile_quality
            FROM `tabDelivery Note` as dn
            LEFT JOIN `tabDelivery Note Item` as dni ON dni.parent = dn.name
            LEFT JOIN `tabItem Group` as ig ON ig.name = dni.item_group  
            LEFT JOIN `tabTile Qulaity Item Seies` as tqis ON (tqis.parent = ig.name AND tqis.tile_quality = dni.tile_quality)
            WHERE dn.name = %s
        """, (delivery_note_ref,), as_dict=1)   
        
        for item_group_series in get_all_items_series_from_item_group:
            if not item_group_series.get("item_series"):
                frappe.throw(f"Please set value for item_group {item_group_series['item_group']} And Tile Quality {item_group_series['tile_quality']}")
        
        
        get_all_item_series = frappe.db.sql("""
            SELECT DISTINCT(tqis.item_series) as item_code
            FROM `tabDelivery Note` as dn
            JOIN `tabDelivery Note Item` as dni ON dni.parent = dn.name
            LEFT JOIN `tabItem Group` as ig ON ig.name = dni.item_group  
            LEFT JOIN `tabTile Qulaity Item Seies` as tqis ON (tqis.parent = ig.name AND tqis.tile_quality = dni.tile_quality)
            WHERE dn.name = %s
        """, (delivery_note_ref,), as_dict=1)
        
        for item_series in get_all_item_series:
            item = item_series.get("item_code", '')
            if item:
                if not frappe.db.exists("Item Default", {
                    "parent": item,
                    "company": company,
                    "default_warehouse":["is","set"]
                }):
                    frappe.throw(f"Please set default_warehouse and company for item_series {item}")
            
        # Get delivery note items with aggregated quantities
        delivery_note_items = frappe.db.sql("""
            SELECT 
                DISTINCT(tqis.item_series) as item_code,
                SUM(dni.qty) as qty,
                AVG(dni.rate) as rate,
                item_default.default_warehouse as warehouse
            FROM `tabDelivery Note` as dn
            JOIN `tabDelivery Note Item` as dni ON dni.parent = dn.name 
            LEFT JOIN `tabItem Group` as ig ON ig.name = dni.item_group  
            LEFT JOIN `tabTile Qulaity Item Seies` as tqis ON (tqis.parent = ig.name AND tqis.tile_quality = dni.tile_quality)
            LEFT JOIN `tabItem` as item ON tqis.item_series = item.name
            LEFT JOIN `tabItem Default` as item_default ON item_default.parent = item.name
            WHERE dn.name = %s 
            AND item_default.company = %s
            GROUP BY dni.item_series, item_default.default_warehouse
        """, (delivery_note_ref, company), as_dict=1)
        
        if not delivery_note_items:
            frappe.throw("No Delivery Note Item Found")
            
        # Update sales invoice
        sales_invoice = frappe.get_doc(parent_doctype, parent_doctype_name)
        sales_invoice.items = []
        
        for item in delivery_note_items:
            if not item.warehouse:
                frappe.throw(f"Please set default warehouse for company {company} and item {item.item_code}")
                
            sales_invoice.append("items", {
                "item_code": item.item_code,
                "qty": item.qty,
                "rate": item.rate,
                "warehouse": item.warehouse
            })
            
        sales_invoice.flags.ignore_permissions = True
        sales_invoice.save()
        
        return delivery_note_items
        
    except Exception as e:
        frappe.throw(str(e))
        