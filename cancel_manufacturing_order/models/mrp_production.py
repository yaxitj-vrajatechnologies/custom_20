from odoo import models
from odoo.exceptions import ValidationError


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def action_cancel(self):
        """
        Method inherited & qty adjustment process done for product & unlink move lines after that &
        move records get cancelled.
        """
        for production in self:
            finish_product_moves = production.move_finished_ids.filtered(lambda x: x.state != 'cancel')
            raw_material_product_moves = production.move_raw_ids.filtered(lambda x: x.state != 'cancel')
            all_moves = finish_product_moves + raw_material_product_moves
            for move in all_moves.filtered(lambda move: move.state == 'done'):
                for move_line in move.move_line_ids:
                    if move_line.product_id.type == 'consu':
                        # Product stock adjustment process when MO get cancelled
                        self.env['stock.quant']._update_available_quantity(product_id=move_line.product_id,
                                                                           location_id=move_line.location_id,
                                                                           quantity=move_line.quantity,
                                                                           lot_id=move_line.lot_id)
                        self.env['stock.quant']._update_available_quantity(product_id=move_line.product_id,
                                                                           location_id=move_line.location_dest_id,
                                                                           quantity=(move_line.quantity * -1),
                                                                           lot_id=move_line.lot_id)
                    move.move_line_ids.write({'state': 'confirmed'})
                    move.move_line_ids.unlink()
                    move.state = 'cancel'
            not_done_moves = all_moves.filtered(lambda move: move.state != 'done')
            not_done_moves and not_done_moves._action_cancel()
            # Work order records get cancelled & work center (time tracking) records get deleted.
            if production.workorder_ids:
                production.workorder_ids.action_cancel()
                production.workorder_ids.time_ids.unlink()
            # Stock Valuation records get deleted.
            # moves_all_records = production.move_raw_ids + production.move_finished_ids + production.scrap_ids.move_ids
            # stock_valuation_layer_records = moves_all_records.stock_valuation_layer_ids
            # if stock_valuation_layer_records:
            #     stock_valuation_layer_records.sudo().unlink()
        return super(MrpProduction, self).action_cancel()

    def cancel_mrp_production_orders(self):
        """
        - This method is called when Cancel MO called from action of list view of MO.
        - From this method firstly system find that if any done MO so for that product's qty adjustment process done & cancel MO,
        rest of the MO get cancelled without product's qty adjustment.
        """
        if self.filtered(lambda r: r.state == 'cancel'):
            raise ValidationError('One or many records are already cancelled.')
        for rec in self:
            rec.action_cancel()
