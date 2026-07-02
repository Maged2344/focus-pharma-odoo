from odoo import api, models
from odoo.exceptions import ValidationError


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    @api.constrains("lot_id", "product_id", "location_id")
    def _check_focus_fefo_lot_selection(self):
        for line in self:
            if not line.lot_id or not line.product_id or not line.location_id:
                continue
            if line.location_id.usage != "internal":
                continue
            if not line.product_id.product_tmpl_id.focus_requires_expiry_tracking:
                continue
            selected_expiry = line.lot_id.expiration_date
            if not selected_expiry:
                continue

            earlier_quant = self.env["stock.quant"].search(
                [
                    ("product_id", "=", line.product_id.id),
                    ("location_id", "child_of", line.location_id.id),
                    ("quantity", ">", 0),
                    ("lot_id", "!=", False),
                    ("lot_id", "!=", line.lot_id.id),
                    ("lot_id.expiration_date", "!=", False),
                    ("lot_id.expiration_date", "<", selected_expiry),
                ],
                limit=1,
                order="lot_id.expiration_date asc",
            )
            if earlier_quant:
                raise ValidationError(
                    "FEFO requires using lot %s before %s for %s."
                    % (
                        earlier_quant.lot_id.name,
                        line.lot_id.name,
                        line.product_id.display_name,
                    )
                )