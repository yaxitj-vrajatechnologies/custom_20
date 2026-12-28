from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError
import xml.etree.ElementTree as etree
import requests
import logging
_logger = logging.getLogger("TNT")

from odoo.addons.tnt_france_shipping_integration.models.tnt_response import Response
from odoo.addons.tnt_france_shipping_integration.models.product_template import TNT_FR_HAZARDOUS_MATERIALS



class StockPicking(models.Model):
    _inherit = 'stock.picking'

    pickup_number = fields.Char(string="Pickup Number",copy=False)
    tnt_shipping_service_ids = fields.One2many("tnt.shipping.service", "picking_id", string="TNT Service Matrix", copy=False)
    tnt_shipping_service_id = fields.Many2one("tnt.shipping.service", string="TNT Service")

    tnt_fr_currency_id = fields.Many2one('res.currency', compute='_compute_tnt_fr_currency_id',
                                         string="TNT Currency")
    tnt_fr_cod_amount = fields.Monetary(
        string="COD Amount", currency_field='tnt_fr_currency_id', copy=False,
        help="Amount TNT collects from the recipient for THIS delivery order (tax included, max 10 000 EUR).\n"
             "Left at 0, it is filled with the value of the products of this delivery order when the shipment "
             "is created; a value you enter is never overwritten.\n"
             "Backorders start at 0 and get their own amount, so the customer is not charged twice.\n"
             "Used only when 'Cash on Delivery' is enabled on the shipping method. Sent in EUR.")
    tnt_fr_insured_value = fields.Monetary(
        string="Insured Value", currency_field='tnt_fr_currency_id', copy=False,
        help="Value to insure for THIS delivery order (from 1 to 25 000 EUR for goods).\n"
             "Left at 0, it is filled with the value of the products of this delivery order when the shipment "
             "is created; a value you enter is never overwritten.\n"
             "With several packages, it is split over the packages in proportion to their content value.\n"
             "Used only when 'Insure Shipments' is enabled on the shipping method. Sent in EUR.\n"
             "Warning: TNT invoices the insurance on top of the transport cost.")
    tnt_fr_hazardous_material = fields.Selection(
        TNT_FR_HAZARDOUS_MATERIALS, string="Dangerous Goods", copy=False,
        help="Type of dangerous goods declared to TNT for THIS delivery order (one type per shipment).\n"
             "Left empty, it is filled from the 'TNT Dangerous Goods' type of the products when the shipment "
             "is created; a value you choose is never overwritten.\n"
             "Used only when 'Dangerous Goods' is enabled on the shipping method. Your TNT account must be "
             "authorised for this type. Insurance is not allowed with dangerous goods.")
    tnt_fr_carrier_cod = fields.Boolean(related='carrier_id.tnt_fr_cod', string="TNT Carrier COD")
    tnt_fr_carrier_insurance = fields.Boolean(related='carrier_id.tnt_fr_insurance', string="TNT Carrier Insurance")
    tnt_fr_carrier_dangerous_goods = fields.Boolean(related='carrier_id.tnt_fr_dangerous_goods',
                                                    string="TNT Carrier Dangerous Goods")
    tnt_fr_carrier_validate_address = fields.Boolean(related='carrier_id.tnt_fr_validate_address',
                                                     string="TNT Carrier Validate Address")

    @api.depends('sale_id.currency_id', 'company_id.currency_id')
    def _compute_tnt_fr_currency_id(self):
        for picking in self:
            picking.tnt_fr_currency_id = picking.sale_id.currency_id or picking.company_id.currency_id

    def tnt_fr_get_pickup_point(self):
        """ TNT pickup point of this delivery order, read from its own delivery address (the point can be
            changed on the delivery order). Empty dict for a normal address.
            return: pickup_location_data of the address, with 'id' and 'tnt_fr_point_type' always set """
        self.ensure_one()
        pickup_carrier = self.partner_id.pickup_delivery_method_id
        if pickup_carrier.delivery_type != 'tnt_fr':
            return {}
        data = self.partner_id.pickup_location_data
        data = data if isinstance(data, dict) else {}
        return dict(data, id=data.get('id') or '',
                    tnt_fr_point_type=data.get('tnt_fr_point_type') or pickup_carrier.tnt_fr_pickup_type)

    def tnt_fr_get_goods_value(self):
        """ Value (tax included) of the products of this delivery order only """
        self.ensure_one()
        if self.move_line_ids:
            return sum(self.move_line_ids.filtered(lambda line: line.product_id.type == 'consu').mapped('sale_price'))
        value = 0.0
        for move in self.move_ids.filtered(lambda move: move.product_id.type == 'consu'):
            if move.sale_line_id:
                value += move.sale_line_id.price_reduce_taxinc * move.product_uom_qty
            else:
                value += move.product_id.list_price * move.product_qty
        return value

    def tnt_fr_fill_amounts(self):
        """ Fill the empty TNT amounts / dangerous goods type of this delivery order (never overwrites) """
        for picking in self.filtered(lambda picking: picking.delivery_type == 'tnt_fr'):
            carrier = picking.carrier_id
            goods_value = picking.tnt_fr_get_goods_value()
            vals = {}
            if carrier.tnt_fr_cod and not picking.tnt_fr_cod_amount:
                vals['tnt_fr_cod_amount'] = goods_value
            if carrier.tnt_fr_insurance and not picking.tnt_fr_insured_value:
                vals['tnt_fr_insured_value'] = goods_value
            if carrier.tnt_fr_dangerous_goods and not picking.tnt_fr_hazardous_material:
                hazardous_types = set(picking.move_line_ids.product_id.mapped('tnt_fr_hazardous_material')) - {False}
                if len(hazardous_types) == 1:
                    vals['tnt_fr_hazardous_material'] = hazardous_types.pop()
            if vals:
                picking.write(vals)

    def action_tnt_fr_validate_address(self):
        """ Address validation: check the zip code / city of the sender and of the recipient (citiesGuide) """
        self.ensure_one()
        if self.carrier_id.delivery_type != 'tnt_fr':
            raise UserError(_("Set a TNT France shipping method on delivery order %s first.") % self.name)
        for address in (self.picking_type_id.warehouse_id.partner_id, self.partner_id):
            self.carrier_id.tnt_fr_check_zip_city(address)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'title': _("TNT address validation"),
                       'message': _("The zip code and city of the sender and of the recipient are known by TNT."),
                       'type': 'success', 'sticky': False},
        }

    def get_service(self):
        """This Method Is Used For Get Service Based On Sender And Receiver zip,city"""
        order = self
        # Shipper and Recipient Address
        sender_address = order.picking_type_id.warehouse_id.partner_id
        recipient_address = order.partner_id
        #check sender Address
        if not sender_address.zip or not sender_address.city :
            raise ValidationError("Please Define Proper City or Zip of Sender Address!")
        # check Receiver Address
        if not recipient_address.zip or not recipient_address.city:
            raise ValidationError("Please Define Proper City or Zip of Recipient Address!")


        envelope_root = etree.Element("soapenv:Envelope")
        envelope_root.attrib['xmlns:soapenv'] = "http://schemas.xmlsoap.org/soap/envelope/"
        envelope_root.attrib['xmlns:cxf'] = "http://cxf.ws.app.tnt.fr/"

        header_root = etree.SubElement(envelope_root, 'soapenv:Header')
        security_node = etree.SubElement(header_root, "wsse:Security")
        security_node.attrib['soapenv:mustUnderstand'] = "1"
        security_node.attrib['xmlns:wsse'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"

        username_token = etree.SubElement(security_node, 'wsse:UsernameToken')
        etree.SubElement(username_token, 'wsse:Username').text = "{}".format(self.company_id.tnt_userid)
        password = etree.SubElement(username_token, "wsse:Password")
        password.attrib['Type'] = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText"
        password.text = "{}".format(self.company_id.tnt_password)

        body_tag = etree.SubElement(envelope_root, 'soapenv:Body')
        feasibility_tag = etree.SubElement(body_tag, 'cxf:feasibility')
        parameters = etree.SubElement(feasibility_tag, 'parameters')
        etree.SubElement(parameters, 'accountNumber').text = "{}".format(self.company_id.tnt_account_number)

        receiver_node = etree.SubElement(parameters, 'receiver')
        etree.SubElement(receiver_node, 'city').text = "{}".format(recipient_address.city) or ''
        pickup_point = self.tnt_fr_get_pickup_point()
        if pickup_point:
            # services available to a partner shop (DROPOFFPOINT) or a TNT depot (DEPOT)
            etree.SubElement(receiver_node, 'type').text = pickup_point['tnt_fr_point_type']
        etree.SubElement(receiver_node, 'zipCode').text = "{}".format(recipient_address.zip) or ''

        sender_node = etree.SubElement(parameters, 'sender')
        etree.SubElement(sender_node, 'city').text = "{}".format(sender_address.city) or ''
        etree.SubElement(sender_node, 'zipCode').text = "{}".format(sender_address.zip) or ''

        etree.SubElement(parameters, 'shippingDate').text = self.scheduled_date.strftime("%Y-%m-%d")
        request_data = etree.tostring(envelope_root)
        _logger.info("Get Shipping Service:::: %s" % request_data)
        try:
            api_url = self.company_id.tnt_api_url
            headers = {
                'SOAPAction': '',
                'Content-Type': 'text/xml; charset="utf-8"'
            }
            _logger.info("sending POST request api url:::: {}".format(api_url))
            response_data = requests.post(url=api_url, data=request_data, headers=headers)
            if response_data.status_code in [200, 201]:
                api = Response(response_data.content)
                response_data = api.dict()
                if response_data.get('Envelope').get('Body').get('feasibilityResponse') == None:
                    raise ValidationError("Feasibility Service Not Found In Response")
                tnt_shipping_service_obj = self.env['tnt.shipping.service']
                existing_records = tnt_shipping_service_obj.search(
                    [('picking_id', '=', order and order.id)])
                existing_records.sudo().unlink()
                if response_data:
                    services = response_data.get('Envelope') and response_data.get('Envelope').get('Body') and\
                                response_data.get('Envelope').get('Body').get('feasibilityResponse') and\
                                response_data.get('Envelope').get('Body').get('feasibilityResponse').get('Service')
                    if isinstance(services, dict):
                        services = [services]
                    for service in services:
                        service_id = tnt_shipping_service_obj.sudo().create(
                            {'service_code': "%s" % (service.get('serviceCode')),
                             'service_label': "%s" % (service.get('serviceLabel')),
                             'shipping_date': service.get('shippingDate'),
                             'due_date': service.get('dueDate'),
                             'saturday_delivery': service.get('saturdayDelivery') == '1',
                             'insurance': service.get('insurance') == '1',
                             'picking_id': self.id})
                else:
                    raise ValidationError("Service Not Found For This Address! %s " % (response_data))
            else:
                raise ValidationError((response_data.text))

        except Exception as e:
            raise ValidationError(e)
