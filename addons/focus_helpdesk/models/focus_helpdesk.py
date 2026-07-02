import base64

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FocusHelpdeskTeam(models.Model):
    _name = "focus.helpdesk.team"
    _description = "Focus Helpdesk Team"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    manager_id = fields.Many2one("res.users", tracking=True)
    member_ids = fields.Many2many("res.users", string="Members")
    default_sla_hours = fields.Float(default=24.0, required=True, tracking=True)

    @api.constrains("default_sla_hours")
    def _check_default_sla_hours(self):
        for team in self:
            if team.default_sla_hours <= 0:
                raise ValidationError("Default SLA hours must be greater than zero.")


class FocusHelpdeskTicket(models.Model):
    _name = "focus.helpdesk.ticket"
    _description = "Focus Helpdesk Ticket"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "priority desc, create_date desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    subject = fields.Char(required=True, tracking=True)
    partner_id = fields.Many2one("res.partner", required=True, tracking=True)
    team_id = fields.Many2one("focus.helpdesk.team", tracking=True)
    assigned_user_id = fields.Many2one("res.users", tracking=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    channel = fields.Selection([("phone", "Phone"), ("whatsapp", "WhatsApp"), ("email", "Email"), ("pos", "POS"), ("web", "Web"), ("internal", "Internal")], default="phone", required=True, tracking=True)
    category = fields.Selection([("complaint", "Complaint"), ("insurance", "Insurance"), ("delivery", "Delivery"), ("product", "Product"), ("payment", "Payment"), ("other", "Other")], default="complaint", required=True, tracking=True)
    priority = fields.Selection([("0", "Low"), ("1", "Normal"), ("2", "High"), ("3", "Urgent")], default="1", required=True, tracking=True)
    sale_order_id = fields.Many2one("sale.order", tracking=True)
    invoice_id = fields.Many2one("account.move", tracking=True)
    insurance_claim_id = fields.Many2one("focus.insurance.claim", tracking=True)
    description = fields.Text(required=True, tracking=True)
    resolution = fields.Text(tracking=True)
    sla_deadline = fields.Datetime(tracking=True)
    sla_state = fields.Selection([("on_track", "On Track"), ("warning", "Warning"), ("breached", "Breached"), ("met", "Met")], default="on_track", tracking=True)
    crm_event_id = fields.Many2one("focus.crm.event", readonly=True, copy=False)
    audit_log_id = fields.Many2one("focus.audit.log", readonly=True, copy=False)
    state = fields.Selection([("new", "New"), ("assigned", "Assigned"), ("in_progress", "In Progress"), ("waiting", "Waiting Customer"), ("resolved", "Resolved"), ("closed", "Closed"), ("cancelled", "Cancelled")], default="new", tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = sequence.next_by_code("focus.helpdesk.ticket") or "New"
            if not vals.get("sla_deadline"):
                team = self.env["focus.helpdesk.team"].browse(vals.get("team_id")).exists()
                hours = team.default_sla_hours if team else 24.0
                vals["sla_deadline"] = fields.Datetime.add(fields.Datetime.now(), hours=hours)
        tickets = super().create(vals_list)
        tickets._create_crm_and_audit_events("create")
        return tickets

    def write(self, vals):
        before = {ticket.id: {"state": ticket.state, "assigned_user_id": ticket.assigned_user_id.id, "sla_state": ticket.sla_state} for ticket in self}
        result = super().write(vals)
        if set(vals).intersection({"state", "assigned_user_id", "sla_state", "resolution"}):
            for ticket in self:
                ticket._log_audit("write", before_values=before.get(ticket.id), after_values={"state": ticket.state, "assigned_user_id": ticket.assigned_user_id.id, "sla_state": ticket.sla_state})
        return result

    def _create_crm_and_audit_events(self, action_type):
        Event = self.env["focus.crm.event"].sudo()
        for ticket in self:
            if not ticket.crm_event_id:
                ticket.crm_event_id = Event.create({
                    "partner_id": ticket.partner_id.id,
                    "event_type": "complaint",
                    "related_model": ticket._name,
                    "related_id": ticket.id,
                    "note": ticket.subject,
                }).id
            ticket._log_audit(action_type, after_values={"state": ticket.state, "subject": ticket.subject})

    def _log_audit(self, action_type, before_values=None, after_values=None):
        audit = self.env["focus.audit.log"].sudo().log_action(
            action_type=action_type if action_type in {"create", "write", "unlink", "read", "other"} else "other",
            model_name=self._name,
            record_id=self.id,
            record_display=self.display_name,
            before_values=before_values,
            after_values=after_values,
            reason=self.subject,
        )
        self.sudo().write({"audit_log_id": audit.id}) if not self.audit_log_id else None

    def action_assign_to_me(self):
        self.write({"assigned_user_id": self.env.user.id, "state": "assigned"})

    def action_start(self):
        self.write({"state": "in_progress"})

    def action_waiting_customer(self):
        self.write({"state": "waiting"})

    def action_resolve(self):
        for ticket in self:
            if not ticket.resolution:
                raise ValidationError("Resolution is required before resolving a ticket.")
            ticket.write({"state": "resolved", "sla_state": "met" if ticket.sla_state != "breached" else "breached"})

    def action_close(self):
        self.write({"state": "closed"})

    def action_reopen(self):
        self.write({"state": "in_progress", "sla_state": "on_track"})

    def action_cancel(self):
        self.write({"state": "cancelled"})

    @api.model
    def cron_check_sla(self):
        now = fields.Datetime.now()
        warning_deadline = fields.Datetime.add(now, hours=2)
        warning_tickets = self.search([("state", "not in", ["resolved", "closed", "cancelled"]), ("sla_deadline", "<=", warning_deadline), ("sla_deadline", ">", now), ("sla_state", "=", "on_track")])
        warning_tickets.write({"sla_state": "warning"})
        breached_tickets = self.search([("state", "not in", ["resolved", "closed", "cancelled"]), ("sla_deadline", "<", now), ("sla_state", "!=", "breached")])
        breached_tickets.write({"sla_state": "breached"})
        for ticket in breached_tickets:
            user = ticket.assigned_user_id or ticket.team_id.manager_id or self.env.user
            ticket.activity_schedule("mail.mail_activity_data_todo", summary="Helpdesk SLA breached", note=ticket.subject, user_id=user.id)


class FocusHelpdeskLookup(models.Model):
    _name = "focus.helpdesk.lookup"
    _description = "Focus Helpdesk Operational Lookup"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="Lookup", required=True)
    query = fields.Char(required=True, tracking=True)
    partner_id = fields.Many2one("res.partner", readonly=True)
    sale_order_count = fields.Integer(readonly=True)
    invoice_count = fields.Integer(readonly=True)
    insurance_claim_count = fields.Integer(readonly=True)
    ticket_count = fields.Integer(readonly=True)
    last_sale_order_id = fields.Many2one("sale.order", readonly=True)
    last_invoice_id = fields.Many2one("account.move", readonly=True)
    last_claim_id = fields.Many2one("focus.insurance.claim", readonly=True)
    result_note = fields.Text(readonly=True)
    audit_log_id = fields.Many2one("focus.audit.log", readonly=True, copy=False)

    def action_run_lookup(self):
        for lookup in self:
            partner = self.env["res.partner"].focus_lookup_customer(lookup.query)
            if not partner:
                lookup.write({"result_note": "No matching customer was found.", "partner_id": False})
                continue
            orders = self.env["sale.order"].search([("partner_id", "=", partner.id)], order="date_order desc")
            invoices = self.env["account.move"].search([("partner_id", "=", partner.id), ("move_type", "in", ["out_invoice", "out_refund"])], order="invoice_date desc, id desc")
            claims = self.env["focus.insurance.claim"].search([("partner_id", "=", partner.id)], order="service_date desc, id desc")
            tickets = self.env["focus.helpdesk.ticket"].search([("partner_id", "=", partner.id)], order="create_date desc")
            audit = self.env["focus.audit.log"].sudo().log_action(
                action_type="read",
                model_name=lookup._name,
                record_id=lookup.id,
                record_display=partner.display_name,
                after_values={"query": lookup.query, "partner_id": partner.id},
                reason="Helpdesk operational customer lookup",
            )
            lookup.write({
                "partner_id": partner.id,
                "sale_order_count": len(orders),
                "invoice_count": len(invoices),
                "insurance_claim_count": len(claims),
                "ticket_count": len(tickets),
                "last_sale_order_id": orders[:1].id,
                "last_invoice_id": invoices[:1].id,
                "last_claim_id": claims[:1].id,
                "result_note": "Customer 360 lookup completed.",
                "audit_log_id": audit.id,
            })


class FocusHelpdeskDisputeExport(models.Model):
    _name = "focus.helpdesk.dispute.export"
    _description = "Focus Helpdesk Insurance Dispute Export"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", required=True, tracking=True)
    company_id = fields.Many2one("focus.insurance.company", tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    payload = fields.Text(readonly=True)
    attachment_id = fields.Many2one("ir.attachment", readonly=True, copy=False)
    claim_count = fields.Integer(readonly=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated")], default="draft", tracking=True)

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for export in self:
            if export.date_to < export.date_from:
                raise ValidationError("Date To cannot be before Date From.")

    def action_generate(self):
        Claim = self.env["focus.insurance.claim"]
        for export in self:
            domain = [("state", "=", "rejected"), ("service_date", ">=", export.date_from), ("service_date", "<=", export.date_to)]
            if export.company_id:
                domain.append(("company_id", "=", export.company_id.id))
            claims = Claim.search(domain)
            rows = ["Claim,Customer,Company,Service Date,Insurer Amount,Rejection Reason"]
            for claim in claims:
                rows.append('"%s","%s","%s","%s",%.2f,"%s"' % (
                    claim.name or "",
                    claim.partner_id.display_name or "",
                    claim.company_id.display_name or "",
                    claim.service_date or "",
                    claim.insurer_amount or 0.0,
                    (claim.rejection_reason or "").replace('"', "'"),
                ))
            payload = "\n".join(rows)
            attachment = self.env["ir.attachment"].sudo().create({
                "name": "%s.csv" % (export.name or "insurance-disputes"),
                "datas": base64.b64encode(payload.encode("utf-8")),
                "res_model": export._name,
                "res_id": export.id,
                "mimetype": "text/csv",
            })
            export.write({"payload": payload, "attachment_id": attachment.id, "claim_count": len(claims), "state": "generated"})