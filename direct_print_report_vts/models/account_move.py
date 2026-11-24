# -*- coding: utf-8 -*-
from odoo import models

class AccountMove(models.Model):
    _inherit = "account.move"

    def action_direct_print(self):
        return {
            "type": "ir.actions.client",
            "tag": "direct_print_document",
            "params": {
                "active_ids": self.ids,
                "report_name": "account.account_invoices",
            },
        }