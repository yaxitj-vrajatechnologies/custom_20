# -*- coding: utf-8 -*-
from odoo import models

class StockPicking(models.Model):
    _inherit = "stock.picking"

    def action_direct_print(self):
        return {
            "type": "ir.actions.client",
            "tag": "direct_print_document",
            "params": {
                "active_ids": self.ids,
                "report_name": "stock.action_report_picking",
            },
        }