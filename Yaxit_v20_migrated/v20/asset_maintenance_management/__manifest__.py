# -*- coding: utf-8 -*-pack
{

    # App information
    'name': 'Advanced Asset Maintenance Management',
    'category': 'Accounting',
    'version': '20.0.1.0',
    'summary': '''Advanced Asset Maintenance Management Asset Maintenance Management, Asset Management, Advanced Asset Maintenance Management, Advanced Asset management, Asset Odoo, Asset, Property Management System, Property Management, Asset Use Status, Asset Tracking, Asset Sequence Generation, Stock and Asset Management, Stock management, Stock Maintain, IT Asset Management, Account Asset management, Asset History Information, Fixed Asset management
vraja_featured_apps''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['account_asset', 'equipment_maintenance_management'],

    # Views
    'data': [
        'security/ir.access.csv',
        'data/ir_cron.xml',
        'views/account_asset.xml',
        'views/maintenance_request.xml',
        'wizard/maintenance_request_purchase_order_wizard.xml',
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
    'price': '49',
    'currency': 'EUR',

}
