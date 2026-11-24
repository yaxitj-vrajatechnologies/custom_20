from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class Website(models.Model):
    _inherit = "website"

    is_ecommerce_open = fields.Boolean(
        string="E-commerce Open",
        default=True,
        help="Manual switch. Uncheck to close the shop immediately, "
        "regardless of the scheduled period.",
    )
    ecommerce_close_start = fields.Datetime(
        string="Closed From",
        help="Start of the scheduled closure (shown in your user timezone). "
        "Leave empty to close from now until the end date.",
    )
    ecommerce_close_end = fields.Datetime(
        string="Closed Until",
        help="End of the scheduled closure (shown in your user timezone). "
        "The shop reopens automatically at this time. Leave empty to stay "
        "closed until you clear the dates. To go live earlier, set this to "
        "now or clear both dates.",
    )
    ecommerce_close_allow_internal = fields.Boolean(
        string="Internal Users Can Still Shop",
        default=False,
        help="If checked, logged-in internal users (employees) still see the "
        "normal shop during the closure, e.g. to test before go-live.",
    )
    text_closed_ecommerce = fields.Html(
        string="Closure Message",
        default="<p>Our online shop is temporarily closed. Please come back soon.</p>",
        translate=True,
        sanitize=True,
    )
    ecommerce_closure_status = fields.Selection(
        [
            ("open", "Open"),
            ("scheduled", "Open - closure scheduled"),
            ("closed", "Closed"),
        ],
        string="Shop Status",
        compute="_compute_ecommerce_closure_status",
    )

    @api.constrains("ecommerce_close_start", "ecommerce_close_end")
    def _check_ecommerce_close_dates(self):
        for website in self:
            start, end = website.ecommerce_close_start, website.ecommerce_close_end
            if start and end and end <= start:
                raise ValidationError(
                    _("The closure end date must be after the start date.")
                )

    def _is_in_ecommerce_closure_period(self):
        self.ensure_one()
        start, end = self.ecommerce_close_start, self.ecommerce_close_end
        if not start and not end:
            return False
        now = fields.Datetime.now()
        return (not start or now >= start) and (not end or now < end)

    def _is_ecommerce_closed(self):
        """Whether the shop is closed for the current user right now."""
        self.ensure_one()
        if self.ecommerce_close_allow_internal and self.env.user._is_internal():
            return False
        return not self.is_ecommerce_open or self._is_in_ecommerce_closure_period()

    @api.depends("is_ecommerce_open", "ecommerce_close_start", "ecommerce_close_end")
    def _compute_ecommerce_closure_status(self):
        now = fields.Datetime.now()
        for website in self:
            if not website.is_ecommerce_open or website._is_in_ecommerce_closure_period():
                website.ecommerce_closure_status = "closed"
            elif website.ecommerce_close_start and website.ecommerce_close_start > now:
                website.ecommerce_closure_status = "scheduled"
            else:
                website.ecommerce_closure_status = "open"
