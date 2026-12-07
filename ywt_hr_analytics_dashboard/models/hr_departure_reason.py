# -*- coding: utf-8 -*-
from odoo import fields, models


class HrDepartureReason(models.Model):
    _inherit = 'hr.departure.reason'

    ywt_attrition_type = fields.Selection(
        selection=[
            ('voluntary', 'Voluntary'),
            ('involuntary', 'Involuntary'),
            ('other', 'Other'),
        ],
        string='Attrition Type',
        default='voluntary',
        required=True,
        help='Used by HR Analytics to split attrition between voluntary and involuntary departures.',
    )
