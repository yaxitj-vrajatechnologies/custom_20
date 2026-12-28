from odoo import models, fields

class SaleOrder(models.Model):
    _inherit = "sale.order"

    dhl_freight_sweden_shipping_charge_ids = fields.One2many("dhl.freight.sweden.charge", "sale_order_id", string="DHL Freight Sweden Rate Matrix")
    dhl_freight_sweden_shipping_charge_id = fields.Many2one("dhl.freight.sweden.charge", string="DHL Freight Sweden Service",copy=False)
