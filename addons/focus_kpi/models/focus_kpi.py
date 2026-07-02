from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FocusKpiScorecard(models.Model):
    _name = "focus.kpi.scorecard"
    _description = "Focus KPI Scorecard"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "period_from desc, role, user_id"

    name = fields.Char(required=True, tracking=True)
    role = fields.Selection(
        [
            ("pharmacist", "Pharmacist"),
            ("branch", "Branch"),
            ("driver", "Driver"),
            ("warehouse", "Warehouse"),
            ("distribution", "Distribution"),
            ("purchasing", "Purchasing"),
            ("b2b_sales", "B2B Sales Rep"),
            ("collector", "Collector"),
            ("management", "Management"),
        ],
        required=True,
        tracking=True,
    )
    user_id = fields.Many2one("res.users", tracking=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    period_from = fields.Date(required=True, tracking=True)
    period_to = fields.Date(required=True, tracking=True)
    line_ids = fields.One2many("focus.kpi.line", "scorecard_id")
    weighted_score = fields.Float(compute="_compute_weighted_score", store=True, tracking=True)
    manager_score = fields.Float(tracking=True)
    final_score = fields.Float(compute="_compute_weighted_score", store=True, tracking=True)
    state = fields.Selection([("draft", "Draft"), ("confirmed", "Confirmed"), ("locked", "Locked")], default="draft", tracking=True)

    @api.depends("line_ids.weight", "line_ids.score", "manager_score")
    def _compute_weighted_score(self):
        for scorecard in self:
            total_weight = sum(scorecard.line_ids.mapped("weight"))
            scorecard.weighted_score = sum(line.score * line.weight for line in scorecard.line_ids) / total_weight if total_weight else 0.0
            scorecard.final_score = scorecard.weighted_score + scorecard.manager_score

    @api.constrains("period_from", "period_to", "manager_score")
    def _check_scorecard_values(self):
        for scorecard in self:
            if scorecard.period_to < scorecard.period_from:
                raise ValidationError("KPI period end cannot be before start.")
            if scorecard.manager_score < -100 or scorecard.manager_score > 100:
                raise ValidationError("Manager score must be between -100 and 100.")

    def action_confirm(self):
        self.write({"state": "confirmed"})

    def action_lock(self):
        self.write({"state": "locked"})


class FocusKpiLine(models.Model):
    _name = "focus.kpi.line"
    _description = "Focus KPI Line"
    _order = "scorecard_id, sequence, name"

    scorecard_id = fields.Many2one("focus.kpi.scorecard", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    metric_type = fields.Selection(
        [
            ("sales", "Sales"),
            ("margin", "Margin"),
            ("expiry", "Expiry"),
            ("collection", "Collection"),
            ("delivery", "Delivery"),
            ("purchase", "Purchase"),
            ("inventory", "Inventory"),
            ("manual", "Manual"),
        ],
        default="manual",
        required=True,
    )
    target_value = fields.Float(required=True)
    actual_value = fields.Float(required=True)
    weight = fields.Float(default=1.0, required=True)
    score = fields.Float(compute="_compute_score", store=True)
    report_metric_id = fields.Many2one("focus.report.metric")
    note = fields.Text()

    @api.depends("target_value", "actual_value")
    def _compute_score(self):
        for line in self:
            if not line.target_value:
                line.score = 0.0
            else:
                line.score = min((line.actual_value / line.target_value) * 100.0, 150.0)

    @api.constrains("weight", "target_value", "actual_value")
    def _check_line_values(self):
        for line in self:
            if line.weight <= 0:
                raise ValidationError("KPI line weight must be greater than zero.")
            if line.target_value < 0 or line.actual_value < 0:
                raise ValidationError("KPI target and actual values cannot be negative.")