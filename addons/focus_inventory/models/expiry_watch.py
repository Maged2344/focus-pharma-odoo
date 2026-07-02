from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class FocusExpiryWatch(models.Model):
    _name = "focus.expiry.watch"
    _description = "Focus Expiry Watch"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "expiration_date, product_id"

    name = fields.Char(required=True, default="New", copy=False)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    lot_id = fields.Many2one("stock.lot", required=True, tracking=True)
    location_id = fields.Many2one("stock.location", required=True, tracking=True)
    quantity = fields.Float(tracking=True)
    expiration_date = fields.Datetime(required=True, tracking=True)
    stage = fields.Selection(
        [
            ("d180", "180 Days"),
            ("d90", "90 Days"),
            ("d60", "60 Days"),
            ("d30", "30 Days"),
            ("expired", "Expired"),
        ],
        compute="_compute_stage",
        store=True,
        tracking=True,
    )
    responsible_id = fields.Many2one("res.users", tracking=True)
    state = fields.Selection(
        [("open", "Open"), ("acknowledged", "Acknowledged"), ("escalated", "Escalated"), ("closed", "Closed")],
        default="open",
        tracking=True,
    )
    action_note = fields.Text()

    @api.depends("expiration_date")
    def _compute_stage(self):
        now = fields.Datetime.now()
        for watch in self:
            if watch.expiration_date <= now:
                watch.stage = "expired"
            elif watch.expiration_date <= now + relativedelta(days=30):
                watch.stage = "d30"
            elif watch.expiration_date <= now + relativedelta(days=60):
                watch.stage = "d60"
            elif watch.expiration_date <= now + relativedelta(days=90):
                watch.stage = "d90"
            else:
                watch.stage = "d180"

    def action_acknowledge(self):
        self.write({"state": "acknowledged"})

    def action_escalate(self):
        self.write({"state": "escalated"})

    def action_close(self):
        self.write({"state": "closed"})

    @api.model
    def action_refresh_from_quants(self):
        quants = self.env["stock.quant"].search(
            [
                ("quantity", ">", 0),
                ("lot_id", "!=", False),
                ("lot_id.expiration_date", "!=", False),
                ("location_id.usage", "=", "internal"),
                ("product_id.product_tmpl_id.focus_requires_expiry_tracking", "=", True),
            ]
        )
        for quant in quants:
            existing = self.search(
                [
                    ("product_id", "=", quant.product_id.id),
                    ("lot_id", "=", quant.lot_id.id),
                    ("location_id", "=", quant.location_id.id),
                    ("state", "!=", "closed"),
                ],
                limit=1,
            )
            values = {
                "name": "%s / %s" % (quant.product_id.display_name, quant.lot_id.name),
                "company_id": quant.company_id.id or self.env.company.id,
                "product_id": quant.product_id.id,
                "lot_id": quant.lot_id.id,
                "location_id": quant.location_id.id,
                "quantity": quant.quantity,
                "expiration_date": quant.lot_id.expiration_date,
            }
            if existing:
                existing.write(values)
            else:
                self.create(values)
        return True