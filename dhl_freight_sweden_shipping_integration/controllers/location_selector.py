from odoo.http import request, route
from odoo.addons.website_sale_stock.controllers.location_selector import LocationSelector


class DhlFreightSwedenLocationSelector(LocationSelector):

    @route(type='jsonrpc')
    def website_sale_get_pickup_locations(self, delivery_method_id=None, country_id=None, **kwargs):
        if delivery_method_id:
            # Keep DHL-specific address arguments out of other providers' selectors.
            carrier = self.env['delivery.carrier'].browse(delivery_method_id)
            if carrier.delivery_type != 'dhl_freight_sweden_provider':
                kwargs.pop('dhl_sweden_city', None)
                kwargs.pop('dhl_sweden_street', None)
        else:
            kwargs.pop('dhl_sweden_city', None)
            kwargs.pop('dhl_sweden_street', None)
            order = request.cart
            if order and order.carrier_id.delivery_type == 'dhl_freight_sweden_provider':
                address = order.carrier_id.dhl_freight_sweden_get_recipient_address(
                    order.partner_shipping_id)
                postal = ''.join(str(kwargs.get('zip_code') or '').split()).upper()
                if (postal and postal == ''.join((address.zip or '').split()).upper()
                        and address.country_id == order.partner_shipping_id.country_id):
                    if address.city:
                        kwargs['dhl_sweden_city'] = address.city
                    street = ' '.join(filter(None, (address.street, address.street2)))
                    if street:
                        kwargs['dhl_sweden_street'] = street
        return super().website_sale_get_pickup_locations(
            delivery_method_id=delivery_method_id, country_id=country_id, **kwargs)
