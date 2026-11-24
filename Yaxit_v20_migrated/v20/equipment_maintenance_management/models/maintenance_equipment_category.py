from odoo import models, fields


class MaintenanceEquipmentCategory(models.Model):
    _inherit = 'maintenance.equipment.category'

    checklist_ids = fields.Many2many(
        comodel_name='maintenance.checklist',
        string='Maintenance Checklists'
    )
    responsible_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Senior Manager',
        help="Mention the User to which you want to be notified after checklist is done."
    )
