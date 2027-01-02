from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    unified_700 = fields.Char(string='Unified Number (700)')
