from odoo import models, fields

class ResCompany(models.Model):
    _inherit = 'res.company'

    auto_generate_maintenance_req_and_notify = fields.Boolean(
        string="Auto Generate Maintenance Request & Notify",
        default=False,
    )
    maintenance_req_notify_user_id = fields.Many2one(
        comodel_name='res.users',
        string="Notify once Created"
    )