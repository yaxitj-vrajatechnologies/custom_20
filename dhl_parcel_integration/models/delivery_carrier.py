import json
import re
import uuid
import logging
from odoo import api, models, fields, _
from markupsafe import Markup
from odoo.exceptions import ValidationError
from requests import request

_logger = logging.getLogger(__name__)


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    delivery_type = fields.Selection(selection_add=[('dhl_parcel', 'DHL Parcel')],
                                     ondelete={'dhl_parcel': 'set default'})

    dhlp_product_packaging_id = fields.Many2one('stock.package.type', string="Default Package Type",
                                                help="Selected packaging type, used in the request parameter")
    dhlp_service_type = fields.Selection([
        ('EXP', 'EXP (Expresser)'),
        ('DOOR', 'DOOR (Delivery to the address of the recipient)'),
        ('PS', 'PS (Delivery to the specified DHL Parcelshop or DHL Parcelstation)'),
        ('BOUW', 'BOUW (Delivery to construction site)'),
        ('REFERENCE', 'REFERENCE (Reference on label)'),
        ('REFERENCE2', 'REFERENCE2 (Extra reference label)'),
        ('HANDT', 'HANDT (Signature on delivery)'),
        ('HANDTPS', 'HANDTPS (Signature on delivery at parcel shop)'),
        ('EVE', 'EVE (Evening delivery)'),
        ('INS', 'INS (All risk insurance)'),
        ('H', 'H (Hold for collection)'),
        ('NBB', 'NBB (No neighbour delivery)'),
        ('ADD_RETURN_LABEL', 'ADD_RETURN_LABEL (Print extra label for return shipment (for MDP Business app only))'),
        ('PERS_NOTE', 'PERS_NOTE (Email to the receiver(for MDP Business app only))'),
        ('S', 'S (Saturday delivery)'),
        ('BP', 'BP (Mailbox delivery)'),
        ('AGE_CHECK', 'AGE_CHECK (Age check of recipient by courier)'),
        ('MULTIPLE_DELIVERY_ATTEMPTS', 'MULTIPLE_DELIVERY_ATTEMPTS (Extra delivery attempts)'),
        ('LQ', 'LQ (Limited Quantities dangerous goods)')], string="Shipment Options",
        help="Shipment option sent to DHL Parcel. Only options offered for your account, product (Package Key) "
             "and route can be used; check them with DHL capabilities. Options that need a value: INS (insured "
             "amount = DHL Declared Value of the delivery order converted to EUR, max 100000), REFERENCE (Option "
             "Value or the source document, max 35 characters), REFERENCE2 (max 70 characters) and PERS_NOTE "
             "(Option Value). PS and HANDTPS need a ParcelShop on the delivery order; AGE_CHECK is sent with NBB; "
             "LQ is for limited-quantity dangerous goods (EPL-INT). DFY-B2C options such as PS, HANDT, EVE, "
             "AGE_CHECK need a consumer "
             "receiver (contact that is not a company).", default="DOOR")

    dhlp_package_type = fields.Selection([
        ('ENVELOPE', 'ENVELOPE'),
        ('XSMALL', 'XSMALL'),
        ('SMALL', 'SMALL'),
        ('SMALL_MEDIUM', 'SMALL_MEDIUM'),
        ('MEDIUM', 'MEDIUM'),
        ("PALLET", "PALLET")], string="Package Type",
        help="DHL Parcel parcel type sent for every piece. The weight limit depends on the product (Package Key), "
             "e.g. DFY-B2C: XSMALL up to 2 kg, SMALL up to 10 kg, SMALL_MEDIUM 10-20 kg, MEDIUM 20-31 kg. "
             "Warning: DHL does not reject a heavier piece at label creation, but may charge a surcharge.",
        default="SMALL")
    dhlp_product_id =fields.Many2one('dhl.parcel.product.key', string="Package Key Info", help="Default Package")
    dhl_parcel_option_input = fields.Char(string="Option Value",
                                          help="Value sent with the Shipment Option (options[].input). Required for "
                                               "REFERENCE2 (text on label, max 70 characters) and PERS_NOTE (personal "
                                               "note e-mailed to the receiver). For REFERENCE (max 35 characters) it "
                                               "is optional: when empty, the source document (e.g. sale order "
                                               "number) is sent. Not used for other options.")

    # Label format
    dhl_parcel_label_format = fields.Selection([('pdf', 'PDF'), ('zpl', 'ZPL')], string="Label Format",
                                               default='pdf', required=True,
                                               help="File format of the shipping label downloaded from DHL Parcel "
                                                    "(GET /labels/{id}). PDF: for normal/A4 printers. "
                                                    "ZPL: raw label for Zebra thermal printers. "
                                                    "The label is attached to the delivery order chatter.")

    # Customs (international shipments outside the EU)
    dhl_parcel_export_reason = fields.Selection([
        ('SaleOfGoods', 'Sale of Goods'),
        ('Gift', 'Gift'),
        ('CommercialSample', 'Commercial Sample'),
        ('ReturnedGoods', 'Returned Goods'),
        ('Documents', 'Documents'),
        ('Other', 'Other')], string="Export Reason", default='SaleOfGoods',
        help="Required by DHL Parcel for every shipment that needs customs (receiver outside the EU). "
             "Sent as customsDeclaration.exportReason.")
    dhl_parcel_export_type = fields.Selection([
        ('Permanent', 'Permanent'),
        ('Temporary', 'Temporary'),
        ('Repair', 'Repair'),
        ('Return', 'Return')], string="Export Type", default='Permanent',
        help="Sent as customsDeclaration.exportType for shipments that need customs.")
    dhl_parcel_incoterm = fields.Selection([
        ('DAP', 'DAP'), ('DDP', 'DDP'), ('DDX', 'DDX (DDP VAT excluded)'),
        ('EXW', 'EXW'), ('FCA', 'FCA'), ('FAS', 'FAS'), ('FOB', 'FOB'), ('CFR', 'CFR'), ('CIF', 'CIF'),
        ('CIP', 'CIP'), ('CPT', 'CPT'), ('DAT', 'DAT')], string="Incoterm", default='DAP',
        help="Sent as customsDeclaration.incoTerms with incoTermsCity: the shipper's city for EXW, FCA, FAS and "
             "FOB, otherwise the receiver's city. DDU is not accepted by DHL (use DAP). Warning from DHL: EXW is "
             "not applicable for UK exports.")
    dhl_parcel_get_customs_invoice = fields.Boolean(string="Download Commercial Invoice", default=True,
                                                    help="If enabled, after a customs shipment is created the "
                                                         "commercial invoice document is downloaded from DHL "
                                                         "(GET /shipments/{id}/customs/invoice) and attached to "
                                                         "the delivery order chatter.")

    # Pickup points (the field name is read by Odoo: f'{delivery_type}_use_locations')
    dhl_parcel_use_locations = fields.Boolean(
        string="Use Pickup Point locations",
        help="Let customers choose a DHL ParcelShop on a map at website checkout, and let you choose it on the "
             "sales order, in the Add Shipping wizard and on the delivery order (field 'Pickup Point').\n"
             "The Shipment Option of the shipping method must then be 'PS' or 'HANDTPS'.")

    @api.constrains('delivery_type', 'dhl_parcel_use_locations', 'dhlp_service_type')
    def _check_dhl_parcel_use_locations(self):
        for carrier in self:
            if carrier.delivery_type == 'dhl_parcel' and carrier.dhl_parcel_use_locations \
                    and carrier.dhlp_service_type not in ('PS', 'HANDTPS'):
                raise ValidationError(_("Shipping method '%s': 'Use Pickup Point locations' needs the Shipment "
                                        "Option 'PS' or 'HANDTPS' (ParcelShop delivery).") % carrier.name)

    def get_dhlparcel_url(self):
        # PRODUCTION SERVER
        # return "https://api-gw.dhlparcel.nl"
        # TEST SERVER
        # return "https://api-gw-accept.dhlparcel.nl"
        if self.company_id.dhl_url:
            api_key_url = self.company_id.dhl_url
        else:
            api_key_url = "https://api-gw.dhlparcel.nl"
        return api_key_url

    def dhl_parcel_rate_shipment(self, order):
        shipper_address = order.warehouse_id.partner_id
        receiver_address = order.partner_shipping_id
        if receiver_address.pickup_delivery_method_id:
            # the delivery address is the selected pickup point: rate with the customer address, as on the label
            receiver_address = receiver_address.parent_id
        if not shipper_address.country_id or not shipper_address.zip:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel rate: set Country and ZIP on the address of warehouse '%s' "
                                       "(Inventory > Configuration > Warehouses).") % order.warehouse_id.name}
        if not receiver_address.country_id or not receiver_address.zip:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel rate: set Country and ZIP on the delivery address '%s'.")
                                     % receiver_address.display_name}
        # same isBusiness value as sent in dhl_parcel_send_shipping, so the rate matches the label
        params = {
            'fromCountry': shipper_address.country_id.code,
            'toCountry': receiver_address.country_id.code,
            'toBusiness': 'true' if self.dhl_parcel_is_business(receiver_address) else 'false',
            'parcelType': self.dhlp_package_type,
            'option': self.dhlp_service_type,
            'fromPostalCode': shipper_address.zip,
            'toPostalCode': receiver_address.zip,
            'accountNumber': self.company_id.dhl_account_number or False,
        }
        params = {key: value for key, value in params.items() if value}
        api_url = self.get_dhlparcel_url() + "/capabilities/business"
        try:
            rate_header = {"Accept": "application/json",
                           "Authorization": "Bearer " + self.company_id.dhl_parcel_get_access_token()}
            response_body = request(method='GET', url=api_url, params=params, headers=rate_header)
        except Exception as e:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel rate: could not connect to DHL (%s).") % e}
        if response_body.status_code != 200:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel rate request failed (HTTP %s): %s")
                                     % (response_body.status_code, response_body.text)}
        capabilities = response_body.json() or []
        _logger.info("DHL Parcel Rate Response Data : %s" % capabilities)
        if self.dhlp_product_id:
            capabilities = [cap for cap in capabilities
                            if (cap.get('product') or {}).get('key') == self.dhlp_product_id.dhl_parcel_key]
        capabilities = sorted(capabilities, key=lambda cap: cap.get('rank') or 0)
        if not capabilities:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel offers no product from %s to %s for Package Type '%s', "
                                       "Shipment Option '%s' and Package Key '%s'. Change these on the "
                                       "shipping method '%s' (DHL Configuration tab).")
                                     % (params['fromCountry'], params['toCountry'], self.dhlp_package_type,
                                        self.dhlp_service_type, self.dhlp_product_id.dhl_parcel_key or '-',
                                        self.name)}
        capability = capabilities[0]
        parcel_price = (capability.get('parcelType') or {}).get('price')
        if not parcel_price:
            # DHL returns prices only when they are enabled for the account (never in the sandbox):
            # do not block the order, use 0.0 (or the fixed margin of the shipping method) and warn.
            return {'success': True, 'price': 0.0, 'error_message': False,
                    'warning_message': _("DHL Parcel returned no price for this route and account, so the "
                                         "shipping cost is 0.0. Ask DHL to enable prices for your account, or "
                                         "add a fixed margin on shipping method '%s'.") % self.name}
        amount = parcel_price.get('withoutTax') or 0.0
        for option in capability.get('options') or []:
            if option.get('key') == self.dhlp_service_type and option.get('price'):
                amount += option['price'].get('withoutTax') or 0.0
        # the API documents price.currency as an object without structure: a plain code is used, otherwise EUR
        currency_code = parcel_price.get('currency') if isinstance(parcel_price.get('currency'), str) else 'EUR'
        price_currency = self.env['res.currency'].with_context(active_test=False).search(
            [('name', '=', currency_code)], limit=1)
        if not price_currency:
            return {'success': False, 'price': 0.0, 'warning_message': False,
                    'error_message': _("DHL Parcel rate is in currency %s, which does not exist in Odoo. "
                                       "Activate it in Accounting > Configuration > Currencies.") % currency_code}
        price = price_currency._convert(amount, order.currency_id, order.company_id,
                                        order.date_order or fields.Date.today())
        return {'success': True, 'price': price, 'error_message': False, 'warning_message': False}

    def dhl_parcel_send_shipping(self, pickings):
        '''
        This method is used to generate parcel label and shipment.
        :param pickings:
        '''
        response = []
        if not self.company_id:
            raise ValidationError(_("Set the Company on shipping method '%s': the DHL Parcel credentials, API URL "
                                    "and account number are read from that company.") % self.name)
        bearer_token = self.company_id.dhl_parcel_get_access_token()
        shipment_url = self.get_dhlparcel_url() + "/shipments"
        shipment_header = {"Accept": "application/json", "Content-Type": "application/json",
                           "Authorization": "Bearer " + str(bearer_token)}
        for picking in pickings:
            pieces = []
            tracking_pin = []
            destination_address = self.dhl_parcel_get_receiver(picking)
            sender_address = picking.picking_type_id and picking.picking_type_id.warehouse_id and picking.picking_type_id.warehouse_id.partner_id

            # check sender Address
            if not sender_address.zip or not sender_address.city or not sender_address.country_id:
                raise ValidationError("Please Define Proper Sender Address!")

            # check Receiver Address
            if not destination_address.zip or not destination_address.city or not destination_address.country_id:
                raise ValidationError("Please Define Proper Receiver Address!")
            self.dhl_parcel_check_before_shipping(picking)
            package_ids = picking.move_line_ids.mapped('result_package_id')
            for package_id in package_ids:
                pieces.append({
                    "parcelType": self.dhlp_package_type,
                    "quantity": 1, # package
                    "weight": package_id.shipping_weight or package_id.weight
                })
            if picking.weight_bulk:
                pieces.append({
                    "parcelType": self.dhlp_package_type,
                    "quantity": 1, # package
                    "weight": picking.weight_bulk
                })
            if not pieces or any(piece['weight'] <= 0 for piece in pieces):
                raise ValidationError(_("Delivery order %s has no weight to send to DHL Parcel. Set the Weight on "
                                        "the products (product form > Inventory tab) or the Shipping Weight on "
                                        "the packages.") % picking.name)
            shipment_data = {
                "shipmentId": str(uuid.uuid4()),
                "orderReference": picking.name,
                "receiver": {
                    "name": {
                        "firstName": destination_address.name,
                    },
                    "address": {
                        "countryCode": destination_address.country_id.code,
                        "postalCode": destination_address.zip or "",
                        "city": destination_address.city or "",
                        "street": self.dhl_parcel_get_street(destination_address),
                        "isBusiness": self.dhl_parcel_is_business(destination_address),
                    },
                    "email": destination_address.email or "",
                    "phoneNumber": destination_address.phone or ""
                },
                "shipper": {
                    "name": {
                        "firstName": sender_address.name,
                    },
                    "address": {
                        "countryCode": sender_address.country_id.code,
                        "postalCode": sender_address.zip or "",
                        "city": sender_address.city or "",
                        "street": self.dhl_parcel_get_street(sender_address),
                        "isBusiness": True,
                    },
                    "email": sender_address.email or "",
                    "phoneNumber": sender_address.phone or "",
                },
                "accountId": self.company_id.dhl_account_number,
                "options": [
                    {
                        "key": self.dhlp_service_type,
                    }
                ],
                "product": self.dhlp_product_id.dhl_parcel_key,
                "returnLabel": False,
                "pieces": pieces
            }
            shipment_data = self.dhl_parcel_prepare_extra_shipment_data(picking, shipment_data)
            _logger.info("Created Shipment Request Data  : %s" % (shipment_data))
            try:
                response_body = request(method='POST', url=shipment_url, data=json.dumps(shipment_data),
                                        headers=shipment_header)
                if response_body.status_code in [201]:
                    shipment_result = response_body.json()
                    picking.dhl_parcel_shipment_id = shipment_result.get('shipmentId') or ""
                    _logger.info("Received Shipment Response Data  : %s" % (shipment_result))
                    if shipment_result.get('message', False):
                        raise ValidationError(_(shipment_result['message']))
                else:
                    _logger.info(response_body.text)
                    raise ValidationError(self.dhl_parcel_get_error_message(picking, response_body))
            except Exception as e:
                raise ValidationError(e)
            # Create Label request data
            if shipment_result.get('pieces', False):
                pieces = shipment_result['pieces']
                for piece in pieces:
                    labelId = piece.get('labelId', False)
                    if labelId:
                        label_data = self.dhl_parcel_get_label(labelId, bearer_token)
                        tracker_code = piece.get('trackerCode', '')
                        message = Markup(_("Shipment created!<br/> <b>Shipment Tracking Number : </b>%s")) % (
                            tracker_code)
                        picking.message_post(body=message, attachments=[
                            ('DHL Parcel Label-%s.%s' % (labelId, self.dhl_parcel_label_format.upper()),
                             label_data)])
                        tracking_pin.append(tracker_code)
                self.dhl_parcel_get_return_labels(picking, shipment_result, bearer_token)
                self.dhl_parcel_get_customs_document(picking, shipment_result, bearer_token)

            extra_price = 0.0
            shipping_data = {
                'exact_price': extra_price or 0.0,
                'tracking_number': ",".join(tracking_pin)}
            response += [shipping_data]
        return response

    def dhl_parcel_get_tracking_link(self, picking):
        tracking_link = self.company_id.dhl_tracking_link if self.company_id and self.company_id.dhl_tracking_link else "https://my.dhlecommerce.nl/home/shipments/incoming"
        tracking_code = (picking.carrier_tracking_ref or '').split(',')[0].strip()
        postal_code = (self.dhl_parcel_get_receiver(picking).zip or '').replace(' ', '')
        if '{tracking}' in tracking_link or '{zip}' in tracking_link:
            return tracking_link.replace('{tracking}', tracking_code).replace('{zip}', postal_code)
        if tracking_link.rstrip('/').endswith('/shipments/incoming'):
            return tracking_link
        return '%s/%s' % (tracking_link.rstrip('/'), tracking_code)

    def dhl_parcel_cancel_shipment(self, picking):
        raise ValidationError(_("DHL Parcel does not provide Shipment Cancel API!"))

    # ------------------------------------------------------------------
    # Extra shipment data: ParcelShop + International / customs
    # ------------------------------------------------------------------
    def dhl_parcel_is_customs_shipment(self, picking):
        sender_country = picking.picking_type_id.warehouse_id.partner_id.country_id
        receiver_country = self.dhl_parcel_get_receiver(picking).country_id
        if sender_country == receiver_country:
            return False
        eu_countries = self.env.ref('base.europe').country_ids
        return not (sender_country in eu_countries and receiver_country in eu_countries)

    def dhl_parcel_prepare_extra_shipment_data(self, picking, shipment_data):
        if self.dhlp_service_type in ('PS', 'HANDTPS'):
            parcelshop_id = (picking.partner_id.pickup_location_data or {}).get('id')
            if not parcelshop_id:
                raise ValidationError(_("Delivery order %s: the shipping method uses Shipment Option '%s' "
                                        "(ParcelShop delivery), but no ParcelShop is selected. Enable 'Use Pickup "
                                        "Point locations' on the shipping method and select the 'Pickup Point' on "
                                        "the delivery order.")
                                      % (picking.name, self.dhlp_service_type))
            shipment_data['options'] = [{"key": "PS", "input": parcelshop_id}]
            if self.dhlp_service_type == 'HANDTPS':
                shipment_data['options'].append({"key": "HANDTPS"})
        elif self.dhlp_service_type == 'INS':
            shipment_data['options'] = [{"key": "INS", "input": "%.2f" % self.dhl_parcel_get_insured_amount(picking)}]
        elif self.dhlp_service_type == 'REFERENCE':
            shipment_data['options'] = [{"key": "REFERENCE",
                                         "input": (self.dhl_parcel_option_input or picking.origin or picking.name)[
                                             :35]}]
        elif self.dhlp_service_type in ('REFERENCE2', 'PERS_NOTE'):
            shipment_data['options'] = [{"key": self.dhlp_service_type, "input": self.dhl_parcel_option_input}]
        elif self.dhlp_service_type == 'AGE_CHECK':
            shipment_data['options'] = [{"key": "AGE_CHECK"}, {"key": "NBB"}]

        if self.dhl_parcel_is_customs_shipment(picking):
            shipper_references = self.dhl_parcel_prepare_tax_references(
                picking.company_id.vat, picking.company_id.dhl_parcel_eori)
            receiver_references = self.dhl_parcel_prepare_tax_references(
                picking.partner_id.commercial_partner_id.vat, False)
            if shipper_references:
                shipment_data['shipper']['taxReferences'] = shipper_references
            if receiver_references:
                shipment_data['receiver']['taxReferences'] = receiver_references
            shipment_data['customsDeclaration'] = self.dhl_parcel_prepare_customs_declaration(picking)

        # keep the field order of the POST /shipments schema
        schema_order = ['shipmentId', 'orderReference', 'receiver', 'shipper', 'accountId', 'options',
                        'onBehalfOf', 'product', 'customsDeclaration', 'entrySummaryDeclaration',
                        'returnLabel', 'pieces']
        ordered_data = {key: shipment_data[key] for key in schema_order if key in shipment_data}
        ordered_data.update({key: value for key, value in shipment_data.items() if key not in ordered_data})
        return ordered_data

    def dhl_parcel_prepare_tax_references(self, vat_number, eori_number):
        tax_references = []
        if vat_number:
            tax_references.append({"type": "VAT", "value": vat_number.replace(' ', '')})
        if eori_number:
            tax_references.append({"type": "EORI", "value": eori_number.replace(' ', '')})
        return tax_references

    def dhl_parcel_get_invoice_number(self, picking):
        invoices = picking.sale_id.invoice_ids.filtered(
            lambda invoice: invoice.state == 'posted' and invoice.move_type == 'out_invoice')
        return invoices[:1].name or picking.name

    def dhl_parcel_prepare_customs_declaration(self, picking):
        company = picking.company_id
        currency = picking.sale_id.currency_id or company.currency_id
        if currency.name not in ('EUR', 'CHF', 'NOK', 'GBP', 'USD'):
            raise ValidationError(_("Delivery order %s: DHL Parcel customs only accepts the currencies EUR, CHF, "
                                    "NOK, GBP and USD, but the order currency is %s.") % (picking.name, currency.name))
        if not company.dhl_parcel_eori:
            raise ValidationError(_("Delivery order %s goes to %s and needs customs. Set the EORI Number in "
                                    "Settings > Companies > %s > DHL Configuration.")
                                  % (picking.name, self.dhl_parcel_get_receiver(picking).country_id.name,
                                     company.name))

        # customs lines from the quantities of THIS delivery order only (backorders are declared separately)
        goods_lines = {}
        for move in picking.move_ids.filtered(lambda move: move.quantity > 0):
            product = move.product_id
            if not product.hs_code:
                raise ValidationError(_("Delivery order %s needs customs: set the HS Code on product '%s' "
                                        "(product form > Inventory tab).") % (picking.name, product.display_name))
            hs_code = re.sub(r'\D', '', product.hs_code)
            if len(hs_code) not in (8, 10):
                raise ValidationError(_("HS Code '%s' of product '%s' is not valid for DHL Parcel customs: it must "
                                        "have 8 or 10 digits (product form > Inventory tab).")
                                      % (product.hs_code, product.display_name))
            if not product.country_of_origin:
                raise ValidationError(_("Delivery order %s needs customs: set the Origin of Goods on product '%s' "
                                        "(product form > Inventory tab).") % (picking.name, product.display_name))
            if not product.weight:
                raise ValidationError(_("Delivery order %s needs customs: set the Weight on product '%s' "
                                        "(product form > Inventory tab).") % (picking.name, product.display_name))
            product_qty = move.product_uom._compute_quantity(move.quantity, product.uom_id)
            sale_line = move.sale_line_id
            if sale_line and sale_line.product_uom_qty:
                line_value = sale_line.price_subtotal / sale_line.product_uom_qty * move.quantity
            else:
                line_value = company.currency_id._convert(product.lst_price * product_qty, currency, company,
                                                          fields.Date.today())
            line = goods_lines.setdefault(product.id, {"code": hs_code,
                                                       "description": product.name,
                                                       "origin": product.country_of_origin.code,
                                                       "quantity": 0.0,
                                                       "value": 0.0,
                                                       "weight": 0.0})
            line['quantity'] += product_qty
            line['value'] += line_value
            line['weight'] += product.weight * product_qty
        if not goods_lines:
            raise ValidationError(_("Delivery order %s needs customs, but it has no done quantities to declare.")
                                  % picking.name)
        customs_goods = list(goods_lines.values())

        # declared value: kept per delivery order; filled once, a manual value is never overwritten
        calculated_value = currency.round(sum(line['value'] for line in customs_goods))
        if not picking.dhl_parcel_declared_value:
            picking.dhl_parcel_declared_value = calculated_value
        declared_value = picking.dhl_parcel_declared_value
        if calculated_value and declared_value != calculated_value:
            for line in customs_goods:
                line['value'] = line['value'] * declared_value / calculated_value
        for line in customs_goods:
            line['value'] = currency.round(line['value'])
            line['weight'] = round(line['weight'], 3)
            line['quantity'] = int(line['quantity']) if float(line['quantity']).is_integer() else line['quantity']
        customs_goods[-1]['value'] = currency.round(
            declared_value - sum(line['value'] for line in customs_goods[:-1]))
        for line in customs_goods:
            if line['quantity'] > 1000 or line['value'] > 1000 or line['weight'] > 1000:
                raise ValidationError(_("Delivery order %s: DHL Parcel accepts at most 1000 for quantity, value and "
                                        "weight per customs line, but HS code %s has quantity %s, value %s, weight "
                                        "%s kg. Split the delivery into several delivery orders.")
                                      % (picking.name, line['code'], line['quantity'], line['value'], line['weight']))

            # DHL rule: the sender VAT number is mandatory for GB and when the invoice total is above 1000
        if not company.vat and (self.dhl_parcel_get_receiver(picking).country_id.code == 'GB'
                                or declared_value > 1000):
            raise ValidationError(_("Delivery order %s: DHL Parcel needs your company VAT number for shipments to "
                                    "Great Britain and for customs values above 1000 (this one: %s %s). Set the "
                                    "Tax ID in Settings > Companies > %s.")
                                  % (picking.name, declared_value, currency.name, company.name))

        if not picking.dhl_parcel_invoice_number:
            picking.dhl_parcel_invoice_number = self.dhl_parcel_get_invoice_number(picking)

        customs_declaration = {
            "currency": currency.name,
            "invoiceNumber": picking.dhl_parcel_invoice_number,
            "exportType": self.dhl_parcel_export_type or 'Permanent',
            "exportReason": self.dhl_parcel_export_reason or 'SaleOfGoods',
            "customsGoods": customs_goods,
            "incoTerms": self.dhl_parcel_incoterm or 'DAP',
            "incoTermsCity": self.dhl_parcel_get_incoterm_city(picking),
        }
        if self.dhl_parcel_get_receiver(picking).country_id.code == 'GB' and company.dhl_parcel_gb_vat:
            customs_declaration["senderInboundVatNumber"] = company.dhl_parcel_gb_vat.replace(' ', '')
        return customs_declaration

    # ------------------------------------------------------------------
    # Documents: label (PDF / ZPL) and commercial invoice
    # ------------------------------------------------------------------
    def dhl_parcel_get_label(self, label_id, bearer_token):
        accept_type = 'application/zpl' if self.dhl_parcel_label_format == 'zpl' else 'application/pdf'
        label_url = self.get_dhlparcel_url() + '/labels/' + label_id
        label_header = {"Accept": accept_type, "Authorization": "Bearer " + str(bearer_token)}
        try:
            response_body = request(method='GET', url=label_url, headers=label_header)
        except Exception as e:
            raise ValidationError(_("Could not connect to DHL Parcel to download label %s: %s") % (label_id, e))
        if response_body.status_code != 200 or not response_body.content:
            raise ValidationError(_("DHL Parcel label %s could not be downloaded as %s (HTTP %s): %s")
                                  % (label_id, self.dhl_parcel_label_format.upper(), response_body.status_code,
                                     response_body.text))
        return response_body.content

    def dhl_parcel_get_customs_document(self, picking, shipment_result, bearer_token):
        if not self.dhl_parcel_get_customs_invoice or not self.dhl_parcel_is_customs_shipment(picking):
            return
        document_url = self.get_dhlparcel_url() + '/shipments/%s/customs/invoice' % shipment_result.get('shipmentId')
        document_header = {"Accept": "application/pdf", "Authorization": "Bearer " + str(bearer_token)}
        # the shipment already exists at DHL (no cancel API): never raise here, only log in the chatter
        try:
            response_body = request(method='GET', url=document_url, headers=document_header)
        except Exception as e:
            picking.message_post(body=_("DHL Parcel commercial invoice could not be downloaded: %s. The shipment "
                                        "and label were created; download the invoice from the DHL portal.") % e)
            return
        if response_body.status_code == 200 and response_body.content:
            picking.message_post(body=_("DHL Parcel commercial invoice downloaded."), attachments=[
                ('DHL Parcel Commercial Invoice-%s.pdf' % picking.name, response_body.content)])
        else:
            picking.message_post(body=_("DHL Parcel commercial invoice could not be downloaded (HTTP %s): %s. The "
                                        "shipment and label were created; download the invoice from the DHL "
                                        "portal.") % (response_body.status_code, response_body.text))

    # ------------------------------------------------------------------
    # Checks and helpers used by dhl_parcel_send_shipping
    # ------------------------------------------------------------------
    def dhl_parcel_is_business(self, partner):
        """DHL consumer products (e.g. DFY-B2C, ParcelShop, evening, signature) need isBusiness = false."""
        return bool(partner.commercial_partner_id.is_company)

    def dhl_parcel_get_street(self, partner):
        """Street + street2, so a house number kept in street2 also reaches the label."""
        return " ".join(part.strip() for part in (partner.street, partner.street2) if part and part.strip())

    def dhl_parcel_check_before_shipping(self, picking):
        if picking.carrier_tracking_ref:
            raise ValidationError(_("Delivery order %s already has a DHL Parcel shipment (%s). DHL Parcel has no "
                                    "cancel API, so a new shipment would be charged as well. To really create "
                                    "another shipment, clear the Tracking Reference first.")
                                  % (picking.name, picking.carrier_tracking_ref))
        if not self.dhlp_product_id:
            raise ValidationError(_("Set the Package Key Info on shipping method '%s' (DHL Configuration tab). "
                                    "Import the keys with 'Get Product Key' in Settings > Companies > DHL "
                                    "Configuration.") % self.name)
        sender_address = picking.picking_type_id.warehouse_id.partner_id
        receiver_address = self.dhl_parcel_get_receiver(picking)
        for partner, role in ((sender_address, _("sender (warehouse)")), (receiver_address, _("receiver"))):
            if partner.country_id.code in ('NL', 'BE', 'DE', 'LU', 'AT') \
                    and not re.search(r'\d', self.dhl_parcel_get_street(partner)):
                raise ValidationError(_("The %s address '%s' has no house number. DHL Parcel needs it for %s: "
                                        "add it to Street or Street 2.")
                                      % (role, partner.display_name, partner.country_id.name))
        if self.dhlp_service_type in ('REFERENCE2', 'PERS_NOTE') and not self.dhl_parcel_option_input:
            raise ValidationError(_("Shipment Option '%s' needs a text: fill 'Option Value' on shipping method "
                                    "'%s' (DHL Configuration tab).") % (self.dhlp_service_type, self.name))
        max_length = {'REFERENCE': 35, 'REFERENCE2': 70}.get(self.dhlp_service_type)
        if max_length and len(self.dhl_parcel_option_input or '') > max_length:
            raise ValidationError(_("The Option Value on shipping method '%s' has %s characters, but DHL Parcel "
                                    "accepts at most %s for Shipment Option '%s'. Shorten it (DHL Configuration "
                                    "tab).") % (self.name, len(self.dhl_parcel_option_input),
                                                max_length, self.dhlp_service_type))
        if self.dhlp_service_type == 'PERS_NOTE' and not receiver_address.email:
            raise ValidationError(_("Shipment Option 'PERS_NOTE' e-mails the receiver: set an e-mail on '%s'.")
                                  % receiver_address.display_name)

    def dhl_parcel_get_declared_value(self, picking):
        """Goods value of THIS delivery order (insured amount for INS). A manual value is kept."""
        if not picking.dhl_parcel_declared_value:
            value = 0.0
            currency = picking.sale_id.currency_id or picking.company_id.currency_id
            for move in picking.move_ids.filtered(lambda move: move.quantity > 0):
                sale_line = move.sale_line_id
                if sale_line and sale_line.product_uom_qty:
                    value += sale_line.price_subtotal / sale_line.product_uom_qty * move.quantity
                else:
                    product_qty = move.product_uom._compute_quantity(move.quantity, move.product_id.uom_id)
                    value += picking.company_id.currency_id._convert(
                        move.product_id.lst_price * product_qty, currency, picking.company_id, fields.Date.today())
            picking.dhl_parcel_declared_value = currency.round(value)
        if picking.dhl_parcel_declared_value <= 0:
            raise ValidationError(_("Delivery order %s: Shipment Option 'INS' needs an insured amount. Set 'DHL "
                                    "Declared Value' on the delivery order (DHL Parcel tab).") % picking.name)
        return picking.dhl_parcel_declared_value

    def dhl_parcel_get_insured_amount(self, picking):
        """INS amount: DHL Parcel expects EUR (inputCurrency) and at most 100000 (inputMax)."""
        declared_value = self.dhl_parcel_get_declared_value(picking)
        currency = picking.sale_id.currency_id or picking.company_id.currency_id
        eur_currency = self.env.ref('base.EUR')
        if currency != eur_currency and not eur_currency.active:
            raise ValidationError(_("Delivery order %s: DHL Parcel needs the insured amount in EUR, but the order "
                                    "is in %s and EUR is not active. Activate EUR with a rate in Accounting > "
                                    "Configuration > Currencies.") % (picking.name, currency.name))
        insured_amount = currency._convert(declared_value, eur_currency, picking.company_id, fields.Date.today())
        if insured_amount > 100000:
            raise ValidationError(_("Delivery order %s: the insured amount is %.2f EUR, but DHL Parcel insures at "
                                    "most 100000 EUR. Lower 'DHL Declared Value' (DHL Parcel tab) or split the "
                                    "delivery.") % (picking.name, insured_amount))
        return insured_amount

    def dhl_parcel_get_incoterm_city(self, picking):
        """Named place of the Incoterm: shipper's city for E/F terms, otherwise the receiver's city."""
        if self.dhl_parcel_incoterm in ('EXW', 'FCA', 'FAS', 'FOB'):
            return picking.picking_type_id.warehouse_id.partner_id.city
        return self.dhl_parcel_get_receiver(picking).city

    def dhl_parcel_get_error_message(self, picking, response_body):
        try:
            error = response_body.json()
        except ValueError:
            error = {}
        if not isinstance(error, dict):
            error = {}
        message = error.get('message') or response_body.text or response_body.reason
        if error.get('details'):
            message = "%s %s" % (message, error['details'])
        hints = {
            'capabilities_retrieve_empty': _("DHL does not offer this combination for this route and account. "
                                             "Check on the shipping method: Package Key Info (use an -INT product "
                                             "such as EPL-INT for other countries), Shipment Options and "
                                             "Package Type. Consumer products/options (DFY-B2C, PS, HANDT, EVE) "
                                             "need a receiver that is not a company."),
            'customs_declaration_invalid': _("Check the customs data: HS code (8 or 10 digits), Origin of Goods, "
                                             "Incoterm, EORI number and the receiver address."),
            'label_validation_error': _("Check the addresses and the shipping method configuration."),
            'no_pieces': _("Set the weight on the products or packages."),
        }
        hint = hints.get(error.get('key'), '')
        return _("DHL Parcel could not create the shipment for %s (HTTP %s).\n%s\n%s") % (
            picking.name, response_body.status_code, message, hint)

    def dhl_parcel_get_return_labels(self, picking, shipment_result, bearer_token):
        """Return labels (option ADD_RETURN_LABEL) come in returnShipment.pieces."""
        return_shipment = shipment_result.get('returnShipment') or {}
        for piece in return_shipment.get('pieces') or []:
            if piece.get('labelId'):
                label_data = self.dhl_parcel_get_label(piece['labelId'], bearer_token)
                message = Markup(_("Return label created!<br/> <b>Return Tracking Number : </b>%s")) % (
                    piece.get('trackerCode', ''))
                picking.message_post(body=message, attachments=[
                    ('DHL Parcel Return Label-%s.%s' % (piece['labelId'], self.dhl_parcel_label_format.upper()),
                     label_data)])

    # ------------------------------------------------------------------
    # Pickup points (website checkout map and sales order)
    # ------------------------------------------------------------------
    def dhl_parcel_get_receiver(self, picking):
        """Receiver of the shipment. At the order confirmation Odoo replaces the delivery address by a partner
        that holds the pickup point address (pickup_delivery_method_id): the receiver stays the customer of the order
        (the ParcelShop is sent with option PS)."""
        partner = picking.partner_id
        if partner.pickup_delivery_method_id:
            partner = partner.parent_id or picking.sale_id.sudo().partner_id
        return partner

    def _dhl_parcel_get_opening_hours(self, dhl_opening_times):
        """ DHL openingTimes -> Odoo pickup popup format.
            DHL: [{'weekDay': 1, 'timeFrom': '09:30:00.000', 'timeTo': '12:00:00.000'}, ...], 1 = Monday ... 7 = Sunday,
                 several periods of the same day are several items, a day without item = closed.
            Odoo: {'0': ['09:30 - 12:00', '13:00 - 18:00'], ..., '6': []}, 0 = Monday, empty list = Closed. """
        periods = []
        for opening_time in dhl_opening_times if isinstance(dhl_opening_times, list) else []:
            if not isinstance(opening_time, dict):
                continue
            try:
                week_day = int(opening_time.get('weekDay'))
            except (TypeError, ValueError):
                continue
            time_from = opening_time.get('timeFrom')
            time_to = opening_time.get('timeTo')
            if 1 <= week_day <= 7 and isinstance(time_from, str) and isinstance(time_to, str):
                periods.append((week_day, time_from[:5], time_to[:5]))
        if not periods:
            return {}
        opening_hours = {str(index): [] for index in range(7)}
        for week_day, time_from, time_to in sorted(periods):
            opening_hours[str(week_day - 1)].append("%s - %s" % (time_from, time_to))
        return opening_hours

    def _dhl_parcel_get_close_locations(self, partner_address, **kwargs):
        """ Called by Odoo as f'_{delivery_type}_get_close_locations' to feed the pickup-point map.
            `partner_address` is a temporary record that only holds the country and the zip code.
            ParcelShop locator: GET /parcel-shop-locations/{countryCode} (public, no token needed). """
        self.ensure_one()
        country = partner_address.country_id
        # the search box of the map accepts "Zip or City": a value without any digit is a city
        search_value = (partner_address.zip or '').strip()
        if not country or not search_value:
            raise ValidationError(_("Set the Country and the ZIP on the delivery address, or type a ZIP or City in "
                                    "the search box, to search DHL ParcelShops."))
        if re.search(r'\d', search_value):
            params = {'zipCode': search_value.replace(' ', '')}
        else:
            params = {'city': search_value}
        params.update({'limit': 10, 'showUnavailable': 'false'})
        api_url = self.get_dhlparcel_url() + "/parcel-shop-locations/%s" % country.code
        try:
            response = request(method='GET', url=api_url, params=params, headers={"Accept": "application/json"},
                               timeout=60)
        except Exception as e:
            raise ValidationError(_("Could not connect to DHL Parcel ParcelShop locator: %s") % e)
        if response.status_code != 200:
            raise ValidationError(_("DHL Parcel ParcelShop search failed (HTTP %s): %s")
                                  % (response.status_code, response.text))
        try:
            shops = response.json()
        except ValueError:
            shops = []
        shops = [shop for shop in shops if isinstance(shop, dict) and shop.get('id')] \
            if isinstance(shops, list) else []
        if not shops:
            raise ValidationError(_("DHL found no ParcelShop near '%s'. Check the zip code or city.") % search_value)
        locations = []
        for shop in shops:
            address = shop.get('address') or {}
            geo_location = shop.get('geoLocation') or {}
            locations.append({
                'id': str(shop['id']),
                'name': shop.get('name') or '',
                'street': ' '.join(part for part in (address.get('street'), address.get('number')) if part),
                'city': address.get('city') or '',
                'zip_code': address.get('zipCode') or address.get('postalCode') or '',
                'country_code': address.get('countryCode') or country.code or '',
                'latitude': str(geo_location.get('latitude') or ''),
                'longitude': str(geo_location.get('longitude') or ''),
                'opening_hours': self._dhl_parcel_get_opening_hours(shop.get('openingTimes')),
            })
        return locations
