from __future__ import annotations

import logging

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class FocusNotificationProvider(models.Model):
    """Configurable outbound notification provider."""

    _name = "focus.notification.provider"
    _description = "Focus Notification Provider"
    _order = "channel, name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)
    channel = fields.Selection(
        [
            ("email", "Email"),
            ("sms", "SMS"),
            ("whatsapp", "WhatsApp"),
            ("push", "Push"),
            ("activity", "Odoo Activity"),
        ],
        required=True,
        index=True,
    )
    endpoint_url = fields.Char(help="HTTPS endpoint for SMS, WhatsApp, or push providers.")
    auth_token = fields.Char(groups="focus_base.group_focus_admin")
    timeout_seconds = fields.Integer(default=20, required=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, index=True)

    @api.constrains("endpoint_url", "channel")
    def _check_endpoint(self) -> None:
        """Require secure endpoints for external providers."""
        for provider in self:
            if provider.channel in {"sms", "whatsapp", "push"}:
                if not provider.endpoint_url or not provider.endpoint_url.startswith("https://"):
                    raise ValidationError("External notification providers require an HTTPS endpoint.")


class FocusNotificationMessage(models.Model):
    """Queued notification message with provider-specific send handling."""

    _name = "focus.notification.message"
    _description = "Focus Notification Message"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(required=True, default="Notification", tracking=True)
    provider_id = fields.Many2one("focus.notification.provider", required=True, index=True, tracking=True)
    channel = fields.Selection(related="provider_id.channel", store=True, readonly=True, index=True)
    recipient = fields.Char(required=True, tracking=True)
    subject = fields.Char(tracking=True)
    body = fields.Text(required=True, tracking=True)
    payload_json = fields.Text()
    related_model = fields.Char(index=True)
    related_id = fields.Integer(index=True)
    state = fields.Selection(
        [("draft", "Draft"), ("queued", "Queued"), ("sent", "Sent"), ("failed", "Failed")],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )
    error_message = fields.Text(readonly=True)
    sent_at = fields.Datetime(readonly=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, index=True)

    def action_queue(self) -> None:
        """Queue draft notifications for sending."""
        self.write({"state": "queued", "error_message": False})

    def action_send(self) -> None:
        """Send queued or draft notifications through their configured provider."""
        for message in self:
            try:
                message._send_one()
                message.write({"state": "sent", "sent_at": fields.Datetime.now(), "error_message": False})
            except Exception as exc:
                _logger.exception("Focus notification %s failed", message.id)
                message.write({"state": "failed", "error_message": str(exc)})

    def _send_one(self) -> None:
        """Dispatch a single message according to provider channel."""
        self.ensure_one()
        if not self.provider_id.active:
            raise UserError("Notification provider is inactive.")
        if self.channel == "email":
            self._send_email()
        elif self.channel == "activity":
            self._send_activity()
        else:
            self._send_external_webhook()

    def _send_email(self) -> None:
        """Send email through Odoo's mail subsystem."""
        self.env["mail.mail"].sudo().create(
            {
                "subject": self.subject or self.name,
                "body_html": self.body,
                "email_to": self.recipient,
            }
        ).send()

    def _send_activity(self) -> None:
        """Create an Odoo activity against the related record."""
        if not self.related_model or not self.related_id or self.related_model not in self.env:
            raise UserError("Odoo activity notifications require a valid related record.")
        record = self.env[self.related_model].browse(self.related_id).exists()
        if not record:
            raise UserError("Related record was not found for activity notification.")
        record.activity_schedule(
            "mail.mail_activity_data_todo",
            note=self.body,
            summary=self.subject or self.name,
            user_id=self.env.user.id,
        )

    def _send_external_webhook(self) -> None:
        """Send SMS, WhatsApp, or push notifications through a provider webhook."""
        import requests

        provider = self.provider_id
        headers = {"Content-Type": "application/json"}
        if provider.auth_token:
            headers["Authorization"] = f"Bearer {provider.auth_token}"
        payload = {
            "channel": self.channel,
            "recipient": self.recipient,
            "subject": self.subject,
            "body": self.body,
            "related_model": self.related_model,
            "related_id": self.related_id,
            "payload_json": self.payload_json,
        }
        response = requests.post(provider.endpoint_url, json=payload, headers=headers, timeout=provider.timeout_seconds)
        if response.status_code >= 400:
            raise UserError(f"Provider returned HTTP {response.status_code}: {response.text[:500]}")
