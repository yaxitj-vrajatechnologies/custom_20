from odoo import fields, models, _
from odoo.exceptions import UserError


class SupplierRebateApplyCredit(models.TransientModel):
    _name = 'supplier.rebate.apply.credit'
    _description = 'Apply Quarterly Supplier Credit Against Vendor Bill'

    rebate_id = fields.Many2one(
        'supplier.quarterly.rebate',
        required=True,
        readonly=True,
        help='Quarterly rebate to which this source document or credit application belongs.',
    )
    commercial_partner_id = fields.Many2one(related='rebate_id.credit_note_id.commercial_partner_id')
    company_id = fields.Many2one(related='rebate_id.company_id')
    bill_id = fields.Many2one(
        'account.move',
        required=True,
        domain="[('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('amount_residual', '>', 0), "
               "('commercial_partner_id', '=', commercial_partner_id), ('company_id', '=', company_id)]",
        help=(
            'Posted, open vendor bill to reconcile with the rebate credit. Supplier, company, '
            'currency and payable account must match.'
        ),
    )

    def action_apply(self):
        self.ensure_one()
        rebate, bill = self.rebate_id, self.bill_id
        credit = rebate.credit_note_id
        if not credit or credit.state != 'posted' or bill.state != 'posted':
            raise UserError(_('Both the vendor bill and supplier credit note must be posted.'))
        if bill.move_type != 'in_invoice':
            raise UserError(_('Select a vendor bill.'))
        if bill.company_id != credit.company_id or bill.commercial_partner_id != credit.commercial_partner_id:
            raise UserError(_('The selected bill must belong to the same supplier and company.'))
        if bill.currency_id != credit.currency_id:
            raise UserError(_('For this workflow, the vendor bill and rebate credit must have the same currency.'))
        payable_credit = credit.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable' and not l.reconciled)
        payable_bill = bill.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable' and not l.reconciled)
        if not payable_credit or not payable_bill:
            raise UserError(_('There are no unreconciled payable lines available.'))
        account_ids = set(payable_credit.mapped('account_id').ids) & set(payable_bill.mapped('account_id').ids)
        if len(account_ids) != 1:
            raise UserError(_('The credit note and vendor bill must use the same payable account.'))
        account_id = next(iter(account_ids))
        (payable_credit.filtered(lambda l: l.account_id.id == account_id) |
         payable_bill.filtered(lambda l: l.account_id.id == account_id)).reconcile()
        rebate.action_refresh_settlement()
        rebate.message_post(body=_('Applied supplier rebate credit to vendor bill %(bill)s.',
                                   bill=bill.display_name), subtype_xmlid='mail.mt_note')
        return {'type': 'ir.actions.act_window', 'res_model': 'supplier.quarterly.rebate',
                'res_id': rebate.id, 'view_mode': 'form'}
