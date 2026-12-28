from odoo import models, fields, api

import logging

_logger = logging.getLogger('TNT Australia')


class ResCompany(models.Model):
    _inherit = 'res.company'

    tnt_australia_shipping_provider = fields.Boolean(string="Use TNT Australia Shipping Provider",
                                                     help="True when we need to use TNT Australia shipping provider",
                                                     default=False, copy=False)
    tnt_rate_au_api_url = fields.Char(string='Rate API URL', help="Enter Rate Api Url",
                                      default="https://uat.tntexpress.com.au/Rttnet/inputRequest.aspx")
    tnt_shipment_au_api_url = fields.Char(string='Shipment API URL', help="Enter Create Shipment Api Url",
                                          default="https://uat.tntexpress.com.au/Webservices/Conservice/ConsignmentService.svc")

    tnt_au_username = fields.Char(string='Username')
    tnt_au_password = fields.Char(string='Password')
    tnt_au_sender_code = fields.Char(string="Sender Code")

    tnt_au_account_number = fields.Char(string="Account Number")
    tnt_au_prefix = fields.Char(string="Prefix",
                                help="3-letter consignment number prefix assigned by TNT (e.g. ABC). "
                                     "The module adds 9 digits to build the consignment number. "
                                     "Required to create labels.")
