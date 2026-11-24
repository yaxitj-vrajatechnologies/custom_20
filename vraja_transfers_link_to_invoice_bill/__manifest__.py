{
    'name': 'Transfers Link To Invoice/Bill',
    'category': 'Accounting',
    'version': '20.0.1.0',
    'summary': '''Added Delivery Order Link In Invoice
Added Receipt Link in Bill
Show the transfers in invoice or bill
vraja_featured_apps''',
    'description': "",
    'license': 'OPL-1',
    "depends": ['stock','account', 'sale_management', 'purchase'],
    "data": [
        "views/account_move_view.xml",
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
    'price': '15',
    'currency': 'EUR',

}
