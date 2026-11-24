# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    def _create_payment(self, **extra_create_values):
        """ Keep the detailed memo (reference - partner - provider reference) on the payment.

        Odoo 20: the core `_create_payment` already handles multiple invoices (early payment
        discount per invoice, receivable account of the invoices, reconciliation), so only the memo
        is customized here.
        """
        memo = (f'{self.reference} - '
                f'{self.partner_id.display_name or ""} - '
                f'{self.provider_reference or ""}')
        return super()._create_payment(**{'memo': memo, **extra_create_values})
