from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class FocusSupplierOffer(models.Model):
    _name = "focus.supplier.offer"
    _description = "Focus Supplier Offer"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "product_id, score desc, price_unit"

    active = fields.Boolean(default=True)
    supplier_id = fields.Many2one("res.partner", required=True, domain=[("is_company", "=", True)], tracking=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    price_unit = fields.Monetary(required=True, currency_field="currency_id", tracking=True)
    min_qty = fields.Float(default=1.0, tracking=True)
    lead_time_days = fields.Integer(default=0, tracking=True)
    moq = fields.Float(string="MOQ", default=1.0, tracking=True)
    expiry_policy_days = fields.Integer(default=180, tracking=True)
    valid_from = fields.Date(default=fields.Date.context_today, tracking=True)
    valid_to = fields.Date(tracking=True)
    score = fields.Float(compute="_compute_score", store=True)
    notes = fields.Text()

    _sql_constraints = [
        (
            "focus_offer_supplier_product_unique",
            "unique(supplier_id, product_id, valid_from)",
            "Only one supplier offer is allowed per product and start date.",
        ),
    ]

    @api.depends("price_unit", "lead_time_days", "moq", "expiry_policy_days")
    def _compute_score(self):
        for offer in self:
            offer.score = offer.expiry_policy_days - offer.lead_time_days - offer.moq - offer.price_unit

    @api.constrains("price_unit", "min_qty", "lead_time_days", "moq", "expiry_policy_days", "valid_from", "valid_to")
    def _check_offer_values(self):
        for offer in self:
            if offer.price_unit < 0 or offer.min_qty <= 0 or offer.moq <= 0:
                raise ValidationError("Price, minimum quantity, and MOQ must be valid positive values.")
            if offer.lead_time_days < 0 or offer.expiry_policy_days < 0:
                raise ValidationError("Lead time and expiry policy cannot be negative.")
            if offer.valid_to and offer.valid_to < offer.valid_from:
                raise ValidationError("Offer end date cannot be before start date.")

    @api.model
    def best_offer_for(self, product, quantity=1.0):
        today = fields.Date.context_today(self)
        return self.search(
            [
                ("active", "=", True),
                ("product_id", "=", product.id),
                ("min_qty", "<=", quantity or 1.0),
                "|",
                ("valid_to", "=", False),
                ("valid_to", ">=", today),
            ],
            limit=1,
            order="score desc, price_unit asc",
        )


class FocusPurchaseBudget(models.Model):
    _name = "focus.purchase.budget"
    _description = "Focus Purchase Budget"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_from desc, name"

    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    product_category_id = fields.Many2one("product.category", tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    amount_limit = fields.Monetary(required=True, currency_field="currency_id", tracking=True)
    committed_amount = fields.Monetary(compute="_compute_committed_amount", currency_field="currency_id", store=True)
    remaining_amount = fields.Monetary(compute="_compute_committed_amount", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    active = fields.Boolean(default=True)

    @api.depends("amount_limit")
    def _compute_committed_amount(self):
        PurchaseOrder = self.env["purchase.order"]
        for budget in self:
            orders = PurchaseOrder.search([
                ("focus_budget_id", "=", budget.id),
                ("state", "in", ["purchase", "done"]),
            ])
            budget.committed_amount = sum(orders.mapped("amount_total"))
            budget.remaining_amount = budget.amount_limit - budget.committed_amount

    @api.constrains("date_from", "date_to", "amount_limit")
    def _check_budget_values(self):
        for budget in self:
            if budget.date_to < budget.date_from:
                raise ValidationError("Budget end date cannot be before start date.")
            if budget.amount_limit < 0:
                raise ValidationError("Budget limit cannot be negative.")


class FocusPurchaseMatch(models.Model):
    _name = "focus.purchase.match"
    _description = "Focus Purchase 3-Way Match"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", required=True, tracking=True)
    purchase_order_id = fields.Many2one("purchase.order", required=True, tracking=True)
    supplier_id = fields.Many2one(related="purchase_order_id.partner_id", store=True, readonly=True)
    invoice_id = fields.Many2one("account.move", domain=[("move_type", "=", "in_invoice")], tracking=True)
    ordered_amount = fields.Monetary(string="Ordered Amount", related="purchase_order_id.amount_total", currency_field="currency_id", store=True, readonly=True)
    invoiced_amount = fields.Monetary(string="Invoiced Amount", related="invoice_id.amount_total", currency_field="currency_id", store=True, readonly=True)
    received_qty = fields.Float(compute="_compute_match_values", store=True)
    ordered_qty = fields.Float(compute="_compute_match_values", store=True)
    invoiced_qty = fields.Float(compute="_compute_match_values", store=True)
    qty_variance = fields.Float(compute="_compute_match_values", store=True)
    amount_variance = fields.Monetary(compute="_compute_match_values", currency_field="currency_id", store=True)
    currency_id = fields.Many2one(related="purchase_order_id.currency_id", store=True, readonly=True)
    state = fields.Selection([("draft", "Draft"), ("matched", "Matched"), ("exception", "Exception"), ("approved", "Approved")], default="draft", tracking=True)
    exception_note = fields.Text(tracking=True)

    @api.depends("purchase_order_id.order_line.product_qty", "purchase_order_id.order_line.qty_received", "purchase_order_id.order_line.qty_invoiced", "invoice_id.amount_total")
    def _compute_match_values(self):
        for match in self:
            lines = match.purchase_order_id.order_line
            match.ordered_qty = sum(lines.mapped("product_qty"))
            match.received_qty = sum(lines.mapped("qty_received"))
            match.invoiced_qty = sum(lines.mapped("qty_invoiced"))
            match.qty_variance = match.received_qty - match.invoiced_qty
            match.amount_variance = match.ordered_amount - match.invoiced_amount

    def action_evaluate(self):
        for match in self:
            if match.qty_variance or match.currency_id.compare_amounts(match.amount_variance, 0.0) != 0:
                match.state = "exception"
            else:
                match.state = "matched"

    def action_approve_exception(self):
        for match in self:
            if match.state != "exception":
                continue
            if not match.exception_note:
                raise UserError("Exception approval requires a note.")
            match.state = "approved"


class FocusSupplierReconciliation(models.Model):
    _name = "focus.supplier.reconciliation"
    _description = "Focus Supplier Reconciliation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_to desc, supplier_id"

    name = fields.Char(default="New", required=True, tracking=True)
    supplier_id = fields.Many2one("res.partner", required=True, domain=[("is_company", "=", True)], tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    bill_count = fields.Integer(compute="_compute_totals", store=True)
    billed_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    residual_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("reconciled", "Reconciled")], default="draft", tracking=True)
    notes = fields.Text()

    @api.depends("supplier_id", "date_from", "date_to")
    def _compute_totals(self):
        Move = self.env["account.move"]
        for reconciliation in self:
            bills = Move.search([
                ("partner_id", "=", reconciliation.supplier_id.id),
                ("move_type", "=", "in_invoice"),
                ("invoice_date", ">=", reconciliation.date_from),
                ("invoice_date", "<=", reconciliation.date_to),
                ("state", "=", "posted"),
            ])
            reconciliation.bill_count = len(bills)
            reconciliation.billed_amount = sum(bills.mapped("amount_total"))
            reconciliation.residual_amount = sum(bills.mapped("amount_residual"))

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for reconciliation in self:
            if reconciliation.date_to < reconciliation.date_from:
                raise ValidationError("Reconciliation end date cannot be before start date.")

    def action_generate(self):
        self.write({"state": "generated"})

    def action_mark_reconciled(self):
        self.write({"state": "reconciled"})


class FocusSupplierReturn(models.Model):
    _name = "focus.supplier.return"
    _description = "Focus Supplier Return"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", required=True, tracking=True)
    supplier_id = fields.Many2one("res.partner", required=True, domain=[("is_company", "=", True)], tracking=True)
    purchase_order_id = fields.Many2one("purchase.order", tracking=True)
    source_location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    lot_id = fields.Many2one("stock.lot", tracking=True)
    quantity = fields.Float(required=True, default=1.0, tracking=True)
    reason = fields.Selection([("expired", "Expired"), ("damaged", "Damaged"), ("overstock", "Overstock"), ("recall", "Recall")], required=True, tracking=True)
    picking_id = fields.Many2one("stock.picking", readonly=True, copy=False)
    credit_note_id = fields.Many2one("account.move", readonly=True, copy=False)
    state = fields.Selection([("draft", "Draft"), ("approved", "Approved"), ("picking", "Picking Created"), ("closed", "Closed"), ("rejected", "Rejected")], default="draft", tracking=True)

    @api.constrains("quantity")
    def _check_return_quantity(self):
        for supplier_return in self:
            if supplier_return.quantity <= 0:
                raise ValidationError("Return quantity must be greater than zero.")

    def action_approve(self):
        self.write({"state": "approved"})

    def action_create_picking(self):
        supplier_location = self.env.ref("stock.stock_location_suppliers")
        picking_type = self.env["stock.picking.type"].search([("code", "=", "outgoing"), ("company_id", "in", [False, self.env.company.id])], limit=1)
        if not picking_type:
            raise UserError("Outgoing picking type is not configured.")
        for supplier_return in self:
            if supplier_return.state != "approved":
                raise UserError("Approve the supplier return before creating a picking.")
            picking = self.env["stock.picking"].create({
                "partner_id": supplier_return.supplier_id.id,
                "picking_type_id": picking_type.id,
                "location_id": supplier_return.source_location_id.id,
                "location_dest_id": supplier_location.id,
                "origin": supplier_return.name,
            })
            self.env["stock.move"].create({
                "name": supplier_return.product_id.display_name,
                "product_id": supplier_return.product_id.id,
                "product_uom_qty": supplier_return.quantity,
                "product_uom": supplier_return.product_id.uom_id.id,
                "picking_id": picking.id,
                "location_id": supplier_return.source_location_id.id,
                "location_dest_id": supplier_location.id,
            })
            picking.action_confirm()
            supplier_return.write({"picking_id": picking.id, "state": "picking"})

    def action_close(self):
        self.write({"state": "closed"})

    def action_reject(self):
        self.write({"state": "rejected"})


class FocusPurchaseStatusReport(models.Model):
    _name = "focus.purchase.status.report"
    _description = "Focus Purchase Status Report"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_to desc, name"

    name = fields.Char(default="New", required=True, tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    order_count = fields.Integer(compute="_compute_totals", store=True)
    draft_count = fields.Integer(compute="_compute_totals", store=True)
    confirmed_count = fields.Integer(compute="_compute_totals", store=True)
    done_count = fields.Integer(compute="_compute_totals", store=True)
    total_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("locked", "Locked")], default="draft", tracking=True)

    @api.depends("date_from", "date_to")
    def _compute_totals(self):
        PurchaseOrder = self.env["purchase.order"]
        for report in self:
            orders = PurchaseOrder.search([("date_order", ">=", fields.Datetime.to_datetime(report.date_from)), ("date_order", "<=", fields.Datetime.to_datetime(report.date_to))])
            report.order_count = len(orders)
            report.draft_count = len(orders.filtered(lambda order: order.state in ["draft", "sent"]))
            report.confirmed_count = len(orders.filtered(lambda order: order.state == "purchase"))
            report.done_count = len(orders.filtered(lambda order: order.state == "done"))
            report.total_amount = sum(orders.mapped("amount_total"))

    def action_generate(self):
        self.write({"state": "generated"})

    def action_lock(self):
        self.write({"state": "locked"})


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    focus_budget_id = fields.Many2one("focus.purchase.budget", tracking=True)
    focus_approval_request_id = fields.Many2one("focus.approval.request", readonly=True, copy=False)
    focus_requires_approval = fields.Boolean(compute="_compute_focus_controls", store=True)
    focus_budget_exceeded = fields.Boolean(compute="_compute_focus_controls", store=True)
    focus_inventory_limit_exceeded = fields.Boolean(compute="_compute_focus_controls", store=True)
    focus_bypass_reason = fields.Text(tracking=True)
    focus_price_variance_total = fields.Monetary(compute="_compute_focus_price_variance", currency_field="currency_id", store=True)

    @api.depends("amount_total", "focus_budget_id.remaining_amount", "order_line.product_id", "order_line.product_qty")
    def _compute_focus_controls(self):
        Policy = self.env["focus.inventory.policy"]
        for order in self:
            budget_exceeded = bool(order.focus_budget_id and order.amount_total > order.focus_budget_id.remaining_amount)
            inventory_limit_exceeded = False
            for line in order.order_line.filtered("product_id"):
                policy = Policy.search([("product_id", "=", line.product_id.id), ("max_qty", ">", 0)], limit=1)
                if not policy:
                    continue
                available_qty = line.product_id.with_context(location=policy.location_id.id).qty_available
                if available_qty + line.product_qty > policy.max_qty:
                    inventory_limit_exceeded = True
                    break
            order.focus_budget_exceeded = budget_exceeded
            order.focus_inventory_limit_exceeded = inventory_limit_exceeded
            order.focus_requires_approval = budget_exceeded or inventory_limit_exceeded or order.amount_total > 0

    @api.depends("order_line.focus_price_variance")
    def _compute_focus_price_variance(self):
        for order in self:
            order.focus_price_variance_total = sum(order.order_line.mapped("focus_price_variance"))

    def button_confirm(self):
        for order in self:
            if (order.focus_budget_exceeded or order.focus_inventory_limit_exceeded) and not order.focus_bypass_reason:
                raise UserError("Budget or inventory limit bypass requires a reason before confirming this PO.")
        return super().button_confirm()

    def action_focus_create_approval(self):
        ApprovalRequest = self.env["focus.approval.request"]
        for order in self:
            if order.focus_approval_request_id:
                continue
            order.focus_approval_request_id = ApprovalRequest.create({
                "model_name": order._name,
                "res_id": order.id,
                "action_type": "approve",
                "amount": order.amount_total,
                "reason": order.focus_bypass_reason or "Purchase order approval",
            })


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    focus_best_offer_id = fields.Many2one("focus.supplier.offer", compute="_compute_focus_best_offer", store=True)
    focus_best_price = fields.Monetary(compute="_compute_focus_best_offer", currency_field="currency_id", store=True)
    focus_price_variance = fields.Monetary(compute="_compute_focus_best_offer", currency_field="currency_id", store=True)

    @api.depends("product_id", "product_qty", "price_unit")
    def _compute_focus_best_offer(self):
        Offer = self.env["focus.supplier.offer"]
        for line in self:
            offer = line.product_id and Offer.best_offer_for(line.product_id, line.product_qty)
            line.focus_best_offer_id = offer
            line.focus_best_price = offer.price_unit if offer else 0.0
            line.focus_price_variance = ((line.price_unit - offer.price_unit) * line.product_qty) if offer else 0.0


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    focus_carton_count = fields.Float(string="Carton Count")
    focus_receipt_variance_note = fields.Text(string="Receipt Variance Note")

    @api.constrains("lot_id", "product_id", "location_id")
    def _check_focus_purchase_receipt_expiry(self):
        for line in self:
            if not line.product_id.product_tmpl_id.focus_requires_expiry_tracking:
                continue
            if not line.location_id or line.location_id.usage != "supplier":
                continue
            if not line.lot_id or not line.lot_id.expiration_date:
                raise ValidationError("Supplier receipts for expiry-tracked products require a lot with expiration date.")