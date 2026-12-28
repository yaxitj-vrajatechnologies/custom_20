# -*- coding: utf-8 -*-
{
    # App information
    'name': 'Supplier Free Quantity Management | Buy X Get Y Free | Purchase Offers & Vendor Promotions',
    'category': 'Purchases',
    'version': '20.0.1.0.3',
    'summary': """
            Complete solution to automate supplier promotional offers such as Buy 20, Get 1 Free on Purchase Orders.
            Configure supplier-wise and product-wise free quantity rules with a purchase quantity threshold, free quantity and offer validity dates.
            Free products are added automatically to RFQs as separate zero-priced lines and recalculated whenever the purchased quantity changes.
            Choose Repeat for Every Threshold or Once Per Purchase Order, and use priority to decide between competing offers for the same products.
            Free products can be the same as the purchased product or a different product, and several offers can apply to one purchase.
            Free lines flow into stock receipts and vendor bills at zero cost, with received free quantities tracked on the purchase order.
            Authorised users can manually override free quantities on draft RFQs; offers are never changed on confirmed purchase orders.
            Supports multi-company environments and prevents duplicate free lines.
            Supplier Free Quantity Management
            Buy One Get One Free
            Supplier Promotions
            Vendor Free Goods
            Purchase Order Free Products
            Supplier Offers Management
            Free Quantity Automation
            Purchase Discount Rules
            Vendor Promotional Offers
            Free Product Inventory
            Supplier Bonus Quantity
            Automatic Free Product Lines
            Vendor Bill Free Items
            Odoo Purchase Promotions
            Supplier Discount Management
            Purchase Order Automation
    """,
    'description': "",
    'license': 'OPL-1',

    # Dependencies
    'depends': ['purchase_stock'],

    # Views
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'views/supplier_free_rule_views.xml',
        'views/purchase_order_views.xml',
    ],

    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    # Author
    "author": "Vraja Technologies",
    "website": "www.vrajatechnologies.com",
    "maintainer": "Vraja Technologies",
    "live_test_url": "https://www.vrajatechnologies.com/contactus",

    # Technical
    "demo": [],
    "installable": True,
    "application": False,
    "auto_install": False,
    "price": '149',
    "currency": "EUR",
}