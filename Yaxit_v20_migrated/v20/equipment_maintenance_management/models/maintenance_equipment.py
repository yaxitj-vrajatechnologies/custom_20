from odoo import models, fields, api
from datetime import datetime, timedelta


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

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

    def create_maintenance_request(self):
        """
        Create a maintenance request for the equipment.
        """
        maintenance_record = self.env['maintenance.request'].create({
            'name': f'Maintenance for {self.name} ({fields.Date.today().strftime("%d-%m-%y")})',
            'equipment_id': self.id,
        })
        if maintenance_record:
            maintenance_record.onchange_equipment_id()

            notify_user = self.env.company.maintenance_req_notify_user_id
            if notify_user:
                if not notify_user.email:
                    return
                subject = f"New Maintenance Request for Equipment: {self.name}"
                body_html = f"""
                            <p>Hello {notify_user.name},</p>
                            <p>A new maintenance request has been created for the equipment <b>{self.name}</b>.</p>
                            <p><b>Request Date:</b> {fields.Datetime.now()}</p>
                            <p>Please review the request and take the necessary actions.</p>
                            <p>Thanks</p>
                        """
                mail = self.env['mail.mail'].create({
                    'subject': subject,
                    'body_html': body_html,
                    'email_to': notify_user.email,
                    'auto_delete': True,
                })
                mail.send()
        self.last_maintenance_date = fields.Date.today()

    @api.model
    def schedule_equipment_maintenance_requests(self):
        """
        Automatically create maintenance requests based on equipment frequency.
        """
        equipment_records = self.search([])
        if self.env.company.auto_generate_maintenance_req_and_notify:
            for equipment in equipment_records:
                if not equipment.last_maintenance_date:
                    continue

                today = fields.Date.today()
                last_date = fields.Date.from_string(equipment.last_maintenance_date)

                # Calculate the next scheduled maintenance date based on frequency
                next_date = None
                if equipment.maintenance_frequency == 'daily':
                    next_date = last_date + timedelta(days=1)
                elif equipment.maintenance_frequency == 'weekly':
                    next_date = last_date + timedelta(weeks=1)
                elif equipment.maintenance_frequency == 'monthly':
                    next_date = last_date + timedelta(days=30)
                elif equipment.maintenance_frequency == 'yearly':
                    next_date = last_date + timedelta(days=365)

                # Create a maintenance request if the next date is today or earlier
                if next_date and next_date <= today:
                    equipment.create_maintenance_request()
