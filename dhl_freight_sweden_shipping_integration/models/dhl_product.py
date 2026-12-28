# -*- coding: utf-8 -*-
from odoo import models, fields, api


class DhlFreightSwedenProduct(models.Model):
    _name = "dhl.freight.sweden.product"
    _description = "DHL Freight Sweden Product"
    _rec_name = "name"

    name = fields.Char(string="Product Name", required=True)
    code = fields.Char(string="Product Code", required=True)
    description = fields.Char(string="Description")
    short_name = fields.Char(string="Short Name")
    is_domestic = fields.Boolean(string="Domestic")
    active = fields.Boolean(string="Active", default=True)
    transportation_mode = fields.Char(string="Transportation Mode")

    payer_code_ids = fields.One2many(
        "dhl.freight.sweden.payer.code", "product_id", string="Payer Codes"
    )
    additional_service_ids = fields.One2many(
        "dhl.freight.sweden.additional.service", "product_id", string="Additional Services"
    )


class DhlFreightSwedenPayerCode(models.Model):
    _name = "dhl.freight.sweden.payer.code"
    _description = "DHL Freight Sweden Payer Code"
    _rec_name = "name"

    product_id = fields.Many2one("dhl.freight.sweden.product", string="Product", ondelete="cascade")
    code = fields.Char(string="Code", required=True)
    name = fields.Char(string="Name", required=True)
    customs = fields.Boolean(string="Customs")


class DhlFreightSwedenAdditionalService(models.Model):
    _name = "dhl.freight.sweden.additional.service"
    _description = "DHL Freight Sweden Additional Service"
    _rec_name = "name"

    product_id = fields.Many2one("dhl.freight.sweden.product", string="Product", ondelete="cascade")
    code = fields.Char(string="Code", required=True)
    name = fields.Char(string="Name", required=True)
    service_type = fields.Char(string="Type")
    information = fields.Text(string="Information")
    is_hidden = fields.Boolean(string="Hidden")
    sort_order = fields.Integer(string="Sort Order")

class DhlFreightSwedenPackageType(models.Model):
    _name = "dhl.freight.sweden.package.type"
    _description = "DHL Freight Sweden Package Type"
    _rec_name = "name"

    code = fields.Char(string="Code", required=True)
    name = fields.Char(string="Name", required=True)
    product_id = fields.Many2one("dhl.freight.sweden.product", string="Product", ondelete="cascade")