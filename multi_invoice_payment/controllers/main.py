# -*- coding: utf-8 -*-
from odoo import _, http
from odoo.exceptions import ValidationError
from odoo.http import request
from odoo.fields import Command
from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment.controllers import portal as payment_portal

SESSION_KEY = 'multi_invoice_payment'


class PaymentPortal(payment_portal.PaymentPortal):

    @http.route('/my/multi_invoice_payment/<invoices>', type='http', auth="user", csrf=False, website=True)
    def multi_invoice_payment(self, invoices, **kw):
        invoice_list = [int(inv) for inv in invoices.split(",") if inv.strip().isdigit()]
        # `search` applies the record rules, so a user can only pay the invoices he has access to.
        invoice_ids = request.env['account.move'].search([('id', 'in', invoice_list)]).sudo()
        invoice_ids = invoice_ids.filtered(lambda inv: inv._has_to_be_paid())
        if not invoice_ids:
            return request.redirect('/my/invoices')

        # Invoices of several customers can be paid together. Odoo can only reconcile one payment
        # with invoices of the same company or of branches of the same parent company, and the
        # amounts must be in one currency.
        if len(invoice_ids.currency_id) > 1 or len(invoice_ids.company_id.root_id) > 1:
            raise ValidationError(_(
                "Selected invoices should share the same currency and belong to the same company "
                "(or to branches of the same parent company)."
            ))

        # The payment is made on behalf of the logged-in user's partner so that payment tokens are
        # never linked to the public user.
        partner_sudo = request.env.user.partner_id
        # One company: use it. Several branches: use their parent company (its providers and
        # journals are available to all of its branches).
        invoice_company = (
            invoice_ids.company_id if len(invoice_ids.company_id) == 1
            else invoice_ids.company_id.root_id
        )
        # Use the currency of the invoices so that providers/methods are matched on the right currency.
        currency_id = invoice_ids[:1].currency_id
        # Round like the Monetary field of payment.transaction, otherwise the access token computed
        # here doesn't match the one checked on /payment/confirmation (tx.amount is stored rounded).
        amount = currency_id.round(sum(invoice_ids.mapped('amount_residual')))

        # Make sure that the partner's company matches the invoice's company.
        company_mismatch = not PaymentPortal._can_partner_pay_in_company(
            partner_sudo, invoice_company
        )
        portal_page_values = {
            'res_company': invoice_company,
            'company_mismatch': company_mismatch,
            'expected_company': invoice_company,
        }
        # Odoo 20: providers, payment methods, tokens, tokenization mapping and availability report
        # are all computed by `_prepare_payment_form_values`.
        payment_form_values = self._prepare_payment_form_values(
            invoice_company.id, partner_sudo.id, amount, currency_id=currency_id.id, **kw
        )
        inv_ref = ", ".join(invoice.name for invoice in invoice_ids)
        # Remember the selected invoices by id: invoice numbers are not unique across companies.
        request.session[SESSION_KEY] = {'reference': inv_ref, 'invoice_ids': invoice_ids.ids}
        payment_context = {
            'reference_prefix': inv_ref,
            'amount': amount,
            'currency': currency_id,
            'partner_id': partner_sudo.id,
            'transaction_route': '/payment/transaction',
            'landing_route': '/payment/confirmation',
            # Must be generated with the same amount that the payment form posts to
            # `/payment/transaction`, otherwise the token check raises Forbidden.
            'access_token': payment_utils.generate_access_token(
                partner_sudo.id, amount, currency_id.id
            ),
            'invoice_ids': inv_ref,
            'total_amount': amount,
        }
        values = {
            **portal_page_values,
            **payment_form_values,
            **payment_context,
            **self._get_extra_payment_form_values(**kw),
        }
        return request.render('multi_invoice_payment.multi_invoice_payment_methods', values)

    def _create_transaction(
        self, provider_id, payment_method_id, token_id, amount, currency_id, partner_id, flow,
        tokenization_requested, landing_route, reference_prefix=None, is_validation=False,
        custom_create_values=None, **kwargs
    ):
        """ Link the invoices selected on the multi-invoice payment page to the transaction. """
        selection = request.session.get(SESSION_KEY)
        if reference_prefix and selection and selection.get('reference') == reference_prefix:
            # Only the invoices the current user can read (record rules), like on the payment page.
            invoice_ids = request.env['account.move'].browse(
                selection['invoice_ids']
            ).exists()._filtered_access('read')
            if len(invoice_ids) == len(selection['invoice_ids']):
                custom_create_values = {
                    **(custom_create_values or {}),
                    'invoice_ids': [Command.set(invoice_ids.ids)],
                }
        return super()._create_transaction(
            provider_id, payment_method_id, token_id, amount, currency_id, partner_id, flow,
            tokenization_requested, landing_route, reference_prefix=reference_prefix,
            is_validation=is_validation, custom_create_values=custom_create_values, **kwargs
        )
