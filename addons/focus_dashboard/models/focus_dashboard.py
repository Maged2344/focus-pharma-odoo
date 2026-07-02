from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class FocusDashboardBoard(models.Model):
    _name = "focus.dashboard.board"
    _description = "Focus Dashboard Board"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, default="Focus Pharma Command Center", tracking=True)
    date_from = fields.Date(default=lambda self: fields.Date.context_today(self) - relativedelta(days=30), required=True, tracking=True)
    date_to = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    line_ids = fields.One2many("focus.dashboard.tile", "board_id")
    state = fields.Selection([("draft", "Draft"), ("refreshed", "Refreshed"), ("locked", "Locked")], default="draft", tracking=True)

    def action_refresh(self):
        for board in self:
            board.line_ids.unlink()
            for values in board._collect_tile_values():
                values["board_id"] = board.id
                self.env["focus.dashboard.tile"].create(values)
            board.state = "refreshed"

    def action_lock(self):
        self.write({"state": "locked"})

    def _collect_tile_values(self):
        self.ensure_one()
        start_dt = fields.Datetime.to_datetime(self.date_from)
        end_dt = fields.Datetime.to_datetime(self.date_to) + relativedelta(hours=23, minutes=59, seconds=59)
        sale_orders = self.env["sale.order"].sudo().search([("date_order", ">=", start_dt), ("date_order", "<=", end_dt), ("state", "in", ["sale", "done"])])
        pos_orders = self.env["pos.order"].sudo().search([("date_order", ">=", start_dt), ("date_order", "<=", end_dt), ("state", "in", ["paid", "done", "invoiced"])])
        quants = self.env["stock.quant"].sudo().search([("quantity", ">", 0)])
        expiring_lots = self.env["stock.lot"].sudo().search_count([("expiration_date", "!=", False), ("expiration_date", "<=", fields.Datetime.now() + relativedelta(days=60))])
        claims = self.env["focus.insurance.claim"].sudo().search([("service_date", ">=", self.date_from), ("service_date", "<=", self.date_to)])
        purchase_orders = self.env["purchase.order"].sudo().search([("date_order", ">=", start_dt), ("date_order", "<=", end_dt)])
        scorecards = self.env["focus.kpi.scorecard"].sudo().search([])
        return [
            self._tile("sales", "Sales Orders", len(sale_orders), sum(sale_orders.mapped("amount_total")), "Confirmed sales in the selected period."),
            self._tile("pos", "POS Sales", len(pos_orders), sum(pos_orders.mapped("amount_total")), "Paid POS orders in the selected period."),
            self._tile("inventory", "Inventory Value", len(quants), sum(quant.quantity * quant.product_id.standard_price for quant in quants), "Current positive stock value."),
            self._tile("expiry", "Near Expiry Lots", expiring_lots, 0.0, "Lots expiring within 60 days."),
            self._tile("insurance", "Insurance Claims", len(claims), sum(claims.mapped("insurer_amount")), "Insurer share for claims in the period."),
            self._tile("purchase", "Purchase Orders", len(purchase_orders), sum(purchase_orders.mapped("amount_total")), "Purchase order spend in the period."),
            self._tile("kpi", "KPI Scorecards", len(scorecards), sum(scorecards.mapped("final_score")) / len(scorecards) if scorecards else 0.0, "Average KPI score across active scorecards."),
        ]

    def _tile(self, tile_type, name, count, amount, note):
        return {
            "tile_type": tile_type,
            "name": name,
            "count_value": count,
            "amount_value": amount,
            "note": note,
        }


class FocusDashboardTile(models.Model):
    _name = "focus.dashboard.tile"
    _description = "Focus Dashboard Tile"
    _order = "sequence, name"

    board_id = fields.Many2one("focus.dashboard.board", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    tile_type = fields.Selection(
        [("sales", "Sales"), ("pos", "POS"), ("inventory", "Inventory"), ("expiry", "Expiry"), ("insurance", "Insurance"), ("purchase", "Purchase"), ("kpi", "KPI")],
        required=True,
    )
    name = fields.Char(required=True)
    count_value = fields.Float()
    amount_value = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    note = fields.Text()