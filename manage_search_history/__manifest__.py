# -*- coding: utf-8 -*-pack
{
    # App information
    'name': 'Manage Backend Search History For Odoo',
    'category': 'Tools',
    'version': '20.0.1.0',
    'summary': '''vraja_featured_apps''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['base', 'web'],

    # Views
    'data': [
        "security/ir.access.csv",
        "data/data.xml",
        "views/filter_search_history.xml"
    ],
    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Author
    'author': 'Vraja Technologies',
    'website': 'http://www.vrajatechnologies.com',
    'maintainer': 'Vraja Technologies',
    'assets': {
        'web.assets_backend': [
            '/manage_search_history/static/src/scss/searchbar.scss',
            '/manage_search_history/static/src/js/SearchModel.js',
            '/manage_search_history/static/src/js/searchModel.xml'
        ]
    },

    # Technical
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'price': '199',
    'currency': 'EUR',

}
# version changelog
