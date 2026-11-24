# -*- coding: utf-8 -*-pack
{

    # App information
    'name': 'Cancel Multiple Internal Transfer',
    'category': 'Inventory',
    'version': '20.0.1.0',
    'summary': '''Cancel Internal Transfer - Basic This module helps to cancel the multiple internal transfer
        All In One Cancel Sales,Purchases and Delivery,Invoice, All in one Cancel Sale,Purchase,Picking,Sale Cancel,Picking Cancel, Stock Move Cancel,Purchase Cancel, All In One Cancel - Advance | All In One Cancel and Delete, Cancel Reason on Sale, Purchase, Invoice, Picking, All Cancel Extended, Advance All Cancel Extended, All In One Cancel | Cancel Sale Orders | Cancel Purchase Orders | Cancel Picking | Cancel Paid Invoices | Cancel Inventory, All in One Cancel Orders, All in one Mass Cancel, All in one Delete Orders/All in one Cancel Orders-Advance, Cancel Manufacturing Order& linked Sale Order, Cancel Sale Order& linked Manufacturing Order
vraja_featured_apps''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['delivery','stock','stock_delivery'],

    # Views
    "data": ['views/stock_picking.xml'],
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
    'price': '9',
    'currency': 'EUR',
}
# version changelog
