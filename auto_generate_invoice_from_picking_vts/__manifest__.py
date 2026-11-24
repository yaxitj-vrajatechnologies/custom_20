{
    # App information

    'name': 'Auto Generate Invoice When Validate Delivery/Incoming Shipment | Manage Invoices From Picking | Bill From Incoming Order | Invoice From Delivery Order',
    'version': '20.0.1',
    'category': 'Accounting',
    'summary': '''Auto Create Invoice when Validate Delivery Order/Incoming Shipment in odoo. Based on Configuration automatically Validate and Paid Invoice.Auto Create Invoice,Invoice From Picking,Auto Invoice from Picking(Shipment/Delivery),Manage Invoices From Picking,Create Invoice On Delivery.
                vraja_featured_apps

                Facturation Automatique depuis le Picking Odoo | Facturation Odoo à la Validation de Livraison | Facture Odoo depuis Réception Entrante | Automatisation de Facturation de Livraison Odoo | Workflow de Facturation d’Expédition Odoo (French)
                Facturación Automática desde Picking Odoo | Facturación Odoo al Validar la Entrega | Factura Odoo desde Recepción Entrante | Automatización de Facturación de Entrega Odoo | Flujo de Facturación de Envíos Odoo (Spanish)
                Odoo Automatische Factuur vanuit Picking | Odoo Factuur bij Leveringsvalidatie | Odoo Factuur vanuit Inkomende Zending | Odoo Leveringsfacturatie Automatisering | Odoo Verzending Factuurworkflow (Dutch)
                Facturación Automática desde Picking Odoo | Facturación Odoo al Validar la Entrega | Factura Odoo desde Recepción Entrante | Automatización de Facturación de Entrega Odoo | Flujo de Facturación de Envíos Odoo (Mexican)''',
    'description': "",

    # Dependencies

    'depends': ['delivery','stock','stock_delivery','purchase_stock', 'sale_management', 'account', 'base'],

    # Views

    'data': [
        'view/stock_picking.xml',
        'view/res_company.xml',
        'view/sale_order.xml',
    ],

    # Odoo Store Specific

    'images': ['static/description/cover.gif'],

    'author': 'Vraja Technologies',
    'website': 'https://www.vrajatechnologies.com',
    'live_test_url': 'https://www.vrajatechnologies.com/contactus',
    'demo': [],
    'price': '30',
    'currency': 'EUR',
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'OPL-1',
}
# 16.0.21.10.2022
# Initial version of the  app

# 18.0 Migrated to 18 on Feb 20, 2025
