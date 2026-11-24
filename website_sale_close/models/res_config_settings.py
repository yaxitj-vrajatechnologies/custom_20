from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    is_ecommerce_open = fields.Boolean(
        related="website_id.is_ecommerce_open", readonly=False
    )
    ecommerce_close_start = fields.Datetime(
        related="website_id.ecommerce_close_start", readonly=False
    )
    ecommerce_close_end = fields.Datetime(
        related="website_id.ecommerce_close_end", readonly=False
    )
    ecommerce_close_allow_internal = fields.Boolean(
        related="website_id.ecommerce_close_allow_internal", readonly=False
    )
    text_closed_ecommerce = fields.Html(
        related="website_id.text_closed_ecommerce", readonly=False
    )
    ecommerce_closure_status = fields.Selection(
        related="website_id.ecommerce_closure_status"
    )
