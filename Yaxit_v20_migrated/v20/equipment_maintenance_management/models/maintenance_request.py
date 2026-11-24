from odoo import fields, models, api


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    instruction_image = fields.Binary(
        string='Image'
    )
    checklist_line_ids = fields.One2many(
        comodel_name='maintenance.equipment.checklist',
        inverse_name='request_id',
        string='Maintenance Checklists'
    )
    all_checklist_done = fields.Boolean(
        default=False,
        compute="compute_check_all_checklists_done_or_not"
    )
    notified_user_for_checklist_done = fields.Boolean(
        default=False
    )

    def compute_check_all_checklists_done_or_not(self):
        for rec in self:
            rec.all_checklist_done = False
            if rec.checklist_line_ids and all(line.is_validated for line in rec.checklist_line_ids):
                notify_user = rec.equipment_id.category_id.responsible_user_id
                if notify_user and not rec.notified_user_for_checklist_done:
                    if not notify_user.email:
                        return
                    subject = f"Maintenance Request Completed : {rec.name}"
                    body_html = f"""
                                    <p>Hello {notify_user.name},</p>
                                    <p>A maintenance request has been completed for <b>{rec.name}</b>.</p>
                                    <p>All checklists are validated for this request.</p>
                                    <p><b>Completion Date:</b> {fields.Datetime.now()}</p>
                                    <p>Thanks</p>
                                """
                    self.env['mail.mail'].create({
                        'subject': subject,
                        'body_html': body_html,
                        'email_to': notify_user.email,
                        'auto_delete': True,
                    }).send()
                    rec.all_checklist_done = True
                    rec.notified_user_for_checklist_done = True
            else:
                rec.notified_user_for_checklist_done = False

    @api.onchange('equipment_id')
    def onchange_equipment_id(self):
        if self.equipment_id and self.equipment_id.category_id and self.equipment_id.category_id.checklist_ids:
            checklist_line_data = [fields.Command.clear()]
            checklist_line_data += [
                fields.Command.create({
                    'name': check_list.name,
                    'description': check_list.description,
                })
                for check_list in self.equipment_id.category_id.checklist_ids
            ]
            self.checklist_line_ids = checklist_line_data
        else:
            self.checklist_line_ids = [fields.Command.clear()]
