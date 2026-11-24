from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.depends('state', 'picking_ids.state', 'picking_ids')
    def compute_order_status(self):
        for order in self:
            if order.state == 'draft':
                order.order_state = 'draft'
            elif order.state == 'sale':
                order.order_state = 'ready_to_pick'
                if order.picking_ids and order.picking_ids.filtered(lambda pick: pick.state == 'confirmed'):
                    order.order_state = 'waiting'
                elif order.picking_ids and order.picking_ids.filtered(lambda pick: pick.backorder_id):
                    order.order_state = 'partial_ship'
                elif order.picking_ids and order.picking_ids.filtered(lambda pick: pick.state == 'done'):
                    order.order_state = 'fully_ship'

    def _payment_status(self):
        for order in self:
            invoices = order.invoice_ids.filtered(lambda x: x.move_type == 'out_invoice' and x.state == 'posted')
            if invoices:
                amount_due = sum(invoices.mapped('amount_residual'))
                if amount_due != 0.0 and amount_due == order.amount_total:
                    order.payment_status = 'not_paid'
                elif amount_due > 0:
                    order.payment_status = 'partial'
                elif amount_due == 0:
                    order.payment_status = 'paid'
            else:
                order.payment_status = 'not_paid'

    order_state = fields.Selection([
        ('draft', 'Draft'),
        ('waiting', 'Waiting'),
        ('ready_to_pick', 'Ready to Pick'),
        ('partial_ship', 'Partially Shipped'),
        ('fully_ship', 'Fully Shipped'),
    ], string='Picking Status', compute='compute_order_status', store=True, readonly=True, copy=False, index=True,
        track_visibility='onchange', default='draft')
    payment_status = fields.Selection([
        ('not_paid', 'Not Paid'),
        ('paid', 'Paid'),
        ('partial', 'Partially Paid')
    ], string="Payment Status", compute='_payment_status', default='not_paid')
