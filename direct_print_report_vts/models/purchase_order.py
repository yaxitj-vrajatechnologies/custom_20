# -*- coding: utf-8 -*-
from odoo import models

class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def action_direct_print(self):
        return {
            "type": "ir.actions.client",
            "tag": "direct_print_document",
            "params": {
                "active_ids": self.ids,
                "report_name": "purchase.action_report_purchase_order",
            },
        }