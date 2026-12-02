from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestNexaContractRenewal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.company
        cls.company.write({
            'nex_renew_notice_weeks': 6,
            'nex_renew_emails': False,
            'nex_renew_pic_department_ids': [(5, 0, 0)],
            'nex_renew_pic_employee_ids': [(5, 0, 0)],
            'nex_renew_use_appraisal': True,
            'nex_renew_use_meeting': True,
            'email': 'company@example.com',
        })
        cls.today = fields.Date.context_today(cls.env['nex.contract.renewal'])
        cls.manager = new_test_user(
            cls.env, login='nex_rn_manager', name='NEX Contract Manager',
            email='nex.manager@example.com', groups='hr_contract.group_hr_contract_manager',
            company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.officer = new_test_user(
            cls.env, login='nex_rn_officer', name='NEX HR Officer',
            groups='hr.group_hr_user', company_id=cls.company.id,
            company_ids=[(6, 0, cls.company.ids)])
        Employee = cls.env['hr.employee']
        cls.emp_officer = Employee.create({'name': 'NEX Officer', 'user_id': cls.officer.id})
        cls.emp_plain = Employee.create({'name': 'NEX Plain Employee'})
        cls.emp_soon = Employee.create({'name': 'NEX Soon'})
        cls.emp_urgent = Employee.create({'name': 'NEX Urgent'})
        cls.emp_far = Employee.create({'name': 'NEX Far'})
        cls.emp_next = Employee.create({'name': 'NEX Next'})
        soon_end = cls.today + timedelta(days=20)
        cls.c_soon = cls._contract(cls.emp_soon, soon_end - relativedelta(years=1) + timedelta(days=1), soon_end)
        cls.c_urgent = cls._contract(cls.emp_urgent, cls.today - timedelta(days=170), cls.today + timedelta(days=5))
        cls.c_far = cls._contract(cls.emp_far, cls.today - timedelta(days=30), cls.today + timedelta(days=120))
        cls.c_next = cls._contract(cls.emp_next, cls.today - timedelta(days=200), cls.today + timedelta(days=10))
        cls._contract(cls.emp_next, cls.today + timedelta(days=11), cls.today + timedelta(days=375), state='draft')
        cls.Renewal = cls.env['nex.contract.renewal'].with_user(cls.manager)

    @classmethod
    def _contract(cls, employee, start, end, state='open'):
        return cls.env['hr.contract'].create({
            'name': f'Contract {employee.name}',
            'employee_id': employee.id,
            'date_start': start,
            'date_end': end,
            'wage': 1000,
            'state': state,
            'hr_responsible_id': cls.manager.id,
        })

    def _wizard(self, contract, stage, **vals):
        return self.env['nex.contract.renewal.wizard'].with_user(self.manager).with_context(
            default_contract_id=contract.id, default_stage=stage).create(vals)

    def _row(self, contract):
        rows = self.Renewal.get_dashboard_data()['rows']
        return next((r for r in rows if r['contract_id'] == contract.id), None)

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    def test_dashboard_lists_contracts_ending_soon(self):
        data = self.Renewal.get_dashboard_data()
        self.assertTrue(data['visible'])
        self.assertEqual(data['weeks'], 6)
        ids = [r['contract_id'] for r in data['rows']]
        self.assertIn(self.c_soon.id, ids)
        self.assertIn(self.c_urgent.id, ids)
        self.assertNotIn(self.c_far.id, ids, 'ends after the notice period')
        self.assertNotIn(self.c_next.id, ids, 'a following contract already exists')
        self.assertLess(ids.index(self.c_urgent.id), ids.index(self.c_soon.id), 'sorted by end date')
        row = self._row(self.c_soon)
        self.assertEqual(row['stage'], 'new')
        self.assertEqual(row['days_left'], 20)
        self.assertEqual(row['allowed_stages'], ['appraisal', 'not_renewed'])
        self.assertEqual([s['key'] for s in row['steps']], ['appraisal', 'meeting', 'renewed'])
        self.assertEqual(row['steps'][0]['status'], 'next')
        self.assertIn(self.emp_officer.id, [p['id'] for p in data['pic_options']])
        self.assertNotIn(self.emp_plain.id, [p['id'] for p in data['pic_options']])
        self.assertFalse(self.Renewal.search([]), 'reading the dashboard creates nothing')

    def test_notice_weeks_per_company(self):
        self.company.nex_renew_notice_weeks = 20
        self.assertIsNotNone(self._row(self.c_far))
        self.company.nex_renew_notice_weeks = 1
        self.assertIsNotNone(self._row(self.c_urgent))
        self.assertIsNone(self._row(self.c_soon))

    def test_dashboard_hidden_without_contract_rights(self):
        Renewal = self.env['nex.contract.renewal'].with_user(self.officer)
        self.assertEqual(Renewal.get_dashboard_data(), {'visible': False, 'rows': []})
        with self.assertRaises(AccessError):
            Renewal.set_dashboard_pic(self.c_soon.id, self.emp_officer.id)
        with self.assertRaises(AccessError):
            Renewal.search([])

    def test_assign_person_in_charge(self):
        res = self.Renewal.set_dashboard_pic(self.c_soon.id, self.emp_officer.id)
        self.assertEqual(res['id'], self.emp_officer.id)
        renewal = self.Renewal._nex_find(self.c_soon)
        self.assertEqual(renewal.pic_id, self.emp_officer)
        self.assertEqual(renewal.date_end, self.c_soon.date_end)
        self.assertEqual(self._row(self.c_soon)['pic_id'], self.emp_officer.id)
        with self.assertRaises(UserError):
            self.Renewal.set_dashboard_pic(self.c_soon.id, self.emp_plain.id)
        self.Renewal.set_dashboard_pic(self.c_soon.id, 0)
        self.assertFalse(renewal.pic_id)

    def test_pic_departments_setting(self):
        hr_dept = self.env['hr.department'].create({'name': 'NEX People'})
        sub_dept = self.env['hr.department'].create({'name': 'NEX Payroll Team', 'parent_id': hr_dept.id})
        self.emp_plain.department_id = sub_dept
        self.company.nex_renew_pic_department_ids = hr_dept
        options = [p['id'] for p in self.Renewal.get_dashboard_data()['pic_options']]
        self.assertEqual(options, [self.emp_plain.id])

        settings = self.env['res.config.settings'].create({
            'nex_renew_pic_employee_ids': [(6, 0, self.emp_far.ids)],
        })
        settings.execute()
        options = [p['id'] for p in self.Renewal.get_dashboard_data()['pic_options']]
        self.assertEqual(sorted(options), sorted([self.emp_plain.id, self.emp_far.id]),
                         'departments and employees of the settings')
        self.company.nex_renew_pic_department_ids = False
        options = [p['id'] for p in self.Renewal.get_dashboard_data()['pic_options']]
        self.assertEqual(options, [self.emp_far.id], 'employees of the settings only')
        self.Renewal.set_dashboard_pic(self.c_soon.id, self.emp_far.id)
        with self.assertRaises(UserError):
            self.Renewal.set_dashboard_pic(self.c_soon.id, self.emp_officer.id)

    # ------------------------------------------------------------------
    # Reminder
    # ------------------------------------------------------------------

    def _reminders(self):
        return self.env['mail.mail'].search([('model', '=', 'nex.contract.renewal')])

    def test_reminder_sent_once_per_contract(self):
        self.company.nex_renew_emails = 'hr@example.com; boss@example.com'
        self.env['nex.contract.renewal']._cron_nex_send_reminders()
        mails = self._reminders()
        self.assertEqual(len(mails), 2)
        self.assertEqual(set(mails.mapped('email_to')), {'hr@example.com,boss@example.com'})
        renewal = self.Renewal._nex_find(self.c_urgent)
        self.assertEqual(renewal.notified_date, self.today)
        self.assertIn(self.emp_urgent.name, mails.filtered(lambda m: m.res_id == renewal.id).subject)
        self.assertFalse(self.Renewal._nex_find(self.c_far))
        self.env['nex.contract.renewal']._cron_nex_send_reminders()
        self.assertEqual(len(self._reminders()), 2, 'no second reminder')

    def test_reminder_falls_back_to_hr_responsible(self):
        self.env['nex.contract.renewal']._cron_nex_send_reminders()
        self.assertEqual(set(self._reminders().mapped('email_to')), {'nex.manager@example.com'})

    def test_reminder_skips_decided_renewal(self):
        self._wizard(self.c_urgent, 'not_renewed').action_confirm()
        self.env['nex.contract.renewal']._cron_nex_send_reminders()
        self.assertEqual(self._reminders().mapped('res_id'), [self.Renewal._nex_find(self.c_soon).id])

    # ------------------------------------------------------------------
    # Steps
    # ------------------------------------------------------------------

    def test_steps_cannot_be_skipped(self):
        with self.assertRaises(UserError):
            self._wizard(self.c_soon, 'meeting', meeting_date=self.today,
                         meeting_pic_id=self.emp_officer.id).action_confirm()
        with self.assertRaises(UserError):
            self._wizard(self.c_soon, 'renewed').action_confirm()

    def test_full_renewal(self):
        contract = self.c_soon
        old_end = contract.date_end
        self._wizard(contract, 'appraisal', appraisal_sent_date=self.today - timedelta(days=3),
                     appraisal_returned_date=self.today).action_confirm()
        renewal = self.Renewal._nex_find(contract)
        self.assertEqual(renewal.stage, 'appraisal')
        self.assertEqual(self._row(contract)['allowed_stages'], ['meeting', 'not_renewed'])

        with self.assertRaises(UserError, msg='a meeting is led by an HR employee'):
            self._wizard(contract, 'meeting', meeting_date=self.today,
                         meeting_pic_id=self.emp_plain.id).action_confirm()
        self._wizard(contract, 'meeting', meeting_date=self.today + timedelta(days=1),
                     meeting_pic_id=self.emp_officer.id).action_confirm()
        self.assertEqual(renewal.stage, 'meeting')
        self.assertEqual(renewal.appraisal_timing, 'on_time')

        new_end = old_end + relativedelta(years=1)
        wizard = self._wizard(contract, 'renewed')
        self.assertEqual(wizard.new_date_end, new_end, 'same length proposed')
        wizard.action_confirm()
        self.assertEqual(renewal.stage, 'renewed')
        self.assertEqual(renewal.new_date_end, new_end)
        self.assertEqual(renewal.duration_months, 12)
        self.assertEqual(renewal.renewal_timing, 'on_time')
        self.assertEqual(contract.date_end, new_end)
        self.assertEqual(contract.state, 'open')
        self.assertIsNone(self._row(contract), 'the new end date is outside the notice period')
        self.assertFalse(self.Renewal._nex_find(contract), 'the new end date starts a new renewal')
        self.assertEqual(contract.nex_renewal_count, 1)
        with self.assertRaises(UserError):
            renewal.action_nex_next_step()

    def test_new_end_date_must_be_later(self):
        self.company.write({'nex_renew_use_appraisal': False, 'nex_renew_use_meeting': False})
        with self.assertRaises(UserError):
            self._wizard(self.c_soon, 'renewed', new_date_end=self.c_soon.date_end).action_confirm()

    def test_steps_switched_off(self):
        self.company.write({'nex_renew_use_appraisal': False, 'nex_renew_use_meeting': False})
        row = self._row(self.c_soon)
        self.assertEqual(row['allowed_stages'], ['renewed', 'not_renewed'])
        self.assertEqual([s['key'] for s in row['steps']], ['renewed'])
        new_end = self.c_soon.date_end + timedelta(days=180)
        self._wizard(self.c_soon, 'renewed', new_date_end=new_end).action_confirm()
        self.assertEqual(self.c_soon.date_end, new_end)

    def test_not_renewed_keeps_contract_running(self):
        self._wizard(self.c_soon, 'not_renewed').action_confirm()
        renewal = self.Renewal._nex_find(self.c_soon)
        self.assertEqual(renewal.stage, 'not_renewed')
        self.assertTrue(self.emp_soon.active)
        self.assertEqual(self.c_soon.state, 'open')
        row = self._row(self.c_soon)
        self.assertEqual(row['allowed_stages'], [])
        with self.assertRaises(UserError):
            self.env['nex.contract.renewal.wizard'].with_user(self.manager)._nex_open_action(self.c_soon)

    def test_not_renewed_registers_departure(self):
        reason = self.env.ref('hr.departure_resigned')
        departure = self.today + timedelta(days=3)
        self._wizard(self.c_soon, 'not_renewed', register_departure=True,
                     departure_reason_id=reason.id, departure_date=departure).action_confirm()
        renewal = self.Renewal.search([('contract_id', '=', self.c_soon.id)])
        self.assertEqual(renewal.stage, 'not_renewed')
        self.assertEqual(renewal.departure_date, departure)
        self.assertFalse(self.emp_soon.active)
        self.assertEqual(self.emp_soon.departure_reason_id, reason)
        self.assertEqual(self.c_soon.date_end, departure)
        self.assertEqual(self.c_soon.state, 'close')

    def test_open_step_from_contract(self):
        action = self.c_soon.with_user(self.manager).action_nex_renewal_step()
        self.assertEqual(action['res_model'], 'nex.contract.renewal.wizard')
        self.assertEqual(action['context']['default_stage'], 'appraisal')
        self.assertEqual(self.c_soon.with_user(self.manager).nex_renewal_stage, False)
        action = self.c_soon.with_user(self.manager).action_nex_not_renewed()
        self.assertEqual(action['context']['default_stage'], 'not_renewed')
        with self.assertRaises(UserError):
            self.env['nex.contract.renewal.wizard'].with_user(self.manager)._nex_open_action(self.c_soon, 'meeting')
        with self.assertRaises(UserError, msg='a contract without end date has nothing to renew'):
            self.c_far.with_user(self.manager).date_end = False
            self.c_far.with_user(self.manager).action_nex_renewal_step()

    def test_department_follows_employee(self):
        dept = self.env['hr.department'].create({'name': 'NEX Sales'})
        self.emp_soon.department_id = dept
        renewal = self.Renewal._nex_get_or_create(self.c_soon)
        self.assertEqual(renewal.department_id, dept)
        self.assertEqual(self._row(self.c_soon)['department'], 'NEX Sales')
        renewal.action_nex_not_renewed()
        self.assertEqual(renewal.action_nex_next_step()['context']['default_stage'], 'appraisal')

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def test_export_xlsx(self):
        self.Renewal.set_dashboard_pic(self.c_soon.id, self.emp_officer.id)
        self.Renewal.set_dashboard_pic(self.c_urgent.id, self.emp_officer.id)
        content = self.Renewal.search([])._nex_export_xlsx()
        self.assertTrue(content.startswith(b'PK'), 'xlsx is a zip file')
        action = self.Renewal.search([]).action_nex_export_xlsx()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertIn('/nexa_contract_renewal/export_xlsx?ids=', action['url'])

    # ------------------------------------------------------------------
    # Standard Odoo flows keep working
    # ------------------------------------------------------------------

    def test_standard_contract_flows_untouched(self):
        new_end = self.c_far.date_end + timedelta(days=30)
        self.c_far.with_user(self.manager).date_end = new_end
        self.assertEqual(self.c_far.date_end, new_end)
        self.env['hr.contract'].update_state()
        self.emp_far.with_context(no_wizard=True).action_archive()
        self.assertFalse(self.emp_far.active)
        self.emp_far.action_unarchive()
        self.assertTrue(self.emp_far.active)
        wizard = self.env['hr.departure.wizard'].with_context(active_id=self.emp_far.id).create({
            'departure_reason_id': self.env.ref('hr.departure_fired').id,
            'departure_date': self.today,
            'employee_id': self.emp_far.id,
        })
        wizard.action_register_departure()
        self.assertEqual(self.emp_far.departure_date, self.today)
        self.assertFalse(self.Renewal.search([]), 'standard flows create no renewal')

    def test_views_load(self):
        for model, view_type in (
            ('hr.contract', 'form'),
            ('nex.contract.renewal', 'list'),
            ('nex.contract.renewal', 'form'),
            ('nex.contract.renewal', 'search'),
            ('nex.contract.renewal', 'pivot'),
            ('nex.contract.renewal.wizard', 'form'),
        ):
            arch = self.env[model].with_user(self.manager).get_views([(False, view_type)])
            self.assertTrue(arch['views'][view_type]['arch'])
        arch = self.env['res.config.settings'].get_views([(False, 'form')])
        self.assertIn('nex_renew_notice_weeks', arch['views']['form']['arch'])
        settings = self.env['res.config.settings'].create({'nex_renew_notice_weeks': 8})
        settings.execute()
        self.assertEqual(self.company.nex_renew_notice_weeks, 8)
