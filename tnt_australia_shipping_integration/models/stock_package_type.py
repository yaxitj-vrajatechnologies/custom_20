from odoo import fields, models, api

class StockpackageType(models.Model):
    _inherit = 'stock.package.type'

    package_carrier_type = fields.Selection(selection_add=[("tnt_au", "TNT Australia")],ondelete={'tnt_au': 'set default'})
