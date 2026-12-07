# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from .common import YwtHrAnalyticsCommon


@tagged('post_install', '-at_install', 'ywt_hr_analytics')
class TestYwtHrAnalytics(YwtHrAnalyticsCommon):

    def _data(self, user=None, **filters):
        base = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end,
                'company_ids': [self.company.id], 'comparison': 'none'}
        base.update(filters)
        dashboard = self.Dashboard.with_user(user) if user else self.Dashboard
        return dashboard.with_context(allowed_company_ids=[self.company.id]).get_dashboard_data(
            base, force_refresh=True)

    # ------------------------------------------------------------ headcount
    def test_headcount_joiners_leavers(self):
        data = self._data()
        stats = data['stats']
        # Opening: alice, bob, carol, dave (dave leaves during the period).
        self.assertEqual(stats['opening'], 4)
        # Closing: alice, bob, carol, erin (joined in the period).
        self.assertEqual(stats['closing'], 4)
        self.assertEqual(stats['joiners'], 1)
        self.assertEqual(stats['leavers'], 1)
        self.assertEqual(data['kpis']['headcount']['value'], 4)
        # Frank was archived without departure date: ignored everywhere.
        self.assertNotIn('Frank', [l['name'] for l in data['attrition']['recent_leavers']])

    def test_department_breakdown(self):
        data = self._data()
        by_name = {d['name']: d for d in data['departments']}
        self.assertEqual(by_name[self.dept_sales.display_name]['headcount'], 2)
        # Carol belongs to the Lab sub-department: departments are reported on their own members.
        self.assertEqual(by_name[self.dept_rd.display_name]['headcount'], 1)
        self.assertEqual(by_name[self.dept_lab.display_name]['headcount'], 1)
        self.assertEqual(by_name[self.dept_sales.display_name]['leavers'], 1)
        self.assertAlmostEqual(sum(d['share'] for d in data['departments']), 100.0, delta=0.5)

    def test_department_filter_includes_children(self):
        data = self._data(department_ids=[self.dept_rd.id])
        self.assertEqual(data['stats']['closing'], 2)
        self.env['ir.config_parameter'].sudo().set_param(
            'ywt_hr_analytics_dashboard.exclude_sub_departments', 'True')
        data = self._data(department_ids=[self.dept_rd.id])
        self.assertEqual(data['stats']['closing'], 1)

    def test_attrition_rate_and_exclusion(self):
        data = self._data()
        self.assertGreater(data['kpis']['attrition_rate']['value'], 0)
        self.assertEqual(data['stats']['voluntary_leavers'], 1)
        # Excluding the reason removes the leaver from the rate but keeps it in the list.
        self.env['ir.config_parameter'].sudo().set_param(
            'ywt_hr_analytics_dashboard.attrition_excluded_reason_ids', str(self.reason_resigned.id))
        data = self._data()
        self.assertEqual(data['kpis']['attrition_rate']['value'], 0)
        self.assertEqual(data['stats']['leavers'], 1)
        self.assertTrue(data['attrition']['reasons'][0]['excluded'])

    def test_trend_months(self):
        data = self._data()
        self.assertEqual(len(data['trend']), 12)
        self.assertEqual(sum(m['joiners'] for m in data['trend']), 1)
        self.assertEqual(sum(m['leavers'] for m in data['trend']), 1)
        self.assertEqual(data['trend'][-1]['closing'], 4)

    def test_comparison(self):
        data = self._data(comparison='previous_period')
        self.assertTrue(data['trend_compare'])
        headcount = data['kpis']['headcount']
        self.assertIsNotNone(headcount['previous'])
        self.assertEqual(headcount['delta'], headcount['value'] - headcount['previous'])

    def test_distribution(self):
        data = self._data()
        dist = data['distribution']
        self.assertEqual(sum(b['count'] for b in dist['tenure']), 4)
        self.assertEqual(sum(b['count'] for b in dist['age']), 4)
        self.assertEqual(len(dist['tenure']), 5)

    def test_band_tags(self):
        Band = self.env['ywt.hr.analytics.band']
        two = Band.with_context(default_band_type='tenure').name_create('2')[0]
        seven = Band.with_context(default_band_type='tenure').name_create('7 years')[0]
        self.env['ir.config_parameter'].sudo().set_param(
            'ywt_hr_analytics_dashboard.tenure_band_ids', '%s,%s' % (seven, two))
        tenure = self._data()['distribution']['tenure']
        self.assertEqual(len(tenure), 3)
        self.assertEqual(sum(b['count'] for b in tenure), 4)
        # Typing an existing limit selects it instead of creating a duplicate.
        self.assertEqual(Band.with_context(default_band_type='tenure').name_create('7')[0], seven)
        age = Band.with_context(default_band_type='age').name_create('42')[0]
        self.assertEqual(Band.browse(age).band_type, 'age')
        with self.assertRaises(UserError):
            Band.name_create('abc')

    def test_band_defaults_selected_on_install(self):
        params = self.env['ir.config_parameter'].sudo()
        tenure = self.env['ywt.hr.analytics.band'].browse(
            [int(i) for i in params.get_param('ywt_hr_analytics_dashboard.tenure_band_ids').split(',')])
        self.assertEqual(tenure.mapped('value'), [1, 3, 5, 10])

    # ----------------------------------------------------------------- cost
    def test_cost_visible_to_cost_analyst(self):
        data = self._data(user=self.cost_user)
        self.assertTrue(data['meta']['can_see_cost'])
        cost = data['cost']
        self.assertAlmostEqual(cost['total'], 3000 + 4000 + 5000, places=2)
        self.assertEqual(cost['missing_contract'], 1)
        self.assertIn('monthly_cost', data['kpis'])

    def test_cost_overhead(self):
        self.env['ir.config_parameter'].sudo().set_param('ywt_hr_analytics_dashboard.cost_overhead_pct', '10')
        data = self._data(user=self.cost_user)
        self.assertAlmostEqual(data['cost']['total'], 12000 * 1.1, places=2)

    def test_cost_hidden_from_viewer(self):
        data = self._data(user=self.viewer)
        self.assertFalse(data['meta']['can_see_cost'])
        self.assertFalse(data['cost'])
        self.assertNotIn('monthly_cost', data['kpis'])
        self.assertTrue(all('monthly_cost' not in d for d in data['departments']))

    def test_cost_group_setting(self):
        group = self.env.ref('hr.group_hr_manager')
        self.env['ir.config_parameter'].sudo().set_param('ywt_hr_analytics_dashboard.cost_group_ids', str(group.id))
        self.viewer.write({'groups_id': [(4, group.id)]})
        data = self._data(user=self.viewer)
        self.assertTrue(data['meta']['can_see_cost'])

    # --------------------------------------------------------------- access
    def test_access_denied_without_group(self):
        outsider = new_test_user(self.env, login='ywt_outsider', groups='base.group_user',
                                 company_id=self.company.id)
        with self.assertRaises(AccessError):
            self.Dashboard.with_user(outsider).get_filter_options()

    def test_restrict_to_managed_departments(self):
        self.env['ir.config_parameter'].sudo().set_param('ywt_hr_analytics_dashboard.viewer_scope', 'departments')
        data = self._data(user=self.viewer)
        self.assertTrue(data['meta']['no_department_access'])
        self.assertEqual(data['stats']['closing'], 0)
        self.dept_sales.manager_id = self.viewer_employee
        data = self._data(user=self.viewer)
        self.assertFalse(data['meta']['no_department_access'])
        self.assertEqual(data['stats']['closing'], 2)

    # ---------------------------------------------------------------- leave
    def test_leave_analytics(self):
        data = self._data()
        leave = data['leave']
        self.assertAlmostEqual(leave['days'], 3.0, places=1)
        self.assertEqual(leave['requests'], 2)
        self.assertGreater(leave['absence_rate'], 0)
        self.assertEqual(len(leave['bradford']), 1)
        self.assertEqual(leave['bradford'][0]['spells'], 2)
        balance = {b['id']: b for b in leave['balances']}[self.leave_type.id]
        self.assertAlmostEqual(balance['allocated'], 20.0, places=1)
        self.assertAlmostEqual(balance['taken'], 3.0, places=1)
        self.assertAlmostEqual(balance['remaining'], 17.0, places=1)

    # ----------------------------------------------------- drill-down/export
    def test_drilldown_action(self):
        filters = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end,
                   'comparison': 'none'}
        dashboard = self.Dashboard.with_context(allowed_company_ids=[self.company.id])
        action = dashboard.get_drilldown_action(filters, 'headcount', {'department_id': self.dept_sales.id})
        ids = action['domain'][0][2]
        self.assertEqual(set(ids), set((self.alice | self.erin).ids))
        action = dashboard.get_drilldown_action(filters, 'leavers', {})
        self.assertEqual(action['domain'][0][2], self.dave.ids)
        action = dashboard.get_drilldown_action(filters, 'leaves', {})
        self.assertEqual(action['res_model'], 'hr.leave')
        self.assertEqual(len(action['domain'][0][2]), 2)

    def test_export_xlsx(self):
        filters = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end}
        filename, content = self.env['ywt.hr.analytics.export'].with_context(
            allowed_company_ids=[self.company.id]).export_xlsx(filters)
        self.assertTrue(filename.endswith('.xlsx'))
        self.assertEqual(content[:2], b'PK')

    def test_snapshots(self):
        count = self.env['ywt.hr.analytics.snapshot']._ywt_rebuild(months=3)
        self.assertGreater(count, 0)
        snapshots = self.env['ywt.hr.analytics.snapshot'].search([
            ('date', '=', fields.Date.today().replace(day=1)), ('company_id', '=', self.company.id)])
        self.assertEqual(sum(snapshots.mapped('headcount')), len(self._current_employees()))

    def test_filter_options_and_periods(self):
        options = self.Dashboard.get_filter_options()
        self.assertIn('last_12_months', [p['key'] for p in options['periods']])
        today = fields.Date.today()
        start, end = self.Dashboard._ywt_resolve_period('last_12_months')
        self.assertEqual(end, today)
        self.assertEqual(start, today.replace(day=1) - relativedelta(months=11))
        start, end = self.Dashboard._ywt_resolve_period('last_month')
        self.assertEqual(end, today.replace(day=1) - timedelta(days=1))
        cmp_start, cmp_end = self.Dashboard._ywt_comparison_range('previous_year', date(2025, 1, 1), date(2025, 3, 31))
        self.assertEqual((cmp_start, cmp_end), (date(2024, 1, 1), date(2024, 3, 31)))
