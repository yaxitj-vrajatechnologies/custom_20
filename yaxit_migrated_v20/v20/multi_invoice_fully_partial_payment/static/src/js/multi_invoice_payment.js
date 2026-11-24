import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { Interaction } from "@web/public/interaction";

export class MultiInvoicePayment extends Interaction {
    static selector = ".oe_button_toggle_pay_now";
    dynamicContent = {
        ".pay_now": { "t-on-click.prevent": this._getSelectedInvoiceIds },
        _document: { "t-on-change": this._onCheckboxToggle },
    };

    _onCheckboxToggle(ev) {
        if (!ev.target.matches(".invoice-checkbox")) {
            return;
        }
        const anyChecked = !!document.querySelector("td.oe_button_toggle.invoice_checkbox > .invoice-checkbox:checked");
        this.el.querySelector(".pay_now").classList.toggle("d-none", !anyChecked);
    }

    async _getSelectedInvoiceIds() {
        const selected_ids = [];
        for (const checkbox of document.querySelectorAll("td.oe_button_toggle.invoice_checkbox > .invoice-checkbox:checked")) {
            const row = checkbox.closest("tr");
            selected_ids.push({
                invoice_id: parseInt(checkbox.value),
                partial_amount: row.querySelector("td.oe_partial_payment > .partial-payment").value,
            });
        }
        if (selected_ids.length > 0) {
            const result = await this.waitFor(rpc("/my/selected_invoices", { invoices: selected_ids }));
            window.location.href = result.redirect_url;
        } else {
            alert(_t("Please select at least one invoice."));
        }
    }
}

registry.category("public.interactions").add("multi_invoice_fully_partial_payment.multi_invoice_payment", MultiInvoicePayment);
