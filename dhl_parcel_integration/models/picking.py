from odoo import fields, models


class DHLParcelStockPicking(models.Model):
    _inherit = 'stock.picking'

    dhl_parcel_declared_value = fields.Float(string="DHL Declared Value", copy=False, digits='Product Price',
                                             help="Customs value of THIS delivery order, in the sale order currency "
                                                  "(EUR, CHF, NOK, GBP or USD). Leave 0: it is filled when the "
                                                  "shipment is sent, from the done quantities of this delivery "
                                                  "order only (backorders get their own value). A value entered "
                                                  "manually is kept and spread over the customs lines. Only used "
                                                  "for shipments outside the EU. DHL limit: 1000 per customs line.")
    dhl_parcel_invoice_number = fields.Char(string="DHL Customs Invoice Number", copy=False,
                                            help="Invoice number sent on the DHL commercial invoice "
                                                 "(customsDeclaration.invoiceNumber). Leave empty to use the posted "
                                                 "customer invoice of the sale order, or the delivery order "
                                                 "reference if there is none.")

    dhl_parcel_shipment_id = fields.Char(string="DHL Parcel Shipment ID", copy=False)
