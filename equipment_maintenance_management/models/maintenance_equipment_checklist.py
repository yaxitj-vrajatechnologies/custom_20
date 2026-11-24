from odoo import models, fields


class MaintenanceEquipmentChecklist(models.Model):
    _name = 'maintenance.equipment.checklist'
    _description = 'Maintenance Equipment Checklist'

    name = fields.Char(
        string='Checklist Name',
    )
    is_validated = fields.Boolean(
        string='Is Validated?',
        default=False
    )
    description = fields.Char(
        string='Description'
    )
    request_id = fields.Many2one(
        comodel_name='maintenance.request',
        string='Maintenance Request'
    )
