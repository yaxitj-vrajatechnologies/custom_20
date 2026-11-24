from odoo import fields, models, api
import io
import zipfile

from odoo.exceptions import ValidationError


class ExportMultipleInvoice(models.TransientModel):
    _name = "export.multiple.invoice.wizard"
    _description = "Export Multiple Invoice"

    invoice_ids = fields.Many2many(
        comodel_name='account.move',
        string='Invoices',
        domain="[('move_type', 'in', ['in_invoice', 'out_invoice'])]"
    )

    @api.model
    def default_get(self, fields):
        res = super(ExportMultipleInvoice, self).default_get(fields)
        active_ids = self.env.context.get('active_ids')
        invoices = self.env['account.move'].browse(active_ids)
        res['invoice_ids'] = [(6, 0, invoices.ids)]
        return res

    # Action to trigger the export of selected invoices
    def action_export_multiple_invoice(self):
        if self.invoice_ids:
            return {
                'type': 'ir.actions.act_url',
                'url': '/download_zip/%d' % self.id,
                'target': 'self',
                # 'close': True
            }
        else:
            raise ValidationError("Invoice Not Selected !!")


    def prepare_zip(self):
        """Render each selected invoice as PDF and return the ZIP content (bytes).
        Everything is done in memory, no files are written to disk."""
        self.ensure_one()
        if not self.invoice_ids:
            return None

        report = self.env['ir.actions.report']
        zip_buffer = io.BytesIO()
        no = 1  # counter used for naming draft invoices

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for invoice in self.invoice_ids:
                pdf_content, _report_type = report._render_qweb_pdf(
                    'account.account_invoices', [invoice.id])

                date = invoice.invoice_date or fields.Date.today()
                year = date.year
                month = date.strftime("%B")

                if invoice.move_type == 'in_invoice':
                    prefix, folder_name = 'Bill', f'Bill/{year}/{month}/'
                else:
                    prefix, folder_name = 'Invoice', f'Invoice/{year}/{month}/'
                draft_pdf_name = f'{prefix}_{date.strftime("%d_%m_%Y")}_{no}'
                no += 1

                # drafts have no number yet, so use a custom name
                if invoice.name and invoice.name != '/':
                    name = invoice.name
                else:
                    name = f'Draft_{draft_pdf_name}'

                invoice_pdf_name = name.replace('/', '_')
                zip_file.writestr(f'{folder_name}{invoice_pdf_name}.pdf', pdf_content)

        return zip_buffer.getvalue()