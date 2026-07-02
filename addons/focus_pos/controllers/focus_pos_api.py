from odoo import http
from odoo.http import request


class FocusPosApiController(http.Controller):
    @http.route("/focus/pos/offline/bootstrap", type="json", auth="user", methods=["POST"], csrf=False)
    def offline_bootstrap(self, limit=500):
        products = request.env["product.product"].sudo().search([("available_in_pos", "=", True)], limit=limit)
        partners = request.env["res.partner"].sudo().search([("customer_rank", ">", 0)], limit=limit)
        return {
            "products": [{
                "id": product.id,
                "name": product.display_name,
                "barcode": product.barcode,
                "default_code": product.default_code,
                "list_price": product.lst_price,
                "arabic_name": product.product_tmpl_id.focus_arabic_name,
            } for product in products],
            "customers": [{
                "id": partner.id,
                "name": partner.display_name,
                "mobile": partner.mobile,
                "national_id": partner.focus_national_id,
                "insurance_card": partner.focus_insurance_card,
            } for partner in partners],
        }

    @http.route("/focus/pos/insurance/split", type="json", auth="user", methods=["POST"], csrf=False)
    def insurance_split(self, member_id, amount_total):
        member = request.env["focus.insurance.member"].sudo().browse(member_id).exists()
        if not member:
            return {"found": False}
        patient_amount = amount_total * (member.scheme_id.copay_percent / 100.0)
        return {
            "found": True,
            "member_id": member.id,
            "scheme": member.scheme_id.display_name,
            "patient_amount": patient_amount,
            "insurer_amount": amount_total - patient_amount,
        }