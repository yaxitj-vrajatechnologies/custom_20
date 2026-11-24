from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SupplierFreeQuantityRule(models.Model):
    _name = 'supplier.free.quantity.rule'
    _description = 'Supplier Free Quantity Offer'
    _order = 'company_id, partner_id, purchase_product_id, min_qty desc, priority, id'

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    partner_id = fields.Many2one('res.partner', string='Supplier', required=True, index=True)
    purchase_product_id = fields.Many2one('product.product', string='Purchased Product', required=True, index=True)
    free_product_id = fields.Many2one('product.product', string='Free Product', required=True, index=True)
    min_qty = fields.Float(string='Purchase Quantity Threshold', required=True, default=20.0,
                           digits='Product Unit',
                           help='Threshold in the purchased product default unit of measure.')
    free_qty = fields.Float(string='Free Quantity', required=True, default=1.0, digits='Product Unit',
                            help='Free quantity in the free product default unit of measure.')
    calculation = fields.Selection([
        ('repeat', 'Repeat for Every Threshold'),
        ('once', 'Once Per Purchase Order'),
    ], required=True, default='repeat')
    date_start = fields.Date(string='Start Date')
    date_end = fields.Date(string='End Date')
    priority = fields.Integer(default=10, help='Lower number wins (1 before 10) when two offers have the same purchased product, free product and threshold.')

    @api.constrains('min_qty', 'free_qty', 'date_start', 'date_end', 'purchase_product_id', 'free_product_id')
    def _check_rule(self):
        for rec in self:
            if rec.purchase_product_id.uom_id.compare(rec.min_qty, 0.0) <= 0:
                raise ValidationError(_('Purchase quantity threshold must be greater than zero.'))
            if rec.free_product_id.uom_id.compare(rec.free_qty, 0.0) <= 0:
                raise ValidationError(_('Free quantity must be greater than zero.'))
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError(_('End date cannot be earlier than start date.'))
            if rec.purchase_product_id.type == 'service' or rec.free_product_id.type == 'service':
                raise ValidationError(_('Select inventory products; services cannot be received into inventory.'))

    def _matches(self, order, day):
        self.ensure_one()
        return (self.active and self.company_id == order.company_id
                and self.partner_id.commercial_partner_id == order.partner_id.commercial_partner_id
                and (not self.date_start or self.date_start <= day)
                and (not self.date_end or self.date_end >= day))
