from odoo import api, fields, models, _

class WarehouseProductWizard(models.TransientModel):
    _name = 'warehouse.product.wizard'
    
    warehouse_product_ids = fields.One2many('warehouse.product.stock','warehouse_product_id',string='Warehouse Products')
    
    # @api.model
    # def default_get(self,  default_fields):
    #     res = super(WarehouseProductWizard, self).default_get(default_fields)
    #     if self._context.get('active_model') == 'sale.order.line':
    #         product = self.env['product.product'].browse(self._context.get('product_id'))
    #         warehouse = self.env['stock.warehouse'].search([('company_id','=',self.env.user.company_id.id)])
    #         quant_obj = self.env['stock.quant'].search([('product_id','=',product.id)])
    #         product_warehouse_stock_data = []
    #         check_product_stock = self.env['ir.config_parameter'].sudo().get_str('check_product_stock_vts.check_product_stock')
    #         if check_product_stock == 'warehouse_wise':
    #             for record in warehouse:
    #                  available_qty = product.with_context(location=record.lot_stock_id.id).qty_available
    #                  product_warehouse_stock_data.append((0,0,{
    #                                  'product_id':product.id,
    #                                  'warehouse_id':record.id,
    #                                  'location_id':record.lot_stock_id.id,
    #                                  'qty':available_qty,
    #                                  }))
    #         else:
    #             for quant in quant_obj:
    #                 available_qty = quant.quantity
    #                 if available_qty > 0.0 and quant.location_id.usage == 'internal':
    #                     product_warehouse_stock_data.append((0,0,{
    #                                     'product_id':product.id,
    #                                     #'warehouse_id':record.id,
    #                                     'location_id':quant.location_id.id,
    #                                     'qty':available_qty,
    #                                     }))
    #
    #         res.update({'warehouse_product_ids':product_warehouse_stock_data})
    #     return res
    def _prepare_stock_lines(self, product):
        lines = []
        warehouses = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)])
        mode = self.env['ir.config_parameter'].sudo().get_str(
            'check_product_stock_vts.check_product_stock') or 'warehouse_wise'
        if mode == 'warehouse_wise':
            for wh in warehouses:
                qty = product.with_context(location=wh.lot_stock_id.id).qty_available
                lines.append((0, 0, {
                    'product_id': product.id,
                    'warehouse_id': wh.id,
                    'location_id': wh.lot_stock_id.id,
                    'qty': qty,
                }))
        else:
            for quant in self.env['stock.quant'].search([('product_id', '=', product.id)]):
                if quant.quantity > 0.0 and quant.location_id.usage == 'internal':
                    lines.append((0, 0, {
                        'product_id': product.id,
                        'location_id': quant.location_id.id,
                        'qty': quant.quantity,
                    }))
        return lines