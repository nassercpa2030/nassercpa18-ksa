# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .ywt_hr_analytics_dashboard import (
    ATTRITION_BASES, COMPARISONS, PARAM_PREFIX, PERIODS, VIEWER_SCOPES,
    _parse_ids,
)

M2M_PARAMS = {
    'ywt_hr_attrition_excluded_reason_ids': 'attrition_excluded_reason_ids',
    'ywt_hr_cost_group_ids': 'cost_group_ids',
    'ywt_hr_bradford_leave_type_ids': 'bradford_leave_type_ids',
    'ywt_hr_liability_leave_type_ids': 'liability_leave_type_ids',
    'ywt_hr_tenure_band_ids': 'tenure_band_ids',
    'ywt_hr_age_band_ids': 'age_band_ids',
}


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    ywt_hr_default_period = fields.Selection(
        selection=[p for p in PERIODS if p[0] != 'custom'], string='Default Period',
        default='last_12_months', config_parameter=PARAM_PREFIX + 'default_period')
    ywt_hr_comparison_mode = fields.Selection(
        selection=COMPARISONS, string='Default Comparison', default='previous_period',
        config_parameter=PARAM_PREFIX + 'comparison_mode')
    ywt_hr_attrition_basis = fields.Selection(
        selection=ATTRITION_BASES, string='Attrition Basis', default='average_monthly',
        config_parameter=PARAM_PREFIX + 'attrition_basis')
    ywt_hr_attrition_excluded_reason_ids = fields.Many2many(
        'hr.departure.reason', 'ywt_hr_settings_excluded_reason_rel', 'config_id', 'reason_id',
        string='Reasons Excluded from Attrition')
    ywt_hr_join_date_source = fields.Selection(
        selection=[('contract', 'First Contract Start Date'), ('create', 'Employee Creation Date')],
        string='Joining Date Fallback', default='contract',
        config_parameter=PARAM_PREFIX + 'join_date_source')
    ywt_hr_include_student = fields.Boolean(
        string='Include Students', config_parameter=PARAM_PREFIX + 'include_student')
    ywt_hr_include_trainee = fields.Boolean(
        string='Include Trainees', config_parameter=PARAM_PREFIX + 'include_trainee')
    ywt_hr_include_contractor = fields.Boolean(
        string='Include Contractors', config_parameter=PARAM_PREFIX + 'include_contractor')
    ywt_hr_include_freelance = fields.Boolean(
        string='Include Freelancers', config_parameter=PARAM_PREFIX + 'include_freelance')
    ywt_hr_tenure_band_ids = fields.Many2many(
        'ywt.hr.analytics.band', 'ywt_hr_settings_tenure_band_rel', 'config_id', 'band_id',
        string='Tenure Bands', domain=[('band_type', '=', 'tenure')])
    ywt_hr_age_band_ids = fields.Many2many(
        'ywt.hr.analytics.band', 'ywt_hr_settings_age_band_rel', 'config_id', 'band_id',
        string='Age Bands', domain=[('band_type', '=', 'age')])
    ywt_hr_cost_overhead_pct = fields.Float(
        string='Employer Overhead (%)', config_parameter=PARAM_PREFIX + 'cost_overhead_pct')
    ywt_hr_cost_group_ids = fields.Many2many(
        'res.groups', 'ywt_hr_settings_cost_group_rel', 'config_id', 'group_id',
        string='Additional Groups Allowed to See Cost')
    ywt_hr_viewer_scope = fields.Selection(
        selection=VIEWER_SCOPES, string='Viewer Scope', default='all',
        config_parameter=PARAM_PREFIX + 'viewer_scope',
        help='Limits what Viewers without cost access see: all employees, the departments they manage, '
             'their direct and indirect reports, or both.')
    ywt_hr_exclude_sub_departments = fields.Boolean(
        string='Exclude Sub-Departments from Filter',
        config_parameter=PARAM_PREFIX + 'exclude_sub_departments')
    ywt_hr_bradford_leave_type_ids = fields.Many2many(
        'hr.leave.type', 'ywt_hr_settings_bradford_type_rel', 'config_id', 'leave_type_id',
        string='Bradford Factor Time Off Types')
    ywt_hr_risk_high_threshold = fields.Integer(
        string='High Risk Score', default=60, config_parameter=PARAM_PREFIX + 'risk_high_threshold')
    ywt_hr_risk_medium_threshold = fields.Integer(
        string='Medium Risk Score', default=35, config_parameter=PARAM_PREFIX + 'risk_medium_threshold')
    ywt_hr_alert_days = fields.Integer(
        string='Alert Horizon (days)', default=90, config_parameter=PARAM_PREFIX + 'alert_days')
    ywt_hr_liability_leave_type_ids = fields.Many2many(
        'hr.leave.type', 'ywt_hr_settings_liability_type_rel', 'config_id', 'leave_type_id',
        string='Leave Liability Time Off Types')
    ywt_hr_pay_gap_min_group = fields.Integer(
        string='Minimum Group Size', default=3, config_parameter=PARAM_PREFIX + 'pay_gap_min_group')
    ywt_hr_pay_gap_threshold = fields.Float(
        string='Pay Gap Alert Threshold (%)', default=5.0, config_parameter=PARAM_PREFIX + 'pay_gap_threshold')
    ywt_hr_cache_ttl = fields.Integer(
        string='Cache Duration (minutes)', default=5, config_parameter=PARAM_PREFIX + 'cache_ttl')
    ywt_hr_snapshot_months = fields.Integer(
        string='Months to Rebuild', default=12, config_parameter=PARAM_PREFIX + 'snapshot_months')

    @api.constrains('ywt_hr_cost_overhead_pct', 'ywt_hr_cache_ttl', 'ywt_hr_snapshot_months')
    def _check_ywt_hr_numbers(self):
        for settings in self:
            if settings.ywt_hr_cost_overhead_pct < 0:
                raise ValidationError(_("The employer overhead cannot be negative."))
            if not 1 <= settings.ywt_hr_cache_ttl <= 1440:
                raise ValidationError(_("The cache duration must be between 1 and 1440 minutes."))
            if settings.ywt_hr_snapshot_months and not 1 <= settings.ywt_hr_snapshot_months <= 60:
                raise ValidationError(_("The number of months to rebuild must be between 1 and 60."))

    @api.constrains('ywt_hr_risk_high_threshold', 'ywt_hr_risk_medium_threshold', 'ywt_hr_alert_days',
                    'ywt_hr_pay_gap_min_group', 'ywt_hr_pay_gap_threshold')
    def _check_ywt_hr_insights(self):
        for settings in self:
            if not 1 <= settings.ywt_hr_risk_medium_threshold < settings.ywt_hr_risk_high_threshold <= 100:
                raise ValidationError(_(
                    "Risk scores must satisfy 1 <= Medium < High <= 100."))
            if not 1 <= settings.ywt_hr_alert_days <= 365:
                raise ValidationError(_("The alert horizon must be between 1 and 365 days."))
            if not 1 <= settings.ywt_hr_pay_gap_min_group <= 50:
                raise ValidationError(_("The minimum group size must be between 1 and 50."))
            if not 0 < settings.ywt_hr_pay_gap_threshold <= 50:
                raise ValidationError(_("The pay gap alert threshold must be between 0 and 50%."))

    @api.model
    def get_values(self):
        res = super().get_values()
        params = self.env['ir.config_parameter'].sudo()
        for field_name, key in M2M_PARAMS.items():
            comodel = self.env[self._fields[field_name].comodel_name].sudo()
            ids = comodel.browse(_parse_ids(params.get_param(PARAM_PREFIX + key, ''))).exists().ids
            res[field_name] = [(6, 0, ids)]
        return res

    def set_values(self):
        super().set_values()
        params = self.env['ir.config_parameter'].sudo()
        for field_name, key in M2M_PARAMS.items():
            params.set_param(PARAM_PREFIX + key, ','.join(str(i) for i in self[field_name].ids))
        self.env['ywt.hr.analytics.dashboard'].ywt_clear_cache()

    def action_ywt_rebuild_snapshots(self):
        self.ensure_one()
        self.execute()
        count = self.env['ywt.hr.analytics.snapshot']._ywt_rebuild(months=self.ywt_hr_snapshot_months or 12)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("HR Analytics"),
                'message': _("%(count)s headcount snapshot lines rebuilt.", count=count),
                'type': 'success',
                'sticky': False,
            },
        }
