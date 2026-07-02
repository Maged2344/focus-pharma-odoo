from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FocusInsuranceCompany(models.Model):
    _name = "focus.insurance.company"
    _description = "Focus Insurance Company"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    partner_id = fields.Many2one("res.partner", required=True, domain=[("is_company", "=", True)], tracking=True)
    statement_day = fields.Integer(default=1, tracking=True)
    payment_term_id = fields.Many2one("account.payment.term", tracking=True)
    contact_user_id = fields.Many2one("res.users", tracking=True)
    notes = fields.Text()

    _sql_constraints = [
        ("focus_insurance_company_code_unique", "unique(code)", "Insurance company code must be unique."),
    ]

    @api.constrains("statement_day")
    def _check_statement_day(self):
        for company in self:
            if company.statement_day < 1 or company.statement_day > 31:
                raise ValidationError("Statement day must be between 1 and 31.")


class FocusInsuranceScheme(models.Model):
    _name = "focus.insurance.scheme"
    _description = "Focus Insurance Scheme"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "company_id, name"

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("focus.insurance.company", required=True, tracking=True)
    copay_percent = fields.Float(default=0.0, tracking=True)
    annual_limit = fields.Monetary(currency_field="currency_id", tracking=True)
    approval_required_amount = fields.Monetary(currency_field="currency_id", tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    excluded_product_ids = fields.Many2many("product.template", string="Excluded Products")
    excluded_category_ids = fields.Many2many("product.category", string="Excluded Categories")
    notes = fields.Text()

    _sql_constraints = [
        (
            "focus_insurance_scheme_code_company_unique",
            "unique(code, company_id)",
            "Scheme code must be unique per insurance company.",
        ),
    ]

    @api.constrains("copay_percent", "annual_limit", "approval_required_amount")
    def _check_scheme_values(self):
        for scheme in self:
            if scheme.copay_percent < 0 or scheme.copay_percent > 100:
                raise ValidationError("Copay percent must be between 0 and 100.")
            if scheme.annual_limit < 0 or scheme.approval_required_amount < 0:
                raise ValidationError("Insurance amounts cannot be negative.")

    def is_product_covered(self, product):
        self.ensure_one()
        template = product.product_tmpl_id if product._name == "product.product" else product
        return template not in self.excluded_product_ids and template.categ_id not in self.excluded_category_ids


class FocusInsuranceMember(models.Model):
    _name = "focus.insurance.member"
    _description = "Focus Insurance Member"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "partner_id"

    partner_id = fields.Many2one("res.partner", required=True, tracking=True)
    scheme_id = fields.Many2one("focus.insurance.scheme", required=True, tracking=True)
    company_id = fields.Many2one(related="scheme_id.company_id", store=True, readonly=True)
    card_number = fields.Char(required=True, tracking=True)
    national_id = fields.Char(tracking=True)
    mobile = fields.Char(related="partner_id.mobile", readonly=False)
    policy_number = fields.Char(tracking=True)
    date_start = fields.Date(required=True, tracking=True)
    date_end = fields.Date(required=True, tracking=True)
    coverage_limit = fields.Monetary(currency_field="currency_id", tracking=True)
    claim_ids = fields.One2many("focus.insurance.claim", "member_id")
    used_amount = fields.Monetary(currency_field="currency_id", compute="_compute_used_amount", store=True)
    remaining_amount = fields.Monetary(currency_field="currency_id", compute="_compute_used_amount", store=True)
    currency_id = fields.Many2one(related="scheme_id.currency_id", store=True, readonly=True)
    state = fields.Selection(
        [("active", "Active"), ("suspended", "Suspended"), ("expired", "Expired")],
        default="active",
        tracking=True,
    )
    notes = fields.Text()

    _sql_constraints = [
        ("focus_insurance_member_card_unique", "unique(card_number)", "Insurance card number must be unique."),
    ]

    @api.depends("coverage_limit", "claim_ids.state", "claim_ids.insurer_amount")
    def _compute_used_amount(self):
        for member in self:
            claims = member.claim_ids.filtered(lambda claim: claim.state in ["approved", "paid"])
            member.used_amount = sum(claim.insurer_amount for claim in claims)
            member.remaining_amount = member.coverage_limit - member.used_amount if member.coverage_limit else 0.0

    @api.constrains("date_start", "date_end", "coverage_limit")
    def _check_member_values(self):
        for member in self:
            if member.date_end < member.date_start:
                raise ValidationError("Insurance end date cannot be before start date.")
            if member.coverage_limit < 0:
                raise ValidationError("Coverage limit cannot be negative.")

    @api.model
    def lookup(self, value):
        return self.search(
            ["|", "|", ("card_number", "=", value), ("national_id", "=", value), ("mobile", "=", value)],
            limit=1,
        )


class FocusInsuranceClaim(models.Model):
    _name = "focus.insurance.claim"
    _description = "Focus Insurance Claim"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "service_date desc, name desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    member_id = fields.Many2one("focus.insurance.member", required=True, tracking=True)
    partner_id = fields.Many2one(related="member_id.partner_id", store=True, readonly=True)
    scheme_id = fields.Many2one(related="member_id.scheme_id", store=True, readonly=True)
    company_id = fields.Many2one(related="member_id.company_id", store=True, readonly=True)
    sale_order_id = fields.Many2one("sale.order", tracking=True)
    invoice_id = fields.Many2one("account.move", tracking=True)
    service_date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    amount_total = fields.Monetary(currency_field="currency_id", required=True, tracking=True)
    patient_amount = fields.Monetary(currency_field="currency_id", compute="_compute_split", store=True)
    insurer_amount = fields.Monetary(currency_field="currency_id", compute="_compute_split", store=True)
    currency_id = fields.Many2one(related="member_id.currency_id", store=True, readonly=True)
    rejection_reason = fields.Text(tracking=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
            ("paid", "Paid"),
        ],
        default="draft",
        tracking=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.insurance.claim") or "New"
        return super().create(vals_list)

    @api.depends("amount_total", "scheme_id.copay_percent")
    def _compute_split(self):
        for claim in self:
            patient_amount = claim.amount_total * (claim.scheme_id.copay_percent / 100.0)
            claim.patient_amount = patient_amount
            claim.insurer_amount = claim.amount_total - patient_amount

    @api.constrains("amount_total")
    def _check_amount_total(self):
        for claim in self:
            if claim.amount_total < 0:
                raise ValidationError("Claim amount cannot be negative.")

    def action_submit(self):
        self.write({"state": "submitted"})

    def action_approve(self):
        self.write({"state": "approved", "rejection_reason": False})

    def action_reject(self):
        for claim in self:
            if not claim.rejection_reason:
                raise ValidationError("Rejection reason is required.")
        self.write({"state": "rejected"})

    def action_mark_paid(self):
        self.write({"state": "paid"})


class FocusInsuranceStatement(models.Model):
    _name = "focus.insurance.statement"
    _description = "Focus Insurance Statement"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_from desc, name desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    company_id = fields.Many2one("focus.insurance.company", required=True, tracking=True)
    scheme_id = fields.Many2one("focus.insurance.scheme", required=True, tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    line_ids = fields.One2many("focus.insurance.statement.line", "statement_id")
    claim_count = fields.Integer(compute="_compute_totals", store=True)
    amount_total = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    patient_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    insurer_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    collected_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    balance_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    collection_ids = fields.One2many("focus.insurance.collection", "statement_id")
    currency_id = fields.Many2one(related="scheme_id.currency_id", store=True, readonly=True)
    state = fields.Selection(
        [("draft", "Draft"), ("generated", "Generated"), ("submitted", "Submitted"), ("partial", "Partially Collected"), ("paid", "Paid"), ("cancel", "Cancelled")],
        default="draft",
        tracking=True,
    )
    notes = fields.Text()

    _sql_constraints = [
        (
            "focus_statement_scheme_period_unique",
            "unique(scheme_id, date_from, date_to)",
            "Only one statement is allowed for the same scheme and period.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.insurance.statement") or "New"
        return super().create(vals_list)

    @api.depends("line_ids.amount_total", "line_ids.patient_amount", "line_ids.insurer_amount", "collection_ids.amount", "collection_ids.state")
    def _compute_totals(self):
        for statement in self:
            confirmed_collections = statement.collection_ids.filtered(lambda collection: collection.state == "confirmed")
            statement.claim_count = len(statement.line_ids)
            statement.amount_total = sum(statement.line_ids.mapped("amount_total"))
            statement.patient_amount = sum(statement.line_ids.mapped("patient_amount"))
            statement.insurer_amount = sum(statement.line_ids.mapped("insurer_amount"))
            statement.collected_amount = sum(confirmed_collections.mapped("amount"))
            statement.balance_amount = statement.insurer_amount - statement.collected_amount

    @api.constrains("date_from", "date_to", "scheme_id", "company_id")
    def _check_statement_values(self):
        for statement in self:
            if statement.date_to < statement.date_from:
                raise ValidationError("Statement end date cannot be before start date.")
            if statement.scheme_id.company_id != statement.company_id:
                raise ValidationError("Statement company must match the selected scheme company.")

    def action_generate_lines(self):
        Claim = self.env["focus.insurance.claim"]
        for statement in self:
            statement.line_ids.unlink()
            claims = Claim.search([
                ("scheme_id", "=", statement.scheme_id.id),
                ("service_date", ">=", statement.date_from),
                ("service_date", "<=", statement.date_to),
                ("state", "in", ["submitted", "approved"]),
            ])
            statement.line_ids = [(0, 0, {"claim_id": claim.id}) for claim in claims]
            statement.state = "generated"

    def action_submit(self):
        self.write({"state": "submitted"})

    def action_reconcile(self):
        for statement in self:
            if statement.currency_id.compare_amounts(statement.balance_amount, 0.0) == 0:
                statement.line_ids.mapped("claim_id").filtered(lambda claim: claim.state == "approved").action_mark_paid()
                statement.state = "paid"
            elif statement.collected_amount:
                statement.state = "partial"

    def action_cancel(self):
        self.write({"state": "cancel"})


class FocusInsuranceStatementLine(models.Model):
    _name = "focus.insurance.statement.line"
    _description = "Focus Insurance Statement Line"
    _order = "service_date, claim_id"

    statement_id = fields.Many2one("focus.insurance.statement", required=True, ondelete="cascade")
    claim_id = fields.Many2one("focus.insurance.claim", required=True)
    service_date = fields.Date(related="claim_id.service_date", store=True, readonly=True)
    member_id = fields.Many2one(related="claim_id.member_id", store=True, readonly=True)
    partner_id = fields.Many2one(related="claim_id.partner_id", store=True, readonly=True)
    amount_total = fields.Monetary(related="claim_id.amount_total", store=True, readonly=True)
    patient_amount = fields.Monetary(related="claim_id.patient_amount", store=True, readonly=True)
    insurer_amount = fields.Monetary(related="claim_id.insurer_amount", store=True, readonly=True)
    claim_state = fields.Selection(related="claim_id.state", store=True, readonly=True)
    currency_id = fields.Many2one(related="statement_id.currency_id")


class FocusInsuranceCollection(models.Model):
    _name = "focus.insurance.collection"
    _description = "Focus Insurance Collection"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "payment_date desc, name desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    statement_id = fields.Many2one("focus.insurance.statement", required=True, tracking=True)
    company_id = fields.Many2one(related="statement_id.company_id", store=True, readonly=True)
    scheme_id = fields.Many2one(related="statement_id.scheme_id", store=True, readonly=True)
    payment_date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    amount = fields.Monetary(currency_field="currency_id", required=True, tracking=True)
    currency_id = fields.Many2one(related="statement_id.currency_id", store=True, readonly=True)
    payment_reference = fields.Char(required=True, tracking=True)
    journal_id = fields.Many2one("account.journal", domain=[("type", "in", ["bank", "cash"])], tracking=True)
    notes = fields.Text()
    state = fields.Selection([("draft", "Draft"), ("confirmed", "Confirmed"), ("cancel", "Cancelled")], default="draft", tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.insurance.collection") or "New"
        return super().create(vals_list)

    @api.constrains("amount")
    def _check_amount(self):
        for collection in self:
            if collection.amount <= 0:
                raise ValidationError("Collection amount must be greater than zero.")

    def action_confirm(self):
        self.write({"state": "confirmed"})
        self.mapped("statement_id").action_reconcile()

    def action_cancel(self):
        self.write({"state": "cancel"})
        self.mapped("statement_id").action_reconcile()


class FocusInsuranceDisputeBatch(models.Model):
    _name = "focus.insurance.dispute.batch"
    _description = "Focus Insurance Dispute Batch"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_from desc, name desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    company_id = fields.Many2one("focus.insurance.company", required=True, tracking=True)
    scheme_id = fields.Many2one("focus.insurance.scheme", tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    line_ids = fields.One2many("focus.insurance.dispute.line", "batch_id")
    export_payload = fields.Text(readonly=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("exported", "Exported"), ("closed", "Closed")], default="draft", tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.insurance.dispute") or "New"
        return super().create(vals_list)

    @api.constrains("date_from", "date_to", "scheme_id", "company_id")
    def _check_dispute_values(self):
        for batch in self:
            if batch.date_to < batch.date_from:
                raise ValidationError("Dispute end date cannot be before start date.")
            if batch.scheme_id and batch.scheme_id.company_id != batch.company_id:
                raise ValidationError("Dispute company must match the selected scheme company.")

    def action_generate(self):
        Claim = self.env["focus.insurance.claim"]
        for batch in self:
            batch.line_ids.unlink()
            domain = [
                ("company_id", "=", batch.company_id.id),
                ("service_date", ">=", batch.date_from),
                ("service_date", "<=", batch.date_to),
                ("state", "=", "rejected"),
            ]
            if batch.scheme_id:
                domain.append(("scheme_id", "=", batch.scheme_id.id))
            claims = Claim.search(domain)
            batch.line_ids = [(0, 0, {"claim_id": claim.id, "dispute_reason": claim.rejection_reason}) for claim in claims]
            batch.state = "generated"

    def action_prepare_export(self):
        for batch in self:
            rows = ["Claim,Service Date,Member,Patient,Scheme,Insurer Amount,Rejection Reason,Dispute Reason"]
            for line in batch.line_ids:
                rows.append(
                    '"%s","%s","%s","%s","%s",%.2f,"%s","%s"' % (
                        line.claim_id.name,
                        line.claim_id.service_date,
                        line.member_id.card_number or "",
                        line.partner_id.display_name or "",
                        line.scheme_id.display_name or "",
                        line.insurer_amount,
                        (line.rejection_reason or "").replace('"', "'"),
                        (line.dispute_reason or "").replace('"', "'"),
                    )
                )
            batch.write({"export_payload": "\n".join(rows), "state": "exported"})

    def action_close(self):
        self.write({"state": "closed"})


class FocusInsuranceDisputeLine(models.Model):
    _name = "focus.insurance.dispute.line"
    _description = "Focus Insurance Dispute Line"
    _order = "service_date, claim_id"

    batch_id = fields.Many2one("focus.insurance.dispute.batch", required=True, ondelete="cascade")
    claim_id = fields.Many2one("focus.insurance.claim", required=True)
    service_date = fields.Date(related="claim_id.service_date", store=True, readonly=True)
    member_id = fields.Many2one(related="claim_id.member_id", store=True, readonly=True)
    partner_id = fields.Many2one(related="claim_id.partner_id", store=True, readonly=True)
    scheme_id = fields.Many2one(related="claim_id.scheme_id", store=True, readonly=True)
    insurer_amount = fields.Monetary(related="claim_id.insurer_amount", store=True, readonly=True)
    rejection_reason = fields.Text(related="claim_id.rejection_reason", readonly=True)
    dispute_reason = fields.Text(required=True)
    currency_id = fields.Many2one(related="claim_id.currency_id")