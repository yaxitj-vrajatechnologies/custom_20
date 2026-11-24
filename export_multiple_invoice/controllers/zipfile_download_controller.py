from odoo import http
from odoo.http import request

class DownloadController(http.Controller):

    @http.route('/download_zip/<int:wizard_id>', type='http', auth='user')
    def download_zip(self, wizard_id, **kwargs):
        wizard_id = request.env['export.multiple.invoice.wizard'].browse(wizard_id)
        zip_content = wizard_id.prepare_zip()

        if not zip_content:
            return request.not_found()

        return request.make_response(
            zip_content,
            headers=[
                ('Content-Type', 'application/zip'),
                ('Content-Disposition', 'attachment; filename="invoices.zip"'),
            ]
        )