from odoo import models, fields, api,_
import json
from datetime import datetime, timedelta, timezone
from requests import request
from odoo.exceptions import UserError, ValidationError
import logging
_logger = logging.getLogger(__name__)

class ResCompany(models.Model):
    _inherit = "res.company"


    dhl_url = fields.Char("API URL", help="API URL provided by DHL Parcel. i.e: https://api-gw.dhlparcel.nl",
                          default="https://api-gw.dhlparcel.nl")
    dhl_userid = fields.Char("User ID", copy=False, help="User ID provided by DHL Parcel.")
    dhl_key = fields.Char("Key", copy=False, help="Key provided by DHL Parcel.")
    dhl_account_number = fields.Char("Account Number", copy=False, help="Account number provided by DHL Parcel.")
    dhl_tracking_link = fields.Char(string="Tracking URL", help="For Shipment Tracking",default="https://my.dhlecommerce.nl/home/shipments/incoming")
    use_dhl_shipping_provider = fields.Boolean(copy=False, string="Are You Using DHL?",
                                               help="If you use DHL Parcel integration then set value to TRUE.",
                                               default=False)
    dhlparcel_package_key = fields.Selection(selection=[("business", "business"),
                                                        ("consumer", "consumer"),
                                                        ("parcelShop", "parcelShop")],
                                             string='DHL Parcel Package Key ', default='business')
    dhl_parcel_eori = fields.Char(string="EORI Number", copy=False,
                                  help="EORI number of your company (e.g. NL123456789). Required for DHL Parcel "
                                       "shipments that need customs (receiver outside the EU). Sent as "
                                       "shipper.taxReferences type EORI. Your company VAT (Tax ID) is sent "
                                       "as type VAT.")
    dhl_parcel_gb_vat = fields.Char(string="GB VAT Number", copy=False,
                                    help="Your UK VAT number (e.g. GB123456789). Only used for shipments to Great "
                                         "Britain (customsDeclaration.senderInboundVatNumber). Warning: DHL requires "
                                         "it for Parcel Connect shipments to GB.")
    dhl_parcel_access_token = fields.Char(string="Access Token", copy=False, readonly=True, groups="base.group_system",
                                          help="Bearer token from DHL Parcel (POST /authenticate/api-key). Filled by "
                                               "'Test Connection' and renewed by the scheduled action 'DHL Parcel: "
                                               "Refresh Access Token'. Do not edit. Valid about 15 minutes.")
    dhl_parcel_access_token_expiry = fields.Datetime(string="Access Token Expiry", copy=False, readonly=True,
                                                     help="When the current DHL Parcel access token expires. A new "
                                                          "token is requested automatically before this time.")
    dhl_parcel_refresh_token = fields.Char(string="Refresh Token", copy=False, readonly=True, groups="base.group_system",
                                           help="Token used to renew the access token without sending the API key "
                                                "(POST /authenticate/refresh-token). Valid about 7 days.")
    dhl_parcel_refresh_token_expiry = fields.Datetime(string="Refresh Token Expiry", copy=False, readonly=True,
                                                      help="When the refresh token expires. After that a new token "
                                                           "is requested with the User ID and Key.")

    def test_connection(self):
        self.ensure_one()
        self.dhl_parcel_generate_token()
        return {
            'effect': {
                'fadeout': 'slow',
                'message': "Yeah! Connection Tested successfully.",
                'img_url': '/web/static/img/smile.svg',
                'type': 'rainbow_man',
            }
        }

    def retrieve_all_capabilities(self):
        self.ensure_one()
        if not self.country_id:
            raise ValidationError(_("Set the Country on company '%s' (General Information tab) before "
                                    "'Get Product Key': it is sent as fromCountry.") % self.name)
        # only fromCountry: the products for all destinations are imported (e.g. EPL for NL, EPL-INT abroad)
        api_url = "{0}/capabilities/{1}".format(self.dhl_url or "https://api-gw.dhlparcel.nl",
                                                self.dhlparcel_package_key)
        params = {'fromCountry': self.country_id.code, 'accountNumber': self.dhl_account_number or False}
        params = {key: value for key, value in params.items() if value}
        header = {"Accept": "application/json", "Content-Type": "application/json",
                  "Authorization": "Bearer " + self.dhl_parcel_get_access_token()}
        product_key = self.env['dhl.parcel.product.key']

        try:
            response_body = request(method='GET', url=api_url, params=params, headers=header)
            if response_body.status_code in [200]:

                shipment_result = response_body.json()
                _logger.info("Received Shipment Response Data  : %s" % (shipment_result))
                if not shipment_result:
                    raise ValidationError(_("DHL Parcel returned no products for %s (from %s, account %s). "
                                            "Check the Country, Account Number and 'DHL Parcel Package Key' on "
                                            "this company, or ask DHL which products are enabled for your "
                                            "account.") % (response_body.url, params.get('fromCountry'),
                                                          params.get('accountNumber', '-')))
                for product_info in shipment_result:
                    dhl_parcel_key = product_info.get("product").get("key")
                    dhl_parcel_label = product_info.get("product").get("label")
                    if not product_key.sudo().search([('dhl_parcel_key', '=', '{}'.format(dhl_parcel_key))]):
                        product_key.sudo().create({'dhl_parcel_key': '{}'.format(dhl_parcel_key),
                                                   'dhl_parcel_label': '{}'.format(dhl_parcel_label)})
                return {
                    'effect': {
                        'fadeout': 'slow',
                        'message': "Yeah! Product Keys Successfully Imported.",
                        'img_url': '/web/static/img/smile.svg',
                        'type': 'rainbow_man',
                    }
                }
            else:
                raise ValidationError("Get Some Error In Response {}".format(response_body.text))
        except Exception as E:
            raise ValidationError(E)

    # ------------------------------------------------------------------
    # Access token: stored on the company, renewed by cron and on demand
    # ------------------------------------------------------------------
    def write(self, vals):
        if {'dhl_userid', 'dhl_key', 'dhl_url'} & set(vals) and not vals.get('dhl_parcel_access_token'):
            # credentials changed: never keep using a token of the old account
            vals = dict(vals, dhl_parcel_access_token=False, dhl_parcel_access_token_expiry=False,
                        dhl_parcel_refresh_token=False, dhl_parcel_refresh_token_expiry=False)
        return super().write(vals)

    def dhl_parcel_save_token(self, api_result):
        self.sudo().write({
            'dhl_parcel_access_token': api_result.get('accessToken'),
            'dhl_parcel_access_token_expiry': datetime.fromtimestamp(
                api_result.get('accessTokenExpiration'), timezone.utc).replace(tzinfo=None),
            'dhl_parcel_refresh_token': api_result.get('refreshToken'),
            'dhl_parcel_refresh_token_expiry': datetime.fromtimestamp(
                api_result.get('refreshTokenExpiration'), timezone.utc).replace(tzinfo=None),
        })
        return api_result.get('accessToken')

    def dhl_parcel_generate_token(self):
        self.ensure_one()
        self = self.sudo()  # dhl_key is restricted to administrators; shipments are validated by stock users
        if not self.dhl_userid or not self.dhl_key:
            raise ValidationError(_("Set the DHL Parcel User ID and Key in Settings > Companies > %s > "
                                    "DHL Configuration.") % self.name)
        api_key_url = (self.dhl_url or "https://api-gw.dhlparcel.nl") + "/authenticate/api-key"
        api_key_header = {"Accept": "application/json", "Content-Type": "application/json"}
        api_key_data = {'userId': self.dhl_userid, 'key': self.dhl_key}
        try:
            response_body = request(method='POST', url=api_key_url, data=json.dumps(api_key_data),
                                    headers=api_key_header)
        except Exception as e:
            raise ValidationError(_("Could not connect to DHL Parcel (%s): %s") % (api_key_url, e))
        if response_body.status_code != 200 or not response_body.json().get('accessToken'):
            raise ValidationError(_("DHL Parcel authentication failed (HTTP %s): %s. Check the API URL, User ID "
                                    "and Key in Settings > Companies > %s > DHL Configuration.")
                                  % (response_body.status_code, response_body.text, self.name))
        _logger.info("DHL Parcel access token generated for company %s" % self.name)
        return self.dhl_parcel_save_token(response_body.json())

    def dhl_parcel_refresh_access_token(self):
        self.ensure_one()
        company = self.sudo()
        if not company.dhl_parcel_refresh_token or not company.dhl_parcel_refresh_token_expiry \
                or company.dhl_parcel_refresh_token_expiry <= fields.Datetime.now() + timedelta(minutes=1):
            return self.dhl_parcel_generate_token()
        refresh_url = (self.dhl_url or "https://api-gw.dhlparcel.nl") + "/authenticate/refresh-token"
        refresh_header = {"Accept": "application/json", "Content-Type": "application/json"}
        try:
            response_body = request(method='POST', url=refresh_url,
                                    data=json.dumps({'refreshToken': company.dhl_parcel_refresh_token}),
                                    headers=refresh_header)
        except Exception as e:
            raise ValidationError(_("Could not connect to DHL Parcel (%s): %s") % (refresh_url, e))
        if response_body.status_code != 200 or not response_body.json().get('accessToken'):
            # refresh token rejected (expired/revoked): request a new one with the API key
            _logger.info("DHL Parcel refresh token rejected (HTTP %s), using API key" % response_body.status_code)
            return self.dhl_parcel_generate_token()
        return self.dhl_parcel_save_token(response_body.json())

    def dhl_parcel_get_access_token(self):
        """Stored token if still valid for at least 1 minute, otherwise a renewed one."""
        self.ensure_one()
        company = self.sudo()
        if company.dhl_parcel_access_token and company.dhl_parcel_access_token_expiry \
                and company.dhl_parcel_access_token_expiry > fields.Datetime.now() + timedelta(minutes=1):
            return company.dhl_parcel_access_token
        return self.dhl_parcel_refresh_access_token()

    @api.model
    def _cron_dhl_parcel_refresh_token(self):
        companies = self.sudo().search([('use_dhl_shipping_provider', '=', True), ('dhl_userid', '!=', False),
                                        ('dhl_key', '!=', False)])
        for company in companies:
            if company.dhl_parcel_access_token_expiry \
                    and company.dhl_parcel_access_token_expiry > fields.Datetime.now() + timedelta(minutes=5):
                continue
            try:
                company.dhl_parcel_refresh_access_token()
            except Exception as e:
                _logger.error("DHL Parcel token refresh failed for company %s: %s" % (company.name, e))
