from odoo import api, fields, models


class MaintenanceRequestProductLines(models.Model):
    _name = 'maintenance.request.product.lines'
    _description = 'Maintenance Request Product Lines'

    maintenance_request_id = fields.Many2one(
        comodel_name='maintenance.request',
        string='Maintenance Request',
        ondelete='cascade'
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        required=True
    )
    product_qty = fields.Float(
        string='Product Quantity',
        default=1.0
    )
    unit_price = fields.Float(
        string='Unit Price'
    )
    sub_total = fields.Float(
        string='Sub Total',
        compute='_compute_sub_total',
        store=True
    )

    @api.depends('product_qty', 'unit_price')
    def _compute_sub_total(self):
        for line in self:
            line.sub_total = line.product_qty * line.unit_price

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.product_qty = 1.0
            self.unit_price = self.product_id.standard_price
