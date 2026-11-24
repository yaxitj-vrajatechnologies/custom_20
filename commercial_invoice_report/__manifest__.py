# -*- coding: utf-8 -*-

{
    #App information
    'name': 'Commercial Invoice Report (Excel)',
    'category': 'General',
    'version': '20.0.1.0',
    'summary': '''Odoo Commercial Invoice Report
                Our Odoo application for Commercial Invoice Reports offers a productive method for producing thorough customs reports. This application makes sure that all pertinent data is present, including:
                Shipper's Address Details of the Invoice
                Exporter Information and Address
                Description of Commodity
                Origin Nation
                Product Specifics
                Contact Information
                Our solution makes it easier for Odoo users to comply with international trade standards by streamlining the report creation process and meeting the rigorous requirements of any customs bill.
                Shipping(Manifest) Reports, Commercial Invoice Report (Excel), Dynamic Doc and Pdf Reports, Picking Report,Pick Operation,Delivery Slip,International Shipment Report,Custom Report,Custom Invoice.
                A Commercial Invoice is a critical document used in international trade to provide detailed information about the goods being shipped. It is used for customs clearance, tax calculation, and as a record of the transaction between the seller and buyer.Custom Commercial Invoice Odoo,International Shipping Invoice Odoo,Export Invoice Report Odoo,Odoo Shipping Invoice Report,Tax and Duty Invoice Odoo,Automated Commercial Invoice Odoo,Customizable Export Invoice Odoo,Tax and Duty Invoice Odoo
                vraja_featured_apps

                Rapport de Facture Commerciale Odoo | Rapport de Facture d’Exportation Odoo | Facture Douanière d’Expédition Odoo | Facture de Commerce International Odoo | Facture Commerciale Excel Odoo (French)
                Reporte de Factura Comercial Odoo | Reporte de Factura de Exportación Odoo | Factura Aduanera de Envío Odoo | Factura de Comercio Internacional Odoo | Factura Comercial Excel Odoo (Spanish)
                Odoo Commerciële Factuur Rapport | Odoo Exportfactuur Rapport | Odoo Douane Verzendfactuur | Odoo Internationale Handelsfactuur | Odoo Excel Commerciële Factuur (Dutch)
                Reporte de Factura Comercial Odoo | Reporte de Factura de Exportación Odoo | Factura Aduanera de Envío Odoo | Factura de Comercio Internacional Odoo | Factura Comercial Excel Odoo (Mexican)''',
    'description': "",

    #Author
    'author': 'Vraja Technologies',
    'website': 'https://www.vrajatechnologies.com',
    'maintainer': 'Vraja Technologies',

   #Dependencies
    'depends': ['account', 'base', 'stock_delivery', 'web'],
    "external_dependencies": {
        "python": ["openpyxl"]
    },

    #Views
    'data': [
        'views/account_move_view.xml'
    ],

    # Odoo Store Specific
    'images': ['static/description/cover.gif'],

    #Technical
    'installable': True,
    'auto_install': False,
    'application': False,
    'price': '99',
    'currency': 'EUR',
    'license': 'OPL-1',
}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
# 21/02/2025 :: Migrated to 18
