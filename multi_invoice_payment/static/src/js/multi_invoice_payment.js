import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { redirect } from "@web/core/utils/urls";
import { Interaction } from "@web/public/interaction";

/**
 * Odoo 20: `publicWidget` (@web/legacy/js/public/public_widget) was removed, the frontend code
 * is now written as an Interaction.
 */
export class MultiInvoicePayment extends Interaction {
    static selector = ".oe_button_toggle_pay_now";

    dynamicContent = {
        _document: { "t-on-change": this.onCheckboxToggle },
        ".pay_now": {
            "t-on-click.prevent": this.onPayNowClick,
            "t-att-class": () => ({ "d-none": !this.getSelectedInvoiceIds().length }),
        },
    };

    getSelectedCheckboxes() {
        return [...document.querySelectorAll("input.invoice-checkbox:checked")];
    }

    getSelectedInvoiceIds() {
        return this.getSelectedCheckboxes().map((checkbox) => parseInt(checkbox.value));
    }

    onCheckboxToggle() {
        // Nothing to do here: `updateContent` runs automatically after the handler and the
        // `t-att-class` above shows/hides the "Go For Payment" button.
    }

    onPayNowClick() {
        const selectedIds = this.getSelectedInvoiceIds();
        if (!selectedIds.length) {
            this.services.notification.add(_t("Please select at least one invoice."), {
                type: "warning",
            });
            return;
        }
        // Several customers are allowed. Odoo can only reconcile one payment with invoices of the
        // same company (or branches of the same parent company) and in one currency.
        const groups = new Set(this.getSelectedCheckboxes().map((checkbox) => checkbox.dataset.group));
        if (groups.size > 1) {
            this.services.notification.add(
                _t(
                    "Selected invoices should share the same currency and belong to the same company (or to branches of the same parent company)."
                ),
                { type: "danger" }
            );
            return;
        }
        redirect(`/my/multi_invoice_payment/${selectedIds.join(",")}`);
    }
}

registry
    .category("public.interactions")
    .add("multi_invoice_payment.multi_invoice_payment", MultiInvoicePayment);
