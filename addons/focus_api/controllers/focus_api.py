import json

from odoo import http
from odoo import fields
from odoo.http import request


class FocusApiController(http.Controller):
    def _token_from_headers(self):
        authorization = request.httprequest.headers.get("Authorization", "")
        if authorization.lower().startswith("bearer "):
            return authorization.split(" ", 1)[1].strip()
        return request.httprequest.headers.get("X-Focus-Api-Token")

    def _guard(self, endpoint):
        token_value = self._token_from_headers()
        remote_addr = request.httprequest.remote_addr
        Token = request.env["focus.api.token"].sudo()
        Log = request.env["focus.api.log"].sudo()
        if not token_value:
            Log.create({"endpoint": endpoint, "remote_addr": remote_addr, "status": "invalid_token", "message": "missing bearer token"})
            return {"error": "missing_token"}
        token = Token.search([("token", "=", token_value), ("active", "=", True)], limit=1)
        if not token:
            Log.create({"endpoint": endpoint, "remote_addr": remote_addr, "status": "invalid_token", "message": "invalid token"})
            return {"error": "invalid_token"}
        since = fields.Datetime.subtract(fields.Datetime.now(), hours=1)
        used = Log.search_count([("token_id", "=", token.id), ("request_at", ">=", since), ("status", "=", "ok")])
        if used >= token.rate_limit_per_hour:
            Log.create({"token_id": token.id, "user_id": token.user_id.id, "endpoint": endpoint, "remote_addr": remote_addr, "status": "rate_limited", "message": "hourly limit exceeded"})
            return {"error": "rate_limited"}
        token.write({"last_used_at": fields.Datetime.now()})
        request.focus_api_token = token
        Log.create({"token_id": token.id, "user_id": token.user_id.id, "endpoint": endpoint, "remote_addr": remote_addr, "status": "ok"})
        return None

    def _idempotent_response(self, endpoint, payload):
        token = getattr(request, "focus_api_token", False)
        key = request.httprequest.headers.get("X-Focus-Idempotency-Key")
        if not token or not key:
            return None
        Idempotency = request.env["focus.api.idempotency.key"].sudo()
        fingerprint = Idempotency.fingerprint(payload)
        record = Idempotency.search([("token_id", "=", token.id), ("endpoint", "=", endpoint), ("key", "=", key)], limit=1)
        if not record:
            return None
        if record.request_fingerprint != fingerprint:
            return {"error": "idempotency_key_conflict"}
        return json.loads(record.response_json)

    def _store_idempotent_response(self, endpoint, payload, response):
        token = getattr(request, "focus_api_token", False)
        key = request.httprequest.headers.get("X-Focus-Idempotency-Key")
        if not token or not key:
            return
        Idempotency = request.env["focus.api.idempotency.key"].sudo()
        Idempotency.create({
            "token_id": token.id,
            "endpoint": endpoint,
            "key": key,
            "request_fingerprint": Idempotency.fingerprint(payload),
            "response_json": json.dumps(response, default=str, sort_keys=True),
        })

    @http.route("/focus/api/customer/lookup", type="json", auth="public", methods=["POST"], csrf=False)
    def customer_lookup(self, query):
        blocked = self._guard("customer/lookup")
        if blocked:
            return blocked
        partner = request.env["res.partner"].sudo().focus_lookup_customer(query)
        if not partner:
            return {"found": False}
        return {
            "found": True,
            "id": partner.id,
            "name": partner.display_name,
            "mobile": partner.mobile,
            "phone": partner.phone,
            "national_id": partner.focus_national_id,
            "insurance_card": partner.focus_insurance_card,
            "loyalty_points": partner.focus_loyalty_points,
            "wallet_balance": partner.focus_wallet_balance,
        }

    @http.route("/focus/api/product/search", type="json", auth="public", methods=["POST"], csrf=False)
    def product_search(self, query, limit=20):
        blocked = self._guard("product/search")
        if blocked:
            return blocked
        products = request.env["product.product"].sudo().search([
            "|", "|", "|",
            ("name", "ilike", query),
            ("barcode", "=", query),
            ("default_code", "ilike", query),
            ("product_tmpl_id.focus_arabic_name", "ilike", query),
        ], limit=limit)
        return [{
            "id": product.id,
            "name": product.display_name,
            "barcode": product.barcode,
            "default_code": product.default_code,
            "list_price": product.lst_price,
            "tracking": product.tracking,
            "abc_class": product.product_tmpl_id.focus_abc_class,
        } for product in products]

    @http.route("/focus/api/inventory/stock", type="json", auth="public", methods=["POST"], csrf=False)
    def inventory_stock(self, product_id, location_id=None):
        blocked = self._guard("inventory/stock")
        if blocked:
            return blocked
        domain = [("product_id", "=", product_id), ("quantity", ">", 0)]
        if location_id:
            domain.append(("location_id", "child_of", location_id))
        quants = request.env["stock.quant"].sudo().search(domain)
        return [{
            "location_id": quant.location_id.id,
            "location": quant.location_id.display_name,
            "quantity": quant.quantity,
            "available_quantity": quant.available_quantity,
            "lot_id": quant.lot_id.id,
            "lot": quant.lot_id.name,
            "expiration_date": quant.lot_id.expiration_date,
        } for quant in quants]

    @http.route("/focus/api/insurance/member", type="json", auth="public", methods=["POST"], csrf=False)
    def insurance_member(self, query):
        blocked = self._guard("insurance/member")
        if blocked:
            return blocked
        member = request.env["focus.insurance.member"].sudo().lookup(query)
        if not member:
            return {"found": False}
        return {
            "found": True,
            "id": member.id,
            "customer": member.partner_id.display_name,
            "scheme": member.scheme_id.display_name,
            "company": member.company_id.display_name,
            "card_number": member.card_number,
            "state": member.state,
            "coverage_limit": member.coverage_limit,
            "used_amount": member.used_amount,
            "remaining_amount": member.remaining_amount,
        }

    @http.route("/focus/api/reports/snapshot", type="json", auth="public", methods=["POST"], csrf=False)
    def report_snapshot(self, snapshot_id):
        blocked = self._guard("reports/snapshot")
        if blocked:
            return blocked
        snapshot = request.env["focus.report.snapshot"].sudo().browse(snapshot_id).exists()
        if not snapshot:
            return {"found": False}
        return {
            "found": True,
            "id": snapshot.id,
            "name": snapshot.name,
            "report_type": snapshot.report_type,
            "date_from": snapshot.date_from,
            "date_to": snapshot.date_to,
            "total_amount": snapshot.total_amount,
            "lines": [{"name": line.name, "amount": line.amount, "quantity": line.quantity} for line in snapshot.line_ids],
        }

    @http.route("/focus/api/orders/create", type="json", auth="public", methods=["POST"], csrf=False)
    def order_create(self, partner_id, lines):
        endpoint = "orders/create"
        blocked = self._guard("orders/create")
        if blocked:
            return blocked
        payload = {"partner_id": partner_id, "lines": lines}
        replayed = self._idempotent_response(endpoint, payload)
        if replayed:
            return replayed
        order_lines = []
        for line in lines:
            order_lines.append((0, 0, {
                "product_id": line["product_id"],
                "product_uom_qty": line.get("quantity", 1.0),
                "price_unit": line.get("price_unit"),
            }))
        order = request.env["sale.order"].sudo().create({"partner_id": partner_id, "order_line": order_lines})
        response = {"id": order.id, "name": order.name, "amount_total": order.amount_total, "state": order.state}
        self._store_idempotent_response(endpoint, payload, response)
        return response