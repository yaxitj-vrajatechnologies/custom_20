from odoo import models, fields, api
from datetime import datetime, timedelta



class AccountAsset(models.Model):
    _inherit = 'account.asset'

    maintenance_frequency = fields.Selection(
        selection=[('daily', 'Daily'), ('weekly', 'Weekly'),
                   ('monthly', 'Monthly'), ('yearly', 'Yearly')],
        string='Maintenance Frequency',
        default='monthly'
    )
    last_maintenance_date = fields.Date(
        string='Last Maintenance Date',
        default=lambda self: fields.Date.today()
    )
    checklist_ids = fields.Many2many(
        comodel_name='maintenance.checklist',
        string='Maintenance Checklists'
    )
    responsible_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Senior Manager',
        help="Mention the User to which you want to be notified after checklist is done."
    )
    maintenance_request_ids = fields.One2many(
        comodel_name='maintenance.request',
        inverse_name='account_asset_id',
        string='Maintenance Requests'
    )
    maintenance_request_count = fields.Integer(
        string='Maintenance Request Count',
        compute='_compute_maintenance_request_count'
    )
    total_maintenance_cost = fields.Float(
        string='Total Maintenance Cost',
        compute='_compute_sum_total_maintenance_cost'
    )

    @api.depends('maintenance_request_ids')
    def _compute_sum_total_maintenance_cost(self):
        for rec in self:
            rec.total_maintenance_cost = sum(line.final_total for line in rec.maintenance_request_ids)

    def _compute_maintenance_request_count(self):
        for asset in self:
            asset.maintenance_request_count = len(asset.maintenance_request_ids)

    def action_view_maintenance_requests(self):
        self.ensure_one()
        action = self.env.ref('maintenance.hr_equipment_request_action').read()[0]
        if len(self.maintenance_request_ids) == 1:
            action['views'] = [(self.env.ref('maintenance.hr_equipment_request_view_form').id, 'form')]
            action['res_id'] = self.maintenance_request_ids.id
        else:
            action['domain'] = [('account_asset_id', '=', self.id)]
        return action

    def create_maintenance_request(self):
        """
        Create a maintenance request for the asset.
        """
        maintenance_record = self.env['maintenance.request'].create({
            'name': f'Maintenance for {self.name} ({fields.Date.today().strftime("%d-%m-%y")})',
            'account_asset_id': self.id,
            'maintenance_for': 'Asset',
            'maintenance_type': 'preventive',
        })
        if maintenance_record:
            maintenance_record.onchange_asset_id()

            notify_user = self.env.company.maintenance_req_notify_user_id
            if notify_user:
                if not notify_user.email:
                    return
                subject = f"New Maintenance Request for Asset: {self.name}"
                body_html = f"""
                            <p>Hello {notify_user.name},</p>
                            <p>A new maintenance request has been created for the asset <b>{self.name}</b>.</p>
                            <p><b>Request Date:</b> {fields.Datetime.now()}</p>
                            <p>Please review the request and take the necessary actions.</p>
                            <p>Thanks</p>
                        """
                self.env['mail.mail'].create({
                    'subject': subject,
                    'body_html': body_html,
                    'email_to': notify_user.email,
                    'auto_delete': True,
                }).send()
        self.last_maintenance_date = fields.Date.today()

    @api.model
    def schedule_asset_maintenance_requests(self):
        """
        Automatically create maintenance requests based on asset frequency.
        """
        asset_records = self.search([])
        if self.env.company.auto_generate_maintenance_req_and_notify:
            for asset in asset_records:
                if not asset.last_maintenance_date:
                    continue

                today = fields.Date.today()
                last_date = fields.Date.from_string(asset.last_maintenance_date)

                # Calculate the next scheduled maintenance date based on frequency
                next_date = None
                if asset.maintenance_frequency == 'daily':
                    next_date = last_date + timedelta(days=1)
                elif asset.maintenance_frequency == 'weekly':
                    next_date = last_date + timedelta(weeks=1)
                elif asset.maintenance_frequency == 'monthly':
                    next_date = last_date + timedelta(days=30)
                elif asset.maintenance_frequency == 'yearly':
                    next_date = last_date + timedelta(days=365)

                # Create a maintenance request if the next date is today or earlier
                if next_date and next_date <= today:
                    asset.create_maintenance_request()
