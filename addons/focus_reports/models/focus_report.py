import base64
import html
import io
import zipfile

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


FOCUS_REPORT_TYPES = [
    ("sales_profit", "Sales and Profit"),
    ("insurance_collection", "Insurance Collection"),
    ("inventory_value", "Inventory Value"),
    ("purchase_spend", "Purchase Spend"),
    ("b2b_aging", "B2B Aging"),
    ("distribution_rating", "Distribution Rating"),
]


class FocusReportSnapshot(models.Model):
    _name = "focus.report.snapshot"
    _description = "Focus Report Snapshot"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_from desc, name"

    name = fields.Char(required=True, tracking=True)
    report_type = fields.Selection(
        FOCUS_REPORT_TYPES,
        required=True,
        tracking=True,
    )
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(required=True, tracking=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    line_ids = fields.One2many("focus.report.metric", "snapshot_id")
    total_amount = fields.Monetary(compute="_compute_total_amount", currency_field="currency_id", store=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id, required=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("closed", "Closed")], default="draft", tracking=True)

    @api.depends("line_ids.amount")
    def _compute_total_amount(self):
        for snapshot in self:
            snapshot.total_amount = sum(snapshot.line_ids.mapped("amount"))

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for snapshot in self:
            if snapshot.date_to < snapshot.date_from:
                raise ValidationError("Report end date cannot be before start date.")

    def action_generate(self):
        for snapshot in self:
            snapshot.line_ids.unlink()
            generator = getattr(snapshot, "_generate_%s" % snapshot.report_type)
            generator()
            snapshot.state = "generated"

    def _create_metric(self, name, amount=0.0, quantity=0.0, partner=False, product=False, category=False, user=False, route=False):
        self.env["focus.report.metric"].create({
            "snapshot_id": self.id,
            "name": name,
            "amount": amount,
            "quantity": quantity,
            "partner_id": partner.id if partner else False,
            "product_id": product.id if product else False,
            "product_category_id": category.id if category else False,
            "user_id": user.id if user else False,
            "route_id": route.id if route else False,
        })

    def _generate_sales_profit(self):
        orders = self.env["sale.order"].search([
            ("state", "in", ["sale", "done"]),
            ("date_order", ">=", fields.Datetime.to_datetime(self.date_from)),
            ("date_order", "<=", fields.Datetime.to_datetime(self.date_to)),
        ])
        self._create_metric("Total Sales", amount=sum(orders.mapped("amount_total")), quantity=len(orders))

    def _generate_insurance_collection(self):
        claims = self.env["focus.insurance.claim"].search([
            ("service_date", ">=", self.date_from),
            ("service_date", "<=", self.date_to),
        ])
        self._create_metric("Insurer Claim Value", amount=sum(claims.mapped("insurer_amount")), quantity=len(claims))
        self._create_metric("Rejected Claims", amount=sum(claims.filtered(lambda claim: claim.state == "rejected").mapped("insurer_amount")))

    def _generate_inventory_value(self):
        quants = self.env["stock.quant"].search([("location_id.usage", "=", "internal"), ("quantity", ">", 0)])
        self._create_metric("Inventory Units", quantity=sum(quants.mapped("quantity")))
        self._create_metric("Inventory Cost Value", amount=sum(quant.quantity * quant.product_id.standard_price for quant in quants))

    def _generate_purchase_spend(self):
        orders = self.env["purchase.order"].search([
            ("state", "in", ["purchase", "done"]),
            ("date_order", ">=", fields.Datetime.to_datetime(self.date_from)),
            ("date_order", "<=", fields.Datetime.to_datetime(self.date_to)),
        ])
        self._create_metric("Purchase Spend", amount=sum(orders.mapped("amount_total")), quantity=len(orders))
        self._create_metric("Price Variance", amount=sum(orders.mapped("focus_price_variance_total")))

    def _generate_b2b_aging(self):
        customers = self.env["focus.wholesale.customer"].search([])
        self._create_metric("B2B Exposure", amount=sum(customers.mapped("credit_exposure")), quantity=len(customers))
        self._create_metric("B2B Overdue", amount=sum(customers.mapped("overdue_amount")))

    def _generate_distribution_rating(self):
        routes = self.env["focus.distribution.route"].search([("date", ">=", self.date_from), ("date", "<=", self.date_to)])
        average_rating = sum(routes.mapped("average_rating")) / len(routes) if routes else 0.0
        self._create_metric("Average Route Rating", quantity=average_rating)
        self._create_metric("Routes", quantity=len(routes))

    def action_close(self):
        self.write({"state": "closed"})


class FocusReportExport(models.Model):
    _name = "focus.report.export"
    _description = "Focus Report Export"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(default="New", required=True, tracking=True)
    snapshot_id = fields.Many2one("focus.report.snapshot", required=True, tracking=True)
    export_format = fields.Selection([("csv", "CSV"), ("excel", "Native XLSX"), ("pdf", "PDF")], default="csv", required=True, tracking=True)
    rtl_layout = fields.Boolean(string="Arabic RTL Layout")
    export_payload = fields.Text(readonly=True)
    attachment_id = fields.Many2one("ir.attachment", readonly=True, copy=False)
    attachment_filename = fields.Char(readonly=True, copy=False)
    delivery_message_id = fields.Many2one("focus.notification.message", readonly=True, copy=False)
    generated_by_id = fields.Many2one("res.users", default=lambda self: self.env.user, readonly=True)
    generated_at = fields.Datetime(readonly=True)
    state = fields.Selection([("draft", "Draft"), ("generated", "Generated"), ("queued", "Queued"), ("delivered", "Delivered")], default="draft", tracking=True)

    def action_generate(self):
        for export in self:
            payload, filename, mimetype = export._render_payload()
            attachment_data = payload if isinstance(payload, bytes) else payload.encode("utf-8")
            preview_payload = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) and mimetype == "text/html" else payload
            attachment = self.env["ir.attachment"].sudo().create({
                "name": filename,
                "datas": base64.b64encode(attachment_data),
                "res_model": export._name,
                "res_id": export.id,
                "mimetype": mimetype,
            })
            export.write({
                "export_payload": preview_payload if isinstance(preview_payload, str) else "Native XLSX attachment generated.",
                "attachment_id": attachment.id,
                "attachment_filename": filename,
                "generated_at": fields.Datetime.now(),
                "state": "generated",
            })

    def _csv_rows(self):
        self.ensure_one()
        rows = ["Metric,Amount,Quantity,Partner,Product,Category,User,Route"]
        for line in self.snapshot_id.line_ids:
            rows.append('"%s",%.2f,%.2f,"%s","%s","%s","%s","%s"' % (
                (line.name or "").replace('"', "'"),
                line.amount or 0.0,
                line.quantity or 0.0,
                line.partner_id.display_name or "",
                line.product_id.display_name or "",
                line.product_category_id.display_name or "",
                line.user_id.display_name or "",
                line.route_id.display_name or "",
            ))
        return rows

    def _tabular_rows(self):
        self.ensure_one()
        rows = [["Metric", "Amount", "Quantity", "Partner", "Product", "Category", "User", "Route"]]
        for line in self.snapshot_id.line_ids:
            rows.append([
                line.name or "",
                line.amount or 0.0,
                line.quantity or 0.0,
                line.partner_id.display_name or "",
                line.product_id.display_name or "",
                line.product_category_id.display_name or "",
                line.user_id.display_name or "",
                line.route_id.display_name or "",
            ])
        return rows

    def _render_xlsx_payload(self):
        self.ensure_one()
        rows_xml = []
        for row_index, row in enumerate(self._tabular_rows(), 1):
            cells = []
            for column_index, value in enumerate(row, 1):
                cell_ref = "%s%s" % (self._xlsx_column_name(column_index), row_index)
                if isinstance(value, (int, float)):
                    cells.append('<c r="%s"><v>%s</v></c>' % (cell_ref, value))
                else:
                    cells.append('<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (cell_ref, html.escape(str(value))))
            rows_xml.append('<row r="%s">%s</row>' % (row_index, "".join(cells)))
        worksheet = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>%s</sheetData></worksheet>' % "".join(rows_xml)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
            archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
            archive.writestr("xl/worksheets/sheet1.xml", worksheet)
        return output.getvalue()

    def _xlsx_column_name(self, index):
        name = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            name = chr(65 + remainder) + name
        return name

    def _render_pdf_payload(self):
        self.ensure_one()
        report_model = self.env["ir.actions.report"].sudo()
        try:
            pdf_content, _content_type = report_model._render_qweb_pdf("focus_reports.report_focus_report_snapshot_pdf", [self.snapshot_id.id])
            return pdf_content, "application/pdf"
        except Exception:
            payload, _filename, mimetype = self._render_html_payload()
            return payload.encode("utf-8"), mimetype

    def _render_html_payload(self):
        self.ensure_one()
        direction = "rtl" if self.rtl_layout else "ltr"
        rows = "".join(
            "<tr><td>%s</td><td>%.2f</td><td>%.2f</td></tr>" % (html.escape(line.name or ""), line.amount or 0.0, line.quantity or 0.0)
            for line in self.snapshot_id.line_ids
        )
        payload = """
<!doctype html>
<html dir="%s"><head><meta charset="utf-8"><style>body{font-family:Arial,sans-serif}table{width:100%%;border-collapse:collapse}td,th{border:1px solid #999;padding:6px}</style></head>
<body><h1>%s</h1><p>%s - %s</p><table><thead><tr><th>Metric</th><th>Amount</th><th>Quantity</th></tr></thead><tbody>%s</tbody></table></body></html>
""" % (direction, html.escape(self.snapshot_id.name), self.snapshot_id.date_from, self.snapshot_id.date_to, rows)
        return payload, "report.html", "text/html"

    def _render_payload(self):
        self.ensure_one()
        base_name = (self.name or self.snapshot_id.name or "focus-report").replace("/", "-")
        if self.export_format == "excel":
            return self._render_xlsx_payload(), f"{base_name}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if self.export_format == "pdf":
            payload, mimetype = self._render_pdf_payload()
            extension = "pdf" if mimetype == "application/pdf" else "html"
            return payload, f"{base_name}.{extension}", mimetype
        return "\n".join(self._csv_rows()), f"{base_name}.csv", "text/csv"

    def action_queue_delivery(self):
        provider = self.env["focus.notification.provider"].sudo().search([("channel", "=", "email"), ("active", "=", True)], limit=1)
        if not provider:
            raise ValidationError("Configure an active email notification provider before queuing report delivery.")
        for export in self:
            if not export.attachment_id:
                export.action_generate()
            recipients = export.snapshot_id.schedule_id.recipient_ids or self.env.user.partner_id
            message = self.env["focus.notification.message"].sudo().create({
                "name": "Scheduled Report Delivery",
                "provider_id": provider.id,
                "recipient": ",".join(recipients.mapped("email")),
                "subject": export.name,
                "body": "Report export is ready: %s" % export.attachment_filename,
                "payload_json": export.export_payload,
                "related_model": export._name,
                "related_id": export.id,
            })
            message.action_queue()
            export.write({"delivery_message_id": message.id, "state": "queued"})

    def action_mark_delivered(self):
        self.write({"state": "delivered"})


class FocusReportSchedule(models.Model):
    _name = "focus.report.schedule"
    _description = "Focus Report Schedule"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "next_run_date, name"

    name = fields.Char(required=True, tracking=True)
    report_type = fields.Selection(selection=FOCUS_REPORT_TYPES, required=True, tracking=True)
    frequency = fields.Selection([("daily", "Daily"), ("weekly", "Weekly"), ("monthly", "Monthly")], default="monthly", required=True, tracking=True)
    branch_id = fields.Many2one("focus.branch", tracking=True)
    recipient_ids = fields.Many2many("res.partner", string="Recipients")
    export_format = fields.Selection([("csv", "CSV"), ("excel", "Native XLSX"), ("pdf", "PDF")], default="excel", required=True)
    next_run_date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    last_run_date = fields.Date(readonly=True)
    snapshot_ids = fields.One2many("focus.report.snapshot", "schedule_id")
    active = fields.Boolean(default=True)
    state = fields.Selection([("draft", "Draft"), ("active", "Active"), ("paused", "Paused")], default="draft", tracking=True)

    def action_activate(self):
        self.write({"state": "active", "active": True})

    def action_pause(self):
        self.write({"state": "paused", "active": False})

    def action_run_now(self):
        Export = self.env["focus.report.export"]
        for schedule in self:
            date_to = fields.Date.context_today(schedule)
            date_from = schedule._period_start(date_to)
            snapshot = self.env["focus.report.snapshot"].create({
                "name": "%s %s" % (schedule.name, date_to),
                "report_type": schedule.report_type,
                "date_from": date_from,
                "date_to": date_to,
                "branch_id": schedule.branch_id.id,
                "schedule_id": schedule.id,
            })
            snapshot.action_generate()
            export = Export.create({
                "name": "%s Export" % snapshot.name,
                "snapshot_id": snapshot.id,
                "export_format": schedule.export_format,
            })
            export.action_generate()
            if schedule.recipient_ids:
                export.action_queue_delivery()
            schedule.write({
                "last_run_date": date_to,
                "next_run_date": schedule._next_run_date(date_to),
                "state": "active",
                "active": True,
            })

    def _period_start(self, date_to):
        self.ensure_one()
        if self.frequency == "daily":
            return date_to
        if self.frequency == "weekly":
            return date_to - relativedelta(days=7)
        return date_to - relativedelta(months=1)

    def _next_run_date(self, current_date):
        self.ensure_one()
        if self.frequency == "daily":
            return current_date + relativedelta(days=1)
        if self.frequency == "weekly":
            return current_date + relativedelta(weeks=1)
        return current_date + relativedelta(months=1)

    @api.model
    def cron_run_due_schedules(self):
        today = fields.Date.context_today(self)
        schedules = self.search([("state", "=", "active"), ("active", "=", True), ("next_run_date", "<=", today)])
        schedules.action_run_now()


class FocusReportMetric(models.Model):
    _name = "focus.report.metric"
    _description = "Focus Report Metric"
    _order = "snapshot_id, name"

    snapshot_id = fields.Many2one("focus.report.snapshot", required=True, ondelete="cascade")
    name = fields.Char(required=True)
    amount = fields.Monetary(currency_field="currency_id")
    quantity = fields.Float()
    currency_id = fields.Many2one(related="snapshot_id.currency_id", store=True, readonly=True)
    partner_id = fields.Many2one("res.partner")
    product_id = fields.Many2one("product.product")
    product_category_id = fields.Many2one("product.category")
    user_id = fields.Many2one("res.users")
    route_id = fields.Many2one("focus.distribution.route")


class FocusReportSnapshotScheduleLink(models.Model):
    _inherit = "focus.report.snapshot"

    schedule_id = fields.Many2one("focus.report.schedule", readonly=True, copy=False)