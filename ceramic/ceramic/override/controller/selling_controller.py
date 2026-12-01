import frappe
from frappe import _
from frappe.utils import flt


def validate_sales_team(self, sales_team):
	"""
	NewV16: copy of erpnext.controllers.selling_controller.SellingController.validate_sales_team
	without the "Sales Person {0} is a group." check.

	Millennium uses group Sales Persons (managers with reportees) directly in Customer sales teams.
	ERPNext v16 blocks that on item selection and on save.
	The duplicate check is per Sales Person + company, since the same Sales Person is used
	for different companies in one Customer sales team. All other checks are kept as is.
	When ERPNext is updated, compare this with the core method and copy over any changes.
	"""
	# Rows without a Sales Person are left to the mandatory check, which runs after validate.
	sales_team = [row for row in sales_team if row.sales_person]
	sales_persons = [d.sales_person for d in sales_team]

	if not sales_persons:
		return

	sales_person_status = frappe.db.get_all(
		"Sales Person",
		filters={"name": ["in", sales_persons]},
		fields=["name", "enabled", "is_group", "commission_rate"],
	)

	inherited = set()
	if any(not row.enabled for row in sales_person_status):
		# rows carried over from a source document are historical references,
		# but a sales person newly assigned here is still a new assignment
		inherited = self.get_inherited_sales_persons()

	for row in sales_person_status:
		# Group check removed on purpose, see docstring.
		if not row.enabled and row.name not in inherited:
			frappe.throw(_("Sales Person <b>{0}</b> is disabled.").format(row.name))

	# Millennium: the same Sales Person may appear once per company,
	# so duplicates are checked on Sales Person + company, not Sales Person alone.
	# Rows with no company at all are copied from the Customer by
	# erpnext.accounts.party._get_party_details, which drops the company fields.
	# They cannot be told apart, so they are not checked for duplicates.
	seen = set()
	for row in sales_team:
		key = (
			row.sales_person,
			(row.get("company") or "").strip(),
			(row.get("company_") or "").strip(),
		)
		if key[1] or key[2]:
			if key in seen:
				frappe.throw(
					_("Row #{0}: Sales Person {1} is repeated in the sales team for the same company.").format(
						row.idx, frappe.bold(row.sales_person)
					)
				)
			seen.add(key)
		if not 0 <= flt(row.allocated_percentage) <= 100:
			frappe.throw(_("Row #{0}: Contribution (%) must be between 0 and 100").format(row.idx))

	previous = self.get_doc_before_save()
	previous_rows = {row.name: row for row in previous.get("sales_team")} if previous else {}
	master_rates = {row.name: flt(row.commission_rate) for row in sales_person_status}
	return_rates = {}
	if self.get("is_return") and self.get("return_against"):
		source = frappe.get_doc(self.doctype, self.return_against)
		return_rates = {row.sales_person: row.commission_rate for row in source.sales_team}
	for row in sales_team:
		previous_row = previous_rows.get(row.name)
		if previous_row and previous_row.sales_person == row.sales_person:
			commission_rate = previous_row.commission_rate
		else:
			commission_rate = return_rates.get(row.sales_person, master_rates[row.sales_person])

		if any(not 0 <= flt(rate) <= 100 for rate in (row.commission_rate, commission_rate)):
			frappe.throw(_("Row #{0}: Commission Rate must be between 0 and 100").format(row.idx))
		row.commission_rate = commission_rate


def keep_company_sales_team(self):
	"""
	Millennium: a Customer's Sales Team has one row per company, each at 100%.
	erpnext.accounts.party._get_party_details copies every row into the transaction
	without the company fields, so the total becomes 100% x number of companies and
	calculate_contribution throws "Total allocated percentage for sales team should be 100".

	When all rows have no company (that copy), keep only the Customer's rows for this
	document's company or its alternate company, with the company fields filled in.
	Rows entered with a company are left as they are.
	"""
	sales_team = self.get("sales_team") or []
	if not sales_team or not self.get("company") or not self.get("customer"):
		return
	if any((row.get("company") or row.get("company_")) for row in sales_team):
		return

	companies = {self.company}
	alternate_company = frappe.db.get_value("Company", self.company, "alternate_company")
	if alternate_company:
		companies.add(alternate_company)

	customer_rows = frappe.get_all(
		"Sales Team",
		filters={"parenttype": "Customer", "parent": self.customer},
		fields=[
			"sales_person", "allocated_percentage", "commission_rate",
			"company", "company_", "regional_sales_manager", "sales_manager",
		],
		order_by="idx asc",
	)
	matched = [
		row for row in customer_rows
		if row.sales_person
		and ((row.company or "").strip() in companies or (row.company_ or "").strip() in companies)
	]

	self.set("sales_team", [])
	for row in matched:
		self.append("sales_team", row)


def calculate_contribution(self):
	"""
	NewV16: copy of erpnext.controllers.selling_controller.SellingController.calculate_contribution
	without the "Total allocated percentage for sales team should be 100" check (removed on
	request, the business does not want this error anywhere). keep_company_sales_team runs first.
	"""
	if not self.meta.get_field("sales_team"):
		return

	keep_company_sales_team(self)
	sales_team = self.get("sales_team")
	self.validate_sales_team(sales_team)

	for sales_person in sales_team:
		self.round_floats_in(sales_person)

		sales_person.allocated_amount = flt(
			flt(self.amount_eligible_for_commission) * sales_person.allocated_percentage / 100.0,
			self.precision("allocated_amount", sales_person),
		)

		sales_person.incentives = flt(
			sales_person.allocated_amount * flt(sales_person.commission_rate) / 100.0,
			self.precision("incentives", sales_person),
		)
