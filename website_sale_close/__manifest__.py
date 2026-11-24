# -*- coding: utf-8 -*-
{
    # App information
    'name': 'Website Sale Close | Close eCommerce Shop | Scheduled Shop Closure & Holiday Mode',
    'category': 'Website/Website',
    'version': '20.0.1.1.0',
    'summary': """
            Complete solution to close your Odoo eCommerce shop manually or for a scheduled period, with a translatable closure message.
            Close the shop instantly with a single switch, or schedule a closure period that starts and ends automatically.
            The shop reopens automatically at the end of the scheduled period, with no manual action needed.
            Shows a closure message to visitors on the shop, product, cart, checkout, payment, comparison and wishlist pages.
            Blocks add to cart, quick add, cart updates, express checkout and new payment transactions while the shop is closed.
            Payments already in progress can still finish and customers still see their order confirmation.
            Optionally let logged-in internal users keep shopping during the closure, for example to test before go-live.
            Closure message is fully translatable, with a live shop status (Open, Closure scheduled, Closed) in Website settings.
            Works per website in multi-website environments.
            Website Sale Close
            Close eCommerce Odoo
            Odoo Shop Closure
            Scheduled Shop Closure
            eCommerce Holiday Mode
            Temporarily Close Online Shop   
            Website Maintenance Mode for Shop
            Disable Add to Cart
            Disable Checkout
            Store Closed Message
            Vacation Mode eCommerce
            Online Shop Opening Hours
            Pause Online Orders
    """,
    'description': "",
    'license': 'OPL-1',

    # Dependencies
    'depends': ['website_sale'],

    # Views
    'data': [
        'views/res_config_settings_views.xml',
        'views/website_views.xml',
        'templates/website_sale_close.xml',
    ],

    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Author
    "author": "Coop IT Easy SC, Vraja Technologies",
    "website": "www.vrajatechnologies.com",
    "maintainer": "Vraja Technologies",
    "live_test_url": "https://www.vrajatechnologies.com/contactus",

    # Technical
    "demo": [],
    "installable": True,
    "application": False,
    "auto_install": False,
    "price": '',
    "currency": "EUR",
}