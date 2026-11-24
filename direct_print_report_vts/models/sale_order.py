# -*- coding: utf-8 -*-
from odoo import models

class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_direct_print(self):
        return {
            "type": "ir.actions.client",
            "tag": "direct_print_document",
            "params": {
                "active_ids": self.ids,
                "report_name": "sale.action_report_saleorder",
            },
        }