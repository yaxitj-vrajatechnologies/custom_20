{
    'name': 'Sale Order Customization',
    'version': '20.0.1.0',
    'price': '18',
    'currency': 'EUR',
    'license': 'OPL-1',
    'category': 'Sales Management',
    'summary': '''- Add Available Qty,Sale Price and Previous Order Price in Sale Order Line.
    - In sale order added Picking Status & Payment status.
    vraja_featured_apps''',
    'author':'Vraja Technologies',
    'website': 'https://www.vrajatechnologies.com',
    'depends': ['sale_management','sale_stock','delivery','stock','stock_delivery','product'],
    'data': [
        'views/sale_order_line.xml',
        'views/sale_view.xml',
    ],
    'test' :  [ ],
    'css'  :  [ ],
    'demo' :  [ ],
    'installable' : True,
    'application' :  False,
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'images': ['static/description/cover.gif'],
}