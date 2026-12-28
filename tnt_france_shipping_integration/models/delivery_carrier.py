import re
import logging
import unicodedata
import requests
import xml.etree.ElementTree as etree
import binascii
from odoo import models, fields, api, _
from odoo.addons.tnt_france_shipping_integration.models.tnt_response import Response
from odoo.exceptions import ValidationError

_logger = logging.getLogger("TNT")

# Characters accepted by TNT (Annex B of the TNT documentation). "~" and "`" are refused.
TNT_FR_ALLOWED_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
                           "àâäéèêëîïôöùûüñÀÂÄÉÈÊËÎÏÔÖÙÛÜÑ²&\"#'{}()[]|_\\/Çç^@°=+-£$¤%µ*<>?,.;:§! ")
# Limits of the TNT API
TNT_FR_MAX_PARCELS = 30
TNT_FR_MIN_PARCEL_WEIGHT = 0.1
TNT_FR_MAX_PARCEL_WEIGHT = 30.0
TNT_FR_MAX_COD_AMOUNT = 10000.0
TNT_FR_MAX_INSURANCE_AMOUNT = 25000.0
# HTTP timeout (seconds) of the TNT calls
TNT_FR_TIMEOUT = 60


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    delivery_type = fields.Selection(selection_add=[("tnt_fr", "TNT France")], ondelete={'tnt_fr': 'set default'})
    package_id = fields.Many2one('stock.package.type', string="package", help="please select package type")
    pickup_request = fields.Boolean(
        string='Pickup Request',
        help="Asks TNT to collect the parcels at the warehouse (email and phone of the warehouse address are "
             "sent to TNT). TNT returns a Pickup Number, which is needed to cancel a shipment. "
             "Leave it disabled if you already have a regular TNT pickup or drop the parcels at a TNT depot.")

    tnt_fr_validate_address = fields.Boolean(
        string="Validate Address",
        help="Checks the zip code / city of the sender and of the recipient with the TNT cities guide before "
             "the shipment is created, and sends the city name exactly as TNT knows it.\n"
             "Requires a French zip code of 5 digits. Adds one TNT call per address.")
    tnt_fr_cod = fields.Boolean(
        string="Cash on Delivery",
        help="TNT collects the amount from the recipient (Retour de paiement).\n"
             "The amount is taken from the 'COD Amount' of each delivery order (TNT Services tab), max 10 000 EUR, "
             "and is paid to the address of the sender (the warehouse address).\n"
             "Requires a TNT account of type 'retour de paiement' and a TNT service with option P (e.g. JP).")
    tnt_fr_insurance = fields.Boolean(
        string="Insure Shipments",
        help="Sends the 'Insured Value' of each delivery order (TNT Services tab) as one-off insurance.\n"
             "From 1 to 25 000 EUR for goods per shipment. The selected TNT service must be open to insurance.\n"
             "Not allowed for dangerous goods. Warning: TNT invoices the insurance on top of the transport cost.")
    tnt_fr_saturday_delivery = fields.Boolean(
        string="Saturday Delivery",
        help="Asks TNT for a delivery on Saturday (saturdayDelivery).\n"
             "Only possible for a shipping date on a Friday and with a TNT service ticked 'Saturday Delivery' "
             "in the TNT Services tab of the delivery order (click 'Get Service').")
    tnt_fr_send_notification = fields.Boolean(
        string="Customer Alert",
        help="TNT informs the recipient that a shipment has been created for him (sendNotification).\n"
             "The customer needs an email or a phone number. How TNT notifies him is Not found in the TNT "
             "documentation.")
    tnt_fr_dangerous_goods = fields.Boolean(
        string="Dangerous Goods",
        help="Declares the dangerous goods of the delivery order to TNT (hazardousMaterial).\n"
             "Set the 'TNT Dangerous Goods' type on the products. TNT accepts one type per shipment, and your "
             "TNT account must be authorised for it. Insurance is not allowed with dangerous goods.")
    tnt_fr_label_format = fields.Selection(
        [("STDA4", "PDF - A4 label"), ("ZPL", "ZPL - Zebra thermal printer")],
        string="Label Format", default="STDA4",
        help="Format of the label returned by TNT.\n"
             "PDF: A4 label attached to the delivery order as a PDF file.\n"
             "ZPL: label for a Zebra thermal printer, attached as a ZPL file that must be sent to the printer.")
    tnt_fr_zpl_dpi = fields.Selection(
        [("DPI_200", "200 dpi"), ("DPI_300", "300 dpi")], string="ZPL Resolution", default="DPI_200",
        help="Resolution of the ZPL label. Must match the resolution of your thermal printer.")
    tnt_fr_use_locations = fields.Boolean(
        string="Use Pickup Point locations",
        help="Let customers choose a TNT pickup point on a map at website checkout, and let you choose it with "
             "the 'Pickup Point' field of the sales order, the 'Add shipping' wizard or the delivery order.\n"
             "The TNT service of the delivery order must then be a partner shop service (option D, e.g. JD).")
    tnt_fr_pickup_type = fields.Selection(
        [("DROPOFFPOINT", "Partner Shop"), ("DEPOT", "TNT Depot")],
        string="Pickup Point Type", default="DROPOFFPOINT",
        help="Partner Shop: the partner shops of the delivery zip code / city (dropOffPoints).\n"
             "TNT Depot: the TNT depots of the department of the delivery zip code (tntDepots).")

    def tnt_fr_rate_shipment(self, order):
        "This Method Is Used For Get Rate"
        return {'success': True, 'price': 0.0, 'error_message': False, 'warning_message': False}

    @api.model
    def tnt_fr_send_shipping(self, pickings):
        """This Method Is Used For Send The Data To Shipper"""

        response = []
        for picking in pickings:
            total_bulk_weight = picking.weight_bulk  # picking.weight_bulk
            pickup_point = picking.tnt_fr_get_pickup_point()
            # with a pickup point the parcel goes to the point (the delivery address of the delivery order)
            # and the customer of the point is the contact
            receiver_address = picking.partner_id
            receiver_contact = picking.partner_id.parent_id if pickup_point else picking.partner_id
            package_ids = picking.move_line_ids.mapped('result_package_id')
            sender_address = picking.picking_type_id.warehouse_id.partner_id
            if not picking.tnt_shipping_service_id:
                raise ValidationError("Please Choose Appropriate TNT Service")
            # COD, insurance and dangerous goods are per delivery order: fill the empty ones, then check the options
            picking.tnt_fr_fill_amounts()
            self.tnt_fr_check_shipment_options(picking, package_ids, receiver_contact)
            sender_city = self.tnt_fr_get_city(sender_address)
            receiver_city = self.tnt_fr_text(receiver_address.city, 27) if pickup_point else \
                self.tnt_fr_get_city(receiver_address)
            parcel_insurances = self.tnt_fr_get_parcel_insurances(picking, package_ids)
            sender_names = (sender_address.name or '').split() or ['']
            receiver_names = (receiver_contact.name or '').split() or ['']
            # if picking.sale_id.tnt_shipping_charge_id:
            envelope_root = etree.Element("soapenv:Envelope")
            envelope_root.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
            envelope_root.attrib['xmlns:cxf'] = "http://cxf.ws.app.tnt.fr/"

            header_root = etree.SubElement(envelope_root, 'soapenv:Header')
            security_node = etree.SubElement(header_root, "wsse:Security")
            security_node.attrib['soapenv:mustUnderstand'] = "1"
            security_node.attrib[
                'xmlns:wsse'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"

            username_token = etree.SubElement(security_node, 'wsse:UsernameToken')
            etree.SubElement(username_token, 'wsse:Username').text = "{}".format(self.company_id.tnt_userid)
            password = etree.SubElement(username_token, "wsse:Password")
            password.attrib[
                'Type'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
            password.text = "{}".format(self.company_id.tnt_password)
            body_tag = etree.SubElement(envelope_root, 'soapenv:Body')
            expedition_creation = etree.SubElement(body_tag, 'cxf:expeditionCreation')
            parameters = etree.SubElement(expedition_creation, 'parameters')
            etree.SubElement(parameters, 'shippingDate').text = (picking.scheduled_date).strftime("%Y-%m-%d")
            etree.SubElement(parameters, 'accountNumber').text = "{}".format(self.company_id.tnt_account_number)

            sender_node = etree.SubElement(parameters, 'sender')
            # etree.SubElement(sender_node, 'type').text = "{}".format("ENTERPRISE")
            etree.SubElement(sender_node, 'name').text = self.tnt_fr_text(sender_address.name, 32)
            etree.SubElement(sender_node, 'address1').text = self.tnt_fr_text(sender_address.street, 32)
            etree.SubElement(sender_node, 'address2').text = self.tnt_fr_text(sender_address.street2, 32)
            etree.SubElement(sender_node, 'zipCode').text = (sender_address.zip or '').replace(' ', '')[:5]
            etree.SubElement(sender_node, 'city').text = sender_city
            etree.SubElement(sender_node, 'contactFirstName').text = self.tnt_fr_text(sender_names[0], 12)
            etree.SubElement(sender_node, 'contactLastName').text = self.tnt_fr_text(
                sender_names[1] if len(sender_names) > 1 else sender_names[0], 19)
            etree.SubElement(sender_node, 'emailAddress').text = self.tnt_fr_text(sender_address.email, 80)
            etree.SubElement(sender_node, 'phoneNumber').text = self.tnt_fr_get_phone(sender_address)
            etree.SubElement(sender_node, 'typeId').text = ""

            receiver_node = etree.SubElement(parameters, 'receiver')
            if pickup_point:
                # partner shop (DROPOFFPOINT, XETT code) or TNT depot (DEPOT, PEX code)
                etree.SubElement(receiver_node, 'type').text = pickup_point['tnt_fr_point_type']
            etree.SubElement(receiver_node, 'typeId').text = pickup_point['id'] if pickup_point else ""
            etree.SubElement(receiver_node, 'name').text = self.tnt_fr_text(receiver_address.name, 32)
            etree.SubElement(receiver_node, 'address1').text = self.tnt_fr_text(receiver_address.street, 32)
            etree.SubElement(receiver_node, 'address2').text = self.tnt_fr_text(
                receiver_address.street2 or pickup_point.get('street2'), 32)
            etree.SubElement(receiver_node, 'zipCode').text = (receiver_address.zip or '').replace(' ', '')[:5]
            etree.SubElement(receiver_node, 'city').text = receiver_city
            etree.SubElement(receiver_node, 'contactFirstName').text = self.tnt_fr_text(receiver_names[0], 12)
            etree.SubElement(receiver_node, 'contactLastName').text = self.tnt_fr_text(
                receiver_names[1] if len(receiver_names) > 1 else receiver_names[0], 19)
            etree.SubElement(receiver_node, 'emailAddress').text = self.tnt_fr_text(receiver_contact.email, 80)
            etree.SubElement(receiver_node, 'instructions').text = ""
            etree.SubElement(receiver_node, 'phoneNumber').text = self.tnt_fr_get_phone(receiver_contact)
            etree.SubElement(receiver_node, 'sendNotification').text = "1" if self.tnt_fr_send_notification else "0"

            etree.SubElement(parameters, 'serviceCode').text = picking.tnt_shipping_service_id.service_code
            # "1" only with a service open to Saturday delivery (checked in tnt_fr_check_shipment_options)
            etree.SubElement(parameters, 'saturdayDelivery').text = "1" if self.tnt_fr_saturday_delivery else "0"
            etree.SubElement(parameters, 'quantity').text = str(
                len(package_ids) + (1 if picking.weight_bulk else 0))

            parcels_request = etree.SubElement(parameters, 'parcelsRequest')
            counter = 0
            for package_id in package_ids:
                counter += 1
                parcel_request = etree.SubElement(parcels_request, 'parcelRequest')
                etree.SubElement(parcel_request, 'customerReference').text = self.tnt_fr_text(picking.origin, 10)
                etree.SubElement(parcel_request, 'sequenceNumber').text = str(counter)
                etree.SubElement(parcel_request, 'weight').text = str(package_id.shipping_weight)
                self.tnt_fr_add_insurance_amount(parcel_request, parcel_insurances, counter)
            if total_bulk_weight:
                counter += 1
                parcel_request = etree.SubElement(parcels_request, 'parcelRequest')
                etree.SubElement(parcel_request, 'customerReference').text = self.tnt_fr_text(picking.origin, 10)
                etree.SubElement(parcel_request, 'sequenceNumber').text = str(counter)
                etree.SubElement(parcel_request, 'weight').text = str(total_bulk_weight)
                self.tnt_fr_add_insurance_amount(parcel_request, parcel_insurances, counter)

            if self.pickup_request:
                pick_up_request = etree.SubElement(parameters, 'pickUpRequest')
                etree.SubElement(pick_up_request, 'media').text = "EMAIL"
                etree.SubElement(pick_up_request, 'emailAddress').text = sender_address.email or ''
                etree.SubElement(pick_up_request, 'phoneNumber').text = self.tnt_fr_get_phone(sender_address)
                etree.SubElement(pick_up_request, 'closingTime').text = "15:00"  # HH:MM (minimum after 15h00)

            self.tnt_fr_add_payback_info(parameters, picking)
            etree.SubElement(parameters, 'labelFormat').text = self.tnt_fr_get_label_format()
            self.tnt_fr_add_hazardous_material(parameters, picking)
            request_data = etree.tostring(envelope_root)
            _logger.info("Shipping Request data%s" % request_data)
            try:
                headers = {
                    'SOAPAction': '',
                    'Content-Type': 'text/xml; charset="utf-8"',
                }
                url = self.company_id and self.company_id.tnt_api_url

                response_data = requests.request(method="POST", url=url, headers=headers,
                                                 data=request_data)
                if response_data.status_code in [200, 201]:
                    api = Response(response_data.content)
                    response_data = api.dict()
                    _logger.info("Json Response Of Shipping Request%s" % response_data)
                    common_response = response_data.get('Envelope').get('Body').get('expeditionCreationResponse').get(
                        'Expedition')
                    tracking_ref = []
                    parcel_numbers = common_response.get('parcelResponses')
                    if isinstance(parcel_numbers, dict):
                        parcel_numbers = [parcel_numbers]
                    for tracking_reference in parcel_numbers:
                        tracking_ref.append(tracking_reference.get('parcelNumber'))
                    if common_response.get('pickUpNumber'):
                        picking.pickup_number = common_response.get('pickUpNumber')
                    label_data = common_response.get('PDFLabels')
                    binary_data = binascii.a2b_base64(
                        str(label_data))  # This Function is Used For Convert Base64 Label data in PDF format
                    logmessage = ("Label Generated Successfully")
                    picking.message_post(body=logmessage, attachments=[
                        (self.tnt_fr_get_label_file_name(picking, binary_data), binary_data)])
                    shipping_data = {'exact_price': 0.0, 'tracking_number': ",".join(tracking_ref)}
                    response += [shipping_data]
                else:
                    raise ValidationError(response_data.text)
            except Exception as e:
                raise ValidationError(e)
        return response

    def tnt_fr_get_tracking_link(self, picking):
        """This Method Is Used For Track The Shipment"""
        tracking_url = "https://www.tnt.fr/public/suivi_colis/recherche/visubontransport.do?bonTransport=%s" % picking.carrier_tracking_ref.replace(
            ',', '%0a')
        return tracking_url

    def tnt_fr_cancel_shipment(self, picking):
        """This Method Is Used For Cancel Order or Shipment """
        if not picking.pickup_number:
            raise ValidationError("Can't cancel this shipment because this delivery order has no pickup number")

        envelope_root = etree.Element("soapenv:Envelope")
        envelope_root.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
        envelope_root.attrib['xmlns:cxf'] = "http://cxf.ws.app.tnt.fr/"

        header_root = etree.SubElement(envelope_root, 'soapenv:Header')
        security_node = etree.SubElement(header_root, "wsse:Security")
        security_node.attrib['soapenv:mustUnderstand'] = "1"
        security_node.attrib[
            'xmlns:wsse'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"

        username_token = etree.SubElement(security_node, 'wsse:UsernameToken')
        etree.SubElement(username_token, 'wsse:Username').text = "{}".format(self.company_id.tnt_userid)
        password = etree.SubElement(username_token, "wsse:Password")
        password.attrib[
            'Type'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
        password.text = "{}".format(self.company_id.tnt_password)
        body_tag = etree.SubElement(envelope_root, 'soapenv:Body')
        pickup_request_cancellation = etree.SubElement(body_tag, 'pickUpRequestCancellation')
        pickup_request_cancellation.attrib['xmlns'] = "http://cxf.ws.app.tnt.fr/"
        pickup_number = etree.SubElement(pickup_request_cancellation, 'pickUpNumber')
        pickup_number.attrib['xmlns'] = ""
        pickup_number.text = picking.pickup_number

        request_data = etree.tostring(envelope_root)
        _logger.info("Cancel Request Data::::%s" % request_data)
        try:
            headers = {
                'SOAPAction': '',
                'Content-Type': 'text/xml; charset="utf-8"',
            }
            url = self.company_id and self.company_id.tnt_api_url
            response_data = requests.request(method="POST", url=url, headers=headers,
                                             data=request_data)
            if response_data.status_code in [200, 201]:
                api = Response(response_data.content)
                response_data = api.dict()
                _logger.info(response_data)

                cancel_status = response_data.get('Envelope').get('Body').get('pickUpRequestCancellationResponse').get(
                    'return')
                if cancel_status.get('returnCode') == "OK":
                    _logger.info("Pickup Request Cancel Successfully")
                else:
                    # the failure message is returned in returnCode (there is no returnMessage in the TNT API)
                    raise ValidationError(cancel_status.get('returnCode'))
            else:
                raise ValidationError(response_data.content)
        except Exception as e:
            raise ValidationError(e)

    # ------------------------------------------------------------------------------------------------
    # Feature methods: address validation, cash on delivery, insurance, pickup points, Saturday service,
    # customer alert, label formats, dangerous goods
    # ------------------------------------------------------------------------------------------------
    def tnt_fr_call_api(self, request_data):
        """
            Send a SOAP request to TNT
            return: (True, response as dict) or (False, readable error message)
        """
        self.ensure_one()
        api_url = self.company_id.tnt_api_url
        headers = {
            'SOAPAction': '',
            'Content-Type': 'text/xml; charset="utf-8"',
        }
        _logger.info("TNT request data:::: %s" % request_data)
        try:
            response = requests.post(url=api_url, data=request_data, headers=headers, timeout=TNT_FR_TIMEOUT)
        except requests.exceptions.RequestException as error:
            _logger.info("TNT connection error: %s" % error)
            return False, _("Could not connect to TNT at %s. Check the TNT API URL in Settings > Companies > "
                            "TNT Configuration (default: https://www.tnt.fr/service/) and the internet "
                            "connection of the server.") % api_url
        try:
            response_data = Response(response.content).dict()
        except Exception:
            response_data = {}
        _logger.info("TNT response data:::: %s" % response_data)
        body = (response_data.get('Envelope') or {}).get('Body') or {} if isinstance(response_data, dict) else {}
        if response.status_code in [200, 201] and body and not body.get('Fault'):
            return True, response_data
        fault = body.get('Fault')
        if isinstance(fault, dict):
            return False, _("TNT error: %s") % (fault.get('faultstring') or fault)
        return False, _("TNT answered HTTP %s at %s. Check the TNT API URL, user and password in "
                        "Settings > Companies > TNT Configuration.") % (response.status_code, api_url)

    def tnt_fr_text(self, value, size):
        """ Text for TNT: only the characters accepted by TNT (others are converted to plain letters or removed),
            on one line and cut to the maximum length of the field. """
        text = ""
        for char in str(value or "").replace('Œ', 'OE').replace('œ', 'oe').replace('Æ', 'AE').replace('æ', 'ae'):
            if char not in TNT_FR_ALLOWED_CHARS:
                char = unicodedata.normalize('NFKD', char).encode('ascii', 'ignore').decode()
                char = "".join(letter for letter in char if letter in TNT_FR_ALLOWED_CHARS)
            text += char
        return " ".join(text.split())[:size]

    def tnt_fr_get_phone(self, partner):
        """ Phone for TNT: digits only (no separator), max 15, national format (+33 6 12 34 56 78 -> 0612345678) """
        phone = (partner.phone or '').replace('(0)', '').strip()
        digits = re.sub(r'\D', '', phone)
        country_code = str(partner.country_id.phone_code or '')
        if country_code and phone.startswith('+' + country_code):
            digits = '0' + digits[len(country_code):]
        elif country_code and phone.startswith('00' + country_code):
            digits = '0' + digits[2 + len(country_code):]
        return digits[:15]

    def tnt_fr_get_eur_amount(self, picking, amount):
        """ TNT amounts (cash on delivery, insurance) are in euro """
        return picking.tnt_fr_currency_id._convert(
            amount, self.env.ref('base.EUR'), picking.company_id, fields.Date.context_today(self))

    def tnt_fr_get_city(self, address):
        """ City sent to TNT: the city name of the TNT cities guide when 'Validate Address' is enabled """
        if self.tnt_fr_validate_address and address._name == 'res.partner':
            return self.tnt_fr_check_zip_city(address)
        return self.tnt_fr_text(address.city, 27)

    def tnt_fr_check_zip_city(self, address, allow_empty_city=False):
        """
            Address validation: check the zip code / city of an address with the TNT cities guide (citiesGuide)
            param : address: res.partner
            param : allow_empty_city: accept an address with a zip code only (website pick-up point search),
                    the city is then taken from the TNT cities guide
            return: the city name as known by TNT (max 27 characters)
        """
        self.ensure_one()
        zip_code = (address.zip or '').replace(' ', '')
        city = (address.city or '').strip()
        if not re.fullmatch(r'\d{5}', zip_code) or (not city and not allow_empty_city):
            raise ValidationError(_("TNT needs a French zip code of 5 digits and a city. Fix the zip code and the "
                                    "city of the address '%s' (zip '%s', city '%s').")
                                  % (address.display_name, address.zip or '', address.city or ''))

        envelope_root = etree.Element("soapenv:Envelope")
        envelope_root.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
        envelope_root.attrib['xmlns:cxf'] = "http://cxf.ws.app.tnt.fr/"

        header_root = etree.SubElement(envelope_root, 'soapenv:Header')
        security_node = etree.SubElement(header_root, "wsse:Security")
        security_node.attrib['soapenv:mustUnderstand'] = "1"
        security_node.attrib[
            'xmlns:wsse'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"

        username_token = etree.SubElement(security_node, 'wsse:UsernameToken')
        etree.SubElement(username_token, 'wsse:Username').text = "{}".format(self.company_id.tnt_userid)
        password = etree.SubElement(username_token, "wsse:Password")
        password.attrib[
            'Type'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
        password.text = "{}".format(self.company_id.tnt_password)

        body_tag = etree.SubElement(envelope_root, 'soapenv:Body')
        cities_guide = etree.SubElement(body_tag, 'cxf:citiesGuide')
        etree.SubElement(cities_guide, 'zipCode').text = zip_code

        response_status, response_data = self.tnt_fr_call_api(etree.tostring(envelope_root))
        if not response_status:
            raise ValidationError(response_data)
        cities = ((response_data.get('Envelope') or {}).get('Body') or {}).get('citiesGuideResponse') or {}
        cities = cities.get('City')
        if isinstance(cities, dict):
            cities = [cities]
        names = [tnt_city.get('name') for tnt_city in cities or [] if tnt_city.get('name')]
        if not names:
            raise ValidationError(_("TNT does not know the zip code %s of the address '%s'. Fix the zip code of "
                                    "this address.") % (zip_code, address.display_name))

        def normalize(text):
            return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().upper().strip()

        exact_matches = [name for name in names if normalize(name) == normalize(city)]
        matches = exact_matches or [name for name in names if normalize(name).startswith(normalize(city))]
        if not matches or (not exact_matches and len(matches) > 1):
            raise ValidationError(_("The city '%s' of the address '%s' does not match the zip code %s in the TNT "
                                    "cities guide. Cities of this zip code: %s. Fix the city of this address.")
                                  % (city, address.display_name, zip_code, ", ".join(names)))
        return self.tnt_fr_text(matches[0], 27)

    def tnt_fr_get_label_format(self):
        """ labelFormat: STDA4 (PDF A4) or ZPL with its resolution, e.g. ZPL,DPI_300 """
        if self.tnt_fr_label_format == 'ZPL':
            return "ZPL,%s" % (self.tnt_fr_zpl_dpi or 'DPI_200')
        return "STDA4"

    def tnt_fr_get_label_file_name(self, picking, binary_data=b""):
        """ Label attachment name. The extension follows the returned content (PDF or ZPL). """
        content = (binary_data or b"")[:200].lstrip()
        if content.startswith(b"%PDF"):
            extension = 'pdf'
        elif b"^XA" in content:
            extension = 'zpl'
        else:
            extension = 'zpl' if self.tnt_fr_label_format == 'ZPL' else 'pdf'
        return "%s.%s" % (picking.name, extension)

    def tnt_fr_add_payback_info(self, parameters, picking):
        """ Cash on delivery (Retour de paiement): paybackInfo, the money is paid to the address of the sender """
        if not self.tnt_fr_cod:
            return
        payback_info = etree.SubElement(parameters, 'paybackInfo')
        etree.SubElement(payback_info, 'useSenderAddress').text = "1"
        etree.SubElement(payback_info, 'paybackAmount').text = "%.2f" % self.tnt_fr_get_eur_amount(
            picking, picking.tnt_fr_cod_amount)

    def tnt_fr_get_parcel_insurances(self, picking, package_ids):
        """
            Insured value (EUR) of each parcel, in the order of the parcels of the request (packages, then the
            products without package). The insured value of the delivery order is split over the parcels in
            proportion to the value of their content, so the total is never sent twice.
        """
        parcel_count = len(package_ids) + (1 if picking.weight_bulk else 0)
        # TNT does not allow insurance for dangerous goods: send none for such a delivery order
        has_dangerous_goods = self.tnt_fr_dangerous_goods and picking.tnt_fr_hazardous_material
        if not self.tnt_fr_insurance or not parcel_count or has_dangerous_goods:
            return [0.0] * parcel_count
        move_lines = picking.move_line_ids.filtered(lambda line: line.product_id.type == 'consu')
        values = [sum(move_lines.filtered(lambda line: line.result_package_id == package).mapped('sale_price'))
                  for package in package_ids]
        if picking.weight_bulk:
            values.append(sum(move_lines.filtered(lambda line: not line.result_package_id).mapped('sale_price')))
        total = round(self.tnt_fr_get_eur_amount(picking, picking.tnt_fr_insured_value), 2)
        if len(values) == 1:
            return [total]
        if not sum(values):
            return [total] + [0.0] * (len(values) - 1)
        amounts = [round(total * value / sum(values), 2) for value in values[:-1]]
        amounts.append(round(total - sum(amounts), 2))
        return amounts

    def tnt_fr_add_insurance_amount(self, parcel_request, parcel_insurances, counter):
        """ insuranceAmount of a parcel (point as decimal separator) """
        if self.tnt_fr_insurance and parcel_insurances[counter - 1] > 0:
            etree.SubElement(parcel_request, 'insuranceAmount').text = "%.2f" % parcel_insurances[counter - 1]

    def tnt_fr_add_hazardous_material(self, parameters, picking):
        """ Dangerous goods: hazardousMaterial (LQ, EQ, BB, LB, GM), one type per shipment """
        if self.tnt_fr_dangerous_goods and picking.tnt_fr_hazardous_material:
            etree.SubElement(parameters, 'hazardousMaterial').text = picking.tnt_fr_hazardous_material

    def tnt_fr_check_shipment_options(self, picking, package_ids, receiver_contact):
        """ Check the options against the TNT rules before calling the API """
        self.ensure_one()
        errors = []
        service = picking.tnt_shipping_service_id
        service_option = (service.service_code or '')[1:2]  # 2nd character of the service code, e.g. P in JP
        pickup_point = picking.tnt_fr_get_pickup_point()
        hazardous_products = picking.move_line_ids.product_id.filtered('tnt_fr_hazardous_material')

        # parcels
        parcel_weights = [(package.name, package.shipping_weight) for package in package_ids]
        if picking.weight_bulk:
            parcel_weights.append((_("Products without package"), picking.weight_bulk))
        if not parcel_weights or len(parcel_weights) > TNT_FR_MAX_PARCELS:
            errors.append(_("TNT accepts 1 to %s parcels per shipment (%s found): put the products in packages "
                            "or set the weight of the delivery order.") % (TNT_FR_MAX_PARCELS, len(parcel_weights)))
        for parcel_name, weight in parcel_weights:
            if not TNT_FR_MIN_PARCEL_WEIGHT <= weight <= TNT_FR_MAX_PARCEL_WEIGHT:
                errors.append(_("Parcel '%s' weighs %s kg: TNT accepts %s to %s kg per parcel. Set the shipping "
                                "weight of the package.") % (parcel_name, weight, TNT_FR_MIN_PARCEL_WEIGHT,
                                                             TNT_FR_MAX_PARCEL_WEIGHT))

        # Saturday service
        if self.tnt_fr_saturday_delivery and not service.saturday_delivery:
            errors.append(_("Saturday delivery is not open for the TNT service '%s'. TNT only offers it for a "
                            "shipping date on a Friday: set the scheduled date to a Friday, click 'Get Service' "
                            "(TNT Services tab) and use a service with 'Saturday Delivery' ticked, or disable "
                            "'Saturday Delivery' on the shipping method '%s'.") % (service.service_label, self.name))

        # Customer alert
        if self.tnt_fr_send_notification and not (receiver_contact.email or receiver_contact.phone):
            errors.append(_("Customer Alert: set the email or the phone of the customer '%s', or disable "
                            "'Customer Alert' on the shipping method '%s'.") % (receiver_contact.name, self.name))

        # Cash on delivery
        if self.tnt_fr_cod:
            cod_amount = self.tnt_fr_get_eur_amount(picking, picking.tnt_fr_cod_amount)
            if not 0 < cod_amount <= TNT_FR_MAX_COD_AMOUNT:
                errors.append(_("Set the 'COD Amount' of delivery order %s (TNT Services tab) between 0.01 and "
                                "%s EUR (TNT maximum).") % (picking.name, TNT_FR_MAX_COD_AMOUNT))

        # Insurance (not sent for dangerous goods)
        if self.tnt_fr_insurance and not (self.tnt_fr_dangerous_goods and picking.tnt_fr_hazardous_material):
            insured_value = self.tnt_fr_get_eur_amount(picking, picking.tnt_fr_insured_value)
            if not 1 <= insured_value <= TNT_FR_MAX_INSURANCE_AMOUNT:
                errors.append(_("Set the 'Insured Value' of delivery order %s (TNT Services tab) between 1 and "
                                "%s EUR (TNT maximum for goods).") % (picking.name, TNT_FR_MAX_INSURANCE_AMOUNT))

        # Dangerous goods
        if self.tnt_fr_dangerous_goods:
            if not picking.tnt_fr_hazardous_material and len(set(hazardous_products.mapped(
                    'tnt_fr_hazardous_material'))) > 1:
                errors.append(_("The products of delivery order %s have different TNT dangerous goods types and "
                                "TNT accepts one type per shipment: choose the 'Dangerous Goods' type in the TNT "
                                "Services tab, or split the delivery order.") % picking.name)

        # Pickup point
        if pickup_point:
            pickup_point_name = pickup_point.get('name') or picking.partner_id.name
            if not pickup_point['id'] or not pickup_point['tnt_fr_point_type']:
                errors.append(_("The pickup point '%s' has no ID or no type: select it again in the 'Pickup Point' "
                                "field of delivery order %s.") % (pickup_point_name, picking.name))
            if pickup_point['tnt_fr_point_type'] == 'DROPOFFPOINT' and service_option != 'D':
                errors.append(_("The pickup point '%s' is a partner shop and needs a TNT service with option D "
                                "(delivery to a partner shop, e.g. JD): click 'Get Service' in the TNT Services "
                                "tab and use one.") % pickup_point_name)
            if not receiver_contact.name:
                errors.append(_("Pickup point delivery: set the name of the customer of the pickup point of "
                                "delivery order %s.") % picking.name)
            if pickup_point['tnt_fr_point_type'] == 'DROPOFFPOINT':
                if not receiver_contact.email:
                    errors.append(_("Partner shop delivery: set the email of the customer '%s'.")
                                  % receiver_contact.name)
                if not receiver_contact.phone:
                    errors.append(_("Partner shop delivery: set the phone of the customer '%s'.")
                                  % receiver_contact.name)
        elif service_option == 'D':
            errors.append(_("The TNT service '%s' delivers to a partner shop: select the pickup point in the "
                            "'Pickup Point' field of the delivery order or use another service (TNT Services tab).")
                          % service.service_label)

        if errors:
            raise ValidationError(_("TNT - please fix the following on %s:\n- %s")
                                  % (picking.name, "\n- ".join(errors)))

    def _tnt_fr_get_opening_hours(self, tnt_opening_hours):
        """ TNT openingHours -> Odoo pickup popup format.
            TNT: {'monday': {'am': '09:30 - 12:00', 'pm': '13:00 - 18:00'}, ...}, 'FERME' = closed.
            Odoo: {'0': ['09:30 - 12:00', '13:00 - 18:00'], ..., '6': []}, 0 = Monday, empty list = Closed. """
        if not isinstance(tnt_opening_hours, dict):
            return {}
        opening_hours = {}
        for index, day in enumerate(('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')):
            periods = tnt_opening_hours.get(day) or {}
            if not isinstance(periods, dict):
                periods = {}
            opening_hours[str(index)] = [
                period.strip() for period in (periods.get('am'), periods.get('pm'))
                if isinstance(period, str) and period.strip() and 'FERME' not in period.upper()
            ]
        return opening_hours

    def _tnt_fr_get_close_locations(self, partner_address, **kwargs):
        """ Called by Odoo as f'_{delivery_type}_get_close_locations' to feed the pickup-point map.
            Partner shops (dropOffPoints) or TNT depots (tntDepots), as set on the shipping method.
            param : partner_address: temporary res.partner holding only country_id and zip
            param : kwargs: tnt_fr_city, city of the delivery address, sent only for the zip code of that address
            return: list of pickup points; 'id' is the XETT code (partner shop) or PEX code (TNT depot) """
        self.ensure_one()
        zip_code = (partner_address.zip or '').replace(' ', '')
        if not re.fullmatch(r'\d{5}', zip_code):
            raise ValidationError(_("TNT searches pickup points by French zip code: enter a zip code of 5 digits."))
        # partner shops need a zip / city pair known by TNT (the city is looked up when only a zip is given);
        # TNT depots only use the department (2 first digits of the zip)
        city = ''
        if self.tnt_fr_pickup_type != 'DEPOT':
            search_city = kwargs.get('tnt_fr_city') or ''
            search_address = self.env['res.partner'].new({
                'name': ("%s %s" % (zip_code, search_city)).strip(), 'zip': zip_code, 'city': search_city})
            city = self.tnt_fr_check_zip_city(search_address, allow_empty_city=True)

        envelope_root = etree.Element("soapenv:Envelope")
        envelope_root.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
        envelope_root.attrib['xmlns:cxf'] = "http://cxf.ws.app.tnt.fr/"

        header_root = etree.SubElement(envelope_root, 'soapenv:Header')
        security_node = etree.SubElement(header_root, "wsse:Security")
        security_node.attrib['soapenv:mustUnderstand'] = "1"
        security_node.attrib[
            'xmlns:wsse'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"

        username_token = etree.SubElement(security_node, 'wsse:UsernameToken')
        etree.SubElement(username_token, 'wsse:Username').text = "{}".format(self.company_id.tnt_userid)
        password = etree.SubElement(username_token, "wsse:Password")
        password.attrib[
            'Type'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
        password.text = "{}".format(self.company_id.tnt_password)

        body_tag = etree.SubElement(envelope_root, 'soapenv:Body')
        if self.tnt_fr_pickup_type == 'DEPOT':
            depots_tag = etree.SubElement(body_tag, 'cxf:tntDepots')
            etree.SubElement(depots_tag, 'department').text = zip_code[:2]
        else:
            drop_off_tag = etree.SubElement(body_tag, 'cxf:dropOffPoints')
            etree.SubElement(drop_off_tag, 'zipCode').text = zip_code
            etree.SubElement(drop_off_tag, 'city').text = city

        response_status, response_data = self.tnt_fr_call_api(etree.tostring(envelope_root))
        if not response_status:
            raise ValidationError(response_data)
        body = (response_data.get('Envelope') or {}).get('Body') or {}
        if self.tnt_fr_pickup_type == 'DEPOT':
            points = (body.get('tntDepotsResponse') or {}).get('DepotInfo')
            identifier_key = 'pexCode'
        else:
            points = (body.get('dropOffPointsResponse') or {}).get('DropOffPoint')
            identifier_key = 'xETTCode'
        if isinstance(points, dict):
            points = [points]
        if not points:
            raise ValidationError(_("TNT found no pickup point near %(zip)s %(city)s. Check the zip code and city "
                                    "of the delivery address of the customer, or change the pickup point type "
                                    "(Partner Shop / TNT Depot) on the shipping method '%(carrier)s'.",
                                    zip=zip_code, city=city, carrier=self.name))
        locations = []
        for point in points:
            location = {
                'id': point.get(identifier_key) or '',
                'name': point.get('name') or '',
                'street': point.get('address1') or '',
                'city': point.get('city') or '',
                'zip_code': point.get('zipCode') or '',
                'country_code': partner_address.country_id.code or 'FR',
                'latitude': str(point.get('latitude') or ''),
                'longitude': str(point.get('longitude') or ''),
                'opening_hours': self._tnt_fr_get_opening_hours(point.get('openingHours')),
                # read by the label request: DROPOFFPOINT (partner shop) or DEPOT (TNT depot)
                'tnt_fr_point_type': self.tnt_fr_pickup_type,
            }
            if point.get('address2'):
                location['street2'] = point['address2']
            locations.append(location)
        return locations
