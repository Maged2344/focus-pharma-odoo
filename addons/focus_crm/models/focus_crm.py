from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class ResPartner(models.Model):
    _inherit = "res.partner"

    focus_national_id = fields.Char(index=True, tracking=True)
    focus_insurance_card = fields.Char(index=True, tracking=True)
    focus_birthdate = fields.Date(tracking=True)
    focus_preferred_branch_id = fields.Many2one("focus.branch", tracking=True)
    focus_loyalty_points = fields.Float(tracking=True)
    focus_wallet_balance = fields.Monetary(currency_field="currency_id", tracking=True)
    focus_last_sale_date = fields.Date(tracking=True)
    focus_chronic_medication_note = fields.Text(tracking=True)
    focus_google_review_requested = fields.Boolean(tracking=True)
    focus_whatsapp_opt_in = fields.Boolean(default=True, tracking=True)
    focus_crm_event_ids = fields.One2many("focus.crm.event", "partner_id")
    focus_insurance_member_ids = fields.One2many("focus.insurance.member", "partner_id")

    _sql_constraints = [
        ("focus_partner_national_id_unique", "unique(focus_national_id)", "National ID must be unique."),
        ("focus_partner_insurance_card_unique", "unique(focus_insurance_card)", "Insurance card must be unique."),
    ]

    @api.model
    def focus_lookup_customer(self, value):
        return self.search([
            "|", "|", "|",
            ("mobile", "=", value),
            ("phone", "=", value),
            ("focus_national_id", "=", value),
            ("focus_insurance_card", "=", value),
        ], limit=1)


class FocusWhatsappTemplate(models.Model):
    _name = "focus.whatsapp.template"
    _description = "Focus WhatsApp Template"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "trigger_type, name"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    trigger_type = fields.Selection(
        [
            ("sale", "Sale"),
            ("order", "Order"),
            ("refill", "Refill"),
            ("inactive", "Inactive Customer"),
            ("birthday", "Birthday"),
            ("loyalty", "Loyalty"),
            ("delivery", "Delivery"),
            ("rating", "Rating Recovery"),
        ],
        required=True,
        tracking=True,
    )
    language = fields.Selection([("ar", "Arabic"), ("en", "English")], default="ar", required=True, tracking=True)
    subject = fields.Char(tracking=True)
    body = fields.Text(required=True, tracking=True)
    provider_id = fields.Many2one("focus.notification.provider", domain=[("channel", "=", "whatsapp")], tracking=True)

    def render_for_partner(self, partner):
        self.ensure_one()
        return (self.body or "").format(
            customer=partner.display_name or "",
            mobile=partner.mobile or partner.phone or "",
            loyalty_points=partner.focus_loyalty_points or 0,
            wallet_balance=partner.focus_wallet_balance or 0,
        )


class FocusCrmEvent(models.Model):
    _name = "focus.crm.event"
    _description = "Focus CRM Event"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "event_date desc, id desc"

    partner_id = fields.Many2one("res.partner", required=True, tracking=True)
    event_type = fields.Selection(
        [
            ("sale", "Sale"),
            ("refill", "Refill"),
            ("inactive", "Inactive"),
            ("birthday", "Birthday"),
            ("loyalty", "Loyalty"),
            ("delivery", "Delivery"),
            ("rating", "Rating"),
            ("complaint", "Complaint"),
        ],
        required=True,
        tracking=True,
    )
    event_date = fields.Datetime(default=fields.Datetime.now, required=True, tracking=True)
    template_id = fields.Many2one("focus.whatsapp.template", tracking=True)
    notification_id = fields.Many2one("focus.notification.message", readonly=True, copy=False)
    related_model = fields.Char(index=True)
    related_id = fields.Integer(index=True)
    note = fields.Text(tracking=True)
    state = fields.Selection(
        [("draft", "Draft"), ("queued", "Queued"), ("sent", "Sent"), ("failed", "Failed"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )

    def action_queue_whatsapp(self):
        Notification = self.env["focus.notification.message"]
        for event in self:
            if not event.partner_id.focus_whatsapp_opt_in:
                raise UserError("Customer has not opted in to WhatsApp messages.")
            template = event.template_id or self.env["focus.whatsapp.template"].search([
                ("active", "=", True),
                ("trigger_type", "=", event.event_type),
            ], limit=1)
            if not template or not template.provider_id:
                raise UserError("A WhatsApp template with provider is required for this event type.")
            recipient = event.partner_id.mobile or event.partner_id.phone
            if not recipient:
                raise ValidationError("Customer mobile or phone is required for WhatsApp messages.")
            event.notification_id = Notification.create({
                "name": template.name,
                "provider_id": template.provider_id.id,
                "recipient": recipient,
                "subject": template.subject,
                "body": template.render_for_partner(event.partner_id),
                "related_model": event.related_model or event._name,
                "related_id": event.related_id or event.id,
            })
            event.notification_id.action_queue()
            event.state = "queued"

    def action_cancel(self):
        self.write({"state": "cancelled"})