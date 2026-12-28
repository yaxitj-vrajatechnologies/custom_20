from odoo import models, fields


class ResPartner(models.Model):
    _inherit = 'res.partner'

    dhl_freight_consinee_id = fields.Char(string="DHL Freight Consignee ID",
                                          help="DHL customer/agreement number of this consignee. "
                                               "Mandatory when the payer code says the consignee pays (payer code 3).",
                                          copy=False)
