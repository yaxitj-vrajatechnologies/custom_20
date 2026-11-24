from odoo import api, fields, models, tools, _

class MassUpdateTask(models.TransientModel):
    _name = 'mass.update.task.vt'
    _description = "Mass Update Task"

    update_project = fields.Boolean('Update Project')
    project_id = fields.Many2one('project.project', string='Select Project')

    update_deadline = fields.Boolean('Update Deadline')
    new_date_deadline = fields.Date(string='New Date Deadline')

    update_stage = fields.Boolean('Update Stage')
    new_stage = fields.Many2one('project.task.type', 'Select New Stage')

    update_assignees = fields.Boolean('Add/Replace Assignees')
    update_assignees_via = fields.Selection([('add', 'Add'), ('replace', 'Replace')], 'Update Via')
    assignees_ids = fields.Many2many('res.users', 'mass_update_assignees_rel')

    update_tags = fields.Boolean('Add/Replace Tag')
    update_tag_via = fields.Selection([('add', 'Add'), ('replace', 'Replace')], 'Update Via')
    tag_ids = fields.Many2many('project.tags', 'mass_update_tags_rel')

    def update_values(self):
        if self._context.get('active_model') == 'project.task':
            all_task_ids = self.env['project.task'].browse(self._context.get('active_ids'))
            if self.update_project:
                all_task_ids.project_id = self.project_id.id
            if self.update_deadline:
                all_task_ids.date_deadline = self.new_date_deadline
            if self.update_stage:
                all_task_ids.stage_id = self.new_stage.id
            if self.update_tags:
                if self.update_tag_via == 'add':
                    all_task_ids.tag_ids = [(4, i) for i in self.tag_ids.ids]
                if self.update_tag_via == 'replace':
                    all_task_ids.tag_ids = [(6, 0, self.tag_ids.ids or [])]
            if self.update_assignees:
                if self.update_assignees_via == 'add':
                    all_task_ids.user_ids = [(4, i) for i in self.assignees_ids.ids]
                if self.update_assignees_via == 'replace':
                    all_task_ids.user_ids = [(6, 0, self.assignees_ids.ids or [])]
        return True



