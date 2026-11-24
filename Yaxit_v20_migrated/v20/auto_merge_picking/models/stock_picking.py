from odoo import models, api, fields, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    sale_ids = fields.Many2many('sale.order',string='sale references',compute='_compute_sale_ids',store=True)

    @api.depends('move_ids.sale_line_id.order_id')
    def _compute_sale_ids(self):
        for picking in self:
            picking.sale_ids = picking.move_ids.sale_line_id.order_id

    def stock_picking_smart_button(self):
        self.ensure_one()
        return {
            'name': 'Sale Order',
            'domain': [('id', 'in', self.sale_ids.ids)],
            'view_mode': 'list,form',
            'res_model': 'sale.order',
            'type': 'ir.actions.act_window',
        }

    def auto_merge_picking(self):
        move_obj = self.env['stock.move']
        partners = self.search(
            [('state', 'not in', ['done', 'cancel']), ('picking_type_code', '=', 'outgoing')]).mapped('partner_id')
        for partner in partners:
            picking_type_ids = self.search([('state', 'not in', ['done', 'cancel']), ('partner_id', '=', partner.id),
                                            ('picking_type_code', '=', 'outgoing')]).mapped('picking_type_id')
            for picking_type_id in picking_type_ids:
                picking_ids = self.search([('state', 'not in', ['done', 'cancel']), ('partner_id', '=', partner.id),
                                           ('picking_type_id', '=', picking_type_id.id)])
                if len(picking_ids) > 1:
                    total_origin = ""

                    # Create the new (merged) picking as a copy of the first one, without moves
                    new_picking_id = picking_ids[0].copy({'state': 'draft'})
                    new_picking_id.move_ids.unlink()

                    # Copy the moves of ALL old pickings (including the first one) to the new picking
                    for old_picking in picking_ids:
                        total_origin += (old_picking.origin or '') + ", "
                        for move in old_picking.move_ids:
                            move_obj.create({
                                'product_id': move.product_id and move.product_id.id or False,
                                'product_uom_qty': move.product_uom_qty,
                                'uom_id': move.uom_id and move.uom_id.id or False,
                                'date': move.date,
                                'date_deadline': move.date_deadline,
                                'location_id': move.location_id and move.location_id.id or False,
                                'location_dest_id': move.location_dest_id and move.location_dest_id.id or False,
                                'picking_id': new_picking_id.id,
                                'partner_id': move.partner_id and move.partner_id.id or False,
                                'move_dest_ids': [(6, 0, move.move_dest_ids.ids)] or False,
                                'state': move.state,
                                'company_id': move.company_id.id,
                                'price_unit': move.price_unit,
                                'picking_type_id': move.picking_type_id.id,
                                'sale_line_id': move.sale_line_id.id if move.sale_line_id else False
                            })

                        # Mark the related sale orders as merged
                        for sale in old_picking.move_ids.sale_line_id.order_id:
                            sale.is_merged = True

                        # Cancel the old picking
                        old_picking.action_cancel()

                    new_picking_id.write({'origin': total_origin[:-2]})
                    new_picking_id.mapped('move_ids').sudo()._action_confirm()
                    new_picking_id.mapped('move_ids').sudo()._action_assign()

                    msg_body = "Auto Generated DO From : <b>{}</b>".format(", ".join(picking_ids.mapped('name')))
                    new_picking_id.message_post(body=msg_body)
                    # sale_ids is computed automatically from the moves (sale_line_id.order_id)