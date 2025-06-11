# import frappe


# def after_save(doc, method):
#     reply_message()

# def reply_message():
#     # Get all WhatsApp Mobile Numbers
#     mobile_numbers = frappe.get_all(
#         "WhatsApp Mobile Numbers",
#         fields=["mobile_no", "output"]
#     )

#     for record in mobile_numbers:
#         # Create new Outgoing WhatsApp Message
#         new_msg = frappe.new_doc("WhatsApp Message")
#         new_msg.type = "Outgoing"
#         new_msg.to = record.mobile_no
#         new_msg.content_type = "text"
#         new_msg.message = record.output
#         new_msg.insert(ignore_permissions=True)
#         new_msg.save()
    
#     frappe.db.commit()

import frappe
import traceback

def after_save(doc, method):
    try:
        frappe.log_error("Step 1: Triggered after_save", "WhatsApp Debug Log")

        if doc.type != "Incoming":
            frappe.log_error("Step 2: Not an incoming message, skipping", "WhatsApp Debug Log")
            return

        incoming_message = doc.get("message")
        if not incoming_message:
            frappe.log_error("Step 3: No message found", "WhatsApp Debug Log")
            return

        lines = incoming_message.strip().splitlines()
        frappe.log_error(f"Step 4: Message Lines - {lines}", "WhatsApp Debug Log")

        if len(lines) < 2:
            frappe.log_error("Step 5: Not enough lines in message", "WhatsApp Debug Log")
            return

        command = lines[0].strip().lower()
        number = lines[1].strip().replace(" ", "")
        frappe.log_error(f"Step 6: Command - {command}, Number - {number}", "WhatsApp Debug Log")

        if command == "check" and number.isdigit():
            frappe.log_error("Step 7: Command and number valid, calling reply_message", "WhatsApp Debug Log")
            reply_message(number)
        else:
            frappe.log_error("Step 8: Invalid command or number format", "WhatsApp Debug Log")

    except Exception as e:
        frappe.log_error(
            title="Error in after_save",
            message=f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
        )


def reply_message(mobile_no):
    try:
        frappe.log_error(f"Step 9: Looking for mobile number {mobile_no}", "WhatsApp Debug Log")

        record = frappe.get_value(
            "WhatsApp Mobile Numbers",
            {"mobile_no": mobile_no},
            ["mobile_no", "output"],
            as_dict=True
        )

        if not record:
            frappe.log_error(f"Step 10: Mobile number not found in WhatsApp Mobile Numbers - {mobile_no}", "WhatsApp Debug Log")
            return

        frappe.log_error(f"Step 11: Record found - {record}", "WhatsApp Debug Log")
        
        new_msg = frappe.new_doc("WhatsApp Message")
        new_msg.type = "Outgoing"
        new_msg.to = record.mobile_no
        new_msg.content_type = "text"
        new_msg.message = record.output
        new_msg.insert(ignore_permissions=True)
        frappe.db.commit()

        frappe.log_error(f"Step 12: WhatsApp reply message created and committed for {record.mobile_no}", "WhatsApp Debug Log")

    except Exception as e:
        frappe.log_error(
            title="Error in reply_message",
            message=f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
        )