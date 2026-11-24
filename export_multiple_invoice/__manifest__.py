# -*- coding: utf-8 -*-pack
{
    # App information
    'name': 'Export Multiple Invoice',
    'version': '20.0.1.0',
    'summary': '''Export Multiple Invoice''',
    'description': "",
    'category': 'Invoicing',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['base','account'],

    # Views
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'wizard/export_multiple_invoice_wizard_view.xml',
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
    'price': '27',
    'currency': 'EUR',

}
# version changelog
