from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.depends('product_id')
    def _compute_available_qty(self):
        for order_line in self:
            if order_line.product_id:
                order_line.qty_available = order_line.product_id.qty_available

    @api.depends('product_id')
    def _calculate_pre_order_price(self):
        for line in self:
            if line.product_id:
                unit_price = 0
                query = """SELECT so.price_unit FROM sale_order_line so join stock_move sm on sm.sale_line_id=so.id WHERE so.product_id ='%s'  AND so.state = 'sale' AND sm.state='done' ORDER BY so.create_date DESC LIMIT 1""" % (
                    line.product_id.id)
                self._cr.execute(query)
                pre_order_price = self._cr.fetchall()
                if pre_order_price:
                    unit_price = pre_order_price[0][0]
                line.pre_order_price = unit_price

    pre_order_price = fields.Float(string="Previous order price", compute="_calculate_pre_order_price", store=True,
                                   copy=False)
    qty_available = fields.Float(string='Available Qty', copy=False, compute='_compute_available_qty',
                                 compute_sudo=True, store=True, digits=(16, 2))
    sale_price = fields.Float(string='Sale Price', related='product_id.lst_price')
