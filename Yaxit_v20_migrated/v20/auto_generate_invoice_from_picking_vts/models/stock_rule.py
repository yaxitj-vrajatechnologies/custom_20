from collections import defaultdict
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, SUPERUSER_ID, _, Command
from odoo.addons.purchase_stock.models.stock_rule import StockRule
from odoo.addons.stock.models.stock_rule import ProcurementException
from odoo.tools import groupby


@api.model
def _run_buy(self, procurements):
    procurements_by_po_domain = defaultdict(list)
    errors = []
    for procurement, rule in procurements:
        company_id = rule.company_id or procurement.company_id

        seller_info = self._find_procurement_supplier(company_id, procurement)
        # procurement_partner context key used to set a partner without a pricelist as supplier
        procurement_partner = procurement.values.get('procurement_partner') or seller_info.get('partner_id') or self.env['res.partner']

        if not seller_info and self.env.context.get('from_orderpoint'):
            msg = _('There is no matching vendor price to generate the purchase order for product %s (no vendor defined, minimum quantity not reached, dates not valid, ...). Go on the product form and complete the list of vendors.', procurement.product_id.display_name)
            errors.append((procurement, msg))
        elif not (seller_info or procurement_partner):
            # If no supplier or procurement_partner, we cannot create a PO, but don't want to block SO
            moves = procurement.values.get('move_dest_ids') or self.env['stock.move']
            if moves.propagate_cancel:
                moves._action_cancel()
            moves.procure_method = 'make_to_stock'
            self._notify_responsible(procurement)
            continue

        procurement.values['supplier'] = seller_info  # Can be empty (in which case we use fallbacks for currency, delays ...)
        procurement.values['procurement_partner'] = procurement_partner  # Cannot be None
        procurement.values['propagate_cancel'] = rule.propagate_cancel

        domain = rule._make_po_get_domain(company_id, procurement.values, procurement_partner)
        procurements_by_po_domain[domain].append((procurement, rule))

    if errors:
        raise ProcurementException(errors)

    for domain, procurements_rules in procurements_by_po_domain.items():
        # Get the procurements for the current domain.
        # Get the rules for the current domain. Their only use is to create
        # the PO if it does not exist.
        procurements, rules = zip(*procurements_rules)

        # Get the set of procurement origin for the current domain.
        origins = set([p.origin for p in procurements if p.origin])
        # Check if a PO exists for the current domain.
        po = self.env['purchase.order'].sudo().search([dom for dom in domain], limit=1)
        company_id = rules[0].company_id or procurements[0].company_id
        if not po:
            positive_values = [p.values for p in procurements if p.uom_id.compare(p.product_qty, 0.0) >= 0]
            if positive_values:
                # We need a rule to generate the PO. However the rule generated
                # the same domain for PO and the _prepare_purchase_order method
                # should only uses the common rules's fields.
                vals = rules[0]._prepare_purchase_order(company_id, origins, positive_values)
                # The company_id is the same for all procurements since
                # _make_po_get_domain add the company in the domain.
                # Create the PO using the current logged-in user if the replenishment is triggered manually.
                # Otherwise, fallback to SUPERUSER_ID (e.g., PO generated from sales orders).
                user_id = (self.env.context.get('manual_replenishment') and self.env.uid) or SUPERUSER_ID
                po = self.env['purchase.order'].with_company(company_id).with_user(user_id).sudo().create(vals)
        else:
            reference_ids = set()
            for procurement in procurements:
                reference_ids |= set(procurement.values.get('reference_ids', self.env['stock.reference']).ids)
            # If a purchase order is found, adapt its `origin` field.
            po.reference_ids = [Command.link(ref_id) for ref_id in reference_ids]
            if po.origin:
                missing_origins = origins - set(po.origin.split(', '))
                if missing_origins:
                    po.write({'origin': po.origin + ', ' + ', '.join(missing_origins)})
            else:
                po.write({'origin': ', '.join(origins)})


        # Link the PO to the sale order(s) of these procurements (for new and existing POs)
        sale_orders = self.env['sale.order'].concat(*[
            p.values['group_id'].sale_id for p in procurements if p.values.get('group_id')
        ])
        if po and sale_orders:
            sale_orders.sudo().write({'purchase_order_ids': [Command.link(po.id)]})

        procurements_to_merge = self._get_procurements_to_merge(procurements)
        procurements = self._merge_procurements(procurements_to_merge)

        po_lines_by_product = {}
        grouped_po_lines = groupby(po.order_line.filtered(lambda l: not l.display_type), key=lambda l: l.product_id.id)
        for product, po_lines in grouped_po_lines:
            po_lines_by_product[product] = self.env['purchase.order.line'].concat(po_lines)
        po_line_values = []
        for procurement in procurements:
            po_lines = po_lines_by_product.get(procurement.product_id.id, self.env['purchase.order.line'])
            po_line = po_lines._find_candidate(*procurement)

            if po_line:
                # If the procurement can be merge in an existing line. Directly
                # write the new values on it.
                vals = self._update_purchase_order_line(procurement.product_id,
                    procurement.product_qty, procurement.uom_id, company_id,
                    procurement.values, po_line)
                po_line.sudo().write(vals)
            else:
                if procurement.uom_id.compare(procurement.product_qty, 0) <= 0:
                    # If procurement contains negative quantity, don't create a new line that would contain negative qty
                    continue
                # If it does not exist a PO line for current procurement.
                # Generate the create values for it and add it to a list in
                # order to create it in batch.
                po_line_values.append(self.env['purchase.order.line']._prepare_purchase_order_line_from_procurement(
                    *procurement, po))
                # Check if we need to advance the order date for the new line
                delay = procurement.values['supplier'].get('delay') or 0
                date_planned = po.date_planned or min(v['date_planned'] for v in po_line_values)
                order_date_planned = date_planned - relativedelta(days=delay)
                if fields.Date.to_date(order_date_planned) < fields.Date.to_date(po.date_order):
                    po.date_order = order_date_planned

        self.env['purchase.order.line'].sudo().create(po_line_values)


StockRule._run_buy = _run_buy
