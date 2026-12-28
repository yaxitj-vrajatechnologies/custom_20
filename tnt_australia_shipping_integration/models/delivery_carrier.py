from odoo import models, fields, api, _
from urllib.parse import urlencode
from odoo.exceptions import ValidationError
from datetime import date
import requests
import html
import binascii
import xml.etree.ElementTree as etree
import uuid
from odoo.addons.tnt_australia_shipping_integration.models.tnt_au_response import Response
import logging
import urllib.parse
import math

_logger = logging.getLogger("TNT Australia")


class DeliveryCarrier(models.Model):
    _inherit = 'delivery.carrier'

    delivery_type = fields.Selection(selection_add=[("tnt_au", "TNT Australia")], ondelete={'tnt_au': 'set default'})

    package_id = fields.Many2one('stock.package.type', string="Default Package", help="please select package type")
    service_code = fields.Selection([('701', '701 - Sameday'),
                                     ('712', '712 - 9:00 Express'),
                                     ('X10', 'X10 - 10:00 Express'),
                                     ('X12', 'X12 - 12:00 Express'),
                                     ('73', '73 - ONFC - Satchel'),
                                     ('75', '75 - Overnight Express'),
                                     ('76', '76 - Road Express'),
                                     ('718', '718 - Fashion Express'),
                                     ('717', '717 - Premium or Sensitive Express')]
                                    , default="701")
    weight_measure_unit = fields.Selection([('KG', 'KG'),
                                            ('GR', 'GR')], string="Weight Measurement Unit"
                                           , default="KG")
    dimension_measure_unit = fields.Selection([('MR', 'Metres'),
                                               ('CM', 'Centimetres')], string="Dimension Measurement Unit"
                                              , default="CM")

    payer = fields.Selection([('S', 'Sender'),
                              ('R', 'Receiver'),
                              ('T', 'Third Party')], string="Payer"
                             , default="S",
                             help="Who pays the TNT freight.\n"
                                  "Sender / Receiver: the Account Number set on the company is charged.\n"
                                  "Third Party: also select the Third Party Address below. "
                                  "The third-party address must be in Australia.")

    label_format = fields.Selection([('A', 'A - A4 Blank Paper'),
                                     ('B', 'B - A4 eCon Stationery'),
                                     ('C', 'C - Thermal Label')], string="Label Format"
                                    , default="C")

    dangerous_goods_indicator = fields.Boolean(string="Dangerous Goods",
                                               help="Tick to mark every shipment of this carrier as dangerous goods.\n"
                                                    "Leave unticked to mark only shipments that contain products "
                                                    "flagged as TNT Dangerous Goods (product form > TNT Australia tab).")
    food_indicator = fields.Boolean(string="Food Indicator")
    cancel_indicator = fields.Boolean(string="Cancel Indicator")

    tnt_au_extended_warranty_class = fields.Selection([('A', 'A'),
                                                       ('B', 'B'),
                                                       ('C', 'C')], string="Extended Warranty Class",
                                                      help="TNT Extended Warranty (insurance) class A, B or C, "
                                                           "as agreed with TNT.\n"
                                                           "Leave empty if you do not use Extended Warranty.\n"
                                                           "Required when a delivery order has an Extended Warranty "
                                                           "Value.")
    tnt_au_auto_extended_warranty = fields.Boolean(string="Auto Fill Extended Warranty Value",
                                                   help="When ticked, the Extended Warranty Value on the delivery "
                                                        "order is filled with the value of the goods shipped in "
                                                        "that delivery order (sale price excl. tax, in AUD, "
                                                        "rounded up) when the label is created.\n"
                                                        "A value you entered manually on the delivery order is "
                                                        "never overwritten.\n"
                                                        "TNT maximum is 10,000.")
    tnt_au_third_party_partner_id = fields.Many2one('res.partner', string="Third Party Address",
                                                    help="Address of the third party that pays the freight. "
                                                         "Used only when Payer is Third Party.\n"
                                                         "Required: Name, Street, City (suburb), State and Zip "
                                                         "(postcode) in Australia.")
    tnt_au_third_party_code = fields.Char(string="Third Party Code", size=15,
                                          help="Code of the paying third party, as provided by TNT "
                                               "(TNT field ThirdPartyIdCode, max 15 characters).\n"
                                               "Required by TNT when Payer is Third Party.")
    tnt_au_alert_type = fields.Selection([('DA', 'DA - Delivery Notification'),
                                          ('IP', 'IP - Immediate Pre-Alert'),
                                          ('OP', 'OP - Overnight Pre-Alert'),
                                          ('OB', 'OB - Onboard Notification'),
                                          ('SD', 'SD - Sameday Delivery Notification'),
                                          ('SP', 'SP - Sameday Pickup Notification'),
                                          ('CP', 'CP - Collection Planning')], string="Customer Alert Type",
                                         help="TNT alert sent to the delivery contact of the delivery order.\n"
                                              "Leave empty to send no alert.")
    tnt_au_alert_address_type = fields.Selection([('E', 'Email'),
                                                  ('P', 'Telephone'),
                                                  ('S', 'SMS (Mobile)')], string="Customer Alert By",
                                                 default='E',
                                                 help="Email: the Email of the delivery contact is used.\n"
                                                      "Telephone / SMS: the Phone of the delivery contact is used "
                                                      "(spaces removed, max 80 characters).")

    def check_address_details(self, address_id, required_fields):
        """
            check the address of Shipper and Recipient
            param : address_id: res.partner, required_fields: ['zip', 'city', 'country_id', 'street']
            return: missing address message
        """

        res = [field for field in required_fields if not address_id[field]]
        if res:
            return "Missing Values For Address :\n %s" % ", ".join(res).replace("_id", "")

    def tnt_au_rate_shipment(self, orders):
        "This Method Is Used For Get Rate"

        shipper_address_id = orders.warehouse_id.partner_id
        recipient_address_id = orders.partner_shipping_id

        shipper_address_error = self.check_address_details(shipper_address_id,
                                                           ['zip', 'city', 'country_id', 'street'])
        recipient_address_error = self.check_address_details(recipient_address_id,
                                                             ['zip', 'city', 'country_id', 'street'])
        total_weight = sum([(line.product_id.weight * line.product_uom_qty) for line in orders.order_line]) or 0.0

        product_weight = (orders.order_line.filtered(
            lambda x: not x.is_delivery and x.product_id.type == 'consu' and x.product_id.weight <= 0))
        product_name = ", ".join(product_weight.mapped('product_id').mapped('name'))

        if shipper_address_error or recipient_address_error or product_name:
            return {'success': False, 'price': 0.0,
                    'error_message': "%s %s  %s " % (
                        "Shipper Address : %s \n" % (shipper_address_error) if shipper_address_error else "",
                        "Recipient Address : %s \n" % (recipient_address_error) if recipient_address_error else "",
                        "product weight is not available : %s" % (product_name) if product_name else ""
                    ),
                    'warning_message': False}
        try:

            rate_request_enquiry = etree.Element("enquiry")
            rate_request_enquiry.attrib['xmlns'] = "http://www.tntexpress.com.au"
            rated_transit_time_enquiry_node = etree.SubElement(rate_request_enquiry, "ratedTransitTimeEnquiry")
            cut_off_time_enquiry_node = etree.SubElement(rated_transit_time_enquiry_node, "cutOffTimeEnquiry")

            collection_address_node = etree.SubElement(cut_off_time_enquiry_node, "collectionAddress")
            etree.SubElement(collection_address_node, 'suburb').text = shipper_address_id.city or ''
            etree.SubElement(collection_address_node, 'postCode').text = shipper_address_id.zip or ''
            etree.SubElement(collection_address_node,
                             'state').text = shipper_address_id.state_id and shipper_address_id.state_id.code or ''

            delivery_address_node = etree.SubElement(cut_off_time_enquiry_node, "deliveryAddress")
            etree.SubElement(delivery_address_node, 'suburb').text = recipient_address_id.city or ''
            etree.SubElement(delivery_address_node, 'postCode').text = recipient_address_id.zip or ''
            etree.SubElement(delivery_address_node,
                             'state').text = recipient_address_id.state_id and recipient_address_id.state_id.code or ''

            etree.SubElement(cut_off_time_enquiry_node,
                             'shippingDate').text = orders.commitment_date and orders.commitment_date.strftime(
                "%Y-%m-%d") or date.today().strftime("%Y-%m-%d")
            etree.SubElement(cut_off_time_enquiry_node,
                             'userCurrentLocalDateTime').text = fields.Datetime.context_timestamp(
                self, fields.Datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")
            dangerous_goods_node = etree.SubElement(cut_off_time_enquiry_node, "dangerousGoods")

            etree.SubElement(dangerous_goods_node,
                             'dangerous').text = str(self.dangerous_goods_indicator).lower()
            package_lines_node = etree.SubElement(cut_off_time_enquiry_node, "packageLines")
            package_lines_node.attrib["packageType"] = "D"
            package_line_node = etree.SubElement(package_lines_node, "packageLine")
            etree.SubElement(package_line_node,
                             'numberOfPackages').text = "1"
            dimensions_node = etree.SubElement(package_line_node, "dimensions")
            dimensions_node.attrib["unit"] = self.dimension_measure_unit.lower()
            etree.SubElement(dimensions_node,
                             'length').text = str(int(self.package_id.packaging_length))
            etree.SubElement(dimensions_node,
                             'width').text = str(int(self.package_id.width))
            etree.SubElement(dimensions_node,
                             'height').text = str(int(self.package_id.height))
            weight_node = etree.SubElement(package_line_node, "weight")
            weight_node.attrib["unit"] = self.weight_measure_unit.lower()
            etree.SubElement(weight_node,
                             'weight').text = str(total_weight)

            terms_of_payment_node = etree.SubElement(rated_transit_time_enquiry_node, "termsOfPayment")
            etree.SubElement(terms_of_payment_node,
                             'senderAccount').text = self.company_id and self.company_id.tnt_au_account_number
            etree.SubElement(terms_of_payment_node,
                             'payer').text = self.payer

            credentials = {
                "Username": self.company_id.tnt_au_username,
                "Password": self.company_id.tnt_au_password,
            }
            shipment = etree.tostring(rate_request_enquiry, encoding='unicode')
            encoded_request = urllib.parse.quote(shipment)
            data = {**credentials, "XMLRequest": encoded_request}
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
            }
            url = self.company_id.tnt_rate_au_api_url
            _logger.info("TNT AU Rate URL {}".format(url))
            response = requests.request("POST", url, headers=headers, data=data)
            _logger.info("TNT AU Rate Response {}".format(response.text))
            if response.status_code in [200, 201]:
                api = Response(response.content)
                response_data = api.dict()
                _logger.info("Rate Json Response::::%s" % response_data)
                tnt_au_shipping_charge_obj = self.env['tnt.au.shipping.charge']
                existing_records = tnt_au_shipping_charge_obj.search([('sale_order_id', '=', orders and orders.id)])
                existing_records.unlink()
                rate_datas = response_data.get('response') and response_data.get('response').get(
                    'ratedTransitTimeResponse') and response_data.get('response').get('ratedTransitTimeResponse').get(
                    'ratedProducts') and response_data.get('response').get('ratedTransitTimeResponse').get(
                    'ratedProducts').get('ratedProduct')
                if not rate_datas:
                    return {'success': False, 'price': 0.0, 'error_message': "Rate Not Found! %s" % (response_data),
                            'warning_message': False}
                if isinstance(rate_datas, dict):
                    rate_datas = [rate_datas]
                for rate_data in rate_datas:
                    tnt_au_shipping_charge_obj.sudo().create(
                        {'tnt_au_rate_code': rate_data.get('product').get('code'),
                         'tnt_au_service_description_name': rate_data.get('product').get('description'),
                         'booking_cut_off_time': rate_data.get('product').get('bookingCutOffTime'),
                         'collection_cut_off_time': rate_data.get('product').get('collectionCutOffTime'),
                         'quote_amount': rate_data.get('quote').get('price'),
                         'estimated_delivery_date_time': rate_data.get('estimatedDeliveryDateTime'),
                         'sale_order_id': orders and orders.id})

                tnt_shipping_charge_id = tnt_au_shipping_charge_obj.search(
                    [('sale_order_id', '=', orders and orders.id), ('tnt_au_rate_code', '=', self.service_code)],
                    limit=1)
                if not tnt_shipping_charge_id:
                    tnt_shipping_charge_id = tnt_au_shipping_charge_obj.search(
                        [('sale_order_id', '=', orders and orders.id)], order='quote_amount', limit=1)
                orders.tnt_au_shipping_charge_id = tnt_shipping_charge_id and tnt_shipping_charge_id.id

                return {'success': True,
                        'price': tnt_shipping_charge_id and tnt_shipping_charge_id.quote_amount or 0.0,
                        'error_message': False, 'warning_message': False}
            else:
                return {'success': False, 'price': 0.0, 'error_message': "%s %s" % (response, response.text),
                        'warning_message': False}

        except Exception as e:
            return {'success': False, 'price': 0.0,
                    'error_message': str(e), 'warning_message': False}

        # return {'success': True, 'price': 0.0, 'error_message': False, 'warning_message': False}

    def manage_tnt_packages(self, weight, package_list_tag, counter, package_id=False, pickings=False):
        package_line_tag = etree.SubElement(package_list_tag, "con1:PackageLine")
        etree.SubElement(package_line_tag, 'con1:lineSequence').text = str(counter)
        etree.SubElement(package_line_tag, 'con1:lineCustomerReference').text = pickings.name[:15]
        etree.SubElement(package_line_tag, 'con1:itemQuantity').text = '1'
        etree.SubElement(package_line_tag, 'con1:lineWeight').text = str(self.tnt_au_convert_weight(weight))
        etree.SubElement(package_line_tag, 'con1:weightMeasureUnit').text = self.weight_measure_unit
        etree.SubElement(package_line_tag, 'con1:itemLength').text = str(
            int(package_id.packaging_length) or 0)
        etree.SubElement(package_line_tag, 'con1:itemWidth').text = str(
            int(package_id.width) or 0)
        etree.SubElement(package_line_tag, 'con1:itemHeight').text = str(
            int(package_id.height) or 0)
        etree.SubElement(package_line_tag, 'con1:dimensionMeasureUnit').text = self.dimension_measure_unit
        etree.SubElement(package_line_tag, 'con1:lineVolume').text = '0'
        etree.SubElement(package_line_tag, 'con1:volumeMeasureUnit').text = 'CC'
        etree.SubElement(package_line_tag, 'con1:articleQuantity').text = '0'
        etree.SubElement(package_line_tag, 'con1:garmentQuantity').text = '0'

    def tnt_au_convert_weight(self, weight):
        """Convert a weight in KG to the Weight Measurement Unit of the carrier (KG or GR), max 3 decimals."""
        if self.weight_measure_unit == 'GR':
            weight = weight * 1000
        return round(weight, 3)

    def tnt_au_check_address(self, partner, address_name):
        """Check the mandatory TNT Address fields (Name, Address1, Suburb, State, Postcode) and the country."""
        error = self.check_address_details(partner, ['name', 'street', 'city', 'state_id', 'zip'])
        if error:
            raise ValidationError(_("%(address)s (%(partner)s): %(error)s\nPlease complete the contact and try again.",
                                    address=address_name, partner=partner.display_name, error=error))
        if partner.country_id.code != 'AU':
            raise ValidationError(_("%(address)s (%(partner)s): TNT Australia ships only within Australia. "
                                    "Please set the Country of the contact to Australia.",
                                    address=address_name, partner=partner.display_name))

    def tnt_au_add_address(self, parent_tag, tag_name, partner):
        """Add a TNT Address object in the order of the API schema, cut to the API max lengths."""
        address_tag = etree.SubElement(parent_tag, tag_name)
        etree.SubElement(address_tag, 'con1:Name').text = (partner.name or '')[:30]
        etree.SubElement(address_tag, 'con1:Address1').text = (partner.street or '')[:30]
        if partner.street2:
            etree.SubElement(address_tag, 'con1:Address2').text = partner.street2[:30]
        etree.SubElement(address_tag, 'con1:Suburb').text = (partner.city or '')[:30]
        etree.SubElement(address_tag, 'con1:State').text = (partner.state_id.code or '')[:3]
        etree.SubElement(address_tag, 'con1:Postcode').text = (partner.zip or '')[:4]
        etree.SubElement(address_tag, 'con1:Phone').text = (partner.phone or '').replace(' ', '')[:13]
        return address_tag

    def tnt_au_get_consignment_number(self, pickings):
        """Return the consignment number of the delivery order; create and store it the first time.
        The same number is used for the address validation and for the label."""
        if pickings.tnt_au_consignment_number:
            return pickings.tnt_au_consignment_number
        prefix = self.company_id.tnt_au_prefix or ''
        if len(prefix) != 3 or not prefix.isalpha():
            raise ValidationError(_("TNT Australia Prefix must be exactly 3 letters (assigned by TNT).\n"
                                    "Please set it in Settings > Companies > %(company)s > "
                                    "TNT Australia Configuration > Prefix.", company=self.company_id.name))
        consignment_number = prefix.upper() + str(uuid.uuid4().int)[:9]
        pickings.tnt_au_consignment_number = consignment_number
        return consignment_number

    def tnt_au_get_extended_warranty_value(self, pickings):
        """Return the Extended Warranty Value of this delivery order.
        Auto fill (only when empty) from the goods of this delivery order, so backorders are not charged twice
        and manual values are kept."""
        if not pickings.tnt_au_extended_warranty_value and self.tnt_au_auto_extended_warranty:
            aud_currency = self.env.ref('base.AUD')
            goods_value = 0.0
            for move in pickings.move_ids.filtered(lambda m: m.state != 'cancel' and m.quantity):
                sale_line = move.sale_line_id
                if sale_line and sale_line.product_uom_qty:
                    # sale price excl. tax (after discount) per unit of the sale line / move
                    unit_price = sale_line.price_subtotal / sale_line.product_uom_qty
                    currency = sale_line.order_id.currency_id
                else:
                    # sales price per product unit, converted to the unit of the move
                    unit_price = move.product_id.lst_price * (
                        move.product_qty / move.product_uom_qty if move.product_uom_qty else 1)
                    currency = pickings.company_id.currency_id
                goods_value += currency._convert(unit_price * move.quantity, aud_currency, pickings.company_id,
                                                 fields.Date.context_today(self))
            pickings.tnt_au_extended_warranty_value = math.ceil(goods_value)
        warranty_value = pickings.tnt_au_extended_warranty_value
        if warranty_value < 0 or warranty_value > 10000:
            raise ValidationError(_("TNT Extended Warranty Value of %(picking)s is %(value)s. "
                                    "TNT allows 0 to 10,000.\nPlease change the value in the "
                                    "TNT Australia tab of the delivery order.",
                                    picking=pickings.name, value=warranty_value))
        if warranty_value and not self.tnt_au_extended_warranty_class:
            raise ValidationError(_("Delivery order %(picking)s has a TNT Extended Warranty Value, but no "
                                    "Extended Warranty Class is set.\nPlease set the Extended Warranty Class in the "
                                    "TNT Australia Configuration tab of the carrier %(carrier)s, or clear the value "
                                    "on the delivery order.", picking=pickings.name, carrier=self.name))
        return warranty_value

    def tnt_au_get_alert_address(self, pickings):
        """Return the alert address (email or phone) of the delivery contact."""
        partner = pickings.partner_id
        if self.tnt_au_alert_address_type == 'E':
            alert_address = partner.email or ''
            field_name = _("Email")
        else:
            alert_address = (partner.phone or '').replace(' ', '')
            field_name = _("Phone")
        if not alert_address:
            raise ValidationError(_("TNT Customer Alert is enabled on carrier %(carrier)s, but the delivery contact "
                                    "%(partner)s has no %(field)s.\nPlease add the %(field)s on the contact, or clear "
                                    "Customer Alert Type on the carrier.",
                                    carrier=self.name, partner=partner.display_name, field=field_name))
        if len(alert_address) > 80:
            raise ValidationError(_("The %(field)s of %(partner)s is longer than 80 characters (TNT limit). "
                                    "Please shorten it on the contact.",
                                    field=field_name, partner=partner.display_name))
        return alert_address

    def tnt_au_add_dangerous_goods(self, consignment_tag, dangerous_goods_lines):
        """Add the Dangerous Goods list. dangerous_goods_lines: list of (line sequence, move lines)."""
        dangerous_goods_list_tag = etree.SubElement(consignment_tag, "con1:dangerousGoodsList")
        for line_sequence, move_lines in dangerous_goods_lines:
            product_sequence = 0
            for move_line in move_lines:
                product = move_line.product_id
                missing_fields = [field_name for field_name in
                                  ['tnt_au_hazard_class_type', 'tnt_au_hazard_class_code', 'tnt_au_hazard_class_name',
                                   'tnt_au_principle_risk_class', 'tnt_au_package_group_code'] if not product[field_name]]
                if missing_fields:
                    raise ValidationError(_("Product %(product)s is marked as TNT Dangerous Goods but these values "
                                            "are missing: %(fields)s.\nPlease complete them in the TNT Australia tab "
                                            "of the product.", product=product.display_name,
                                            fields=", ".join(product._fields[f].string for f in missing_fields)))
                product_sequence += 1
                quantity = move_line.product_uom_id._compute_quantity(move_line.quantity, product.uom_id)
                dangerous_goods_tag = etree.SubElement(dangerous_goods_list_tag, "con1:DangerousGoods")
                etree.SubElement(dangerous_goods_tag, 'con1:lineSequence').text = str(line_sequence)
                etree.SubElement(dangerous_goods_tag, 'con1:productSequence').text = str(product_sequence)
                etree.SubElement(dangerous_goods_tag, 'con1:productWeight').text = str(
                    self.tnt_au_convert_weight(product.weight * quantity))
                etree.SubElement(dangerous_goods_tag, 'con1:weightMeasureUnit').text = self.weight_measure_unit
                etree.SubElement(dangerous_goods_tag, 'con1:hazardMaterialClassType').text = \
                    product.tnt_au_hazard_class_type[:1]
                etree.SubElement(dangerous_goods_tag, 'con1:hazardMaterialClassCode').text = \
                    product.tnt_au_hazard_class_code[:4]
                etree.SubElement(dangerous_goods_tag, 'con1:hazardMaterialClassName').text = \
                    product.tnt_au_hazard_class_name[:80]
                etree.SubElement(dangerous_goods_tag, 'con1:principleRiskClass').text = \
                    product.tnt_au_principle_risk_class[:10]
                etree.SubElement(dangerous_goods_tag, 'con1:packageGroupCode').text = \
                    product.tnt_au_package_group_code[:10]

    def tnt_au_prepare_consignment_request(self, pickings, action_type):
        """Build the ProcessConsignmentRequest SOAP envelope.
        action_type: 'GETLABEL' (final data + label) or 'GETROUTINGDATA' (interim data, address validation)."""
        shipper_address = pickings.picking_type_id.warehouse_id.partner_id
        recipient_address = pickings.partner_id

        # check sender Address
        self.tnt_au_check_address(shipper_address, _("Sender Address (warehouse)"))

        # check receiver Address
        self.tnt_au_check_address(recipient_address, _("Receiver Address"))

        if self.payer == 'T':
            if not self.tnt_au_third_party_partner_id:
                raise ValidationError(_("Payer is Third Party on carrier %(carrier)s, but no Third Party Address is "
                                        "set.\nPlease select it in the TNT Australia Configuration tab of the carrier.",
                                        carrier=self.name))
            self.tnt_au_check_address(self.tnt_au_third_party_partner_id, _("Third Party Address"))
            if not self.tnt_au_third_party_code:
                raise ValidationError(_("Payer is Third Party on carrier %(carrier)s, but no Third Party Code is "
                                        "set.\nPlease enter it in the TNT Australia Configuration tab of the carrier.",
                                        carrier=self.name))

        if action_type == 'GETLABEL':
            extended_warranty_value = self.tnt_au_get_extended_warranty_value(pickings)
        else:
            extended_warranty_value = pickings.tnt_au_extended_warranty_value
        alert_address = self.tnt_au_get_alert_address(pickings) if self.tnt_au_alert_type else False

        shipping_request = etree.Element("soapenv:Envelope")
        shipping_request.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
        shipping_request.attrib['xmlns:tem'] = "http://tempuri.org/"
        shipping_request.attrib['xmlns:con'] = "http://schemas.datacontract.org/2004/07/ConsignmentService"
        shipping_request.attrib['xmlns:con1'] = "http://schemas.datacontract.org/2004/07/ConsignmentLibrary"

        body_node = etree.SubElement(shipping_request, "soapenv:Body")

        generate_label = etree.SubElement(body_node, "tem:ProcessConsignmentRequest")
        request_tag = etree.SubElement(generate_label, "tem:Request")

        etree.SubElement(request_tag, 'con:UserName').text = self.company_id.tnt_au_username
        etree.SubElement(request_tag, 'con:Password').text = self.company_id.tnt_au_password

        consignment_process_list = etree.SubElement(request_tag, "con:ConsignmentProcessList")
        consignment_process = etree.SubElement(consignment_process_list, "con:ConsignmentProcess")
        consignment_tag = etree.SubElement(consignment_process, "con:consignment")

        etree.SubElement(consignment_tag, 'con1:consignmentNumber').text = self.tnt_au_get_consignment_number(
            pickings)
        etree.SubElement(consignment_tag, 'con1:payingAccount').text = self.company_id.tnt_au_account_number

        self.tnt_au_add_address(consignment_tag, "con1:collection", shipper_address)
        self.tnt_au_add_address(consignment_tag, "con1:delivery", recipient_address)

        # package lines are prepared first, the dangerous goods indicator depends on them
        package_lines = []
        package_ids = pickings.move_line_ids.mapped('result_package_id')
        for package_id in package_ids:
            package_lines.append((package_id.shipping_weight, package_id.package_type_id,
                                  pickings.move_line_ids.filtered(lambda ml: ml.result_package_id == package_id)))
        if pickings.weight_bulk:
            package_lines.append((pickings.weight_bulk, self.package_id,
                                  pickings.move_line_ids.filtered(lambda ml: not ml.result_package_id)))
        if len(package_lines) > 99:
            raise ValidationError(_("Delivery order %(picking)s has %(count)s packages. TNT allows max 99 per "
                                    "consignment.\nPlease split the delivery order.",
                                    picking=pickings.name, count=len(package_lines)))
        dangerous_goods_lines = []
        for counter, package_line in enumerate(package_lines, start=1):
            dangerous_move_lines = package_line[2].filtered(lambda ml: ml.product_id.tnt_au_is_dangerous_goods)
            if dangerous_move_lines:
                dangerous_goods_lines.append((counter, dangerous_move_lines))

        etree.SubElement(consignment_tag, 'con1:consignmentDate').text = pickings.scheduled_date.strftime("%d%m%Y")
        etree.SubElement(consignment_tag,
                         'con1:serviceCode').text = pickings.sale_id.tnt_au_shipping_charge_id.tnt_au_rate_code if pickings.sale_id.tnt_au_shipping_charge_id.tnt_au_rate_code else self.service_code
        etree.SubElement(consignment_tag,
                         'con1:dangerousGoodsIndicator').text = 'Y' if self.dangerous_goods_indicator or dangerous_goods_lines else 'N'
        etree.SubElement(consignment_tag, 'con1:payer').text = self.payer
        etree.SubElement(consignment_tag, 'con1:foodIndicator').text = 'Y' if self.food_indicator else 'N'
        etree.SubElement(consignment_tag, 'con1:cancelIndicator').text = 'Y' if self.cancel_indicator else 'N'
        if extended_warranty_value:
            etree.SubElement(consignment_tag, 'con1:extendedWarrantyValue').text = str(extended_warranty_value)
            etree.SubElement(consignment_tag,
                             'con1:extendedWarrantyClass').text = self.tnt_au_extended_warranty_class
        etree.SubElement(consignment_tag, 'con1:customerConsignmentRef').text = pickings.name[:30]
        etree.SubElement(consignment_tag,
                         'con1:consignmentFinaliseIndicator').text = 'Y' if action_type == 'GETLABEL' else 'N'
        if self.payer == 'T':
            third_party_tag = etree.SubElement(consignment_tag, "con1:thirdParty")
            etree.SubElement(third_party_tag, 'con1:thirdPartyIdCode').text = self.tnt_au_third_party_code[:15]
            self.tnt_au_add_address(third_party_tag, "con1:thirdPartyAddress", self.tnt_au_third_party_partner_id)

        package_list_tag = etree.SubElement(consignment_tag, "con1:packageLineList")
        for counter, package_line in enumerate(package_lines, start=1):
            self.manage_tnt_packages(package_line[0], package_list_tag, counter, package_line[1], pickings)

        if dangerous_goods_lines:
            self.tnt_au_add_dangerous_goods(consignment_tag, dangerous_goods_lines)

        if alert_address:
            alert_address_list_tag = etree.SubElement(consignment_tag, "con1:alertAddressList")
            alert_address_tag = etree.SubElement(alert_address_list_tag, "con1:AlertAddress")
            etree.SubElement(alert_address_tag, 'con1:alertType').text = self.tnt_au_alert_type
            etree.SubElement(alert_address_tag, 'con1:alertAddressType').text = self.tnt_au_alert_address_type
            etree.SubElement(alert_address_tag, 'con1:alertAddress').text = alert_address

        consignment_action_list = etree.SubElement(consignment_process, "con:consignmentActionList")
        etree.SubElement(consignment_action_list, 'con1:ConsignmentActionType').text = action_type
        etree.SubElement(consignment_process, 'con:senderCode').text = self.company_id.tnt_au_sender_code
        if action_type == 'GETLABEL':
            etree.SubElement(consignment_process, 'con:labelType').text = self.label_format
        return shipping_request

    def tnt_au_validate_address(self, pickings):
        """Validate the collection / delivery suburb and postcode and the service with TNT (GETROUTINGDATA)."""
        shipping_request = self.tnt_au_prepare_consignment_request(pickings, 'GETROUTINGDATA')
        _logger.info("Routing Request %s " % etree.tostring(shipping_request))
        try:
            response_body = requests.request(method="POST", url=self.company_id.tnt_shipment_au_api_url,
                                             headers={'Content-Type': "text/xml;  charset=utf-8",
                                                      'SOAPAction': 'http://tempuri.org/IConsignmentService/ProcessConsignmentRequest'},
                                             data=etree.tostring(shipping_request), timeout=60)
        except requests.exceptions.RequestException as e:
            raise ValidationError(_("Could not connect to TNT Australia: %s", e))
        _logger.info("Routing Response {}".format(response_body.content))
        if response_body.status_code not in [200, 201]:
            raise ValidationError(_("TNT Australia address validation failed: %s", response_body.text))
        response_data = Response(response_body.content).dict()
        result = response_data.get('Envelope', {}).get('Body', {}).get(
            'ProcessConsignmentRequestResponse', {}).get('ProcessConsignmentRequestResult') or {}
        request_error = result.get('Error') or {}
        if isinstance(request_error.get('Message'), str):
            raise ValidationError(_("TNT Australia: %s", request_error.get('Message')))
        routing_data = ((result.get('ConsignmentProcessResultList') or {}).get('ConsignmentProcessResult') or {}).get(
            'ConsignmentActionList') or {}
        routing_data = routing_data.get('anyType') or {}
        routing_errors = (routing_data.get('errors') or {}).get('ErrorResponse') if isinstance(
            routing_data.get('errors'), dict) else False
        if routing_errors:
            if isinstance(routing_errors, dict):
                routing_errors = [routing_errors]
            raise ValidationError(_("TNT Australia address validation failed:\n%s",
                                    "\n".join(str(error.get('Message')) for error in routing_errors)))
        if routing_data.get('Status') != 'SUCCESS':
            raise ValidationError(_("TNT Australia address validation failed: %s", response_data))
        if routing_data.get('IsServiceSupported') != 'true':
            raise ValidationError(_("TNT service %(service)s is not available between the collection and delivery "
                                    "address of %(picking)s.\nPlease choose another service (e.g. 75 - Overnight "
                                    "Express) on the sale order or the carrier.",
                                    service=pickings.sale_id.tnt_au_shipping_charge_id.tnt_au_rate_code or self.service_code,
                                    picking=pickings.name))
        message = _("TNT Australia address validated. Suburb: %(suburb)s, Postcode: %(postcode)s, Origin Depot: "
                    "%(origin)s, Gateway Depot: %(gateway)s, On-Forwarding Depot: %(forwarding)s, Bin: %(bin)s",
                    suburb=routing_data.get('Suburb'), postcode=routing_data.get('Postcode'),
                    origin=routing_data.get('OriginDepot'), gateway=routing_data.get('GatewayDepot'),
                    forwarding=routing_data.get('OnForwardingDepot'), bin=routing_data.get('BinNumber'))
        pickings.message_post(body=message)
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'success', 'message': message, 'sticky': False}}

    def tnt_au_send_shipping(self, pickings):
        """this method is used for generate request data for send all details to carrier"""
        response = []

        shipping_request = self.tnt_au_prepare_consignment_request(pickings, 'GETLABEL')
        _logger.info("Shipment Request %s " % etree.tostring(shipping_request))

        try:
            # api_url = f'{self.company_id.tnt_au_api_url}/webservices/conservice/ConsignmentService.svc'
            api_url = self.company_id.tnt_shipment_au_api_url
            headers = {
                'Content-Type': "text/xml;  charset=utf-8",
                'SOAPAction': 'http://tempuri.org/IConsignmentService/ProcessConsignmentRequest'
            }

            response_body = requests.request(method="POST", url=api_url, headers=headers,
                                             data=etree.tostring(shipping_request))
            _logger.info(
                ">>> sending Shipment request to {0} and get response {1}".format(api_url, response_body.content))
            if response_body.status_code in [200, 201]:
                api = Response(response_body.content)
                response_data = api.dict()
                _logger.info("Shipping Json Response::::%s" % response_data)
                request_error = response_data.get('Envelope').get('Body').get(
                    'ProcessConsignmentRequestResponse').get('ProcessConsignmentRequestResult').get('Error') or {}
                if isinstance(request_error.get('Message'), str):
                    raise ValidationError(_("TNT Australia: %s", request_error.get('Message')))
                common_response = response_data.get('Envelope').get('Body').get(
                    'ProcessConsignmentRequestResponse').get('ProcessConsignmentRequestResult').get(
                    'ConsignmentProcessResultList').get('ConsignmentProcessResult').get('ConsignmentActionList').get(
                    'anyType')
                tracking_number = response_data.get('Envelope').get('Body').get(
                    'ProcessConsignmentRequestResponse').get('ProcessConsignmentRequestResult').get(
                    'ConsignmentProcessResultList').get('ConsignmentProcessResult').get('ConsignmentNumber')
                if common_response.get('errors'):
                    check_error = common_response.get('errors').get('ErrorResponse')
                    error_ls = []
                    if isinstance(check_error, dict):
                        check_error = [check_error]
                    if check_error:
                        for error in check_error:
                            error_ls.append(error.get('Message'))
                        raise ValidationError("\n".join(str(error) for error in error_ls))
                label_datas = common_response.get('LabelPDF')

                label_binary_data = binascii.a2b_base64(str(label_datas))
                message = (_(
                    "Label Shipment created! %s") % (tracking_number))
                pickings.message_post(body=message, attachments=[
                    ('%s.%s' % (pickings.name, "pdf"), label_binary_data)])
                shipping_data = {
                    'exact_price': 0.0,
                    'tracking_number': tracking_number}
                response += [shipping_data]
                return response
            else:
                raise ValidationError(response_body.content)
        except Exception as e:
            raise ValidationError(e)

    def tnt_au_cancel_shipment(self, picking):
        raise ValidationError("Cancel API is not available")

    def tnt_au_get_tracking_link(self, pickings):
        return "https://www.tnt.com/express/en_au/site/shipping-tools/tracking.html"
