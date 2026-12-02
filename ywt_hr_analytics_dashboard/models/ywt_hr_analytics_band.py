# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

BAND_TYPES = [('tenure', 'Tenure'), ('age', 'Age')]


class YwtHrAnalyticsBand(models.Model):
    """A band limit in years, selected as a tag in the settings (e.g. 1, 3, 5, 10 for tenure)."""
    _name = 'ywt.hr.analytics.band'
    _description = 'YWT HR Analytics Band Limit'
    _order = 'band_type, value'

    band_type = fields.Selection(selection=BAND_TYPES, string='Band Type', required=True, default='tenure')
    value = fields.Integer(string='Years', required=True)
    name = fields.Char(string='Name', compute='_compute_name', store=True)

    _sql_constraints = [
        ('ywt_band_uniq', 'unique(band_type, value)', 'This band limit already exists.'),
    ]

    @api.depends('value')
    def _compute_name(self):
        for band in self:
            band.name = _("%s yrs", band.value)

    @api.constrains('value')
    def _check_value(self):
        for band in self:
            if not 1 <= band.value <= 100:
                raise ValidationError(_("A band limit must be between 1 and 100 years."))

    @api.model
    def name_create(self, name):
        """Typing "7" (or "7 years") in the tag field selects or creates the 7-year limit."""
        match = re.search(r'\d+', name or '')
        if not match:
            raise UserError(_("Type a number of years, for example 5."))
        band_type = self.env.context.get('default_band_type', 'tenure')
        value = int(match.group())
        band = self.search([('band_type', '=', band_type), ('value', '=', value)], limit=1)
        if not band:
            band = self.create({'band_type': band_type, 'value': value})
        return band.id, band.display_name
