from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class FocusReplenishmentPlan(models.Model):
    _name = "focus.replenishment.plan"
    _description = "Focus Replenishment Plan"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name desc"

    name = fields.Char(required=True, default="New", tracking=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    location_id = fields.Many2one("stock.location", domain=[("usage", "=", "internal")], tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    sales_window_days = fields.Integer(default=60, tracking=True)
    budget_amount = fields.Monetary(currency_field="currency_id", tracking=True)
    suggested_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    approved_amount = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    line_ids = fields.One2many("focus.replenishment.line", "plan_id")
    purchase_order_ids = fields.Many2many("purchase.order", string="Generated Purchase Orders", readonly=True, copy=False)
    purchase_order_count = fields.Integer(compute="_compute_purchase_order_count")
    approval_request_id = fields.Many2one("focus.approval.request", readonly=True, copy=False)
    state = fields.Selection(
        [("draft", "Draft"), ("generated", "Generated"), ("submitted", "Submitted"), ("approved", "Approved"), ("executed", "Executed"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )

    def _compute_purchase_order_count(self):
        for plan in self:
            plan.purchase_order_count = len(plan.purchase_order_ids)

    @api.depends("line_ids.suggested_qty", "line_ids.final_qty", "line_ids.unit_cost")
    def _compute_totals(self):
        for plan in self:
            plan.suggested_amount = sum(line.suggested_qty * line.unit_cost for line in plan.line_ids)
            plan.approved_amount = sum(line.final_qty * line.unit_cost for line in plan.line_ids)

    @api.constrains("sales_window_days", "budget_amount")
    def _check_values(self):
        for plan in self:
            if plan.sales_window_days <= 0:
                raise ValidationError("Sales window must be greater than zero.")
            if plan.budget_amount < 0:
                raise ValidationError("Budget amount cannot be negative.")

    def action_generate(self):
        Policy = self.env["focus.inventory.policy"]
        for plan in self:
            domain = [("active", "=", True)]
            if plan.branch_id:
                domain.append(("branch_id", "=", plan.branch_id.id))
            if plan.location_id:
                domain.append(("location_id", "=", plan.location_id.id))
            policies = Policy.search(domain)
            plan.line_ids.unlink()
            for policy in policies:
                plan.env["focus.replenishment.line"].create(plan._prepare_line_values(policy))
            plan.state = "generated"

    def _prepare_line_values(self, policy):
        self.ensure_one()
        end_date = fields.Date.context_today(self)
        start_date = end_date - relativedelta(days=self.sales_window_days)
        sales_lines = self.env["sale.order.line"].search([
            ("product_id", "=", policy.product_id.id),
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", fields.Datetime.to_datetime(start_date)),
        ])
        sold_qty = sum(sales_lines.mapped("product_uom_qty"))
        daily_sales_rate = sold_qty / self.sales_window_days if self.sales_window_days else 0.0
        on_hand_qty = policy.product_id.with_context(location=policy.location_id.id).qty_available
        incoming_qty = policy.product_id.with_context(location=policy.location_id.id).incoming_qty
        days_cover = on_hand_qty / daily_sales_rate if daily_sales_rate else 0.0
        target_qty = max(policy.max_qty, daily_sales_rate * policy.target_days, policy.min_qty)
        raw_reorder_qty = max(target_qty - on_hand_qty - incoming_qty, 0.0)
        if policy.reorder_multiple > 0 and raw_reorder_qty:
            multiplier = -(-raw_reorder_qty // policy.reorder_multiple)
            raw_reorder_qty = multiplier * policy.reorder_multiple
        return {
            "plan_id": self.id,
            "policy_id": policy.id,
            "branch_id": policy.branch_id.id,
            "location_id": policy.location_id.id,
            "product_id": policy.product_id.id,
            "daily_sales_rate": daily_sales_rate,
            "on_hand_qty": on_hand_qty,
            "incoming_qty": incoming_qty,
            "days_cover": days_cover,
            "target_qty": target_qty,
            "suggested_qty": raw_reorder_qty,
            "final_qty": raw_reorder_qty,
            "unit_cost": policy.product_id.standard_price,
            "locked": policy.abc_class == "a",
            "smart_cut_score": (daily_sales_rate * policy.product_id.standard_price) - days_cover,
        }

    def action_submit(self):
        ApprovalRequest = self.env["focus.approval.request"]
        for plan in self:
            if not plan.approval_request_id:
                plan.approval_request_id = ApprovalRequest.create({
                    "model_name": plan._name,
                    "res_id": plan.id,
                    "action_type": "approve",
                    "amount": plan.approved_amount,
                    "reason": "Replenishment plan approval",
                })
            plan.state = "submitted"

    def action_approve(self):
        self.write({"state": "approved"})

    def action_create_purchase_orders(self):
        PurchaseOrder = self.env["purchase.order"]
        PurchaseOrderLine = self.env["purchase.order.line"]
        Offer = self.env["focus.supplier.offer"]
        for plan in self:
            if plan.state != "approved":
                raise UserError("Approve the replenishment plan before creating purchase orders.")
            executable_lines = plan.line_ids.filtered(lambda line: line.final_qty > 0 and not line.purchase_order_id)
            if not executable_lines:
                raise UserError("There are no replenishment lines left to execute.")
            orders_by_supplier = {}
            for line in executable_lines:
                offer = Offer.best_offer_for(line.product_id, line.final_qty)
                supplier = offer.supplier_id or line.product_id.product_tmpl_id.seller_ids[:1].partner_id
                if not supplier:
                    raise UserError("No supplier offer or vendor is configured for %s." % line.product_id.display_name)
                order = orders_by_supplier.get(supplier.id)
                if not order:
                    order = PurchaseOrder.create({
                        "partner_id": supplier.id,
                        "company_id": plan.company_id.id,
                        "origin": plan.name,
                        "date_order": fields.Datetime.now(),
                    })
                    orders_by_supplier[supplier.id] = order
                po_line = PurchaseOrderLine.create({
                    "order_id": order.id,
                    "product_id": line.product_id.id,
                    "name": line.product_id.display_name,
                    "product_qty": line.final_qty,
                    "product_uom": line.product_id.uom_po_id.id or line.product_id.uom_id.id,
                    "price_unit": offer.price_unit if offer else line.unit_cost,
                    "date_planned": fields.Datetime.now() + relativedelta(days=offer.lead_time_days if offer else 0),
                })
                line.write({
                    "purchase_order_id": order.id,
                    "purchase_order_line_id": po_line.id,
                    "execution_state": "po_created",
                })
            plan.purchase_order_ids = [(4, order.id) for order in orders_by_supplier.values()]
            plan.state = "executed"

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Generated Purchase Orders",
            "res_model": "purchase.order",
            "view_mode": "list,form",
            "domain": [("id", "in", self.purchase_order_ids.ids)],
        }

    def action_cancel(self):
        self.write({"state": "cancelled"})


class FocusReplenishmentLine(models.Model):
    _name = "focus.replenishment.line"
    _description = "Focus Replenishment Line"
    _order = "locked desc, smart_cut_score desc, product_id"

    plan_id = fields.Many2one("focus.replenishment.plan", required=True, ondelete="cascade")
    policy_id = fields.Many2one("focus.inventory.policy", required=True)
    branch_id = fields.Many2one("focus.branch")
    location_id = fields.Many2one("stock.location", required=True)
    product_id = fields.Many2one("product.product", required=True)
    daily_sales_rate = fields.Float(readonly=True)
    on_hand_qty = fields.Float(readonly=True)
    incoming_qty = fields.Float(readonly=True)
    days_cover = fields.Float(readonly=True)
    target_qty = fields.Float(readonly=True)
    suggested_qty = fields.Float(readonly=True)
    manual_override_qty = fields.Float()
    final_qty = fields.Float(compute="_compute_final_qty", store=True)
    unit_cost = fields.Monetary(currency_field="currency_id")
    estimated_amount = fields.Monetary(compute="_compute_estimated_amount", currency_field="currency_id", store=True)
    currency_id = fields.Many2one(related="plan_id.currency_id", store=True, readonly=True)
    locked = fields.Boolean(string="Critical SKU")
    near_expiry_override = fields.Boolean()
    smart_cut_score = fields.Float(readonly=True)
    override_reason = fields.Text()
    purchase_order_id = fields.Many2one("purchase.order", readonly=True, copy=False)
    purchase_order_line_id = fields.Many2one("purchase.order.line", readonly=True, copy=False)
    execution_state = fields.Selection([("pending", "Pending"), ("po_created", "PO Created")], default="pending", readonly=True)

    @api.depends("suggested_qty", "manual_override_qty")
    def _compute_final_qty(self):
        for line in self:
            line.final_qty = line.manual_override_qty if line.manual_override_qty else line.suggested_qty

    @api.depends("final_qty", "unit_cost")
    def _compute_estimated_amount(self):
        for line in self:
            line.estimated_amount = line.final_qty * line.unit_cost

    @api.constrains("manual_override_qty")
    def _check_manual_override(self):
        for line in self:
            if line.manual_override_qty < 0:
                raise ValidationError("Manual override quantity cannot be negative.")