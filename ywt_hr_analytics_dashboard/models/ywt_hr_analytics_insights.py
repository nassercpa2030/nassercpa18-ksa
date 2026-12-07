# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
"""Pro insights: retention risk, unused leave liability, HR alerts and gender pay gap."""
from collections import defaultdict
from statistics import mean, median

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

from .ywt_hr_analytics_dashboard import LIST_VIEW, PARAM_PREFIX, TOP_LIMIT, _parse_ids, _safe_div

WORKING_DAYS_PER_YEAR = 260.0
RISK_TOP_LIMIT = 25
ALERT_LIMIT = 200
OVERDUE_DAYS = 30
MILESTONE_YEARS = (5, 10, 15, 20, 25, 30, 35, 40)
PAY_BELOW_PEERS_RATIO = 0.85
MIN_PEERS = 3
# Retention risk signals and their weight in the 0-100 score.
RISK_WEIGHTS = {
    'new_hire': 20,
    'no_change': 20,
    'absence_high': 25,
    'absence': 15,
    'no_manager': 10,
    'pay_below_peers': 20,
    'contract_ending': 15,
    'team_attrition': 10,
    'no_time_off': 10,
}
# Order in which the suggested action is chosen: time-bound and concrete levers first.
ACTION_PRIORITY = ['contract_ending', 'pay_below_peers', 'absence_high', 'new_hire', 'no_manager',
                   'no_change', 'absence', 'no_time_off', 'team_attrition']
# Signals derived from wages: only shown and scored for users allowed to see cost.
COST_SIGNALS = {'pay_below_peers'}


class YwtHrAnalyticsDashboard(models.AbstractModel):
    _inherit = 'ywt.hr.analytics.dashboard'

    # ------------------------------------------------------------------
    # Odoo version specific data access (18.0: hr_contract)
    # ------------------------------------------------------------------
    @api.model
    def _ywt_contract_end_sql(self, date_expr):
        """End date of the fixed-term contract of ``e`` running at ``date_expr`` without successor."""
        return """
            SELECT c.date_end
              FROM hr_contract c
             WHERE c.employee_id = e.employee_id
               AND c.active
               AND c.state = 'open'
               AND c.date_start <= {d}
               AND c.date_end IS NOT NULL
               AND c.date_end >= {d}
               AND NOT EXISTS (
                   SELECT 1 FROM hr_contract n
                    WHERE n.employee_id = c.employee_id
                      AND n.active
                      AND n.state IN ('draft', 'open')
                      AND n.date_start > c.date_end)
             ORDER BY c.date_start DESC
             LIMIT 1
        """.format(d=date_expr)

    @api.model
    def _ywt_trial_end_sql(self, date_expr):
        return """
            SELECT c.trial_date_end
              FROM hr_contract c
             WHERE c.employee_id = e.employee_id
               AND c.active
               AND c.state IN ('draft', 'open')
               AND c.trial_date_end >= {d}
             ORDER BY c.date_start DESC
             LIMIT 1
        """.format(d=date_expr)

    @api.model
    def _ywt_last_change_sql(self, date_expr):
        """Last date the pay or position of ``e`` changed (latest contract start)."""
        return """
            SELECT MAX(c.date_start)
              FROM hr_contract c
             WHERE c.employee_id = e.employee_id
               AND c.active
               AND c.state IN ('open', 'close')
               AND c.date_start <= {d}
        """.format(d=date_expr)

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    @api.model
    def _ywt_get_config(self):
        config = super()._ywt_get_config()
        ICP = self.env['ir.config_parameter'].sudo()

        def get_number(key, default, cast):
            try:
                return cast(ICP.get_param(PARAM_PREFIX + key, default) or default)
            except (TypeError, ValueError):
                return default

        high = min(max(get_number('risk_high_threshold', 60, int), 1), 100)
        medium = min(max(get_number('risk_medium_threshold', 35, int), 1), high)
        config.update({
            'risk_high_threshold': high,
            'risk_medium_threshold': medium,
            'alert_days': min(max(get_number('alert_days', 90, int), 1), 365),
            'liability_type_ids': _parse_ids(ICP.get_param(PARAM_PREFIX + 'liability_leave_type_ids', '')),
            'pay_gap_min_group': min(max(get_number('pay_gap_min_group', 3, int), 1), 50),
            'pay_gap_threshold': max(get_number('pay_gap_threshold', 5.0, float), 0.0),
        })
        return config

    # ------------------------------------------------------------------
    # Retention risk
    # ------------------------------------------------------------------
    @api.model
    def _ywt_query_risk_rows(self, ctx):
        today = ctx['today']
        bradford_filter = ("AND l.holiday_status_id IN %(bradford_type_ids)s"
                           if ctx['config']['bradford_type_ids'] else "")
        query = """
            WITH {emp},
            absence AS (
                SELECT l.employee_id, COUNT(l.id) AS spells, COALESCE(SUM(l.number_of_days), 0) AS days
                  FROM hr_leave l
                  JOIN hr_leave_type t ON t.id = l.holiday_status_id
                 WHERE l.state = 'validate'
                   AND t.time_type = 'leave'
                   AND {leave_date} BETWEEN %(y_from)s AND %(today)s
                   {bradford_filter}
                 GROUP BY l.employee_id
            ),
            time_off AS (
                SELECT l.employee_id, COALESCE(SUM(l.number_of_days), 0) AS days
                  FROM hr_leave l
                 WHERE l.state = 'validate'
                   AND {leave_date} BETWEEN %(y_from)s AND %(today)s
                 GROUP BY l.employee_id
            )
            SELECT e.employee_id, e.company_id, e.department_id, e.job_id, e.parent_id, e.join_date,
                   w.wage,
                   ({last_change}) AS last_change,
                   ({contract_end}) AS contract_end,
                   COALESCE(a.spells, 0) AS spells,
                   COALESCE(a.days, 0) AS absence_days,
                   COALESCE(o.days, 0) AS time_off_days
              FROM emp e
              LEFT JOIN LATERAL ({wage}) w ON TRUE
              LEFT JOIN absence a ON a.employee_id = e.employee_id
              LEFT JOIN time_off o ON o.employee_id = e.employee_id
             WHERE {active}
        """.format(
            emp=self._ywt_emp_cte(ctx),
            leave_date=self._ywt_leave_date_sql(),
            bradford_filter=bradford_filter,
            last_change=self._ywt_last_change_sql("%(today)s::date"),
            contract_end=self._ywt_contract_end_sql("%(today)s::date"),
            wage=self._ywt_wage_sql("%(today)s::date"),
            active=self._ywt_active_at('today'),
        )
        params = self._ywt_params(ctx, today=today, y_from=today - relativedelta(years=1),
                                  bradford_type_ids=tuple(ctx['config']['bradford_type_ids']) or (0,))
        return self._ywt_fetch(query, params)

    @api.model
    def _ywt_risk_labels(self):
        return {
            'new_hire': _("New hire (less than 1 year)"),
            'no_change': _("No pay or position change for 2+ years"),
            'absence_high': _("Very frequent absences (Bradford 250+)"),
            'absence': _("Frequent absences (Bradford 50+)"),
            'no_manager': _("No manager assigned"),
            'pay_below_peers': _("Pay more than 15% below peers"),
            'contract_ending': _("Contract ends within 90 days"),
            'team_attrition': _("Department with high attrition"),
            'no_time_off': _("No time off in the last 12 months"),
        }

    @api.model
    def _ywt_risk_actions(self):
        return {
            'new_hire': _("Schedule an onboarding check-in"),
            'no_change': _("Discuss career path and growth plan"),
            'absence_high': _("Hold a wellbeing conversation"),
            'absence': _("Hold a wellbeing conversation"),
            'no_manager': _("Assign a manager"),
            'pay_below_peers': _("Review compensation"),
            'contract_ending': _("Decide on contract renewal"),
            'team_attrition': _("Review team climate with the manager"),
            'no_time_off': _("Encourage time off (burnout risk)"),
        }

    @api.model
    def _ywt_build_risk(self, ctx, departments):
        config = ctx['config']
        today = ctx['today']
        can_see_cost = ctx['can_see_cost']
        high_threshold, medium_threshold = config['risk_high_threshold'], config['risk_medium_threshold']
        labels, actions = self._ywt_risk_labels(), self._ywt_risk_actions()
        band_labels = {'high': _("High"), 'medium': _("Medium"), 'low': _("Low")}
        rows = self._ywt_query_risk_rows(ctx)

        # Peer pay: wages converted to one currency, grouped by job (department as fallback).
        company_cache = {}
        by_job, by_dept = defaultdict(list), defaultdict(list)
        for row in rows:
            row['wage_cmp'] = self._ywt_convert(float(row['wage'] or 0.0), row['company_id'], today, company_cache)
            if row['wage_cmp'] > 0:
                by_job[row['job_id']].append(row['wage_cmp'])
                by_dept[row['department_id']].append(row['wage_cmp'])
        job_medians = {k: median(v) for k, v in by_job.items() if len(v) >= MIN_PEERS}
        dept_medians = {k: median(v) for k, v in by_dept.items() if len(v) >= MIN_PEERS}
        alert_departments = {d['id'] for d in departments if d.get('attrition_alert')}

        items = []
        signal_counts = defaultdict(int)
        for row in rows:
            tenure_days = (today - row['join_date']).days
            signals = []
            if tenure_days < 365:
                signals.append('new_hire')
            last_change = row['last_change'] or row['join_date']
            if tenure_days >= 730 and (today - last_change).days >= 730:
                signals.append('no_change')
            bradford = float(row['spells']) ** 2 * float(row['absence_days'])
            if bradford >= 250:
                signals.append('absence_high')
            elif bradford >= 50:
                signals.append('absence')
            if not row['parent_id']:
                signals.append('no_manager')
            if row['wage_cmp'] > 0:
                peer_median = job_medians.get(row['job_id']) if row['job_id'] else None
                peer_median = peer_median or dept_medians.get(row['department_id'])
                if peer_median and row['wage_cmp'] < peer_median * PAY_BELOW_PEERS_RATIO:
                    signals.append('pay_below_peers')
            if row['contract_end'] and 0 <= (row['contract_end'] - today).days <= 90:
                signals.append('contract_ending')
            if (row['department_id'] or False) in alert_departments:
                signals.append('team_attrition')
            if tenure_days >= 365 and not row['time_off_days']:
                signals.append('no_time_off')
            if not can_see_cost:
                signals = [s for s in signals if s not in COST_SIGNALS]
            score = min(100, sum(RISK_WEIGHTS[s] for s in signals))
            band = 'high' if score >= high_threshold else 'medium' if score >= medium_threshold else 'low'
            for signal in signals:
                signal_counts[signal] += 1
            main_signal = min(signals, key=ACTION_PRIORITY.index) if signals else False
            items.append({
                'id': row['employee_id'],
                'department_id': row['department_id'] or False,
                'job_id': row['job_id'] or False,
                'tenure': round(tenure_days / 365.25, 1),
                'score': score,
                'band': band,
                'signal_keys': signals,
                'main_signal': main_signal,
            })

        items.sort(key=lambda i: (-i['score'], i['id']))
        top = [i for i in items if i['score'] > 0][:RISK_TOP_LIMIT]
        employee_names = self._ywt_names('hr.employee', [i['id'] for i in top])
        dept_names = self._ywt_names('hr.department', [i['department_id'] for i in items])
        job_names = self._ywt_names('hr.job', [i['job_id'] for i in top])
        unassigned = _("Unassigned")
        employees = []
        for item in top:
            employees.append(dict(
                item,
                name=employee_names.get(item['id'], ''),
                department=dept_names.get(item['department_id']) or unassigned,
                job=job_names.get(item['job_id'], ''),
                band_label=band_labels[item['band']],
                signals=[labels[s] for s in item['signal_keys']],
                action=actions[item['main_signal']] if item['main_signal'] else '',
            ))

        departments_risk = defaultdict(lambda: {'high': 0, 'medium': 0, 'low': 0, 'score_sum': 0, 'headcount': 0})
        for item in items:
            bucket = departments_risk[item['department_id']]
            bucket[item['band']] += 1
            bucket['score_sum'] += item['score']
            bucket['headcount'] += 1
        department_list = []
        for dept_id, bucket in departments_risk.items():
            department_list.append({
                'id': dept_id,
                'name': dept_names.get(dept_id) or unassigned,
                'high': bucket['high'],
                'medium': bucket['medium'],
                'low': bucket['low'],
                'headcount': bucket['headcount'],
                'avg_score': round(_safe_div(bucket['score_sum'], bucket['headcount']), 1),
            })
        department_list.sort(key=lambda d: (-d['high'], -d['avg_score'], d['name']))

        signal_list = []
        for key, count in signal_counts.items():
            signal_list.append({'key': key, 'label': labels[key], 'count': count, 'weight': RISK_WEIGHTS[key]})
        signal_list.sort(key=lambda s: -s['count'])
        summary = {band: sum(1 for i in items if i['band'] == band) for band in ('high', 'medium', 'low')}
        return {
            'summary': dict(summary, employees=len(items),
                            avg_score=round(_safe_div(sum(i['score'] for i in items), len(items)), 1)),
            'employees': employees,
            'high_ids': [i['id'] for i in items if i['band'] == 'high'],
            'departments': department_list[:TOP_LIMIT],
            'signals': signal_list,
            'thresholds': {'high': high_threshold, 'medium': medium_threshold},
            'pay_signals_hidden': not can_see_cost,
            'date_label': format_date(self.env, today),
        }

    # ------------------------------------------------------------------
    # HR alerts
    # ------------------------------------------------------------------
    @api.model
    def _ywt_query_alert_rows(self, ctx):
        query = """
            WITH {emp}
            SELECT e.employee_id, e.department_id, e.join_date, e.departure_date,
                   ({contract_end}) AS contract_end,
                   ({trial_end}) AS trial_end,
                   he.visa_expire, he.work_permit_expiration_date
              FROM emp e
              JOIN hr_employee he ON he.id = e.employee_id
             WHERE e.active AND {active}
        """.format(
            emp=self._ywt_emp_cte(ctx),
            contract_end=self._ywt_contract_end_sql("%(today)s::date"),
            trial_end=self._ywt_trial_end_sql("%(today)s::date"),
            active=self._ywt_active_at('today'),
        )
        return self._ywt_fetch(query, self._ywt_params(ctx, today=ctx['today']))

    @api.model
    def _ywt_build_alerts(self, ctx):
        today = ctx['today']
        horizon = ctx['config']['alert_days']
        horizon_end = today + relativedelta(days=horizon)
        types = {
            'contract_end': (_("Contract Ending"), 'fa-file-text-o', 'warning'),
            'trial_end': (_("Trial Period Ending"), 'fa-hourglass-end', 'info'),
            'visa': (_("Visa Expiry"), 'fa-id-card-o', 'danger'),
            'work_permit': (_("Work Permit Expiry"), 'fa-id-badge', 'danger'),
            'departure': (_("Planned Departure"), 'fa-sign-out', 'warning'),
            'anniversary': (_("Work Anniversary"), 'fa-trophy', 'success'),
        }
        expired_label = _("Expired")
        one_year_label = _("1 year")
        milestone_label = _("Milestone")
        rows = self._ywt_query_alert_rows(ctx)
        raw = []
        for row in rows:
            candidates = [
                ('contract_end', row['contract_end'], False),
                ('trial_end', row['trial_end'], False),
                ('visa', row['visa_expire'], True),
                ('work_permit', row['work_permit_expiration_date'], True),
                ('departure', row['departure_date'], False),
            ]
            years = relativedelta(today, row['join_date']).years
            anniversary = row['join_date'] + relativedelta(years=years)
            if anniversary < today:
                years += 1
                anniversary = row['join_date'] + relativedelta(years=years)
            if years >= 1:
                candidates.append(('anniversary', anniversary, False))
            for kind, when, overdue_allowed in candidates:
                if not when or when > horizon_end:
                    continue
                if when < today and not (overdue_allowed and (today - when).days <= OVERDUE_DAYS):
                    continue
                raw.append({
                    'employee_id': row['employee_id'],
                    'department_id': row['department_id'] or False,
                    'type': kind,
                    'date': when,
                    'years': years if kind == 'anniversary' else 0,
                })
        raw.sort(key=lambda a: (a['date'], a['type'], a['employee_id']))
        counts = defaultdict(int)
        for alert in raw:
            counts[alert['type']] += 1
        raw = raw[:ALERT_LIMIT]
        employee_names = self._ywt_names('hr.employee', [a['employee_id'] for a in raw])
        dept_names = self._ywt_names('hr.department', [a['department_id'] for a in raw])
        unassigned = _("Unassigned")
        items = []
        for alert in raw:
            label, icon, level = types[alert['type']]
            days_left = (alert['date'] - today).days
            detail = ''
            if alert['type'] == 'anniversary':
                detail = one_year_label if alert['years'] == 1 else _("%s years", alert['years'])
                if alert['years'] in MILESTONE_YEARS:
                    detail = "%s · %s" % (detail, milestone_label)
            elif days_left < 0:
                detail = expired_label
                level = 'danger'
            items.append({
                'id': alert['employee_id'],
                'name': employee_names.get(alert['employee_id'], ''),
                'department': dept_names.get(alert['department_id']) or unassigned,
                'type': alert['type'],
                'type_label': label,
                'icon': icon,
                'level': level,
                'date': fields.Date.to_string(alert['date']),
                'date_label': format_date(self.env, alert['date']),
                'days_left': days_left,
                'detail': detail,
                'milestone': alert['type'] == 'anniversary' and alert['years'] in MILESTONE_YEARS,
            })
        count_list = []
        for kind, (label, icon, level) in types.items():
            count_list.append({'type': kind, 'label': label, 'icon': icon, 'level': level,
                               'count': counts.get(kind, 0)})
        return {
            'horizon_days': horizon,
            'items': items,
            'counts': count_list,
            'total': sum(counts.values()),
            'within_30': sum(1 for i in items if i['type'] == 'contract_end' and i['days_left'] <= 30),
        }

    # ------------------------------------------------------------------
    # Unused leave liability (cost roles only)
    # ------------------------------------------------------------------
    @api.model
    def _ywt_query_liability_rows(self, ctx):
        type_filter = "AND a.holiday_status_id IN %(liability_type_ids)s" if ctx['config']['liability_type_ids'] else ""
        query = """
            WITH {emp},
            cur AS (SELECT e.* FROM emp e WHERE {active}),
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
                   {type_filter}
                 GROUP BY a.employee_id, a.holiday_status_id
            ),
            used AS (
                SELECT al.employee_id, al.holiday_status_id,
                       SUM(l.number_of_days) FILTER (WHERE l.state = 'validate') AS taken
                  FROM alloc al
                  JOIN hr_leave l
                    ON l.employee_id = al.employee_id
                   AND l.holiday_status_id = al.holiday_status_id
                   AND {leave_date} >= al.d_from
                 GROUP BY al.employee_id, al.holiday_status_id
            )
            SELECT al.employee_id, al.holiday_status_id, e.company_id, e.department_id,
                   al.allocated - COALESCE(u.taken, 0) AS remaining,
                   w.wage
              FROM alloc al
              JOIN cur e ON e.employee_id = al.employee_id
              LEFT JOIN used u
                ON u.employee_id = al.employee_id
               AND u.holiday_status_id = al.holiday_status_id
              LEFT JOIN LATERAL ({wage}) w ON TRUE
        """.format(
            emp=self._ywt_emp_cte(ctx),
            active=self._ywt_active_at('today'),
            requires_allocation=self._ywt_requires_allocation_sql(),
            type_filter=type_filter,
            leave_date=self._ywt_leave_date_sql(),
            wage=self._ywt_wage_sql("%(today)s::date"),
        )
        params = self._ywt_params(ctx, today=ctx['today'],
                                  liability_type_ids=tuple(ctx['config']['liability_type_ids']) or (0,))
        return self._ywt_fetch(query, params)

    @api.model
    def _ywt_build_liability(self, ctx):
        today = ctx['today']
        overhead = 1.0 + (ctx['config']['overhead_pct'] or 0.0) / 100.0
        rows = self._ywt_query_liability_rows(ctx)
        company_cache = {}
        by_type = defaultdict(lambda: {'days': 0.0, 'amount': 0.0, 'employees': set()})
        by_dept = defaultdict(lambda: {'days': 0.0, 'amount': 0.0, 'employees': set()})
        total_days = total_amount = days_without_wage = 0.0
        employees = set()
        for row in rows:
            remaining = max(float(row['remaining'] or 0.0), 0.0)
            if not remaining:
                continue
            wage = float(row['wage'] or 0.0)
            daily = wage * 12.0 / WORKING_DAYS_PER_YEAR * overhead
            amount = self._ywt_convert(remaining * daily, row['company_id'], today, company_cache)
            if not wage:
                days_without_wage += remaining
            total_days += remaining
            total_amount += amount
            employees.add(row['employee_id'])
            for bucket in (by_type[row['holiday_status_id']], by_dept[row['department_id'] or False]):
                bucket['days'] += remaining
                bucket['amount'] += amount
                bucket['employees'].add(row['employee_id'])
        type_names = self._ywt_names('hr.leave.type', by_type.keys())
        dept_names = self._ywt_names('hr.department', by_dept.keys())
        unassigned = _("Unassigned")

        def build(buckets, names, empty_label):
            items = []
            for key, bucket in buckets.items():
                items.append({
                    'id': key,
                    'name': names.get(key) or empty_label,
                    'days': round(bucket['days'], 1),
                    'amount': round(bucket['amount'], 2),
                    'employees': len(bucket['employees']),
                    'share': round(_safe_div(bucket['amount'], total_amount) * 100, 1),
                })
            return sorted(items, key=lambda i: (-i['amount'], -i['days']))

        return {
            'total': round(total_amount, 2),
            'days': round(total_days, 1),
            'employees': len(employees),
            'avg_per_employee': round(_safe_div(total_amount, len(employees)), 2),
            'days_without_wage': round(days_without_wage, 1),
            'by_type': build(by_type, type_names, ''),
            'by_department': build(by_dept, dept_names, unassigned)[:TOP_LIMIT],
            'date_label': format_date(self.env, today),
        }

    # ------------------------------------------------------------------
    # Gender pay gap (cost roles only)
    # ------------------------------------------------------------------
    @api.model
    def _ywt_query_pay_rows(self, ctx, at_date):
        query = """
            WITH {emp}
            SELECT e.employee_id, e.company_id, e.department_id, e.job_id, e.gender, w.wage
              FROM emp e
              JOIN LATERAL ({wage}) w ON TRUE
             WHERE {active} AND w.wage > 0
        """.format(emp=self._ywt_emp_cte(ctx), wage=self._ywt_wage_sql("%(at_date)s::date"),
                   active=self._ywt_active_at('at_date'))
        return self._ywt_fetch(query, self._ywt_params(ctx, at_date=at_date))

    @staticmethod
    def _ywt_gap(male, female):
        return round(_safe_div(male - female, male) * 100, 1) if male and female else None

    @api.model
    def _ywt_build_pay_gap(self, ctx):
        config = ctx['config']
        at_date = ctx['date_to']
        min_group, threshold = config['pay_gap_min_group'], config['pay_gap_threshold']
        company_cache = {}
        rows = self._ywt_query_pay_rows(ctx, at_date)
        wages = {'male': [], 'female': []}
        other_count = 0
        by_job = defaultdict(lambda: {'male': [], 'female': []})
        by_dept = defaultdict(lambda: {'male': [], 'female': []})
        population = []
        for row in rows:
            wage = self._ywt_convert(float(row['wage']), row['company_id'], at_date, company_cache)
            gender = row['gender']
            if gender not in wages:
                other_count += 1
                continue
            wages[gender].append(wage)
            by_job[row['job_id'] or False][gender].append(wage)
            by_dept[row['department_id'] or False][gender].append(wage)
            population.append((wage, gender))

        def stats(values):
            return {
                'count': len(values),
                'mean': round(mean(values), 2) if values else 0.0,
                'median': round(median(values), 2) if values else 0.0,
            }

        male, female = stats(wages['male']), stats(wages['female'])
        overall = {
            'male': male,
            'female': female,
            'other_count': other_count,
            'mean_gap': self._ywt_gap(male['mean'], female['mean']),
            'median_gap': self._ywt_gap(male['median'], female['median']),
        }
        overall['alert'] = bool(overall['median_gap'] is not None and abs(overall['median_gap']) >= threshold)

        # Quartile pay bands: share of women and men in each quarter of the pay distribution.
        population.sort(key=lambda p: p[0])
        quartiles = []
        quartile_labels = [_("Lower"), _("Lower Middle"), _("Upper Middle"), _("Upper")]
        size = len(population)
        for index, label in enumerate(quartile_labels):
            chunk = population[size * index // 4: size * (index + 1) // 4]
            women = sum(1 for p in chunk if p[1] == 'female')
            quartiles.append({
                'label': label,
                'count': len(chunk),
                'female_share': round(_safe_div(women, len(chunk)) * 100, 1),
                'male_share': round(_safe_div(len(chunk) - women, len(chunk)) * 100, 1) if chunk else 0.0,
            })

        def groups(buckets, names, empty_label):
            items, suppressed = [], 0
            for key, bucket in buckets.items():
                if len(bucket['male']) < min_group or len(bucket['female']) < min_group:
                    suppressed += 1
                    continue
                male_median, female_median = median(bucket['male']), median(bucket['female'])
                gap = self._ywt_gap(male_median, female_median)
                items.append({
                    'id': key,
                    'name': names.get(key) or empty_label,
                    'male_count': len(bucket['male']),
                    'female_count': len(bucket['female']),
                    'male_median': round(male_median, 2),
                    'female_median': round(female_median, 2),
                    'gap': gap,
                    'alert': bool(gap is not None and abs(gap) >= threshold),
                })
            items.sort(key=lambda i: (-abs(i['gap'] or 0), i['name']))
            return items, suppressed

        jobs, jobs_suppressed = groups(by_job, self._ywt_names('hr.job', by_job.keys()), _("No Job Position"))
        departments, depts_suppressed = groups(
            by_dept, self._ywt_names('hr.department', by_dept.keys()), _("Unassigned"))
        return {
            'overall': overall,
            'quartiles': quartiles,
            'jobs': jobs,
            'departments': departments,
            'suppressed_jobs': jobs_suppressed,
            'suppressed_departments': depts_suppressed,
            'min_group': min_group,
            'threshold': threshold,
            'date_label': format_date(self.env, at_date),
        }

    # ------------------------------------------------------------------
    # Integration
    # ------------------------------------------------------------------
    @api.model
    def _ywt_compute(self, ctx):
        data = super()._ywt_compute(ctx)
        data['risk'] = self._ywt_build_risk(ctx, data['departments'])
        data['alerts'] = self._ywt_build_alerts(ctx)
        data['liability'] = self._ywt_build_liability(ctx) if ctx['can_see_cost'] else False
        data['pay_gap'] = self._ywt_build_pay_gap(ctx) if ctx['can_see_cost'] else False
        self._ywt_add_pro_insights(ctx, data)
        return data

    @api.model
    def _ywt_add_pro_insights(self, ctx, data):
        insights = [i for i in data['insights'] if i['level'] != 'success']
        risk, alerts, pay_gap = data['risk'], data['alerts'], data['pay_gap']
        high = risk['summary']['high']
        if high:
            text = _("1 employee is at high risk of leaving: review the Retention Risk tab.") if high == 1 else _(
                "%(count)s employees are at high risk of leaving: review the Retention Risk tab.", count=high)
            insights.insert(0, {'level': 'danger', 'icon': 'fa-heartbeat', 'text': text})
        ending = alerts['within_30']
        if ending:
            text = _("1 contract ends within 30 days without a follow-up contract.") if ending == 1 else _(
                "%(count)s contracts end within 30 days without a follow-up contract.", count=ending)
            insights.append({'level': 'warning', 'icon': 'fa-file-text-o', 'text': text})
        if pay_gap and pay_gap['overall']['alert']:
            insights.append({'level': 'warning', 'icon': 'fa-balance-scale', 'text': _(
                "The median gender pay gap is %(gap)s%%, above the %(threshold)s%% threshold.",
                gap=pay_gap['overall']['median_gap'], threshold=pay_gap['threshold'])})
        if not insights:
            insights.append({'level': 'success', 'icon': 'fa-check-circle', 'text': _(
                "No unusual workforce movement detected for the selected period.")})
        data['insights'] = insights

    @api.model
    def get_drilldown_action(self, filters=None, kind='headcount', extra=None):
        if kind not in ('employee', 'risk_high'):
            return super().get_drilldown_action(filters, kind, extra)
        self._ywt_check_access()
        if not self.env.user.has_group('hr.group_hr_user'):
            raise AccessError(_("Opening employee details requires the Employees / Officer access right."))
        extra = extra or {}
        if kind == 'risk_high':
            ids = self.get_dashboard_data(filters)['risk']['high_ids']
            return {
                'type': 'ir.actions.act_window',
                'name': _("High Retention Risk"),
                'res_model': 'hr.employee',
                'views': [[False, LIST_VIEW], [False, 'form']],
                'domain': [('id', 'in', ids)],
                'context': {'create': False},
                'target': 'current',
            }
        ctx = self._ywt_prepare_context(filters)
        employee_id = int(extra.get('employee_id') or 0)
        self.env.flush_all()
        query = "WITH {emp} SELECT e.employee_id FROM emp e WHERE e.employee_id = %(x_employee_id)s".format(
            emp=self._ywt_emp_cte(ctx))
        self.env.cr.execute(query, self._ywt_params(ctx, x_employee_id=employee_id))
        if not self.env.cr.fetchone():
            raise AccessError(_("This employee is outside of your HR Analytics scope."))
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'res_id': employee_id,
            'views': [[False, 'form']],
            'context': {'active_test': False},
            'target': 'current',
        }
