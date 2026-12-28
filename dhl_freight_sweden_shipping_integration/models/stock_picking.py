# -*- coding: utf-8 -*-
from odoo import models, fields


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    # ── Cash on delivery (per delivery order, so a backorder is not charged twice)
    dhl_freight_sweden_cod_amount = fields.Float(
        string="DHL COD Amount", copy=False,
        help="Amount DHL collects from the recipient for THIS delivery order (whole SEK, decimals are rounded).\n"
             "Leave 0: when the shipment is booked, Odoo fills in the value (incl. tax) of the products in this "
             "delivery order only. A value you enter yourself is never overwritten.\n"
             "Used only when Cash on Delivery is enabled on the DHL Freight Sweden shipping method."
    )
    dhl_freight_sweden_cod_reference = fields.Char(
        string="DHL COD Reference", copy=False,
        help="Reference shown on the Bankgiro/Plusgiro payment (max 35 characters).\n"
             "Leave empty to use the source document (sales order number)."
    )

    # ── Customs / commercial invoice
    dhl_freight_sweden_invoice_type = fields.Selection(
        [('CommercialInvoice', 'Commercial Invoice'), ('ProformaInvoice', 'Proforma Invoice')],
        string="DHL Invoice Type", default='CommercialInvoice', copy=False,
        help="Commercial: the invoice is used for payment. Proforma: for customs purposes only.\n"
             "Used only when Customs Handling is selected on the shipping method."
    )
    dhl_freight_sweden_invoice_number = fields.Char(
        string="DHL Invoice Number", copy=False,
        help="Number of the invoice sent to customs (max 35 characters).\n"
             "Leave empty: when the shipment is booked, the latest posted customer invoice of the sales order is used."
    )
    dhl_freight_sweden_invoice_date = fields.Date(
        string="DHL Invoice Date", copy=False,
        help="Date of the customs invoice. Leave empty to use the date of the posted customer invoice."
    )
    dhl_freight_sweden_invoice_amount = fields.Float(
        string="DHL Invoice Amount", copy=False,
        help="Invoice amount declared to customs for THIS delivery order (excl. tax).\n"
             "Leave 0: when the shipment is booked, Odoo fills in the value of the products in this delivery order. "
             "A value you enter yourself is never overwritten."
    )

    def dhl_freight_sweden_get_currency(self):
        """Return the currency of the sales order, or the company currency when there is no sales order."""
        self.ensure_one()
        return self.sale_id.currency_id or self.company_id.currency_id

    def dhl_freight_sweden_get_move_value(self, move, include_tax=True):
        """Return the value of one stock move: sales price of its sale line x quantity of this delivery order."""
        quantity = move.quantity or move.product_uom_qty
        sale_line = move.sale_line_id
        if sale_line and sale_line.product_uom_qty:
            line_total = sale_line.price_total if include_tax else sale_line.price_subtotal
            return line_total / sale_line.product_uom_qty * quantity
        return move.product_id.lst_price * quantity

    def dhl_freight_sweden_get_goods_value(self, include_tax=True):
        """Return the value of the products in this delivery order only (not the whole sales order)."""
        self.ensure_one()
        moves = self.move_ids.filtered(lambda m: m.state != 'cancel')
        return round(sum(self.dhl_freight_sweden_get_move_value(move, include_tax) for move in moves), 2)

    def dhl_freight_sweden_get_cod_amount(self):
        """Return the COD amount. When empty, store the value of this delivery order (manual edits are kept)."""
        self.ensure_one()
        if not self.dhl_freight_sweden_cod_amount:
            self.dhl_freight_sweden_cod_amount = self.dhl_freight_sweden_get_goods_value(include_tax=True)
        return self.dhl_freight_sweden_cod_amount

    def dhl_freight_sweden_get_invoice_amount(self):
        """Return the customs invoice amount. When empty, store the value excl. tax of this delivery order."""
        self.ensure_one()
        if not self.dhl_freight_sweden_invoice_amount:
            self.dhl_freight_sweden_invoice_amount = self.dhl_freight_sweden_get_goods_value(include_tax=False)
        return self.dhl_freight_sweden_invoice_amount

    def dhl_freight_sweden_set_invoice_details(self):
        """Fill invoice number/date from the latest posted customer invoice when they are empty (manual values are kept)."""
        self.ensure_one()
        if self.dhl_freight_sweden_invoice_number and self.dhl_freight_sweden_invoice_date:
            return
        invoices = self.sale_id.invoice_ids.filtered(
            lambda inv: inv.state == 'posted' and inv.move_type == 'out_invoice'
        ).sorted('invoice_date', reverse=True)
        if not invoices:
            return
        if not self.dhl_freight_sweden_invoice_number:
            self.dhl_freight_sweden_invoice_number = invoices[0].name
        if not self.dhl_freight_sweden_invoice_date:
            self.dhl_freight_sweden_invoice_date = invoices[0].invoice_date

    def action_dhl_freight_sweden_reprint_documents(self):
        """Button: download the label and documents of the booked DHL shipment again."""
        self.ensure_one()
        self.carrier_id.dhl_freight_sweden_reprint_documents(self)
