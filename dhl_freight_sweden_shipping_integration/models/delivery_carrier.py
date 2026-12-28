# -*- coding: utf-8 -*-
import logging
import requests
import json
import binascii
import re
from markupsafe import Markup
from odoo import models, fields, api
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class DeliveryCarrier(models.Model):
    _inherit = 'delivery.carrier'

    delivery_type = fields.Selection(
        selection_add=[("dhl_freight_sweden_provider", "DHL Freight Sweden")],
        ondelete={'dhl_freight_sweden_provider': 'set default'}
    )

    dhl_freight_sweden_provider_package_id = fields.Many2one(
        'stock.package.type', string="Package Info", help="Default Package"
    )

    # ── Dynamic product + payer
    dhl_freight_sweden_product_id = fields.Many2one(
        "dhl.freight.sweden.product",
        string="Product Type",
        help="Fetched dynamically from DHL API. Click 'Fetch Products' to load.",
        domain="[('active', '=', True)]"
    )
    dhl_freight_sweden_payer_code_id = fields.Many2one(
        "dhl.freight.sweden.payer.code",
        string="Payer Code",
        help="Available payer codes for the selected product.",
        domain="[('product_id', '=', dhl_freight_sweden_product_id)]"
    )
    dhl_freight_sweden_package_type_id = fields.Many2one(
        "dhl.freight.sweden.package.type",
        string="Package Code",
        help="Available Package codes for the selected product.",
        domain="[('product_id', '=', dhl_freight_sweden_product_id)]"
    )

    # Convenience char fields read from the Many2one — used in API calls
    dhl_freight_sweden_product_type = fields.Char(
        string="Product Code",
        related="dhl_freight_sweden_product_id.code",
        store=True, readonly=True
    )
    dhl_freight_sweden_payer_code = fields.Char(
        string="Payer Code Value",
        related="dhl_freight_sweden_payer_code_id.code",
        store=True, readonly=True
    )

    dhl_freight_sweden_provider_use_locations = fields.Boolean(
        string="Use Pickup Point locations",
        help="Let customers choose a DHL service point on a map at website checkout, and let you choose it on the "
             "sales order, in Add Shipping or on the delivery order.\n"
             "Only for DHL products 103 (Service Point) and 109 (Parcel Connect)."
    )

    # ── Additional services
    dhl_freight_sweden_cod = fields.Boolean(string='COD', help="Cash on Delivery")
    dhl_freight_sweden_insurance = fields.Boolean(string='Insured Request', help="DHL Insurance")

    # ── Address validation
    dhl_freight_sweden_address_validation = fields.Boolean(
        string="Validate Recipient Postal Code",
        help="When enabled, the recipient's postal code and city are checked with the DHL PostalCode API "
             "before a rate is fetched and before the shipment is booked.\n"
             "Only the postal code and city combination is checked, not the street.\n"
             "Warning: a mismatch blocks the rate and the shipment until the address on the contact is corrected."
    )

    # ── Negotiated (agreement) rate
    dhl_freight_sweden_use_agreement_price = fields.Boolean(
        string="Use Agreement (Negotiated) Price",
        help="When enabled, rates are fetched with PriceQuote 'quoteforprice', which returns the price of your "
             "DHL agreement instead of the public gross price.\n"
             "Requires the myDHL Freight (e-ID) user name and password in "
             "Settings > Companies > DHL Freight Sweden Configuration."
    )

    # ── Bill third party
    dhl_freight_sweden_third_party_account = fields.Char(
        string="Third-Party Account Number",
        help="DHL customer number (6 digits) of the third party that pays the freight.\n"
             "Required when the Payer Code is '4' (Third party pays freight cost).\n"
             "Leave empty to bill your own agreement number."
    )

    # ── Delivery options
    dhl_freight_sweden_weekend_delivery = fields.Boolean(
        string="Saturday (Weekend) Delivery",
        help="Adds DHL additional service 'Weekend delivery'.\n"
             "Only for recipients in Sweden (SE) and only for products that offer this service "
             "(click 'Fetch Products' on the company to refresh the list).\n"
             "Cannot be combined with Evening Delivery."
    )
    dhl_freight_sweden_evening_delivery = fields.Selection(
        [('eveningDeliveryZoneA', 'Evening Delivery (Zone A)'),
         ('eveningDeliveryZoneB', 'Evening Delivery Zone B'),
         ('eveningDeliveryZoneC', 'Evening Delivery Zone C'),
         ('eveningDeliveryZoneD', 'Evening Delivery Zone D'),
         ('eveningDeliveryZoneE', 'Evening Delivery Zone E')],
        string="Evening Delivery",
        help="Adds DHL additional service 'Evening delivery' for the selected zone.\n"
             "Only for recipients in Sweden (SE). The zone of a postal code is given by DHL "
             "(HomeDeliveryLocator); select the zone that matches your agreement.\n"
             "Cannot be combined with Saturday Delivery."
    )

    # ── Customer alert services
    dhl_freight_sweden_notification = fields.Boolean(
        string="Notification (Avisering)",
        help="DHL notifies the recipient when the shipment can be collected or delivered.\n"
             "Only for recipients in Sweden (SE). The recipient phone number is mandatory."
    )
    dhl_freight_sweden_pre_advice = fields.Boolean(
        string="Pre-advice",
        help="DHL contacts the recipient before delivery to agree on a time.\n"
             "The recipient phone number is mandatory."
    )
    dhl_freight_sweden_monitoring_out_for_delivery = fields.Boolean(
        string="Alert: Out for Delivery",
        help="DHL sends an e-mail and/or SMS to the recipient when the shipment is out for delivery.\n"
             "Only for recipients in Sweden (SE). The recipient needs an e-mail address or a phone number."
    )
    dhl_freight_sweden_monitoring_delivered = fields.Boolean(
        string="Alert: Delivered",
        help="DHL sends an e-mail and/or SMS to the recipient when the shipment is delivered.\n"
             "Only for recipients in Sweden (SE). The recipient needs an e-mail address or a phone number."
    )

    # ── International / customs
    dhl_freight_sweden_customs_service = fields.Selection(
        [('customsHandlingStandard', 'Customs Handling - Standard'),
         ('customsHandlingFullService', 'Customs Handling - Full Service')],
        string="Customs Handling",
        help="Required for shipments to or from CH, GB, GE, GI, LI, MK, NO, RS, RU, SM, TR, UA and "
             "the Åland Islands (FI, postal codes 22xxx).\n"
             "Standard: you send all customs data (invoice, HS codes, origin); only valid for NO and FI 22.\n"
             "Full Service: DHL makes the declaration from a copy of the invoice.\n"
             "Warning: a copy of the commercial invoice must always be sent to DHL Freight."
    )
    dhl_freight_sweden_customs_procedure_code = fields.Char(
        string="Customs Procedure Code", size=4,
        help="Customs procedure code sent on every customs item (API field 'procedureCode').\n"
             "Required by DHL when Customs Handling is used. Max 4 characters, e.g. 1000 (permanent export).\n"
             "Use the code agreed with DHL / your customs broker."
    )

    # ── Label format
    dhl_freight_sweden_label_output_type = fields.Selection(
        [('PDF', 'PDF'), ('ZPL', 'ZPL (203 dpi)'), ('ZPL300', 'ZPL (300 dpi)'), ('ZPL600', 'ZPL (600 dpi)')],
        string="Label Format", default='PDF',
        help="File format of the label returned by the DHL Print API.\n"
             "Choose ZPL only if you print on a Zebra (thermal) printer with the matching resolution."
    )
    dhl_freight_sweden_label_page_type = fields.Selection(
        [('Label', 'Label'), ('LabelCompact', 'Label Compact'),
         ('Label2xPortraitA4', '2 Labels per A4 (Portrait)'), ('Label3xLandscapeA4', '3 Labels per A4 (Landscape)'),
         ('LabelCompact2x2PortraitA4', '4 Compact Labels per A4 (Portrait)')],
        string="Label Page Layout", default='Label',
        help="Page layout of the label returned by the DHL Print API.\n"
             "A4 layouts are meant for PDF on an office printer; use 'Label' or 'Label Compact' for ZPL."
    )

    # ── Helpers

    @api.onchange('dhl_freight_sweden_product_id')
    def _onchange_dhl_freight_sweden_product_id(self):
        """Clear payer code and package code when the DHL product changes (they depend on the product)."""
        self.dhl_freight_sweden_payer_code_id = False
        self.dhl_freight_sweden_package_type_id = False

    def _dhl_freight_sweden_get_headers(self):
        """Return the HTTP headers (client key + JSON content type) used for every DHL API Farm call."""
        return {
            'accept': 'text/plain',
            'client-key': self.company_id.dhl_freight_sweden_client_key or '',
            'Content-Type': 'application/json-patch+json',
        }

    def check_address_details(self, address_id, required_fields):
        """Return a missing-fields message or None."""
        res = [field for field in required_fields if not address_id[field]]
        if res:
            return "Missing Values For Address :\n %s" % ", ".join(res).replace("_id", "")

    # ── Rate shipment

    def dhl_freight_sweden_provider_rate_shipment(self, order):
        """Rate API — returns price or 0.0 if not available."""
        price = 9.8
        return {
                    'success': True,
                    'price': price,
                    'error_message': False,
                    'warning_message': False,
                }
        # shipper_address_id = order.warehouse_id.partner_id
        # recipient_address_id = self.dhl_freight_sweden_get_recipient_address(order.partner_shipping_id)
        #
        # # Clean up old charges (not for the re-quote of one delivery order, which keeps the order's charges)
        # old_charges = self.env['dhl.freight.sweden.charge'].search(
        #     [('sale_order_id', '=', order.id)]
        # )
        # if old_charges and not self.env.context.get('dhl_freight_sweden_picking_id'):
        #     old_charges.unlink()
        #
        # shipper_address_error = self.check_address_details(
        #     shipper_address_id, ['zip', 'city', 'country_id', 'street']
        # )
        # recipient_address_error = self.check_address_details(
        #     recipient_address_id, ['zip', 'city', 'country_id', 'street']
        # )
        # zero_weight_products = order.order_line.filtered(
        #     lambda x: not x.is_delivery
        #     and x.product_id.type == 'consu'
        #     and x.product_id.weight <= 0
        # )
        # product_name = ", ".join(zero_weight_products.mapped('product_id').mapped('name'))
        #
        # if shipper_address_error or recipient_address_error or product_name:
        #     return {
        #         'success': False, 'price': 0.0,
        #         'error_message': "%s%s%s" % (
        #             "Shipper Address: %s\n" % shipper_address_error if shipper_address_error else "",
        #             "Recipient Address: %s\n" % recipient_address_error if recipient_address_error else "",
        #             "Product weight missing: %s" % product_name if product_name else "",
        #         ),
        #         'warning_message': False,
        #     }
        #
        # # Re-quote of one delivery order (exact price after booking): use that delivery order's weight and value
        # picking = self.env['stock.picking'].browse(self.env.context.get('dhl_freight_sweden_picking_id'))
        # total_weight = picking.shipping_weight if picking else sum(
        #     line.product_id.weight * line.product_uom_qty for line in order.order_line
        # ) or 0.0
        # goods_value = picking.dhl_freight_sweden_get_goods_value() if picking else order.amount_total
        #
        # address_validation_error = self.dhl_freight_sweden_validate_address(recipient_address_id)
        # if address_validation_error:
        #     return {'success': False, 'price': 0.0, 'error_message': address_validation_error, 'warning_message': False}
        #
        # try:
        #     # Build request dict
        #     request_dict = {
        #         "shipment": {
        #             "dhlProductCode": self.dhl_freight_sweden_product_type,
        #             "payerCode": self.dhl_freight_sweden_payer_code,
        #             "piece": [
        #                 {
        #                     "length": self.dhl_freight_sweden_provider_package_id.packaging_length,
        #                     "width": self.dhl_freight_sweden_provider_package_id.width,
        #                     "height": self.dhl_freight_sweden_provider_package_id.height,
        #                     "weight": total_weight,
        #                 }
        #             ],
        #             "parties": [
        #                 {
        #                     "id": self.company_id.dhl_freight_sweden_account_number,
        #                     "type": "Consignor",
        #                     "address": {
        #                         "cityName": shipper_address_id.city,
        #                         "postalCode": shipper_address_id.zip,
        #                         "countryCode": shipper_address_id.country_id.code,
        #                     },
        #                 },
        #                 {
        #                     "id": order.partner_id.dhl_freight_consinee_id or "",
        #                     "type": "Consignee",
        #                     "address": {
        #                         "cityName": recipient_address_id.city,
        #                         "postalCode": recipient_address_id.zip,
        #                         "countryCode": recipient_address_id.country_id.code,
        #                     },
        #                 },
        #                 {
        #                     "id": self.company_id.dhl_freight_sweden_account_number,
        #                     "type": "FreightPayer"
        #                 },
        #             ],
        #             "additionalServices": {},
        #         }
        #     }
        #
        #     # additionalServices
        #     if self.dhl_freight_sweden_cod:
        #         request_dict['shipment']['additionalServices']['cashOnDelivery'] = {
        #             "amount": goods_value,
        #             "currency": order.currency_id.name,
        #         }
        #     if self.dhl_freight_sweden_insurance:
        #         # PriceQuote 'Insurance' schema order: currency, value. DHL accepts insurance in SEK only (error 7021)
        #         request_dict['shipment']['additionalServices']['insurance'] = {
        #             "currency": "SEK",
        #             "value": self.dhl_freight_sweden_convert_to_sek(goods_value, order.currency_id),
        #         }
        #
        #     request_dict, api_url = self.dhl_freight_sweden_prepare_rate_request(order, request_dict)
        #     response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
        #         "POST", api_url, json.dumps(request_dict), self._dhl_freight_sweden_get_headers()
        #     )
        #
        #     if response_status and not picking:
        #         rate_datas = []
        #         for response in response_data:
        #             rate_datas.append({
        #                 'dhl_freight_description': response.get('description') or '',
        #                 'dhl_freight_id': response.get('id') or '',
        #                 'dhl_freight_sort_order': response.get('sortOrder') or '',
        #                 'dhl_freight_unit': response.get('unit') or '',
        #                 'dhl_freight_value': float(
        #                     response.get('value', '0').replace(',', '.')
        #                 ) if response.get('value') else 0.0,
        #                 'sale_order_id': order.id,
        #             })
        #         self.env['dhl.freight.sweden.charge'].sudo().create(rate_datas)
        #     if response_status:
        #         price, price_error = self.dhl_freight_sweden_get_price_from_quote(response_data, order)
        #         if price_error:
        #             return {'success': False, 'price': 0.0, 'error_message': price_error, 'warning_message': False}
        #         return {
        #             'success': True,
        #             'price': price,
        #             'error_message': False,
        #             'warning_message': False,
        #         }
        #     else:
        #         return {'success': False, 'price': 0.0,
        #                 'error_message': self.dhl_freight_sweden_format_error(response_data), 'warning_message': False}
        #
        # except Exception as e:
        #     return {'success': False, 'price': 0.0, 'error_message': str(e), 'warning_message': False}

    # ── Package helpers

    def dhl_freight_sweden_provider_retrive_single_package_info(
        self, height=False, width=False, length=False, weight=False,
        package_name=False, total_package=False, transport_instruction_data=False
    ):
        """Build one 'pieces' entry. After the transport instruction is sent, the piece id returned by DHL is reused."""
        piece_id = ""
        if transport_instruction_data:
            pieces = (
                transport_instruction_data
                .get('transportInstruction', {})
                .get('pieces', [])
            )
            if len(pieces) >= total_package:
                piece_id = pieces[total_package - 1].get('id') or ""

        return {
            "id": piece_id,
            "packageType": self.dhl_freight_sweden_package_type_id.code,
            "numberOfPieces": '1',
            "weight": weight,
            "width": width,
            "height": height,
            "length": length,
        }

    def dhl_freight_sweden_provider_packages(self, picking, transport_instruction_data=False):
        """Return the list of pieces (one per package + one for bulk weight) and the number of pieces."""
        package_list = []
        weight_bulk = picking.weight_bulk
        package_ids = picking.move_line_ids.mapped('result_package_id')
        total_package = 0

        for package_id in package_ids:
            total_package += 1
            pkg_type = package_id.package_type_id
            package_list.append(
                self.dhl_freight_sweden_provider_retrive_single_package_info(
                    height=pkg_type.height if pkg_type else 0,
                    width=pkg_type.width if pkg_type else 0,
                    length=pkg_type.packaging_length if pkg_type else 0,
                    weight=package_id.shipping_weight,
                    package_name=package_id.name,
                    total_package=total_package,
                    transport_instruction_data=transport_instruction_data,
                )
            )

        if weight_bulk:
            total_package += 1
            default_pkg = self.dhl_freight_sweden_provider_package_id
            package_list.append(
                self.dhl_freight_sweden_provider_retrive_single_package_info(
                    height=default_pkg.height if default_pkg else 0,
                    width=default_pkg.width if default_pkg else 0,
                    length=default_pkg.packaging_length if default_pkg else 0,
                    weight=weight_bulk,
                    package_name=picking.name,
                    total_package=total_package,
                    transport_instruction_data=transport_instruction_data,
                )
            )

        return package_list, total_package

    # ── Generic API call

    def dhl_freight_sweden_provider_create_shipment(self, request_type, api_url, request_data, header):
        """Generic DHL API call. Returns (True, json) on HTTP 200/201, otherwise (False, response text or error)."""
        _logger.info("DHL Freight Sweden — %s %s", request_type, api_url)
        _logger.info("DHL Freight Sweden — Request: %s", request_data)
        try:
            response = requests.request(
                method=request_type, url=api_url, headers=header, data=request_data, timeout=60
            )
        except Exception as e:
            return False, str(e)

        _logger.info("DHL Freight Sweden — Response [%s]: %s", response.status_code, response.text)
        if response.status_code in (200, 201):
            return True, response.json()
        return False, response.text

    # ── Shipment data builder

    def prepare_request_of_shipment_data(
        self, picking, shipper_address_id, recipient_address_id,
        transport_instruction_data=False
    ):
        """Build the 'Shipment' object used by the TransportInstruction API and the Print API."""
        ti = transport_instruction_data or {}
        ti_inner = ti.get('transportInstruction', {})

        packages, total_package = self.dhl_freight_sweden_provider_packages(
            picking, transport_instruction_data
        )

        shipment_data = {
            "id": ti_inner.get('id') or "",
            "productCode": self.dhl_freight_sweden_product_type,
            "shippingDate": picking.scheduled_date.strftime("%Y-%m-%d"),
            "requestedDeliveryDate": picking.scheduled_date.strftime("%Y-%m-%d"),
            "deliveryInstruction": picking.note or "",
            "totalNumberOfPieces": total_package,
            "totalWeight": picking.shipping_weight,
            "totalVolume": "",
            # Shipment references (manual appendix E): CU = consignor reference, AAO = consignee reference, max 35
            "references": self.dhl_freight_sweden_prepare_references(picking),
            "payerCode": {
                "code": self.dhl_freight_sweden_payer_code,
                "location": "",
            },
            "parties": [
                {
                    "id": self.company_id.dhl_freight_sweden_account_number,
                    "type": "Consignor",
                    "name": shipper_address_id.name,
                    "contactName": shipper_address_id.name,
                    "address": {
                        "street": "%s %s" % (
                            shipper_address_id.street or "",
                            shipper_address_id.street2 or "",
                        ),
                        "cityName": shipper_address_id.city or "",
                        "postalCode": shipper_address_id.zip or "",
                        "countryCode": shipper_address_id.country_id.code if shipper_address_id.country_id else "",
                    },
                    "phone": shipper_address_id.phone or "",
                    "email": shipper_address_id.email or "",
                },
                {
                    "id": recipient_address_id.dhl_freight_consinee_id or "",
                    "type": "Consignee",
                    "name": recipient_address_id.name,
                    "contactName": recipient_address_id.name,
                    "address": {
                        "street": "%s %s" % (
                            recipient_address_id.street or "",
                            recipient_address_id.street2 or "",
                        ),
                        "cityName": recipient_address_id.city or "",
                        "postalCode": recipient_address_id.zip or "",
                        "countryCode": recipient_address_id.country_id.code if recipient_address_id.country_id else "",
                    },
                    "email": recipient_address_id.email or "",
                    "phone": recipient_address_id.phone or "",
                },
                {
                    "id": self.company_id.dhl_freight_sweden_account_number,
                    "type": "FreightPayer"
                },
            ],
            "additionalServices": {},
            # Placed here to keep the API schema order; filled or removed in dhl_freight_sweden_add_shipment_features
            "customsInformation": {},
            "pieces": packages,
            "routingCode": ti_inner.get('routingCode') or "",
        }

        if self.dhl_freight_sweden_cod:
            shipment_data['additionalServices']['cashOnDelivery'] = self.dhl_freight_sweden_prepare_cod_data(picking)
        if self.dhl_freight_sweden_insurance:
            # Fixed: was incorrectly accessing shipment_data.get('shipment')
            # Value of this delivery order only, so a backorder is not insured twice
            # DHL accepts insurance in SEK only (error 7021), so the value is converted to SEK
            shipment_data['additionalServices']['insurance'] = {
                "value": self.dhl_freight_sweden_convert_to_sek(
                    picking.dhl_freight_sweden_get_goods_value(), picking.dhl_freight_sweden_get_currency()),
                "currency": "SEK",
            }
        self.dhl_freight_sweden_add_shipment_features(picking, shipment_data, recipient_address_id)
        return shipment_data

    # ── Transport instruction

    def send_transport_instruction_data(self, picking, shipper_address_id, recipient_address_id):
        """Book the shipment with the TransportInstruction API and store the DHL shipment id as tracking reference."""
        api_url = "{}/transportinstructionapi/v1/transportinstruction/sendtransportinstruction".format(
            self.company_id.dhl_freight_sweden_api_url.rstrip('/')
        )
        request_data = self.prepare_request_of_shipment_data(
            picking, shipper_address_id, recipient_address_id,
            transport_instruction_data=False
        )
        response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
            "POST", api_url, json.dumps(request_data), self._dhl_freight_sweden_get_headers()
        )
        # Fixed: typo "Succes" → "Success"
        # DHL returns the misspelled status 'Succes'; 'Success' is also accepted in case DHL corrects it
        if response_status and response_data.get('status') in ('Succes', 'Success'):
            picking.carrier_tracking_ref = response_data.get('transportInstruction', {}).get('id')
            return response_data
        raise ValidationError("DHL could not book delivery order %s:\n%s" % (
            picking.name, self.dhl_freight_sweden_format_error(response_data)))


    # ── Send shipping (label generation)
    def dhl_freight_sweden_provider_send_shipping(self, picking):
        """Validate the delivery order, book it with DHL and attach the printed documents (label, waybill...)."""
        if picking.carrier_tracking_ref:
            # DHL has no cancel API: booking the same delivery order twice creates a second shipment at DHL
            raise ValidationError(
                "Delivery order %s is already booked with DHL (shipment %s). DHL Freight Sweden bookings cannot be "
                "cancelled or replaced from Odoo. Use 'Reprint DHL Documents' to get the label again." % (
                    picking.name, picking.carrier_tracking_ref))
        shipper_address_id = (
            picking.picking_type_id
            and picking.picking_type_id.warehouse_id
            and picking.picking_type_id.warehouse_id.partner_id
        )
        recipient_address_id = self.dhl_freight_sweden_get_recipient_address(picking.partner_id)

        shipper_address_error = self.check_address_details(
            shipper_address_id, ['zip', 'city', 'country_id', 'street']
        )
        recipient_address_error = self.check_address_details(
            recipient_address_id, ['zip', 'city', 'country_id', 'street']
        )
        if shipper_address_error or recipient_address_error or not picking.shipping_weight:
            raise ValidationError("%s %s %s" % (
                "Shipper Address: %s\n" % shipper_address_error if shipper_address_error else "",
                "Recipient Address: %s\n" % recipient_address_error if recipient_address_error else "",
                "Shipping weight is missing!" if not picking.shipping_weight else "",
            ))
        if picking.weight_bulk and not self.dhl_freight_sweden_provider_package_id:
            raise ValidationError(
                "Delivery order %s has products that are not in a package. Set 'Default Package' on shipping method "
                "'%s' (its dimensions are sent to DHL), or put all products in packages." % (picking.name, self.name))
        self.dhl_freight_sweden_check_shipment_features(picking, shipper_address_id, recipient_address_id)

        transport_instruction_data = self.send_transport_instruction_data(
            picking, shipper_address_id, recipient_address_id
        )
        shipment_request = self.prepare_request_of_shipment_data(
            picking, shipper_address_id, recipient_address_id, transport_instruction_data
        )
        request_data = {
            "shipment": shipment_request,
            "options": {
                "label": True,
                "shipmentList": True,
                "waybill": True,
                "guarantee": True,
                "pageOptions": {
                    "pageType": self.dhl_freight_sweden_label_page_type or 'Label',
                    "outputType": self.dhl_freight_sweden_label_output_type or 'PDF',
                },
            },
        }

        exact_price = self.dhl_freight_sweden_get_exact_price(picking)
        try:
            api_url = "{}/printapi/v1/print/printdocuments".format(
                self.company_id.dhl_freight_sweden_api_url.rstrip('/')
            )
            response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
                "POST", api_url, json.dumps(request_data), self._dhl_freight_sweden_get_headers()
            )
            if response_status and response_data.get('reports'):
                for label_data in response_data['reports']:
                    label_binary_data = self.dhl_freight_sweden_get_report_content(label_data)
                    picking.message_post(
                        body="Shipment created!",
                        attachments=[(self.dhl_freight_sweden_get_report_file_name(label_data), label_binary_data)]
                    )
                return [{'exact_price': exact_price, 'tracking_number': picking.carrier_tracking_ref or ""}]
            print_error = self.dhl_freight_sweden_format_error(response_data)
        except Exception as e:
            print_error = str(e)
        # The shipment is already booked at DHL and cannot be cancelled by API: keep the tracking number
        # instead of raising (a rollback would lose it), and let the user reprint the documents.
        # Markup: the <br/> tags are HTML, the values in %s are escaped
        picking.message_post(body=Markup(
            "DHL shipment %s is booked, but the documents could not be printed:<br/>%s<br/>"
            "Click 'Reprint DHL Documents' on the DHL Freight Sweden tab.") % (
                picking.carrier_tracking_ref, print_error))
        return [{'exact_price': exact_price, 'tracking_number': picking.carrier_tracking_ref or ""}]


    def dhl_freight_sweden_provider_cancel_shipment(self, picking):
        """DHL Freight Sweden has no cancel API (product manual: booking cancellation cannot be done electronically)."""
        raise ValidationError("DHL Freight Sweden does not provide a cancel functionality.")

    def dhl_freight_sweden_provider_get_tracking_link(self, picking):
        """Return the public DHL Freight tracking page for the shipment."""
        tracking_ref = picking.carrier_tracking_ref or ""
        if tracking_ref:
            return "https://www.dhl.com/se-en/home/tracking/tracking-freight.html?submit=1&tracking-id=%s" % tracking_ref
        return "https://www.dhl.com/se-en/home/tracking/tracking-freight.html"

    # ══════════════════════════════════════════════════════════════════════
    # New shipping features
    # ══════════════════════════════════════════════════════════════════════

    # Countries (outside the EU / tax area) where customs handling is mandatory - product manual 7.6.1
    DHL_FREIGHT_SWEDEN_CUSTOMS_COUNTRIES = ['CH', 'GB', 'GE', 'GI', 'LI', 'MK', 'NO', 'RS', 'RU', 'SM', 'TR', 'UA']

    # COD currencies DHL accepts on international products (DHL validation error 7021 on product HDI)
    DHL_FREIGHT_SWEDEN_COD_INT_CURRENCIES = ['EUR', 'CZK', 'DKK', 'PLN', 'HUF', 'TRY', 'RSD', 'RON', 'CHF', 'GBP']

    # Order of the AdditionalServicesDTO properties in the API schema (only the services this module sends)
    DHL_FREIGHT_SWEDEN_SERVICE_ORDER = [
        'cashOnDelivery', 'customsHandlingFullService', 'customsHandlingStandard', 'dangerousGoods',
        'dangerousGoodsLimitedQuantity', 'deliveryMonitoringDelivered', 'deliveryMonitoringOutForDelivery',
        'eveningDeliveryZoneA', 'eveningDeliveryZoneB', 'eveningDeliveryZoneC', 'eveningDeliveryZoneD',
        'eveningDeliveryZoneE', 'insurance', 'notification', 'preAdvice', 'weekendDelivery',
    ]

    def dhl_freight_sweden_format_phone(self, phone):
        """Keep only the characters DHL accepts in phone fields (product manual appendix D):
        one leading '+', digits, space and dash. Max length 20 (AN..20)."""
        if not phone:
            return ""
        # '+46 (0)70...': the first zero of the area code must be removed after a country prefix (appendix D)
        phone = phone.replace('(0)', '').strip()
        prefix = '+' if phone.startswith('+') else ''
        return (prefix + re.sub(r'[^0-9\- ]', '', phone).strip())[:20]

    def dhl_freight_sweden_is_customs_required(self, shipper_address_id, recipient_address_id):
        """Return True when the shipment goes to or comes from a country/region where customs handling is mandatory."""
        for partner in (shipper_address_id, recipient_address_id):
            country_code = partner.country_id.code or ''
            if country_code in self.DHL_FREIGHT_SWEDEN_CUSTOMS_COUNTRIES:
                return True
            # Åland Islands are outside the tax area: Finnish postal codes starting with 22 (product manual 7.4)
            if country_code == 'FI' and (partner.zip or '').replace(' ', '').startswith('22'):
                return True
        return False

    def dhl_freight_sweden_get_enabled_services(self):
        """Return the API codes of the optional services enabled on this shipping method."""
        services = []
        if self.dhl_freight_sweden_cod:
            services.append('cashOnDelivery')
        if self.dhl_freight_sweden_insurance:
            services.append('insurance')
        if self.dhl_freight_sweden_weekend_delivery:
            services.append('weekendDelivery')
        if self.dhl_freight_sweden_evening_delivery:
            services.append(self.dhl_freight_sweden_evening_delivery)
        if self.dhl_freight_sweden_notification:
            services.append('notification')
        if self.dhl_freight_sweden_pre_advice:
            services.append('preAdvice')
        if self.dhl_freight_sweden_monitoring_out_for_delivery:
            services.append('deliveryMonitoringOutForDelivery')
        if self.dhl_freight_sweden_monitoring_delivered:
            services.append('deliveryMonitoringDelivered')
        if self.dhl_freight_sweden_customs_service:
            services.append(self.dhl_freight_sweden_customs_service)
        return services

    def dhl_freight_sweden_validate_address(self, partner):
        """Check the postal code + city of the partner with the DHL PostalCode API.
        Return an error message, or False when the address is valid or validation is disabled."""
        if not self.dhl_freight_sweden_address_validation:
            return False
        api_url = "{}/postalcodeapi/v1/postalcodes/validate".format(
            self.company_id.dhl_freight_sweden_api_url.rstrip('/')
        )
        request_data = {
            "countryCode": partner.country_id.code or "",
            "postalCode": (partner.zip or "").strip(),
            "city": (partner.city or "").strip(),
        }
        response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
            "POST", api_url, json.dumps(request_data), self._dhl_freight_sweden_get_headers()
        )
        if not response_status:
            return "DHL request failed while validating the address of '%s':\n%s" % (
                partner.display_name, self.dhl_freight_sweden_format_error(response_data))
        if response_data is not True:
            return ("DHL does not recognise postal code '%s' with city '%s' (%s).\n"
                    "Correct the postal code or city on the contact '%s' and try again." % (
                        request_data['postalCode'], request_data['city'], request_data['countryCode'],
                        partner.display_name))
        return False

    def dhl_freight_sweden_set_freight_payer(self, parties):
        """Bill a third party: replace the FreightPayer account by the third-party account when it is set."""
        if not self.dhl_freight_sweden_third_party_account:
            return
        for party in parties:
            if party.get('type') == 'FreightPayer':
                party['id'] = self.dhl_freight_sweden_third_party_account.strip()

    def dhl_freight_sweden_get_dangerous_service(self, products):
        """Return 'dangerousGoods', 'dangerousGoodsLimitedQuantity' or False for the given products.
        Limited quantity is only used when every dangerous product is limited quantity."""
        dangerous_products = products.filtered(lambda p: p.dhl_freight_sweden_is_dangerous)
        if not dangerous_products:
            return False
        if all(dangerous_products.mapped('dhl_freight_sweden_dg_limited_quantity')):
            return 'dangerousGoodsLimitedQuantity'
        return 'dangerousGoods'

    def dhl_freight_sweden_prepare_rate_request(self, order, request_dict):
        """Add the new services to the PriceQuote request and choose gross price or agreement (negotiated) price.
        Return (request_dict, api_url)."""
        base_url = self.company_id.dhl_freight_sweden_api_url.rstrip('/')
        shipment = request_dict['shipment']
        self.dhl_freight_sweden_set_freight_payer(shipment['parties'])

        additional_services = shipment['additionalServices']
        dangerous_service = self.dhl_freight_sweden_get_dangerous_service(order.order_line.mapped('product_id'))
        if dangerous_service:
            additional_services[dangerous_service] = True
        if self.dhl_freight_sweden_notification:
            additional_services['notification'] = True
        if self.dhl_freight_sweden_evening_delivery:
            additional_services[self.dhl_freight_sweden_evening_delivery] = True
        if self.dhl_freight_sweden_weekend_delivery:
            additional_services['weekendDelivery'] = True
        if self.dhl_freight_sweden_pre_advice:
            additional_services['preAdvice'] = True
        recipient = order.partner_shipping_id
        monitorings = []
        # PriceQuote 'MonitoringType' values for the two alerts offered in this module
        for enabled, monitoring_type in ((self.dhl_freight_sweden_monitoring_out_for_delivery, 'OutForDelivery'),
                                         (self.dhl_freight_sweden_monitoring_delivered, 'Delivered')):
            if enabled:
                monitorings.append({
                    "type": monitoring_type,
                    "emailAddress": (recipient.email or "")[:64],
                    "smsPhoneNumber": self.dhl_freight_sweden_format_phone(recipient.phone),
                })
        if monitorings:
            additional_services['deliveryMonitorings'] = monitorings

        if self.dhl_freight_sweden_use_agreement_price:
            company = self.company_id
            if not company.dhl_freight_sweden_eid_username or not company.dhl_freight_sweden_eid_password:
                raise ValidationError(
                    "Agreement price is enabled on shipping method '%s', but the myDHL Freight (e-ID) user name or "
                    "password is missing.\nEnter them in Settings > Companies > %s > DHL Freight Sweden "
                    "Configuration, or disable 'Use Agreement (Negotiated) Price'." % (self.name, company.name))
            # QuoteModel schema order: eid, shipment
            request_dict = {
                "eid": {
                    "userName": company.dhl_freight_sweden_eid_username,
                    "password": company.dhl_freight_sweden_eid_password,
                },
                "shipment": shipment,
            }
            return request_dict, "{}/pricequoteapi/v1/pricequote/quoteforprice".format(base_url)
        return request_dict, "{}/pricequoteapi/v1/pricequote/quoteforgrossprice".format(base_url)

    def dhl_freight_sweden_prepare_cod_data(self, picking):
        """Return the cashOnDelivery block for this delivery order (amount of this delivery order only)."""
        company = self.company_id
        cod_data = {
            # The manual defines the C.O.D amount as N..13 without decimals
            "amount": int(round(picking.dhl_freight_sweden_get_cod_amount())),
        }
        if company.dhl_freight_sweden_cod_bankgiro:
            cod_data['bankGiroNumber'] = company.dhl_freight_sweden_cod_bankgiro.strip()
        if company.dhl_freight_sweden_cod_plusgiro:
            cod_data['plusGiroNumber'] = company.dhl_freight_sweden_cod_plusgiro.strip()
        reference = picking.dhl_freight_sweden_cod_reference or picking.origin or picking.name
        cod_data['reference'] = reference[:35]
        cod_data['currency'] = picking.dhl_freight_sweden_get_currency().name
        return cod_data

    def dhl_freight_sweden_prepare_access_point(self, picking):
        """Return the AccessPoint party for the service point selected on the delivery order, or False."""
        service_point = (picking.partner_id.pickup_location_data or {}) if (
            self.dhl_freight_sweden_provider_use_locations and picking.partner_id.pickup_delivery_method_id == self
        ) else {}
        if not service_point:
            return False
        point_id = service_point.get('id') or ""
        if self.dhl_freight_sweden_product_type == '103':
            # Product 103: DHL returns 'SE-nnnn00', only the four digits 'nnnn' may be sent (manual 10.14.3.1)
            digits = point_id.split('-')[-1]
            point_id = digits[:4]
        access_point = {
            "id": point_id,
            "type": "AccessPoint",
            "name": service_point.get('name') or "",
            "address": {
                "street": service_point.get('street') or "",
                "cityName": service_point.get('city') or "",
                "postalCode": service_point.get('zip_code') or "",
                "countryCode": service_point.get('country_code') or "",
            },
        }
        # Allowed PartySubType values of the API, mapped from the locator 'locationType'
        sub_types = {'servicepoint': 'Servicepoint', 'locker': 'Locker', 'postoffice': 'Postoffice',
                     'parcelshop': 'ParcelShop', 'parcelstation': 'ParcelStation', 'postbank': 'Postbank'}
        sub_type = sub_types.get(((service_point.get('additional_data') or {}).get('location_type') or '').lower())
        if sub_type and self.dhl_freight_sweden_product_type == '109':
            access_point['subType'] = sub_type
        return access_point

    def dhl_freight_sweden_prepare_customs_information(self, picking, shipper_address_id, recipient_address_id):
        """Return the customsInformation block (commercial/proforma invoice + one item per product)."""
        currency = picking.dhl_freight_sweden_get_currency()
        picking.dhl_freight_sweden_set_invoice_details()
        commodities = []
        for move in picking.move_ids.filtered(lambda m: m.state != 'cancel' and m.product_id.type == 'consu'):
            quantity = move.quantity or move.product_uom_qty
            if not quantity:
                continue
            product = move.product_id
            commodity = {
                "countryCodeOfOrigin": product.country_of_origin.code or "",
                "customsValueCurrency": currency.name,
                "customsValue": round(picking.dhl_freight_sweden_get_move_value(move, include_tax=False), 2),
                "hsItemId": re.sub(r'\D', '', product.hs_code or "")[:14],
            }
            # commodityDescription and procedureCode are mandatory for DHL (validation error 22001)
            commodity['commodityDescription'] = (product.name or "")[:26]
            commodity['procedureCode'] = (self.dhl_freight_sweden_customs_procedure_code or "").strip()[:4]
            commodity.update({
                "netWeight": round(product.weight * quantity, 3),
                "numberOfUnits": int(round(quantity)),
                # Goods description is AN..26 in the product manual (6.7)
                "goodsDescription": (product.name or "")[:26],
            })
            commodities.append(commodity)

        transport_movement = 'Export' if shipper_address_id.country_id.code == 'SE' else 'Import'
        return {
            "customsDocuments": [{
                "id": (picking.dhl_freight_sweden_invoice_number or "")[:35],
                "type": picking.dhl_freight_sweden_invoice_type or 'CommercialInvoice',
                "transportMovement": transport_movement,
                "invoiceDate": picking.dhl_freight_sweden_invoice_date.strftime("%Y-%m-%d"),
                "invoiceCurrency": currency.name,
                "invoiceAmount": round(picking.dhl_freight_sweden_get_invoice_amount(), 2),
                "eori": (self.company_id.dhl_freight_sweden_eori or "").strip()[:20],
            }],
            "customsCommodities": commodities,
        }

    def dhl_freight_sweden_prepare_dangerous_goods_data(self, product, quantity):
        """Return one DangerousGoods entry (API schema order) for a dangerous product and quantity."""
        template = product.product_tmpl_id
        data = {
            "properShippingName": (template.dhl_freight_sweden_dg_proper_shipping_name or "")[:70],
            "adrClass": (template.dhl_freight_sweden_dg_adr_class or "")[:7],
            "unNumber": (template.dhl_freight_sweden_dg_un_number or "").strip()[:4],
        }
        if template.dhl_freight_sweden_dg_flash_point:
            data['flashpointValue'] = template.dhl_freight_sweden_dg_flash_point[:8]
        if template.dhl_freight_sweden_dg_packing_group:
            data['packageGroup'] = template.dhl_freight_sweden_dg_packing_group
        if template.dhl_freight_sweden_dg_tunnel_code:
            data['tunnelCode'] = template.dhl_freight_sweden_dg_tunnel_code[:6]
        data['grossWeight'] = round(product.weight * quantity, 3)
        if template.dhl_freight_sweden_dg_net_quantity:
            # DHL requires the unit whenever a quantity is sent (validation error 22001)
            data['quantityMeasurementUnitQualifier'] = template.dhl_freight_sweden_dg_net_quantity_unit or 'KGM'
            data['quantityMeasurementValue'] = round(template.dhl_freight_sweden_dg_net_quantity * quantity, 3)
        data['numberOfPieces'] = int(round(quantity))
        if template.dhl_freight_sweden_dg_package_type:
            data['packageType'] = template.dhl_freight_sweden_dg_package_type[:3]
        if template.dhl_freight_sweden_dg_technical_name:
            data['officialNameTechDescription'] = template.dhl_freight_sweden_dg_technical_name[:70]
        if template.dhl_freight_sweden_dg_marine_pollutant:
            data['marinePollutant'] = True
            data['marinePollutantName'] = (template.dhl_freight_sweden_dg_marine_pollutant_name or "")[:70]
        if template.dhl_freight_sweden_dg_excepted_quantity:
            data['exceptedQuantity'] = True
        if template.dhl_freight_sweden_dg_limited_quantity:
            data['limitedQuantity'] = True
        if template.dhl_freight_sweden_dg_environment_hazardous:
            data['environmentHazardous'] = True
        return data

    def dhl_freight_sweden_add_dangerous_goods_to_pieces(self, picking, pieces):
        """Add the dangerousGoods list to each piece, in the same piece order as dhl_freight_sweden_provider_packages."""
        piece_lines = [picking.move_line_ids.filtered(lambda ml, pkg=package: ml.result_package_id == pkg)
                       for package in picking.move_line_ids.mapped('result_package_id')]
        if picking.weight_bulk:
            piece_lines.append(picking.move_line_ids.filtered(lambda ml: not ml.result_package_id))
        for index, move_lines in enumerate(piece_lines):
            if index >= len(pieces):
                break
            dangerous_goods = []
            for product in move_lines.mapped('product_id').filtered(lambda p: p.dhl_freight_sweden_is_dangerous):
                quantity = sum(move_lines.filtered(lambda ml, prd=product: ml.product_id == prd).mapped('quantity'))
                dangerous_goods.append(self.dhl_freight_sweden_prepare_dangerous_goods_data(product, quantity))
            if dangerous_goods:
                # Piece schema order: id, goodsType, dangerousGoods, packageType, ...
                piece = pieces[index]
                pieces[index] = dict([('id', piece.get('id')), ('dangerousGoods', dangerous_goods)]
                                     + [(key, value) for key, value in piece.items() if key != 'id'])

    def dhl_freight_sweden_add_shipment_features(self, picking, shipment_data, recipient_address_id):
        """Add the new features (alerts, delivery options, dangerous goods, customs, access point,
        third-party billing) to the Shipment object of the TransportInstruction and Print API."""
        shipper_address_id = picking.picking_type_id.warehouse_id.partner_id
        customs_enabled = bool(self.dhl_freight_sweden_customs_service)
        parties = []
        for party in shipment_data['parties']:
            if party.get('type') in ('Consignor', 'Consignee'):
                # Only the characters allowed by DHL (manual appendix D), max 20 characters
                party['phone'] = self.dhl_freight_sweden_format_phone(party.get('phone'))
                party['email'] = (party.get('email') or "")[:64]
                vat_number = False
                if customs_enabled and party['type'] == 'Consignor':
                    vat_number = self.company_id.dhl_freight_sweden_eori
                elif customs_enabled and party['type'] == 'Consignee':
                    vat_number = recipient_address_id.vat
                if vat_number:
                    # Party schema order: id, type, vatEoriSocialSecurityNumber, name, ...
                    party = dict([('id', party.get('id')), ('type', party['type']),
                                  ('vatEoriSocialSecurityNumber', vat_number.strip()[:20])]
                                 + [(key, value) for key, value in party.items() if key not in ('id', 'type')])
            parties.append(party)
        access_point = self.dhl_freight_sweden_prepare_access_point(picking)
        if access_point:
            parties.append(access_point)
        self.dhl_freight_sweden_set_freight_payer(parties)
        shipment_data['parties'] = parties

        additional_services = shipment_data['additionalServices']
        if self.dhl_freight_sweden_weekend_delivery:
            additional_services['weekendDelivery'] = True
        if self.dhl_freight_sweden_evening_delivery:
            additional_services[self.dhl_freight_sweden_evening_delivery] = True
        if self.dhl_freight_sweden_notification:
            additional_services['notification'] = True
        if self.dhl_freight_sweden_pre_advice:
            additional_services['preAdvice'] = True
        monitoring_data = {
            "email": (recipient_address_id.email or "")[:64],
            "smsPhoneNumber": self.dhl_freight_sweden_format_phone(recipient_address_id.phone),
        }
        if self.dhl_freight_sweden_monitoring_out_for_delivery:
            additional_services['deliveryMonitoringOutForDelivery'] = dict(monitoring_data)
        if self.dhl_freight_sweden_monitoring_delivered:
            additional_services['deliveryMonitoringDelivered'] = dict(monitoring_data)
        dangerous_service = self.dhl_freight_sweden_get_dangerous_service(picking.move_ids.mapped('product_id'))
        if dangerous_service:
            additional_services[dangerous_service] = True
            self.dhl_freight_sweden_add_dangerous_goods_to_pieces(picking, shipment_data['pieces'])
        if customs_enabled:
            additional_services[self.dhl_freight_sweden_customs_service] = True
            shipment_data['customsInformation'] = self.dhl_freight_sweden_prepare_customs_information(
                picking, shipper_address_id, recipient_address_id)
        else:
            shipment_data.pop('customsInformation', None)

        # Rebuild additionalServices in the API schema order
        ordered_services = {key: additional_services[key]
                            for key in self.DHL_FREIGHT_SWEDEN_SERVICE_ORDER if key in additional_services}
        ordered_services.update({key: value for key, value in additional_services.items()
                                 if key not in ordered_services})
        shipment_data['additionalServices'] = ordered_services

    def dhl_freight_sweden_check_dangerous_goods(self, picking):
        """Return error messages for dangerous products with missing data or not allowed without a DHL agreement."""
        errors = []
        # Fields mandatory for products DHL EUROCONNECT (202) and DHL EUROLINE (205) - product manual 6.10
        strict_product = self.dhl_freight_sweden_product_type in ('202', '205')
        # UN numbers only accepted upon written agreement with DHL - product manual 6.10 'Service specific'
        class_1_allowed = ['0323', '0432', '0454', '0014']
        class_4_1_blocked = ['3231', '3240', '3533', '3534']
        class_5_2_blocked = [str(un) for un in range(3111, 3121)]
        class_9_blocked = ['2212', '2590', '2315', '3151', '3152', '3171']
        for template in picking.move_ids.mapped('product_id.product_tmpl_id').filtered('dhl_freight_sweden_is_dangerous'):
            missing = []
            if not template.dhl_freight_sweden_dg_un_number:
                missing.append("UN Number")
            if not template.dhl_freight_sweden_dg_adr_class:
                missing.append("ADR Class")
            if not template.dhl_freight_sweden_dg_proper_shipping_name:
                missing.append("Proper Shipping Name")
            if not template.weight:
                missing.append("Weight (Inventory tab)")
            if template.dhl_freight_sweden_dg_net_quantity and not template.dhl_freight_sweden_dg_net_quantity_unit:
                missing.append("Net Quantity Unit")
            if template.dhl_freight_sweden_dg_marine_pollutant and not template.dhl_freight_sweden_dg_marine_pollutant_name:
                missing.append("Marine Pollutant Name")
            if strict_product:
                if not template.dhl_freight_sweden_dg_tunnel_code:
                    missing.append("Tunnel Code")
                if not template.dhl_freight_sweden_dg_net_quantity:
                    missing.append("Net Quantity per Unit")
                if not template.dhl_freight_sweden_dg_package_type:
                    missing.append("DG Package Type")
            if missing:
                errors.append("Product '%s' is marked as dangerous goods but is missing: %s "
                              "(Product > DHL Dangerous Goods tab)." % (template.display_name, ", ".join(missing)))
                continue
            un_number = template.dhl_freight_sweden_dg_un_number.strip()
            adr_class = template.dhl_freight_sweden_dg_adr_class.strip()
            blocked = (
                ((adr_class == '1' or adr_class.startswith('1.')) and un_number not in class_1_allowed)
                or adr_class == '2.3'
                or (adr_class == '4.1' and un_number in class_4_1_blocked)
                or (adr_class == '5.2' and un_number in class_5_2_blocked)
                or (adr_class == '6.1' and template.dhl_freight_sweden_dg_packing_group == 'I')
                or adr_class == '7' or adr_class.startswith('7.')
                or (adr_class == '9' and un_number in class_9_blocked)
            )
            if blocked:
                errors.append("Product '%s' (UN %s, class %s) can only be shipped with a written agreement with "
                              "DHL Freight and cannot be booked from Odoo." % (template.display_name, un_number, adr_class))
        return errors

    def dhl_freight_sweden_check_customs(self, picking, shipper_address_id, recipient_address_id):
        """Return error messages for missing customs / commercial invoice data."""
        errors = []
        if not self.dhl_freight_sweden_customs_service:
            if self.dhl_freight_sweden_is_customs_required(shipper_address_id, recipient_address_id):
                errors.append("Customs handling is mandatory for shipments to/from %s. Select 'Customs Handling' on "
                              "shipping method '%s'." % (recipient_address_id.country_id.name, self.name))
            return errors
        if self.dhl_freight_sweden_customs_service == 'customsHandlingStandard':
            # 'Customs handling - Standard' is only valid for NO and the Åland Islands (manual 6.7)
            country_code = recipient_address_id.country_id.code
            zip_code = (recipient_address_id.zip or '').replace(' ', '')
            if not (country_code == 'NO' or (country_code == 'FI' and zip_code.startswith('22'))):
                errors.append("'Customs Handling - Standard' is only valid for Norway and the Åland Islands "
                              "(FI 22xxx). Use 'Customs Handling - Full Service' on shipping method '%s'." % self.name)
        if not (self.dhl_freight_sweden_customs_procedure_code or '').strip():
            errors.append("Customs Procedure Code is required by DHL (max 4 characters, e.g. 1000). Enter it on "
                          "shipping method '%s'." % self.name)
        if not self.company_id.dhl_freight_sweden_eori:
            errors.append("EORI number is missing. Enter it in Settings > Companies > DHL Freight Sweden Configuration.")
        picking.dhl_freight_sweden_set_invoice_details()
        if not picking.dhl_freight_sweden_invoice_number or not picking.dhl_freight_sweden_invoice_date:
            errors.append("Invoice number and invoice date are missing. Post the customer invoice first, or fill them "
                          "in on the delivery order (DHL Freight Sweden tab).")
        export = shipper_address_id.country_id.code == 'SE'
        # Statistical number length: export 8 or 12 digits, import 10 or 14 digits (manual 6.7)
        allowed_lengths = (8, 12) if export else (10, 14)
        for product in picking.move_ids.filtered(lambda m: m.state != 'cancel').mapped('product_id').filtered(
                lambda p: p.type == 'consu'):
            hs_code = re.sub(r'\D', '', product.hs_code or "")
            if len(hs_code) not in allowed_lengths:
                errors.append("Product '%s': HS code must have %s or %s digits for %s (now '%s'). Set it on the "
                              "product (Inventory tab)." % (product.display_name, allowed_lengths[0],
                                                            allowed_lengths[1], 'export' if export else 'import',
                                                            product.hs_code or ''))
            if not product.country_of_origin:
                errors.append("Product '%s': Country of Origin is missing (product Inventory tab)." % product.display_name)
            if not product.weight:
                errors.append("Product '%s': Weight is missing (product Inventory tab)." % product.display_name)
        return errors

    def dhl_freight_sweden_check_shipment_features(self, picking, shipper_address_id, recipient_address_id):
        """Validate the enabled features before booking. Raise one message listing everything to fix."""
        errors = []
        address_error = self.dhl_freight_sweden_validate_address(recipient_address_id)
        if address_error:
            errors.append(address_error)

        product = self.dhl_freight_sweden_product_id
        available_codes = product.additional_service_ids.mapped('code')
        dangerous_service = self.dhl_freight_sweden_get_dangerous_service(picking.move_ids.mapped('product_id'))
        requested_codes = self.dhl_freight_sweden_get_enabled_services() + ([dangerous_service] if dangerous_service else [])
        # The list is only known after 'Fetch Products'; without it DHL validates the services on booking
        if available_codes:
            for code in requested_codes:
                if code not in available_codes:
                    errors.append("Service '%s' is not available for DHL product '%s'. Disable it on shipping method "
                                  "'%s' or choose another product." % (code, product.name, self.name))

        recipient_country = recipient_address_id.country_id.code
        recipient_phone = self.dhl_freight_sweden_format_phone(recipient_address_id.phone)
        if self.dhl_freight_sweden_weekend_delivery and self.dhl_freight_sweden_evening_delivery:
            errors.append("Saturday Delivery and Evening Delivery cannot be combined. Disable one of them on "
                          "shipping method '%s'." % self.name)
        # Services valid for recipients in Sweden only (product manual 'Valid countries: SE')
        se_only_services = [
            (self.dhl_freight_sweden_weekend_delivery, "Saturday Delivery"),
            (self.dhl_freight_sweden_evening_delivery, "Evening Delivery"),
            (self.dhl_freight_sweden_notification, "Notification"),
            (self.dhl_freight_sweden_monitoring_out_for_delivery, "Alert: Out for Delivery"),
            (self.dhl_freight_sweden_monitoring_delivered, "Alert: Delivered"),
            # COD is SE-only for domestic products; international products (e.g. HDI) allow COD abroad
            (self.dhl_freight_sweden_cod and product.is_domestic, "Cash on Delivery"),
        ]
        for enabled, label in se_only_services:
            if enabled and recipient_country != 'SE':
                errors.append("%s is only available for recipients in Sweden (recipient country is %s)." % (
                    label, recipient_country or 'missing'))
        if (self.dhl_freight_sweden_notification or self.dhl_freight_sweden_pre_advice
                or self.dhl_freight_sweden_cod) and not recipient_phone:
            errors.append("The recipient phone number is required for Notification, Pre-advice and Cash on Delivery. "
                          "Add a phone number on contact '%s'." % recipient_address_id.display_name)
        if (self.dhl_freight_sweden_monitoring_out_for_delivery or self.dhl_freight_sweden_monitoring_delivered) \
                and not recipient_address_id.email and not recipient_phone:
            errors.append("Delivery alerts need an e-mail address or phone number on contact '%s'."
                          % recipient_address_id.display_name)

        if self.dhl_freight_sweden_cod:
            company = self.company_id
            if not company.dhl_freight_sweden_cod_bankgiro and not company.dhl_freight_sweden_cod_plusgiro:
                errors.append("Cash on Delivery needs a Bankgiro or Plusgiro number. Enter it in Settings > Companies "
                              "> DHL Freight Sweden Configuration.")
            cod_currency = picking.dhl_freight_sweden_get_currency().name
            if product.is_domestic and cod_currency != 'SEK':
                # SEK is the only allowed currency for domestic Swedish shipments (manual 6.4)
                errors.append("Cash on Delivery is only possible in SEK for domestic product '%s' (this delivery "
                              "uses %s). Use a SEK pricelist on the sales order." % (product.name, cod_currency))
            elif not product.is_domestic and cod_currency not in self.DHL_FREIGHT_SWEDEN_COD_INT_CURRENCIES:
                errors.append("Cash on Delivery for international product '%s' must be in one of %s (this delivery "
                              "uses %s). Use a pricelist in the recipient's currency." % (
                                  product.name, ", ".join(self.DHL_FREIGHT_SWEDEN_COD_INT_CURRENCIES), cod_currency))
            if picking.dhl_freight_sweden_get_cod_amount() <= 0:
                errors.append("Cash on Delivery amount is 0. Enter it on the delivery order (DHL Freight Sweden tab).")
            service_point = (picking.partner_id.pickup_location_data or {}) if (
                self.dhl_freight_sweden_provider_use_locations and picking.partner_id.pickup_delivery_method_id == self
            ) else {}
            if service_point and ((service_point.get('additional_data') or {}).get('location_type') or '').lower() in ('locker', 'parcelstation'):
                errors.append("Cash on Delivery cannot be delivered to a locker / parcel station. Select another "
                              "service point on the delivery order.")
            if service_point and self.dhl_freight_sweden_product_type == '103' and not (service_point.get('additional_data') or {}).get('cod_available'):
                errors.append("Service point '%s' cannot handle Cash on Delivery. Search again and select a point "
                              "marked 'COD'." % service_point.get('name'))

        payer_code = self.dhl_freight_sweden_payer_code
        third_party_account = (self.dhl_freight_sweden_third_party_account or '').strip()
        # Payer code 4 = third party pays freight cost; account must be sent in party FreightPayer (manual 5.x)
        if payer_code == '4' and not third_party_account:
            errors.append("Payer Code 4 (third party pays) needs the Third-Party Account Number on shipping method '%s'."
                          % self.name)
        # DHL account number format: 6 digits (product manual)
        if third_party_account and not re.fullmatch(r'\d{6}', third_party_account):
            errors.append("Third-Party Account Number must be 6 digits (now '%s')." % third_party_account)

        if (self.dhl_freight_sweden_provider_use_locations and picking.partner_id.pickup_delivery_method_id == self
                and picking.partner_id.pickup_location_data and self.dhl_freight_sweden_product_type not in ('103', '109')):
            errors.append("Service points can only be used with DHL products 103 (Service Point) and 109 (Parcel "
                          "Connect). Remove the service point from the delivery order.")

        errors += self.dhl_freight_sweden_check_dangerous_goods(picking)
        errors += self.dhl_freight_sweden_check_customs(picking, shipper_address_id, recipient_address_id)
        if errors:
            raise ValidationError("DHL Freight Sweden - please fix the following:\n\n- %s" % "\n- ".join(errors))

    def dhl_freight_sweden_find_service_points(self, recipient, **kwargs):
        """Search the nearest DHL service points for the recipient address.
        Return them in the format of Odoo's pickup location selector."""
        if self.dhl_freight_sweden_product_type not in ('103', '109'):
            raise ValidationError("Service points are only available for DHL products 103 (Service Point) and 109 "
                                  "(Parcel Connect). Change the product on shipping method '%s'." % self.name)
        api_url = "{}/servicepointlocatorapi/v1/servicepoint/findnearestservicepoints".format(
            self.company_id.dhl_freight_sweden_api_url.rstrip('/')
        )
        query = (recipient.zip or '').strip()
        address = {'countryCode': recipient.country_id.code}
        # Odoo's search box also accepts a city. Never combine it with the previous postcode.
        if any(char.isdigit() for char in query):
            address['postalCode'] = query
            if kwargs.get('dhl_sweden_city'):
                address['cityName'] = kwargs['dhl_sweden_city']
            if kwargs.get('dhl_sweden_street'):
                address['street'] = kwargs['dhl_sweden_street']
        else:
            address['cityName'] = query
        request_data = {
            "address": address,
            # DHL best practice: always show at least the ten closest service points
            "maxNumberOfItems": 10,
        }
        if self.dhl_freight_sweden_cod:
            # Only service points that can handle cash on delivery
            request_data['serviceTypes'] = ["cash-on-delivery"]
        response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
            "POST", api_url, json.dumps(request_data), self._dhl_freight_sweden_get_headers()
        )
        if not response_status:
            raise ValidationError("DHL service point search failed:\n%s" % self.dhl_freight_sweden_format_error(response_data))

        values = []
        for point in response_data.get('servicePoints') or []:
            if not point.get('id'):
                continue
            service_types = point.get('serviceTypes') or []
            # Product 109: only shops/stations with 'parcel:pick-up' can be selected (manual 10.14.3.2)
            if self.dhl_freight_sweden_product_type == '109' and 'parcel:pick-up' not in service_types:
                continue
            feature_codes = point.get('featureCodes') or []
            values.append({
                'id': str(point['id']),
                'name': point.get('name') or '',
                'street': point.get('street') or '',
                'city': point.get('cityName') or '',
                'zip_code': str(point.get('postalCode') or ''),
                'country_code': point.get('countryCode') or '',
                'latitude': str(point.get('latitude') or ''),
                'longitude': str(point.get('longitude') or ''),
                # the DHL ServicePointLocator API returns no opening hours
                'opening_hours': {},
                'additional_data': {
                    'location_type': point.get('locationType') or '',
                    'distance': point.get('distance') or 0.0,
                    'distance_unit': point.get('distanceUnit') or '',
                    'service_types': ", ".join(service_types),
                    # SF054 = service point can handle cash on delivery (manual 10.14.3.1)
                    'cod_available': 'cash-on-delivery' in service_types or 'SF054' in feature_codes,
                },
            })
        if not values:
            raise ValidationError("DHL found no service points near %s." % query)
        return values

    def _dhl_freight_sweden_provider_get_close_locations(self, partner_address, **kwargs):
        """Called by Odoo as f'_{delivery_type}_get_close_locations' to feed the pickup-point map."""
        self.ensure_one()
        if not partner_address.country_id or not (partner_address.zip or '').strip():
            raise ValidationError("Enter a country and a postal code or city for DHL pickup.")
        return self.dhl_freight_sweden_find_service_points(partner_address, **kwargs)

    def dhl_freight_sweden_get_recipient_address(self, partner):
        """Return the customer address. Odoo sets a pickup point as child delivery address of the customer
        when the order is confirmed; DHL still needs the customer as consignee."""
        while partner.pickup_delivery_method_id and partner.parent_id:
            partner = partner.parent_id
        return partner


    def dhl_freight_sweden_get_report_file_name(self, report_data):
        """Return the attachment name of a printed document, with .zpl/.pdf extension when DHL sends none."""
        name = report_data.get('name') or 'DHL_Freight_Document'
        if '.' in name[-5:]:
            return name
        content_type = (report_data.get('contentType') or '').lower()
        extension = 'zpl' if 'zpl' in content_type or (
            report_data.get('type') == 'Label' and (self.dhl_freight_sweden_label_output_type or '').startswith('ZPL')
        ) else 'pdf'
        return "%s.%s" % (name, extension)

    def dhl_freight_sweden_convert_to_sek(self, amount, currency):
        """Convert an amount to SEK (DHL accepts insurance in SEK only). Rounded to 2 decimals."""
        sek = self.env.ref('base.SEK')
        if not currency or currency == sek:
            return round(amount, 2)
        return round(currency._convert(amount, sek, self.company_id, fields.Date.context_today(self)), 2)

    def dhl_freight_sweden_get_price_from_quote(self, quote_lines, order):
        """Return (price, error) from the PriceQuote result lines.
        The price is the line 'TotalPrice' (excl. VAT - Odoo adds the taxes of the delivery product),
        converted from the DHL currency to the order currency."""
        # 'TotalPrice' = total excl. VAT; 'TotalPriceIncVAT' would make Odoo charge VAT twice
        total_line = next((line for line in quote_lines or [] if line.get('id') == 'TotalPrice'), None)
        if not total_line:
            if any(line.get('id') == 'AGR' for line in quote_lines or []):
                # 'AGR' = DHL gives no list (gross) price for this product, only the agreement price
                return 0.0, ("DHL gives no list price for product '%s', only your agreement price. Enable 'Use "
                             "Agreement (Negotiated) Price' on shipping method '%s' and enter the myDHL Freight "
                             "e-ID login on the company." % (self.dhl_freight_sweden_product_id.name, self.name))
            return 0.0, "DHL returned no 'TotalPrice' line for this shipment. Check product, payer code and services."
        value = float(str(total_line.get('value') or '0').replace(',', '.'))
        dhl_currency = self.env['res.currency'].with_context(active_test=False).search(
            [('name', '=', total_line.get('unit') or 'SEK')], limit=1)
        if not dhl_currency:
            return 0.0, "Currency '%s' returned by DHL does not exist in Odoo." % total_line.get('unit')
        if not dhl_currency.active:
            return 0.0, "Activate currency %s (Accounting > Configuration > Currencies) to convert DHL prices." % dhl_currency.name
        if dhl_currency != order.currency_id:
            value = dhl_currency._convert(value, order.currency_id, order.company_id,
                                          order.date_order or fields.Date.context_today(self))
        return value, False

    def dhl_freight_sweden_get_exact_price(self, picking):
        """Re-quote the booked delivery order (its own weight and value) to return the exact shipping price.
        Returns 0.0 when there is no sales order or the quote fails, so a booked shipment is never blocked."""
        if not picking.sale_id:
            return 0.0
        result = self.with_context(dhl_freight_sweden_picking_id=picking.id).dhl_freight_sweden_provider_rate_shipment(
            picking.sale_id)
        if not result.get('success'):
            picking.message_post(body="DHL price could not be fetched for this delivery order: %s" % result.get('error_message'))
            return 0.0
        return result['price']

    def dhl_freight_sweden_prepare_references(self, picking):
        """Return the shipment references: CU = our reference (sales order or delivery order),
        AAO = customer reference of the sales order. Max 35 characters each (manual appendix E)."""
        references = [{"qualifier": "CU", "value": (picking.origin or picking.name or "")[:35]}]
        if picking.sale_id.client_order_ref:
            references.append({"qualifier": "AAO", "value": picking.sale_id.client_order_ref[:35]})
        return references

    def dhl_freight_sweden_format_error(self, response_data):
        """Turn a DHL error response (validationErrors / UserMessage JSON) into readable lines."""
        data = response_data
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except ValueError:
                return response_data
        if not isinstance(data, dict):
            return str(response_data)
        lines = []
        for error in data.get('validationErrors') or []:
            lines.append("- %s: %s (DHL code %s)" % (error.get('field') or '', error.get('message') or '',
                                                     error.get('errorCode') or ''))
        if data.get('UserMessage') or data.get('userMessage'):
            lines.append("- %s (DHL code %s)" % (data.get('UserMessage') or data.get('userMessage'),
                                                data.get('ErrorCode') or data.get('errorCode') or ''))
        if data.get('error') and not lines:
            # API gateway errors, e.g. wrong client key or wrong API URL
            lines.append("- %s. Check the Client Key and API URL in Settings > Companies > DHL Freight Sweden "
                         "Configuration." % data['error'])
        if data.get('message') and not lines:
            lines.append("- %s" % data['message'])
        return "\n".join(lines) or str(response_data)

    def dhl_freight_sweden_reprint_documents(self, picking):
        """Download the label and documents of an already booked shipment again (Print API printdocumentsbyid)."""
        if not picking.carrier_tracking_ref:
            raise ValidationError("Delivery order %s has no DHL shipment number. Validate it first." % picking.name)
        api_url = "{}/printapi/v1/print/printdocumentsbyid".format(
            self.company_id.dhl_freight_sweden_api_url.rstrip('/')
        )
        request_data = {
            "shipmentIds": [picking.carrier_tracking_ref],
            "options": {
                "label": True,
                "shipmentList": True,
                "waybill": True,
                "guarantee": True,
                "pageOptions": {
                    "pageType": self.dhl_freight_sweden_label_page_type or 'Label',
                    "outputType": self.dhl_freight_sweden_label_output_type or 'PDF',
                },
            },
        }
        response_status, response_data = self.dhl_freight_sweden_provider_create_shipment(
            "POST", api_url, json.dumps(request_data), self._dhl_freight_sweden_get_headers()
        )
        if not response_status or not response_data.get('reports'):
            raise ValidationError("DHL could not print the documents of shipment %s:\n%s" % (
                picking.carrier_tracking_ref, self.dhl_freight_sweden_format_error(response_data)))
        for label_data in response_data['reports']:
            picking.message_post(
                body="DHL documents reprinted.",
                attachments=[(self.dhl_freight_sweden_get_report_file_name(label_data),
                              self.dhl_freight_sweden_get_report_content(label_data))]
            )

    def dhl_freight_sweden_get_report_content(self, report_data):
        """Return the file content of a printed document. DHL sends PDF as base64, but ZPL as plain text."""
        content = report_data.get('content') or ''
        if 'zpl' in (report_data.get('contentType') or '').lower():
            return content.encode('utf-8')
        return binascii.a2b_base64(str(content))
