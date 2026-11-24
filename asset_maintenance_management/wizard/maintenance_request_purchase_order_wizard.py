from odoo import fields, models
from odoo.exceptions import ValidationError


class MaintenanceRequestPurchaseOrderWizard(models.TransientModel):
    _name = 'maintenance.request.purchase.order.wizard'
    _description = 'Maintenance Request Purchase Order Wizard'

    vendor_id = fields.Many2one(
        comodel_name='res.partner',
        string='Vendor',
        required=True,
        domain=[('supplier_rank', '>', 0)]
    )
    maintenance_request_id = fields.Many2one(
        comodel_name='maintenance.request',
        string='Maintenance Request'
    )
    product_lines_ids = fields.Many2many(
        comodel_name='maintenance.request.product.lines',
        relation='_maintenance_wizard_purchase_order_rel',
        string='Product Lines',
        default=lambda self: self._get_default_product_lines()
    )

    def _get_default_product_lines(self):
        """
        Fetch default product lines from the maintenance request.
        """
        return self.maintenance_request_id.maintenance_request_product_lines

    def action_create_purchase_order(self):
        """
        Create a Purchase Order based on the selected vendor and product lines.
        """
        self.ensure_one()
        if not self.maintenance_request_id:
            return
        if not self.product_lines_ids:
            raise ValidationError("Please Add products.")

        # Prepare purchase order data
        po_vals = {
            'partner_id': self.vendor_id.id,
            'order_line': []
        }
        for line in self.product_lines_ids:
            po_vals['order_line'].append((0, 0, {
                'product_id': line.product_id.id,
                'product_qty': line.product_qty,
                'price_unit': line.unit_price,
                'name': line.product_id.name
            }))

        # Create the purchase order and link it to the maintenance request
        purchase_order = self.env['purchase.order'].create(po_vals)
        self.maintenance_request_id.purchase_order_ids = [(4, purchase_order.id)]
