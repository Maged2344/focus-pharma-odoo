from __future__ import annotations

import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)


class FocusApprovalRule(models.Model):
    """Configurable approval policy for high-risk ERP actions."""

    _name = "focus.approval.rule"
    _description = "Focus Approval Rule"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "sequence, name"

    name = fields.Char(required=True, tracking=True, index=True)
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer(default=10, tracking=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, index=True, tracking=True)
    model_name = fields.Char(required=True, tracking=True, help="Technical model name, for example purchase.order.")
    action_type = fields.Selection(
        [
            ("create", "Create"),
            ("write", "Update"),
            ("unlink", "Delete"),
            ("approve", "Approve"),
            ("override", "Override"),
            ("export", "Export"),
        ],
        required=True,
        default="approve",
        tracking=True,
        index=True,
    )
    min_amount = fields.Monetary(tracking=True)
    max_amount = fields.Monetary(tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    approver_group_id = fields.Many2one("res.groups", required=True, tracking=True)
    require_reason = fields.Boolean(default=True, tracking=True)
    notify_on_submit = fields.Boolean(default=True, tracking=True)
    notify_on_bypass = fields.Boolean(default=True, tracking=True)

    @api.constrains("min_amount", "max_amount")
    def _check_amount_range(self) -> None:
        """Validate approval amount ranges."""
        for rule in self:
            if rule.max_amount and rule.min_amount > rule.max_amount:
                raise ValidationError("Minimum amount cannot be greater than maximum amount.")

    def matches(self, model_name: str, action_type: str, amount: float = 0.0) -> bool:
        """Return whether this rule applies to a candidate action."""
        self.ensure_one()
        if not self.active or self.model_name != model_name or self.action_type != action_type:
            return False
        if self.min_amount and amount < self.min_amount:
            return False
        if self.max_amount and amount > self.max_amount:
            return False
        return True


class FocusApprovalRequest(models.Model):
    """Approval transaction with reason, decision history, and current state."""

    _name = "focus.approval.request"
    _description = "Focus Approval Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(required=True, default="New", copy=False, tracking=True, index=True)
    rule_id = fields.Many2one("focus.approval.rule", required=True, tracking=True, index=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True, index=True)
    requester_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True, readonly=True, index=True, tracking=True)
    approver_id = fields.Many2one("res.users", readonly=True, tracking=True, index=True)
    approver_group_id = fields.Many2one(related="rule_id.approver_group_id", store=True, readonly=True, index=True)
    reference_model = fields.Char(required=True, tracking=True, index=True)
    reference_id = fields.Integer(required=True, tracking=True, index=True)
    reference_display = fields.Char(readonly=True)
    action_type = fields.Selection(related="rule_id.action_type", store=True, readonly=True)
    amount = fields.Monetary(tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    reason = fields.Text(tracking=True)
    decision_note = fields.Text(tracking=True)
    submitted_at = fields.Datetime(readonly=True, tracking=True)
    decided_at = fields.Datetime(readonly=True, tracking=True)
    state = fields.Selection(
        [("draft", "Draft"), ("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("cancelled", "Cancelled")],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )

    @api.model_create_multi
    def create(self, vals_list: list[dict]) -> models.Model:
        """Assign sequence names and capture readable references."""
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("focus.approval.request") or "New"
            vals.setdefault("reference_display", self._get_reference_display(vals))
        return super().create(vals_list)

    @api.model
    def _get_reference_display(self, vals: dict) -> str:
        """Resolve a readable reference without failing request creation."""
        model_name = vals.get("reference_model")
        record_id = vals.get("reference_id")
        if not model_name or not record_id or model_name not in self.env:
            return ""
        record = self.env[model_name].browse(record_id).exists()
        return record.display_name if record else ""

    def action_submit(self) -> None:
        """Submit an approval request for decision."""
        now = fields.Datetime.now()
        for request in self:
            if request.state != "draft":
                raise ValidationError("Only draft approvals can be submitted.")
            if request.rule_id.require_reason and not request.reason:
                raise ValidationError("A reason is required for this approval request.")
            request.write({"state": "pending", "submitted_at": now})
            _logger.info("Approval request %s submitted by %s", request.name, request.requester_id.login)

    def action_approve(self) -> None:
        """Approve pending requests if the user belongs to the approver group."""
        self._check_can_decide()
        self.write({"state": "approved", "approver_id": self.env.user.id, "decided_at": fields.Datetime.now()})

    def action_reject(self) -> None:
        """Reject pending requests if the user belongs to the approver group."""
        self._check_can_decide()
        self.write({"state": "rejected", "approver_id": self.env.user.id, "decided_at": fields.Datetime.now()})

    def action_cancel(self) -> None:
        """Cancel draft or pending requests owned by the requester or a manager."""
        for request in self:
            if request.state not in {"draft", "pending"}:
                raise ValidationError("Only draft or pending approvals can be cancelled.")
            if request.requester_id != self.env.user and not self.env.user.has_group("focus_base.group_focus_manager"):
                raise AccessError("Only the requester or a Focus manager can cancel this approval.")
        self.write({"state": "cancelled"})

    def _check_can_decide(self) -> None:
        """Validate approval decision permissions."""
        for request in self:
            if request.state != "pending":
                raise ValidationError("Only pending approvals can be decided.")
            if request.approver_group_id not in self.env.user.groups_id:
                raise AccessError("You do not belong to the configured approver group.")
