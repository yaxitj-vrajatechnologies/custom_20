from odoo import fields, models, api
from odoo.exceptions import ValidationError


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    maintenance_for = fields.Selection(
        selection=[('Equipment', 'Equipment'), ('Asset', 'Asset')],
        string='Maintenance for?',
        default='Equipment'
    )
    account_asset_id = fields.Many2one(
        comodel_name='account.asset',
        string='Asset'
    )
    maintenance_request_product_lines = fields.One2many(
        comodel_name='maintenance.request.product.lines',
        inverse_name='maintenance_request_id',
        string='Product Lines'
    )
    total_amount = fields.Float(
        string='Total Amount',
        compute='_compute_total_amount',
        store=True
    )
    labor_cost = fields.Float(
        string='Labor Cost',
        default=0.0
    )
    other_cost = fields.Float(
        string='Other Cost',
        default=0.0
    )
    final_total = fields.Float(
        string='Final Total',
        compute='_compute_final_total',
        store=True
    )
    purchase_order_ids = fields.Many2many(
        comodel_name='purchase.order',
        string='Purchase Orders',
        readonly=True
    )
    purchase_order_count = fields.Integer(
        string='Purchase Order Count',
        compute='_compute_purchase_order_count'
    )

    def _compute_purchase_order_count(self):
        for req in self:
            req.purchase_order_count = len(req.purchase_order_ids)

    def action_view_purchase_orders(self):
        """
        Smart button to view related purchase orders.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Purchase Orders',
            'res_model': 'purchase.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.purchase_order_ids.ids)],
            'context': {'create': False}
        }

    def action_open_vendor_wizard(self):
        """
        Open the wizard to select a vendor and create a Purchase Order.
        """
        if not self.maintenance_request_product_lines:
            raise ValidationError("Please Add products.")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Create Purchase Order',
            'res_model': 'maintenance.request.purchase.order.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_maintenance_request_id': self.id,
                'default_product_lines_ids': [(6, 0, self.maintenance_request_product_lines.ids)]
            }
        }

    @api.depends('maintenance_request_product_lines.sub_total')
    def _compute_total_amount(self):
        for request in self:
            request.total_amount = sum(line.sub_total for line in request.maintenance_request_product_lines)

    @api.depends('total_amount', 'labor_cost', 'other_cost')
    def _compute_final_total(self):
        for request in self:
            request.final_total = request.total_amount + request.labor_cost + request.other_cost

    def compute_check_all_checklists_done_or_not(self):
        for rec in self:
            rec.all_checklist_done = False
            if rec.checklist_line_ids and all(line.is_validated for line in rec.checklist_line_ids):
                notify_user = rec.account_asset_id.responsible_user_id if rec.maintenance_for == 'Asset' else rec.equipment_id.category_id.responsible_user_id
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

    @api.onchange('account_asset_id')
    def onchange_asset_id(self):
        if self.account_asset_id and self.account_asset_id.checklist_ids:
            checklist_line_data = [fields.Command.clear()]
            checklist_line_data += [
                fields.Command.create({
                    'name': check_list.name,
                    'description': check_list.description,
                })
                for check_list in self.account_asset_id.checklist_ids
            ]
            self.checklist_line_ids = checklist_line_data
        else:
            self.checklist_line_ids = [fields.Command.clear()]