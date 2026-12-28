# -*- coding: utf-8 -*-
{
    # App information
    'name': 'TNT France Odoo Shipping Integration',
    'category': 'Website',
    'version': '20.0.1.0',
    'summary': '''At 𝗩𝗿𝗮𝗷𝗮 𝗧𝗲𝗰𝗵𝗻𝗼𝗹𝗼𝗴𝗶𝗲𝘀, we continue to innovate as a globally renowned 𝘀𝗵𝗶𝗽𝗽𝗶𝗻𝗴 𝗶𝗻𝘁𝗲𝗴𝗿𝗮𝘁𝗼𝗿 𝗮𝗻𝗱 𝗢𝗱𝗼𝗼 𝗰𝘂𝘀𝘁𝗼𝗺𝗶𝘇𝗮𝘁𝗶𝗼𝗻 𝗲𝘅𝗽𝗲𝗿𝘁. Our widely accepted shipping connections are made to easily interface with Odoo, simplifying everything from creating labels to tracking shipments—all from a single dashboard. We’re excited to introduce TNT France Odoo Connectors your one stop solution for seamless global shipping management, now available on the Odoo App Store! At Vraja Technologies, we continue to be at the forefront of Odoo shipping integrations, ensuring your logistics run smoothly across countries. Users also search using these keywords Vraja Odoo Shipping Integration, Vraja Odoo shipping Connector, Vraja Shipping Integration, Vraja shipping Connector, TNT France Odoo Shipping Integration, TNT France Odoo shipping Connector, TNT France Shipping Integration, TNT France shipping Connector, TNT France vraja technologies, tnt vraja technologies, Odoo tnt France.
        vraja_shipping_solution France shipping integrations by Vraja''',
    'license': 'OPL-1',
    'description': '',

    # Author
    'author': 'Vraja Technologies',
    'website': 'https://www.vrajatechnologies.com',
    'maintainer': 'Vraja Technologies',

    # Dependencies
    'depends': ['delivery', 'stock', 'stock_delivery', 'website_sale', 'website_sale_stock'],
    'external_dependencies': {'python': [], 'bin': []},

    # Views
    'data': ['security/ir.access.csv',
     'views/res_company.xml',
     'views/stock_picking.xml',
     'views/delivery_carrier.xml',
     'views/product_template.xml'],
    'assets': {'web.assets_frontend': [],
               'web.assets_backend': [
                   'tnt_france_shipping_integration/static/src/js/tnt_fr_location_selector.js',
               ]},

    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Technical
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'price': '121',
    'currency': 'EUR',

}
# version changelog
