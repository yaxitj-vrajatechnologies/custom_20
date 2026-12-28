from odoo import fields, models

class StockPackageType(models.Model):
    _inherit = 'stock.package.type'
    package_carrier_type = fields.Selection(selection_add=[("dhl_parcel", "DHL Parcel")],
                                            ondelete={'dhl_parcel': 'set default'})
