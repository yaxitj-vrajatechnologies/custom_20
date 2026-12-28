from odoo import models, fields


class DhlFreightCharge(models.Model):
    _name = "dhl.freight.sweden.charge"
    _description = "DHL Freight Sweden Rate Line"
    _rec_name = "dhl_freight_description"

    dhl_freight_description = fields.Char(string="Description", help="Description")
    dhl_freight_id = fields.Char(string="DHL Freight Sweden ID", help="DHL Freight Sweden ID")
    dhl_freight_sort_order = fields.Char(string="Sort Order", help="Sort Order")
    dhl_freight_unit = fields.Char(string="Unit", help="Unit")
    dhl_freight_value = fields.Float(string="Value", help="Value")
    sale_order_id = fields.Many2one("sale.order", string="Sales Order")
