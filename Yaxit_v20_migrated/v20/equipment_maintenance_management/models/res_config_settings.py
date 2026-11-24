from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    auto_generate_maintenance_req_and_notify = fields.Boolean(
        string="Auto Generate Maintenance Request & Notify",
        related='company_id.auto_generate_maintenance_req_and_notify',
        readonly=False,
    )
    maintenance_req_notify_user_id = fields.Many2one(
        comodel_name='res.users',
        related='company_id.maintenance_req_notify_user_id',
        readonly=False,
    )
