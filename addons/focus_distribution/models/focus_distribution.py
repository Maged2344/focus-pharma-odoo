from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class FocusDistributionRoute(models.Model):
    _name = "focus.distribution.route"
    _description = "Focus Distribution Route"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, name"

    name = fields.Char(required=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    driver_id = fields.Many2one("res.users", required=True, tracking=True)
    vehicle_id = fields.Many2one("fleet.vehicle", tracking=True)
    warehouse_id = fields.Many2one("stock.warehouse", tracking=True)
    stop_ids = fields.One2many("focus.distribution.stop", "route_id")
    on_time_percent = fields.Float(compute="_compute_score", store=True)
    average_rating = fields.Float(compute="_compute_score", store=True)
    overdue_stop_count = fields.Integer(compute="_compute_score", store=True)
    rating_request_count = fields.Integer(compute="_compute_score", store=True)
    scorecard_id = fields.Integer(string="Scorecard ID", readonly=True, copy=False)
    state = fields.Selection(
        [("draft", "Draft"), ("in_progress", "In Progress"), ("done", "Done"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )

    @api.depends("stop_ids.on_time", "stop_ids.rating", "stop_ids.sla_state", "stop_ids.rating_request_state")
    def _compute_score(self):
        for route in self:
            stops = route.stop_ids
            route.on_time_percent = (len(stops.filtered("on_time")) / len(stops) * 100.0) if stops else 0.0
            rated = stops.filtered("rating")
            route.average_rating = sum(rated.mapped("rating")) / len(rated) if rated else 0.0
            route.overdue_stop_count = len(stops.filtered(lambda stop: stop.sla_state == "overdue"))
            route.rating_request_count = len(stops.filtered(lambda stop: stop.rating_request_state == "queued"))

    def action_start(self):
        self.write({"state": "in_progress"})

    def action_done(self):
        self.write({"state": "done"})

    def action_cancel(self):
        self.write({"state": "cancelled"})

    def action_check_sla(self):
        now = fields.Datetime.now()
        for route in self:
            overdue_stops = route.stop_ids.filtered(lambda stop: stop.state == "pending" and stop.planned_arrival and stop.planned_arrival < now)
            overdue_stops.write({"sla_state": "overdue"})
            for stop in overdue_stops:
                stop.activity_schedule(
                    "mail.mail_activity_data_todo",
                    summary="Delivery SLA overdue",
                    note="Delivery stop is overdue and needs escalation.",
                    user_id=route.driver_id.id,
                )

    def action_send_rating_requests(self):
        provider = self.env["focus.notification.provider"].sudo().search([("channel", "=", "whatsapp"), ("active", "=", True)], limit=1)
        for route in self:
            for stop in route.stop_ids.filtered(lambda item: item.state == "delivered" and item.rating_request_state in ("pending", "failed")):
                recipient = stop.partner_id.mobile or stop.partner_id.phone
                if not provider or not recipient:
                    stop.rating_request_state = "failed"
                    continue
                message = self.env["focus.notification.message"].sudo().create({
                    "name": "Delivery Rating Request",
                    "provider_id": provider.id,
                    "recipient": recipient,
                    "subject": "Focus Pharma delivery rating",
                    "body": "Please rate your Focus Pharma delivery from 1 to 5.",
                    "related_model": stop._name,
                    "related_id": stop.id,
                })
                message.action_queue()
                stop.write({"rating_request_state": "queued", "rating_request_id": message.id})

    def action_generate_driver_scorecard(self):
        Scorecard = self.env["focus.kpi.scorecard"]
        for route in self:
            if route.scorecard_id:
                continue
            scorecard = Scorecard.create({
                "name": f"Driver Scorecard - {route.name}",
                "role": "driver",
                "user_id": route.driver_id.id,
                "period_from": route.date,
                "period_to": route.date,
                "line_ids": [
                    (0, 0, {"name": "On-time delivery", "metric_type": "delivery", "target_value": 95.0, "actual_value": route.on_time_percent, "weight": 2.0}),
                    (0, 0, {"name": "Customer rating", "metric_type": "delivery", "target_value": 5.0, "actual_value": route.average_rating, "weight": 1.0}),
                    (0, 0, {"name": "SLA compliance", "metric_type": "delivery", "target_value": max(len(route.stop_ids), 1), "actual_value": max(len(route.stop_ids) - route.overdue_stop_count, 0), "weight": 1.0}),
                ],
            })
            route.scorecard_id = scorecard.id


class FocusDistributionStop(models.Model):
    _name = "focus.distribution.stop"
    _description = "Focus Distribution Stop"
    _order = "route_id, sequence"

    route_id = fields.Many2one("focus.distribution.route", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    partner_id = fields.Many2one("res.partner", required=True)
    picking_id = fields.Many2one("stock.picking")
    planned_arrival = fields.Datetime()
    actual_arrival = fields.Datetime()
    on_time = fields.Boolean(compute="_compute_on_time", store=True)
    sla_state = fields.Selection([("on_track", "On Track"), ("overdue", "Overdue"), ("met", "Met"), ("missed", "Missed")], default="on_track")
    rating_request_state = fields.Selection([("pending", "Pending"), ("queued", "Queued"), ("sent", "Sent"), ("failed", "Failed")], default="pending")
    rating_request_id = fields.Many2one("focus.notification.message", readonly=True, copy=False)
    rating = fields.Integer()
    feedback_note = fields.Text()
    issue_photo_url = fields.Char()
    issue_photo = fields.Binary(attachment=True)
    issue_photo_filename = fields.Char()
    return_pickup_id = fields.Many2one("focus.return.pickup", readonly=True, copy=False)
    state = fields.Selection(
        [("pending", "Pending"), ("delivered", "Delivered"), ("failed", "Failed"), ("returned", "Returned")],
        default="pending",
    )

    @api.depends("planned_arrival", "actual_arrival")
    def _compute_on_time(self):
        for stop in self:
            stop.on_time = bool(stop.planned_arrival and stop.actual_arrival and stop.actual_arrival <= stop.planned_arrival)

    @api.constrains("rating")
    def _check_rating(self):
        for stop in self:
            if stop.rating and (stop.rating < 1 or stop.rating > 5):
                raise ValidationError("Delivery rating must be between 1 and 5.")

    def action_delivered(self):
        now = fields.Datetime.now()
        for stop in self:
            stop.write({"state": "delivered", "actual_arrival": now, "sla_state": "met" if not stop.planned_arrival or now <= stop.planned_arrival else "missed"})

    def action_failed(self):
        self.write({"state": "failed", "actual_arrival": fields.Datetime.now(), "sla_state": "missed"})

    def action_create_return_pickup(self):
        for stop in self:
            if stop.return_pickup_id:
                continue
            pickup = self.env["focus.return.pickup"].create({
                "partner_id": stop.partner_id.id,
                "picking_id": stop.picking_id.id,
                "driver_id": stop.route_id.driver_id.id,
                "vehicle_id": stop.route_id.vehicle_id.id,
                "scheduled_date": fields.Datetime.now(),
                "reason": stop.feedback_note or "Delivery return requested.",
                "state": "scheduled",
            })
            stop.write({"return_pickup_id": pickup.id, "state": "returned", "actual_arrival": fields.Datetime.now()})


class FocusDeliveryFeedback(models.Model):
    _name = "focus.delivery.feedback"
    _description = "Focus Delivery Feedback"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    stop_id = fields.Many2one("focus.distribution.stop", required=True, tracking=True)
    partner_id = fields.Many2one(related="stop_id.partner_id", store=True, readonly=True)
    rating = fields.Integer(required=True, tracking=True)
    note = fields.Text(tracking=True)
    issue_photo_url = fields.Char(tracking=True)
    issue_photo = fields.Binary(attachment=True, tracking=True)
    issue_photo_filename = fields.Char(tracking=True)
    crm_event_id = fields.Many2one("focus.crm.event", readonly=True, copy=False)
    state = fields.Selection(
        [("new", "New"), ("case_created", "Case Created"), ("closed", "Closed")],
        default="new",
        tracking=True,
    )

    @api.constrains("rating")
    def _check_rating(self):
        for feedback in self:
            if feedback.rating < 1 or feedback.rating > 5:
                raise ValidationError("Feedback rating must be between 1 and 5.")

    def action_create_crm_event(self):
        Event = self.env["focus.crm.event"]
        for feedback in self:
            if feedback.crm_event_id:
                continue
            feedback.crm_event_id = Event.create({
                "partner_id": feedback.partner_id.id,
                "event_type": "rating",
                "related_model": feedback._name,
                "related_id": feedback.id,
                "note": feedback.note,
            })
            feedback.state = "case_created"

    def action_close(self):
        self.write({"state": "closed"})


class FocusReturnPickup(models.Model):
    _name = "focus.return.pickup"
    _description = "Focus Return Pickup"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "scheduled_date desc, id desc"

    partner_id = fields.Many2one("res.partner", required=True, tracking=True)
    sale_order_id = fields.Many2one("sale.order", tracking=True)
    picking_id = fields.Many2one("stock.picking", tracking=True)
    driver_id = fields.Many2one("res.users", tracking=True)
    vehicle_id = fields.Many2one("fleet.vehicle", tracking=True)
    scheduled_date = fields.Datetime(required=True, tracking=True)
    reason = fields.Text(required=True, tracking=True)
    credit_note_id = fields.Many2one("account.move", readonly=True, copy=False)
    state = fields.Selection(
        [("draft", "Draft"), ("scheduled", "Scheduled"), ("picked", "Picked"), ("credited", "Credited"), ("cancelled", "Cancelled")],
        default="draft",
        tracking=True,
    )

    def action_schedule(self):
        self.write({"state": "scheduled"})

    def action_picked(self):
        self.write({"state": "picked"})

    def action_mark_credited(self):
        self.write({"state": "credited"})

    def action_create_credit_note(self):
        Move = self.env["account.move"]
        for pickup in self:
            if pickup.credit_note_id:
                continue
            if not pickup.sale_order_id:
                raise UserError("A sale order is required to create a credit note.")
            lines = []
            for order_line in pickup.sale_order_id.order_line.filtered(lambda line: not line.display_type):
                lines.append((0, 0, {
                    "product_id": order_line.product_id.id,
                    "name": order_line.name,
                    "quantity": order_line.product_uom_qty,
                    "price_unit": order_line.price_unit,
                    "tax_ids": [(6, 0, order_line.tax_id.ids)],
                }))
            if not lines:
                raise UserError("The sale order has no invoiceable lines for a credit note.")
            credit_note = Move.create({
                "move_type": "out_refund",
                "partner_id": pickup.partner_id.id,
                "invoice_origin": pickup.sale_order_id.name,
                "invoice_line_ids": lines,
            })
            pickup.write({"credit_note_id": credit_note.id, "state": "credited"})

    def action_cancel(self):
        self.write({"state": "cancelled"})


class StockPicking(models.Model):
    _inherit = "stock.picking"

    focus_route_id = fields.Many2one("focus.distribution.route")
    focus_driver_id = fields.Many2one("res.users")
    focus_vehicle_id = fields.Many2one("fleet.vehicle")
    focus_delivery_rating = fields.Integer()