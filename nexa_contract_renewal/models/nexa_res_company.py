from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    nex_renew_notice_weeks = fields.Integer(
        string='Renewal Notice (Weeks)', default=6,
        help='A running contract appears on the renewal dashboard, and the reminder is sent, '
             'when it ends within this number of weeks.')
    nex_renew_emails = fields.Char(
        string='Renewal Reminder Recipients',
        help='Email addresses separated by commas. Empty: the reminder goes to the HR '
             'Responsible of the contract.')
    nex_renew_pic_department_ids = fields.Many2many(
        'hr.department', 'nex_renew_company_department_rel', 'company_id', 'department_id',
        string='Renewal PIC Departments',
        help='Employees of these departments (and their sub-departments) can be chosen as '
             'person in charge of a renewal.')
    nex_renew_pic_employee_ids = fields.Many2many(
        'hr.employee', 'nex_renew_company_employee_rel', 'company_id', 'employee_id',
        string='Renewal PIC Employees',
        help='These employees can be chosen as person in charge of a renewal. With no '
             'department and no employee set, the employees whose user is an Employees '
             'Officer can be chosen.')
    nex_renew_use_appraisal = fields.Boolean(
        string='Appraisal Step', default=True,
        help='The appraisal form is sent and returned before the renewal meeting.')
    nex_renew_use_meeting = fields.Boolean(
        string='Meeting Step', default=True,
        help='A renewal meeting is held with the employee before the decision.')

    @api.constrains('nex_renew_notice_weeks')
    def _check_nex_renew_notice_weeks(self):
        for company in self:
            if not 1 <= company.nex_renew_notice_weeks <= 52:
                raise ValidationError(_('The renewal notice must be between 1 and 52 weeks.'))
