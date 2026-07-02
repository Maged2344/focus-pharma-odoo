from odoo import fields, models


class StockLot(models.Model):
    _inherit = "stock.lot"

    focus_quality_status = fields.Selection(
        [
            ("released", "Released"),
            ("quarantine", "Quarantine"),
            ("damaged", "Damaged"),
            ("expired", "Expired"),
            ("returned", "Returned"),
        ],
        default="released",
        tracking=True,
    )
    focus_accountable_user_id = fields.Many2one("res.users", tracking=True)
    focus_disposal_reason = fields.Text(tracking=True)
    focus_requires_manager_review = fields.Boolean(tracking=True)