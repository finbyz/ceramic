import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.mapper import get_mapped_doc
from frappe.model.utils import get_fetch_values
from erpnext.stock.doctype.delivery_note.delivery_note import get_returned_qty_map,get_invoiced_qty_map
from frappe.contacts.doctype.address.address import get_company_address
from ceramic.ceramic.doc_events.sales_order import calculate_rate, get_tax_template
from ceramic.api import company_authorization
import jinja2

def on_update_after_submit(self, method):
    update_gl_entry(self)

def update_gl_entry(self):
    gl_pc = frappe.db.get_value("GL Entry", {'voucher_no' : self.name, "primary_customer" : ['is', 'NOT NULL']}, 'primary_customer')
    if gl_pc != self.primary_customer:
        frappe.db.sql(f"""
            UPDATE `tabGL Entry`
            SET primary_customer = '{self.primary_customer}'
            WHERE primary_customer != '' and primary_customer is NOT NULL and voucher_no = '{self.name}' and is_cancelled = 0
        """)

def before_submit(self, method):
    validate_taxes_and_charges(self)

def before_validate(self, method):
    self.flags.ignore_permissions = True
    if self.amended_from and self.authority == "Authorized":
        for item in self.items:
            if item.delivery_docname:
                item.delivery_docname = None
                item.delivery_childname = None
    if self.is_opening == "No":	
        self.dont_replicate = 1
    else:
        self.dont_replicate = 0
    if self.si_ref:
        invoice_company, invoice_net_total, total_qty = frappe.db.get_value("Sales Invoice",self.si_ref,["company","net_total","total_qty"])

        for item in self.items:
            item.discounted_amount = invoice_net_total * item.net_amount / self.net_total
            item.discounted_net_amount = item.discounted_amount

            # if not item.rate and item.delivery_childname:
            # 	item.rate = frappe.db.get_value("Delivery Note Item", item.delivery_childname, 'discounted_rate')
        if self.authority == "Unauthorized":
            self.total_si_qty = flt(total_qty)

    if self.authority == "Unauthorized":
        for item in self.items:
            item.full_rate = 0
            item.full_qty = 0
        
    if self.authority == "Authorized":
        for item in self.items:
            if not item.delivery_docname:
                if not item.full_rate:
                    item.full_rate = item.rate

                if not item.full_qty:
                    item.full_qty = item.qty
    
    if not self.primary_customer:
        self.primary_customer = self.customer
    
    if self.is_return:
        for item in self.items:
            item.full_qty = item.qty

    # if company is authorized then update_stock should be 1
    if self.authority == "Authorized" and not (self.items[0].delivery_note or self.items[0].delivery_docname):
        self.update_stock = 1

    update_sales_team(self)
    update_tax_paid_check_in_taxes(self) #comment when confirmed,commented to solve error in opening invoice

def before_naming(self, method):
    if self.is_opening == "Yes":
        if not self.get('name'):
            self.naming_series = 'O' + self.naming_series

def on_submit(self, test):
    company_authorization(self)
    # cond=""
    # ig_dict = {}
    # for i in self.items:
    # 	rate = i.sqf_rate if i.sqf_rate else i.rate
    # 	if ((i.item_group, rate) not in ig_dict.keys()) :
    # 		ig_dict.update({(i.item_group, rate) : {'qty' : i.qty, 'sqf_rate': i.sqf_rate}})
    # 	else:
    # 		ig_dict.update({(i.item_group, rate) : {'qty' : ig_dict[(i.item_group, rate)]['qty'] + i.qty, 'sqf_rate': i.sqf_rate}})
    # for row in ig_dict:
    # 	sqf_calculation = frappe.db.get_value("Item Group", row[0], "sqf_calculation")
    # 	# cond+=f"<p>item Name:{i.item_name}</p><p>{i.qty} * {i.rate} = {i.amount}<p>"
    # 	cond+=f"<p>{row[0]}</p>"
    # 	if ig_dict[row]['sqf_rate'] == 0:
    # 		cond+=f"<p>{ig_dict[row]['qty']} * {row[1]} = {ig_dict[row]['qty'] * row[1]}</p>"
    # 	else:
    # 		if sqf_calculation:
    # 			cond+=f" <p>{ ig_dict[row]['qty'] } * { (row[1]) } *{sqf_calculation} = { ig_dict[row]['qty'] * row[1] * sqf_calculation}</p>"
    # 		else:
    # 			 cond+=f"<p>{ ig_dict[row]['qty'] } * { (row[1]) } ={ ig_dict[row]['qty'] * row[1]}</p>"
    # if self.authority == "Unauthorized":
    # 	remarks=f"""<p>Customer: {self.billing_customer if self.billing_customer else self.customer}</p>
    # 	<p>{cond}</p>
    # 	<p>Taxes & Charges: {self.total_taxes_and_charges}</p>
    # 	<p>Bill : {self.discounted_rounded_total}</p>
    # 	<p>Other: {self.real_difference_amount}</p>
    # 	<p> Total Quantity: {self.total_qty}</p>
    # 	"""
    # 	self.db_set("remarks", remarks)

    
    if self.authority == "Unauthorized":
        if self.real_difference_amount > 0:
            self.db_set("pay_amount_left", self.real_difference_amount)
        elif self.real_difference_amount < 0:
            self.db_set("pay_amount_left", 0)

    create_main_sales_invoice(self)
    if self.si_ref:
        si_ref = frappe.db.get_value("Sales Invoice",self.si_ref,"si_ref")
        if not si_ref:
            frappe.db.set_value("Sales Invoice",self.si_ref,"si_ref",self.name)
        elif si_ref != self.name:
            frappe.throw("Sales Invoice already generated for: {}".format(frappe.bold(self.si_ref)))

def before_update_after_submit(self, method):
    """On Update after Submit Custom Function for Sales Invoice"""
    update_linked_invoice(self)

def on_cancel(self, test):
    """On Cancel Custom Function for Sales Invoice"""
    cancel_main_sales_invoice(self)

def on_trash(self, test):
    delete_sales_invoice(self)

def update_sales_team(self):
    if (self.customer and not self.primary_customer):
        self.sales_team = []
        alternate_company = frappe.db.get_value("Company",self.company,"alternate_company")
        
        customer_sales_team = frappe.db.get_all("Sales Team",{"parent":self.customer},['*'])

        for row in customer_sales_team:
            if row.company in [self.company, alternate_company] and row.sales_person:
                self.append("sales_team",{
                    "sales_person": row.sales_person,
                    "contact_no": row.contact_no,
                    "allocated_percentage": row.allocated_percentage,
                    "allocated_amount": row.allocated_amount,
                    "commission_rate": row.commission_rate,
                    "incentives": row.incentives,
                    "company": row.company,
                    "regional_sales_manager": self.regional_sales_manager,
                    "sales_manager": row.sales_manager
                })


    elif (self.customer and self.primary_customer):
        self.sales_team = []
        alternate_company = frappe.db.get_value("Company",self.company,"alternate_company")
        
        customer_sales_team = frappe.db.get_all("Sales Team",{"parent":self.primary_customer},['*'])

        for row in customer_sales_team:
            if row.company in [self.company, alternate_company] and row.sales_person:
                self.append("sales_team",{
                    "sales_person": row.sales_person,
                    "contact_no": row.contact_no,
                    "allocated_percentage": row.allocated_percentage,
                    "allocated_amount": row.allocated_amount,
                    "commission_rate": row.commission_rate,
                    "incentives": row.incentives,
                    "company": row.company,
                    "regional_sales_manager": self.regional_sales_manager,
                    "sales_manager": row.sales_manager
                })

def update_tax_paid_check_in_taxes(self):
    tax_dict = {}
    get_tax_template_details = get_tax_template(self.tax_category, self.company, self.tax_paid, self.is_opening)
    if get_tax_template_details:
        if self.taxes_and_charges != get_tax_template_details:
            self.taxes_and_charges = get_tax_template_details
        data = frappe.get_all("Sales Taxes and Charges",{"parent":get_tax_template_details},["charge_type","account_head","included_in_print_rate","tax_exclusive"])
        if data:
            for row in data:
                tax_dict[(row.charge_type, row.account_head)] = row
    if tax_dict:
        for tax in self.taxes:
            tax_template_data = tax_dict.get((tax.charge_type, tax.account_head))
            if tax_template_data:
                tax.included_in_print_rate = tax_template_data.included_in_print_rate
                tax.tax_exclusive = tax_template_data.tax_exclusive
            else:
                tax.tax_exclusive = self.tax_paid
                
def change_delivery_authority(name):
    dn_status = frappe.get_value("Delivery Note", name, "status")
    if dn_status == 'Completed':
        frappe.db.set_value("Delivery Note",name, "authority", "Unauthorized")
    else:
        frappe.db.set_value("Delivery Note",name, "authority", "Authorized")
    
# Create New Invouice on Submit
def create_main_sales_invoice(self):
    
    # Getting authority of company
    authority = frappe.db.get_value("Company", self.company, "authority")
    

    def get_sales_invoice_entry(source_name, target_doc=None, ignore_permissions= True):
        def set_target_values(source, target):
            target_company = frappe.db.get_value("Company", source.company, "alternate_company")
            target.company = target_company
            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source.company, "abbr")
            target.cost_center = source.cost_center.replace(source_company_abbr, target_company_abbr)
            target.si_ref = self.name
            target.authority = "Unauthorized"
            
            if source.is_return:
                target.is_return = source.is_return
                target.return_against = frappe.db.get_value("Sales Invoice", source.return_against, 'si_ref')

            if source.customer and source.primary_customer and source.is_opening == "Yes":
                target.customer = source.primary_customer
            else:
                target.customer = source.customer

            if source.debit_to:
                target.debit_to = source.debit_to.replace(source_company_abbr, target_company_abbr)
            if source.taxes_and_charges:
                taxes_and_charges = source.taxes_and_charges.replace(source_company_abbr, target_company_abbr)
                if frappe.db.exists("Sales Taxes and Charges Template", taxes_and_charges):
                    target.taxes_and_charges = taxes_and_charges
                else:
                    target.taxes_and_charges = ''

            if source.taxes:
                for index, i in enumerate(source.taxes):
                    target.taxes[index].charge_type = source.taxes[index].charge_type
                    target.taxes[index].included_in_print_rate = source.taxes[index].included_in_print_rate
                    if source.taxes[index].cost_center:
                        target.taxes[index].cost_center = source.taxes[index].cost_center.replace(source_company_abbr, target_company_abbr)
                    if source.taxes[index].account_head:
                        target.taxes[index].account_head = source.taxes[index].account_head.replace(source_company_abbr, target_company_abbr)
            if self.amended_from:
                name = frappe.db.get_value("Sales Invoice", {"si_ref": source.amended_from}, "name")
                target.amended_from = name

            target.set_missing_values()

        def account_details(source_doc, target_doc, source_parent):
            target_company = frappe.db.get_value("Company", source_parent.company, "alternate_company")

            target_company_abbr = frappe.db.get_value("Company", target_company, "abbr")
            source_company_abbr = frappe.db.get_value("Company", source_parent.company, "abbr")
            doc = frappe.get_doc("Company", target_company)

            target_doc.real_qty = source_doc.qty

            if source_doc.income_account:
                target_doc.income_account = source_doc.income_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.expense_account:
                target_doc.expense_account = source_doc.expense_account.replace(source_company_abbr, target_company_abbr)
            if source_doc.cost_center:
                target_doc.cost_center = source_doc.cost_center.replace(source_company_abbr, target_company_abbr)

        fields = {
            "Sales Invoice": {
                "doctype": "Sales Invoice",
                "field_map": {
                    "si_ref": "name",
                    "is_opening": "is_opening",
                    "currency" : "currency"
                },
                "field_no_map":{
                    "authority",
                    "update_stock",
                    "customer"
                }
            },
            "Sales Invoice Item": {
                "doctype": "Sales Invoice Item",
                "field_map": {
                    "item_design": "item_code",
                    "item_code": "item_design",
                    "full_rate": "rate",
                    "full_qty": "qty",
                    "rate": "discounted_rate",
                    "qty": "real_qty",
                    "delivery_docname": "delivery_note",
                    "delivery_childname": "dn_detail",
                    "so_childname": "so_detail",
                    "so_docname": "sales_order",
                    "real_batch_no": "batch_no",
                    "is_opening": "is_opening"
                },
                "field_no_map": {
                    "full_rate",
                    "full_qty",
                    "series",
                    "real_batch_no"
                },
                "postprocess": account_details,
            }
        }

        doclist = get_mapped_doc(
            "Sales Invoice",
            source_name,
            fields,
            target_doc,
            set_target_values,
            ignore_permissions=ignore_permissions
        )

        return doclist
        
    def make_si_from_dn(source_name, target_doc=None):
        doc = frappe.get_doc('Delivery Note', source_name)

        to_make_invoice_qty_map = {}
        returned_qty_map = get_returned_qty_map(source_name)
        invoiced_qty_map = get_invoiced_qty_map(source_name)

        def set_missing_values(source, target):
            source_company_abbr = frappe.db.get_value("Company", self.company, "abbr")
            target_company_abbr = frappe.db.get_value("Company", source.company, "abbr")
            target.ignore_pricing_rule = 1
            target.run_method("set_missing_values")
            target.run_method("set_po_nos")
            target.cost_center = self.cost_center.replace(source_company_abbr, target_company_abbr)
            if len(target.get("items")) == 0:
                frappe.throw(_("All these items have already been invoiced"))

            target.run_method("calculate_taxes_and_totals")

            # set company address
            if source.company_address:
                target.update({'company_address': source.company_address})
            else:
                # set company address
                target.update(get_company_address(target.company))

            if target.company_address:
                target.update(get_fetch_values("Sales Invoice", 'company_address', target.company_address))

        def update_item(source_doc, target_doc, source_parent):
            target_company_income_account = frappe.db.get_value("Company", source_parent.company, "default_income_account")
            if target_company_income_account:
                target_doc.income_account = target_company_income_account

            target_doc.qty = to_make_invoice_qty_map[source_doc.name]
            
            if source_doc.serial_no and source_parent.per_billed > 0 and not source_parent.is_return:
                target_doc.serial_no = get_delivery_note_serial_no(source_doc.item_code,
                    target_doc.qty, source_parent.name)

        def get_pending_qty(item_row):
            pending_qty = item_row.qty - invoiced_qty_map.get(item_row.name, 0)

            returned_qty = 0
            if returned_qty_map.get(item_row.item_code, 0) > 0:
                returned_qty = flt(returned_qty_map.get(item_row.item_code, 0))
                returned_qty_map[item_row.item_code] -= pending_qty

            if returned_qty:
                if returned_qty >= pending_qty:
                    pending_qty = 0
                    returned_qty -= pending_qty
                else:
                    pending_qty -= returned_qty
                    returned_qty = 0

            to_make_invoice_qty_map[item_row.name] = pending_qty

            return pending_qty

        doc = get_mapped_doc("Delivery Note", source_name, {
            "Delivery Note": {
                "doctype": "Sales Invoice",
                "field_map": {
                    "is_return": "is_return"
                },
                "validation": {
                    "docstatus": ["=", 1]
                }
            },
            "Delivery Note Item": {
                "doctype": "Sales Invoice Item",
                "field_map": {
                    "name": "dn_detail",
                    "parent": "delivery_note",
                    "so_detail": "so_detail",
                    "against_sales_order": "sales_order",
                    "serial_no": "serial_no",
                    "cost_center": "cost_center",
                },
                "postprocess": update_item,
                "filter": lambda d: get_pending_qty(d) <= 0 if not doc.get("is_return") else get_pending_qty(d) > 0
            },
            "Sales Taxes and Charges": {
                "doctype": "Sales Taxes and Charges",
                "add_if_empty": True
            },
            "Sales Team": {
                "doctype": "Sales Team",
                "field_map": {
                    "incentives": "incentives"
                },
                "add_if_empty": True
            }
        }, target_doc, set_missing_values)

        return doc

    # If company is authorized then only cancel another invoice
    if self.items[0].delivery_docname:
        delivery_doc = frappe.get_doc("Delivery Note", self.items[0].delivery_docname)
        
    if authority == "Authorized" and not self.dont_replicate:
        if self.items[0].delivery_docname:
            if delivery_doc.discounted_grand_total == self.grand_total:
                si = make_si_from_dn(delivery_doc.name)
            else:
                si = get_sales_invoice_entry(self.name)
        else:
            si = get_sales_invoice_entry(self.name)
        si.naming_series = 'A' + str(self.company_series) + self.naming_series
        si.series_value = self.series_value
        si.flags.ignore_permissions = True
        si.si_ref = self.name
        si.set_posting_time = self.set_posting_time
        si.posting_date = self.posting_date
        si.posting_time = self.posting_time
        if self.amended_from:
            si.amended_from = frappe.db.get_value("Sales Invoice", {"si_ref": self.amended_from}, "name")
        si.flags.ignore_mandatory=True
        si.save(ignore_permissions = True)
        for tax in si.taxes:
            if tax.tax_exclusive and tax.charge_type != "Actual":
                tax.included_in_print_rate = 1
        si.save(ignore_permissions = True)
        si.pay_amount_left = si.rounded_total - self.rounded_total
        if si.pay_amount_left < 0:
            si.pay_amount_left = 0.0
        si.save(ignore_permissions = True)
        self.db_set('si_ref', si.name)
        si.submit()
    
    if authority == "Unauthorized" and not self.si_ref:
        self.db_set('pay_amount_left', self.rounded_total)

def validate(self, method):
    calculate_rate(self)
    self.calculate_taxes_and_totals()
    update_discounted_net_total(self)
    calculate_gst_taxable_value(self)
    calculate_area(self)
    # validate_payment_terms_template(self) # ISS-07735
    if self._action == "submit":
        validate_dn_tax(self)
    # if self._action == "submit":
    # 	validate_tax_template(self)
    set_remarks(self)

def get_formatted(value, obj, field_name):
    """
    Helper function to format values in the Jinja template.
    """
    if field_name == 'rate':
        return f"₹ {value:.2f}"
    elif field_name == 'grand_total':
        return f"₹ {value:.2f}"
    elif field_name == 'total_qty':
        return f"{int(value)}"
    elif field_name == 'total_taxes_and_charges':
        return f"₹ {value:.2f}"
    elif field_name == 'real_difference_amount':
        return f"₹ {value:.2f}"
    elif field_name == 'discounted_rounded_total':
        return f"₹ {value:.2f}"
    else:
        return value

def set_remarks(self):
    if self.authority!='Authorized':
        customer = ""
        if self.billing_customer:
            customer = self.billing_customer
        else:
            customer = self.customer

        ig_dict = {}
        total_qty = 0
        for row in self.items:
            rate = row.sqf_rate or row.rate
            if (row.item_group, rate) not in ig_dict:
                ig_dict[(row.item_group, rate)] = {'qty': row.qty, 'sqf_rate': row.sqf_rate or 0}
            else:
                ig_dict[(row.item_group, rate)]['qty'] += row.qty
            total_qty += row.qty

        template = jinja2.Template("""
                Customer: {{ customer }}<br>

                ==================================
                {% for row in ig_dict %}
                {% if loop.index != 1 %}
                -----------------------------------------------<br>
                {% endif %}
                ({{ row[0] }})<br>
                <br>
                {% if ig_dict[row]['sqf_rate'] == 0 %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} = ₹ {{ ig_dict[row]['qty'] * row[1]}}<br>
                {% else %}
                {% if frappe.db.get_value("Item Group", row[0], "sqf_calculation") %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} * {{ "%.2f"|format(frappe.db.get_value("Item Group", row[0], "sqf_calculation")) }} = ₹ {{ ig_dict[row]['qty'] * row[1] * frappe.db.get_value("Item Group", row[0], "sqf_calculation")}}<br>
                {% else %}
                {{ ig_dict[row]['qty'] }} * ₹ {{ "%.2f"|format(row[1]) }} = ₹ {{ ig_dict[row]['qty'] * row[1]}}<br>
                {% endif %}
                {% endif %}
                {% endfor %}

                ==================================
                {% if not tax_paid %}
                Taxes & Charges: ₹ {{ "%.2f"|format(total_taxes_and_charges) }}<br>
                ==================================<br>
                {% endif %}

                Total Qty: {{ get_formatted(total_qty, self, 'total_qty') }}<br>
                Bill: {{ get_formatted(discounted_rounded_total, self, 'discounted_rounded_total')}}<br>
                Other: {{ get_formatted(real_difference_amount, self, 'real_difference_amount') }}<br>

                ==================================
                Payment Terms: {{ payment_terms_template }}
                """)

        context = {
            "ig_dict": ig_dict,
            "doc": self,
            "frappe": frappe,
            "get_formatted": get_formatted,
            "customer": customer,
            "total_qty": total_qty,
            "real_difference_amount":self.real_difference_amount,
            "discounted_rounded_total":self.discounted_rounded_total,
            "_hasattr": hasattr,
            "tax_paid":self.tax_paid,
            "total_taxes_and_charges":self.total_taxes_and_charges,
            "payment_terms_template":self.payment_terms_template if self.payment_terms_template else "" ,
        }

        output = template.render(context)

        self.remarks = output

def validate_dn_tax(self):
    if self.items[0].delivery_note:
        diff = round(self.total_taxes_and_charges) - round(frappe.db.get_value("Delivery Note",self.items[0].delivery_note,"total_taxes_and_charges"))
        if diff > 1 or diff < -1:
            frappe.throw("Total Tax Amount doesn't match with tax amount of Delivery Note.")

def validate_payment_terms_template(self):
    if self._action == "submit" and self.is_opening == "No" and self.authority == "Unauthorized" and not self.payment_terms_template:
        frappe.throw("Please Enter Payment Terms")

def update_discounted_net_total(self):
    self.discounted_total = sum(x.discounted_amount for x in self.items)
    self.discounted_net_total = sum(x.discounted_net_amount for x in self.items)
    testing_only_tax = 0
    
    for tax in self.taxes:
        if tax.testing_only:
            testing_only_tax += tax.tax_amount
    
    self.discounted_grand_total = self.discounted_net_total + self.total_taxes_and_charges - testing_only_tax
    self.discounted_rounded_total = round(self.discounted_grand_total)
    self.real_difference_amount = flt(self.rounded_total) - flt(self.discounted_rounded_total)

def update_linked_invoice(self):
    self.flags.ignore_validate_update_after_submit = True
    if self.si_ref:
        si = frappe.get_doc("Sales Invoice",self.si_ref)
        si.db_set('sales_partner',self.sales_partner)
        si.db_set('primary_customer',self.primary_customer)
        if self.sales_team:
            for row in self.sales_team:
                si.append('sales_team',{
                    'sales_person': row.sales_person,
                    'contact_no': row.contact_no,
                    'allocated_percentage': row.allocated_percentage,
                    'allocated_amount': row.allocated_amount,
                    'commission_rate': row.commission_rate,
                    'incentives': row.incentives,
                    'company': row.company,
                    'regional_sales_manager': row.regional_sales_manager,
                    'sales_manager': row.sales_manager
                })

# Cancel Invoice on Cancel
def cancel_main_sales_invoice(self):
    # if self.authority == "Authorized":
    # 	if self.si_ref:
    # 		si = frappe.get_doc("Sales Invoice", {'si_ref':self.name})
    # 	else:
    # 		si = None
        
    # 	if si:
    # 		if si.docstatus == 1:
    # 			si.flags.ignore_permissions = True
    # 			try:
    # 				si.cancel()
    # 				for i in self.items:
    # 					change_delivery_authority(i.delivery_docname)
    # 			except Exception as e:
    # 				frappe.db.rollback()
    # 				frappe.throw(_(str(e)))
    # 	else:
    # 		for i in self.items:
    # 			change_delivery_authority(i.delivery_docname)
                
    # 	dn_ref_list = frappe.db.get_list('Delivery Note',
    # 		filters={
    # 			'si_ref':self.name
    # 		},
    # 		fields=['name'])
    # 	if dn_ref_list:
    # 		for dn in dn_ref_list:
    # 			dn_doc = frappe.get_doc("Delivery Note",dn)
    # 			dn_doc.db_set("si_ref",None)

    # 			if dn_doc.docstatus == 1:
    # 				dn_doc.flags.ignore_permissions = True
    # 				try:
    # 					dn_doc.cancel()
    # 				except Exception as e:
    # 					frappe.db.rollback()
    # 					frappe.throw(_(str(e)))
        

    if self.authority == "Unauthorized":
        if self.si_ref:
            frappe.db.set_value('Sales Invoice',self.si_ref,'si_ref',None)
            self.flags.ignore_permissions = True
            # self.db_set('si_ref',None)

def delete_sales_invoice(self): 
    if self.docstatus == 0 and self.si_ref:
        self.db_set('si_ref', '')
        # for item in self.items:
        # 	if item.delivery_docname:
        # 		item.db_set('delivery_docname',None,update_modified=False)

    if self.si_ref:
        ref_name = self.si_ref
        frappe.db.set_value("Sales Invoice", self.name, 'si_ref', '')    
        frappe.db.set_value("Sales Invoice", ref_name, 'si_ref', '')
        if self.authority == "Authorized":
            frappe.delete_doc("Sales Invoice", ref_name, force = 1, ignore_permissions=True)  


def validate_tax_template(self):
    if self.taxes_and_charges and self.taxes:
        if self.doctype in ["Sales Invoice","Delivery Note","Sales order"]:
            tax_template_doctype = "Sales Taxes and Charges Template"
        else:
            tax_template_doctype = "Purchase Taxes and Charges Template"
        tax_doc = frappe.get_doc(tax_template_doctype,self.taxes_and_charges)
        if self.tax_category != tax_doc.tax_category:
            frappe.throw("Tax Category is different from tax template")
        for row in self.taxes:
            for d in tax_doc.taxes:
                if row.idx == d.idx:
                    if row.charge_type != d.charge_type:
                        frappe.throw("Row {} : Type is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.account_head != d.account_head:
                        frappe.throw("Row {} : Account head is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.included_in_print_rate != d.included_in_print_rate:
                        frappe.throw("Row {} : Tax included in Basic Rate is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.tax_exclusive != d.tax_exclusive:
                        frappe.throw("Row {} : Tax Exclusive discount is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))
                    if row.testing_only != d.testing_only:
                        frappe.throw("Row {} : Testing Only is different from tax template <b>{}</b>".format(d.idx,self.taxes_and_charges))

def calculate_gst_taxable_value(self):
    account_list = []
    gst_setting = frappe.get_single("GST Settings")
    for row in gst_setting.gst_accounts:
        if row.company == self.company:
            account_list.append(row.cgst_account)
            account_list.append(row.sgst_account)
            account_list.append(row.igst_account)
            account_list.append(row.cess_account)
            account_list.append(row.tcs_account)
    for d in self.taxes:
        if d.account_head in account_list:
            self.gst_taxable_value = flt(d.base_total) - flt(d.base_tax_amount)
            break


def tcs_deduction(self):
    pass

def validate_taxes_and_charges(self):
    for row in self.taxes:
        if "gst" in row.account_head.lower() and row.included_in_print_rate != self.tax_paid:
            frappe.throw("Please Correct Sales Taxes and Charges Templete first.")

def calculate_area(self):
    total_area = 0.0
    for row in self.items:
        sqf_calculation = frappe.db.get_value("Item Group", row.item_group, "sqf_calculation")
        row.area = row.qty * sqf_calculation
        total_area += row.area
    self.total_area = total_area