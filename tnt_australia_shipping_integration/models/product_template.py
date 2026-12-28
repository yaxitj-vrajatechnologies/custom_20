from odoo import models, fields


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    tnt_au_is_dangerous_goods = fields.Boolean(string="TNT Dangerous Goods",
                                               help="Tick if this product is dangerous goods. TNT then receives the "
                                                    "dangerous goods details below for every package that contains "
                                                    "it.\nYour TNT account must be approved for dangerous goods.")
    tnt_au_hazard_class_type = fields.Char(string="Hazard Material Class Type", size=1,
                                           help="TNT field HazardMaterialClassType, max 1 character. "
                                                "Enter the value from your dangerous goods declaration / TNT.")
    tnt_au_hazard_class_code = fields.Char(string="Hazard Material Class Code", size=4,
                                           help="TNT field HazardMaterialClassCode, max 4 characters. "
                                                "Enter the value from your dangerous goods declaration / TNT.")
    tnt_au_hazard_class_name = fields.Char(string="Hazard Material Class Name", size=80,
                                           help="TNT field HazardMaterialClassName, max 80 characters. "
                                                "Enter the value from your dangerous goods declaration / TNT.")
    tnt_au_principle_risk_class = fields.Char(string="Principle Risk Class", size=10,
                                              help="TNT field PrincipleRiskClass, max 10 characters. "
                                                   "Enter the value from your dangerous goods declaration / TNT.")
    tnt_au_package_group_code = fields.Char(string="Package Group Code", size=10,
                                            help="TNT field PackageGroupCode, max 10 characters. "
                                                 "Enter the value from your dangerous goods declaration / TNT.")
