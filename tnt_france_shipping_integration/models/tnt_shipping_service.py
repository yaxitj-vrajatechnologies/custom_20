from odoo import models, fields


class tntShippingService(models.Model):
    _name = "tnt.shipping.service"
    _description = "TNT Shipping Service"
    _rec_name = "service_label"

    service_code = fields.Char(string="Service Code")
    service_label = fields.Char(string="Service Label")
    shipping_date = fields.Char(string="Shipping Date")
    due_date = fields.Char(string="Due Date")
    saturday_delivery = fields.Boolean(
        string="Saturday Delivery",
        help="Returned by TNT (feasibility): this service is open to the 'Saturday delivery' option.\n"
             "TNT only returns it for a shipping date on a Friday. Click 'Get Service' again to refresh it.")
    insurance = fields.Boolean(
        string="Insurance",
        help="Returned by TNT (feasibility): this service is open to the one-off insurance option.\n"
             "Click 'Get Service' again to refresh it.")

    picking_id = fields.Many2one("stock.picking", string="Delivery Order")

    def set_service(self):
        self.ensure_one()
        if self.picking_id:
            self.picking_id.tnt_shipping_service_id = self.id
