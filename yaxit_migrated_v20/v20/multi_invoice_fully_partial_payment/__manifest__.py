# -*- coding: utf-8 -*-pack
{

    # App information
    'name': 'Website Multiple Customer Invoice Full/Partial Payment(Portal User)',
    'category': 'Accounting/Accounting',
    'version': '20.0.1.0',
    'summary': '''website Invoice invoice payment multiple invoice payment partial invoice partial invoice payment website invoice website invoice payment customer invoice payment customer payment supplier payment customer payment overdue overdue customer payment portal user odoo customization odoo support Odoo ERP Technical Training Odoo ERP New App Development Odoo Functional Training
                vraja_featured_apps

                Paiement de Facture sur le Site Odoo | Paiement Partiel de Facture sur le Portail Odoo | Paiement de Factures Multiples Odoo | Portail de Paiement des Factures Client Odoo | Paiement Total et Partiel sur le Site Odoo (French)
                Pago de Facturas en el Sitio Web Odoo | Pago Parcial de Factura en el Portal Odoo | Pago de Múltiples Facturas Odoo | Portal de Pago de Facturas de Cliente Odoo | Pago Total y Parcial en el Sitio Web Odoo (Spanish)
                Odoo Website Factuurbetaling | Odoo Portaal Gedeeltelijke Factuurbetaling | Odoo Meerdere Facturen Betalen | Odoo Klantfactuur Betaalportaal | Odoo Website Volledige Gedeeltelijke Betaling (Dutch)
                Pago de Facturas en el Sitio Web Odoo | Pago Parcial de Factura en el Portal Odoo | Pago de Múltiples Facturas Odoo | Portal de Pago de Facturas de Cliente Odoo | Pago Total y Parcial en el Sitio Web Odoo (Mexican)''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['account', 'payment'],

    # Views
    'data': [
        'views/account_portal_template_view.xml',
    ],
    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Author
    'author': 'Vraja Technologies',
    'website': 'http://www.vrajatechnologies.com',
    'maintainer': 'Vraja Technologies',

    # Technical
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'price': '35',
    'currency': 'EUR',

    'assets': {
        'web.assets_frontend': [
            'multi_invoice_fully_partial_payment/static/src/**/*',
        ],
    }

}
# version changelog
