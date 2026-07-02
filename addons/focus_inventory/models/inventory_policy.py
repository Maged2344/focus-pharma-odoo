from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FocusInventoryPolicy(models.Model):
    _name = "focus.inventory.policy"
    _description = "Focus Inventory Policy"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "branch_id, location_id, product_id"

    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    location_id = fields.Many2one(
        "stock.location",
        required=True,
        domain=[("usage", "=", "internal")],
        tracking=True,
    )
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    min_qty = fields.Float(required=True, default=0.0, tracking=True)
    max_qty = fields.Float(required=True, default=0.0, tracking=True)
    target_days = fields.Integer(default=30, tracking=True)
    lead_time_days = fields.Integer(default=0, tracking=True)
    reorder_multiple = fields.Float(default=1.0, tracking=True)
    abc_class = fields.Selection(
        [("a", "A"), ("b", "B"), ("c", "C")],
        default="c",
        tracking=True,
    )
    responsible_id = fields.Many2one("res.users", tracking=True)
    notes = fields.Text()

    _sql_constraints = [
        (
            "focus_policy_product_location_company_unique",
            "unique(product_id, location_id, company_id)",
            "Only one inventory policy is allowed per product/location/company.",
        ),
    ]

    @api.constrains("min_qty", "max_qty", "target_days", "lead_time_days", "reorder_multiple")
    def _check_quantities(self):
        for policy in self:
            if policy.min_qty < 0 or policy.max_qty < 0:
                raise ValidationError("Minimum and maximum quantities cannot be negative.")
            if policy.max_qty and policy.min_qty > policy.max_qty:
                raise ValidationError("Minimum quantity cannot exceed maximum quantity.")
            if policy.target_days < 0 or policy.lead_time_days < 0:
                raise ValidationError("Target days and lead time cannot be negative.")
            if policy.reorder_multiple <= 0:
                raise ValidationError("Reorder multiple must be greater than zero.")