from odoo import fields, models

# Types of dangerous goods accepted by TNT (hazardousMaterial, Annex C of the TNT documentation)
TNT_FR_HAZARDOUS_MATERIALS = [
    ('LQ', 'LQ - Limited quantity (ADR)'),
    ('EQ', 'EQ - Excepted quantity (ADR)'),
    ('BB', 'BB - UN 3373 biological substance, category B (ADR P650)'),
    ('LB', 'LB - Lithium batteries (ADR DS 188)'),
    ('GM', 'GM - UN 3245 GMO / GMMO (ADR P904)'),
]


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    tnt_fr_hazardous_material = fields.Selection(
        TNT_FR_HAZARDOUS_MATERIALS, string="TNT Dangerous Goods", copy=False,
        help="Type of dangerous goods of this product, sent to TNT as 'hazardousMaterial'.\n"
             "Leave empty for a normal product.\n"
             "TNT accepts one type per shipment: all the products of a delivery order must have the same type.\n"
             "Your TNT account must be authorised for this type (ask your TNT sales contact), and the "
             "'Dangerous Goods' option must be enabled on the TNT shipping method.\n"
             "Warning: TNT does not allow insurance for dangerous goods.")
