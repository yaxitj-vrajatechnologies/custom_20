# -*- coding: utf-8 -*-
{
    # App information
    'name': 'Print Report Without Download || Open Direct Print Wizard While Print Report From Odoo ||Direct Print Reports',
    'category': 'Sales/Inventory',
    'version': '20.0.1.0.0',
    "sequence": 1,
    'summary': '''Automatically open the print wizard popup when printing Sale Orders, Purchase Orders, Invoices, and Stock documents in Odoo. Direct Print | Auto Print Wizard | Sale Order Print | Purchase Order Print | Invoice Print | Stock Print | Report Popup | Odoo Printing Enhancement, Print Invoice Or Report Without Download
vraja_featured_apps''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['sale', 'purchase', 'account', 'stock', 'web'],

    # Views & Data
    'data': [
        'views/account_move_view.xml',
        'views/purchase_order_view.xml',
        'views/sale_order_view.xml',
        'views/stock_picking_view.xml',
    ],
    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Assets
    'assets': {
        'web.assets_backend': [
            'direct_print_report_vts/static/src/js/direct_print.js',
        ],
    },

    # Author & Maintainer
    'author': 'Vraja Technologies',
    'website': 'http://www.vrajatechnologies.com',
    'maintainer': 'Vraja Technologies',

    # Technical
    'installable': True,
    'application': True,
    'auto_install': False,
    'price': '49',
    'currency': 'EUR',
}
