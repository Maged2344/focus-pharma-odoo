import hashlib
import json
import uuid

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FocusApiToken(models.Model):
    _name = "focus.api.token"
    _description = "Focus API Token"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    token = fields.Char(default=lambda self: uuid.uuid4().hex, required=True, copy=False, readonly=True)
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True, tracking=True)
    partner_id = fields.Many2one("res.partner", tracking=True)
    rate_limit_per_hour = fields.Integer(default=120, required=True, tracking=True)
    last_used_at = fields.Datetime(readonly=True)
    active = fields.Boolean(default=True)
    log_ids = fields.One2many("focus.api.log", "token_id")

    _sql_constraints = [
        ("focus_api_token_unique", "unique(token)", "API token must be unique."),
    ]

    @api.constrains("rate_limit_per_hour")
    def _check_rate_limit(self):
        for token in self:
            if token.rate_limit_per_hour <= 0:
                raise ValidationError("Rate limit must be greater than zero.")

    def action_rotate_token(self):
        self.write({"token": uuid.uuid4().hex})


class FocusApiLog(models.Model):
    _name = "focus.api.log"
    _description = "Focus API Log"
    _order = "request_at desc"

    token_id = fields.Many2one("focus.api.token", ondelete="set null")
    user_id = fields.Many2one("res.users")
    endpoint = fields.Char(required=True)
    request_at = fields.Datetime(default=fields.Datetime.now, required=True)
    remote_addr = fields.Char()
    status = fields.Selection([("ok", "OK"), ("rate_limited", "Rate Limited"), ("invalid_token", "Invalid Token"), ("error", "Error")], default="ok", required=True)
    message = fields.Char()


class FocusApiIdempotencyKey(models.Model):
    _name = "focus.api.idempotency.key"
    _description = "Focus API Idempotency Key"
    _order = "create_date desc"

    token_id = fields.Many2one("focus.api.token", required=True, ondelete="cascade")
    endpoint = fields.Char(required=True)
    key = fields.Char(required=True)
    request_fingerprint = fields.Char(required=True)
    response_json = fields.Text(required=True)

    _sql_constraints = [
        ("focus_api_idempotency_unique", "unique(token_id, endpoint, key)", "Idempotency key was already used for this endpoint."),
    ]

    @api.model
    def fingerprint(self, payload):
        serialized = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()