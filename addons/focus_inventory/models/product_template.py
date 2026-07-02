from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    focus_is_medicine = fields.Boolean(string="Pharma Product")
    focus_arabic_name = fields.Char(string="Arabic Name")
    focus_active_ingredient = fields.Char()
    focus_drug_registration_no = fields.Char(string="Drug Registration No.", copy=False)
    focus_manufacturer_id = fields.Many2one("res.partner", domain=[("is_company", "=", True)])
    focus_requires_expiry_tracking = fields.Boolean(default=True)
    focus_requires_cold_chain = fields.Boolean()
    focus_controlled_substance = fields.Boolean()
    focus_abc_class = fields.Selection(
        [("a", "A"), ("b", "B"), ("c", "C")],
        string="ABC Class",
        default="c",
    )
    focus_default_shelf_life_days = fields.Integer(default=365)

    _sql_constraints = [
        (
            "focus_drug_registration_unique",
            "unique(focus_drug_registration_no)",
            "Drug registration number must be unique.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("focus_is_medicine") and vals.get("focus_requires_expiry_tracking", True):
                vals.setdefault("tracking", "lot")
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("focus_is_medicine") or vals.get("focus_requires_expiry_tracking"):
            for product in self:
                requires_tracking = vals.get(
                    "focus_requires_expiry_tracking", product.focus_requires_expiry_tracking
                )
                is_medicine = vals.get("focus_is_medicine", product.focus_is_medicine)
                if is_medicine and requires_tracking and not vals.get("tracking") and product.tracking == "none":
                    vals = dict(vals, tracking="lot")
                    break
        return super().write(vals)

    @api.model
    def cron_recalculate_focus_abc_classes(self):
        date_from = fields.Datetime.subtract(fields.Datetime.now(), days=90)
        groups = self.env["sale.order.line"].read_group(
            [("order_id.state", "in", ["sale", "done"]), ("order_id.date_order", ">=", date_from), ("product_id", "!=", False)],
            ["product_uom_qty:sum"],
            ["product_id"],
        )
        product_sales = []
        for group in groups:
            product = self.env["product.product"].browse(group["product_id"][0])
            product_sales.append((product.product_tmpl_id, group.get("product_uom_qty", 0.0)))
        total_qty = sum(qty for _template, qty in product_sales)
        running_qty = 0.0
        for template, qty in sorted(product_sales, key=lambda item: item[1], reverse=True):
            running_qty += qty
            share = (running_qty / total_qty) if total_qty else 1.0
            abc_class = "a" if share <= 0.80 else "b" if share <= 0.95 else "c"
            template.write({"focus_abc_class": abc_class})