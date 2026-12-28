from odoo import models, fields


class PackageDetails(models.Model):
    _inherit = 'stock.package.type'

    package_carrier_type = fields.Selection(selection_add=[("dhl_freight_sweden_provider", "DHL Freight Sweden")],
                                            ondelete={'dhl_freight_sweden_provider': 'set default'})
