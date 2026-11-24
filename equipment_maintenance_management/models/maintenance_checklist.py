from odoo import models, fields


class MaintenanceChecklist(models.Model):
    _name = 'maintenance.checklist'
    _description = 'Maintenance Checklist'

    name = fields.Char(
        string='Name',
        required=True
    )
    description = fields.Char(
        string='Description'
    )
