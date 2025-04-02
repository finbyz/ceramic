import frappe


@frappe.whitelist()
def get_authorised_contacts(doctype, txt, searchfield, start, page_len, filters):
    party_name = filters.get("party_name")
    return frappe.db.sql("""
        SELECT 
            contact.name 
        FROM 
            `tabContact` AS contact
        INNER JOIN 
            `tabDynamic Link` AS links ON links.parent = contact.name
        WHERE 
            links.link_name = %s
    """, (party_name,))


# @frappe.whitelist()
# def get_customer_state(customer):
#     # Fetch the first Address linked to the Customer using Dynamic Link
#     dynamic_link = frappe.get_all(
#         "Dynamic Link",
#         filters={
#             "link_doctype": "Customer",
#             "link_name": customer,
#             "parenttype": "Address"
#         },
#         fields=["parent"],  # Fetch the Address name
#         order_by="creation asc",
#         limit_page_length=1
#     )

#     if dynamic_link:
#         address_name = dynamic_link[0]["parent"]
#         state = frappe.get_value("Address", address_name, "state") or ""
#         gst_state_number = frappe.get_value("Address", address_name, "gst_state_number") or ""
#         country = frappe.get_value("Address", address_name, "country") or ""

#         if country != "India":
#             combined_state = "96-Other Countries"
#         else:
#             combined_state = f"{gst_state_number}-{state}" if gst_state_number else state

#         return combined_state  # Return the concatenated string

#     return ""  # Return empty string if no address is found

@frappe.whitelist()
def get_party_state(party_type, party_name):
    """
    Fetches the state of the first Address linked to the given party (Customer/Supplier).
    """
    if not party_type or not party_name:
        return ""  # Return empty if either field is missing

    # Determine the appropriate doctype for dynamic link filtering
    link_doctype = "Customer" if party_type == "Customer" else "Supplier"

    # Fetch the first Address linked to the given party using Dynamic Link
    dynamic_link = frappe.get_all(
        "Dynamic Link",
        filters={
            "link_doctype": link_doctype,
            "link_name": party_name,
            "parenttype": "Address"
        },
        fields=["parent"],  # Fetch the Address name
        order_by="creation asc",
        limit_page_length=1
    )

    if dynamic_link:
        address_name = dynamic_link[0]["parent"]
        state = frappe.get_value("Address", address_name, "state") or ""
        gst_state_number = frappe.get_value("Address", address_name, "gst_state_number") or ""
        country = frappe.get_value("Address", address_name, "country") or ""

        if country != "India":
            combined_state = "96-Other Countries"
        else:
            combined_state = f"{gst_state_number}-{state}" if gst_state_number else state

        return combined_state  # Return formatted state info

    return ""  # Return empty if no address found


def on_submit(self, method):
    if self.party_type == "Customer":
        frappe.db.set_value("Customer", self.party_name, "contract_start_date", self.start_date)
        frappe.db.set_value("Customer", self.party_name, "contract_no", self.name)
        frappe.db.set_value("Customer", self.party_name, "contract_end_date", self.end_date)
        frappe.db.set_value("Customer", self.party_name, "contract_status", self.contract_completion_status)

        frappe.msgprint(f"Updated contract dates and status for Customer: {self.party_name}")

def on_cancel(self, method):
    if self.party_type == "Customer":
        frappe.db.set_value("Customer", self.party_name, "contract_start_date", None)
        frappe.db.set_value("Customer", self.party_name, "contract_no", None)
        frappe.db.set_value("Customer", self.party_name, "contract_end_date", None)
        frappe.db.set_value("Customer", self.party_name, "contract_status", None)

        frappe.msgprint(f"Cleared contract details for Customer: {self.party_name}")
