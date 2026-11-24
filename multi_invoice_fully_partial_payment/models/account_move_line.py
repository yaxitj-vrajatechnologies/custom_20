# -*- coding: utf-8 -*-

import logging
from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.model
    def _prepare_reconciliation_amls(self, values_list, shadowed_aml_values=None):
        """ Limit the residual amount used for the reconciliation to the amount allocated by the customer
               (partial payment of an invoice).
               """
        allocation_amount = self.env.context.get('allocation_amount')
        if allocation_amount:
            values_list = [dict(values) for values in values_list]
            for values in values_list:
                if values['amount_residual_currency'] < 0:
                    values['amount_residual_currency'] = max(values['amount_residual_currency'], -allocation_amount)
                if values['amount_residual'] < 0:
                    values['amount_residual'] = max(values['amount_residual'], -allocation_amount)
        return super()._prepare_reconciliation_amls(values_list, shadowed_aml_values=shadowed_aml_values)
