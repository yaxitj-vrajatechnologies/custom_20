{
    'name': 'Split Manufacturing Order',
    'version': '20.0.1.0',
    'category': 'Manufacturing',
    'author': "Vraja Technologies",
    'price': '40'
    ,
    'currency': 'EUR',
    'summary': '''This Module Allow us to Split Manufacturing Order Based on Number of Split.Split Mo in Equal Part
        vraja_featured_apps''',
    'depends': [
        'mrp',
    ],
    'data': [
        'security/ir.access.csv',
        'views/mo_split_view.xml',
        'views/mrp_production.xml',
        'wizard/res_config.xml',
    ],
    'qweb': [],
    'css': [],
    'js': [],
    'images': [
        'static/description/cover.gif',
    ],
    'demo': [],
    'website': 'https://www.vrajatechnologies.com',
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'OPL-1',
}

# version changelog
