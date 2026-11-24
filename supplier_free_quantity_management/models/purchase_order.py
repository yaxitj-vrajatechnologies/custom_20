from collections import defaultdict
from math import floor

from odoo import Command, api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare

# RPC contexts are caller-controlled. Only server automation can supply this
# identity token; a client passing skip_supplier_free_sync=True is not trusted.
_SUPPLIER_FREE_SYNC_TOKEN = object()
# Set while a purchase order create/write is running: line create/write/unlink
# then skip their own synchronization and the order synchronizes once at the end,
# after every one2many command of the form has been applied.
_SUPPLIER_FREE_DEFER_TOKEN = object()
_SUPPLIER_FREE_IDENTITY_FIELDS = ('is_supplier_free_line', 'supplier_free_rule_id', 'supplier_free_manual_override')
_SUPPLIER_FREE_PROTECTED_FIELDS = {'product_qty', 'price_unit', 'product_id', 'uom_id', 'tax_ids',
                                   'is_supplier_free_line', 'supplier_free_rule_id', 'supplier_free_manual_override'}


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    free_offer_line_count = fields.Integer(compute='_compute_free_offer_totals', string='Free Offer Lines')
    free_offer_quantity = fields.Float(compute='_compute_free_offer_totals', string='Total Free Units',
                                       help='Sum of free quantities; products may use different units of measure.')
    free_offer_received_quantity = fields.Float(compute='_compute_free_offer_totals', string='Free Units Received',
                                                help='Sum of delivered free quantities; products may use different units of measure.')

    @api.depends('order_line.is_supplier_free_line', 'order_line.product_qty',
                 'order_line.supplier_free_qty_received')
    def _compute_free_offer_totals(self):
        for order in self:
            free_lines = order.order_line.filtered('is_supplier_free_line')
            order.free_offer_line_count = len(free_lines.filtered(lambda line: line.product_qty > 0))
            order.free_offer_quantity = sum(free_lines.mapped('product_qty'))
            order.free_offer_received_quantity = sum(free_lines.mapped('supplier_free_qty_received'))

    def _supplier_free_desired(self):
        """Return {(rule ID, paid product ID, free product ID): (rule, quantity)}."""
        self.ensure_one()
        if not self.partner_id or not self.company_id:
            return {}
        # Offer dates are calendar days of the user, date_order is stored in UTC.
        day = (fields.Datetime.context_timestamp(self, self.date_order).date() if self.date_order
               else fields.Date.context_today(self))
        paid_lines = self.order_line.filtered(
            lambda l: l.product_id and not l.display_type and not l.is_supplier_free_line)
        if not paid_lines:
            return {}
        quantities = defaultdict(float)
        for line in paid_lines:
            # All thresholds are defined in the purchased product's default UoM.
            # Unsaved form lines may not carry a UoM when the UoM column is hidden.
            line_uom = line.uom_id or line.product_id.uom_id
            quantities[line.product_id.id] += line_uom._compute_quantity(
                line.product_qty, line.product_id.uom_id, round=False)
        rules = self.env['supplier.free.quantity.rule'].search([
            ('active', '=', True), ('company_id', '=', self.company_id.id),
            ('partner_id', 'child_of', self.partner_id.commercial_partner_id.id),
            ('purchase_product_id', 'in', list(quantities)),
            '|', ('date_start', '=', False), ('date_start', '<=', day),
            '|', ('date_end', '=', False), ('date_end', '>=', day),
        ])
        # Distinct free products can have independent promotions. For competing
        # quantity tiers of the same purchased/free product pair use only the
        # highest eligible tier (then highest priority, then smallest ID).
        chosen = {}
        for rule in rules:
            if not rule._matches(self, day):
                continue
            purchased_qty = quantities[rule.purchase_product_id.id]
            if rule.purchase_product_id.uom_id.compare(purchased_qty, rule.min_qty) < 0:
                continue
            key = (rule.purchase_product_id.id, rule.free_product_id.id)
            old = chosen.get(key)
            if not old or (rule.min_qty, -rule.priority, -rule.id) > (old.min_qty, -old.priority, -old.id):
                chosen[key] = rule
        desired = {}
        for (paid_id, free_id), rule in chosen.items():
            qty = quantities[paid_id]
            multiplier = max(0, floor((qty + 1e-9) / rule.min_qty)) if rule.calculation == 'repeat' else 1
            free_qty = multiplier * rule.free_qty
            if not rule.free_product_id.uom_id.is_zero(free_qty):
                desired[(rule.id, paid_id, free_id)] = (rule, free_qty)
        return desired

    def _supplier_free_line_vals(self, rule, qty):
        self.ensure_one()
        example = self.order_line.filtered(lambda line: not line.is_supplier_free_line
                                                        and line.product_id == rule.purchase_product_id)[:1]
        return {
            'order_id': self.id or False,
            'name': rule.name,
            'product_id': rule.free_product_id.id,
            'product_qty': qty,
            'uom_id': rule.free_product_id.uom_id.id,
            'price_unit': 0.0,
            'tax_ids': [Command.clear()],
            'date_planned': example.date_planned if example else (self.date_order or fields.Datetime.now()),
            'is_supplier_free_line': True,
            'supplier_free_rule_id': rule.id,
            'supplier_free_manual_override': False,
        }

    def _sync_supplier_free_lines(self, onchange=False):
        """Create, update and remove the automatic free lines of draft RFQs.

        With onchange=True only the form's virtual records are changed (a preview);
        the saved lines are synchronized when the order is saved.
        Confirmed purchase orders and manual overrides remain unchanged.
        """
        sync_line = self.env['purchase.order.line'].with_context(skip_supplier_free_sync=_SUPPLIER_FREE_SYNC_TOKEN)
        for order in self:
            if order.state not in ('draft', 'sent'):
                continue
            remaining = order._supplier_free_desired()
            free_lines = order.order_line.filtered('is_supplier_free_line')
            # A manual override belongs to the same product-pair offer even
            # when the qualifying tier changes; do not generate a second line.
            overridden_pairs = {
                (l.supplier_free_rule_id.purchase_product_id.id, l.product_id.id)
                for l in free_lines if l.supplier_free_manual_override
            }
            for key in list(remaining):
                if (key[1], key[2]) in overridden_pairs:
                    remaining.pop(key)
            obsolete = sync_line.browse()
            for line in free_lines.filtered(lambda l: not l.supplier_free_manual_override):
                pair = (line.supplier_free_rule_id.purchase_product_id.id, line.product_id.id)
                key = (line.supplier_free_rule_id.id,) + pair
                # Keep the line when another tier wins for the same
                # purchased/free product pair.
                match = key if key in remaining else next(
                    (candidate for candidate in remaining if candidate[1:] == pair), None)
                if match is None:
                    if onchange:
                        order.order_line -= line
                    else:
                        obsolete |= line
                    continue
                rule, qty = remaining.pop(match)
                free_uom = rule.free_product_id.uom_id
                updates = {}
                if free_uom.compare(line.product_qty, qty) != 0:
                    updates['product_qty'] = qty
                if line.uom_id != free_uom:
                    updates['uom_id'] = free_uom.id
                if line.price_unit:
                    updates['price_unit'] = 0.0
                if line.tax_ids:
                    updates['tax_ids'] = [Command.clear()]
                if not onchange and line.supplier_free_rule_id != rule:
                    updates['supplier_free_rule_id'] = rule.id
                    updates['name'] = order._supplier_free_line_vals(rule, qty)['name']
                if updates:
                    if onchange:
                        line.update(updates)
                    else:
                        line.with_context(skip_supplier_free_sync=_SUPPLIER_FREE_SYNC_TOKEN).write(updates)
            if obsolete:
                obsolete.with_context(skip_supplier_free_sync=_SUPPLIER_FREE_SYNC_TOKEN).unlink()
            for rule, qty in remaining.values():
                vals = order._supplier_free_line_vals(rule, qty)
                if onchange:
                    vals.pop('order_id', None)
                    order.order_line += self.env['purchase.order.line'].new(vals)
                else:
                    sync_line.create(vals)

    def _supplier_free_filter_line_commands(self, commands):
        """Drop form commands that create or delete automatic free lines.

        Free lines shown in an unsaved form are an onchange preview; the server
        regenerates or removes them after the paid lines are saved.
        """
        if not isinstance(commands, (list, tuple)):
            return commands
        removed_ids = [command[1] for command in commands
                       if isinstance(command, (list, tuple)) and len(command) > 1
                       and command[0] in (Command.DELETE, Command.UNLINK) and isinstance(command[1], int)]
        managed_ids = set(self.env['purchase.order.line'].browse(removed_ids).exists().filtered(
            lambda line: line.is_supplier_free_line and line.order_id in self
                         and line.order_id.state in ('draft', 'sent')).ids)
        result = []
        for command in commands:
            if isinstance(command, (list, tuple)) and command:
                if (command[0] == Command.CREATE and len(command) > 2 and isinstance(command[2], dict)
                        and (command[2].get('is_supplier_free_line') or command[2].get('supplier_free_rule_id'))):
                    continue
                if command[0] in (Command.DELETE, Command.UNLINK) and command[1] in managed_ids:
                    continue
            result.append(command)
        return result

    @api.onchange('partner_id', 'company_id', 'date_order', 'order_line')
    def _onchange_supplier_free_offers(self):
        if self.state in ('draft', 'sent'):
            # Onchange uses new / virtual records; no DB changes are committed.
            self._sync_supplier_free_lines(onchange=True)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('skip_supplier_free_sync') is _SUPPLIER_FREE_SYNC_TOKEN:
            return super().create(vals_list)
        vals_list = [
            dict(vals, order_line=self._supplier_free_filter_line_commands(vals['order_line']))
            if 'order_line' in vals else vals
            for vals in vals_list
        ]
        orders = super(PurchaseOrder, self.with_context(supplier_free_defer_sync=_SUPPLIER_FREE_DEFER_TOKEN)).create(
            vals_list)
        orders = orders.with_env(self.env)
        orders._sync_supplier_free_lines()
        return orders

    def write(self, vals):
        if self.env.context.get('skip_supplier_free_sync') is _SUPPLIER_FREE_SYNC_TOKEN:
            return super().write(vals)
        if 'order_line' in vals:
            vals = dict(vals, order_line=self._supplier_free_filter_line_commands(vals['order_line']))
        result = super(PurchaseOrder, self.with_context(supplier_free_defer_sync=_SUPPLIER_FREE_DEFER_TOKEN)).write(
            vals)
        if any(key in vals for key in ('partner_id', 'company_id', 'date_order', 'order_line')):
            self._sync_supplier_free_lines()
        return result

    def button_confirm(self):
        self._sync_supplier_free_lines()
        return super().button_confirm()

    def copy_data(self, default=None):
        # Free-line identity fields are copy=False. Copy only paid/section lines
        # and let create() regenerate offers for the new draft order.
        if default is not None and 'order_line' in default:
            return super().copy_data(default)
        values = []
        for order in self:
            defaults = dict(default or {}, order_line=[
                Command.create(vals)
                for vals in order.order_line.filtered(
                    lambda line: not line.is_supplier_free_line).copy_data()
            ])
            values.extend(super(PurchaseOrder, order).copy_data(defaults))
        return values

    def action_refresh_supplier_free_offers(self):
        if any(order.state not in ('draft', 'sent') for order in self):
            raise UserError(_('Offers can only be refreshed on draft RFQs.'))
        self._sync_supplier_free_lines()
        return True


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    is_supplier_free_line = fields.Boolean(string='Free Product', copy=False, index=True, readonly=True)
    supplier_free_rule_id = fields.Many2one('supplier.free.quantity.rule', string='Supplier Offer',
                                            copy=False, readonly=True, ondelete='restrict')
    supplier_free_manual_override = fields.Boolean(string='Manual Free Qty Override', copy=False,
                                                   readonly=True)
    supplier_free_can_override = fields.Boolean(compute='_compute_supplier_free_can_override')
    supplier_free_qty_received = fields.Float(compute='_compute_supplier_free_qty_received',
                                              string='Free Qty Received', digits='Product Unit')

    def _compute_supplier_free_can_override(self):
        allowed = self.env.user.has_group('supplier_free_quantity_management.group_supplier_free_override')
        for line in self:
            line.supplier_free_can_override = allowed

    @api.depends('product_qty', 'uom_id', 'company_id',
                 'order_id.partner_id', 'is_supplier_free_line')
    def _compute_price_unit_and_date_planned_and_name(self):
        free_lines = self.filtered('is_supplier_free_line')
        super(PurchaseOrderLine, self - free_lines)._compute_price_unit_and_date_planned_and_name()
        for line in free_lines:
            # The standard compute reprices lines on a quantity change, including
            # virtual onchange lines. A promotion must never use supplier/cost pricing.
            line.price_unit = line.technical_price_unit = 0.0
            line.discount = 0.0
            if not line.date_planned:
                line.date_planned = line.order_id.date_order or fields.Datetime.now()
            if not line.name:
                line.name = line.product_id.display_name

    def _supplier_free_value_unchanged(self, name, value):
        self.ensure_one()
        field = self._fields[name]
        if field.type == 'many2one':
            return self[name].id == (value or False)
        if name == 'tax_ids':
            if value is False or value is None:
                return not self.tax_ids
            ids = set(self.tax_ids.ids)
            for command in value:
                if command[0] == Command.SET:
                    ids = set(command[2])
                elif command[0] == Command.CLEAR:
                    ids.clear()
                elif command[0] == Command.LINK:
                    ids.add(command[1])
                elif command[0] == Command.UNLINK:
                    ids.discard(command[1])
                else:
                    return False
            return ids == set(self.tax_ids.ids)
        if field.type == 'float':
            return float_compare(self[name] or 0.0, value or 0.0, precision_digits=6) == 0
        return self[name] == value

    def _supplier_free_check_write_vals(self, vals):
        """Validate a write on one free line and return the values to apply."""
        self.ensure_one()
        vals = dict(vals)
        for name in _SUPPLIER_FREE_PROTECTED_FIELDS.intersection(vals):
            if self._supplier_free_value_unchanged(name, vals[name]):
                vals.pop(name)
        manual = vals.pop('supplier_free_manual_override', False) or self.supplier_free_manual_override
        if 'is_supplier_free_line' in vals or 'supplier_free_rule_id' in vals:
            raise AccessError(_('Free offer line identity cannot be changed manually.'))
        from_order_form = self.env.context.get('supplier_free_defer_sync') is _SUPPLIER_FREE_DEFER_TOKEN
        managed = {'price_unit', 'product_id', 'uom_id', 'tax_ids'}.intersection(vals)
        if managed:
            if not from_order_form:
                raise AccessError(_('Free offer product, price, taxes, and rule are managed automatically.'))
            # The order synchronization restores these values after saving.
            for name in managed:
                vals.pop(name)
        if 'product_qty' in vals:
            if from_order_form and not manual:
                # Quantity recalculated by the form preview, not typed by the user;
                # the order synchronization sets the authoritative value.
                vals.pop('product_qty')
            else:
                if not self.env.user.has_group('supplier_free_quantity_management.group_supplier_free_override'):
                    raise AccessError(_('Only Free Quantity Override users can change free quantities.'))
                if self.order_id.state not in ('draft', 'sent'):
                    raise UserError(_('Free quantities cannot be changed after the PO is confirmed.'))
                vals['supplier_free_manual_override'] = True
        return vals

    @api.depends('move_ids.state', 'move_ids.quantity', 'move_ids.uom_id',
                 'move_ids.location_id.usage', 'move_ids.location_dest_id.usage',
                 'uom_id', 'is_supplier_free_line')
    def _compute_supplier_free_qty_received(self):
        for line in self:
            line.supplier_free_qty_received = sum(
                (1 if move.location_id.usage == 'supplier' else -1)
                * move.uom_id._compute_quantity(move.quantity, line.uom_id, round=False)
                for move in line.move_ids if move.state == 'done'
                and (move.location_id.usage == 'supplier' or move.location_dest_id.usage == 'supplier')
            ) if line.is_supplier_free_line else 0.0

    @api.onchange('product_qty')
    def _onchange_supplier_free_qty_override(self):
        if self.is_supplier_free_line and self._origin and self._origin.id and self.product_qty != self._origin.product_qty:
            if self.env.user.has_group('supplier_free_quantity_management.group_supplier_free_override'):
                self.supplier_free_manual_override = True

    def _supplier_free_sync_deferred(self):
        context = self.env.context
        return (context.get('skip_supplier_free_sync') is _SUPPLIER_FREE_SYNC_TOKEN
                or context.get('supplier_free_defer_sync') is _SUPPLIER_FREE_DEFER_TOKEN)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('skip_supplier_free_sync') is not _SUPPLIER_FREE_SYNC_TOKEN and any(
                vals.get(name) for vals in vals_list for name in _SUPPLIER_FREE_IDENTITY_FIELDS
        ):
            raise AccessError(_('Free offer lines must be created by the supplier offer automation.'))
        lines = super().create(vals_list)
        if not self._supplier_free_sync_deferred():
            lines.order_id._sync_supplier_free_lines()
        return lines

    def write(self, vals):
        if self.env.context.get('skip_supplier_free_sync') is _SUPPLIER_FREE_SYNC_TOKEN:
            return super().write(vals)
        free_lines = self.filtered('is_supplier_free_line')
        if free_lines and _SUPPLIER_FREE_PROTECTED_FIELDS.intersection(vals):
            if len(self) > 1:
                for line in self:
                    line.write(vals)
                return True
            vals = self._supplier_free_check_write_vals(vals)
        elif any(vals.get(name) for name in _SUPPLIER_FREE_IDENTITY_FIELDS):
            raise AccessError(_('Free offer line identity cannot be changed manually.'))
        result = super().write(vals)
        if not self._supplier_free_sync_deferred() and any(
                key in vals for key in ('product_qty', 'product_id', 'uom_id', 'order_id')
        ):
            self.order_id._sync_supplier_free_lines()
        return result

    def unlink(self):
        if self.env.context.get('skip_supplier_free_sync') is not _SUPPLIER_FREE_SYNC_TOKEN and self.filtered(
                'is_supplier_free_line'):
            raise UserError(
                _('Free offer lines are controlled by offer rules. Change the paid quantity or refresh offers.'))
        orders = self.order_id
        result = super().unlink()
        if not self._supplier_free_sync_deferred():
            orders.exists()._sync_supplier_free_lines()
        return result

    def _find_candidate(self, *args, **kwargs):
        # Replenishment must never add procured quantities to a free offer line.
        return super(PurchaseOrderLine, self.filtered(lambda line: not line.is_supplier_free_line))._find_candidate(
            *args, **kwargs)

    def _prepare_account_move_line(self, move=False):
        vals = super()._prepare_account_move_line(move)
        if self.is_supplier_free_line:
            vals['price_unit'] = 0.0
        return vals
