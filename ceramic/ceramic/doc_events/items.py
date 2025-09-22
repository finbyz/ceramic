# Server Script (doctype: Item)
# Title: Log Item Creation Parameters
# Script Type: API
# Enabled: 1

import frappe
import json

def log_item_creation(doc, method):
    """Log all parameters received when an Item is created"""
    try:
        # Create a log message with all document fields
        log_message = {
            "event": f"Item {method}",
            "docname": doc.name,
            "fields": doc.as_dict(),
            "call_stack": frappe.get_traceback()
        }
        
        # Log to error log
        frappe.log_error(
            title=f"Item {method} - Field Values",
            message=json.dumps(log_message, indent=2, default=str)
        )
        
        # Also log to console (for development)
        frappe.logger().debug(f"Item {method} data: {doc.as_dict()}")
        
    except Exception as e:
        frappe.log_error(f"Failed to log Item creation: {str(e)}")

# Hook to trigger on document events
def on_update(doc, method):
    log_item_creation(doc, method)

def after_insert(doc, method):
    log_item_creation(doc, method)

def validate(doc, method):
    log_item_creation(doc, method)