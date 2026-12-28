# -*- coding: utf-8 -*-
{
    # App information
    'name': 'Supplier Quarterly Rebate Management | Vendor Rebate Agreements | Fixed & Percentage Rebates | Purchase Order & Vendor Bill Based Rebate Calculation | Quarterly Rebate Tracking | Rebate Approval Workflow',
    'category': 'Purchases',
    'version': '20.0.1.0.1',
    'summary': """
            Automate Supplier Quarterly Rebates in Odoo.
            Easily manage supplier rebate agreements, calculate quarterly rebates based on purchase orders or vendor bills, and track rebates from calculation to settlement.
            Configure fixed or percentage-based rebates, manage approvals, generate vendor credit notes, and settle rebates through bank refunds or adjustments against supplier bills.
            Track every rebate, reduce purchasing costs, and never miss a supplier rebate.
            Supplier Rebate Management
            Quarterly Rebate Management
            Vendor Rebate Management
            Purchase Rebate Management
            Odoo Supplier Rebates
            Odoo Vendor Rebates
            Supplier Discount Management
            Purchase Discount
            Vendor Credit Notes
            Supplier Credit Note
            Quarterly Purchase Rebates
            Supplier Cashback
            Vendor Refund Management
            Supplier Rebate Calculation
            Rebate Approval Workflow
            Rebate Settlement Tracking
            Supplier Rebate Agreement
            Fixed Rebate
            Percentage Rebate
            Purchase Order Rebate
            Vendor Bill Rebate
    """,
    'description': "",
    'license': 'OPL-1',

    # Dependencies
    'depends': ['purchase', 'account', 'mail'],

    # Views
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'data/sequence.xml',
        'data/ir_cron.xml',
        'views/rebate_agreement_views.xml',
        'views/rebate_views.xml',
        'wizard/apply_credit_views.xml',
        'views/menus.xml',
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
    "application": True,
    "auto_install": False,
    "price": '149',
    "currency": "EUR",
}