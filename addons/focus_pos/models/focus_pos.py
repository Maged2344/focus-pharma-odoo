from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class ProductProduct(models.Model):
    _inherit = "product.product"

    focus_arabic_name = fields.Char(related="product_tmpl_id.focus_arabic_name")
    focus_abc_class = fields.Selection(related="product_tmpl_id.focus_abc_class")

    def _load_pos_data_fields(self, config_id):
        fields_list = super()._load_pos_data_fields(config_id)
        return fields_list + ["focus_arabic_name", "focus_abc_class", "tracking"]


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _load_pos_data_fields(self, config_id):
        fields_list = super()._load_pos_data_fields(config_id)
        return fields_list + [
            "focus_national_id",
            "focus_insurance_card",
            "focus_loyalty_points",
            "focus_wallet_balance",
        ]


class FocusInsuranceClaim(models.Model):
    _inherit = "focus.insurance.claim"

    pos_order_id = fields.Many2one("pos.order", string="POS Order", tracking=True)


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    focus_payment_channel = fields.Selection(
        [
            ("standard", "Standard"),
            ("cash", "Cash"),
            ("visa", "Visa/Bank POS"),
            ("instapay", "InstaPay"),
            ("insurance", "Insurance"),
        ],
        default="standard",
        required=True,
    )
    focus_requires_reference = fields.Boolean()
    focus_branch_id = fields.Many2one("focus.branch")


class PosPayment(models.Model):
    _inherit = "pos.payment"

    focus_payment_channel = fields.Selection(related="payment_method_id.focus_payment_channel", store=True)
    focus_reference = fields.Char(string="Focus Payment Reference")

    @api.constrains("payment_method_id", "payment_ref_no", "focus_reference")
    def _check_focus_payment_reference(self):
        for payment in self:
            if payment.payment_method_id.focus_requires_reference and not (payment.payment_ref_no or payment.focus_reference):
                raise ValidationError("Payment reference is required for this Focus POS payment method.")


class PosOrder(models.Model):
    _inherit = "pos.order"

    focus_insurance_member_id = fields.Many2one("focus.insurance.member", string="Insurance Member", tracking=True)
    focus_patient_amount = fields.Monetary(currency_field="currency_id", compute="_compute_focus_insurance_split", store=True)
    focus_insurer_amount = fields.Monetary(currency_field="currency_id", compute="_compute_focus_insurance_split", store=True)
    focus_insurance_claim_id = fields.Many2one("focus.insurance.claim", readonly=True, copy=False)
    focus_instapay_reference = fields.Char(copy=False)
    focus_bank_pos_reference = fields.Char(copy=False)
    focus_legal_invoice_requested = fields.Boolean()
    focus_override_ids = fields.One2many("focus.pos.override", "pos_order_id")
    focus_frontend_override_type = fields.Char(copy=False)
    focus_frontend_override_reason = fields.Text(copy=False)

    @api.depends("amount_total", "focus_insurance_member_id.scheme_id.copay_percent")
    def _compute_focus_insurance_split(self):
        for order in self:
            if not order.focus_insurance_member_id:
                order.focus_patient_amount = order.amount_total
                order.focus_insurer_amount = 0.0
                continue
            copay = order.focus_insurance_member_id.scheme_id.copay_percent / 100.0
            order.focus_patient_amount = order.amount_total * copay
            order.focus_insurer_amount = order.amount_total - order.focus_patient_amount

    def action_focus_create_insurance_claim(self):
        Claim = self.env["focus.insurance.claim"]
        for order in self:
            if not order.focus_insurance_member_id:
                raise UserError("Insurance member is required to create a claim.")
            if order.focus_insurance_claim_id:
                continue
            order.focus_insurance_claim_id = Claim.create({
                "member_id": order.focus_insurance_member_id.id,
                "pos_order_id": order.id,
                "invoice_id": order.account_move.id if order.account_move else False,
                "service_date": fields.Date.context_today(order),
                "amount_total": order.amount_total,
                "sale_order_id": False,
            })
            order.focus_insurance_claim_id.action_submit()

    def _order_fields(self, ui_order):
        vals = super()._order_fields(ui_order)
        focus_data = ui_order.get("focus_data") or {}
        if focus_data.get("insurance_member_id"):
            vals["focus_insurance_member_id"] = focus_data["insurance_member_id"]
        if focus_data.get("instapay_reference"):
            vals["focus_instapay_reference"] = focus_data["instapay_reference"]
        if focus_data.get("bank_pos_reference"):
            vals["focus_bank_pos_reference"] = focus_data["bank_pos_reference"]
        if focus_data.get("override_reason"):
            vals["focus_frontend_override_type"] = focus_data.get("override_type")
            vals["focus_frontend_override_reason"] = focus_data["override_reason"]
        return vals

    def action_pos_order_paid(self):
        for order in self:
            order._focus_validate_split_payments()
            order._focus_create_frontend_override()
        result = super().action_pos_order_paid()
        for order in self.filtered("focus_insurance_member_id"):
            order.action_focus_create_insurance_claim()
        return result

    def _focus_validate_split_payments(self):
        for order in self:
            insurance_payments = order.payment_ids.filtered(
                lambda payment: payment.focus_payment_channel == "insurance" and not payment.is_change
            )
            if insurance_payments and not order.focus_insurance_member_id:
                raise ValidationError("Insurance payment requires an insurance member on the POS order.")
            if order.focus_insurance_member_id:
                uncovered_lines = order.lines.filtered(lambda line: line.product_id and not order.focus_insurance_member_id.scheme_id.is_product_covered(line.product_id))
                if uncovered_lines:
                    names = ", ".join(uncovered_lines.mapped("product_id.display_name")[:5])
                    raise ValidationError("Insurance excluded products cannot be billed to insurance: %s" % names)
                insurance_amount = sum(insurance_payments.mapped("amount"))
                if order.currency_id.compare_amounts(insurance_amount, order.focus_insurer_amount) != 0:
                    raise ValidationError(
                        "Insurance payment amount must equal insurer share %.2f." % order.focus_insurer_amount
                    )
            for payment in order.payment_ids.filtered(lambda payment: payment.focus_payment_channel in ["visa", "instapay"]):
                reference = payment.payment_ref_no or payment.focus_reference
                order_reference = order.focus_bank_pos_reference if payment.focus_payment_channel == "visa" else order.focus_instapay_reference
                if not (reference or order_reference):
                    raise ValidationError("%s payment requires a transaction reference." % payment.payment_method_id.display_name)

    def _focus_create_frontend_override(self):
        Override = self.env["focus.pos.override"]
        for order in self.filtered("focus_frontend_override_reason"):
            exists = Override.search([
                ("pos_order_id", "=", order.id),
                ("reason", "=", order.focus_frontend_override_reason),
            ], limit=1)
            if exists:
                continue
            Override.create({
                "pos_order_id": order.id,
                "override_type": order.focus_frontend_override_type or "price",
                "requested_by_id": order.user_id.id or self.env.user.id,
                "reason": order.focus_frontend_override_reason,
            })


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    focus_insurance_covered = fields.Boolean(compute="_compute_focus_insurance_coverage", store=True)
    focus_coverage_warning = fields.Char(compute="_compute_focus_insurance_coverage", store=True)

    @api.depends("product_id", "order_id.focus_insurance_member_id")
    def _compute_focus_insurance_coverage(self):
        for line in self:
            member = line.order_id.focus_insurance_member_id
            if not member or not line.product_id:
                line.focus_insurance_covered = False
                line.focus_coverage_warning = False
                continue
            covered = member.scheme_id.is_product_covered(line.product_id)
            line.focus_insurance_covered = covered
            line.focus_coverage_warning = False if covered else "Product is excluded from the selected insurance scheme."


class FocusPosOverride(models.Model):
    _name = "focus.pos.override"
    _description = "Focus POS Supervisor Override"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    pos_order_id = fields.Many2one("pos.order", required=True, tracking=True)
    override_type = fields.Selection(
        [("discount", "Discount"), ("void", "Void"), ("return", "Return"), ("insurance", "Insurance"), ("price", "Price")],
        required=True,
        tracking=True,
    )
    requested_by_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True, tracking=True)
    approved_by_id = fields.Many2one("res.users", tracking=True)
    reason = fields.Text(required=True, tracking=True)
    state = fields.Selection([("draft", "Draft"), ("approved", "Approved"), ("rejected", "Rejected")], default="draft", tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.pos.override") or "New"
        return super().create(vals_list)

    def action_approve(self):
        self.write({"state": "approved", "approved_by_id": self.env.user.id})

    def action_reject(self):
        self.write({"state": "rejected", "approved_by_id": self.env.user.id})


class FocusPosShiftReport(models.Model):
    _name = "focus.pos.shift.report"
    _description = "Focus POS Shift Report"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, cashier_id"

    name = fields.Char(required=True, default="New", tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    cashier_id = fields.Many2one("res.users", required=True, tracking=True)
    session_id = fields.Many2one("pos.session", tracking=True)
    order_count = fields.Integer(compute="_compute_totals", store=True)
    invoice_count = fields.Integer(compute="_compute_totals", store=True)
    return_count = fields.Integer(compute="_compute_totals", store=True)
    void_count = fields.Integer(compute="_compute_totals", store=True)
    discount_total = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    sales_total = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    insurance_total = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    gross_profit_total = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("confirmed", "Confirmed")], default="draft", tracking=True)

    @api.depends("date", "cashier_id", "session_id")
    def _compute_totals(self):
        PosOrder = self.env["pos.order"]
        for report in self:
            domain = [("user_id", "=", report.cashier_id.id)]
            if report.session_id:
                domain.append(("session_id", "=", report.session_id.id))
            else:
                start_dt = fields.Datetime.to_datetime(report.date)
                end_dt = start_dt.replace(hour=23, minute=59, second=59)
                domain += [("date_order", ">=", start_dt), ("date_order", "<=", end_dt)]
            orders = PosOrder.search(domain)
            report.order_count = len(orders)
            report.invoice_count = len(orders.filtered("account_move"))
            report.return_count = len(orders.filtered(lambda order: order.amount_total < 0))
            report.void_count = len(orders.filtered(lambda order: order.state == "cancel"))
            report.sales_total = sum(orders.mapped("amount_total"))
            report.insurance_total = sum(orders.mapped("focus_insurer_amount"))
            report.discount_total = sum(line.price_unit * line.qty * (line.discount / 100.0) for order in orders for line in order.lines)
            report.gross_profit_total = sum(
                (line.price_subtotal_incl - (line.product_id.standard_price * line.qty))
                for order in orders
                for line in order.lines
            )

    def action_confirm(self):
        self.write({"state": "confirmed"})


class FocusPosStockLookup(models.TransientModel):
    _name = "focus.pos.stock.lookup"
    _description = "Focus POS Stock Lookup"

    product_id = fields.Many2one("product.product", required=True)
    location_id = fields.Many2one("stock.location", domain=[("usage", "=", "internal")])

    def action_open_stock(self):
        self.ensure_one()
        domain = [("product_id", "=", self.product_id.id), ("quantity", ">", 0)]
        if self.location_id:
            domain.append(("location_id", "child_of", self.location_id.id))
        return {
            "type": "ir.actions.act_window",
            "name": "POS Stock Visibility",
            "res_model": "stock.quant",
            "view_mode": "list,form",
            "domain": domain,
        }