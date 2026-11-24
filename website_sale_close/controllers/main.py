from odoo import _
from odoo.exceptions import UserError
from odoo.http import request, route
from odoo.tools import html2plaintext

from odoo.addons.website_sale.controllers.cart import Cart
from odoo.addons.website_sale.controllers.comparison import ProductComparison
from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.addons.website_sale.controllers.payment import PaymentPortal
from odoo.addons.website_sale.controllers.wishlist import ProductWishlist


def _website():
    # Odoo 20: the current website lives on the environment (request.website was removed)
    return request.env.website


def _is_open():
    return not _website()._is_ecommerce_closed()


def _closed_page():
    return request.render(
        "website_sale_close.closed_ecommerce",
        {"text_closed_ecommerce": _website().text_closed_ecommerce},
    )


def _raise_closed():
    """For JSON-RPC routes (add to cart, payment transaction...): show an error."""
    message = html2plaintext(_website().text_closed_ecommerce or "").strip()
    raise UserError(message or _("The online shop is currently closed."))


class WebsiteSaleClose(WebsiteSale):
    # ---- HTTP pages: render the closure page ----
    @route()
    def shop(self, *args, **kwargs):
        return super().shop(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def product(self, *args, **kwargs):
        return super().product(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def pricelist_change(self, *args, **kwargs):
        return super().pricelist_change(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def pricelist(self, *args, **kwargs):
        return super().pricelist(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def shop_checkout(self, *args, **kwargs):
        return super().shop_checkout(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def shop_address(self, *args, **kwargs):
        return super().shop_address(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def extra_info(self, *args, **kwargs):
        return super().extra_info(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def shop_payment(self, *args, **kwargs):
        return super().shop_payment(*args, **kwargs) if _is_open() else _closed_page()

    # ---- JSON-RPC routes: refuse with an error ----
    @route()
    def process_express_checkout(self, *args, **kwargs):
        if not _is_open():
            _raise_closed()
        return super().process_express_checkout(*args, **kwargs)

    # Note: /shop/payment/validate, /shop/confirmation and /shop/print are left
    # open on purpose, so a payment already in progress when the shop closes
    # can still finish and the customer sees their confirmation.


class CartClose(Cart):
    @route()
    def cart(self, *args, **kwargs):
        return super().cart(*args, **kwargs) if _is_open() else _closed_page()

    @route()
    def add_to_cart(self, *args, **kwargs):
        if not _is_open():
            _raise_closed()
        return super().add_to_cart(*args, **kwargs)

    @route()
    def quick_add(self, *args, **kwargs):
        if not _is_open():
            _raise_closed()
        return super().quick_add(*args, **kwargs)

    @route()
    def update_cart(self, *args, **kwargs):
        if not _is_open():
            _raise_closed()
        return super().update_cart(*args, **kwargs)


class PaymentPortalClose(PaymentPortal):
    @route()
    def shop_payment_transaction(self, *args, **kwargs):
        if not _is_open():
            _raise_closed()
        return super().shop_payment_transaction(*args, **kwargs)


# Odoo 20 merged the comparison and wishlist pages into website_sale,
# so close them too.
class ProductComparisonClose(ProductComparison):
    @route()
    def product_compare(self, *args, **kwargs):
        return super().product_compare(*args, **kwargs) if _is_open() else _closed_page()


class ProductWishlistClose(ProductWishlist):
    @route()
    def shop_wishlist(self, *args, **kwargs):
        return super().shop_wishlist(*args, **kwargs) if _is_open() else _closed_page()
