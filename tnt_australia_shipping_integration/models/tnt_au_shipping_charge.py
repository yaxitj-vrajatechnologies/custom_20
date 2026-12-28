from odoo import models, fields

class TNTAuCharges(models.Model):
    _name = "tnt.au.shipping.charge"
    _rec_name = "tnt_au_service_description_name"
    _description = "tnt au shipping charge"

    tnt_au_rate_code = fields.Char(string="Rate Code")
    tnt_au_service_description_name = fields.Char(string="Service Description")
    booking_cut_off_time = fields.Char(string="Booking Cut Off Time")
    collection_cut_off_time = fields.Char(string="Collection Cut Off Time")
    quote_amount = fields.Float(string="Quote Amount")
    estimated_delivery_date_time = fields.Char(string="Estimated Delivery Date")
    sale_order_id = fields.Many2one("sale.order", string="Sales Order")

    def set_service(self):
        self.ensure_one()
        carrier = self.sale_order_id.carrier_id
        self.sale_order_id._remove_delivery_line()
        self.sale_order_id.tnt_au_shipping_charge_id = self.id
        self.sale_order_id.set_delivery_line(carrier, self.quote_amount)
        self.sale_order_id.carrier_id = carrier.id

