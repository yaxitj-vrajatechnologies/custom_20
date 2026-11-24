# -*- coding: utf-8 -*-pack
{

    # App information
    'name': 'Advanced Equipment Maintenance Management',
    'category': 'Maintenance',
    'version': '20.0.1.0',
    'summary': '''Advanced Equipment Maintenance Management Equipment Maintenance Management, Advanced Equipment Maintenance Managemet, Equipment Rent, Maintenance Management, Machine Rental, Machine Repair, Equipment Rental, Equipment Repair,  Stock management, Stock Maintain, IT Asset Management, Account Asset management, Asset History Information, Fixed Asset management, Indian Asset Management,  All in one parts management, Advance Equipment Rental Management | Equipment Lease | Rental Management, Construction Management System, MRO Equipment Maintenance Management, Equipment Stock Product,Equipments Insurance Management, Equipment Calibration | Calibration Schedule, Equipment and Maintenance Request for Job Work Order, Employee Request Management, Personal Protective Equipment (PPE) Management,Asset Condition Monitoring Odoo,Maintenance Workflow Automation Odoo,Odoo Real-Time Maintenance Alerts,Fleet Maintenance Management Odoo,Maintenance of heavy equipment like excavators, cranes, and bulldozers,Regular servicing of medical equipment (e.g., MRI machines, ventilators),Maintenance of power plants, turbines, and grid equipment.Maintenance of servers, cooling systems, and networking equipment.
vraja_featured_apps''',
    'license': 'OPL-1',

    # Dependencies
    'depends': ['maintenance'],

    # Views
    'data': [
        'security/ir.access.csv',
        'data/ir_cron.xml',
        'views/maintenance_request.xml',
        'views/res_config_settings.xml',
        'views/maintenance_checklist.xml',
        'views/maintenance_equipment_category.xml',
        'views/maintenance_equipment.xml',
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
    'price': '49',
    'currency': 'EUR',

}
