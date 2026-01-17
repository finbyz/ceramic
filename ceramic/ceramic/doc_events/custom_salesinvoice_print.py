# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: MIT. See LICENSE

import contextlib
import copy
import json
import os
import re

import frappe
from frappe import _, get_module_path
from frappe.core.doctype.access_log.access_log import make_access_log
from frappe.core.doctype.document_share_key.document_share_key import is_expired
from frappe.utils import cint, escape_html, strip_html
from frappe.utils.jinja_globals import is_rtl

no_cache = 1

standard_format = "templates/print_formats/standard.html"


def custom_get_context(context):
    """Build context for print"""
    if not ((frappe.form_dict.doctype and frappe.form_dict.name) or frappe.form_dict.doc):
        return {
            "body": f"""
                <h1>Error</h1>
                <p>Parameters doctype and name required</p>
                <pre>{escape_html(frappe.as_json(frappe.form_dict, indent=2))}</pre>
                """
        }
    if frappe.form_dict.doc:
        doc = frappe.form_dict.doc
    else:
        doc = frappe.get_doc(frappe.form_dict.doctype, frappe.form_dict.name)
    set_link_titles(doc)
    settings = frappe.parse_json(frappe.form_dict.settings)
    letterhead = frappe.form_dict.letterhead or None
    meta = frappe.get_meta(doc.doctype)
    print_format = get_print_format_doc(None, meta=meta)
    make_access_log(
        doctype=frappe.form_dict.doctype, document=frappe.form_dict.name, file_type="PDF", method="Print"
    )
    print_style = None
    body = get_rendered_template(
        doc,
        print_format=print_format,
        meta=meta,
        trigger_print=frappe.form_dict.trigger_print,
        no_letterhead=frappe.form_dict.no_letterhead,
        letterhead=letterhead,
        settings=settings,
    )

    # Add terms and conditions for Sales Invoice if needed
    if doc.doctype == "Sales Invoice" and print_format:
        pass
        # if print_format.name.startswith("Lot") or "Signed" in print_format.name:
        #     body = body + get_terms_and_conditions_html()


def get_print_format_doc(print_format_name, meta):
    """Returns print format document"""
    if not print_format_name:
        print_format_name = frappe.form_dict.format or meta.default_print_format or "Standard"

    if print_format_name == "Standard":
        return None
    else:
        try:
            return frappe.get_doc("Print Format", print_format_name)
        except frappe.DoesNotExistError:
            # if old name, return standard!
            return None


def get_terms_and_conditions_html():
    """Return HTML content for terms and conditions page"""
    return """
    <div style="page-break-before: always;">
        <div class="terms-page" style="padding: 10px; font-family: Arial, sans-serif; font-size: 7px; max-width: 100%; margin: 0;">
            <h2 style="text-align: center; color: #2c3e50; margin: 3px 0; font-size: 8px;">Terms and Conditions</h2>
            
            <div class="terms-section" style="column-count: 3; column-gap: 10px; text-align: justify;">
                <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                    These Terms of Sale constitute a legally binding agreement between the buyer and seller and do not require a physical, electronic, or digital signature. By purchasing goods, the buyer confirms their understanding and acceptance of these terms. In the following terms and conditions invoicing entity shall be referred to as "Company".
                </p>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">1. General Information</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        These terms and conditions apply to all orders and supersede any prior terms and conditions. Receipt of acknowledgement of order by buyer, constitutes buyer’s acceptance of terms and conditions will only be applicable to the contract notwithstanding any purported terms put forward by the buyer. 
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">2. Technical Advice</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        The advice provided by the Company's authorized representative is offered in good faith and is intended for general guidance purposes only. It is important to note that the Company cannot be held liable for manufacturer errors or circumstances that are beyond its control. Therefore, it is incumbent upon the Customer to ensure that the product aligns with their intended purpose by adhering to the manufacturer's recommendations.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">3. Samples</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        Samples are provided to assist the Customer in evaluating the quality of the goods; however, it is important to note that the provision of samples does not constitute a sale by sample. Therefore, it should be understood that the final product may not precisely match the provided samples.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">4. Variations</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        - The supplied goods are subject to the manufacturer's tolerance limits for size, texture, and colour variations. It should be noted that variation in colour, shade, size, and thickness are inherent characteristics in Ceramic tile, Porcelain tile, Vitrified tile, and Sanitary ware. Additionally, variations may occur in successive batches of material. The Customer is responsible for visually and physically inspecting the products upon receipt to ensure they align with the customer's order and that an acceptable blend of shade is achieved before any fixing takes place. It is important to note that tiles are not guaranteed against chipping, crazing, or wear unless warranted by the Company. Therefore, it is crucial for the Customer to ensure that the products are acceptable to the end user before the materials are fixed. Please be aware that the company will not entertain any claims, for whatever reason, once the products have been fixed.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">5. Product Details</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                         The Company reserves the right to alter any details or designs of the products illustrated without notice and while every effort is made to describe goods accurately no warranty is given as to accuracy and no responsibility will be accepted for error of description and any resulting loss. 
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">6. Previous Orders</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        The Company cannot guarantee the exact matching of shades from previous orders. It is important to note that due to technical reasons or lack of market demand, the Company reserves the right to discontinue the production of specific designs or sizes without prior notice. As a result, the Company will not be held liable or responsible for any unavailability of stock for the Customer.  
                    </p>
                </div>
dispatch
                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">7. Quotations & Prices</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        -Quotations provided by the Company are offered in good faith and are based on current costs, and it is important to note that they may be amended without prior notice. Any changes to the quotations apply on the date of invoice or dispatch, regardless of the order date. Furthermore, it should be understood that the quotations are based on the current stock range. All prices are subject to GST, charged at the rate operative on the invoice date.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">8. Representations</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        If the Customer wishes to rely upon any statement or representation, other than those made in the documents enclosed with the Company's quotation or acknowledgement of order, it is necessary for the Customer to set out that statement or representation in a document to be attached to or endorsed on the order. In such a case, the Company reserves the right to confirm, reject, or clarify the point and may create a new quotation. 
Additionally, the Company's "Logo" refers to the logos and emblems of the Company's business, whether registered or not. This includes the recognized business logos, trademarks, names, and emblems of the Company, and it is imperative that they are not misused by anyone. 

                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">9. Orders</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        Special orders for non-stock goods cannot be cancelled once the Company has placed an order with the manufacturer/supplier. Additionally, the Company reserves the right to refuse the cancellation of orders for goods that are ready for dispatch, in transit, or in the process of manufacture
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">10. Delivery</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        Time is not considered the essence of the Contract. Quotations regarding delivery time are provided in good faith, but delivery is contingent upon the availability of the Goods, raw materials, and supply from the Company/Manufacturer. Every reasonable effort will be made to achieve delivery within the quoted period. In the event that delivery is not accomplished within the quoted period, which is reasonable in all circumstances, the Customer, if reasonably of the opinion that such period has elapsed, must provide written notice to the company stating the reasons for such opinion. Upon receipt of such notice, the reasonable period shall be deemed to expire 7 days after service of such notice.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">11.Goods Supply and Return Policy</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        [A] Goods once supplied will not be accepted for return or exchange. 
[B] No goods will be supplied on a sale or return basis unless specifically agreed by the Company in writing. [C] Excess products purchased from our stock product range may be returned within 7 days for a full refund or credit note, provided they are returned in full box quantities and in their original packaging. This policy does not extend to Special Orders, Clearance/End of Line Products, or Natural Stone, for which returns will not be accepted. [D] No special order, in full or part, can be returned to the company. [E] In the event of any customer's official order form containing any special conditions, it is understood that such conditions are only binding to the extent that they do not conflict with the terms and conditions mentioned herewith, unless specifically accepted by the Company in writing. [F] The company reserves the right to deliver a product that may vary by up to 10% from the quantity ordered by the consumer. The consumer is required to accept the delivered quantity within this range. [G] To ensure we can promptly address any order discrepancies, please notify us within one week of receiving your order if there are any changes or incorrect items. 

                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">12.	Goods Acceptance and Delivery</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        -[A] Acceptance of the Goods or payment for the Goods by the Customer to the Company shall constitute acceptance of these conditions, where acceptance has not previously been communicated to the Company. [B] No claim for short delivery can be entertained unless signified at the time of delivery. The total number of items is shown on all delivery notes and must be signed for accordingly. Customer's signatures on delivery notes, accompanied by remarks such as "unexamined" or similar, will not be binding to the Company. [C]. Claims for damaged goods, shade variation, and any quality issue cannot be entertained unless a claim is received in writing at the Company's official office within 7 days of receipt of goods by our customer, along with pictures and video of unpacking of boxes. All damaged goods must be returned to us before a refund can be issued. The use of goods delivered implies their acceptance by the customer. [D] It is the Customer's responsibility to provide a safe environment for the delivery and storage of the goods to prevent theft or damage (from weather, etc.). We reserve the right to decline a site delivery. A charge for delivery will be quoted on request. We cannot be responsible for damage to driveways, etc., as a result of the customer requiring the delivery vehicle to drop goods on the property. [E] If the Company is requested to deliver to a site, delivery will be to the nearest hard road to the site. If the Customer requests delivery to a site beyond the nearest hard road, then all risk is with the Customer. No claims will be entertained as to the condition of the Goods on delivery or for any damage caused to the customer’s property. [F] Unloading is the responsibility of the Customer. [G] Delivery to the site of the nearest hard road requested by the Customer, established by a signed delivery note, is conclusive evidence that delivery has been made to the order of the Customer, and in compliance with the agreement. [H] The Company shall not be required to fulfil orders in the sequence in which they are placed. Failure by the Customer to take delivery of or to make payment in respect of the Goods or any one or more instalments of the Goods shall entitle the Company to treat the whole of the contract as repudiated by the Customer. [I] The company will endeavour to comply with reasonable requests by the Customer for postponement of delivery of the goods but shall be under no obligation to do so. Where delivery is postponed by agreement, otherwise than due to default by the Company, the Customer shall pay all costs and expenses, including a reasonable charge for storage and transportation occasioned thereby, and payment for the Goods shall be made on the date payment would have been due had delivery not been postponed.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">13. Force Majeure</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        In the event that the manufacture or delivery of any of the Goods is prevented or hindered  directly or indirectly by fire, war, civil commotion, strikes or lock-outs, industrial dispute, shortage of fuel  notwithstanding that the Company has taken all reasonable steps to procure the same, shortage of labour,  breakdown or partial failure of vehicles, plant or machinery, acts, orders or regulations of Government, delay on  the part of any independent subcontractor or supplier, the elements including Act of God, or any other cause  beyond the reasonable control of the Company, then the time for delivery of the Goods shall be extended for a  reasonable period having regard to the effect of the delaying cause on the manufacture or delivery.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">14. Title</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                       -[A]. Title to the Goods shall not pass to the Customer until the Customer     
   has paid all sums due and payable by it to the Company under this contract and all other prior contracts between the  Company and the Customer. Until title to the Goods has passed to the Customer, the Customer shall possess the Goods or any part thereof as a bailee of the Company. The Customer shall store the Goods or parcel thereof separately from other goods to ensure that they are clearly identifiable as the property of the Company and shall not use the Goods. No rent is payable by the Company to store such material. [B]. The Company shall be entitled to recover and resell .Goods in respect of which the Customer has not made payment and title has not passed to the Customer at any time. The Customer hereby licenses the Company, its officers, employees, and agents to enter upon any premises of the Customer for the purpose of satisfying itself that condition 12(a to c) is being complied with by the Customer or recovering any Goods in respect of which title has not passed to the Customer. [C] The Trader/Dealers/Partners/Proprietor/Company shall allow access to the warehouse to representatives of the Company at any point of time to ascertain the quantity and condition of stocks, even during non-payment by the dealer/buyer/distributor.  

                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">15. Risk</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        - [A]. If the Company delivers in its own vehicle, or any other means at the Company's choice, then the risk for the condition of the Goods remains with the Company until delivery has been made. [B]. If delivery is by a carrier or by post, transport, cargo, i.e., at the request of the Customer, or if the deliveries are requested beyond the nearest hard road (where the road/route is not good), then the risk for the condition of the Goods is with the Customer after the Goods have left the Company's premises. [C] If delivery is by carrier or by post, transport, cargo, the Company will charge the Customer for the cost of carriage, transport, cargo, post, or other delivery effected at the Customer's request and/or consent. [D] Delivery is completed by the arrival of the Goods at the requested or appointed destination and before unloading or unpacking. [E] The Company cannot assume any risk or liability for results obtained, nor for damages in excess of the original purchase price itself, which does not include labour charges or any consequential damages resulting from the use of our products. The Company shall not be liable for any expense or injury arising from the use of any product supplied, and the customer shall assume all resultant risk and liability. [F] The consumer herein acknowledges and agrees to the breakage policy, wherein they are responsible for bearing 1.5% of the breakage amount in the event of any breakage at the time of delivery
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">16. Trade Credit</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        In case of a delay in payment exceeding 45 days, non-payment, or default in payment of any legal dues by "the Customer," details of the default will be uploaded on www.leganapp.com (a part of Legal Empowerment India) to safeguard against default, as our firm/ company is registered with it. For securing a good credit rating, DEALERS /CUSTOMERS / PERSON/FIRM /COMPANY/ ORGANIZATION must maintain a good transaction record; otherwise
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">17. Payment</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        -[A] Account terms are strictly 15 DAYS, from the end of the month following the date of the invoice. [B] Cash on Delivery. Goods WILL NOT be unloaded on a C.O.D. without payment in full. [C] Interest on overdue accounts will be payable at a rate of 20.75% per annum. [D] A cheque tendered by the Customer in payment shall not be treated as payment until the payment for the same has been cleared/realized. [E] The COMPANY may get the security cheques honoured at any time, which are received towards the billed amount, with written intimation to the Trader/ Retailer/Partners/Proprietor via Email/SMS/Postal service. [F] The dealer is responsible for delivery and collection for any secondary and third-party sales done by the Company representative for the dealer or where any involvement by the dealer. [G] Any liability in the form of any kind of Government Taxes (Central or State), Service Tax, etc. would be borne by 'The Customer'. [H] If the use of our products is beyond the control of either the supplier or the manufacturer, the Company’s obligation under a warranty claim shall be to re-supply any quantity of product which is proven defective. We may give a credit note maximum 1.5% for the base value of the defective product, but before that, the balance bill amount will have to be cleared fully, else interest will be payable as per payment terms. [I] The payments must be made/cleared bill-to-bill by the Customer. [J] In the event, when during the whole financial transactions, if remains unpaid partly or fully Trader/ Dealers/ Partners/Proprietor for any reason, for any of the bills then all credit notes issued in prior data will be cancelled, will become void/reversed against the outstanding amount, and the Trader/ Dealers/ Partners/Proprietor shall be liable to make payment for the balance amount after adjustment of credit notes. [K] In the event of payment being due for the bill and GST amount being unpaid by 'The Customer' to the Company, a complaint will be filed to the tax authorities regarding non-payment of the GST amount. [L]. If any party's cheque is returned, then Rs. 3000/- will be charged to the party towards cheque returned charges, which is not waivable if 3 consecutive cheques are returned. The details of the cheque will be uploaded on www.leganapp.com. [M] In case of a delay in payment for 180 days for any invoice, then we will file a complaint with the GST department under the appropriate act for the cancellation of your GST. [N] If you give a specific design order and do not take delivery of the whole material, then losses arising from the sale of such material must be borne by you.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">18.Cancellation: </h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        -[A] Cancellation of this Contract/Bill will only be agreed by the Company on the condition that all costs and expenses incurred by the Company up to the time of cancellation and all losses or damages resulting to the Company by reason of such cancellation will be paid by "the Customer" to the Company. [B] If you cancel your order after 7 Days from purchase, there will likely be a cancellation fee of 25% of the invoice value. This is because we will have incurred costs in getting your order ready for delivery. If, however, we find that your order has not been processed during this time, there will be NO charge. 
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">19.Claims</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        [A] Any claims due to damages in transit must be claimed from the insurance company within 24 hours of delivery. The amount of the claim is decided by the Insurance Company. We are not liable for the amount of the Insurance claim. [B] Insurance expenses shall be covered and borne by "the Customer". [C] Any claim as to the condition of the Goods not apparent on visual inspection must be communicated in writing to the Company within 24 hours from the delivery of goods. After 24 hours, the Company will not entertain any complaints. [D] Subject to Terms, after 24 hours from delivery, the Customer is deemed to have accepted the Goods as having been supplied in good condition, and in accordance with the order. [E] Liability of the Company for the defective condition of any of the Goods supplied will not exceed the invoice value of the Goods in respect of which the complaint is made. [F] No claim may be made in respect of the defective condition of the Goods once they have been used by fixing to the wall/floor or by any attempt to fix the same to the wall/ floor. [G] In the event that the Goods are not manufactured by the Company, then the Company gives no assurance, warranty, or guarantee whatsoever that the sale or use of the Goods will not infringe copyright, registered design, design copyright, or other intellectual property rights of any other person, firm, or company. 
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">20. Override</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        The Company's terms and conditions override any conditions of Sale/Purchase of the customer.  The Customer's Conditions are only effective insofar as they do not conflict with the Company's conditions.  
                    </p>
                </div>

                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">21.Insolvency</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                        If the customer shall become bankrupt or unable to pay its debts as prescribed by the Insolvency  Act, or compound with its creditors, or in the event of a resolution being passed or proceedings commenced for  the administration or liquidation of the Customer (other than for a voluntary winding up for the purpose of  reconstruction or amalgamation), or if a Receiver, Manager, Administrator, or Administrative Receiver is  appointed for all or any part of its assets or undertaking, the Company shall be entitled to cancel the contract in  whole or in part by notice in writing without prejudice to any right or remedy accrued or accruing to the Company.
                    </p>
                </div>
                
                <div style="break-inside: avoid;">
                    <h3 style="color: #2c3e50; margin: 3px 0; font-size: 8px;">22.Dispute Settlement and Governing Law</h3>
                    <p style="color: #444; line-height: 1.1; margin-bottom: 7px; font-size: 7px;">
                    In the event that any dispute arises between the Parties in, the Parties shall conduct negotiations in good faith to solve such dispute. If mutual resolution cannot be reached within 15 (fifteen) days after the commencement of such discussions, the Parties shall refer such dispute to arbitration as per the Arbitration and Conciliation Act, 1996 and shall be conducted by the Arco Dispute Resolution Private Limited (‘Arbitration Institution’) in accordance with their arbitration rules for the time being in force. The Parties can mutually agree and appoint a sole arbitrator from the panel of the Arbitration Institution. The seat and venue of the arbitration shall be Morbi, Gujarat and the language of the arbitration proceedings shall be English/ Hindi/ Gujarati. The Parties can also opt to resolve the dispute(s) in order to reach amicable resolution through online mode via Jupitice /Zoom/ Google Meet platform. The arbitration award will be final and binding on both parties. The losing party shall be responsible for paying all arbitration costs incurred by the winning party. The provisions of this Agreement shall be governed by, and construed in accordance with the laws of India.
                    </p>
                </div>
                
            </div>
        </div>
    </div>
    """


def get_rendered_template(
    doc,
    name=None,
    print_format=None,
    meta=None,
    no_letterhead=None,
    letterhead=None,
    trigger_print=False,
    settings=None,
):

    print_settings = frappe.get_single("Print Settings").as_dict()
    print_settings.update(settings or {})
    if isinstance(no_letterhead, str):
        no_letterhead = cint(no_letterhead)
    elif no_letterhead is None:
        no_letterhead = not cint(print_settings.with_letterhead)

    doc.flags.in_print = True
    doc.flags.print_settings = print_settings

    if not frappe.flags.ignore_print_permissions:
        validate_print_permission(doc)

    if doc.meta.is_submittable:
        if doc.docstatus.is_draft() and not cint(print_settings.allow_print_for_draft):
            frappe.throw(_("Not allowed to print draft documents"),
                         frappe.PermissionError)
        if doc.docstatus.is_cancelled() and not cint(print_settings.allow_print_for_cancelled):
            frappe.throw(
                _("Not allowed to print cancelled documents"), frappe.PermissionError)

    doc.run_method("before_print", print_settings)

    if not hasattr(doc, "print_heading"):
        doc.print_heading = None
    if not hasattr(doc, "sub_heading"):
        doc.sub_heading = None

    if not meta:
        meta = frappe.get_meta(doc.doctype)

    jenv = frappe.get_jenv()
    format_data, format_data_map = [], {}

    # determine template
    if print_format:
        doc.print_section_headings = print_format.show_section_headings
        doc.print_line_breaks = print_format.line_breaks
        doc.align_labels_right = print_format.align_labels_right
        doc.absolute_value = print_format.absolute_value

        def get_template_from_string():
            return jenv.from_string(get_print_format(doc.doctype, print_format))

        if print_format.custom_format:
            template = get_template_from_string()
        elif print_format.format_data:
            # set format data
            format_data = json.loads(print_format.format_data)
            for df in format_data:
                format_data_map[df.get("fieldname")] = df
                if "visible_columns" in df:
                    for _df in df.get("visible_columns"):
                        format_data_map[_df.get("fieldname")] = _df
            doc.format_data_map = format_data_map
            template = "standard"
        elif print_format.standard == "Yes":
            template = get_template_from_string()
        else:
            # fallback
            template = "standard"
    else:
        template = "standard"

    if template == "standard":
        template = jenv.get_template(standard_format)

    letter_head = frappe._dict(get_letter_head(
        doc, no_letterhead, letterhead) or {})
    if letter_head.content:
        letter_head.content = frappe.utils.jinja.render_template(
            letter_head.content, {"doc": doc.as_dict()}
        )
    if letter_head.footer:
        letter_head.footer = frappe.utils.jinja.render_template(
            letter_head.footer, {"doc": doc.as_dict()}
        )

    convert_markdown(doc, meta)

    args = {}
    # extract `print_heading_template` from the first field and remove it
    if format_data and format_data[0].get("fieldname") == "print_heading_template":
        args["print_heading_template"] = format_data.pop(0).get("options")

    args.update(
        {
            "doc": doc,
            "meta": frappe.get_meta(doc.doctype),
            "layout": make_layout(doc, meta, format_data),
            "no_letterhead": no_letterhead,
            "trigger_print": cint(trigger_print),
            "letter_head": letter_head.content,
            "footer": letter_head.footer,
            "print_settings": print_settings,
        }
    )

    try:
        html = template.render(args, filters={"len": len})

        # Add custom page for Sales Invoice
        if doc.doctype == "Sales Invoice":
            pass
            # if print_format.name.startswith("Lot") or "Signed" in print_format.name:
            #     html = html + get_terms_and_conditions_html()

    except Exception as e:
        frappe.throw(
            _("Error in print format on line {0}: {1}").format(
                _guess_template_error_line_number(template), e
            ),
            exc=frappe.PrintFormatError,
            title=_("Print Format Error"),
        )

    if cint(trigger_print):
        html += trigger_print_script

    return html


def _guess_template_error_line_number(template) -> int | None:
    """Guess line on which exception occured from current traceback."""
    with contextlib.suppress(Exception):
        import sys
        import traceback

        _, _, tb = sys.exc_info()

        for frame in reversed(traceback.extract_tb(tb)):
            if template.filename in frame.filename:
                return frame.lineno


def set_link_titles(doc):
    # Adds name with title of link field doctype to __link_titles
    if not doc.get("__link_titles"):
        setattr(doc, "__link_titles", {})

    meta = frappe.get_meta(doc.doctype)
    set_title_values_for_link_and_dynamic_link_fields(meta, doc)
    set_title_values_for_table_and_multiselect_fields(meta, doc)


def set_title_values_for_link_and_dynamic_link_fields(meta, doc, parent_doc=None):
    if parent_doc and not parent_doc.get("__link_titles"):
        setattr(parent_doc, "__link_titles", {})
    elif doc and not doc.get("__link_titles"):
        setattr(doc, "__link_titles", {})

    for field in meta.get_link_fields() + meta.get_dynamic_link_fields():
        if not doc.get(field.fieldname):
            continue

        # If link field, then get doctype from options
        # If dynamic link field, then get doctype from dependent field
        doctype = field.options if field.fieldtype == "Link" else doc.get(
            field.options)

        meta = frappe.get_meta(doctype)
        if not meta or not (meta.title_field and meta.show_title_field_in_link):
            continue

        link_title = frappe.get_cached_value(
            doctype, doc.get(field.fieldname), meta.title_field)
        if parent_doc:
            parent_doc.__link_titles[f"{doctype}::{doc.get(field.fieldname)}"] = link_title
        elif doc:
            doc.__link_titles[f"{doctype}::{doc.get(field.fieldname)}"] = link_title


def set_title_values_for_table_and_multiselect_fields(meta, doc):
    for field in meta.get_table_fields():
        if not doc.get(field.fieldname):
            continue

        _meta = frappe.get_meta(field.options)
        for value in doc.get(field.fieldname):
            set_title_values_for_link_and_dynamic_link_fields(
                _meta, value, doc)


def convert_markdown(doc, meta):
    """Convert text field values to markdown if necessary"""
    for field in meta.fields:
        if field.fieldtype == "Text Editor":
            value = doc.get(field.fieldname)
            if value and "<!-- markdown -->" in value:
                doc.set(field.fieldname, frappe.utils.md_to_html(value))


@frappe.whitelist()
def get_html_and_style(
    doc,
    name=None,
    print_format=None,
    meta=None,
    no_letterhead=None,
    letterhead=None,
    trigger_print=False,
    style=None,
    settings=None,
    templates=None,
):
    """Returns `html` and `style` of print format, used in PDF etc"""

    if isinstance(doc, str) and isinstance(name, str):
        doc = frappe.get_doc(doc, name)

    if isinstance(doc, str):
        doc = frappe.get_doc(json.loads(doc))

    print_format = get_print_format_doc(
        print_format, meta=meta or frappe.get_meta(doc.doctype))
    set_link_titles(doc)

    try:
        html = get_rendered_template(
            doc,
            name=name,
            print_format=print_format,
            meta=meta,
            no_letterhead=no_letterhead,
            letterhead=letterhead,
            trigger_print=trigger_print,
            settings=frappe.parse_json(settings),
        )
    except frappe.TemplateNotFoundError:
        frappe.clear_last_message()
        html = None
    # frappe.msgprint(f"Getting HTML and Style of {html} {style} {print_format}")
    return {"html": html, "style": get_print_style(style=style, print_format=print_format)}


@frappe.whitelist()
def get_rendered_raw_commands(doc, name=None, print_format=None, meta=None, lang=None):
    """Returns Rendered Raw Commands of print format, used to send directly to printer"""

    if isinstance(doc, str) and isinstance(name, str):
        doc = frappe.get_doc(doc, name)

    if isinstance(doc, str):
        doc = frappe.get_doc(json.loads(doc))

    print_format = get_print_format_doc(
        print_format, meta=meta or frappe.get_meta(doc.doctype))

    if not print_format or (print_format and not print_format.raw_printing):
        frappe.throw(
            _("{0} is not a raw printing format.").format(
                print_format), frappe.TemplateNotFoundError
        )

    return {
        "raw_commands": get_rendered_template(doc, name=name, print_format=print_format, meta=meta)
    }


def validate_print_permission(doc):
    for ptype in ("read", "print"):
        if frappe.has_permission(doc.doctype, ptype, doc) or frappe.has_website_permission(doc):
            return

    key = frappe.form_dict.key
    if key and isinstance(key, str):
        validate_key(key, doc)
    else:
        raise frappe.PermissionError(
            _("You do not have permission to view this document"))


def validate_key(key, doc):
    document_key_expiry = frappe.get_cached_value(
        "Document Share Key",
        {"reference_doctype": doc.doctype, "reference_docname": doc.name, "key": key},
        ["expires_on"],
    )
    if document_key_expiry is not None:
        if is_expired(document_key_expiry[0]):
            raise frappe.exceptions.LinkExpired
        else:
            return

    # TODO: Deprecate this! kept it for backward compatibility
    if frappe.get_system_settings("allow_older_web_view_links") and key == doc.get_signature():
        return

    raise frappe.exceptions.InvalidKeyError


def get_letter_head(doc, no_letterhead, letterhead=None):
    if no_letterhead:
        return {}
    if letterhead:
        return frappe.db.get_value("Letter Head", letterhead, ["content", "footer"], as_dict=True)
    if doc.get("letter_head"):
        return frappe.db.get_value("Letter Head", doc.letter_head, ["content", "footer"], as_dict=True)
    else:
        return (
            frappe.db.get_value("Letter Head", {"is_default": 1}, [
                                "content", "footer"], as_dict=True) or {}
        )


def get_print_format(doctype, print_format):
    if print_format.disabled:
        frappe.throw(
            _("Print Format {0} is disabled").format(
                print_format.name), frappe.DoesNotExistError
        )

    # server, find template
    module = print_format.module or frappe.db.get_value(
        "DocType", doctype, "module")
    path = os.path.join(
        get_module_path(module, "Print Format", print_format.name),
        frappe.scrub(print_format.name) + ".html",
    )

    if os.path.exists(path):
        with open(path) as pffile:
            return pffile.read()
    else:
        if print_format.raw_printing:
            return print_format.raw_commands
        if print_format.html:
            return print_format.html

        frappe.throw(_("No template found at path: {0}").format(
            path), frappe.TemplateNotFoundError)


def make_layout(doc, meta, format_data=None):
    """Builds a hierarchical layout object from the fields list to be rendered
    by `standard.html`

    :param doc: Document to be rendered.
    :param meta: Document meta object (doctype).
    :param format_data: Fields sequence and properties defined by Print Format Builder."""
    layout, page = [], []
    layout.append(page)

    def get_new_section():
        return {"columns": [], "has_data": False}

    def append_empty_field_dict_to_page_column(page):
        """append empty columns dict to page layout"""
        if not page[-1]["columns"]:
            page[-1]["columns"].append({"fields": []})

    for df in format_data or meta.fields:
        if format_data:
            # embellish df with original properties
            df = frappe._dict(df)
            if df.fieldname:
                original = meta.get_field(df.fieldname)
                if original:
                    newdf = original.as_dict()
                    newdf.hide_in_print_layout = original.get(
                        "hide_in_print_layout")
                    newdf.update(df)
                    df = newdf

            df.print_hide = 0

        if df.fieldtype == "Section Break" or page == []:
            if len(page) > 1:
                if page[-1]["has_data"] == False:
                    # truncate last section if empty
                    del page[-1]

            section = get_new_section()
            if df.fieldtype == "Section Break" and df.label:
                section["label"] = df.label

            page.append(section)

        elif df.fieldtype == "Column Break":
            # if last column break and last column is not empty
            page[-1]["columns"].append({"fields": []})

        else:
            # add a column if not yet added
            append_empty_field_dict_to_page_column(page)

        if df.fieldtype == "HTML" and df.options:
            doc.set(df.fieldname, True)  # show this field

        if df.fieldtype == "Signature" and not doc.get(df.fieldname):
            placeholder_image = "/assets/frappe/images/signature-placeholder.png"
            doc.set(df.fieldname, placeholder_image)

        if is_visible(df, doc) and has_value(df, doc):
            append_empty_field_dict_to_page_column(page)

            page[-1]["columns"][-1]["fields"].append(df)

            # section has fields
            page[-1]["has_data"] = True

            # if table, add the row info in the field
            # if a page break is found, create a new docfield
            if df.fieldtype == "Table":
                df.rows = []
                df.start = 0
                df.end = None
                for i, row in enumerate(doc.get(df.fieldname)):
                    if row.get("page_break"):
                        # close the earlier row
                        df.end = i

                        # new page, with empty section and column
                        page = [get_new_section()]
                        layout.append(page)
                        append_empty_field_dict_to_page_column(page)

                        # continue the table in a new page
                        df = copy.copy(df)
                        df.start = i
                        df.end = None
                        page[-1]["columns"][-1]["fields"].append(df)

    return layout


def is_visible(df, doc):
    """Returns True if docfield is visible in print layout and does not have print_hide set."""
    if df.fieldtype in ("Section Break", "Column Break", "Button"):
        return False

    if (df.permlevel or 0) > 0 and not doc.has_permlevel_access_to(df.fieldname, df):
        return False

    return not doc.is_print_hide(df.fieldname, df)


def has_value(df, doc):
    value = doc.get(df.fieldname)
    if value in (None, ""):
        return False

    elif isinstance(value, str) and not strip_html(value).strip():
        if df.fieldtype in ["Text", "Text Editor"]:
            return True

        return False

    elif isinstance(value, list) and not len(value):
        return False

    return True


def get_print_style(style=None, print_format=None, for_legacy=False):
    print_settings = frappe.get_doc("Print Settings")

    if not style:
        style = print_settings.print_style or ""

    context = {
        "print_settings": print_settings,
        "print_style": style,
        "font": get_font(print_settings, print_format, for_legacy),
    }

    css = frappe.get_template("templates/styles/standard.css").render(context)

    if style and frappe.db.exists("Print Style", style):
        css = css + "\n" + frappe.db.get_value("Print Style", style, "css")

    # move @import to top
    for at_import in list(set(re.findall(r"(@import url\([^\)]+\)[;]?)", css))):
        css = css.replace(at_import, "")

        # prepend css with at_import
        css = at_import + css

    if print_format and print_format.css:
        css += "\n\n" + print_format.css

    return css


def get_font(print_settings, print_format=None, for_legacy=False):
    default = 'Inter, "Helvetica Neue", Helvetica, Arial, "Open Sans", sans-serif'
    if for_legacy:
        return default

    font = None
    if print_format:
        if print_format.font and print_format.font != "Default":
            font = f"{print_format.font}, sans-serif"

    if not font:
        if print_settings.font and print_settings.font != "Default":
            font = f"{print_settings.font}, sans-serif"

        else:
            font = default

    return font


def get_visible_columns(data, table_meta, df):
    """Returns list of visible columns based on print_hide and if all columns have value."""
    columns = []
    doc = data[0] or frappe.new_doc(df.options)

    hide_in_print_layout = df.get("hide_in_print_layout") or []

    def add_column(col_df):
        if col_df.fieldname in hide_in_print_layout:
            return False
        return is_visible(col_df, doc) and column_has_value(data, col_df.get("fieldname"), col_df)

    if df.get("visible_columns"):
        # columns specified by column builder
        for col_df in df.get("visible_columns"):
            # load default docfield properties
            docfield = table_meta.get_field(col_df.get("fieldname"))
            if not docfield:
                continue
            newdf = docfield.as_dict().copy()
            newdf.update(col_df)
            if add_column(newdf):
                columns.append(newdf)
    else:
        for col_df in table_meta.fields:
            if add_column(col_df):
                columns.append(col_df)

    return columns


def column_has_value(data, fieldname, col_df):
    """Check if at least one cell in column has non-zero and non-blank value"""
    has_value = False

    if col_df.fieldtype in ["Float", "Currency"] and not col_df.print_hide_if_no_value:
        return True

    for row in data:
        value = row.get(fieldname)
        if value:
            if isinstance(value, str):
                if strip_html(value).strip():
                    has_value = True
                    break
            else:
                has_value = True
                break

    return has_value


trigger_print_script = """
<script>
//allow wrapping of long tr
var elements = document.getElementsByTagName("tr");
var i = elements.length;
while (i--) {
    if(elements[i].clientHeight>300){
        elements[i].setAttribute("style", "page-break-inside: auto;");
    }
}

window.print();

// close the window after print
// NOTE: doesn't close if print is cancelled in Chrome
// Changed timeout to 5s from 1s because it blocked mobile view rendering
setTimeout(function() {
    window.close();
}, 5000);
</script>
"""
