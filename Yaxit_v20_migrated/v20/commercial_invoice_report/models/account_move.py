# -*- coding: utf-8 -*-

import base64
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side

from odoo import models, fields
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    report_excel_file = fields.Binary()
    report_excel_file_name = fields.Char()

    def action_generate_invoice_excel_report(self):

        def cm_to_character_width(cm):
            pixels_per_cm = 40
            character_width_in_pixels = 7
            character_width = (cm * pixels_per_cm) / character_width_in_pixels
            return character_width

        wb = openpyxl.Workbook()
        ws = wb.active
        header_font = Font(name='Calibri', bold=True, size=24)
        bold_font = Font(name='Calibri', bold=True)
        regular_font = Font(name='Calibri')
        double_border = Border(left=Side(style='double'),
                               right=Side(style='double'),
                               top=Side(style='double'),
                               bottom=Side(style='double'))

        ws.column_dimensions['A'].width = cm_to_character_width(7.51)
        ws.column_dimensions['B'].width = cm_to_character_width(4.08)
        ws.column_dimensions['C'].width = cm_to_character_width(1.73)
        ws.column_dimensions['D'].width = cm_to_character_width(1.60)
        ws.column_dimensions['E'].width = 0.1
        ws.column_dimensions['F'].width = cm_to_character_width(1.73)
        ws.column_dimensions['G'].width = cm_to_character_width(1.73)
        ws.column_dimensions['H'].width = cm_to_character_width(1.73)
        ws.column_dimensions['I'].width = cm_to_character_width(0.78)
        ws.column_dimensions['J'].width = cm_to_character_width(0.29)
        ws.column_dimensions['K'].width = cm_to_character_width(1.73)
        ws.column_dimensions['L'].width = cm_to_character_width(2.35)

        # dimension Report
        picking = self.invoice_line_ids and self.invoice_line_ids.sale_line_ids and self.invoice_line_ids.sale_line_ids.order_id.picking_ids

        if not picking:
            raise ValidationError(
                "No related delivery orders found for the selected invoice. Please ensure that the sales order has been confirmed and the delivery has been created.")

        sale_order = self.invoice_line_ids and self.invoice_line_ids.sale_line_ids and self.invoice_line_ids.sale_line_ids.order_id

        ws.merge_cells('A1:L1')
        ws['A1'] = "COMMERCIAL INVOICE"
        ws['A1'].font = header_font
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 30

        ws.merge_cells('A2:F3')
        ws['A2'] = f"Date: {self.invoice_date or ''}"
        ws['A2'].font = regular_font
        ws['A2'].alignment = Alignment(vertical='center')

        ws.merge_cells('G2:L3')
        ws['G2'] = f"Invoice No: {self.name},{sale_order.name or ''}"
        ws['G2'].font = regular_font
        ws['G2'].alignment = Alignment(vertical='center')

        company = self.company_id
        left_data = ["Exporter:", company.name, company.street,
                     f"{company.city}, {company.state_id.name if company.state_id else ''} {company.zip} {company.country_id.name if company.country_id else ''}",
                     f"Phone: {company.phone} Fax: ",
                     f"Contact Person: {company.partner_id.name if company.partner_id else ''}"]

        row_no = 4
        for left_row in left_data:
            ws.merge_cells(f'A{row_no}:F{row_no}')
            ws[f'A{row_no}'] = left_row
            ws[f'A{row_no}'].font = regular_font
            row_no += 1

        partner = self.partner_id
        right_data = ["Consignee:", partner.name, partner.street,
                      f"{partner.city}, {partner.state_id.name if partner.state_id else ''} {partner.zip} {partner.country_id.name if partner.country_id else ''}",
                      f"Phone: {partner.phone} Fax: ",
                      f"Contact Person: {partner.name}"]

        row_no = 4
        for right_row in right_data:
            ws.merge_cells(f'G{row_no}:L{row_no}')
            ws[f'G{row_no}'] = right_row
            ws[f'G{row_no}'].font = regular_font
            row_no += 1

        ws['A10'] = "Tax ID No (EIN)"
        ws['A10'].font = regular_font
        ws['A11'] = ""
        ws['A11'].font = regular_font

        ws.merge_cells('B10:D10')
        ws['B10'] = "Total Gross Weight"
        ws['B10'].font = regular_font
        ws.merge_cells('B11:D11')
        ws['B11'] = picking and picking.shipping_weight or ""
        ws['B11'].font = regular_font

        ws.merge_cells('E10:G11')
        ws['E10'] = "Transportation"
        ws['E10'].font = regular_font
        ws['E10'].alignment = Alignment(vertical='center')

        ws.merge_cells('H10:J11')
        ws['H10'] = "Final Destination"
        ws['H10'].font = regular_font
        ws['H10'].alignment = Alignment(vertical='center')

        ws['A12'] = "Terms of Sale"
        ws['A12'].font = regular_font
        ws['A13'] = self.invoice_payment_term_id.name
        ws['A13'].font = regular_font

        ws.merge_cells('B12:D12')
        ws['B12'] = "Total # of Pieces"
        ws['B12'].font = regular_font
        ws.merge_cells('B13:D13')
        ws['B13'] = sum(self.invoice_line_ids.mapped('quantity'))
        ws['B13'].font = regular_font
        ws['B13'].alignment = Alignment(horizontal='left')

        ws.merge_cells('E12:G13')
        ws['E12'] = "AWB/BL #"
        ws['E12'].font = regular_font
        ws['E12'].alignment = Alignment(vertical='center')

        ws.merge_cells('H12:J12')
        ws['H12'] = "Currency"
        ws['H12'].font = regular_font
        ws.merge_cells('H13:J13')
        ws['H13'] = f"{self.currency_id.name} {self.currency_id.symbol}"
        ws['H13'].font = regular_font

        ws.merge_cells('K10:L13')

        ws.merge_cells('A14:B14')
        ws['A14'] = "Commodity Description"
        ws['A14'].font = regular_font
        ws['A14'].alignment = Alignment(horizontal='center', vertical='center')

        ws.merge_cells('C14:D14')

        ws.merge_cells('F14:G14')
        ws['F14'] = "Country of Origin"
        ws['F14'].font = regular_font
        ws['F14'].alignment = Alignment(horizontal='center', vertical='center')

        ws['H14'] = "Qty"
        ws['H14'].font = regular_font
        ws['H14'].alignment = Alignment(horizontal='center', vertical='center')

        ws.merge_cells('I14:J14')
        ws['I14'] = "UOM"
        ws['I14'].font = regular_font
        ws['I14'].alignment = Alignment(horizontal='center', vertical='center')

        ws['K14'] = "Price"
        ws['K14'].font = regular_font
        ws['K14'].alignment = Alignment(horizontal='center', vertical='center')

        ws['L14'] = "Total Amount US $"
        ws['L14'].font = regular_font
        ws['L14'].alignment = Alignment(vertical='center', horizontal='center', wrap_text=True)

        lines_data = {}
        for line in self.invoice_line_ids:
            country = line.product_id.country_of_origin.name or 'N/A'
            lines_data.setdefault(country, {})
            lines_data[country].setdefault(line.product_id.name, {})
            lines_data[country][line.product_id.name].update({
                'qty': line.quantity + lines_data[country][line.product_id.name].get('qty', 0),
                'uom': line.product_uom_id.name if line.product_uom_id else '',
                'price': line.price_unit,
                'total': line.price_total + lines_data[country][line.product_id.name].get('total', 0)
            })

        row_no = 15

        ws.merge_cells(f'A{row_no}:B{row_no}')
        ws.merge_cells(f'C{row_no}:D{row_no}')
        ws.merge_cells(f'F{row_no}:G{row_no}')
        ws.merge_cells(f'I{row_no}:J{row_no}')

        row_no += 1

        for country, country_val in lines_data.items():
            for category_key, values in country_val.items():
                ws.merge_cells(f'A{row_no}:B{row_no}')
                ws[f'A{row_no}'] = category_key
                ws[f'A{row_no}'].font = regular_font

                ws.merge_cells(f'C{row_no}:D{row_no}')

                ws.merge_cells(f'F{row_no}:G{row_no}')
                ws[f'F{row_no}'] = country
                ws[f'F{row_no}'].font = bold_font

                ws[f'H{row_no}'] = values.get('qty')
                ws[f'H{row_no}'].font = regular_font
                ws[f'H{row_no}'].alignment = Alignment(horizontal='center')

                ws.merge_cells(f'I{row_no}:J{row_no}')
                ws[f'I{row_no}'] = values.get('uom')
                ws[f'I{row_no}'].font = regular_font

                ws[f'K{row_no}'] = self.currency_id.symbol + str(values.get('price'))
                ws[f'K{row_no}'].font = regular_font
                ws[f'K{row_no}'].alignment = Alignment(horizontal='right')

                ws[f'L{row_no}'] = self.currency_id.symbol + str(values.get('total'))
                ws[f'L{row_no}'].font = regular_font
                ws[f'L{row_no}'].alignment = Alignment(horizontal='center')

                # row_no += 1
                #
                # ws.merge_cells(f'A{row_no}:B{row_no}')
                # ws[f'A{row_no}'] = '60/40 Cotton Poly Blend'
                # ws[f'A{row_no}'].font = regular_font
                # ws[f'A{row_no}'].alignment = Alignment(vertical='center')
                # ws.row_dimensions[row_no].height = 25

                ws.merge_cells(f'C{row_no}:D{row_no}')
                ws.merge_cells(f'F{row_no}:G{row_no}')
                ws.merge_cells(f'I{row_no}:J{row_no}')

                row_no += 1

                ws.merge_cells(f'A{row_no}:B{row_no}')
                ws.merge_cells(f'C{row_no}:D{row_no}')
                ws.merge_cells(f'F{row_no}:G{row_no}')
                ws.merge_cells(f'I{row_no}:J{row_no}')

                row_no += 1

        ws.merge_cells(f'A{row_no}:B{row_no}')
        ws[f'A{row_no}'] = '<Number of Pallets information from Delivery Order> {}'.format(
            len(picking and picking.move_line_ids.mapped('result_package_id')) or 1)
        ws[f'A{row_no}'].font = regular_font

        ws.merge_cells(f'C{row_no}:D{row_no}')
        ws.merge_cells(f'F{row_no}:G{row_no}')
        ws.merge_cells(f'I{row_no}:J{row_no}')

        row_no += 3

        ws.merge_cells(f'A{row_no}:B{row_no}')
        ws[f'A{row_no}'] = '**See attachment with weights and dims**'
        ws[f'A{row_no}'].font = regular_font
        ws.row_dimensions[row_no].height = 30

        ws.merge_cells(f'C{row_no}:D{row_no}')
        ws.merge_cells(f'F{row_no}:G{row_no}')
        ws.merge_cells(f'I{row_no}:J{row_no}')

        row_no += 1

        ws.merge_cells(f'A{row_no}:G{row_no + 3}')
        ws[f'A{row_no}'] = 'These commodities, technologies, or softwares were exported from the United States in accordance with export administration regulations. Diversion contrary to United States law prohibited. We certify that this commercial invoice is true and correct.'
        ws[f'A{row_no}'].font = regular_font
        ws[f'A{row_no}'].alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)

        ws.merge_cells(f'H{row_no}:K{row_no}')
        ws[f'H{row_no}'] = 'Subtotal'
        ws[f'H{row_no}'].font = regular_font

        ws[f'L{row_no}'] = self.currency_id.symbol + str(self.amount_total)
        ws[f'L{row_no}'].font = regular_font

        row_no += 1
        ws.merge_cells(f'H{row_no}:K{row_no}')
        ws[f'H{row_no}'] = 'Freight Cost'
        ws[f'H{row_no}'].font = regular_font

        ws[f'L{row_no}'] = ''
        ws[f'L{row_no}'].font = regular_font

        row_no += 1
        ws.merge_cells(f'H{row_no}:K{row_no}')
        ws[f'H{row_no}'] = 'Insurance Cost'
        ws[f'H{row_no}'].font = regular_font

        ws[f'L{row_no}'] = ''
        ws[f'L{row_no}'].font = regular_font

        row_no += 1
        ws.merge_cells(f'H{row_no}:K{row_no}')
        ws[f'H{row_no}'] = 'Total Invoice Value'
        ws[f'H{row_no}'].font = regular_font

        ws[f'L{row_no}'] = self.currency_id.symbol + str(self.amount_total)
        ws[f'L{row_no}'].font = regular_font

        row_no += 1
        ws.merge_cells(f'A{row_no}:L{row_no}')
        ws[f'A{row_no}'] = "I/we hereby certify that the information on this invoice is true and correct and that the contents of this shipment are as stated above."
        ws[f'A{row_no}'].font = regular_font

        row_no += 1
        ws.merge_cells(f'A{row_no}:C{row_no + 1}')
        ws[f'A{row_no}'] = "Name"
        ws[f'A{row_no}'].font = regular_font

        ws.merge_cells(f'D{row_no}:I{row_no + 1}')
        ws[f'D{row_no}'] = "Signature"
        ws[f'D{row_no}'].font = regular_font

        ws.merge_cells(f'J{row_no}:L{row_no + 1}')
        ws[f'J{row_no}'] = "Date"
        ws[f'J{row_no}'].font = regular_font

        if picking:
            package_details = picking.move_line_ids.mapped('result_package_id')
            # Create a new sheet for the dimension report
            dimension_report_ws = wb.create_sheet(title="Dimension Report")

            # Define styles
            header_font = Font(name='Calibri', bold=True, size=12)
            bold_font = Font(name='Calibri', bold=True)
            regular_font = Font(name='Calibri')
            border = Border(left=Side(style='thin'),
                            right=Side(style='thin'),
                            top=Side(style='thin'),
                            bottom=Side(style='thin'))

            # Add title
            dimension_report_ws.merge_cells('A1:C1')
            dimension_report_ws['A1'] = "Packages"
            dimension_report_ws['A1'].font = header_font
            dimension_report_ws['A1'].alignment = Alignment(horizontal='center', vertical='center')

            # Add headers
            dimension_report_headers = ["Skid Details", "Wgt (in lbs.)", "Dims"]
            dimension_report_ws.append(dimension_report_headers)
            dimension_report_ws['A2'].font = bold_font
            dimension_report_ws['A2'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws['B2'].font = bold_font
            dimension_report_ws['B2'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws['C2'].font = bold_font
            dimension_report_ws['C2'].alignment = Alignment(horizontal='center', vertical='center')

            # Add the data for each package
            pack_number = 0
            total_weight = 0
            row_num = 3
            for package_detail in package_details:
                pack_number += 1
                sk_id = f'Skid {pack_number}'
                weight = package_detail.shipping_weight
                height = package_detail.package_type_id and package_detail.package_type_id.height or 0.0
                width = package_detail.package_type_id and package_detail.package_type_id.width or 0.0
                length = package_detail.package_type_id and package_detail.package_type_id.packaging_length or 0.0
                dims = f"{length}x{width}x{height}"
                total_weight += weight

                dimension_report_ws.append([sk_id, weight, dims])

                dimension_report_ws[f'A{row_num}'].border = border
                dimension_report_ws[f'A{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                dimension_report_ws[f'B{row_num}'].border = border
                dimension_report_ws[f'B{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                dimension_report_ws[f'C{row_num}'].border = border
                dimension_report_ws[f'C{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
                row_num += 1

            # Add a blank row
            dimension_report_ws.append(["", "", ""])
            row_num += 1

            # Add total rows with merged columns B and C
            dimension_report_ws[f'A{row_num}'] = "Total Skid"
            dimension_report_ws[f'A{row_num}'].font = bold_font
            dimension_report_ws[f'A{row_num}'].alignment = Alignment(horizontal='left', vertical='center')
            dimension_report_ws.merge_cells(f'B{row_num}:C{row_num}')
            dimension_report_ws[f'B{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'C{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'B{row_num}'] = pack_number
            dimension_report_ws[f'A{row_num}'].border = border
            dimension_report_ws[f'B{row_num}'].border = border

            row_num += 1
            dimension_report_ws[f'A{row_num}'] = "Total Weight"
            dimension_report_ws[f'A{row_num}'].font = bold_font
            dimension_report_ws[f'A{row_num}'].alignment = Alignment(horizontal='left', vertical='center')
            dimension_report_ws.merge_cells(f'B{row_num}:C{row_num}')
            dimension_report_ws[f'B{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'C{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'B{row_num}'] = f"{total_weight} lbs"
            dimension_report_ws[f'A{row_num}'].border = border
            dimension_report_ws[f'B{row_num}'].border = border

            row_num += 1
            dimension_report_ws[f'A{row_num}'] = "Total boxes"
            dimension_report_ws[f'A{row_num}'].font = bold_font
            dimension_report_ws[f'A{row_num}'].alignment = Alignment(horizontal='left', vertical='center')
            dimension_report_ws.merge_cells(f'B{row_num}:C{row_num}')
            dimension_report_ws[f'B{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'C{row_num}'].alignment = Alignment(horizontal='center', vertical='center')
            dimension_report_ws[f'B{row_num}'] = "CTNS"
            dimension_report_ws[f'A{row_num}'].border = border
            dimension_report_ws[f'B{row_num}'].border = border

            # Optional: Adjust column widths
            dimension_report_ws.column_dimensions['A'].width = 15
            dimension_report_ws.column_dimensions['B'].width = 15
            dimension_report_ws.column_dimensions['C'].width = 15

        output = BytesIO()
        wb.save(output)
        output.seek(0)
        self.write({
            'report_excel_file': base64.b64encode(output.getvalue()).decode(),
            'report_excel_file_name': 'Commercial_Invoice.xlsx',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/account.move/{self.id}/report_excel_file?filename_field=report_excel_file_name',
            'target': 'self',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
