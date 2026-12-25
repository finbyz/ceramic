
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from ceramic.ceramic.doc_events.custom_salesinvoice_print import custom_get_context
from ceramic.ceramic.doc_events import twofactor
from finbyzerp.finbyzerp.doc_events import sales_invoice
from frappe.www.printview import get_context
from frappe import twofactor as orgtwofactor
import erpnext
from ceramic.api import update_lead_phone_numbers as custom_update_lead_phone_numbers
import erpnext.crm.utils
from ceramic.stock_ledger_override import validate_negative_qty_in_future_sle
from erpnext.stock import stock_ledger
from ceramic.ceramic.doc_events.stock_ledger_entry import validate_item
# from ceramic.ceramic.doc_events.rename_doc import rename_doc as ceramic_rename_doc
# from frappe.model import rename_doc as frappe_rename_doc
from ceramic.ceramic.doc_events.sales_invoice import tcs_deduction
from erpnext.accounts.doctype.sales_taxes_and_charges_template import sales_taxes_and_charges_template
from ceramic.api import validate_for_tax_category
# NewV16: StockController.make_batches was removed in ERPNext v16; patch SerialBatchCreation.create_batch instead
from ceramic.ceramic.override.stock.serial_batch_bundle import custom_create_batch
# NewV16: v16 batch qty counted SLEs with both a bundle and batch_no twice (see batch_qty.py)
from ceramic.ceramic.override.stock.batch_qty import get_stock_ledgers_batches as ceramic_get_stock_ledgers_batches
import erpnext.stock.doctype.serial_and_batch_bundle.serial_and_batch_bundle as _sabb_module
_sabb_module.get_stock_ledgers_batches = ceramic_get_stock_ledgers_batches
# NewV16: same double count in batch valuation of outgoing entries (see batch_valuation.py)
from ceramic.ceramic.override.stock import batch_valuation as _ceramic_batch_valuation
from erpnext.stock.deprecated_serial_batch import DeprecatedBatchNoValuation
DeprecatedBatchNoValuation.get_sle_for_batches = _ceramic_batch_valuation.get_sle_for_batches
DeprecatedBatchNoValuation.set_balance_value_from_sl_entries = _ceramic_batch_valuation.set_balance_value_from_sl_entries
from erpnext.stock.serial_batch_bundle import SerialBatchCreation
SerialBatchCreation.create_batch = custom_create_batch
from ceramic.api import toggle_two_factor_auth
from frappe import twofactor
from ceramic.api import _get_party_details as my_party_detail
from erpnext.accounts.party import _get_party_details as party_detail
from ceramic.ceramic.override.controller.accounts_controller import set_missing_item_details as accounts_controllers_set_missing_item_details
from erpnext.controllers.accounts_controller import AccountsController
from ceramic.ceramic.doc_events.opening_invoice_creation_tool import get_invoice_dict, make_invoices, get_opening_invoice_summary
from erpnext.accounts.doctype.opening_invoice_creation_tool.opening_invoice_creation_tool import OpeningInvoiceCreationTool
from ceramic.ceramic.doc_events.customer import override_load_dashboard_info
from erpnext.selling.doctype.customer.customer import Customer
from . import __version__ as app_version

# import erpnext
from ceramic.override_default_class_method import raise_exceptions, set_actual_qty, set_item_locations, pick_list_before_submit, get_current_tax_amount, determine_exclusive_rate, calculate_taxes, actual_amt_check, create_payment_entry, populate_matching_invoices
from ceramic.ceramic.override.delivery_note import validate as delivery_validate

from erpnext.stock.stock_ledger import update_entries_after
from erpnext.stock.doctype.stock_entry.stock_entry import StockEntry
from erpnext.stock.doctype.pick_list.pick_list import PickList
from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals
from erpnext.stock.doctype.stock_ledger_entry.stock_ledger_entry import StockLedgerEntry
from erpnext.stock.doctype.delivery_note.delivery_note import DeliveryNote

#NewV16: BankStatementTransactionEntry doctype was removed in finbyzerp v16; commented out to avoid ModuleNotFoundError
# from finbyzerp.finbyzerp.doctype.bank_statement_transaction_entry.bank_statement_transaction_entry import BankStatementTransactionEntry
# BankStatementTransactionEntry.create_payment_entry = create_payment_entry
# BankStatementTransactionEntry.populate_matching_invoices = populate_matching_invoices


Customer.load_dashboard_info = override_load_dashboard_info

#NewV16: allow group Sales Persons in Sales Team (v16 blocks them on item selection and save)
from erpnext.controllers.selling_controller import SellingController
from ceramic.ceramic.override.controller.selling_controller import validate_sales_team as ceramic_validate_sales_team
SellingController.validate_sales_team = ceramic_validate_sales_team
from ceramic.ceramic.override.controller.selling_controller import calculate_contribution as ceramic_calculate_contribution
#NewV16: keep only the Customer's Sales Team row(s) for the document's company before the 100% total check
SellingController.calculate_contribution = ceramic_calculate_contribution
DeliveryNote.validate = delivery_validate

#NewV16: In ERPNext v16, customer_query was removed from erpnext.controllers.queries; attach our whitelisted implementation to avoid AttributeError during link queries
import erpnext.controllers.queries
from ceramic.controllers.queries import customer_query
erpnext.controllers.queries.customer_query = customer_query
# import erpnext
# from ceramic.ceramic.doc_events.sales_order import make_delivery_note as so_mk_dn
# from ceramic.ceramic.doc_events.sales_order import make_pick_list as so_mk_pl
# erpnext.selling.doctype.sales_order.sales_order.make_delivery_note = so_mk_dn
# erpnext.selling.doctype.sales_order.sales_order.create_pick_list = so_mk_pl

# override_whitelisted_methods = {

# }

# naming series overrides
# from erpnext.setup.doctype.naming_series.naming_series import NamingSeries
# from finbyzerp.finbyzerp.doc_events import opening_invoice_creation_tool
# from ceramic.override_default_class_method import get_transactions
AccountsController.set_missing_item_details = accounts_controllers_set_missing_item_details
# NamingSeries.get_transactions = get_transactions
OpeningInvoiceCreationTool.get_invoice_dict = get_invoice_dict
OpeningInvoiceCreationTool.get_opening_invoice_summary = get_opening_invoice_summary
OpeningInvoiceCreationTool.make_invoices = make_invoices

# # override default class method
update_entries_after.raise_exceptions = raise_exceptions

StockEntry.set_actual_qty = set_actual_qty
PickList.set_item_locations = set_item_locations
# NewV16: Standard ERPNext v16 PickList.before_submit validates scan mode and sets picked_qty = stock_qty.
# Overriding it broke standard PickList and called non-existent update_sales_order_item.
# PickList.before_submit = pick_list_before_submit
# NewV16: get_current_tax_amount was renamed to get_current_tax_and_net_amount in v16
calculate_taxes_and_totals.get_current_tax_and_net_amount = get_current_tax_amount
calculate_taxes_and_totals.determine_exclusive_rate = determine_exclusive_rate
calculate_taxes_and_totals.calculate_taxes = calculate_taxes
# NewV16: SLE.actual_amt_check removed in v16; wired as doc_event validate instead

party_detail = my_party_detail

# Override (frappe/frappe/twofactor.py - toggle_two_factor_auth): to prevent all roles enabled for two factor authentication
twofactor.toggle_two_factor_auth = toggle_two_factor_auth

# NewV16: StockController.make_batches removed in v16, replaced by SerialBatchCreation.create_batch above

sales_taxes_and_charges_template.validate_for_tax_category = validate_for_tax_category


# finbyzerp override tcs function
sales_invoice.tcs_deduction = tcs_deduction

# frappe_rename_doc.rename_doc = ceramic_rename_doc

# NewV16: SLE.validate_item removed in v16; wired as doc_event validate instead

stock_ledger.validate_negative_qty_in_future_sle = validate_negative_qty_in_future_sle


# Do the actual override
erpnext.crm.utils.update_lead_phone_numbers = custom_update_lead_phone_numbers


app_name = "ceramic"
app_title = "Ceramic"
app_publisher = "Finbyz"
app_description = "App for Ceramic Tiles"
app_icon = "/files/ceramic.svg"
app_color = "grey"
app_email = "info@finbyz.tech"
app_license = "GPL 3.0"
app_logo_url = "/files/millennium-icon.png"
# Includes in <head>
# ------------------

#NewV16: 'ceramic.bundle.js' contains legacy v12 UI overrides (page.js, navbar.html, control.js, taxes_and_totals.js) that break Frappe v16 Desk rendering; commented out to fix blank view
# app_include_js = ["ceramic.bundle.js"]

# include js, css files in header of web template
# web_include_css = "/assets/ceramic/css/ceramic.css"
# web_include_js = "/assets/ceramic/js/ceramic.js"

# include js in page
# page_js = {"page" : "public/js/file.js"}
# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_list_js = {
    "Pick List": "public/js/doctype_js/pick_list_list.js",
    "Sales Order": "public/js/doctype_js/sales_order_list.js",
    "Workstation": "public/js/doctype_js/workstation.js",
    "Workstation": "public/js/doctype_js/workstation_list.js",
    "Item": "public/js/doctype_js/item_list.js"
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------


# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# "Role": "home_page"
# }

# Website user home page (by function)
# get_website_user_home_page = "ceramic.utils.get_home_page"

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Installation
# ------------

# before_install = "ceramic.install.before_install"
# after_install = "ceramic.install.after_install"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "ceramic.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
    "Manufacturing Plan": "ceramic.ceramic.doctype.manufacturing_plan.manufacturing_plan.manufacturing_plan_query",
    # a Lead, and its Contact, are only for the Lead Owner (and System Manager)
    "Lead": "ceramic.ceramic.doc_events.lead.get_permission_query_conditions",
    "Contact": "ceramic.ceramic.doc_events.contact.get_permission_query_conditions",
}

has_permission = {
    "Lead": "ceramic.ceramic.doc_events.lead.has_permission",
    "Contact": "ceramic.ceramic.doc_events.contact.has_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# }
# }

# Scheduled Tasks
# ---------------
# 	"hourly": [
# 		"ceramic.tasks.hourly"
# 	],
# 	"weekly": [
# 		"ceramic.tasks.weekly"
# 	]
# 	"monthly": [
# 		"ceramic.tasks.monthly"
# 	]

scheduler_events = {
    "daily": [
        "ceramic.ceramic.doc_events.sales_order.schedule_daily",
        # "ceramic.payment_reconcillation.execute"
    ],
    "daily_long": [
        "ceramic.api.remove_unnecessary_dd",
        "ceramic.api.remove_prepared_report"
    ],
    "cron": {
        "0  5 * * *": [
            "ceramic.api.delete_email_queue"
        ],
        "0 0 1 * *": [
            "ceramic.api.delete_old_data_sync_logs"
        ],
        "0 0 * * *": [
            "ceramic.ceramic.page.manufacturing_plan_d.manufacturing_plan_d.push_pending_plans_forward"
        ]
    }
}

override_doctype_class = {
    "Stock Entry": "ceramic.override_default_class_method.CustomStockEntry",
    "Bulk Update": "ceramic.ceramic.override.bulkupdate.CustomBulkUpdate"
}

# Testing
# -------

# before_tests = "ceramic.install.before_tests"

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
    # Sales Invoice and Delivery Note: one Sales Team row for the document company instead of all Customer rows
    "erpnext.accounts.party.get_party_details": "ceramic.ceramic.doc_events.sales_invoice.get_party_details",
    # "frappe.desk.notifications.get_open_count": "ceramic.api.get_open_count",
    # "erpnext.regional.india.utils.generate_ewb_json": "ceramic.ceramic.eway_update.generate_ewb_json",
    # "erpnext.regional.india.utils.download_ewb_json": "ceramic.ceramic.eway_update.download_ewb_json",
    "erpnext.selling.doctype.sales_order.sales_order.create_pick_list": "ceramic.ceramic.doc_events.sales_order.make_pick_list",
    "erpnext.stock.doctype.pick_list.pick_list.create_dn_for_pick_lists": "ceramic.ceramic.doc_events.delivery_note.create_dn_for_pick_lists",
    # NewV16: core Get Items From > Sales Order must use ceramic's version (copies batch and lot_no from Pick List); the v14 monkey patch for this is commented out above
    "erpnext.selling.doctype.sales_order.sales_order.make_delivery_note": "ceramic.ceramic.doc_events.sales_order.make_delivery_note",

    "erpnext.stock.doctype.batch.batch.get_batch_no": "ceramic.ceramic.override.stock.batch.get_batch_no",
    "erpnext.stock.get_item_details.get_item_details": "ceramic.ceramic.override.stock.get_item_details.get_item_details",
    "finbyzerp.finbyzerp.doc_events.payment_entry.unallocate_payment": "ceramic.ceramic.doc_events.payment_entry.unallocate_payment",
    "erpnext.buying.doctype.purchase_order.purchase_order.make_purchase_receipt": "ceramic.ceramic.doc_events.purchase_order.make_purchase_receipt",
    "erpnext.buying.doctype.purchase_order.purchase_order.set_missing_values": "ceramic.ceramic.doc_events.purchase_order.set_missing_values",
    "erpnext.buying.doctype.purchase_order.purchase_order.make_purchase_invoice": "ceramic.ceramic.doc_events.purchase_order.make_purchase_invoice",
    "frappe.www.printview.get_html_and_style": "ceramic.ceramic.doc_events.custom_salesinvoice_print.get_html_and_style",
    # Sales Invoice: selecting the customer must not set Contact Person (see sales_invoice.get_party_details)
    "erpnext.accounts.party.get_party_details": "ceramic.ceramic.doc_events.sales_invoice.get_party_details",
    # "whatsapp_erpnext.whatsapp_erpnext.doc_events.notification.send_notification":"ceramic.ceramic.doc_events.whatsapp_notification.send_notification"
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps


# e invoice ceramic

# from ceramic.e_invoice_ceramic import validate_einvoice_fields,validate_document_name,make_einvoice,get_item_list
# erpnext.regional.india.e_invoice.utils.validate_einvoice_fields = validate_einvoice_fields
# from finbyzerp import e_invoice_override
# e_invoice_override.validate_document_name = validate_document_name
# erpnext.regional.india.e_invoice.utils.make_einvoice = make_einvoice
# erpnext.regional.india.e_invoice.utils.get_item_list = get_item_list

# from erpnext.regional.india import utils
# utils.validate_document_name = validate_document_name


# NewV16: SLE.validate_item removed in v16; wired as doc_event validate instead

# erpnext.regional.india.e_invoice.utils.make_einvoice = make_einvoice
# erpnext.regional.india.e_invoice.utils.get_item_list = get_item_list

override_doctype_class = {
    "Stock Entry": "ceramic.override_default_class_method.CustomStockEntry",
    "Bulk Update": "ceramic.ceramic.override.bulkupdate.CustomBulkUpdate"
}

# Closing a Sales Order unpicks undelivered qty and sets row qty to delivered qty before the status changes
extend_doctype_class = {
    "Sales Order": ["ceramic.ceramic.override.sales_order_close.SalesOrderCloseMixin"],
}

override_doctype_dashboards = {
    # "Sales Order": "ceramic.ceramic.dashboard.sales_order.get_data",
    "Pick List": "ceramic.ceramic.dashboard.pick_list.get_data",
    "Delivery Note": "ceramic.ceramic.dashboard.delivery_note.get_data",
    "Sales Invoice": "ceramic.ceramic.dashboard.sales_invoice.get_data",
}

# app_include_css = [
# 	"/assets/css/ceramic.min.css",
# ]

doctype_js = {
    "Delivery Note": "public/js/doctype_js/delivery_note.js",
    "Sales Invoice": "public/js/doctype_js/sales_invoice.js",
    "Sales Order": "public/js/doctype_js/sales_order.js",
    "Payment Entry": "public/js/doctype_js/payment_entry.js",
    "Journal Entry": "public/js/doctype_js/journal_entry.js",
    "Purchase Order": "public/js/doctype_js/purchase_order.js",
    "Purchase Invoice": "public/js/doctype_js/purchase_invoice.js",
    "Purchase Receipt": "public/js/doctype_js/purchase_receipt.js",
    "Item": "public/js/doctype_js/item.js",
    "BOM": "public/js/doctype_js/bom.js",
    "Work Order": "public/js/doctype_js/work_order.js",
    "Stock Entry": "public/js/doctype_js/stock_entry.js",
    "Pick List": "public/js/doctype_js/pick_list.js",
    "Company": "public/js/doctype_js/company.js",
    "Quotation": "public/js/doctype_js/quotation.js",
    "Customer": "public/js/doctype_js/customer.js",
    "User": "public/js/doctype_js/user.js",
#NewV16: 'Bank Statement Transaction Entry' doctype was removed in ERPNext v13+ and does not exist in v16
    # "Bank Statement Transaction Entry": "public/js/doctype_js/bank_statement_transaction_entry.js",
    "Contact": "public/js/doctype_js/contact.js",
    "Contract": "public/js/doctype_js/contract.js",
    "Lead": "public/js/doctype_js/lead.js",
}

doc_events = {
    "Contract": {
        "on_submit": "ceramic.ceramic.doc_events.contract.on_submit",
        "on_cancel": "ceramic.ceramic.doc_events.contract.on_cancel"
    },
    "User": {
        "validate": "ceramic.api.validate_default_user"
    },
    "Account": {
        "validate": "ceramic.ceramic.doc_events.account.validate",
        "on_trash": "ceramic.ceramic.doc_events.account.on_trash",
    },
    "Contact": {
        "validate": "ceramic.ceramic.doc_events.contact.validate",
    },
    "Cost Center": {
        "after_rename": "ceramic.ceramic.doc_events.cost_center.after_rename",
        "validate": "ceramic.ceramic.doc_events.cost_center.validate",
        "on_trash": "ceramic.ceramic.doc_events.cost_center.on_trash",
    },
    "Warehouse": {
        "after_rename": "ceramic.ceramic.doc_events.warehouse.after_rename",
        "validate": "ceramic.ceramic.doc_events.warehouse.validate",
        "on_trash": "ceramic.ceramic.doc_events.warehouse.on_trash",
    },
    "Sales Order": {
        # "before_save": "ceramic.api.before_save",
        # "before_naming": "ceramic.api.before_naming",
        "before_validate": [
            "ceramic.ceramic.doc_events.sales_order.before_validate"
            # "ceramic.api.naming_series_validate"
        ],
        "validate": [
            # "ceramic.controllers.item_validation.validate_item_authority",
            "ceramic.ceramic.doc_events.sales_order.validate"
        ],
        "on_submit": "ceramic.ceramic.doc_events.sales_order.on_submit",
        "before_validate_after_submit": "ceramic.ceramic.doc_events.sales_order.before_validate_after_submit",
        "validate_after_submit": "ceramic.ceramic.doc_events.sales_order.validate_after_submit",
        "before_update_after_submit": "ceramic.ceramic.doc_events.sales_order.before_update_after_submit",
        "on_update_after_submit": "ceramic.ceramic.doc_events.sales_order.on_update_after_submit",
        "before_cancel": "ceramic.ceramic.doc_events.sales_order.before_cancel",
        "on_cancel": "ceramic.ceramic.doc_events.sales_order.on_cancel",
        "on_trash": "ceramic.ceramic.doc_events.sales_order.on_trash",
        # "before_submit": "ceramic.ceramic.doc_events.sales_order.before_submit",

    },
    "Pick List": {
        "before_validate": ["ceramic.api.naming_series_validate","ceramic.ceramic.doc_events.pick_list.before_validate"],
        "validate": "ceramic.ceramic.doc_events.pick_list.validate",
        "before_submit": "ceramic.ceramic.doc_events.pick_list.before_submit",
        "on_submit": "ceramic.ceramic.doc_events.pick_list.on_submit",
        "on_cancel": "ceramic.ceramic.doc_events.pick_list.on_cancel",
        "before_update_after_submit": "ceramic.ceramic.doc_events.pick_list.before_update_after_submit"
    },
    "Delivery Note": {
        "before_validate": [
            "ceramic.ceramic.doc_events.delivery_note.before_validate",
            "ceramic.api.naming_series_validate",
            # "ceramic.controllers.item_validation.validate_item_authority"
        ],
        "validate": [
            "ceramic.ceramic.doc_events.delivery_note.validate"
        ],
        "before_save": "ceramic.ceramic.doc_events.delivery_note.before_save",
        "before_submit": "ceramic.ceramic.doc_events.delivery_note.before_submit",
        "on_submit": "ceramic.ceramic.doc_events.delivery_note.on_submit",
        "on_cancel": "ceramic.ceramic.doc_events.delivery_note.on_cancel",
    },
    "Sales Invoice": {
        "before_naming": [
            "ceramic.ceramic.doc_events.sales_invoice.before_naming",
        ],
        "before_validate": [
            "ceramic.ceramic.doc_events.sales_invoice.before_validate",
        ],
        "validate": [
            "ceramic.ceramic.doc_events.sales_invoice.validate",
            # "ceramic.controllers.item_validation.validate_item_authority",
        ],
        "on_submit": "ceramic.ceramic.doc_events.sales_invoice.on_submit",
        "before_update_after_submit": "ceramic.ceramic.doc_events.sales_invoice.before_update_after_submit",
        "on_cancel": "ceramic.ceramic.doc_events.sales_invoice.on_cancel",
        "on_trash": "ceramic.ceramic.doc_events.sales_invoice.on_trash",
        "before_submit": "ceramic.ceramic.doc_events.sales_invoice.before_submit",
        "on_update_after_submit": "ceramic.ceramic.doc_events.sales_invoice.on_update_after_submit"
    },
    "Purchase Order": {
        # "before_naming": "ceramic.api.before_naming",
        "before_validate": [
            "ceramic.api.naming_series_validate",
            "ceramic.ceramic.doc_events.purchase_order.before_validate"
        ],
        # "validate": "ceramic.controllers.item_validation.validate_item_authority",
        "on_submit": "ceramic.ceramic.doc_events.purchase_order.on_submit",
    },
    "Purchase Receipt": {
        # "before_naming": "ceramic.api.before_naming",
        "before_validate": [
            "ceramic.api.naming_series_validate",
            "ceramic.ceramic.doc_events.purchase_receipt.before_validate",
        ],
        # "validate": "ceramic.controllers.item_validation.validate_item_authority"
    },
    "Purchase Invoice": {
        "before_naming": [
            "ceramic.ceramic.doc_events.purchase_invoice.before_naming",
            # "ceramic.api.before_naming",
        ],
        "before_validate": [
            "ceramic.ceramic.doc_events.purchase_invoice.before_validate",
            "ceramic.api.naming_series_validate"
        ],
        "validate": [
            # "ceramic.controllers.item_validation.validate_item_authority",
            "ceramic.ceramic.doc_events.purchase_invoice.validate"
        ],
        "on_submit": "ceramic.ceramic.doc_events.purchase_invoice.on_submit",
        "on_cancel": "ceramic.ceramic.doc_events.purchase_invoice.on_cancel",
        "on_trash": "ceramic.ceramic.doc_events.purchase_invoice.on_trash",
    },
    # "Item":{
    #     "on_submit":"ceramic.ceramic.doc_events.items.on_submit",
    #     "validate":"ceramic.ceramic.doc_events.items.validate",
    #     "after_insert":"ceramic.ceramic.doc_events.items.after_insert",
    #     "on_update":"ceramic.ceramic.doc_events.items.on_update"
    # },
    "BOM": {
        "before_naming": "ceramic.ceramic.doc_events.bom.before_naming",
        "before_validate": "ceramic.ceramic.doc_events.bom.before_validate",
        "before_cancel": "ceramic.ceramic.doc_events.bom.before_cancel",
        "before_submit": "ceramic.ceramic.doc_events.bom.before_submit",
        "before_update_after_submit": "ceramic.ceramic.doc_events.bom.before_update_after_submit"
    },

    "Work Order": {
        'before_submit': "ceramic.ceramic.doc_events.work_order.before_submit",
        'before_cancel': "ceramic.ceramic.doc_events.work_order.before_cancel",
    },
    "Payment Entry": {
        'before_naming': "ceramic.ceramic.doc_events.payment_entry.before_namming",
        # "before_naming": "ceramic.api.before_naming",
        "before_validate": "ceramic.api.naming_series_validate",
        "validate": "ceramic.ceramic.doc_events.payment_entry.validate",
        "before_cancel": "ceramic.ceramic.doc_events.payment_entry.before_cancel",
        "on_trash": "ceramic.ceramic.doc_events.payment_entry.on_trash",

        "on_submit": [
            "ceramic.ceramic.doc_events.payment_entry.on_submit",
            "ceramic.ceramic.doc_events.payment_period.on_submit",
        ],

        "on_update_after_submit": [
            "ceramic.ceramic.doc_events.payment_entry.on_update_after_submit",
            "ceramic.ceramic.doc_events.payment_period.on_update_after_submit",
        ],

        "on_cancel": [
            "ceramic.ceramic.doc_events.payment_entry.on_cancel",
            "ceramic.ceramic.doc_events.payment_period.on_cancel",
        ],
    },
    "Stock Entry": {
        "before_validate": "ceramic.ceramic.doc_events.stock_entry.before_validate",
        'before_submit': "ceramic.ceramic.doc_events.stock_entry.before_submit",
        'on_submit': "ceramic.batch_creation.stock_entry_on_sumbit",
        'before_cancel': "ceramic.ceramic.doc_events.stock_entry.before_cancel",
        # 'on_cancel': "ceramic.ceramic.doc_events.stock_entry.on_cancel",
        'before_save': "ceramic.ceramic.doc_events.stock_entry.before_save",
        'validate': [
            "ceramic.ceramic.doc_events.stock_entry.validate",
            # "ceramic.controllers.item_validation.validate_item_authority"
        ],
    },
    "Fiscal Year": {
        'before_save': 'ceramic.ceramic.doc_events.fiscal_year.before_save'
    },
    "Stock Ledger Entry": {
        "before_insert": "ceramic.ceramic.doc_events.stock_ledger_entry.before_insert",
        "validate": [
            "ceramic.ceramic.doc_events.stock_ledger_entry.validate_item",
            "ceramic.ceramic.doc_events.stock_ledger_entry.actual_amt_check",
        ],
        "on_submit": "ceramic.ceramic.doc_events.stock_ledger_entry.on_submit_sle",
    },
    "Batch": {
        "before_naming": "ceramic.ceramic.doc_events.batch.batch_before_name",
        "before_validate": "ceramic.ceramic.doc_events.batch.batch_before_validate",
    },
    "Customer": {
        "before_save": "ceramic.ceramic.doc_events.customer.before_save",
        "before_validate": "ceramic.ceramic.doc_events.customer.before_validate",
        'validate': "ceramic.ceramic.doc_events.customer.validate",
    },
    "Lead": {
        'validate': "ceramic.ceramic.doc_events.lead.validate",
    },
    "Journal Entry": {
        "on_submit": [
            "ceramic.ceramic.doc_events.journal_entry.on_submit",
            "ceramic.ceramic.doc_events.payment_period.on_submit",
        ],

        "on_update_after_submit": [
            "ceramic.ceramic.doc_events.payment_period.on_update_after_submit",
        ],

        "on_cancel": [
            "ceramic.ceramic.doc_events.payment_period.on_cancel",
        ],
    },
    "Payment Ledger Entry": {
        "after_insert": "ceramic.ceramic.doc_events.payment_period.on_ple_change",
        "on_update": "ceramic.ceramic.doc_events.payment_period.on_ple_change",
        "on_cancel": "ceramic.ceramic.doc_events.payment_period.on_ple_change",
    },
    "Quotation": {
        "before_validate": "ceramic.ceramic.doc_events.quotation.validate"
    },
    "GL Entry": {
        "validate": "ceramic.ceramic.doc_events.gl_entry.validate"
    },
    "Unreconcile Payments": {
        "on_submit": "ceramic.ceramic.doc_events.unreconcile_payment.on_submit"
    },
    # "WhatsApp Message": {
    #     "after_save": "ceramic.ceramic.doc_events.whatsapp_message.after_save"
    # }
}


orgtwofactor.get_verification_obj = twofactor.get_verification_obj


get_context = custom_get_context

fixtures = [
    {
        "dt": "Custom Field",
        "filters": {"module": ["in", ["Ceramic"]]},
    },
    {
        "dt": "Property Setter",
        "filters": {"module": ["in", ["Ceramic"]]},
    }
]

# NewV16: make sure the monkey patches in this file are applied in every worker process
before_request = ["ceramic.ensure_monkey_patches"]
before_job = ["ceramic.ensure_monkey_patches"]
