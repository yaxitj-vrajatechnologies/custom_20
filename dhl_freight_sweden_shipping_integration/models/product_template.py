# -*- coding: utf-8 -*-
import re
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    dhl_freight_sweden_is_dangerous = fields.Boolean(
        string="DHL Dangerous Goods (ADR)",
        help="Tick when this product is dangerous goods. DHL Freight Sweden shipments that contain it are booked "
             "with service 'Dangerous goods' and the details below.\n"
             "Warning: a goods declaration must always be given to the driver."
    )
    dhl_freight_sweden_dg_un_number = fields.Char(
        string="UN Number", size=4,
        help="4-digit UN number without 'UN', e.g. 1263. Mandatory."
    )
    dhl_freight_sweden_dg_adr_class = fields.Char(
        string="ADR Class", size=7,
        help="ADR class, e.g. 3 or 2.1 (max 7 characters). Mandatory.\n"
             "Class 1 (except UN 0323, 0432, 0454, 0014), label 2.3, class 7 and class 6.1 packing group I "
             "need a written agreement with DHL and are blocked."
    )
    dhl_freight_sweden_dg_proper_shipping_name = fields.Char(
        string="Proper Shipping Name", size=70,
        help="Official ADR proper shipping name (max 70 characters). Mandatory."
    )
    dhl_freight_sweden_dg_technical_name = fields.Char(
        string="Technical Name", size=70,
        help="Technical name when ADR requires it (n.o.s. entries), max 70 characters."
    )
    dhl_freight_sweden_dg_packing_group = fields.Selection(
        [('I', 'I'), ('II', 'II'), ('III', 'III')], string="Packing Group",
        help="ADR packing group, if the substance has one."
    )
    dhl_freight_sweden_dg_tunnel_code = fields.Char(
        string="Tunnel Code", size=6,
        help="ADR tunnel restriction code, e.g. D/E (max 6 characters). Mandatory for DHL products 202 and 205."
    )
    dhl_freight_sweden_dg_flash_point = fields.Char(
        string="Flash Point", size=8,
        help="Flash point when relevant, e.g. 23 (max 8 characters)."
    )
    dhl_freight_sweden_dg_net_quantity = fields.Float(
        string="Net Quantity per Unit", digits=(16, 3),
        help="Net quantity of dangerous substance in ONE unit of this product (kg or litres).\n"
             "Multiplied by the shipped quantity. Mandatory for DHL products 202 and 205."
    )
    dhl_freight_sweden_dg_net_quantity_unit = fields.Selection(
        # UN/ECE Recommendation 20 unit codes (as used in DHL's IFTMIN messages); DHL validates presence, not the value
        [('KGM', 'Kilogram (KGM)'), ('LTR', 'Litre (LTR)')],
        string="Net Quantity Unit",
        help="Unit of 'Net Quantity per Unit'. Required by DHL whenever a net quantity is sent."
    )
    dhl_freight_sweden_dg_package_type = fields.Char(
        string="DG Package Type", size=3,
        help="Type of package of the dangerous goods (max 3 characters), as agreed with DHL. "
             "Mandatory for DHL products 202 and 205."
    )
    dhl_freight_sweden_dg_limited_quantity = fields.Boolean(
        string="Limited Quantity (LQ)",
        help="Tick when shipped as limited quantity. If ALL dangerous products in a shipment are LQ, the service "
             "'Dangerous goods, limited quantity' is used instead of 'Dangerous goods'."
    )
    dhl_freight_sweden_dg_excepted_quantity = fields.Boolean(string="Excepted Quantity (EQ)")
    dhl_freight_sweden_dg_environment_hazardous = fields.Boolean(string="Environmentally Hazardous")
    dhl_freight_sweden_dg_marine_pollutant = fields.Boolean(string="Marine Pollutant")
    dhl_freight_sweden_dg_marine_pollutant_name = fields.Char(
        string="Marine Pollutant Name", size=70,
        help="Name of the marine pollutant (max 70 characters). Required when Marine Pollutant is ticked."
    )

    @api.constrains('dhl_freight_sweden_dg_un_number')
    def _check_dhl_freight_sweden_dg_un_number(self):
        """The UN number must be exactly 4 digits (product manual 6.10: UN number N4)."""
        for template in self:
            un_number = template.dhl_freight_sweden_dg_un_number
            if un_number and not re.fullmatch(r'\d{4}', un_number.strip()):
                raise ValidationError("Product '%s': UN Number must be exactly 4 digits, without 'UN' (now '%s')."
                                      % (template.display_name, un_number))
