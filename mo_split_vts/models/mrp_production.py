from odoo import fields, models, _


class ManufacturingOrder(models.Model):
    _inherit = 'mrp.production'

    main_mo_id = fields.Many2one('mrp.production', string='Source MO')
    split_mo_ids = fields.One2many('mrp.production', 'main_mo_id', string='Split Manufacturing Orders')
