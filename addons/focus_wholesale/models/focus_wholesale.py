from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


FOCUS_WHOLESALE_AGING_BUCKETS = [
    ("current", "Current"),
    ("d30", "1-30 Days"),
    ("d60", "31-60 Days"),
    ("d90", "61-90 Days"),
    ("d90_plus", "90+ Days"),
]


class FocusWholesaleTier(models.Model):
    _name = "focus.wholesale.tier"
    _description = "Focus Wholesale Tier"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "minimum_monthly_sales desc, name"

    name = fields.Char(required=True, tracking=True)
    discount_percent = fields.Float(default=0.0, tracking=True)
    cashback_percent = fields.Float(default=0.0, tracking=True)
    minimum_monthly_sales = fields.Monetary(currency_field="currency_id", tracking=True)
    wallet_expiry_days = fields.Integer(default=90, tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    active = fields.Boolean(default=True)

    @api.constrains("discount_percent", "cashback_percent", "minimum_monthly_sales", "wallet_expiry_days")
    def _check_tier_values(self):
        for tier in self:
            if tier.discount_percent < 0 or tier.discount_percent > 100:
                raise ValidationError("Discount percent must be between 0 and 100.")
            if tier.cashback_percent < 0 or tier.cashback_percent > 100:
                raise ValidationError("Cashback percent must be between 0 and 100.")
            if tier.minimum_monthly_sales < 0 or tier.wallet_expiry_days <= 0:
                raise ValidationError("Tier thresholds must be valid positive values.")


class FocusWholesaleCustomer(models.Model):
    _name = "focus.wholesale.customer"
    _description = "Focus Wholesale Customer"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "partner_id"

    partner_id = fields.Many2one("res.partner", required=True, domain=[("is_company", "=", True)], tracking=True)
    commercial_register = fields.Char(required=True, tracking=True)
    tax_id = fields.Char(required=True, tracking=True)
    tier_id = fields.Many2one("focus.wholesale.tier", tracking=True)
    sales_rep_id = fields.Many2one("res.users", tracking=True)
    collector_id = fields.Many2one("res.users", tracking=True)
    credit_limit = fields.Monetary(currency_field="currency_id", tracking=True)
    credit_exposure = fields.Monetary(compute="_compute_credit_exposure", currency_field="currency_id", store=True)
    overdue_amount = fields.Monetary(compute="_compute_credit_exposure", currency_field="currency_id", store=True)
    wallet_balance = fields.Monetary(currency_field="currency_id", tracking=True)
    wallet_expiry_date = fields.Date(tracking=True)
    pricelist_id = fields.Many2one("product.pricelist", tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    active = fields.Boolean(default=True)
    state = fields.Selection(
        [("active", "Active"), ("hold", "Credit Hold"), ("inactive", "Inactive")],
        default="active",
        tracking=True,
    )
    promise_ids = fields.One2many("focus.collection.promise", "customer_id")
    wallet_transaction_ids = fields.One2many("focus.wholesale.wallet.transaction", "customer_id")
    aging_bucket = fields.Selection(
        FOCUS_WHOLESALE_AGING_BUCKETS,
        compute="_compute_credit_exposure",
        store=True,
    )
    notes = fields.Text()

    _sql_constraints = [
        ("focus_wholesale_partner_unique", "unique(partner_id)", "A partner can only have one wholesale customer record."),
        ("focus_wholesale_commercial_register_unique", "unique(commercial_register)", "Commercial register must be unique."),
    ]

    @api.depends("partner_id")
    def _compute_credit_exposure(self):
        Move = self.env["account.move"]
        today = fields.Date.context_today(self)
        for customer in self:
            invoices = Move.search([
                ("partner_id", "=", customer.partner_id.id),
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
                ("payment_state", "in", ["not_paid", "partial"]),
            ])
            customer.credit_exposure = sum(invoices.mapped("amount_residual"))
            customer.overdue_amount = sum(invoice.amount_residual for invoice in invoices if invoice.invoice_date_due and invoice.invoice_date_due < today)
            overdue_days = 0
            overdue_invoices = invoices.filtered(lambda invoice: invoice.invoice_date_due and invoice.invoice_date_due < today)
            if overdue_invoices:
                overdue_days = max((today - invoice.invoice_date_due).days for invoice in overdue_invoices)
            if overdue_days > 90:
                customer.aging_bucket = "d90_plus"
            elif overdue_days > 60:
                customer.aging_bucket = "d90"
            elif overdue_days > 30:
                customer.aging_bucket = "d60"
            elif overdue_days > 0:
                customer.aging_bucket = "d30"
            else:
                customer.aging_bucket = "current"

    @api.constrains("credit_limit", "wallet_balance")
    def _check_customer_amounts(self):
        for customer in self:
            if customer.credit_limit < 0 or customer.wallet_balance < 0:
                raise ValidationError("Credit limit and wallet balance cannot be negative.")

    def action_recompute_wallet_balance(self):
        for customer in self:
            confirmed = customer.wallet_transaction_ids.filtered(lambda tx: tx.state == "confirmed")
            customer.wallet_balance = sum(confirmed.mapped("amount"))


class FocusWholesaleWalletTransaction(models.Model):
    _name = "focus.wholesale.wallet.transaction"
    _description = "Focus Wholesale Wallet Transaction"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(default="New", required=True, tracking=True)
    customer_id = fields.Many2one("focus.wholesale.customer", required=True, tracking=True)
    partner_id = fields.Many2one(related="customer_id.partner_id", store=True, readonly=True)
    sale_order_id = fields.Many2one("sale.order", tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    transaction_type = fields.Selection([("accrual", "Accrual"), ("redemption", "Redemption"), ("adjustment", "Adjustment"), ("expiry", "Expiry")], required=True, tracking=True)
    amount = fields.Monetary(currency_field="currency_id", required=True, tracking=True)
    currency_id = fields.Many2one(related="customer_id.currency_id", store=True, readonly=True)
    expiry_date = fields.Date(tracking=True)
    note = fields.Text()
    state = fields.Selection([("draft", "Draft"), ("confirmed", "Confirmed"), ("cancelled", "Cancelled")], default="draft", tracking=True)

    def action_confirm(self):
        self.write({"state": "confirmed"})
        self.mapped("customer_id").action_recompute_wallet_balance()

    def action_cancel(self):
        self.write({"state": "cancelled"})
        self.mapped("customer_id").action_recompute_wallet_balance()


class FocusWholesaleDunningRun(models.Model):
    _name = "focus.wholesale.dunning.run"
    _description = "Focus Wholesale Dunning Run"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name desc"

    name = fields.Char(default="New", required=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    minimum_overdue_amount = fields.Monetary(default=1.0, currency_field="currency_id", tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    line_ids = fields.One2many("focus.wholesale.dunning.line", "run_id")
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("sent", "Sent"), ("closed", "Closed")], default="draft", tracking=True)

    def action_generate(self):
        Customer = self.env["focus.wholesale.customer"]
        for run in self:
            run.line_ids.unlink()
            customers = Customer.search([("overdue_amount", ">=", run.minimum_overdue_amount), ("state", "!=", "inactive")])
            run.line_ids = [(0, 0, {
                "customer_id": customer.id,
                "overdue_amount": customer.overdue_amount,
                "aging_bucket": customer.aging_bucket,
                "collector_id": customer.collector_id.id,
            }) for customer in customers]
            run.state = "generated"

    def action_mark_sent(self):
        self.line_ids.write({"state": "sent"})
        self.state = "sent"

    def action_close(self):
        self.state = "closed"


class FocusWholesaleDunningLine(models.Model):
    _name = "focus.wholesale.dunning.line"
    _description = "Focus Wholesale Dunning Line"
    _order = "overdue_amount desc"

    run_id = fields.Many2one("focus.wholesale.dunning.run", required=True, ondelete="cascade")
    customer_id = fields.Many2one("focus.wholesale.customer", required=True)
    partner_id = fields.Many2one(related="customer_id.partner_id", store=True, readonly=True)
    collector_id = fields.Many2one("res.users")
    overdue_amount = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one(related="run_id.currency_id")
    aging_bucket = fields.Selection(selection=FOCUS_WHOLESALE_AGING_BUCKETS)
    message = fields.Text(compute="_compute_message", store=True)
    state = fields.Selection([("draft", "Draft"), ("sent", "Sent"), ("promised", "Promised"), ("closed", "Closed")], default="draft")

    @api.depends("partner_id", "overdue_amount", "aging_bucket")
    def _compute_message(self):
        for line in self:
            line.message = "Dear %s, your overdue balance is %.2f (%s). Please contact Focus Pharma collections." % (
                line.partner_id.display_name,
                line.overdue_amount,
                line.aging_bucket or "current",
            )


class FocusWholesaleReservation(models.Model):
    _name = "focus.wholesale.reservation"
    _description = "Focus Wholesale Reservation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "commitment_date, name"

    name = fields.Char(default="New", required=True, tracking=True)
    customer_id = fields.Many2one("focus.wholesale.customer", required=True, tracking=True)
    partner_id = fields.Many2one(related="customer_id.partner_id", store=True, readonly=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    quantity = fields.Float(required=True, default=1.0, tracking=True)
    commitment_date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    sale_order_id = fields.Many2one("sale.order", readonly=True, copy=False)
    available_qty = fields.Float(compute="_compute_available_qty")
    state = fields.Selection([("draft", "Draft"), ("reserved", "Reserved"), ("converted", "Converted"), ("cancelled", "Cancelled")], default="draft", tracking=True)

    @api.depends("product_id", "location_id")
    def _compute_available_qty(self):
        for reservation in self:
            reservation.available_qty = reservation.product_id.with_context(location=reservation.location_id.id).qty_available if reservation.product_id and reservation.location_id else 0.0

    @api.constrains("quantity")
    def _check_quantity(self):
        for reservation in self:
            if reservation.quantity <= 0:
                raise ValidationError("Reservation quantity must be greater than zero.")

    def action_reserve(self):
        for reservation in self:
            if reservation.quantity > reservation.available_qty:
                raise UserError("Reservation quantity exceeds available stock.")
            reservation.state = "reserved"

    def action_create_sale_order(self):
        SaleOrder = self.env["sale.order"]
        for reservation in self:
            if reservation.state != "reserved":
                raise UserError("Reserve stock before creating the sales order.")
            order = SaleOrder.create({
                "partner_id": reservation.partner_id.id,
                "pricelist_id": reservation.customer_id.pricelist_id.id or False,
                "commitment_date": reservation.commitment_date,
                "order_line": [(0, 0, {
                    "product_id": reservation.product_id.id,
                    "product_uom_qty": reservation.quantity,
                    "price_unit": reservation.product_id.lst_price,
                })],
            })
            reservation.write({"sale_order_id": order.id, "state": "converted"})

    def action_cancel(self):
        self.state = "cancelled"


class FocusCollectionPromise(models.Model):
    _name = "focus.collection.promise"
    _description = "Focus Collection Promise"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "promise_date desc, id desc"

    customer_id = fields.Many2one("focus.wholesale.customer", required=True, tracking=True)
    partner_id = fields.Many2one(related="customer_id.partner_id", store=True, readonly=True)
    collector_id = fields.Many2one(related="customer_id.collector_id", store=True, readonly=True)
    promise_date = fields.Date(required=True, tracking=True)
    promised_amount = fields.Monetary(required=True, currency_field="currency_id", tracking=True)
    paid_amount = fields.Monetary(currency_field="currency_id", tracking=True)
    currency_id = fields.Many2one(related="customer_id.currency_id", store=True, readonly=True)
    note = fields.Text(tracking=True)
    state = fields.Selection(
        [("open", "Open"), ("kept", "Kept"), ("broken", "Broken"), ("cancelled", "Cancelled")],
        default="open",
        tracking=True,
    )

    @api.constrains("promised_amount", "paid_amount")
    def _check_promise_amounts(self):
        for promise in self:
            if promise.promised_amount <= 0:
                raise ValidationError("Promised amount must be greater than zero.")
            if promise.paid_amount < 0:
                raise ValidationError("Paid amount cannot be negative.")

    def action_kept(self):
        self.write({"state": "kept"})

    def action_broken(self):
        self.write({"state": "broken"})

    def action_cancel(self):
        self.write({"state": "cancelled"})


class SaleOrder(models.Model):
    _inherit = "sale.order"

    focus_wholesale_customer_id = fields.Many2one("focus.wholesale.customer", compute="_compute_focus_wholesale_customer", store=True)
    focus_credit_hold = fields.Boolean(compute="_compute_focus_credit_hold", store=True)
    focus_credit_release_reason = fields.Text(tracking=True)

    @api.depends("partner_id")
    def _compute_focus_wholesale_customer(self):
        Customer = self.env["focus.wholesale.customer"]
        for order in self:
            order.focus_wholesale_customer_id = Customer.search([("partner_id", "=", order.partner_id.commercial_partner_id.id)], limit=1)

    @api.depends("amount_total", "focus_wholesale_customer_id.credit_limit", "focus_wholesale_customer_id.credit_exposure", "focus_wholesale_customer_id.state")
    def _compute_focus_credit_hold(self):
        for order in self:
            customer = order.focus_wholesale_customer_id
            order.focus_credit_hold = bool(
                customer and (
                    customer.state == "hold" or (customer.credit_limit and customer.credit_exposure + order.amount_total > customer.credit_limit)
                )
            )

    def action_confirm(self):
        for order in self:
            if order.focus_credit_hold and not order.focus_credit_release_reason:
                raise UserError("Wholesale credit hold requires a release reason before confirming this order.")
        result = super().action_confirm()
        self._focus_accrue_wholesale_cashback()
        return result

    def _focus_accrue_wholesale_cashback(self):
        Transaction = self.env["focus.wholesale.wallet.transaction"]
        for order in self.filtered("focus_wholesale_customer_id"):
            customer = order.focus_wholesale_customer_id
            tier = customer.tier_id
            if not tier or not tier.cashback_percent:
                continue
            exists = Transaction.search([("sale_order_id", "=", order.id), ("transaction_type", "=", "accrual")], limit=1)
            if exists:
                continue
            tx = Transaction.create({
                "customer_id": customer.id,
                "sale_order_id": order.id,
                "transaction_type": "accrual",
                "amount": order.amount_total * (tier.cashback_percent / 100.0),
                "expiry_date": fields.Date.context_today(order) + relativedelta(days=tier.wallet_expiry_days),
                "note": "Cashback accrued from %s" % order.name,
            })
            tx.action_confirm()