from odoo import models, fields, api

import logging
_logger = logging.getLogger(__name__)

class ProductKey(models.Model):
    _name = "dhl.parcel.product.key"
    _rec_name = 'dhl_parcel_label'

    dhl_parcel_key = fields.Char(string="KEY")
    dhl_parcel_label = fields.Char(string="Label")

    @api.depends('dhl_parcel_label', 'dhl_parcel_key')
    def _compute_display_name(self):
        for record in self:
            record.display_name = '%s - %s' % (record.dhl_parcel_label, record.dhl_parcel_key)







