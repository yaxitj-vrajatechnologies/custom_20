import requests
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    use_dhl_freight_sweden_shipping_provider = fields.Boolean(copy=False, string="Use DHL Freight Sweden Shipping Provider",
                                                       help="Enable to configure and use DHL Freight Sweden shipping methods for this company.",
                                                       default=False)
    dhl_freight_sweden_api_url = fields.Char(string="API URL", copy=False,default="https://test-api.freight-logistics.dhl.com")
    dhl_freight_sweden_client_key = fields.Char(string='Client Key', help="Client Key")
    dhl_freight_sweden_account_number = fields.Char(string='Agreement number', help="Enter an account number with a minimum of 6 digits.")

    # ── Customs
    dhl_freight_sweden_eori = fields.Char(
        string="EORI Number", size=20,
        help="EORI number of the exporter (max 20 characters), e.g. SE5561234567.\n"
             "Required when Customs Handling is used on a DHL Freight Sweden shipping method."
    )

    # ── Cash on delivery account
    dhl_freight_sweden_cod_bankgiro = fields.Char(
        string="COD Bankgiro Number", size=10,
        help="Bankgiro number where DHL pays collected COD amounts (digits only, max 10, Modulus-10 check).\n"
             "Fill in Bankgiro OR Plusgiro. Required for Cash on Delivery."
    )
    dhl_freight_sweden_cod_plusgiro = fields.Char(
        string="COD Plusgiro Number", size=10,
        help="Plusgiro number where DHL pays collected COD amounts (digits only, max 10, Modulus-10 check).\n"
             "Fill in Bankgiro OR Plusgiro. Required for Cash on Delivery."
    )

    # ── Agreement (negotiated) price
    dhl_freight_sweden_eid_username = fields.Char(
        string="myDHL Freight (e-ID) User Name",
        help="User name of your myDHL Freight account. Used only when 'Use Agreement (Negotiated) Price' "
             "is enabled on a shipping method, to get your agreement prices."
    )
    dhl_freight_sweden_eid_password = fields.Char(
        string="myDHL Freight (e-ID) Password",
        groups="base.group_system",
        help="Password of your myDHL Freight account. Only visible to administrators."
    )

    @api.constrains('dhl_freight_sweden_cod_bankgiro', 'dhl_freight_sweden_cod_plusgiro')
    def _check_dhl_freight_sweden_cod_account(self):
        """Bankgiro/Plusgiro must be digits only (max 10) and pass the Modulus-10 check (product manual 6.4)."""
        for company in self:
            for label, number in (("Bankgiro", company.dhl_freight_sweden_cod_bankgiro),
                                  ("Plusgiro", company.dhl_freight_sweden_cod_plusgiro)):
                if not number:
                    continue
                digits = number.strip()
                if not digits.isdigit() or len(digits) > 10 or not self._dhl_freight_sweden_modulus10(digits):
                    raise ValidationError(
                        "COD %s number '%s' is not valid: use digits only (max 10), without dash, and check the "
                        "number (Modulus-10 check failed)." % (label, number))

    def _dhl_freight_sweden_modulus10(self, digits):
        """Modulus-10 (Luhn) check used for Swedish Bankgiro and Plusgiro numbers."""
        total = 0
        for index, digit in enumerate(reversed(digits)):
            value = int(digit) * (2 if index % 2 else 1)
            total += value - 9 if value > 9 else value
        return total % 10 == 0

    # ── Fetch products from DHL API and sync to local models
    def action_dhl_freight_sweden_fetch_products(self):
        """
        Button action: call GET /productapi/v1/products and upsert results
        into dhl.freight.sweden.product + related payer/service records.
        """
        self.ensure_one()
        api_url = "{}/productapi/v1/products".format(
            self.dhl_freight_sweden_api_url.rstrip('/')
        )
        headers = {
            'accept': 'text/plain',
            'client-key': self.dhl_freight_sweden_client_key or '',
        }
        try:
            resp = requests.get(api_url, headers=headers, timeout=30)
        except Exception as e:
            raise ValidationError("Could not reach DHL API: %s" % e)

        if resp.status_code not in (200, 201):
            raise ValidationError("DHL API error %s:\n%s" % (resp.status_code, resp.text))

        products_data = resp.json()
        if not isinstance(products_data, list):
            raise ValidationError("Unexpected response format from DHL Products API.")

        Product = self.env['dhl.freight.sweden.product']
        PayerCode = self.env['dhl.freight.sweden.payer.code']
        AdditionalService = self.env['dhl.freight.sweden.additional.service']
        PackageCode = self.env['dhl.freight.sweden.package.type']

        synced = 0
        # 103 (DHL Service Point) is no longer excluded: service points and COD are supported on it now
        EXCLUDED_CODES = ['107', '502', '402', '104', '212', '205']
        for item in products_data:
            code = item.get('code') or ''
            if not code:
                continue
            # Skip excluded products
            if str(item.get('code', '')) in EXCLUDED_CODES:
                continue

            product = Product.search([('code', '=', code)], limit=1)
            vals = {
                'name': item.get('name') or code,
                'code': code,
                'description': item.get('description') or '',
                'short_name': item.get('shortName') or '',
                'is_domestic': item.get('isDomestic', False),
                'active': item.get('active', True),
                'transportation_mode': (item.get('transportationMode') or {}).get('name') or '',
            }
            if product:
                product.write(vals)
            else:
                product = Product.create(vals)

            # Sync payer codes / package codes / additional services: update existing records by code
            # (deleting and recreating them emptied 'Payer Code' and 'Package Type' on every shipping method)
            self.dhl_freight_sweden_sync_product_lines(PayerCode, product, [{
                'code': pc.get('code') or '',
                'name': pc.get('name') or pc.get('code') or '',
                'customs': pc.get('customs', False),
            } for pc in (item.get('payerCodes') or [])])
            self.dhl_freight_sweden_sync_product_lines(PackageCode, product, [{
                'code': pc.get('code') or '',
                'name': pc.get('name') or pc.get('code') or '',
            } for pc in (item.get('packageTypes') or [])])
            self.dhl_freight_sweden_sync_product_lines(AdditionalService, product, [{
                'code': svc.get('code') or '',
                'name': svc.get('name') or svc.get('code') or '',
                'service_type': svc.get('type') or '',
                'information': svc.get('information') or '',
                'is_hidden': svc.get('isHidden', False),
                'sort_order': svc.get('sortOrder') or 0,
            } for svc in (item.get('additionalServices') or []) if not svc.get('isHidden')])
            synced += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'DHL Freight Sweden',
                'message': 'Successfully synced products from DHL API.',
                'type': 'success',
                'sticky': False,
            }
        }
    def dhl_freight_sweden_sync_product_lines(self, model, product, values_list):
        """Create/update the lines of a DHL product by code and delete only the codes DHL no longer returns,
        so shipping methods keep their selected payer code and package type."""
        existing = model.search([('product_id', '=', product.id)])
        kept = model.browse()
        for values in values_list:
            record = existing.filtered(lambda r, code=values['code']: r.code == code)[:1]
            if record:
                record.write(values)
            else:
                record = model.create(dict(values, product_id=product.id))
            kept |= record
        (existing - kept).unlink()
