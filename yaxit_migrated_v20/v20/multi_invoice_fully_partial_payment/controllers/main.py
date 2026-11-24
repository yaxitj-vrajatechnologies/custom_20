# -*- coding: utf-8 -*-
import json
from odoo import _, http
from odoo.http import request
from odoo.fields import Command
from odoo.addons.payment import utils as payment_utils
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.payment.controllers import portal as payment_portal

class PaymentPortal(payment_portal.PaymentPortal):

    @http.route('/my/multi_invoice_fully_partial_payment/<invoices>', type = 'http', auth = "user", csrf = False, website = True)
    def multi_invoice_fully_partial_payment(self,invoices,**kw):
        account_move_obj = request.env['account.move'].sudo()
        total_amount = []
        invoice_ids = account_move_obj
        data = invoices.replace("'", '"')
        invoices = json.loads(data)
        inv_to_pay = {}
        for data in invoices:
            invoice_id = account_move_obj.browse(data.get('invoice_id'))
            amount = float(data.get('partial_amount')) if data.get('partial_amount') else invoice_id.amount_residual
            total_amount.append(amount)
            invoice_ids += invoice_id
            data.update({'partial_amount': amount})
            inv_to_pay.update({int(invoice_id.id):amount})
        # set amount data in session
        request.session['invoice_to_pay'] = inv_to_pay

        values = {}
        partner_sudo = request.env.user.partner_id
        invoice_company = request.env.company
        country_ids = invoice_ids.mapped('partner_id.country_id.id')
        currency_id = invoice_ids.mapped('partner_id.currency_id')[0]
        # Select all the providers, payment methods and tokens that match the payment context.
        payment_form_values = self._prepare_payment_form_values(
            invoice_company.id,
            partner_sudo.id,
            sum(total_amount),
            currency_id=currency_id.id,
        )

        # Make sure that the partner's company matches the invoice's company.
        company_mismatch = not PaymentPortal._can_partner_pay_in_company(
            partner_sudo, invoice_company
        )

        portal_page_values = {
            'company_mismatch': company_mismatch,
            'expected_company': invoice_company,
        }
        inv_ref = ", ".join(invoice.name for invoice in invoice_ids)
        amount = sum(total_amount)
        access_token = payment_utils.generate_access_token(partner_sudo.id, amount, currency_id.id)
        payment_context = {
            'reference_prefix': inv_ref,
            'amount': amount,
            'currency': currency_id,
            'partner_id': partner_sudo.id,
            'transaction_route': '/payment/transaction',
            'landing_route': '/payment/confirmation',
            'access_token': access_token,
            'invoice_ids': inv_ref,
            'total_amount': amount
        }
        values.update(
            **portal_page_values,
            **payment_form_values,
            **payment_context,
            **self._get_extra_payment_form_values(**kw),
        )
        return http.request.render('multi_invoice_fully_partial_payment.multi_invoice_payment_methods',values)

    @http.route('/my/selected_invoices', type='json', auth="user", website=True)
    def get_selected_invoices(self, invoices):
        return {'redirect_url': '/my/multi_invoice_fully_partial_payment/%s'%invoices}


    def _create_transaction(self, *args, reference_prefix=None, custom_create_values=None, **kwargs):
        """ Link the invoices (taken from the reference prefix) to the transaction and let Odoo create it. """
        if reference_prefix:
            inv_ref = [ref.strip() for ref in reference_prefix.split(",")]
            invoice_id = request.env['account.move'].sudo().search([('name','in',inv_ref)])
            if invoice_id:
                custom_create_values = {'invoice_ids': [Command.set(invoice_id.ids)]}
        return super()._create_transaction(
            *args, reference_prefix=reference_prefix, custom_create_values=custom_create_values, **kwargs
        )
