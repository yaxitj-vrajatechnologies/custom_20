# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    delivery_picking_count = fields.Integer(
        string="Pickings", compute="_compute_delivery_picking_count"
    )

    def _compute_delivery_picking_count(self):
        for record in self:
            pickings = record._get_related_pickings()
            record.delivery_picking_count = len(pickings)

    def _get_related_pickings(self):
        """Fetch related pickings: Delivery Orders for Invoices, Receipt Pickings for Bills."""
        self.ensure_one()
        pickings = self.env['stock.picking']

        # Find related Sale Order (for customer invoices)
        sale_order = self.env['sale.order'].search([('invoice_ids', '=', self.ids)], limit=1)
        if sale_order:
            pickings = self.env['stock.picking'].search([
                ('sale_id', '=', sale_order.id),
                ('picking_type_id.code', '=', 'outgoing')  # Only delivery orders
            ])

        # Find related Purchase Order (for vendor bills)
        purchase_order = self.env['purchase.order'].search([('invoice_ids', '=', self.ids)], limit=1)
        if purchase_order:
            pickings = self.env['stock.picking'].search([
                ('purchase_id', '=', purchase_order.id),
                ('picking_type_id.code', '=', 'incoming')  # Only receipt pickings
            ])

        return pickings

    def action_view_delivery_pickings(self):
        """Action to show related delivery orders."""
        self.ensure_one()
        pickings = self._get_related_pickings()
        action = self.env.ref('stock.action_picking_tree_all').read()[0]
        if len(pickings) == 1:
            action['views'] = [(self.env.ref('stock.view_picking_form').id, 'form')]
            action['res_id'] = pickings.id
        else:
            action['domain'] = [('id', 'in', pickings.ids)]

        return action
