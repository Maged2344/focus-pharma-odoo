/** @odoo-module **/

import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";

patch(PosOrder.prototype, {
    serialize() {
        const data = super.serialize(...arguments);
        data.focus_data = {
            insurance_member_id: this.focusInsuranceMember?.id || false,
            override_type: this.focusOverride?.type || false,
            override_reason: this.focusOverride?.reason || false,
            instapay_reference: this.focusInstapayReference || false,
            bank_pos_reference: this.focusBankPosReference || false,
        };
        return data;
    },
});

patch(ProductScreen.prototype, {
    async focusJson(route, params = {}) {
        const response = await fetch(route, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ jsonrpc: "2.0", method: "call", params }),
        });
        const payload = await response.json();
        if (payload.error) {
            throw new Error(payload.error.data?.message || payload.error.message || _t("Request failed"));
        }
        return payload.result;
    },

    async focusLookupInsurance() {
        const query = window.prompt(_t("Insurance card or member number"));
        if (!query) {
            return;
        }
        const member = await this.focusJson("/focus/api/insurance/member", { query });
        if (!member.found) {
            this.notification.add(_t("Insurance member was not found."), { type: "warning" });
            return;
        }
        const order = this.pos.get_order();
        order.focusInsuranceMember = member;
        const amountTotal = order.get_total_with_tax();
        const split = await this.focusJson("/focus/pos/insurance/split", {
            member_id: member.id,
            amount_total: amountTotal,
        });
        order.focusInsuranceSplit = split;
        this.notification.add(
            _t("Insurance: %s, patient %.2f, insurer %.2f").replace("%s", member.customer).replace("%.2f", split.patient_amount.toFixed(2)).replace("%.2f", split.insurer_amount.toFixed(2)),
            { type: "success" }
        );
    },

    async focusCheckStock() {
        const orderline = this.pos.get_order()?.get_selected_orderline();
        if (!orderline) {
            this.notification.add(_t("Select a product first."), { type: "warning" });
            return;
        }
        const product = orderline.product_id;
        const quants = await this.focusJson("/focus/api/inventory/stock", { product_id: product.id });
        const available = quants.reduce((total, quant) => total + quant.available_quantity, 0);
        const locations = quants.slice(0, 3).map((quant) => `${quant.location}: ${quant.available_quantity}`).join("; ");
        this.notification.add(`${product.display_name}: ${available} available${locations ? ` (${locations})` : ""}`, { type: "info" });
    },

    focusRequestOverride() {
        const overrideType = window.prompt(_t("Override type: discount, void, return, insurance, or price"));
        if (!overrideType) {
            return;
        }
        const reason = window.prompt(_t("Supervisor override reason"));
        if (!reason) {
            this.notification.add(_t("Override reason is required."), { type: "warning" });
            return;
        }
        const order = this.pos.get_order();
        order.focusOverride = { type: overrideType, reason };
        this.notification.add(_t("Override reason captured on this order."), { type: "success" });
    },
});