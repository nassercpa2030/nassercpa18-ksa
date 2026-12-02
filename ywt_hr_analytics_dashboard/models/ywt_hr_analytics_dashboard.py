# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
import json
import logging
import time
from collections import defaultdict
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

_logger = logging.getLogger(__name__)

PARAM_PREFIX = 'ywt_hr_analytics_dashboard.'
GROUP_USER = 'ywt_hr_analytics_dashboard.group_ywt_hr_analytics_user'
GROUP_COST = 'ywt_hr_analytics_dashboard.group_ywt_hr_analytics_cost'
GROUP_MANAGER = 'ywt_hr_analytics_dashboard.group_ywt_hr_analytics_manager'

# Odoo version specific view type name for list views.
LIST_VIEW = 'list'

DEFAULT_TENURE_BANDS = '1,3,5,10'
DEFAULT_AGE_BANDS = '25,35,45,55'
CORE_EMPLOYEE_TYPES = ('employee', 'worker')
OPTIONAL_EMPLOYEE_TYPES = ('student', 'trainee', 'contractor', 'freelance')
MAX_TREND_MONTHS = 36
TOP_LIMIT = 10
PENDING_LEAVE_STATES = ('confirm', 'validate1')

PERIODS = [
    ('this_month', 'This Month'),
    ('last_month', 'Last Month'),
    ('this_quarter', 'This Quarter'),
    ('last_3_months', 'Last 3 Months'),
    ('last_6_months', 'Last 6 Months'),
    ('last_12_months', 'Last 12 Months'),
    ('this_year', 'This Year'),
    ('last_year', 'Last Year'),
    ('custom', 'Custom Range'),
]
COMPARISONS = [
    ('previous_period', 'Previous Period'),
    ('previous_year', 'Same Period Last Year'),
    ('none', 'No Comparison'),
]
VIEWER_SCOPES = [
    ('all', 'All Employees'),
    ('departments', 'Managed Departments'),
    ('team', 'Direct and Indirect Reports'),
    ('departments_team', 'Managed Departments and Reports'),
]
ATTRITION_BASES = [
    ('average_monthly', 'Average Monthly Headcount'),
    ('average', 'Average of Opening and Closing Headcount'),
    ('opening', 'Opening Headcount'),
    ('closing', 'Closing Headcount'),
]

# KPI sentiment: 1 = higher is better, -1 = lower is better, 0 = neutral.
KPI_DIRECTIONS = {
    'headcount': 0,
    'joiners': 0,
    'leavers': -1,
    'attrition_rate': -1,
    'annualized_attrition': -1,
    'retention_rate': 1,
    'avg_tenure': 1,
    'early_attrition': -1,
    'leave_days': -1,
    'absence_rate': -1,
    'monthly_cost': 0,
    'avg_cost': 0,
}

# In-process cache of computed dashboards: {key: (timestamp, payload)}.
_DASHBOARD_CACHE = {}
_CACHE_MAX_ENTRIES = 256


def _parse_ids(value):
    ids = []
    for part in (value or '').split(','):
        part = part.strip()
        if part.isdigit():
            ids.append(int(part))
    return ids


def _parse_bands(value, default):
    """Parse a comma separated list of strictly increasing positive integers."""
    try:
        bands = [int(part) for part in (value or '').split(',') if part.strip()]
    except ValueError:
        bands = []
    if not bands or any(b <= 0 for b in bands) or bands != sorted(set(bands)):
        bands = [int(part) for part in default.split(',')]
    return bands


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


class YwtHrAnalyticsDashboard(models.AbstractModel):
    _name = 'ywt.hr.analytics.dashboard'
    _description = 'YWT HR Analytics Dashboard Engine'

    # ------------------------------------------------------------------
    # Odoo version specific data access (18.0: hr_contract on hr.employee)
    # ------------------------------------------------------------------
    @api.model
    def _ywt_employee_base_sql(self, join_source):
        """SQL returning one row per employee with the attributes used by the analytics."""
        if join_source == 'create':
            auto_join = "e.create_date::date"
        else:
            auto_join = "COALESCE(e.first_contract_date, e.create_date::date)"
        return """
            SELECT e.id AS employee_id,
                   e.company_id,
                   e.department_id,
                   e.job_id,
                   e.parent_id,
                   COALESCE(e.employee_type, 'employee') AS employee_type,
                   e.gender,
                   e.birthday,
                   e.active,
                   COALESCE(e.ywt_joining_date, {auto_join}) AS join_date,
                   e.departure_date,
                   e.departure_reason_id
              FROM hr_employee e
        """.format(auto_join=auto_join)

    @api.model
    def _ywt_wage_sql(self, date_expr):
        """Lateral sub-query returning the monthly wage of employee ``e`` at ``date_expr``."""
        return """
            SELECT c.wage
              FROM hr_contract c
             WHERE c.employee_id = e.employee_id
               AND c.active
               AND c.state IN ('open', 'close')
               AND (c.state = 'open' OR c.date_end IS NOT NULL)
               AND c.date_start <= {d}
               AND (c.date_end IS NULL OR c.date_end >= {d})
             ORDER BY c.date_start DESC, c.id DESC
             LIMIT 1
        """.format(d=date_expr)

    @api.model
    def _ywt_requires_allocation_sql(self):
        return "t.requires_allocation = 'yes'"

    @api.model
    def _ywt_gender_field(self):
        return 'hr.employee', 'gender'

    @api.model
    def _ywt_user_group_ids(self):
        return self.env.user.groups_id.ids

    # ------------------------------------------------------------------
    # Configuration & access
    # ------------------------------------------------------------------
    @api.model
    def _ywt_get_config(self):
        ICP = self.env['ir.config_parameter'].sudo()

        def get(key, default=False):
            return ICP.get_param(PARAM_PREFIX + key, default)

        def get_number(key, default, cast):
            try:
                return cast(get(key, default) or default)
            except (TypeError, ValueError):
                return default

        employee_types = list(CORE_EMPLOYEE_TYPES)
        employee_types += [t for t in OPTIONAL_EMPLOYEE_TYPES if get('include_%s' % t)]
        period = get('default_period', 'last_12_months')
        comparison = get('comparison_mode', 'previous_period')
        basis = get('attrition_basis', 'average_monthly')
        join_source = get('join_date_source', 'contract')
        viewer_scope = get('viewer_scope', 'all')
        return {
            'default_period': period if period in dict(PERIODS) and period != 'custom' else 'last_12_months',
            'comparison_mode': comparison if comparison in dict(COMPARISONS) else 'previous_period',
            'attrition_basis': basis if basis in dict(ATTRITION_BASES) else 'average_monthly',
            'excluded_reason_ids': _parse_ids(get('attrition_excluded_reason_ids', '')),
            'join_source': join_source if join_source in ('contract', 'create') else 'contract',
            'employee_types': employee_types,
            'tenure_bands': self._ywt_band_values('tenure', get('tenure_band_ids', ''), DEFAULT_TENURE_BANDS),
            'age_bands': self._ywt_band_values('age', get('age_band_ids', ''), DEFAULT_AGE_BANDS),
            'overhead_pct': get_number('cost_overhead_pct', 0.0, float),
            'cost_group_ids': _parse_ids(get('cost_group_ids', '')),
            'viewer_scope': viewer_scope if viewer_scope in dict(VIEWER_SCOPES) else 'all',
            'exclude_sub_departments': bool(get('exclude_sub_departments')),
            'bradford_type_ids': _parse_ids(get('bradford_leave_type_ids', '')),
            'cache_ttl': max(get_number('cache_ttl', 5, int), 1),
        }

    @api.model
    def _ywt_band_values(self, band_type, band_ids, default):
        """Sorted band limits (years) selected as tags in the settings, or the default limits."""
        bands = self.env['ywt.hr.analytics.band'].sudo().browse(_parse_ids(band_ids)).exists()
        values = sorted(set(bands.filtered(lambda b: b.band_type == band_type).mapped('value')))
        return values or _parse_bands(default, default)

    @api.model
    def _ywt_check_access(self):
        if not self.env.user.has_group(GROUP_USER):
            raise AccessError(_("You are not allowed to access the HR Analytics Dashboard."))

    @api.model
    def _ywt_is_admin(self):
        return self.env.user.has_group(GROUP_MANAGER)

    @api.model
    def _ywt_can_see_cost(self, config=None):
        if self.env.user.has_group(GROUP_COST):
            return True
        config = config or self._ywt_get_config()
        return bool(set(config['cost_group_ids']) & set(self._ywt_user_group_ids()))

    @api.model
    def _ywt_department_scope(self, requested_ids, config, can_see_cost):
        """Return (department ids or None for all, viewer scope or None).

        The department ids are the (expanded) department filter. The viewer scope limits Viewers without
        cost access to the departments they manage and/or their direct and indirect reports:
        ``{'department_ids': set, 'employee_ids': set}``.
        """
        Department = self.env['hr.department'].sudo().with_context(active_test=False)
        department_ids = None
        if requested_ids:
            departments = Department.browse([int(i) for i in requested_ids]).exists()
            if config['exclude_sub_departments']:
                department_ids = set(departments.ids)
            else:
                department_ids = set(Department.search([('id', 'child_of', departments.ids)]).ids)
        mode = config['viewer_scope']
        if mode == 'all' or can_see_cost or self._ywt_is_admin():
            return department_ids, None
        scope = {'department_ids': set(), 'employee_ids': set()}
        if mode in ('departments', 'departments_team'):
            managed = Department.search([('manager_id.user_id', '=', self.env.uid)])
            if managed:
                scope['department_ids'] = set(Department.search([('id', 'child_of', managed.ids)]).ids)
        if mode in ('team', 'departments_team'):
            Employee = self.env['hr.employee'].sudo().with_context(active_test=False)
            managers = Employee.search([('user_id', '=', self.env.uid)])
            if managers:
                reports = Employee.search([('id', 'child_of', managers.ids)]) - managers
                scope['employee_ids'] = set(reports.ids)
        return department_ids, scope

    # ------------------------------------------------------------------
    # Periods
    # ------------------------------------------------------------------
    @api.model
    def _ywt_resolve_period(self, period, date_from=None, date_to=None):
        today = fields.Date.context_today(self)
        month_start = today.replace(day=1)
        if period == 'this_month':
            return month_start, today
        if period == 'last_month':
            end = month_start - timedelta(days=1)
            return end.replace(day=1), end
        if period == 'this_quarter':
            return date(today.year, 3 * ((today.month - 1) // 3) + 1, 1), today
        if period == 'last_3_months':
            return month_start - relativedelta(months=2), today
        if period == 'last_6_months':
            return month_start - relativedelta(months=5), today
        if period == 'this_year':
            return date(today.year, 1, 1), today
        if period == 'last_year':
            return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
        if period == 'custom':
            start = fields.Date.to_date(date_from) if date_from else None
            end = fields.Date.to_date(date_to) if date_to else None
            if not start or not end:
                raise UserError(_("Please select both a start and an end date for the custom range."))
            if start > end:
                raise UserError(_("The start date must be before the end date."))
            if self._ywt_month_span(start, end) > MAX_TREND_MONTHS:
                raise UserError(_("Please select a range of at most %s months.", MAX_TREND_MONTHS))
            return start, end
        # last_12_months (default)
        return month_start - relativedelta(months=11), today

    @api.model
    def _ywt_month_span(self, start, end):
        return (end.year - start.year) * 12 + end.month - start.month + 1

    @api.model
    def _ywt_comparison_range(self, mode, start, end):
        if mode == 'none':
            return None, None
        if mode == 'previous_year':
            return start - relativedelta(years=1), end - relativedelta(years=1)
        if start.day == 1:
            # Month aligned: shift by the number of months spanned (like-for-like partial months).
            months = self._ywt_month_span(start, end)
            return start - relativedelta(months=months), end - relativedelta(months=months)
        days = (end - start).days + 1
        return start - timedelta(days=days), end - timedelta(days=days)

    # ------------------------------------------------------------------
    # Context
    # ------------------------------------------------------------------
    @api.model
    def _ywt_prepare_context(self, filters=None):
        filters = filters or {}
        config = self._ywt_get_config()
        allowed_company_ids = self.env.companies.ids
        requested = [int(c) for c in (filters.get('company_ids') or []) if int(c) in allowed_company_ids]
        company_ids = requested or allowed_company_ids
        period = filters.get('period') or config['default_period']
        if period not in dict(PERIODS):
            period = config['default_period']
        date_from, date_to = self._ywt_resolve_period(period, filters.get('date_from'), filters.get('date_to'))
        comparison = filters.get('comparison') or config['comparison_mode']
        if comparison not in dict(COMPARISONS):
            comparison = config['comparison_mode']
        cmp_from, cmp_to = self._ywt_comparison_range(comparison, date_from, date_to)
        can_see_cost = self._ywt_can_see_cost(config)
        department_ids, scope = self._ywt_department_scope(
            filters.get('department_ids') or [], config, can_see_cost)
        return {
            'config': config,
            'company_ids': company_ids,
            'department_ids': department_ids,
            'scope': scope,
            'restricted': scope is not None,
            'employee_types': config['employee_types'],
            'excluded_reason_ids': config['excluded_reason_ids'],
            'join_source': config['join_source'],
            'period': period,
            'date_from': date_from,
            'date_to': date_to,
            'comparison': comparison,
            'cmp_from': cmp_from,
            'cmp_to': cmp_to,
            'can_see_cost': can_see_cost,
            'today': fields.Date.context_today(self),
        }

    # ------------------------------------------------------------------
    # SQL helpers
    # ------------------------------------------------------------------
    @api.model
    def _ywt_emp_cte(self, ctx):
        where = [
            "b.company_id IN %(company_ids)s",
            "b.employee_type IN %(employee_types)s",
            "(b.active OR b.departure_date IS NOT NULL)",
            "b.join_date IS NOT NULL",
        ]
        if ctx['department_ids'] is not None:
            where.append("b.department_id IN %(department_ids)s")
        if ctx.get('scope') is not None:
            where.append("(b.department_id IN %(scope_department_ids)s OR b.employee_id IN %(scope_employee_ids)s)")
        return "emp AS (SELECT b.* FROM ({base}) b WHERE {where})".format(
            base=self._ywt_employee_base_sql(ctx['join_source']),
            where=" AND ".join(where),
        )

    @api.model
    def _ywt_months_cte(self):
        return """months AS (
            SELECT m::date AS m_key,
                   GREATEST(m::date, %(t_from)s::date) AS m_start,
                   LEAST((m + INTERVAL '1 month' - INTERVAL '1 day')::date, %(t_to)s::date) AS m_end
              FROM generate_series(date_trunc('month', %(t_from)s::timestamp),
                                   %(t_to)s::timestamp, INTERVAL '1 month') AS m
        )"""

    @api.model
    def _ywt_params(self, ctx, **extra):
        params = {
            'company_ids': tuple(ctx['company_ids']) or (0,),
            'employee_types': tuple(ctx['employee_types']) or ('employee',),
            'excluded_reason_ids': tuple(ctx['excluded_reason_ids']) or (0,),
        }
        if ctx['department_ids'] is not None:
            params['department_ids'] = tuple(ctx['department_ids']) or (0,)
        if ctx.get('scope') is not None:
            params['scope_department_ids'] = tuple(ctx['scope']['department_ids']) or (0,)
            params['scope_employee_ids'] = tuple(ctx['scope']['employee_ids']) or (0,)
        params.update(extra)
        return params

    @api.model
    def _ywt_fetch(self, query, params):
        self.env.cr.execute(query, params)
        return self.env.cr.dictfetchall()

    COUNTED = "(e.departure_reason_id IS NULL OR e.departure_reason_id NOT IN %(excluded_reason_ids)s)"

    @staticmethod
    def _ywt_active_at(date_param):
        return ("(e.join_date <= %({p})s AND (e.departure_date IS NULL OR e.departure_date > %({p})s))"
                .format(p=date_param))

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    @api.model
    def _ywt_query_trend(self, ctx, date_from, date_to):
        query = """
            WITH {emp}, {months}
            SELECT mo.m_key,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.join_date < mo.m_start
                         AND (e.departure_date IS NULL OR e.departure_date >= mo.m_start)) AS opening,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.join_date <= mo.m_end
                         AND (e.departure_date IS NULL OR e.departure_date > mo.m_end)) AS closing,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.join_date BETWEEN mo.m_start AND mo.m_end) AS joiners,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.departure_date BETWEEN mo.m_start AND mo.m_end) AS leavers,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.departure_date BETWEEN mo.m_start AND mo.m_end AND {counted}) AS attrition_leavers
              FROM months mo
              LEFT JOIN emp e
                ON e.join_date <= mo.m_end
               AND (e.departure_date IS NULL OR e.departure_date >= mo.m_start)
             GROUP BY mo.m_key
             ORDER BY mo.m_key
        """.format(emp=self._ywt_emp_cte(ctx), months=self._ywt_months_cte(), counted=self.COUNTED)
        rows = self._ywt_fetch(query, self._ywt_params(ctx, t_from=date_from, t_to=date_to))
        trend = []
        for row in rows:
            average = (row['opening'] + row['closing']) / 2.0
            trend.append({
                'key': fields.Date.to_string(row['m_key']),
                'label': format_date(self.env, row['m_key'], date_format='MMM yyyy'),
                'opening': row['opening'],
                'closing': row['closing'],
                'joiners': row['joiners'],
                'leavers': row['leavers'],
                'attrition_leavers': row['attrition_leavers'],
                'average': average,
                'attrition_rate': round(_safe_div(row['attrition_leavers'], average) * 100, 2),
            })
        return trend

    @api.model
    def _ywt_query_department_stats(self, ctx, date_from, date_to):
        query = """
            WITH {emp}
            SELECT e.department_id,
                   COUNT(*) FILTER (WHERE e.join_date < %(p_from)s
                       AND (e.departure_date IS NULL OR e.departure_date >= %(p_from)s)) AS opening,
                   COUNT(*) FILTER (WHERE {closing}) AS closing,
                   COUNT(*) FILTER (WHERE e.join_date < %(p_from)s
                       AND (e.departure_date IS NULL OR e.departure_date > %(p_to)s)) AS retained,
                   COUNT(*) FILTER (WHERE e.join_date BETWEEN %(p_from)s AND %(p_to)s) AS joiners,
                   COUNT(*) FILTER (WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s) AS leavers,
                   COUNT(*) FILTER (WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
                       AND {counted}) AS attrition_leavers,
                   COUNT(*) FILTER (WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
                       AND {counted} AND e.departure_date - e.join_date < 365) AS early_leavers,
                   COUNT(*) FILTER (WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
                       AND {counted} AND r.ywt_attrition_type = 'voluntary') AS voluntary_leavers,
                   COUNT(*) FILTER (WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
                       AND {counted} AND r.ywt_attrition_type = 'involuntary') AS involuntary_leavers,
                   COALESCE(SUM((%(p_to)s::date - e.join_date) / 365.25) FILTER (WHERE {closing}), 0)
                       AS tenure_sum
              FROM emp e
              LEFT JOIN hr_departure_reason r ON r.id = e.departure_reason_id
             WHERE e.join_date <= %(p_to)s
               AND (e.departure_date IS NULL OR e.departure_date >= %(p_from)s)
             GROUP BY e.department_id
        """.format(emp=self._ywt_emp_cte(ctx), counted=self.COUNTED, closing=self._ywt_active_at('p_to'))
        rows = self._ywt_fetch(query, self._ywt_params(ctx, p_from=date_from, p_to=date_to))
        for row in rows:
            row['tenure_sum'] = float(row['tenure_sum'] or 0.0)
        return rows

    @api.model
    def _ywt_sum_stats(self, rows):
        keys = ('opening', 'closing', 'retained', 'joiners', 'leavers', 'attrition_leavers',
                'early_leavers', 'voluntary_leavers', 'involuntary_leavers', 'tenure_sum')
        total = dict.fromkeys(keys, 0)
        for row in rows:
            for key in keys:
                total[key] += row[key] or 0
        return total

    @api.model
    def _ywt_rates(self, stats, trend, ctx, date_from, date_to):
        basis = ctx['config']['attrition_basis']
        opening, closing = stats['opening'], stats['closing']
        if basis == 'opening':
            denominator = opening
        elif basis == 'closing':
            denominator = closing
        elif basis == 'average' or not trend:
            denominator = (opening + closing) / 2.0
        else:
            denominator = sum(m['average'] for m in trend) / len(trend)
        avg_headcount = sum(m['average'] for m in trend) / len(trend) if trend else (opening + closing) / 2.0
        days = (date_to - date_from).days + 1
        attrition = _safe_div(stats['attrition_leavers'], denominator) * 100
        return {
            'avg_headcount': avg_headcount,
            'attrition_rate': round(attrition, 2),
            'annualized_attrition': round(attrition * 365.0 / days, 2) if days else 0.0,
            'retention_rate': round(_safe_div(stats['retained'], opening) * 100, 2),
            'avg_tenure': round(_safe_div(stats['tenure_sum'], closing), 2),
            'early_attrition': round(_safe_div(stats['early_leavers'], stats['attrition_leavers']) * 100, 2),
            'voluntary_rate': round(_safe_div(stats['voluntary_leavers'], denominator) * 100, 2),
            'involuntary_rate': round(_safe_div(stats['involuntary_leavers'], denominator) * 100, 2),
        }

    @api.model
    def _ywt_query_workforce(self, ctx, at_date):
        query = """
            WITH {emp}
            SELECT e.employee_id, e.company_id, e.department_id, e.job_id,
                   e.employee_type, e.gender, e.birthday, e.join_date
              FROM emp e
             WHERE {active}
        """.format(emp=self._ywt_emp_cte(ctx), active=self._ywt_active_at('at_date'))
        return self._ywt_fetch(query, self._ywt_params(ctx, at_date=at_date))

    @api.model
    def _ywt_query_reasons(self, ctx, date_from, date_to):
        query = """
            WITH {emp}
            SELECT e.departure_reason_id, COUNT(*) AS count
              FROM emp e
             WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
             GROUP BY e.departure_reason_id
             ORDER BY count DESC
        """.format(emp=self._ywt_emp_cte(ctx))
        return self._ywt_fetch(query, self._ywt_params(ctx, p_from=date_from, p_to=date_to))

    @api.model
    def _ywt_query_recent_leavers(self, ctx, date_from, date_to, limit=TOP_LIMIT):
        query = """
            WITH {emp}
            SELECT e.employee_id, e.department_id, e.job_id, e.join_date,
                   e.departure_date, e.departure_reason_id
              FROM emp e
             WHERE e.departure_date BETWEEN %(p_from)s AND %(p_to)s
             ORDER BY e.departure_date DESC, e.employee_id DESC
             LIMIT %(limit)s
        """.format(emp=self._ywt_emp_cte(ctx))
        return self._ywt_fetch(query, self._ywt_params(ctx, p_from=date_from, p_to=date_to, limit=limit))

    @api.model
    def _ywt_query_cost(self, ctx, at_date):
        query = """
            WITH {emp}
            SELECT e.company_id, e.department_id, e.job_id,
                   COUNT(e.employee_id) AS headcount,
                   COUNT(w.wage) AS with_contract,
                   COALESCE(SUM(w.wage), 0) AS cost
              FROM emp e
              LEFT JOIN LATERAL ({wage}) w ON TRUE
             WHERE {active}
             GROUP BY e.company_id, e.department_id, e.job_id
        """.format(emp=self._ywt_emp_cte(ctx), wage=self._ywt_wage_sql("%(at_date)s::date"),
                   active=self._ywt_active_at('at_date'))
        return self._ywt_fetch(query, self._ywt_params(ctx, at_date=at_date))

    @api.model
    def _ywt_query_cost_trend(self, ctx, date_from, date_to):
        query = """
            WITH {emp}, {months}
            SELECT mo.m_key, mo.m_end, e.company_id,
                   COUNT(w.wage) AS with_contract,
                   COALESCE(SUM(w.wage), 0) AS cost
              FROM months mo
              JOIN emp e
                ON e.join_date <= mo.m_end
               AND (e.departure_date IS NULL OR e.departure_date > mo.m_end)
              JOIN LATERAL ({wage}) w ON TRUE
             GROUP BY mo.m_key, mo.m_end, e.company_id
             ORDER BY mo.m_key
        """.format(emp=self._ywt_emp_cte(ctx), months=self._ywt_months_cte(),
                   wage=self._ywt_wage_sql("mo.m_end"))
        return self._ywt_fetch(query, self._ywt_params(ctx, t_from=date_from, t_to=date_to))

    @api.model
    def _ywt_leave_date_sql(self):
        return "COALESCE(l.request_date_from, l.date_from::date)"

    @api.model
    def _ywt_query_leaves(self, ctx, date_from, date_to):
        query = """
            WITH {emp}
            SELECT l.holiday_status_id, e.department_id,
                   date_trunc('month', ({leave_date})::timestamp)::date AS m_key,
                   COUNT(l.id) AS requests,
                   COALESCE(SUM(l.number_of_days), 0) AS days
              FROM hr_leave l
              JOIN emp e ON e.employee_id = l.employee_id
              JOIN hr_leave_type t ON t.id = l.holiday_status_id
             WHERE l.state = 'validate'
               AND t.time_type = 'leave'
               AND {leave_date} BETWEEN %(p_from)s AND %(p_to)s
             GROUP BY l.holiday_status_id, e.department_id, m_key
        """.format(emp=self._ywt_emp_cte(ctx), leave_date=self._ywt_leave_date_sql())
        rows = self._ywt_fetch(query, self._ywt_params(ctx, p_from=date_from, p_to=date_to))
        for row in rows:
            row['days'] = float(row['days'] or 0.0)
        return rows

    @api.model
    def _ywt_query_pending_leaves(self, ctx):
        query = """
            WITH {emp}
            SELECT COUNT(l.id) AS requests, COALESCE(SUM(l.number_of_days), 0) AS days
              FROM hr_leave l
              JOIN emp e ON e.employee_id = l.employee_id
             WHERE l.state IN %(pending_states)s
        """.format(emp=self._ywt_emp_cte(ctx))
        row = self._ywt_fetch(query, self._ywt_params(ctx, pending_states=PENDING_LEAVE_STATES))[0]
        return {'requests': row['requests'], 'days': float(row['days'] or 0.0)}

    @api.model
    def _ywt_query_bradford(self, ctx, date_from, date_to):
        type_filter = "AND l.holiday_status_id IN %(bradford_type_ids)s" if ctx['config']['bradford_type_ids'] else ""
        query = """
            WITH {emp}
            SELECT l.employee_id, e.department_id,
                   COUNT(l.id) AS spells,
                   COALESCE(SUM(l.number_of_days), 0) AS days,
                   COUNT(l.id) * COUNT(l.id) * COALESCE(SUM(l.number_of_days), 0) AS score
              FROM hr_leave l
              JOIN emp e ON e.employee_id = l.employee_id
              JOIN hr_leave_type t ON t.id = l.holiday_status_id
             WHERE l.state = 'validate'
               AND t.time_type = 'leave'
               AND {leave_date} BETWEEN %(p_from)s AND %(p_to)s
               {type_filter}
             GROUP BY l.employee_id, e.department_id
             ORDER BY score DESC, spells DESC
             LIMIT %(limit)s
        """.format(emp=self._ywt_emp_cte(ctx), leave_date=self._ywt_leave_date_sql(), type_filter=type_filter)
        params = self._ywt_params(ctx, p_from=date_from, p_to=date_to, limit=TOP_LIMIT,
                                  bradford_type_ids=tuple(ctx['config']['bradford_type_ids']) or (0,))
        return self._ywt_fetch(query, params)

    @api.model
    def _ywt_query_balances(self, ctx):
        query = """
            WITH {emp},
            cur AS (SELECT e.employee_id FROM emp e WHERE {active}),
            alloc AS (
                SELECT a.employee_id, a.holiday_status_id,
                       SUM(a.number_of_days) AS allocated, MIN(a.date_from) AS d_from
                  FROM hr_leave_allocation a
                  JOIN cur ON cur.employee_id = a.employee_id
                  JOIN hr_leave_type t ON t.id = a.holiday_status_id
                 WHERE a.state = 'validate'
                   AND a.date_from <= %(today)s
                   AND (a.date_to IS NULL OR a.date_to >= %(today)s)
                   AND {requires_allocation}
                 GROUP BY a.employee_id, a.holiday_status_id
            ),
            used AS (
                SELECT al.employee_id, al.holiday_status_id,
                       SUM(l.number_of_days) FILTER (WHERE l.state = 'validate') AS taken,
                       SUM(l.number_of_days) FILTER (WHERE l.state IN %(pending_states)s) AS pending
                  FROM alloc al
                  JOIN hr_leave l
                    ON l.employee_id = al.employee_id
                   AND l.holiday_status_id = al.holiday_status_id
                   AND {leave_date} >= al.d_from
                 GROUP BY al.employee_id, al.holiday_status_id
            )
            SELECT al.holiday_status_id,
                   COUNT(al.employee_id) AS employees,
                   COALESCE(SUM(al.allocated), 0) AS allocated,
                   COALESCE(SUM(u.taken), 0) AS taken,
                   COALESCE(SUM(u.pending), 0) AS pending
              FROM alloc al
              LEFT JOIN used u
                ON u.employee_id = al.employee_id
               AND u.holiday_status_id = al.holiday_status_id
             GROUP BY al.holiday_status_id
        """.format(emp=self._ywt_emp_cte(ctx), active=self._ywt_active_at('today'),
                   requires_allocation=self._ywt_requires_allocation_sql(),
                   leave_date=self._ywt_leave_date_sql())
        rows = self._ywt_fetch(query, self._ywt_params(ctx, today=ctx['today'],
                                                       pending_states=PENDING_LEAVE_STATES))
        for row in rows:
            for key in ('allocated', 'taken', 'pending'):
                row[key] = float(row[key] or 0.0)
        return rows

    # ------------------------------------------------------------------
    # Formatting helpers
    # ------------------------------------------------------------------
    @api.model
    def _ywt_names(self, model, ids):
        ids = [i for i in set(ids) if i]
        if not ids:
            return {}
        records = self.env[model].sudo().with_context(active_test=False).browse(ids).exists()
        return {record.id: record.display_name for record in records}

    @api.model
    def _ywt_selection_labels(self, model, field_name):
        field = self.env[model]._fields.get(field_name)
        if not field:
            return {}
        return dict(field._description_selection(self.env))

    @api.model
    def _ywt_convert(self, amount, company_id, at_date, cache):
        if not amount:
            return 0.0
        target = self.env.company.currency_id
        company = cache.get(company_id)
        if company is None:
            company = cache[company_id] = self.env['res.company'].sudo().browse(company_id)
        source = company.currency_id
        if not source or source == target:
            return amount
        return source._convert(amount, target, self.env.company, at_date or fields.Date.today(), round=False)

    @api.model
    def _ywt_kpi(self, key, value, previous):
        direction = KPI_DIRECTIONS.get(key, 0)
        result = {'value': value, 'previous': previous, 'delta': None, 'delta_pct': None,
                  'trend': 'flat', 'sentiment': 'neutral'}
        if previous is None:
            return result
        delta = value - previous
        result['delta'] = round(delta, 2)
        result['delta_pct'] = round(_safe_div(delta, abs(previous)) * 100, 1) if previous else None
        if abs(delta) > 1e-9:
            result['trend'] = 'up' if delta > 0 else 'down'
            if direction:
                result['sentiment'] = 'good' if (delta > 0) == (direction > 0) else 'bad'
        return result

    @api.model
    def _ywt_band_labels(self, bands, unit):
        labels = [_("< %(value)s %(unit)s", value=bands[0], unit=unit)]
        for low, high in zip(bands, bands[1:]):
            labels.append(_("%(low)s-%(high)s %(unit)s", low=low, high=high, unit=unit))
        labels.append(_("%(value)s+ %(unit)s", value=bands[-1], unit=unit))
        return labels

    @staticmethod
    def _ywt_band_index(value, bands):
        for index, limit in enumerate(bands):
            if value < limit:
                return index
        return len(bands)

    @staticmethod
    def _ywt_working_days(date_from, date_to):
        days = (date_to - date_from).days + 1
        full_weeks, remainder = divmod(days, 7)
        working = full_weeks * 5
        for offset in range(remainder):
            if (date_from + timedelta(days=full_weeks * 7 + offset)).weekday() < 5:
                working += 1
        return working

    # ------------------------------------------------------------------
    # Sections
    # ------------------------------------------------------------------
    @api.model
    def _ywt_build_departments(self, ctx, stats_rows, workforce, cost_by_department):
        names = self._ywt_names('hr.department', [r['department_id'] for r in stats_rows])
        departments = self.env['hr.department'].sudo().with_context(active_test=False).browse(list(names))
        managers = {d.id: d.manager_id.name or '' for d in departments}
        total_headcount = len(workforce)
        overall = self._ywt_sum_stats(stats_rows)
        overall_rate = self._ywt_rates(overall, [], ctx, ctx['date_from'], ctx['date_to'])['attrition_rate']
        result = []
        for row in stats_rows:
            dept_id = row['department_id'] or False
            rates = self._ywt_rates(row, [], ctx, ctx['date_from'], ctx['date_to'])
            item = {
                'id': dept_id,
                'name': names.get(dept_id) or _("Unassigned"),
                'manager': managers.get(dept_id, ''),
                'headcount': row['closing'],
                'share': round(_safe_div(row['closing'], total_headcount) * 100, 1),
                'opening': row['opening'],
                'joiners': row['joiners'],
                'leavers': row['leavers'],
                'attrition_leavers': row['attrition_leavers'],
                'attrition_rate': rates['attrition_rate'],
                'avg_tenure': rates['avg_tenure'],
                'net_change': row['closing'] - row['opening'],
                'attrition_alert': bool(
                    row['attrition_leavers'] >= 2 and overall_rate
                    and rates['attrition_rate'] >= max(overall_rate * 1.5, overall_rate + 5)),
            }
            if cost_by_department is not None:
                cost = cost_by_department.get(dept_id, {})
                item['monthly_cost'] = cost.get('cost', 0.0)
                item['avg_cost'] = cost.get('avg_cost', 0.0)
            result.append(item)
        result.sort(key=lambda d: (-d['headcount'], d['name']))
        return result, overall_rate

    @api.model
    def _ywt_build_distribution(self, ctx, workforce, at_date):
        config = ctx['config']
        tenure_bands, age_bands = config['tenure_bands'], config['age_bands']
        tenure_labels = self._ywt_band_labels(tenure_bands, _("yrs"))
        age_labels = self._ywt_band_labels(age_bands, _("yrs"))
        no_job, unassigned, not_set = _("No Job Position"), _("Unassigned"), _("Not Set")
        tenure_counts = [0] * len(tenure_labels)
        age_counts = [0] * len(age_labels)
        age_unknown = 0
        gender_counts = defaultdict(int)
        type_counts = defaultdict(int)
        job_counts = defaultdict(int)
        company_counts = defaultdict(int)
        dept_tenure = defaultdict(lambda: [0.0, 0])
        for row in workforce:
            tenure = (at_date - row['join_date']).days / 365.25
            tenure_counts[self._ywt_band_index(tenure, tenure_bands)] += 1
            if row['birthday']:
                age = relativedelta(at_date, row['birthday']).years
                age_counts[self._ywt_band_index(age, age_bands)] += 1
            else:
                age_unknown += 1
            gender_counts[row['gender'] or False] += 1
            type_counts[row['employee_type'] or False] += 1
            job_counts[row['job_id'] or False] += 1
            company_counts[row['company_id']] += 1
            dept_tenure[row['department_id'] or False][0] += tenure
            dept_tenure[row['department_id'] or False][1] += 1

        total = len(workforce)
        gender_model, gender_field = self._ywt_gender_field()
        gender_labels = self._ywt_selection_labels(gender_model, gender_field)
        type_labels = self._ywt_selection_labels(gender_model, 'employee_type')
        job_names = self._ywt_names('hr.job', job_counts.keys())
        company_names = self._ywt_names('res.company', company_counts.keys())
        dept_names = self._ywt_names('hr.department', dept_tenure.keys())

        def share(count):
            return round(_safe_div(count, total) * 100, 1)

        age = [{'label': label, 'count': count, 'share': share(count)} for label, count in zip(age_labels, age_counts)]
        if age_unknown:
            age.append({'label': _("Unknown"), 'count': age_unknown, 'share': share(age_unknown)})
        jobs = sorted(
            ({'id': job_id, 'name': job_names.get(job_id) or no_job, 'count': count,
              'share': share(count)} for job_id, count in job_counts.items()),
            key=lambda j: (-j['count'], j['name']))
        tenure_by_department = sorted(
            ({'id': dept_id, 'name': dept_names.get(dept_id) or unassigned,
              'avg_tenure': round(_safe_div(values[0], values[1]), 2), 'headcount': values[1]}
             for dept_id, values in dept_tenure.items()),
            key=lambda d: -d['avg_tenure'])
        return {
            'tenure': [{'label': label, 'count': count, 'share': share(count)}
                       for label, count in zip(tenure_labels, tenure_counts)],
            'age': age,
            'gender': sorted(
                ({'key': key, 'label': gender_labels.get(key) or not_set, 'count': count, 'share': share(count)}
                 for key, count in gender_counts.items()), key=lambda g: -g['count']),
            'employee_type': sorted(
                ({'key': key, 'label': type_labels.get(key) or not_set, 'count': count, 'share': share(count)}
                 for key, count in type_counts.items()), key=lambda g: -g['count']),
            'jobs': jobs[:TOP_LIMIT],
            'jobs_total': len(jobs),
            'companies': sorted(
                ({'id': cid, 'name': company_names.get(cid, ''), 'count': count, 'share': share(count)}
                 for cid, count in company_counts.items()), key=lambda c: -c['count']),
            'tenure_by_department': tenure_by_department[:TOP_LIMIT],
        }

    @api.model
    def _ywt_build_attrition(self, ctx, stats, rates, departments):
        date_from, date_to = ctx['date_from'], ctx['date_to']
        reason_rows = self._ywt_query_reasons(ctx, date_from, date_to)
        reasons = self.env['hr.departure.reason'].sudo().with_context(active_test=False).browse(
            [r['departure_reason_id'] for r in reason_rows if r['departure_reason_id']]).exists()
        reason_map = {r.id: r for r in reasons}
        excluded = set(ctx['excluded_reason_ids'])
        reason_list = []
        for row in reason_rows:
            reason = reason_map.get(row['departure_reason_id'])
            reason_list.append({
                'id': row['departure_reason_id'] or False,
                'name': reason.display_name if reason else _("Not Specified"),
                'type': reason.ywt_attrition_type if reason else 'other',
                'count': row['count'],
                'excluded': bool(row['departure_reason_id'] in excluded),
            })
        unassigned, not_specified = _("Unassigned"), _("Not Specified")
        leaver_rows = self._ywt_query_recent_leavers(ctx, date_from, date_to)
        employee_names = self._ywt_names('hr.employee', [r['employee_id'] for r in leaver_rows])
        dept_names = self._ywt_names('hr.department', [r['department_id'] for r in leaver_rows])
        job_names = self._ywt_names('hr.job', [r['job_id'] for r in leaver_rows])
        recent = [{
            'id': row['employee_id'],
            'name': employee_names.get(row['employee_id'], ''),
            'department': dept_names.get(row['department_id']) or unassigned,
            'job': job_names.get(row['job_id'], ''),
            'departure_date': fields.Date.to_string(row['departure_date']),
            'departure_date_label': format_date(self.env, row['departure_date']),
            'reason': reason_map[row['departure_reason_id']].display_name
            if row['departure_reason_id'] in reason_map else not_specified,
            'tenure': round((row['departure_date'] - row['join_date']).days / 365.25, 1),
        } for row in leaver_rows]
        other_leavers = stats['attrition_leavers'] - stats['voluntary_leavers'] - stats['involuntary_leavers']
        return {
            'reasons': reason_list,
            'split': [
                {'key': 'voluntary', 'label': _("Voluntary"), 'count': stats['voluntary_leavers']},
                {'key': 'involuntary', 'label': _("Involuntary"), 'count': stats['involuntary_leavers']},
                {'key': 'other', 'label': _("Other / Not Specified"), 'count': max(other_leavers, 0)},
            ],
            'early_leavers': stats['early_leavers'],
            'voluntary_rate': rates['voluntary_rate'],
            'involuntary_rate': rates['involuntary_rate'],
            'recent_leavers': recent,
            'departments': sorted(
                [d for d in departments if d['opening'] or d['leavers'] or d['joiners']],
                key=lambda d: (-d['attrition_rate'], -d['leavers'])),
        }

    @api.model
    def _ywt_build_cost(self, ctx, workforce_count):
        overhead = 1.0 + (ctx['config']['overhead_pct'] or 0.0) / 100.0
        at_date = ctx['date_to']
        rows = self._ywt_query_cost(ctx, at_date)
        company_cache = {}
        by_department = defaultdict(lambda: {'cost': 0.0, 'headcount': 0, 'with_contract': 0})
        by_job = defaultdict(lambda: {'cost': 0.0, 'headcount': 0, 'with_contract': 0})
        total_cost = 0.0
        with_contract = 0
        for row in rows:
            cost = self._ywt_convert(float(row['cost']), row['company_id'], at_date, company_cache) * overhead
            total_cost += cost
            with_contract += row['with_contract']
            for bucket in (by_department[row['department_id'] or False], by_job[row['job_id'] or False]):
                bucket['cost'] += cost
                bucket['headcount'] += row['headcount']
                bucket['with_contract'] += row['with_contract']
        dept_names = self._ywt_names('hr.department', by_department.keys())
        job_names = self._ywt_names('hr.job', by_job.keys())

        def build(buckets, names, empty_label):
            items = []
            for key, bucket in buckets.items():
                items.append({
                    'id': key,
                    'name': names.get(key) or empty_label,
                    'headcount': bucket['headcount'],
                    'with_contract': bucket['with_contract'],
                    'cost': round(bucket['cost'], 2),
                    'annual_cost': round(bucket['cost'] * 12, 2),
                    'avg_cost': round(_safe_div(bucket['cost'], bucket['with_contract']), 2),
                    'share': round(_safe_div(bucket['cost'], total_cost) * 100, 1),
                })
            return sorted(items, key=lambda i: (-i['cost'], i['name']))

        departments = build(by_department, dept_names, _("Unassigned"))
        jobs = build(by_job, job_names, _("No Job Position"))

        trend = []
        if ctx['date_from'] and ctx['date_to']:
            trend_rows = self._ywt_query_cost_trend(ctx, ctx['date_from'], ctx['date_to'])
            month_totals = defaultdict(lambda: {'cost': 0.0, 'with_contract': 0})
            for row in trend_rows:
                month = month_totals[row['m_key']]
                month['cost'] += self._ywt_convert(
                    float(row['cost']), row['company_id'], row['m_end'], company_cache) * overhead
                month['with_contract'] += row['with_contract']
            for m_key in sorted(month_totals):
                month = month_totals[m_key]
                trend.append({
                    'key': fields.Date.to_string(m_key),
                    'label': format_date(self.env, m_key, date_format='MMM yyyy'),
                    'cost': round(month['cost'], 2),
                    'with_contract': month['with_contract'],
                    'avg_cost': round(_safe_div(month['cost'], month['with_contract']), 2),
                })
        return {
            'total': round(total_cost, 2),
            'annual': round(total_cost * 12, 2),
            'avg_cost': round(_safe_div(total_cost, with_contract), 2),
            'with_contract': with_contract,
            'missing_contract': max(workforce_count - with_contract, 0),
            'coverage': round(_safe_div(with_contract, workforce_count) * 100, 1),
            'overhead_pct': ctx['config']['overhead_pct'],
            'departments': departments,
            'jobs': jobs[:TOP_LIMIT],
            'trend': trend,
            'by_department_map': {d['id']: d for d in departments},
        }

    @api.model
    def _ywt_leave_totals(self, rows, avg_headcount, date_from, date_to):
        days = sum(r['days'] for r in rows)
        requests = sum(r['requests'] for r in rows)
        working_days = self._ywt_working_days(date_from, date_to)
        return {
            'days': round(days, 2),
            'requests': requests,
            'absence_rate': round(_safe_div(days, avg_headcount * working_days) * 100, 2),
            'days_per_employee': round(_safe_div(days, avg_headcount), 2),
            'working_days': working_days,
        }

    @api.model
    def _ywt_build_leave(self, ctx, rows, avg_headcount, departments):
        date_from, date_to = ctx['date_from'], ctx['date_to']
        unassigned = _("Unassigned")
        totals = self._ywt_leave_totals(rows, avg_headcount, date_from, date_to)
        type_totals = defaultdict(lambda: {'days': 0.0, 'requests': 0})
        dept_totals = defaultdict(lambda: {'days': 0.0, 'requests': 0})
        month_type = defaultdict(lambda: defaultdict(float))
        for row in rows:
            type_totals[row['holiday_status_id']]['days'] += row['days']
            type_totals[row['holiday_status_id']]['requests'] += row['requests']
            dept_totals[row['department_id'] or False]['days'] += row['days']
            dept_totals[row['department_id'] or False]['requests'] += row['requests']
            month_type[row['m_key']][row['holiday_status_id']] += row['days']
        type_names = self._ywt_names('hr.leave.type', type_totals.keys())
        by_type = sorted(
            ({'id': type_id, 'name': type_names.get(type_id, ''), 'days': round(v['days'], 2),
              'requests': v['requests'], 'share': round(_safe_div(v['days'], totals['days']) * 100, 1)}
             for type_id, v in type_totals.items()),
            key=lambda t: -t['days'])

        # Monthly trend: top 5 leave types, the rest grouped as "Others".
        top_ids = [t['id'] for t in by_type[:5]]
        months = []
        cursor = date_from.replace(day=1)
        while cursor <= date_to:
            months.append(cursor)
            cursor += relativedelta(months=1)
        series = []
        for type_id in top_ids:
            series.append({'id': type_id, 'name': type_names.get(type_id, ''),
                           'values': [round(month_type[m].get(type_id, 0.0), 2) for m in months]})
        if len(by_type) > 5:
            series.append({'id': False, 'name': _("Others"), 'values': [
                round(sum(v for k, v in month_type[m].items() if k not in top_ids), 2) for m in months]})

        headcount_by_dept = {d['id']: d['headcount'] for d in departments}
        dept_names = self._ywt_names('hr.department', dept_totals.keys())
        by_department = sorted(
            ({'id': dept_id, 'name': dept_names.get(dept_id) or unassigned, 'days': round(v['days'], 2),
              'requests': v['requests'],
              'days_per_employee': round(_safe_div(v['days'], headcount_by_dept.get(dept_id, 0)), 2)}
             for dept_id, v in dept_totals.items()),
            key=lambda d: -d['days'])

        balance_rows = self._ywt_query_balances(ctx)
        balance_names = self._ywt_names('hr.leave.type', [r['holiday_status_id'] for r in balance_rows])
        balances = []
        for row in balance_rows:
            remaining = row['allocated'] - row['taken']
            balances.append({
                'id': row['holiday_status_id'],
                'name': balance_names.get(row['holiday_status_id'], ''),
                'employees': row['employees'],
                'allocated': round(row['allocated'], 2),
                'taken': round(row['taken'], 2),
                'pending': round(row['pending'], 2),
                'remaining': round(remaining, 2),
                'utilization': round(_safe_div(row['taken'], row['allocated']) * 100, 1),
            })
        balances.sort(key=lambda b: -b['allocated'])

        bradford_rows = self._ywt_query_bradford(ctx, date_from, date_to)
        employee_names = self._ywt_names('hr.employee', [r['employee_id'] for r in bradford_rows])
        bradford_dept_names = self._ywt_names('hr.department', [r['department_id'] for r in bradford_rows])
        bradford = [{
            'id': row['employee_id'],
            'name': employee_names.get(row['employee_id'], ''),
            'department': bradford_dept_names.get(row['department_id']) or unassigned,
            'spells': row['spells'],
            'days': round(float(row['days']), 2),
            'score': round(float(row['score']), 1),
        } for row in bradford_rows]

        return dict(totals, **{
            'pending': self._ywt_query_pending_leaves(ctx),
            'by_type': by_type,
            'by_department': by_department,
            'trend': {
                'labels': [format_date(self.env, m, date_format='MMM yyyy') for m in months],
                'series': series,
            },
            'balances': balances,
            'balances_date': format_date(self.env, ctx['today']),
            'bradford': bradford,
        })

    @api.model
    def _ywt_build_insights(self, ctx, stats, rates, departments, cost, leave):
        insights = []
        overall = rates['attrition_rate']
        for dept in departments:
            if dept['attrition_alert']:
                insights.append({'level': 'danger', 'icon': 'fa-exclamation-triangle', 'text': _(
                    "Attrition in %(department)s is %(rate)s%%, well above the %(overall)s%% overall rate.",
                    department=dept['name'], rate=round(dept['attrition_rate'], 1), overall=round(overall, 1))})
        if stats['leavers'] > stats['joiners'] and stats['leavers'] >= 2:
            insights.append({'level': 'warning', 'icon': 'fa-user-times', 'text': _(
                "More employees left (%(leavers)s) than joined (%(joiners)s) during the period.",
                leavers=stats['leavers'], joiners=stats['joiners'])})
        if stats['opening']:
            growth = _safe_div(stats['closing'] - stats['opening'], stats['opening']) * 100
            if abs(growth) >= 10:
                insights.append({
                    'level': 'info' if growth > 0 else 'warning',
                    'icon': 'fa-line-chart' if growth > 0 else 'fa-level-down',
                    'text': _("Headcount changed by %(growth)s%% over the period (%(opening)s to %(closing)s).",
                              growth=round(growth, 1), opening=stats['opening'], closing=stats['closing'])})
        if stats['attrition_leavers'] >= 3 and rates['early_attrition'] >= 30:
            insights.append({'level': 'warning', 'icon': 'fa-hourglass-half', 'text': _(
                "%(share)s%% of leavers left within their first year: review onboarding and hiring fit.",
                share=round(rates['early_attrition'], 1))})
        if cost and cost['missing_contract']:
            insights.append({'level': 'warning', 'icon': 'fa-file-text-o', 'text': _(
                "%(count)s employees have no running contract, so cost figures are understated.",
                count=cost['missing_contract'])})
        if leave['pending']['requests']:
            insights.append({'level': 'info', 'icon': 'fa-clock-o', 'text': _(
                "%(count)s time off requests (%(days)s days) are waiting for approval.",
                count=leave['pending']['requests'], days=round(leave['pending']['days'], 1))})
        if not insights:
            insights.append({'level': 'success', 'icon': 'fa-check-circle', 'text': _(
                "No unusual workforce movement detected for the selected period.")})
        return insights

    # ------------------------------------------------------------------
    # Main computation
    # ------------------------------------------------------------------
    @api.model
    def _ywt_compute(self, ctx):
        self.env.flush_all()
        date_from, date_to = ctx['date_from'], ctx['date_to']
        can_see_cost = ctx['can_see_cost']

        stats_rows = self._ywt_query_department_stats(ctx, date_from, date_to)
        stats = self._ywt_sum_stats(stats_rows)
        trend = self._ywt_query_trend(ctx, date_from, date_to)
        rates = self._ywt_rates(stats, trend, ctx, date_from, date_to)
        workforce = self._ywt_query_workforce(ctx, date_to)
        cost = self._ywt_build_cost(ctx, len(workforce)) if can_see_cost else None
        departments, _overall = self._ywt_build_departments(
            ctx, stats_rows, workforce, cost and cost.pop('by_department_map'))
        leave_rows = self._ywt_query_leaves(ctx, date_from, date_to)
        leave = self._ywt_build_leave(ctx, leave_rows, rates['avg_headcount'], departments)

        # Comparison period
        compare = None
        trend_compare = []
        cost_compare = []
        if ctx['cmp_from']:
            cmp_from, cmp_to = ctx['cmp_from'], ctx['cmp_to']
            cmp_stats = self._ywt_sum_stats(self._ywt_query_department_stats(ctx, cmp_from, cmp_to))
            trend_compare = self._ywt_query_trend(ctx, cmp_from, cmp_to)
            cmp_rates = self._ywt_rates(cmp_stats, trend_compare, ctx, cmp_from, cmp_to)
            cmp_leave = self._ywt_leave_totals(
                self._ywt_query_leaves(ctx, cmp_from, cmp_to), cmp_rates['avg_headcount'], cmp_from, cmp_to)
            compare = {'stats': cmp_stats, 'rates': cmp_rates, 'leave': cmp_leave}
            if can_see_cost:
                cmp_ctx = dict(ctx, date_from=cmp_from, date_to=cmp_to)
                cmp_cost = self._ywt_build_cost(cmp_ctx, cmp_stats['closing'])
                compare['cost'] = cmp_cost
                cost_compare = cmp_cost['trend']

        def previous(section, key):
            if not compare:
                return None
            return compare[section][key]

        kpis = {
            'headcount': self._ywt_kpi('headcount', stats['closing'], previous('stats', 'closing')),
            'joiners': self._ywt_kpi('joiners', stats['joiners'], previous('stats', 'joiners')),
            'leavers': self._ywt_kpi('leavers', stats['leavers'], previous('stats', 'leavers')),
            'attrition_rate': self._ywt_kpi(
                'attrition_rate', rates['attrition_rate'], previous('rates', 'attrition_rate')),
            'annualized_attrition': self._ywt_kpi(
                'annualized_attrition', rates['annualized_attrition'], previous('rates', 'annualized_attrition')),
            'retention_rate': self._ywt_kpi(
                'retention_rate', rates['retention_rate'], previous('rates', 'retention_rate')),
            'avg_tenure': self._ywt_kpi('avg_tenure', rates['avg_tenure'], previous('rates', 'avg_tenure')),
            'early_attrition': self._ywt_kpi(
                'early_attrition', rates['early_attrition'], previous('rates', 'early_attrition')),
            'leave_days': self._ywt_kpi('leave_days', leave['days'], previous('leave', 'days')),
            'absence_rate': self._ywt_kpi('absence_rate', leave['absence_rate'], previous('leave', 'absence_rate')),
        }
        if cost is not None:
            kpis['monthly_cost'] = self._ywt_kpi(
                'monthly_cost', cost['total'], compare['cost']['total'] if compare else None)
            kpis['avg_cost'] = self._ywt_kpi(
                'avg_cost', cost['avg_cost'], compare['cost']['avg_cost'] if compare else None)

        distribution = self._ywt_build_distribution(ctx, workforce, date_to)
        attrition = self._ywt_build_attrition(ctx, stats, rates, departments)
        currency = self.env.company.currency_id
        period_labels = dict(PERIODS)
        comparison_labels = dict(COMPARISONS)
        return {
            'meta': {
                'period': ctx['period'],
                'period_label': _(period_labels[ctx['period']]),
                'date_from': fields.Date.to_string(date_from),
                'date_to': fields.Date.to_string(date_to),
                'date_from_label': format_date(self.env, date_from),
                'date_to_label': format_date(self.env, date_to),
                'comparison': ctx['comparison'],
                'comparison_label': _(comparison_labels[ctx['comparison']]),
                'cmp_from_label': format_date(self.env, ctx['cmp_from']) if ctx['cmp_from'] else '',
                'cmp_to_label': format_date(self.env, ctx['cmp_to']) if ctx['cmp_to'] else '',
                'attrition_basis': _(dict(ATTRITION_BASES)[ctx['config']['attrition_basis']]),
                'currency': {
                    'id': currency.id,
                    'symbol': currency.symbol or '',
                    'position': currency.position or 'before',
                    'name': currency.name,
                },
                'can_see_cost': can_see_cost,
                'restricted': ctx['restricted'],
                'no_department_access': bool(ctx['scope'] is not None and not ctx['scope']['department_ids']
                                             and not ctx['scope']['employee_ids']),
                'companies': [c.name for c in self.env['res.company'].sudo().browse(ctx['company_ids'])],
                'generated_at': fields.Datetime.to_string(fields.Datetime.now()),
            },
            'kpis': kpis,
            'stats': stats,
            'trend': trend,
            'trend_compare': trend_compare,
            'departments': departments,
            'distribution': distribution,
            'attrition': attrition,
            'cost': cost or False,
            'cost_compare': cost_compare,
            'leave': leave,
            'insights': self._ywt_build_insights(ctx, stats, rates, departments, cost, leave),
        }

    @api.model
    def _ywt_cache_key(self, ctx):
        key = {
            'db': self.env.cr.dbname,
            'uid': self.env.uid,
            'lang': self.env.lang,
            'company': self.env.company.id,
            'company_ids': sorted(ctx['company_ids']),
            'department_ids': sorted(ctx['department_ids']) if ctx['department_ids'] is not None else None,
            'scope': {k: sorted(v) for k, v in ctx['scope'].items()} if ctx['scope'] is not None else None,
            'period': ctx['period'],
            'dates': [ctx['date_from'], ctx['date_to'], ctx['cmp_from'], ctx['cmp_to']],
            'cost': ctx['can_see_cost'],
            'config': ctx['config'],
        }
        return json.dumps(key, sort_keys=True, default=str)

    # ------------------------------------------------------------------
    # Public API (called from the OWL dashboard)
    # ------------------------------------------------------------------
    @api.model
    def get_filter_options(self):
        self._ywt_check_access()
        config = self._ywt_get_config()
        can_see_cost = self._ywt_can_see_cost(config)
        _department_ids, scope = self._ywt_department_scope([], config, can_see_cost)
        restricted = scope is not None
        domain = [('company_id', 'in', self.env.companies.ids + [False])]
        if restricted:
            team_departments = self.env['hr.employee'].sudo().with_context(active_test=False).browse(
                list(scope['employee_ids'])).department_id
            domain.append(('id', 'in', list(scope['department_ids'] | set(team_departments.ids))))
        departments = self.env['hr.department'].sudo().search(domain).sorted(
            lambda d: (d.complete_name or d.name or '').lower())
        user = self.env.user
        periods, comparisons = [], []
        for key, label in PERIODS:
            periods.append({'key': key, 'label': _(label)})
        for key, label in COMPARISONS:
            comparisons.append({'key': key, 'label': _(label)})
        return {
            'companies': [{'id': c.id, 'name': c.name} for c in self.env.companies],
            'departments': [{'id': d.id, 'name': d.complete_name or d.name, 'company_id': d.company_id.id}
                            for d in departments],
            'periods': periods,
            'comparisons': comparisons,
            'defaults': {'period': config['default_period'], 'comparison': config['comparison_mode']},
            'can_see_cost': can_see_cost,
            'is_admin': self._ywt_is_admin(),
            'can_configure': self._ywt_is_admin() and user.has_group('base.group_system'),
            'restricted': restricted,
            'can_drilldown': user.has_group('hr.group_hr_user'),
            'can_drilldown_leave': user.has_group('hr_holidays.group_hr_holidays_user'),
        }

    @api.model
    def get_dashboard_data(self, filters=None, force_refresh=False):
        self._ywt_check_access()
        ctx = self._ywt_prepare_context(filters)
        ttl = ctx['config']['cache_ttl'] * 60
        key = self._ywt_cache_key(ctx) if ttl else None
        now = time.monotonic()
        if key and not force_refresh:
            cached = _DASHBOARD_CACHE.get(key)
            if cached and now - cached[0] < ttl:
                return cached[1]
        started = time.monotonic()
        data = self._ywt_compute(ctx)
        _logger.debug("HR Analytics dashboard computed in %.3fs", time.monotonic() - started)
        if key:
            if len(_DASHBOARD_CACHE) >= _CACHE_MAX_ENTRIES:
                for stale_key, _value in sorted(_DASHBOARD_CACHE.items(), key=lambda i: i[1][0])[
                        :_CACHE_MAX_ENTRIES // 4]:
                    _DASHBOARD_CACHE.pop(stale_key, None)
            _DASHBOARD_CACHE[key] = (now, data)
        return data

    @api.model
    def ywt_clear_cache(self):
        _DASHBOARD_CACHE.clear()
        return True

    # ------------------------------------------------------------------
    # Drill-down
    # ------------------------------------------------------------------
    @api.model
    def get_drilldown_action(self, filters=None, kind='headcount', extra=None):
        self._ywt_check_access()
        extra = extra or {}
        ctx = self._ywt_prepare_context(filters)
        leave_kinds = ('leaves', 'pending_leaves')
        if kind in leave_kinds:
            if not self.env.user.has_group('hr_holidays.group_hr_holidays_user'):
                raise AccessError(_("Opening time off details requires the Time Off / Officer access right."))
        elif not self.env.user.has_group('hr.group_hr_user'):
            raise AccessError(_("Opening employee details requires the Employees / Officer access right."))
        if kind == 'no_contract' and not ctx['can_see_cost']:
            raise AccessError(_("You are not allowed to see cost information."))

        conditions = []
        params = self._ywt_params(ctx, p_from=ctx['date_from'], p_to=ctx['date_to'])
        if 'department_id' in extra:
            if extra['department_id']:
                conditions.append("e.department_id = %(x_department_id)s")
                params['x_department_id'] = int(extra['department_id'])
            else:
                conditions.append("e.department_id IS NULL")
        if 'job_id' in extra:
            if extra['job_id']:
                conditions.append("e.job_id = %(x_job_id)s")
                params['x_job_id'] = int(extra['job_id'])
            else:
                conditions.append("e.job_id IS NULL")
        if extra.get('company_id'):
            conditions.append("e.company_id = %(x_company_id)s")
            params['x_company_id'] = int(extra['company_id'])
        emp = self._ywt_emp_cte(ctx)
        self.env.flush_all()

        if kind in leave_kinds:
            if kind == 'leaves':
                conditions += ["l.state = 'validate'", "t.time_type = 'leave'",
                               "%s BETWEEN %%(p_from)s AND %%(p_to)s" % self._ywt_leave_date_sql()]
                name = _("Time Off Taken")
            else:
                conditions.append("l.state IN %(pending_states)s")
                params['pending_states'] = PENDING_LEAVE_STATES
                name = _("Time Off to Approve")
            if extra.get('leave_type_id'):
                conditions.append("l.holiday_status_id = %(x_leave_type_id)s")
                params['x_leave_type_id'] = int(extra['leave_type_id'])
            query = """
                WITH {emp}
                SELECT l.id FROM hr_leave l
                  JOIN emp e ON e.employee_id = l.employee_id
                  JOIN hr_leave_type t ON t.id = l.holiday_status_id
                 WHERE {where}
            """.format(emp=emp, where=" AND ".join(conditions))
            self.env.cr.execute(query, params)
            ids = [row[0] for row in self.env.cr.fetchall()]
            return {
                'type': 'ir.actions.act_window',
                'name': name,
                'res_model': 'hr.leave',
                'views': [[False, LIST_VIEW], [False, 'form']],
                'domain': [('id', 'in', ids)],
                'context': {'create': False},
                'target': 'current',
            }

        join = ""
        if kind == 'joiners':
            conditions.append("e.join_date BETWEEN %(p_from)s AND %(p_to)s")
            name = _("Joiners")
        elif kind == 'leavers':
            conditions.append("e.departure_date BETWEEN %(p_from)s AND %(p_to)s")
            name = _("Leavers")
        elif kind == 'no_contract':
            conditions += [self._ywt_active_at('p_to'), "w.wage IS NULL"]
            join = "LEFT JOIN LATERAL (%s) w ON TRUE" % self._ywt_wage_sql("%(p_to)s::date")
            name = _("Employees Without Running Contract")
        else:
            conditions.append(self._ywt_active_at('p_to'))
            name = _("Headcount")
        query = """
            WITH {emp}
            SELECT e.employee_id FROM emp e {join}
             WHERE {where}
        """.format(emp=emp, join=join, where=" AND ".join(conditions))
        self.env.cr.execute(query, params)
        ids = [row[0] for row in self.env.cr.fetchall()]
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': 'hr.employee',
            'views': [[False, LIST_VIEW], [False, 'form']],
            'domain': [('id', 'in', ids)],
            'context': {'active_test': False, 'create': False},
            'target': 'current',
        }
