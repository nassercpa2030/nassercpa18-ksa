# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    ywt_joining_date = fields.Date(
        string='Joining Date',
        groups='hr.group_hr_user',
        tracking=True,
        copy=False,
        help='Date the employee joined the company. Used by HR Analytics for headcount, '
             'joiners, attrition and tenure. When empty, the first contract start date '
             '(or the employee creation date, depending on the HR Analytics settings) is used.',
    )
