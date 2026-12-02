# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
from dateutil.relativedelta import relativedelta

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import YwtHrAnalyticsCommon

PREFIX = 'ywt_hr_analytics_dashboard.'


@tagged('post_install', '-at_install', 'ywt_hr_analytics')
class TestYwtHrAnalyticsInsights(YwtHrAnalyticsCommon):

    def _data(self, user=None, **filters):
        base = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end,
                'company_ids': [self.company.id], 'comparison': 'none'}
        base.update(filters)
        dashboard = self.Dashboard.with_user(user) if user else self.Dashboard
        return dashboard.with_context(allowed_company_ids=[self.company.id]).get_dashboard_data(
            base, force_refresh=True)

    def _param(self, key, value):
        self.env['ir.config_parameter'].sudo().set_param(PREFIX + key, value)

    @staticmethod
    def _risk_by_id(data):
        return {item['id']: item for item in data['risk']['employees']}

    # ------------------------------------------------------------ viewer scope
    def test_scope_direct_and_indirect_reports(self):
        self._param('viewer_scope', 'team')
        data = self._data(user=self.viewer)
        self.assertTrue(data['meta']['no_department_access'])
        self.carol.parent_id = self.viewer_employee
        self.bob.parent_id = self.carol
        data = self._data(user=self.viewer)
        self.assertFalse(data['meta']['no_department_access'])
        # Carol reports to the viewer, Bob reports to Carol (indirect report).
        self.assertEqual(data['stats']['closing'], 2)

    def test_scope_departments_and_reports(self):
        self._param('viewer_scope', 'departments_team')
        self.dept_sales.manager_id = self.viewer_employee
        self.carol.parent_id = self.viewer_employee
        data = self._data(user=self.viewer)
        # Alice and Erin (managed department) + Carol (report).
        self.assertEqual(data['stats']['closing'], 3)
        options = self.Dashboard.with_user(self.viewer).with_context(
            allowed_company_ids=[self.company.id]).get_filter_options()
        self.assertTrue(options['restricted'])
        self.assertEqual({d['id'] for d in options['departments']}, {self.dept_sales.id, self.dept_lab.id})

    def test_scope_ignored_for_cost_analyst(self):
        self._param('viewer_scope', 'team')
        data = self._data(user=self.cost_user)
        self.assertFalse(data['meta']['restricted'])
        self.assertEqual(data['stats']['closing'], 4)

    # ---------------------------------------------------------- retention risk
    def test_retention_risk_signals(self):
        self._param('risk_medium_threshold', '25')
        data = self._data()
        risk = data['risk']
        self.assertEqual(risk['summary']['employees'], 4)
        by_id = self._risk_by_id(data)
        self.assertIn('new_hire', by_id[self.erin.id]['signal_keys'])
        self.assertIn('no_change', by_id[self.alice.id]['signal_keys'])
        self.assertIn('no_time_off', by_id[self.bob.id]['signal_keys'])
        self.assertNotIn('no_time_off', by_id[self.alice.id]['signal_keys'])
        for employee in (self.alice, self.bob, self.carol, self.erin):
            self.assertIn('no_manager', by_id[employee.id]['signal_keys'])
        self.assertEqual(by_id[self.alice.id]['score'], 30)
        self.assertEqual(by_id[self.alice.id]['band'], 'medium')
        self.assertEqual(by_id[self.bob.id]['band'], 'low')
        self.assertTrue(by_id[self.erin.id]['action'])

    def test_retention_risk_contract_ending_and_high_band(self):
        self._ywt_set_contract_end(self.bob_contract, self.today + relativedelta(days=20))
        self._param('risk_medium_threshold', '20')
        self._param('risk_high_threshold', '30')
        data = self._data()
        by_id = self._risk_by_id(data)
        self.assertIn('contract_ending', by_id[self.bob.id]['signal_keys'])
        self.assertEqual(by_id[self.bob.id]['band'], 'high')
        self.assertIn(self.bob.id, data['risk']['high_ids'])
        self.assertIn('fa-heartbeat', [i['icon'] for i in data['insights']])

    def test_retention_risk_pay_signal_visibility(self):
        self.assertTrue(self._data(user=self.viewer)['risk']['pay_signals_hidden'])
        self.assertFalse(self._data(user=self.cost_user)['risk']['pay_signals_hidden'])

    # ------------------------------------------------------------------ alerts
    def test_alerts(self):
        self._ywt_set_contract_end(self.bob_contract, self.today + relativedelta(days=20))
        self.alice.visa_expire = self.today + relativedelta(days=10)
        self.erin.work_permit_expiration_date = self.today - relativedelta(days=5)
        data = self._data()
        alerts = data['alerts']
        found = {(a['type'], a['id']): a for a in alerts['items']}
        self.assertEqual(found[('contract_end', self.bob.id)]['days_left'], 20)
        self.assertEqual(found[('visa', self.alice.id)]['days_left'], 10)
        self.assertEqual(found[('work_permit', self.erin.id)]['level'], 'danger')
        # Alice joined 3 years ago next month; Bob's first anniversary is more than 90 days away.
        self.assertIn(('anniversary', self.alice.id), found)
        self.assertNotIn(('anniversary', self.bob.id), found)
        self.assertEqual(alerts['within_30'], 1)
        ids = {a['id'] for a in alerts['items']}
        self.assertNotIn(self.dave.id, ids)
        self.assertNotIn(self.frank.id, ids)
        counts = {c['type']: c['count'] for c in alerts['counts']}
        self.assertEqual(counts['visa'], 1)

    def test_alert_horizon(self):
        self.alice.visa_expire = self.today + relativedelta(days=60)
        self._param('alert_days', '30')
        found = {(a['type'], a['id']) for a in self._data()['alerts']['items']}
        self.assertNotIn(('visa', self.alice.id), found)

    # --------------------------------------------------------- leave liability
    def test_leave_liability(self):
        data = self._data(user=self.cost_user)
        liability = data['liability']
        self.assertAlmostEqual(liability['days'], 17.0, places=1)
        self.assertAlmostEqual(liability['total'], 17 * 3000 * 12 / 260.0, places=1)
        self.assertEqual(liability['employees'], 1)
        self.assertEqual(liability['by_type'][0]['id'], self.leave_type.id)
        self.assertFalse(self._data(user=self.viewer)['liability'])

    # ----------------------------------------------------------------- pay gap
    def test_pay_gap(self):
        data = self._data(user=self.cost_user)
        pay = data['pay_gap']
        overall = pay['overall']
        self.assertEqual(overall['female']['count'], 1)
        self.assertEqual(overall['male']['count'], 2)
        self.assertAlmostEqual(overall['median_gap'], round((4500 - 3000) / 4500 * 100, 1))
        self.assertTrue(overall['alert'])
        self.assertEqual(len(pay['quartiles']), 4)
        # Default minimum group size (3) hides every group of this small dataset.
        self.assertFalse(pay['departments'])
        self.assertGreater(pay['suppressed_departments'], 0)
        self._param('pay_gap_min_group', '1')
        pay = self._data(user=self.cost_user)['pay_gap']
        sales = {d['id']: d for d in pay['departments']}[self.dept_sales.id]
        self.assertAlmostEqual(sales['gap'], 40.0)
        self.assertFalse(self._data(user=self.viewer)['pay_gap'])

    # ---------------------------------------------------------- drill & export
    def test_employee_drilldown_respects_scope(self):
        officer = new_test_user(self.env, login='ywt_hr_officer', groups='hr.group_hr_user',
                                company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        manager = self.env['hr.employee'].create({
            'name': 'Officer Manager', 'company_id': self.company.id, 'user_id': officer.id,
            'employee_type': 'contractor'})
        self.carol.parent_id = manager
        self._param('viewer_scope', 'team')
        filters = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end}
        dashboard = self.Dashboard.with_user(officer).with_context(allowed_company_ids=[self.company.id])
        action = dashboard.get_drilldown_action(filters, 'employee', {'employee_id': self.carol.id})
        self.assertEqual(action['res_id'], self.carol.id)
        with self.assertRaises(AccessError):
            dashboard.get_drilldown_action(filters, 'employee', {'employee_id': self.alice.id})

    def test_export_contains_new_sheets(self):
        filters = {'period': 'custom', 'date_from': self.period_start, 'date_to': self.period_end}
        _filename, content = self.env['ywt.hr.analytics.export'].with_user(self.cost_user).with_context(
            allowed_company_ids=[self.company.id]).export_xlsx(filters)
        for sheet in (b'Retention Risk', b'Alerts', b'Leave Liability', b'Pay Equity'):
            self.assertIn(sheet, self._xlsx_sheet_names(content))

    @staticmethod
    def _xlsx_sheet_names(content):
        import io
        import zipfile
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return archive.read('xl/workbook.xml')
