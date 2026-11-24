# -*- coding: utf-8 -*-pack
{

    # App information
    'name': 'Website Multiple Customer Invoice Payment(Portal User)',
    'category': 'Accounting/Accounting',
    'version': '20.0.1.0',
    'summary': '''website Invoice invoice payment multiple invoice payment partial invoice partial invoice payment website invoice website invoice payment customer invoice payment customer payment supplier payment customer payment overdue overdue customer payment portal user odoo customization odoo support Odoo ERP Technical Training Odoo ERP New App Development Odoo Functional Training''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['account', 'payment', 'account_payment'],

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
    'price': '25',
    'currency': 'EUR',
    'assets': {
        'web.assets_frontend': [
            'multi_invoice_payment/static/src/js/multi_invoice_payment.js',
        ],
    }

}
# version changelog
