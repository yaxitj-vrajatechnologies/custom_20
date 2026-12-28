# -*- coding: utf-8 -*-
{

    # App information
    'name': 'DHL Freight Sweden Shipping Integration | DHL Freight Connector | DHL Freight Shipping Integration',
    'category': 'Website',
    'version': '20.0.1.2',
    'summary': '''At 𝗩𝗿𝗮𝗷𝗮 𝗧𝗲𝗰𝗵𝗻𝗼𝗹𝗼𝗴𝗶𝗲𝘀, we continue to innovate as a globally renowned 𝘀𝗵𝗶𝗽𝗽𝗶𝗻𝗴 𝗶𝗻𝘁𝗲𝗴𝗿𝗮𝘁𝗼𝗿 𝗮𝗻𝗱 𝗢𝗱𝗼𝗼 𝗰𝘂𝘀𝘁𝗼𝗺𝗶𝘇𝗮𝘁𝗶𝗼𝗻 𝗲𝘅𝗽𝗲𝗿𝘁. Our widely accepted shipping connections are made to easily interface with Odoo, simplifying everything from creating labels to tracking shipments—all from a single dashboard. We’re excited to introduce DHL Freight Sweden Odoo Connectors your one stop solution for seamless global shipping management, now available on the Odoo App Store! At Vraja Technologies, we continue to be at the forefront of Odoo shipping integrations, ensuring your logistics run smoothly across countries. Users also search using these keywords Vraja Odoo Shipping Integration, Vraja Odoo shipping Connector, Vraja Shipping Integration, Vraja shipping Connector, DHL Freight Sweden Odoo Shipping Integration, DHL Freight Sweden Odoo shipping Connector, DHL Freight Sweden Shipping Integration, DHL Freight Sweden shipping Connector, DHL Freight Sweden vraja technologies, dhl vraja technologies, Odoo DHL Freight Sweden.
        vraja_shipping_solution Sweden shipping integrations by Vraja''',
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
     'view/res_company.xml',
     'view/delivery_carrier.xml',
     'view/sale_order.xml',
     'view/res_partner.xml',
     'view/stock_picking.xml',
     'view/product_template.xml'],
     'assets': {
        'web.assets_frontend': [],
        'web.assets_backend': [
            'dhl_freight_sweden_shipping_integration/static/src/js/pickup_location.js',
        ],
    },

    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Technical
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'price': '149',
    'currency': 'EUR',

}
# version changelog
