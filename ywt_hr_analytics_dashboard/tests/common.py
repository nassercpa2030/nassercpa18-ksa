# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import TransactionCase, new_test_user

LEAVE_VALIDATION = 'no_validation'
ALLOCATION_VALIDATION = 'no_validation'
REQUIRES_ALLOCATION = 'yes'
GENDER_FIELD = 'gender'


class YwtHrAnalyticsCommon(TransactionCase):
    """Dataset (dates relative to today):

    ======  ==========  ============================  ==========================  ======
    name    department  joined                        left                        wage
    ======  ==========  ============================  ==========================  ======
    alice   Sales       2 years before period         -                           3000
    bob     R&D         6 months before period        -                           4000
    carol   R&D / Lab   6 months before period        -                           none
    dave    Sales       1 year before period          period start + 2 months     2500
    erin    Sales       period start + 3 months       -                           5000
    frank   Sales       archived without departure date (ignored)                 -
    ======  ==========  ============================  ==========================  ======
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Dashboard = cls.env['ywt.hr.analytics.dashboard']
        cls.Dashboard.ywt_clear_cache()
        today = fields.Date.today()
        cls.today = today
        cls.period_start_date = today.replace(day=1) - relativedelta(months=11)
        cls.period_start = fields.Date.to_string(cls.period_start_date)
        cls.period_end = fields.Date.to_string(today)
        start = cls.period_start_date

        cls.company = cls.env['res.company'].create({'name': 'YWT Analytics Test Co'})
        cls.env.user.company_ids |= cls.company
        Department = cls.env['hr.department'].with_company(cls.company)
        cls.dept_sales = Department.create({'name': 'YWT Sales', 'company_id': cls.company.id})
        cls.dept_rd = Department.create({'name': 'YWT R&D', 'company_id': cls.company.id})
        cls.dept_lab = Department.create({'name': 'YWT Lab', 'company_id': cls.company.id,
                                          'parent_id': cls.dept_rd.id})
        cls.reason_resigned = cls.env.ref('hr.departure_resigned')

        cls.alice = cls._ywt_employee('Alice', cls.dept_sales, start - relativedelta(years=2), date(1990, 5, 1), 'female')
        cls.bob = cls._ywt_employee('Bob', cls.dept_rd, start - relativedelta(months=6), date(1985, 3, 1), 'male')
        cls.carol = cls._ywt_employee('Carol', cls.dept_lab, start - relativedelta(months=6), date(1998, 7, 1), 'female')
        cls.dave = cls._ywt_employee('Dave', cls.dept_sales, start - relativedelta(years=1), date(1980, 1, 1), 'male')
        cls.erin = cls._ywt_employee('Erin', cls.dept_sales, start + relativedelta(months=3), date(2000, 1, 1), 'male')
        cls.frank = cls._ywt_employee('Frank', cls.dept_sales, start - relativedelta(years=3), False, 'male')

        cls.alice_contract = cls._ywt_contract(cls.alice, 3000, start - relativedelta(years=2))
        cls.bob_contract = cls._ywt_contract(cls.bob, 4000, start - relativedelta(months=6))
        cls.erin_contract = cls._ywt_contract(cls.erin, 5000, start + relativedelta(months=3))
        departure = start + relativedelta(months=2)
        cls._ywt_contract(cls.dave, 2500, start - relativedelta(years=1), end=departure)
        cls.dave.write({'departure_date': departure, 'departure_reason_id': cls.reason_resigned.id})
        cls.dave.action_archive()
        cls.frank.action_archive()

        # Users
        cls.viewer = new_test_user(
            cls.env, login='ywt_hr_viewer', groups='ywt_hr_analytics_dashboard.group_ywt_hr_analytics_user',
            company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.cost_user = new_test_user(
            cls.env, login='ywt_hr_cost', groups='ywt_hr_analytics_dashboard.group_ywt_hr_analytics_cost',
            company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        # Contractors are excluded from the default headcount: the viewer's employee does not pollute counts.
        cls.viewer_employee = cls.env['hr.employee'].create({
            'name': 'Viewer Manager', 'company_id': cls.company.id, 'user_id': cls.viewer.id,
            'employee_type': 'contractor',
        })

        # Time off: 20 days allocated to Alice, two absences (1 + 2 days) inside the period.
        cls.leave_type = cls.env['hr.leave.type'].create({
            'name': 'YWT Paid Time Off',
            'company_id': cls.company.id,
            'time_type': 'leave',
            'request_unit': 'day',
            'requires_allocation': REQUIRES_ALLOCATION,
            'leave_validation_type': LEAVE_VALIDATION,
            'allocation_validation_type': ALLOCATION_VALIDATION,
        })
        allocation = cls.env['hr.leave.allocation'].create({
            'name': 'YWT Allocation',
            'employee_id': cls.alice.id,
            'holiday_status_id': cls.leave_type.id,
            'number_of_days': 20,
            'date_from': start,
        })
        if allocation.state != 'validate':
            allocation.sudo().write({'state': 'validate'})
        monday = start + relativedelta(months=1)
        monday += timedelta(days=(7 - monday.weekday()) % 7)
        for day_from, day_to in ((monday, monday), (monday + timedelta(days=7), monday + timedelta(days=8))):
            leave = cls.env['hr.leave'].with_context(leave_skip_date_check=True).create({
                'name': 'YWT Leave',
                'employee_id': cls.alice.id,
                'holiday_status_id': cls.leave_type.id,
                'request_date_from': day_from,
                'request_date_to': day_to,
            })
            if leave.state != 'validate':
                leave.sudo().write({'state': 'validate'})

    @classmethod
    def _ywt_employee(cls, name, department, join_date, birthday, gender=False):
        return cls.env['hr.employee'].create({
            'name': name,
            'company_id': cls.company.id,
            'department_id': department.id,
            'birthday': birthday,
            'ywt_joining_date': join_date,
            'employee_type': 'employee',
            GENDER_FIELD: gender,
        })

    @classmethod
    def _ywt_contract(cls, employee, wage, start, end=None):
        return cls.env['hr.contract'].create({
            'name': 'Contract %s' % employee.name,
            'employee_id': employee.id,
            'company_id': cls.company.id,
            'wage': wage,
            'date_start': start,
            'date_end': end,
            'state': 'close' if end else 'open',
        })

    def _ywt_set_contract_end(self, contract, end):
        contract.date_end = end

    def _current_employees(self):
        return self.alice | self.bob | self.carol | self.erin
