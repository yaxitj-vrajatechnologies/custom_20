from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    supplier_rebate_id = fields.Many2one(
        'supplier.quarterly.rebate',
        string='Quarterly Supplier Rebate',
        copy=False,
        index=True,
        readonly=True,
        help=(
            'Quarterly supplier rebate that generated this vendor credit note. These credit notes '
            'are excluded from rebate purchase totals.'
        ),
    )
