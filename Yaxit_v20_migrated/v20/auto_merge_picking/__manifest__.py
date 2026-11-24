# -*- coding: utf-8 -*-

{
# App information
    "name": 'Auto Merge Picking',
    "version": "20.0.1.0",
    "category": "Inventory",
    "summary": '''Auto Merge Delivery Order Based on Same Partner,Picking Type and Delivery Order Not in Done and Cancel State.auto merge do,merge picking,merge delivery order,all in one merge.
vraja_featured_apps''',
    "license": 'OPL-1',
    'description': "",

    # Dependencies
    "depends": ['sale_stock','stock','stock_delivery'],

    #Views
    "data": [
        'data/cron.xml',
        'views/stock_picking.xml'
    ],
    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Author
    "author": "Vraja Technologies",
    'maintainer': 'Vraja Technologies',
    'website': 'https://www.vrajatechnologies.com',

    # Technical
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    "auto_install": False,
    "installable": True,
    "application": True,
    "price": '11',
    "currency": 'EUR',
}
