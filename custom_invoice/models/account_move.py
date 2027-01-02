import base64

from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    custom_qr_str = fields.Char(compute='_compute_custom_qr_str')

    def _compute_custom_qr_str(self):
        """ZATCA phase 1 TLV; prefers the official l10n_sa value."""
        for move in self:
            official = 'l10n_sa_qr_code_str' in move._fields and move.l10n_sa_qr_code_str
            company = move.company_id
            if official or move.state != 'posted' or not move.is_sale_document() or not company.vat:
                move.custom_qr_str = official or False
                continue
            stamp = fields.Datetime.to_datetime(move.invoice_date).strftime('%Y-%m-%dT%H:%M:%SZ')
            values = [company.name, company.vat, stamp,
                      '%.2f' % move.amount_total, '%.2f' % move.amount_tax]
            data = b''
            for tag, value in enumerate(values, 1):
                raw = value.encode()[:255]
                data += bytes([tag, len(raw)]) + raw
            move.custom_qr_str = base64.b64encode(data).decode()
