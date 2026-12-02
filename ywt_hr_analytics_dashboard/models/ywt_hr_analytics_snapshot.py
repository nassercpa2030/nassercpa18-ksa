# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
import logging

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class YwtHrAnalyticsSnapshot(models.Model):
    _name = 'ywt.hr.analytics.snapshot'
    _description = 'YWT HR Analytics Monthly Snapshot'
    _order = 'date desc, company_id, department_id, job_id'
    _rec_name = 'date'

    date = fields.Date(string='Month', required=True, index=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, index=True, ondelete='cascade')
    department_id = fields.Many2one('hr.department', string='Department', index=True, ondelete='set null')
    job_id = fields.Many2one('hr.job', string='Job Position', ondelete='set null')
    currency_id = fields.Many2one(related='company_id.currency_id', string='Currency')
    opening_headcount = fields.Integer(string='Opening Headcount', aggregator='sum')
    headcount = fields.Integer(string='Closing Headcount', aggregator='sum')
    joiners = fields.Integer(string='Joiners', aggregator='sum')
    leavers = fields.Integer(string='Leavers', aggregator='sum')
    monthly_cost = fields.Monetary(
        string='Monthly Cost', currency_field='currency_id', aggregator='sum',
        groups='ywt_hr_analytics_dashboard.group_ywt_hr_analytics_cost')

    @api.model
    def _ywt_rebuild(self, months=1):
        """Recompute the snapshots of the last ``months`` months (current month included)."""
        dashboard = self.env['ywt.hr.analytics.dashboard'].sudo()
        config = dashboard._ywt_get_config()
        today = fields.Date.context_today(self)
        date_from = today.replace(day=1) - relativedelta(months=max(int(months or 1), 1) - 1)
        overhead = 1.0 + (config['overhead_pct'] or 0.0) / 100.0
        ctx = {
            'company_ids': self.env['res.company'].sudo().search([]).ids,
            'department_ids': None,
            'employee_types': config['employee_types'],
            'excluded_reason_ids': config['excluded_reason_ids'],
            'join_source': config['join_source'],
        }
        self.env.flush_all()
        query = """
            WITH {emp}, {months}
            SELECT mo.m_key, e.company_id, e.department_id, e.job_id,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.join_date < mo.m_start
                         AND (e.departure_date IS NULL OR e.departure_date >= mo.m_start)) AS opening,
                   COUNT(e.employee_id) FILTER (
                       WHERE e.join_date <= mo.m_end
                         AND (e.departure_date IS NULL OR e.departure_date > mo.m_end)) AS closing,
                   COUNT(e.employee_id) FILTER (WHERE e.join_date BETWEEN mo.m_start AND mo.m_end) AS joiners,
                   COUNT(e.employee_id) FILTER (WHERE e.departure_date BETWEEN mo.m_start AND mo.m_end) AS leavers,
                   COALESCE(SUM(w.wage) FILTER (
                       WHERE e.join_date <= mo.m_end
                         AND (e.departure_date IS NULL OR e.departure_date > mo.m_end)), 0) AS cost
              FROM months mo
              JOIN emp e
                ON e.join_date <= mo.m_end
               AND (e.departure_date IS NULL OR e.departure_date >= mo.m_start)
              LEFT JOIN LATERAL ({wage}) w ON TRUE
             GROUP BY mo.m_key, e.company_id, e.department_id, e.job_id
        """.format(emp=dashboard._ywt_emp_cte(ctx), months=dashboard._ywt_months_cte(),
                   wage=dashboard._ywt_wage_sql("mo.m_end"))
        rows = dashboard._ywt_fetch(query, dashboard._ywt_params(ctx, t_from=date_from, t_to=today))
        self.sudo().search([('date', '>=', date_from)]).unlink()
        vals_list = [{
            'date': row['m_key'],
            'company_id': row['company_id'],
            'department_id': row['department_id'],
            'job_id': row['job_id'],
            'opening_headcount': row['opening'],
            'headcount': row['closing'],
            'joiners': row['joiners'],
            'leavers': row['leavers'],
            'monthly_cost': float(row['cost'] or 0.0) * overhead,
        } for row in rows]
        self.sudo().create(vals_list)
        _logger.info("HR Analytics: %s snapshot lines rebuilt from %s", len(vals_list), date_from)
        return len(vals_list)

    @api.model
    def _cron_ywt_refresh_snapshots(self):
        """Daily refresh of the current and previous month."""
        self._ywt_rebuild(months=2)
