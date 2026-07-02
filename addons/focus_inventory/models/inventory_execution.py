from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class FocusInternalTransfer(models.Model):
    _name = "focus.internal.transfer"
    _description = "Focus Internal Transfer"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    source_location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    destination_location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    line_ids = fields.One2many("focus.internal.transfer.line", "transfer_id")
    picking_id = fields.Many2one("stock.picking", readonly=True, copy=False)
    state = fields.Selection([("draft", "Draft"), ("submitted", "Submitted"), ("picking", "Picking Created"), ("done", "Done"), ("cancel", "Cancelled")], default="draft", tracking=True)
    reason = fields.Text(required=True)

    @api.constrains("source_location_id", "destination_location_id")
    def _check_locations(self):
        for transfer in self:
            if transfer.source_location_id == transfer.destination_location_id:
                raise ValidationError("Source and destination locations must be different.")

    def action_submit(self):
        self.write({"state": "submitted"})

    def action_create_picking(self):
        Picking = self.env["stock.picking"]
        Move = self.env["stock.move"]
        picking_type = self.env["stock.picking.type"].search([("code", "=", "internal"), ("company_id", "in", [False, self.env.company.id])], limit=1)
        if not picking_type:
            raise UserError("Internal picking type is not configured.")
        for transfer in self:
            if not transfer.line_ids:
                raise UserError("Add at least one transfer line.")
            picking = Picking.create({
                "picking_type_id": picking_type.id,
                "location_id": transfer.source_location_id.id,
                "location_dest_id": transfer.destination_location_id.id,
                "origin": transfer.name,
                "company_id": transfer.company_id.id,
            })
            for line in transfer.line_ids:
                Move.create({
                    "name": line.product_id.display_name,
                    "product_id": line.product_id.id,
                    "product_uom_qty": line.quantity,
                    "product_uom": line.product_id.uom_id.id,
                    "picking_id": picking.id,
                    "location_id": transfer.source_location_id.id,
                    "location_dest_id": transfer.destination_location_id.id,
                    "company_id": transfer.company_id.id,
                })
            picking.action_confirm()
            transfer.write({"picking_id": picking.id, "state": "picking"})

    def action_cancel(self):
        self.write({"state": "cancel"})


class FocusInternalTransferLine(models.Model):
    _name = "focus.internal.transfer.line"
    _description = "Focus Internal Transfer Line"

    transfer_id = fields.Many2one("focus.internal.transfer", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True)
    quantity = fields.Float(required=True, default=1.0)
    lot_id = fields.Many2one("stock.lot")

    @api.constrains("quantity")
    def _check_quantity(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError("Transfer quantity must be greater than zero.")


class FocusPhysicalCount(models.Model):
    _name = "focus.physical.count"
    _description = "Focus Physical Count"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name desc"

    name = fields.Char(default="New", required=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    line_ids = fields.One2many("focus.physical.count.line", "count_id")
    variance_value = fields.Monetary(compute="_compute_variance_value", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("counted", "Counted"), ("approved", "Approved"), ("applied", "Applied")], default="draft", tracking=True)

    @api.depends("line_ids.variance_value")
    def _compute_variance_value(self):
        for count in self:
            count.variance_value = sum(count.line_ids.mapped("variance_value"))

    def action_load_stock(self):
        Quant = self.env["stock.quant"]
        for count in self:
            count.line_ids.unlink()
            quants = Quant.search([("location_id", "child_of", count.location_id.id), ("quantity", "!=", 0)])
            count.line_ids = [(0, 0, {
                "product_id": quant.product_id.id,
                "lot_id": quant.lot_id.id,
                "theoretical_qty": quant.quantity,
                "counted_qty": quant.quantity,
            }) for quant in quants]

    def action_mark_counted(self):
        self.write({"state": "counted"})

    def action_approve(self):
        self.write({"state": "approved"})


class FocusPhysicalCountLine(models.Model):
    _name = "focus.physical.count.line"
    _description = "Focus Physical Count Line"

    count_id = fields.Many2one("focus.physical.count", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True)
    lot_id = fields.Many2one("stock.lot")
    theoretical_qty = fields.Float(readonly=True)
    counted_qty = fields.Float()
    variance_qty = fields.Float(compute="_compute_variance", store=True)
    variance_value = fields.Monetary(compute="_compute_variance", currency_field="currency_id", store=True)
    currency_id = fields.Many2one(related="count_id.currency_id")

    @api.depends("theoretical_qty", "counted_qty", "product_id.standard_price")
    def _compute_variance(self):
        for line in self:
            line.variance_qty = line.counted_qty - line.theoretical_qty
            line.variance_value = line.variance_qty * line.product_id.standard_price


class FocusInventoryWriteoff(models.Model):
    _name = "focus.inventory.writeoff"
    _description = "Focus Inventory Write-Off"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", required=True, tracking=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    lot_id = fields.Many2one("stock.lot", tracking=True)
    location_id = fields.Many2one("stock.location", required=True, domain=[("usage", "=", "internal")], tracking=True)
    quantity = fields.Float(required=True, default=1.0, tracking=True)
    reason = fields.Selection([("expired", "Expired"), ("damaged", "Damaged"), ("lost", "Lost"), ("quality", "Quality")], required=True, tracking=True)
    value = fields.Monetary(compute="_compute_value", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    scrap_id = fields.Many2one("stock.scrap", readonly=True, copy=False)
    state = fields.Selection([("draft", "Draft"), ("approved", "Approved"), ("scrap", "Scrap Created"), ("rejected", "Rejected")], default="draft", tracking=True)

    @api.depends("quantity", "product_id.standard_price")
    def _compute_value(self):
        for writeoff in self:
            writeoff.value = writeoff.quantity * writeoff.product_id.standard_price

    def action_approve(self):
        self.write({"state": "approved"})

    def action_create_scrap(self):
        Scrap = self.env["stock.scrap"]
        for writeoff in self:
            if writeoff.state != "approved":
                raise UserError("Approve the write-off before creating scrap.")
            scrap = Scrap.create({
                "product_id": writeoff.product_id.id,
                "lot_id": writeoff.lot_id.id,
                "scrap_qty": writeoff.quantity,
                "product_uom_id": writeoff.product_id.uom_id.id,
                "location_id": writeoff.location_id.id,
                "origin": writeoff.name,
            })
            writeoff.write({"scrap_id": scrap.id, "state": "scrap"})

    def action_reject(self):
        self.write({"state": "rejected"})


class FocusInventorySnapshot(models.Model):
    _name = "focus.inventory.snapshot"
    _description = "Focus Inventory Snapshot"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name desc"

    name = fields.Char(default="New", required=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    location_id = fields.Many2one("stock.location", domain=[("usage", "=", "internal")], tracking=True)
    line_ids = fields.One2many("focus.inventory.snapshot.line", "snapshot_id")
    total_quantity = fields.Float(compute="_compute_totals", store=True)
    total_value = fields.Monetary(compute="_compute_totals", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("locked", "Locked")], default="draft", tracking=True)

    @api.depends("line_ids.quantity", "line_ids.value")
    def _compute_totals(self):
        for snapshot in self:
            snapshot.total_quantity = sum(snapshot.line_ids.mapped("quantity"))
            snapshot.total_value = sum(snapshot.line_ids.mapped("value"))

    def action_generate(self):
        Quant = self.env["stock.quant"]
        for snapshot in self:
            snapshot.line_ids.unlink()
            domain = [("quantity", "!=", 0)]
            if snapshot.location_id:
                domain.append(("location_id", "child_of", snapshot.location_id.id))
            quants = Quant.search(domain)
            snapshot.line_ids = [(0, 0, {
                "product_id": quant.product_id.id,
                "location_id": quant.location_id.id,
                "lot_id": quant.lot_id.id,
                "quantity": quant.quantity,
                "value": quant.quantity * quant.product_id.standard_price,
            }) for quant in quants]
            snapshot.state = "generated"

    def action_lock(self):
        self.write({"state": "locked"})

    @api.model
    def cron_generate_monthly_snapshot(self):
        today = fields.Date.context_today(self)
        name = "Month Snapshot %s" % today.strftime("%Y-%m")
        snapshot = self.search([("name", "=", name), ("date", "=", today)], limit=1)
        if not snapshot:
            snapshot = self.create({"name": name, "date": today})
        snapshot.action_generate()
        snapshot.action_lock()
        return snapshot


class FocusInventorySnapshotLine(models.Model):
    _name = "focus.inventory.snapshot.line"
    _description = "Focus Inventory Snapshot Line"

    snapshot_id = fields.Many2one("focus.inventory.snapshot", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True)
    location_id = fields.Many2one("stock.location", required=True)
    lot_id = fields.Many2one("stock.lot")
    quantity = fields.Float()
    value = fields.Monetary(currency_field="currency_id")
    currency_id = fields.Many2one(related="snapshot_id.currency_id")