from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)


AUDIT_CHECKSUM_FIELDS = [
    "action_type",
    "after_values",
    "approval_request_id",
    "before_values",
    "company_id",
    "device",
    "event_at",
    "ip_address",
    "location",
    "model_name",
    "name",
    "reason",
    "record_display",
    "record_id",
    "user_id",
    "user_login",
    "user_role",
]


class FocusAuditLog(models.Model):
    """Immutable audit record for sensitive Focus Pharma business activity."""

    _name = "focus.audit.log"
    _description = "Focus Immutable Audit Log"
    _order = "event_at desc, id desc"
    _log_access = True

    name = fields.Char(required=True, default="New", copy=False, index=True)
    event_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True, index=True)
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True, readonly=True, index=True)
    user_login = fields.Char(readonly=True, index=True)
    user_role = fields.Char(readonly=True)
    action_type = fields.Selection(
        [
            ("create", "Create"),
            ("write", "Update"),
            ("unlink", "Delete"),
            ("approve", "Approve"),
            ("reject", "Reject"),
            ("override", "Override"),
            ("export", "Export"),
            ("login", "Login"),
            ("read", "Read"),
            ("other", "Other"),
        ],
        required=True,
        readonly=True,
        index=True,
    )
    model_name = fields.Char(required=True, readonly=True, index=True)
    record_id = fields.Integer(readonly=True, index=True)
    record_display = fields.Char(readonly=True)
    ip_address = fields.Char(readonly=True, index=True)
    device = fields.Char(readonly=True)
    location = fields.Char(readonly=True)
    before_values = fields.Text(readonly=True)
    after_values = fields.Text(readonly=True)
    reason = fields.Text(readonly=True)
    approval_request_id = fields.Many2one("focus.approval.request", readonly=True, index=True)
    checksum = fields.Char(readonly=True, index=True)
    integrity_state = fields.Selection([("unchecked", "Unchecked"), ("valid", "Valid"), ("tampered", "Tampered")], default="unchecked", readonly=True, index=True)
    archived = fields.Boolean(default=False, readonly=True, index=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, readonly=True, index=True)

    @api.model_create_multi
    def create(self, vals_list: list[dict]) -> models.Model:
        """Create immutable audit rows with normalized user metadata."""
        for vals in vals_list:
            vals.setdefault("name", self.env["ir.sequence"].next_by_code("focus.audit.log") or "AUDIT")
            vals.setdefault("event_at", fields.Datetime.now())
            vals.setdefault("user_id", self.env.user.id)
            vals.setdefault("user_login", self.env.user.login)
            vals.setdefault("user_role", ", ".join(self.env.user.groups_id.mapped("name")[:10]))
            vals.setdefault("ip_address", self._request_value("httprequest.remote_addr"))
            vals.setdefault("device", self._request_value("httprequest.user_agent.string"))
            vals.setdefault("location", "")
            vals.setdefault("before_values", "{}")
            vals.setdefault("after_values", "{}")
            vals.setdefault("reason", "")
            vals.setdefault("record_id", 0)
            vals.setdefault("record_display", "")
            vals.setdefault("approval_request_id", False)
            vals.setdefault("company_id", self.env.company.id)
            vals["checksum"] = self._build_checksum(self._checksum_values_from_vals(vals))
        logs = super().create(vals_list)
        _logger.info("Created %s immutable Focus audit log row(s)", len(logs))
        return logs

    def write(self, vals: dict) -> bool:
        """Prevent audit mutation after creation."""
        raise AccessError("Focus audit logs are immutable and cannot be modified.")

    def unlink(self) -> bool:
        """Prevent audit deletion after creation."""
        raise AccessError("Focus audit logs are immutable and cannot be deleted.")

    def _system_write(self, vals: dict) -> bool:
        return super(FocusAuditLog, self).write(vals)

    @api.model
    def log_action(
        self,
        *,
        action_type: str,
        model_name: str,
        record_id: int = 0,
        record_display: str = "",
        before_values: dict | None = None,
        after_values: dict | None = None,
        reason: str = "",
        approval_request_id: int | None = None,
    ) -> models.Model:
        """Append a structured immutable audit event."""
        values = {
            "action_type": action_type,
            "model_name": model_name,
            "record_id": record_id,
            "record_display": record_display,
            "before_values": json.dumps(before_values or {}, sort_keys=True, default=str),
            "after_values": json.dumps(after_values or {}, sort_keys=True, default=str),
            "reason": reason,
        }
        if approval_request_id:
            values["approval_request_id"] = approval_request_id
        return self.sudo().create(values)

    @api.model
    def _request_value(self, dotted_name: str) -> str:
        """Read request metadata when running inside an HTTP request."""
        try:
            from odoo.http import request

            value = request
            for part in dotted_name.split("."):
                value = getattr(value, part)
            return str(value or "")
        except Exception:
            return ""

    @api.model
    def _build_checksum(self, vals: dict) -> str:
        """Build a deterministic checksum seed for tamper checks."""
        payload = json.dumps(
            {key: str(vals.get(key, "")) for key in sorted(vals) if key != "checksum"},
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @api.model
    def _checksum_values_from_vals(self, vals):
        return {field_name: vals.get(field_name, "") or "" for field_name in AUDIT_CHECKSUM_FIELDS}

    def _checksum_payload(self):
        self.ensure_one()
        return {
            "action_type": self.action_type,
            "after_values": self.after_values,
            "approval_request_id": self.approval_request_id.id if self.approval_request_id else "",
            "before_values": self.before_values,
            "company_id": self.company_id.id if self.company_id else "",
            "device": self.device,
            "event_at": self.event_at,
            "ip_address": self.ip_address,
            "location": self.location,
            "model_name": self.model_name,
            "name": self.name,
            "reason": self.reason,
            "record_display": self.record_display,
            "record_id": self.record_id,
            "user_id": self.user_id.id,
            "user_login": self.user_login,
            "user_role": self.user_role,
        }

    def action_verify_integrity(self):
        Anomaly = self.env["focus.audit.anomaly"].sudo()
        for log in self:
            expected = log._build_checksum(log._checksum_payload())
            if expected == log.checksum:
                log._system_write({"integrity_state": "valid"})
                continue
            log._system_write({"integrity_state": "tampered"})
            Anomaly.create({
                "name": "Audit checksum mismatch",
                "log_id": log.id,
                "anomaly_type": "tamper",
                "severity": "critical",
                "details": "Stored checksum does not match the reconstructed audit payload.",
            })

    @api.model
    def cron_verify_integrity(self):
        logs = self.search([("integrity_state", "in", ["unchecked", "valid"])], limit=500)
        logs.action_verify_integrity()

    @api.model
    def archive_older_than(self, model_name, cutoff_datetime):
        logs = self.search([("model_name", "=", model_name), ("event_at", "<", cutoff_datetime), ("archived", "=", False)], limit=1000)
        if logs:
            logs._system_write({"archived": True})

    @api.constrains("reason", "action_type")
    def _check_sensitive_reason(self) -> None:
        """Require a reason for sensitive override and rejection events."""
        for log in self:
            if log.action_type in {"override", "reject"} and not log.reason:
                raise ValidationError("A reason is required for sensitive audit events.")


class FocusAuditRule(models.Model):
    _name = "focus.audit.rule"
    _description = "Focus Audit Rule"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "model_name"

    name = fields.Char(required=True, tracking=True)
    model_name = fields.Char(required=True, index=True, tracking=True)
    capture_create = fields.Boolean(default=True, tracking=True)
    capture_write = fields.Boolean(default=True, tracking=True)
    capture_unlink = fields.Boolean(default=True, tracking=True)
    retention_days = fields.Integer(default=365, required=True, tracking=True)
    active = fields.Boolean(default=True)

    @api.constrains("retention_days")
    def _check_retention_days(self):
        for rule in self:
            if rule.retention_days < 0:
                raise ValidationError("Retention days cannot be negative.")

    def action_archive_old_logs(self):
        now = fields.Datetime.now()
        for rule in self:
            cutoff = now - timedelta(days=rule.retention_days)
            self.env["focus.audit.log"].sudo().archive_older_than(rule.model_name, cutoff)

    @api.model
    def cron_apply_retention(self):
        self.search([("active", "=", True), ("retention_days", ">", 0)]).action_archive_old_logs()


class FocusAuditAnomaly(models.Model):
    _name = "focus.audit.anomaly"
    _description = "Focus Audit Anomaly"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(required=True, tracking=True)
    log_id = fields.Many2one("focus.audit.log", required=True, ondelete="cascade", tracking=True)
    anomaly_type = fields.Selection([("tamper", "Tamper"), ("volume", "Volume Spike"), ("access", "Suspicious Access"), ("other", "Other")], required=True, tracking=True)
    severity = fields.Selection([("low", "Low"), ("medium", "Medium"), ("high", "High"), ("critical", "Critical")], default="medium", required=True, tracking=True)
    details = fields.Text(tracking=True)
    state = fields.Selection([("new", "New"), ("reviewing", "Reviewing"), ("closed", "Closed")], default="new", tracking=True)

    def action_review(self):
        self.write({"state": "reviewing"})

    def action_close(self):
        self.write({"state": "closed"})
