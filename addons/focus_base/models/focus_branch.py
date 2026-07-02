from __future__ import annotations

import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class FocusBranch(models.Model):
    """Operational branch linked to a warehouse, company, and accounting context."""

    _name = "focus.branch"
    _description = "Focus Pharma Branch"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "code, name"

    name = fields.Char(required=True, tracking=True, index=True)
    code = fields.Char(required=True, tracking=True, index=True)
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    warehouse_id = fields.Many2one(
        "stock.warehouse",
        string="Primary Warehouse",
        domain="[('company_id', '=', company_id)]",
        tracking=True,
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Branch Contact",
        tracking=True,
        index=True,
    )
    manager_id = fields.Many2one(
        "res.users",
        string="Branch Manager",
        tracking=True,
        index=True,
    )
    arabic_name = fields.Char(tracking=True)
    phone = fields.Char(tracking=True)
    email = fields.Char(tracking=True)
    street = fields.Char(tracking=True)
    city = fields.Char(tracking=True)
    latitude = fields.Float(digits=(10, 7), tracking=True)
    longitude = fields.Float(digits=(10, 7), tracking=True)
    opening_date = fields.Date(tracking=True)
    closing_date = fields.Date(tracking=True)

    _sql_constraints = [
        (
            "focus_branch_code_company_unique",
            "unique(code, company_id)",
            "Branch code must be unique per company.",
        ),
    ]

    @api.constrains("closing_date", "opening_date")
    def _check_dates(self) -> None:
        """Ensure branch closing dates do not precede opening dates."""
        for branch in self:
            if branch.closing_date and branch.opening_date and branch.closing_date < branch.opening_date:
                _logger.warning("Invalid branch dates detected for branch %s", branch.code)
                raise ValidationError("Closing date cannot be before opening date.")
