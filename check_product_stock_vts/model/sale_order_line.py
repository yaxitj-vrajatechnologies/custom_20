from odoo import api, fields, models, _

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def show_product_stock_wizard(self):
        self.ensure_one()
        wizard = self.env['warehouse.product.wizard'].create({})
        wizard.write({
            'warehouse_product_ids': wizard._prepare_stock_lines(self.product_id),
        })
        return {
            'name': "Warehouse Product Stock",
            'type': 'ir.actions.act_window',
            'res_model': 'warehouse.product.wizard',
            'view_mode': 'form',
            'res_id': wizard.id,
            'target': 'new',
        }