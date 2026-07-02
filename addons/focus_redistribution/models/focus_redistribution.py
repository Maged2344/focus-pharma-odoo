from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class FocusRedistributionPlan(models.Model):
    _name = "focus.redistribution.plan"
    _description = "Focus Redistribution Plan"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name desc"

    name = fields.Char(required=True, default="New", tracking=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    source_branch_id = fields.Many2one("focus.branch", tracking=True)
    source_location_id = fields.Many2one("stock.location", domain=[("usage", "=", "internal")], tracking=True)
    days_cover_threshold = fields.Integer(default=90, tracking=True)
    expiry_urgent_days = fields.Integer(default=60, tracking=True)
    line_ids = fields.One2many("focus.redistribution.line", "plan_id")
    transfer_count = fields.Integer(compute="_compute_transfer_count")
    approval_request_id = fields.Many2one("focus.approval.request", readonly=True, copy=False)
    state = fields.Selection(
        [("draft", "Draft"), ("generated", "Generated"), ("submitted", "Submitted"), ("approved", "Approved"), ("executed", "Executed"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )

    def _compute_transfer_count(self):
        for plan in self:
            plan.transfer_count = len(plan.line_ids.mapped("transfer_id"))

    @api.constrains("days_cover_threshold", "expiry_urgent_days")
    def _check_thresholds(self):
        for plan in self:
            if plan.days_cover_threshold <= 0 or plan.expiry_urgent_days <= 0:
                raise ValidationError("Redistribution thresholds must be greater than zero.")

    def action_generate(self):
        Policy = self.env["focus.inventory.policy"]
        for plan in self:
            domain = [("active", "=", True), ("max_qty", ">", 0)]
            if plan.source_branch_id:
                domain.append(("branch_id", "=", plan.source_branch_id.id))
            if plan.source_location_id:
                domain.append(("location_id", "=", plan.source_location_id.id))
            plan.line_ids.unlink()
            for policy in Policy.search(domain):
                values = plan._prepare_line_values(policy)
                if values:
                    self.env["focus.redistribution.line"].create(values)
            plan.state = "generated"

    def _prepare_line_values(self, policy):
        self.ensure_one()
        product = policy.product_id
        on_hand_qty = product.with_context(location=policy.location_id.id).qty_available
        excess_qty = max(on_hand_qty - policy.max_qty, 0.0)
        daily_sales_rate = self._daily_sales_rate(product, policy.location_id)
        days_cover = on_hand_qty / daily_sales_rate if daily_sales_rate else 999.0 if on_hand_qty else 0.0
        lot = self._nearest_expiry_lot(product, policy.location_id)
        near_expiry = bool(lot and lot.expiration_date and lot.expiration_date <= fields.Datetime.now() + relativedelta(days=self.expiry_urgent_days))
        if not excess_qty and days_cover < self.days_cover_threshold and not near_expiry:
            return False
        destination_policy = self._find_destination_policy(policy)
        recommendation_type = "branch_transfer" if destination_policy else "warehouse_return"
        if near_expiry and not destination_policy:
            recommendation_type = "discount_campaign"
        if excess_qty and not destination_policy and not near_expiry:
            recommendation_type = "supplier_return"
        return {
            "plan_id": self.id,
            "product_id": product.id,
            "source_branch_id": policy.branch_id.id,
            "source_location_id": policy.location_id.id,
            "destination_branch_id": destination_policy.branch_id.id if destination_policy else False,
            "destination_location_id": destination_policy.location_id.id if destination_policy else False,
            "lot_id": lot.id if lot else False,
            "expiration_date": lot.expiration_date if lot else False,
            "on_hand_qty": on_hand_qty,
            "excess_qty": excess_qty,
            "days_cover": days_cover,
            "recommended_qty": excess_qty or on_hand_qty,
            "recommendation_type": recommendation_type,
            "near_expiry": near_expiry,
        }

    def _daily_sales_rate(self, product, location):
        start_date = fields.Date.context_today(self) - relativedelta(days=60)
        lines = self.env["sale.order.line"].search([
            ("product_id", "=", product.id),
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", fields.Datetime.to_datetime(start_date)),
        ])
        return sum(lines.mapped("product_uom_qty")) / 60.0

    def _nearest_expiry_lot(self, product, location):
        quant = self.env["stock.quant"].search([
            ("product_id", "=", product.id),
            ("location_id", "child_of", location.id),
            ("quantity", ">", 0),
            ("lot_id.expiration_date", "!=", False),
        ], limit=1, order="lot_id.expiration_date asc")
        return quant.lot_id

    def _find_destination_policy(self, source_policy):
        Policy = self.env["focus.inventory.policy"]
        policies = Policy.search([
            ("active", "=", True),
            ("product_id", "=", source_policy.product_id.id),
            ("location_id", "!=", source_policy.location_id.id),
            ("min_qty", ">", 0),
        ])
        for policy in policies:
            on_hand_qty = policy.product_id.with_context(location=policy.location_id.id).qty_available
            if on_hand_qty < policy.min_qty:
                return policy
        return False

    def action_submit(self):
        ApprovalRequest = self.env["focus.approval.request"]
        for plan in self:
            if not plan.approval_request_id:
                plan.approval_request_id = ApprovalRequest.create({
                    "model_name": plan._name,
                    "res_id": plan.id,
                    "action_type": "approve",
                    "reason": "Redistribution plan approval",
                })
            plan.state = "submitted"

    def action_approve(self):
        self.write({"state": "approved"})

    def action_create_internal_transfers(self):
        Transfer = self.env["focus.internal.transfer"]
        for plan in self:
            if plan.state != "approved":
                raise UserError("Approve the redistribution plan before creating transfers.")
            transfer_lines = plan.line_ids.filtered(
                lambda line: line.recommendation_type == "branch_transfer"
                and line.destination_location_id
                and line.recommended_qty > 0
                and not line.transfer_id
            )
            if not transfer_lines:
                raise UserError("There are no branch-transfer recommendations left to execute.")
            grouped = {}
            for line in transfer_lines:
                key = (line.source_location_id.id, line.destination_location_id.id)
                grouped.setdefault(key, self.env["focus.redistribution.line"])
                grouped[key] |= line
            for (source_location_id, destination_location_id), lines in grouped.items():
                transfer = Transfer.create({
                    "company_id": plan.company_id.id,
                    "source_location_id": source_location_id,
                    "destination_location_id": destination_location_id,
                    "reason": "Redistribution plan %s" % plan.name,
                    "line_ids": [(0, 0, {
                        "product_id": line.product_id.id,
                        "quantity": line.recommended_qty,
                        "lot_id": line.lot_id.id,
                    }) for line in lines],
                })
                transfer.action_submit()
                lines.write({"transfer_id": transfer.id, "state": "accepted"})
            plan.state = "executed"

    def action_view_internal_transfers(self):
        self.ensure_one()
        transfers = self.line_ids.mapped("transfer_id")
        return {
            "type": "ir.actions.act_window",
            "name": "Generated Transfers",
            "res_model": "focus.internal.transfer",
            "view_mode": "list,form",
            "domain": [("id", "in", transfers.ids)],
        }

    def action_cancel(self):
        self.write({"state": "cancelled"})


class FocusRedistributionLine(models.Model):
    _name = "focus.redistribution.line"
    _description = "Focus Redistribution Line"
    _order = "near_expiry desc, expiration_date, excess_qty desc"

    plan_id = fields.Many2one("focus.redistribution.plan", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True)
    source_branch_id = fields.Many2one("focus.branch")
    source_location_id = fields.Many2one("stock.location", required=True)
    destination_branch_id = fields.Many2one("focus.branch")
    destination_location_id = fields.Many2one("stock.location")
    lot_id = fields.Many2one("stock.lot")
    expiration_date = fields.Datetime()
    on_hand_qty = fields.Float(readonly=True)
    excess_qty = fields.Float(readonly=True)
    days_cover = fields.Float(readonly=True)
    recommended_qty = fields.Float(required=True)
    recommendation_type = fields.Selection(
        [
            ("branch_transfer", "Branch Transfer"),
            ("warehouse_return", "Warehouse Return"),
            ("supplier_return", "Supplier Return"),
            ("discount_campaign", "Discount Campaign"),
        ],
        required=True,
    )
    near_expiry = fields.Boolean()
    owner_user_id = fields.Many2one("res.users")
    escalation_note = fields.Text()
    transfer_id = fields.Many2one("focus.internal.transfer", readonly=True, copy=False)
    state = fields.Selection(
        [("open", "Open"), ("accepted", "Accepted"), ("rejected", "Rejected"), ("done", "Done")],
        default="open",
    )

    @api.constrains("recommended_qty")
    def _check_recommended_qty(self):
        for line in self:
            if line.recommended_qty <= 0:
                raise ValidationError("Recommended quantity must be greater than zero.")

    def action_accept(self):
        self.write({"state": "accepted"})

    def action_reject(self):
        self.write({"state": "rejected"})

    def action_done(self):
        self.write({"state": "done"})