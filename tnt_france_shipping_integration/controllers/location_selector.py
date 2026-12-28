from odoo.http import request, route

from odoo.addons.website_sale_stock.controllers.location_selector import LocationSelector

class TntFrLocationSelector(LocationSelector):

    @route()
    def website_sale_get_pickup_locations(self, delivery_method_id=None, country_id=None, **kwargs):
        """ Website checkout: TNT searches partner shops by zip code and city. Add the city of the delivery
            address of the cart, only when the searched zip code is the zip code of that address. """
        if not delivery_method_id:
            kwargs.pop('tnt_fr_city', None)
            order_sudo = request.cart
            if order_sudo and order_sudo.carrier_id.delivery_type == 'tnt_fr':
                address = order_sudo.partner_shipping_id
                zip_code = (kwargs.get('zip_code') or '').replace(' ', '')
                if address.city and zip_code and zip_code == (address.zip or '').replace(' ', ''):
                    kwargs['tnt_fr_city'] = address.city
        return super().website_sale_get_pickup_locations(
            delivery_method_id=delivery_method_id, country_id=country_id, **kwargs)
