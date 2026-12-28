from odoo import models, fields, _
from odoo.exceptions import ValidationError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    tnt_au_consignment_number = fields.Char(string="TNT Consignment Number", copy=False, readonly=True,
                                            help="Created by the module (Prefix + 9 digits) at the first TNT "
                                                 "address validation or label request. The same number is used "
                                                 "for the label.")
    tnt_au_extended_warranty_value = fields.Integer(string="TNT Extended Warranty Value", copy=False,
                                                    help="TNT Extended Warranty (insurance) amount in AUD for this "
                                                         "delivery order only, whole dollars, 0 to 10,000.\n"
                                                         "0 = no Extended Warranty.\n"
                                                         "If 'Auto Fill Extended Warranty Value' is ticked on the "
                                                         "carrier and this is 0, it is filled with the goods value "
                                                         "of this delivery order when the label is created. A value "
                                                         "you enter here is never overwritten.\n"
                                                         "Requires an Extended Warranty Class on the carrier.")

    def tnt_au_action_validate_address(self):
        self.ensure_one()
        if self.carrier_id.delivery_type != 'tnt_au':
            raise ValidationError(_("Please select a TNT Australia carrier on the delivery order %s.", self.name))
        return self.carrier_id.tnt_au_validate_address(self)
