from datetime import date, timedelta
import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class SupplierRebateAgreement(models.Model):
    _name = 'supplier.rebate.agreement'
    _description = 'Supplier Rebate Agreement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        required=True,
        tracking=True,
        help='Reference used to identify this agreement or quarterly rebate.',
    )
    partner_id = fields.Many2one(
        'res.partner',
        required=True,
        tracking=True,
        domain=[('supplier_rank', '>', 0)],
        help='Supplier whose eligible purchases and refunds are covered by this agreement.',
    )
    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company,
        help='Company owning the agreement and its rebate accounting documents.',
        tracking=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='company_id.currency_id',
        store=True,
        help='Company currency used for eligible totals, rebates and settlement amounts.',
    )
    date_start = fields.Date(
        required=True,
        help='First date covered by the agreement, inclusive.',
        tracking=True,
    )
    date_end = fields.Date(
        required=True,
        help='Last date covered by the agreement, inclusive.',
        tracking=True,
    )
    calculation_type = fields.Selection(
        [
            ('fixed', 'Fixed Amount'),
            ('percentage', 'Percentage'),
        ],
        default='percentage',
        required=True,
        tracking=True,
        help=(
            'Use a fixed rebate amount or a percentage of the full eligible quarterly total once '
            'the minimum is reached.'
        ),
    )
    fixed_amount = fields.Monetary(
        currency_field='currency_id',
        help=(
            'Fixed rebate earned per qualifying quarter, in company currency. No rebate is earned '
            'without positive eligible purchases.'
        ),
        tracking=True,
    )
    percentage = fields.Float(
        string='Percentage (%)',
        required=True,
        digits=(16, 4),
        help=(
            'Percentage of the full eligible quarterly total earned after the minimum is reached. '
            'Enter a value from 0 to 100.'
        ),
        tracking=True,
    )
    minimum_eligible_amount = fields.Monetary(
        string='Minimum Eligible Purchase Amount',
        currency_field='currency_id',
        required=True,
        default=0.0,
        tracking=True,
        help=(
            'Minimum quarterly eligible untaxed total in company currency, after product/category '
            'filters and vendor refunds. Reaching this amount qualifies for the rebate on the '
            'full eligible total. Zero disables the minimum; positive eligible purchases are '
            'still required.'
        ),
    )
    basis = fields.Selection(
        [
            ('purchase', 'Confirmed Purchase Orders'),
            ('bill', 'Posted Vendor Bills'),
        ],
        default='bill',
        required=True,
        help=(
            'Use confirmed purchase order dates or posted vendor bill accounting dates. '
            'Bill-based totals subtract eligible supplier refunds.'
        ),
        tracking=True,
    )
    settlement_method = fields.Selection(
        [
            ('credit', 'Supplier Credit Note'),
            ('bank', 'Bank Refund'),
        ],
        default='credit',
        required=True,
        tracking=True,
        help=(
            'Supplier Credit Note: the credit is applied against vendor bills. '
            'Bank Refund: the supplier pays the rebate to your bank account.'
        ),
    )
    rebate_account_id = fields.Many2one(
        'account.account',
        string='Rebate Contra-Purchase Account',
        required=True,
        check_company=True,
        domain="[('active', '=', True)]",
        help='Account credited by the vendor refund. Choose the account with your accountant.',
        tracking=True,
    )
    purchase_journal_id = fields.Many2one(
        'account.journal',
        required=True,
        check_company=True,
        domain="[('type', '=', 'purchase')]",
        help='Purchase journal where rebate vendor credit notes will be created.',
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('active', 'Active'),
            ('closed', 'Closed'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        tracking=True,
        required=True,
        copy=False,
        help='Current workflow stage of this record.',
    )
    rebate_ids = fields.One2many(
        'supplier.quarterly.rebate',
        'agreement_id',
        help='Quarterly rebate records linked to this agreement.',
    )
    rebate_count = fields.Integer(
        compute='_compute_rebate_count',
        help='Number of quarterly rebate records linked to this agreement.',
    )
    eligibility_type = fields.Selection(
        [
            ('all', 'All Products'),
            ('products', 'Selected Products'),
            ('categories', 'Selected Categories'),
            ('products_categories', 'Selected Products or Categories'),
        ],
        required=True,
        default='all',
        tracking=True,
        help=(
            'Include all products, selected product variants, selected categories and '
            'descendants, or the union of products and categories.'
        ),
    )
    product_ids = fields.Many2many(
        'product.product',
        string='Eligible Products',
        check_company=True,
        help='Product variants eligible for this agreement when product filtering is selected.',
        tracking=True,
    )
    category_ids = fields.Many2many(
        'product.category',
        string='Eligible Categories',
        help='Includes all descendant categories.',
        tracking=True,
    )
    automatic_processing = fields.Boolean(
        string='Automatic Quarter-End Processing',
        tracking=True,
        help=(
            'Daily, create and calculate missing completed quarters from the agreement start. '
            'Existing rebates are skipped. Confirmation and approval remain manual.'
        ),
    )

    @api.constrains('eligibility_type', 'product_ids', 'category_ids')
    def _check_eligibility(self):
        for rec in self:
            if rec.eligibility_type == 'products' and not rec.product_ids:
                raise ValidationError(_('Select at least one eligible product.'))
            if rec.eligibility_type == 'categories' and not rec.category_ids:
                raise ValidationError(_('Select at least one eligible category.'))
            if (rec.eligibility_type == 'products_categories'
                    and not (rec.product_ids or rec.category_ids)):
                raise ValidationError(_('Select at least one eligible product or category.'))

    def _eligible_lines(self, lines):
        """Keep product lines matching the agreement; a combined selection is a union."""
        self.ensure_one()
        lines = lines.filtered(lambda line: line.display_type in (False, 'product'))
        if self.eligibility_type == 'all':
            return lines
        categories = self.env['product.category']
        if self.eligibility_type in ('categories', 'products_categories'):
            categories = categories.search([('id', 'child_of', self.category_ids.ids)])
        return lines.filtered(lambda line: line.product_id and (
                (self.eligibility_type in ('products', 'products_categories')
                 and line.product_id in self.product_ids)
                or line.product_id.categ_id in categories))

    @api.model
    def _cron_process_quarter_end(self):
        """Catch up missing completed calendar quarters without changing existing rebates."""
        today = fields.Date.today()
        agreements = self.search([
            ('state', '=', 'active'), ('automatic_processing', '=', True),
            ('date_start', '<', today),
        ], order='id')
        Rebate = self.env['supplier.quarterly.rebate']
        processed = 0
        for agreement in agreements:
            year, quarter = agreement.date_start.year, (agreement.date_start.month - 1) // 3 + 1
            while True:
                period_start = date(year, (quarter - 1) * 3 + 1, 1)
                next_start = date(year + 1, 1, 1) if quarter == 4 else date(year, quarter * 3 + 1, 1)
                # Stop after the agreement end and before the first quarter not yet completed.
                if period_start > agreement.date_end or next_start > today:
                    break
                if not Rebate.search_count([
                    ('agreement_id', '=', agreement.id), ('year', '=', year),
                    ('quarter', '=', str(quarter))]):
                    try:
                        with self.env.cr.savepoint():
                            Rebate.with_company(agreement.company_id).create({
                                'agreement_id': agreement.id, 'year': year, 'quarter': str(quarter),
                            }).action_calculate()
                    except Exception:
                        _logger.exception('Quarter-end rebate failed: agreement %s, %s Q%s',
                                          agreement.id, year, quarter)
                    processed += 1
                    if processed >= 100:
                        return
                year, quarter = (year + 1, 1) if quarter == 4 else (year, quarter + 1)

    @api.depends('rebate_ids')
    def _compute_rebate_count(self):
        for rec in self:
            rec.rebate_count = len(rec.rebate_ids)

    @api.constrains('date_start', 'date_end', 'percentage', 'fixed_amount', 'calculation_type',
                    'minimum_eligible_amount')
    def _check_values(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_start > rec.date_end:
                raise ValidationError(_('Agreement end date must be on or after start date.'))
            if rec.calculation_type == 'percentage' and not 0 < rec.percentage <= 100:
                raise ValidationError(_('Rebate percentage must be greater than 0 and at most 100.'))
            if rec.calculation_type == 'fixed' and rec.fixed_amount <= 0:
                raise ValidationError(_('Fixed rebate amount must be greater than zero.'))
            if rec.minimum_eligible_amount < 0:
                raise ValidationError(_('Minimum eligible purchase amount cannot be negative.'))

    def write(self, vals):
        # Same fields the form makes read-only after activation.
        locked = {'name', 'partner_id', 'company_id', 'date_start', 'date_end', 'calculation_type',
                  'fixed_amount', 'percentage', 'basis', 'minimum_eligible_amount',
                  'settlement_method', 'eligibility_type', 'product_ids', 'category_ids',
                  'purchase_journal_id', 'rebate_account_id'}
        if locked.intersection(vals) and any(rec.state != 'draft' for rec in self):
            raise UserError(_('Agreement terms can only be changed on draft agreements.'))
        return super().write(vals)

    @api.constrains('partner_id', 'company_id', 'date_start', 'date_end', 'state')
    def _check_overlap(self):
        for rec in self.filtered(lambda r: r.state == 'active'):
            overlaps = self.search_count([
                ('id', '!=', rec.id), ('state', '=', 'active'),
                ('partner_id', '=', rec.partner_id.id),
                ('company_id', '=', rec.company_id.id),
                ('date_start', '<=', rec.date_end), ('date_end', '>=', rec.date_start),
            ])
            if overlaps:
                raise ValidationError(_('An active rebate agreement overlaps for this supplier and company.'))

    def action_activate(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only draft agreements can be activated.'))
            rec.state = 'active'

    def action_close(self):
        if any(rec.state != 'active' for rec in self):
            raise UserError(_('Only active agreements can be closed.'))
        self.write({'state': 'closed'})

    def action_cancel(self):
        for rec in self:
            if rec.rebate_ids.filtered(lambda r: r.state not in ('draft', 'cancelled')):
                raise UserError(_('An agreement with ongoing rebates cannot be cancelled.'))
            rec.state = 'cancelled'

    def action_view_rebates(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Quarterly Rebates'),
            'res_model': 'supplier.quarterly.rebate', 'view_mode': 'list,form',
            'domain': [('agreement_id', '=', self.id)],
            'context': {'default_agreement_id': self.id},
        }


class SupplierQuarterlyRebate(models.Model):
    _name = 'supplier.quarterly.rebate'
    _description = 'Supplier Quarterly Rebate'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, quarter desc, id desc'
    _check_company_auto = True

    _agreement_quarter_unique = models.Constraint(
        'UNIQUE(agreement_id, year, quarter)',
        'A rebate already exists for this agreement and quarter.',
    )

    name = fields.Char(
        default='New',
        required=True,
        copy=False,
        readonly=True,
        help='Reference used to identify this agreement or quarterly rebate.',
        tracking=True,
    )
    agreement_id = fields.Many2one(
        'supplier.rebate.agreement',
        required=True,
        check_company=True,
        tracking=True,
        help=(
            'Supplier agreement defining eligibility, minimum purchases, calculation and '
            'settlement settings.'
        ),
    )
    partner_id = fields.Many2one(
        'res.partner',
        related='agreement_id.partner_id',
        store=True,
        help='Supplier whose eligible purchases and refunds are covered by this agreement.',
    )
    settlement_method = fields.Selection(
        related='agreement_id.settlement_method',
        help=(
            'Supplier Credit Note: the credit is applied against vendor bills. '
            'Bank Refund: the supplier pays the rebate to your bank account.'
        ),
    )
    company_id = fields.Many2one(
        'res.company',
        compute='_compute_company_id',
        default=lambda self: self._default_company_id(),
        required=True,
        store=True,
        help='Defaults to the active company before an agreement is selected; then follows the agreement company.',
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='company_id.currency_id',
        store=True,
        help='Company currency used for eligible totals, rebates and settlement amounts.',
    )
    year = fields.Integer(
        required=True,
        default=lambda self: fields.Date.today().year,
        help='Calendar year of the rebate period, from 2000 through 2100.',
        tracking=True,
    )
    quarter = fields.Selection(
        [
            ('1', 'Q1'),
            ('2', 'Q2'),
            ('3', 'Q3'),
            ('4', 'Q4'),
        ],
        required=True,
        help=(
            'Calendar quarter: Q1 January-March, Q2 April-June, Q3 July-September, or Q4 '
            'October-December.'
        ),
        tracking=True,
    )
    date_start = fields.Date(
        compute='_compute_period',
        store=True,
        help='First day of the selected calendar quarter.',
    )
    date_end = fields.Date(
        compute='_compute_period',
        store=True,
        help='Last day of the selected calendar quarter.',
    )
    po_line_ids = fields.One2many(
        'supplier.rebate.purchase.line',
        'rebate_id',
        readonly=True,
        help=(
            'Confirmed purchase orders included in the latest calculation, with their eligible '
            'amounts in company currency.'
        ),
    )
    bill_line_ids = fields.One2many(
        'supplier.rebate.bill.line',
        'rebate_id',
        readonly=True,
        help=(
            'Posted bills and supplier refunds included in the latest calculation. '
            'Rebate-generated credits are excluded.'
        ),
    )
    eligible_amount = fields.Monetary(
        currency_field='currency_id',
        readonly=True,
        copy=False,
        help=(
            'Eligible untaxed quarterly total in company currency after product filters and '
            'applicable supplier refunds, floored at zero.'
        ),
        tracking=True,
    )
    minimum_eligible_amount = fields.Monetary(
        related='agreement_id.minimum_eligible_amount',
        currency_field='currency_id',
        help='Quarterly minimum eligible amount required by the agreement, in company currency.',
    )
    minimum_reached = fields.Boolean(
        compute='_compute_minimum_reached',
        help=(
            'Whether the eligible quarterly total reaches the agreement minimum at currency '
            'precision.'
        ),
    )
    expected_amount = fields.Monetary(
        currency_field='currency_id',
        readonly=True,
        copy=False,
        help=(
            'Calculated fixed or percentage rebate. Zero if eligible purchases are absent or the '
            'minimum is not reached.'
        ),
        tracking=True,
    )
    actual_amount = fields.Monetary(
        currency_field='currency_id',
        tracking=True,
        help=(
            'Supplier-confirmed rebate in company currency. A difference from the expected amount '
            'requires an explanation; a positive rebate requires the purchase minimum.'
        ),
    )
    actual_confirmed = fields.Boolean(
        default=False,
        copy=False,
        help=(
            'Tick after checking the actual amount against the supplier confirmation. Required '
            'before submission.'
        ),
        tracking=True,
    )
    difference = fields.Monetary(
        compute='_compute_difference',
        currency_field='currency_id',
        help='Actual rebate minus expected rebate, in company currency.',
    )
    difference_reason = fields.Text(
        help='Explain why the supplier-confirmed actual rebate differs from the expected rebate.',
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('calculated', 'Calculated'),
            ('approved', 'Approved'),
            ('settling', 'Settlement Processing'),
            ('settled', 'Settled'),
            ('cancelled', 'Cancelled'),
        ],
        default='draft',
        required=True,
        tracking=True,
        copy=False,
        help='Current workflow stage of this record.',
    )
    approval_user_id = fields.Many2one(
        'res.users',
        readonly=True,
        copy=False,
        help='Rebate approver who approved this quarterly rebate.',
        tracking=True,
    )
    approval_date = fields.Datetime(
        readonly=True,
        copy=False,
        help='Date and time when the quarterly rebate was approved.',
        tracking=True,
    )
    vendor_ref = fields.Char(
        string='Supplier Credit Note Reference',
        help='Supplier credit note reference to copy onto the generated accounting document.',
        tracking=True,
    )
    credit_note_id = fields.Many2one(
        'account.move',
        readonly=True,
        copy=False,
        check_company=True,
        help='Vendor credit note generated for this rebate. Review and post it through Accounting.',
        tracking=True,
    )
    settled_amount = fields.Monetary(
        compute='_compute_settlement',
        currency_field='currency_id',
        help=(
            'Amount reconciled on the posted rebate credit note, limited to the actual rebate '
            'amount.'
        ),
    )
    outstanding_amount = fields.Monetary(
        compute='_compute_settlement',
        currency_field='currency_id',
        help='Actual rebate still unreconciled after approval. Zero before approval.',
    )
    settlement_status = fields.Selection(
        [
            ('none', 'Not Settled'),
            ('partial', 'Partially Settled'),
            ('full', 'Settled'),
        ],
        compute='_compute_settlement',
        help=(
            'Settlement progress based on the posted credit note residual: not settled, partially '
            'settled, or settled.'
        ),
    )
    notes = fields.Text(
        help='Internal notes supporting review, approval and settlement of this rebate.',
        tracking=True,
    )

    @api.model
    def _default_company_id(self):
        agreement = self.env['supplier.rebate.agreement'].browse(
            self.env.context.get('default_agreement_id'))
        return agreement.company_id or self.env.company

    @api.depends('agreement_id.company_id')
    def _compute_company_id(self):
        for rec in self:
            rec.company_id = rec.agreement_id.company_id or self.env.company

    @api.depends('eligible_amount', 'minimum_eligible_amount', 'currency_id.rounding')
    def _compute_minimum_reached(self):
        for rec in self:
            # The web client computes this on an empty New form and when the
            # agreement is cleared. A related currency does not exist yet.
            rec.minimum_reached = bool(rec.agreement_id and rec.currency_id) and rec.currency_id.compare_amounts(
                rec.eligible_amount, rec.minimum_eligible_amount) >= 0

    def _check_minimum_for_payment(self):
        for rec in self:
            if not rec.agreement_id or not rec.currency_id:
                raise UserError(_('Select a rebate agreement before submitting or processing the rebate.'))
            if not rec.minimum_reached and not rec.currency_id.is_zero(rec.actual_amount):
                raise UserError(_('No rebate can be granted before the minimum eligible purchase amount is reached.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('supplier.quarterly.rebate') or 'New'
        return super().create(vals_list)

    @api.depends('year', 'quarter')
    def _compute_period(self):
        for rec in self:
            if not rec.year or not rec.quarter:
                rec.date_start = False
                rec.date_end = False
                continue
            month = (int(rec.quarter) - 1) * 3 + 1
            start = date(rec.year, month, 1)
            end = date(rec.year + 1, 1, 1) - timedelta(days=1) if month == 10 else date(rec.year, month + 3,
                                                                                        1) - timedelta(days=1)
            rec.date_start, rec.date_end = start, end

    @api.depends('actual_amount', 'expected_amount')
    def _compute_difference(self):
        for rec in self:
            rec.difference = rec.actual_amount - rec.expected_amount

    @api.depends('credit_note_id.amount_residual', 'credit_note_id.amount_total',
                 'credit_note_id.state', 'actual_amount', 'credit_note_id.payment_state',
                 'state', 'currency_id.rounding')
    def _compute_settlement(self):
        for rec in self:
            if not rec.currency_id:
                # Empty New form: no company currency yet.
                rec.settled_amount = rec.outstanding_amount = 0.0
                rec.settlement_status = 'none'
                continue
            move = rec.credit_note_id
            # A reversed credit note is reconciled with its reversal, not settled by the supplier.
            if not move or move.state != 'posted' or move.payment_state == 'reversed':
                settled = 0.0
            else:
                settled = min(rec.actual_amount, max(0.0, move.amount_total - move.amount_residual))
            approved = rec.state in ('approved', 'settling', 'settled')
            rec.settled_amount = settled
            rec.outstanding_amount = max(0.0, rec.actual_amount - settled) if approved else 0.0
            if approved and rec.currency_id.is_zero(rec.outstanding_amount):
                rec.settlement_status = 'full'
            elif rec.currency_id.is_zero(settled):
                rec.settlement_status = 'none'
            else:
                rec.settlement_status = 'partial'

    @api.constrains('year', 'quarter', 'agreement_id')
    def _check_quarter(self):
        for rec in self:
            if not 2000 <= rec.year <= 2100:
                raise ValidationError(_('Year must be between 2000 and 2100.'))
            if rec.agreement_id.date_start and rec.date_end and (
                    rec.date_end < rec.agreement_id.date_start or rec.date_start > rec.agreement_id.date_end):
                raise ValidationError(_('Selected quarter is outside the agreement dates.'))

    @api.constrains('actual_amount')
    def _check_actual(self):
        for rec in self:
            if rec.actual_amount < 0:
                raise ValidationError(_('Actual rebate cannot be negative.'))

    def write(self, vals):
        # Same rules as the form: period only in draft, amounts only before submission.
        if {'agreement_id', 'year', 'quarter'}.intersection(vals) and any(
                rec.state != 'draft' for rec in self):
            raise UserError(_('The agreement and quarter can only be changed on draft rebates.'))
        if {'actual_amount', 'actual_confirmed', 'difference_reason'}.intersection(vals) and any(
                rec.state not in ('draft', 'calculated') for rec in self):
            raise UserError(_('An approved rebate is locked. Reverse/cancel '
                              'its accounting documents to make changes.'))
        if 'vendor_ref' in vals and any(rec.credit_note_id for rec in self):
            raise UserError(_('The supplier reference cannot be changed after the credit note is created.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_processed(self):
        if any(rec.state not in ('draft', 'cancelled') for rec in self):
            raise UserError(_('Only draft or cancelled rebates can be deleted.'))

    def action_calculate(self):
        for rec in self:
            if rec.state not in ('draft', 'calculated'):
                raise UserError(_('Only draft or calculated rebates can be recalculated.'))
            agreement = rec.agreement_id
            if agreement.state != 'active':
                raise UserError(_('Activate the agreement before calculating rebates.'))
            start = max(rec.date_start, agreement.date_start)
            end = min(rec.date_end, agreement.date_end)
            if start > end:
                raise UserError(_('The agreement does not cover this quarter.'))
            rec.po_line_ids.unlink()
            rec.bill_line_ids.unlink()
            total = 0.0
            if agreement.basis == 'purchase':
                orders = self.env['purchase.order'].search([
                    ('partner_id', 'child_of', agreement.partner_id.commercial_partner_id.id),
                    ('company_id', '=', rec.company_id.id), ('state', 'in', ('purchase', 'done')),
                    ('date_order', '>=', fields.Datetime.to_string(start)),
                    ('date_order', '<', fields.Datetime.to_string(end + timedelta(days=1))),
                ])
                for order in orders:
                    lines = agreement._eligible_lines(order.order_line)
                    if not lines:
                        continue
                    value = order.currency_id._convert(sum(lines.mapped('price_subtotal')), rec.currency_id,
                                                       rec.company_id, fields.Date.to_date(order.date_order))
                    self.env['supplier.rebate.purchase.line'].create({
                        'rebate_id': rec.id, 'purchase_id': order.id, 'eligible_amount': value})
                    total += value
            else:
                moves = self.env['account.move'].search([
                    ('commercial_partner_id', '=', agreement.partner_id.commercial_partner_id.id),
                    ('company_id', '=', rec.company_id.id),
                    ('move_type', 'in', ('in_invoice', 'in_refund')),
                    ('state', '=', 'posted'), ('supplier_rebate_id', '=', False),
                    ('date', '>=', start), ('date', '<=', end),
                ])
                # Reversals of rebate credit notes are bills of the rebate itself, not purchases.
                moves = moves.filtered(lambda m: not m.reversed_entry_id.supplier_rebate_id)
                for move in moves:
                    lines = agreement._eligible_lines(move.invoice_line_ids)
                    if not lines:
                        continue
                    # Posted balance is already signed (refunds negative) and in company currency.
                    value = sum(lines.mapped('balance'))
                    self.env['supplier.rebate.bill.line'].create({
                        'rebate_id': rec.id, 'move_id': move.id, 'eligible_amount': value})
                    total += value
            total = rec.currency_id.round(max(0.0, total))
            if rec.currency_id.is_zero(total) or rec.currency_id.compare_amounts(
                    total, agreement.minimum_eligible_amount) < 0:
                expected = 0.0
            elif agreement.calculation_type == 'fixed':
                expected = agreement.fixed_amount
            else:
                expected = total * agreement.percentage / 100.0
            rec.write({'eligible_amount': total,
                       'expected_amount': rec.currency_id.round(expected),
                       'actual_amount': rec.currency_id.round(expected),
                       'actual_confirmed': False, 'state': 'calculated'})

    def action_approve(self):
        self._check_minimum_for_payment()
        for rec in self:
            if rec.state != 'calculated':
                raise UserError(_('Calculate the rebate before approving it.'))
            if not rec.actual_confirmed:
                raise UserError(_('Tick Actual Amount Confirmed after checking the supplier amount.'))
            if rec.currency_id.compare_amounts(rec.actual_amount, rec.expected_amount) and not rec.difference_reason:
                raise UserError(_('Enter the reason for the difference between expected and actual rebate.'))
            # A zero rebate has nothing to settle, so it is closed on approval.
            rec.write({'state': 'settled' if rec.currency_id.is_zero(rec.actual_amount) else 'approved',
                       'approval_user_id': self.env.user.id,
                       'approval_date': fields.Datetime.now()})

    def action_create_credit_note(self):
        self.ensure_one()
        if not self.env.user.has_group('account.group_account_invoice'):
            raise UserError(_('Accounting permissions are required to create vendor credit notes.'))
        if self.state not in ('approved', 'settling'):
            raise UserError(_('Approve the rebate before creating its credit note.'))
        if self.credit_note_id:
            return self.action_view_credit_note()
        self._check_minimum_for_payment()
        if self.currency_id.is_zero(self.actual_amount):
            raise UserError(_('A zero rebate does not require a credit note.'))
        agreement = self.agreement_id
        journal = agreement.purchase_journal_id
        account = agreement.rebate_account_id
        if journal.company_id != self.company_id:
            raise UserError(_('The journal and rebate account must be valid for the selected company.'))
        note = self.env['account.move'].with_company(self.company_id).create({
            'move_type': 'in_refund', 'partner_id': self.partner_id.id,
            'company_id': self.company_id.id, 'journal_id': journal.id,
            'currency_id': self.currency_id.id, 'invoice_date': fields.Date.today(),
            'ref': self.vendor_ref or self.name,
            'invoice_origin': self.name,
            'supplier_rebate_id': self.id,
            'invoice_line_ids': [(0, 0, {
                'name': _('Quarterly supplier rebate %s (%s Q%s)') %
                        (self.name, self.year, self.quarter),
                'quantity': 1.0, 'price_unit': self.actual_amount,
                'account_id': account.id, 'tax_ids': [(5, 0, 0)],
            })],
        })
        self.write({'credit_note_id': note.id, 'state': 'settling'})
        return self.action_view_credit_note()

    def action_view_credit_note(self):
        self.ensure_one()
        if not self.credit_note_id:
            raise UserError(_('No credit note has been created.'))
        return {'type': 'ir.actions.act_window', 'name': _('Vendor Credit Note'),
                'res_model': 'account.move', 'view_mode': 'form', 'res_id': self.credit_note_id.id}

    def action_register_refund(self):
        self.ensure_one()
        if self.agreement_id.settlement_method != 'bank':
            raise UserError(_('This action is only available for bank-refund agreements.'))
        note = self.credit_note_id
        if not note or note.state != 'posted':
            raise UserError(_('Post the vendor credit note before registering its refund.'))
        return {'type': 'ir.actions.act_window', 'name': _('Register Supplier Refund'),
                'res_model': 'account.payment.register', 'view_mode': 'form',
                'target': 'new', 'context': {'active_model': 'account.move',
                                             'active_ids': [note.id], 'active_id': note.id}}

    def action_apply_credit(self):
        self.ensure_one()
        if self.agreement_id.settlement_method != 'credit':
            raise UserError(_('Use Register Supplier Refund for bank settlement.'))
        if not self.credit_note_id or self.credit_note_id.state != 'posted':
            raise UserError(_('Post the vendor credit note before applying it.'))
        return {'type': 'ir.actions.act_window', 'name': _('Apply Supplier Credit'),
                'res_model': 'supplier.rebate.apply.credit', 'view_mode': 'form',
                'target': 'new', 'context': {'default_rebate_id': self.id}}

    def action_refresh_settlement(self):
        for rec in self.filtered(lambda r: r.state in ('settling', 'settled') and r.credit_note_id):
            note = rec.credit_note_id
            if note.state == 'cancel' or note.payment_state == 'reversed':
                # The credit note was cancelled/reversed in Accounting: allow creating a new one.
                rec.write({'credit_note_id': False, 'state': 'approved'})
                continue
            rec.invalidate_recordset(['settled_amount', 'outstanding_amount', 'settlement_status'])
            rec.state = 'settled' if rec.settlement_status == 'full' else 'settling'
        return True

    def action_cancel(self):
        for rec in self:
            note = rec.credit_note_id
            if note.state == 'posted' and note.payment_state != 'reversed':
                raise UserError(_('Reverse the posted vendor credit note before cancelling this rebate.'))
            if note.state == 'draft':
                note.button_cancel()
            rec.write({'credit_note_id': False, 'state': 'cancelled'})


class SupplierRebatePurchaseLine(models.Model):
    _name = 'supplier.rebate.purchase.line'
    _description = 'Purchase Order Included in Quarterly Rebate'

    rebate_id = fields.Many2one(
        'supplier.quarterly.rebate',
        required=True,
        ondelete='cascade',
        help='Quarterly rebate to which this source document or credit application belongs.',
    )
    purchase_id = fields.Many2one(
        'purchase.order',
        required=True,
        readonly=True,
        ondelete='cascade',
        help='Confirmed purchase order contributing eligible untaxed purchases to the rebate.',
    )
    eligible_amount = fields.Monetary(
        currency_field='currency_id',
        readonly=True,
        help=(
            'Eligible untaxed amount from this document in rebate currency. Supplier refunds '
            'contribute negative amounts.'
        ),
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='rebate_id.currency_id',
        help='Company currency used for eligible totals, rebates and settlement amounts.',
    )


class SupplierRebateBillLine(models.Model):
    _name = 'supplier.rebate.bill.line'
    _description = 'Vendor Bill Included in Quarterly Rebate'

    rebate_id = fields.Many2one(
        'supplier.quarterly.rebate',
        required=True,
        ondelete='cascade',
        help='Quarterly rebate to which this source document or credit application belongs.',
    )
    move_id = fields.Many2one(
        'account.move',
        required=True,
        readonly=True,
        ondelete='cascade',
        help='Posted vendor bill or supplier refund contributing to the rebate.',
    )
    eligible_amount = fields.Monetary(
        currency_field='currency_id',
        readonly=True,
        help=(
            'Eligible untaxed amount from this document in rebate currency. Supplier refunds '
            'contribute negative amounts.'
        ),
    )
    currency_id = fields.Many2one(
        'res.currency',
        related='rebate_id.currency_id',
        help='Company currency used for eligible totals, rebates and settlement amounts.',
    )
