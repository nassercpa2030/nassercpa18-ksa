import io

import xlsxwriter
from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import clean_context, format_date

MANAGER_GROUP = 'hr_contract.group_hr_contract_manager'

STAGES = [
    ('new', 'Not Started'),
    ('appraisal', 'Appraisal Done'),
    ('meeting', 'Meeting Done'),
    ('renewed', 'Renewed'),
    ('not_renewed', 'Not Renewed'),
]
# Order of the steps; 'not_renewed' can be chosen at any time before the end.
STAGE_ORDER = ['new', 'appraisal', 'meeting', 'renewed']
CLOSED_STAGES = ('renewed', 'not_renewed')
TIMING = [('on_time', 'On Time'), ('late', 'Late')]


class NexContractRenewal(models.Model):
    """Renewal of one contract for one end date.

    A renewal starts when the contract enters the notice period (dashboard,
    reminder or first step). Extending the contract closes it; the new end
    date starts a new renewal later on."""

    _name = 'nex.contract.renewal'
    _description = 'Contract Renewal'
    _inherit = ['mail.thread']
    _order = 'date_end desc, id desc'

    contract_id = fields.Many2one(
        'hr.contract', string='Contract', required=True, readonly=True, index=True,
        ondelete='cascade')
    employee_id = fields.Many2one(
        related='contract_id.employee_id', store=True, string='Employee')
    department_id = fields.Many2one(
        related='employee_id.department_id', store=True, string='Department')
    job_id = fields.Many2one(related='employee_id.job_id', store=True, string='Job Position')
    company_id = fields.Many2one(related='contract_id.company_id', store=True, string='Company')
    contract_date_start = fields.Date(related='contract_id.date_start', string='Contract Start Date')
    date_end = fields.Date(
        'Contract End Date', required=True, readonly=True,
        help='End date of the contract when this renewal started. A new end date starts a '
             'new renewal.')
    stage = fields.Selection(STAGES, default='new', required=True, readonly=True, tracking=True)
    pic_id = fields.Many2one(
        'hr.employee', string='Person in Charge', tracking=True,
        help='HR employee who follows this renewal.')
    notified_date = fields.Date('Reminder Sent On', readonly=True, copy=False)
    appraisal_sent_date = fields.Date('Appraisal Sent On', tracking=True)
    appraisal_returned_date = fields.Date('Appraisal Returned On', tracking=True)
    meeting_date = fields.Date('Meeting Date', tracking=True)
    meeting_pic_id = fields.Many2one('hr.employee', string='Meeting Led By', tracking=True)
    decision_date = fields.Date(
        'Decision Date', tracking=True,
        help='Date the renewal was signed, or the decision not to renew was taken.')
    new_date_end = fields.Date('New End Date', readonly=True, tracking=True)
    duration_months = fields.Integer(
        'Extension (Months)', compute='_compute_duration_months', store=True)
    departure_date = fields.Date('Departure Date', readonly=True)
    departure_reason_id = fields.Many2one('hr.departure.reason', 'Departure Reason', readonly=True)
    renewal_timing = fields.Selection(
        TIMING, compute='_compute_timing', store=True,
        help='On time when the renewal was signed on or before the contract end date.')
    appraisal_timing = fields.Selection(
        TIMING, compute='_compute_timing', store=True,
        help='On time when the appraisal came back on or before the meeting date.')
    days_left = fields.Integer('Days Left', compute='_compute_days_left')
    is_current = fields.Boolean(
        'Current Renewal', compute='_compute_is_current',
        help='The contract still ends on this date and the renewal is not decided yet.')
    note = fields.Text('Notes')

    _sql_constraints = [
        ('nex_contract_cycle_uniq', 'unique(contract_id, date_end)',
         'A contract has only one renewal per end date.'),
    ]

    @api.depends('employee_id', 'date_end')
    def _compute_display_name(self):
        for renewal in self:
            parts = [renewal.employee_id.name or _('Contract Renewal')]
            if renewal.date_end:
                parts.append(format_date(self.env, renewal.date_end))
            renewal.display_name = ' - '.join(parts)

    @api.depends('date_end', 'new_date_end')
    def _compute_duration_months(self):
        for renewal in self:
            if renewal.date_end and renewal.new_date_end and renewal.new_date_end > renewal.date_end:
                delta = relativedelta(renewal.new_date_end, renewal.date_end)
                renewal.duration_months = delta.years * 12 + delta.months + (1 if delta.days >= 15 else 0)
            else:
                renewal.duration_months = 0

    @api.depends('stage', 'decision_date', 'date_end', 'appraisal_returned_date', 'meeting_date')
    def _compute_timing(self):
        for renewal in self:
            if renewal.stage == 'renewed' and renewal.decision_date and renewal.date_end:
                renewal.renewal_timing = 'on_time' if renewal.decision_date <= renewal.date_end else 'late'
            else:
                renewal.renewal_timing = False
            if renewal.appraisal_returned_date and renewal.meeting_date:
                renewal.appraisal_timing = (
                    'on_time' if renewal.appraisal_returned_date <= renewal.meeting_date else 'late')
            else:
                renewal.appraisal_timing = False

    def _compute_days_left(self):
        today = fields.Date.context_today(self)
        for renewal in self:
            renewal.days_left = (renewal.date_end - today).days if renewal.date_end else 0

    def _compute_is_current(self):
        for renewal in self:
            renewal.is_current = (
                renewal.stage not in CLOSED_STAGES
                and renewal._nex_contract_end(renewal.contract_id) == renewal.date_end)

    # ------------------------------------------------------------------
    # Contract access (the part that differs between Odoo versions)
    # ------------------------------------------------------------------

    @api.model
    def _nex_contract_end(self, contract):
        return contract.date_end

    @api.model
    def _nex_contract_company(self, contract):
        return contract.company_id

    @api.model
    def _nex_due_contracts(self, companies=None):
        """Running contracts of ``companies`` that end within the notice
        period of their company and have no following contract."""
        today = fields.Date.context_today(self)
        Contract = self.env['hr.contract']
        contracts = Contract
        for company in companies if companies is not None else self.env.companies:
            contracts |= Contract.search([
                ('company_id', '=', company.id),
                ('state', '=', 'open'),
                ('employee_id', '!=', False),
                ('date_end', '>=', today),
                ('date_end', '<=', today + relativedelta(weeks=company.nex_renew_notice_weeks)),
            ])
        return contracts.filtered(lambda c: not self._nex_has_next_contract(c)).sorted(
            lambda c: (c.date_end, c.id))

    @api.model
    def _nex_has_next_contract(self, contract):
        return bool(self.env['hr.contract'].sudo().search_count([
            ('id', '!=', contract.id),
            ('employee_id', '=', contract.employee_id.id),
            ('state', '!=', 'cancel'),
            ('date_start', '>', contract.date_end),
        ]))

    @api.model
    def _nex_find(self, contract):
        """Renewal of the current end date of ``contract`` (may be empty)."""
        if not contract or not contract.date_end:
            return self.browse()
        return self.search([('contract_id', '=', contract.id), ('date_end', '=', contract.date_end)], limit=1)

    @api.model
    def _nex_get_or_create(self, contract):
        renewal = self._nex_find(contract)
        if not renewal:
            if not contract.date_end:
                raise UserError(_('The contract %s has no end date: there is nothing to renew.', contract.name))
            # The context of the step wizard holds default_stage and friends.
            renewal = self.with_context(clean_context(self.env.context)).create({
                'contract_id': contract.id,
                'date_end': contract.date_end,
                'stage': 'new',
            })
        return renewal

    @api.model
    def _nex_contract_label(self, contract):
        return contract.name

    @api.model
    def _nex_hr_responsible_email(self, contract):
        return contract.hr_responsible_id.email or ''

    def _nex_extend_contract(self, new_date_end):
        self.ensure_one()
        contract = self.contract_id
        vals = {'date_end': new_date_end}
        if contract.kanban_state == 'blocked':
            # "To renew" flag set by the standard expiry reminder of Odoo
            vals['kanban_state'] = 'normal'
        if contract.state == 'close' and new_date_end >= fields.Date.context_today(self):
            vals['state'] = 'open'
        contract.write(vals)
        return contract

    def _nex_register_departure(self, reason, departure_date, description, archive_user):
        """Same as the standard Departure wizard: the employee is archived and
        the running contract ends on the departure date."""
        self.ensure_one()
        employee = self.employee_id
        if not employee.active:
            return
        wizard = self.env['hr.departure.wizard'].with_context(
            clean_context(self.env.context), toggle_active=True, active_id=employee.id,
        ).create({
            'employee_id': employee.id,
            'departure_reason_id': reason.id,
            'departure_date': departure_date,
            'departure_description': description or False,
            'set_date_end': True,
        })
        wizard.action_register_departure()
        if archive_user and employee.user_id.active:
            employee.user_id.action_archive()

    @api.model
    def _nex_pic_candidates(self):
        """Employees that can follow a renewal or lead its meeting, from
        Settings > Employees > Contract Renewal > Persons in charge."""
        Employee = self.env['hr.employee']
        companies = self.env.companies
        departments = companies.nex_renew_pic_department_ids
        employees = companies.nex_renew_pic_employee_ids
        if departments and employees:
            domain = ['|', ('id', 'in', employees.ids), ('department_id', 'child_of', departments.ids)]
        elif departments:
            domain = [('department_id', 'child_of', departments.ids)]
        elif employees:
            domain = [('id', 'in', employees.ids)]
        else:
            domain = [('user_id.groups_id', 'in', self.env.ref('hr.group_hr_user').ids)]
        return Employee.search(domain + [('company_id', 'in', companies.ids)], order='name')

    @api.model
    def _nex_join_date(self, renewal):
        return renewal.employee_id.first_contract_date or renewal.contract_date_start

    # ------------------------------------------------------------------
    # Steps
    # ------------------------------------------------------------------

    @api.model
    def _nex_flow(self, company):
        """Steps used by ``company``, from 'new' to 'renewed'."""
        flow = ['new']
        if company.nex_renew_use_appraisal:
            flow.append('appraisal')
        if company.nex_renew_use_meeting:
            flow.append('meeting')
        flow.append('renewed')
        return flow

    @api.model
    def _nex_next_stage(self, company, stage):
        if stage in CLOSED_STAGES:
            return False
        position = STAGE_ORDER.index(stage or 'new')
        return next((s for s in self._nex_flow(company) if STAGE_ORDER.index(s) > position), False)

    @api.model
    def _nex_allowed_stages(self, company, stage):
        if stage in CLOSED_STAGES:
            return []
        return [self._nex_next_stage(company, stage), 'not_renewed']

    def _nex_check_manager(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(_('Only contract administrators can follow contract renewals.'))

    def _nex_check_stage(self, stage):
        self.ensure_one()
        allowed = self._nex_allowed_stages(self.company_id, self.stage)
        if stage not in allowed:
            labels = dict(self._fields['stage']._description_selection(self.env))
            if not allowed:
                raise UserError(_('The renewal of %s is already decided.', self.display_name))
            raise UserError(_(
                'Steps cannot be skipped. Next step for %(name)s: %(stage)s.',
                name=self.display_name, stage=labels[allowed[0]]))
        if self._nex_contract_end(self.contract_id) != self.date_end:
            raise UserError(_(
                'The end date of the contract changed since this renewal started. Use the '
                'renewal of the current end date.'))

    def _nex_renew(self, new_date_end, decision_date):
        """Extend the contract to ``new_date_end`` and close this renewal."""
        self.ensure_one()
        self._nex_check_stage('renewed')
        if new_date_end <= self.date_end:
            raise UserError(_(
                'The new end date must be after the current end date (%s).',
                format_date(self.env, self.date_end)))
        self.write({'stage': 'renewed', 'decision_date': decision_date, 'new_date_end': new_date_end})
        contract = self._nex_extend_contract(new_date_end)
        body = Markup(_('Contract renewed: end date %(old)s → <b>%(new)s</b>.')) % {
            'old': format_date(self.env, self.date_end),
            'new': format_date(self.env, new_date_end),
        }
        contract.message_post(body=body)
        self.message_post(body=body)

    def _nex_mark_not_renewed(self, decision_date, departure=None):
        """Close this renewal as not renewed; ``departure`` is a dict with
        ``reason``, ``date``, ``description`` and ``archive_user`` to register
        the departure of the employee now."""
        self.ensure_one()
        self._nex_check_stage('not_renewed')
        vals = {'stage': 'not_renewed', 'decision_date': decision_date}
        if departure:
            vals.update({
                'departure_date': departure['date'],
                'departure_reason_id': departure['reason'].id,
            })
        self.write(vals)
        if departure:
            self._nex_register_departure(
                departure['reason'], departure['date'], departure.get('description'),
                departure.get('archive_user'))
        self.message_post(body=_('Contract not renewed.'))

    def action_nex_next_step(self):
        self.ensure_one()
        if not self.is_current:
            raise UserError(_('This renewal is closed.'))
        return self.env['nex.contract.renewal.wizard']._nex_open_action(self.contract_id)

    def action_nex_not_renewed(self):
        self.ensure_one()
        if not self.is_current:
            raise UserError(_('This renewal is closed.'))
        return self.env['nex.contract.renewal.wizard']._nex_open_action(self.contract_id, 'not_renewed')

    # ------------------------------------------------------------------
    # Reminder
    # ------------------------------------------------------------------

    def _nex_reminder_emails(self):
        self.ensure_one()
        value = (self.company_id.nex_renew_emails or '').replace(';', ',')
        emails = [e.strip() for e in value.split(',') if e.strip()]
        if not emails:
            emails = [self._nex_hr_responsible_email(self.contract_id)]
        return ','.join(e for e in emails if e)

    def _nex_record_url(self):
        self.ensure_one()
        return '%s/mail/view?model=%s&res_id=%s' % (self.get_base_url(), self._name, self.id)

    @api.model
    def _cron_nex_send_reminders(self):
        template = self.env.ref(
            'nexa_contract_renewal.nexa_mail_template_renewal_reminder', raise_if_not_found=False)
        if not template:
            return
        Renewal = self.sudo()
        today = fields.Date.context_today(Renewal)
        for contract in Renewal._nex_due_contracts(self.env['res.company'].sudo().search([])):
            renewal = Renewal._nex_get_or_create(contract)
            if renewal.notified_date or renewal.stage in CLOSED_STAGES:
                continue
            emails = renewal._nex_reminder_emails()
            if not emails:
                continue
            template.send_mail(renewal.id)
            renewal.notified_date = today
            renewal.message_post(body=_('Renewal reminder sent to %s.', emails))

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    @api.model
    def _nex_steps(self, company, stage, renewal):
        labels = {'appraisal': _('Appraisal'), 'meeting': _('Meeting'), 'renewed': _('Renewal')}
        dates = {
            'appraisal': renewal.appraisal_sent_date,
            'meeting': renewal.meeting_date,
            'renewed': False,
        }
        next_stage = self._nex_next_stage(company, stage)
        position = STAGE_ORDER.index(stage) if stage in STAGE_ORDER else -1
        steps = []
        for key in self._nex_flow(company)[1:]:
            if stage == 'not_renewed':
                done = bool(dates[key])
            else:
                done = STAGE_ORDER.index(key) <= position
            steps.append({
                'key': key,
                'label': labels[key],
                'status': 'done' if done else 'next' if key == next_stage else 'todo',
            })
        return steps

    @api.model
    def _nex_chips(self, renewal):
        chips = []
        to_str = fields.Date.to_string
        if renewal.notified_date:
            chips.append({'icon': 'fa-envelope-o', 'label': _('Reminder'), 'date': to_str(renewal.notified_date)})
        if renewal.appraisal_sent_date:
            chips.append({'icon': 'fa-paper-plane-o', 'label': _('Appraisal sent'),
                          'date': to_str(renewal.appraisal_sent_date)})
        if renewal.appraisal_returned_date:
            chips.append({'icon': 'fa-check-square-o', 'label': _('Appraisal returned'),
                          'date': to_str(renewal.appraisal_returned_date)})
        if renewal.meeting_date:
            chips.append({'icon': 'fa-calendar-check-o', 'label': _('Meeting'),
                          'date': to_str(renewal.meeting_date)})
        if renewal.meeting_pic_id:
            chips.append({'icon': 'fa-user-o', 'label': _('Led by'), 'text': renewal.meeting_pic_id.name})
        return chips

    @api.model
    def _nex_dashboard_row(self, contract, renewal):
        today = fields.Date.context_today(self)
        employee = contract.employee_id
        company = self._nex_contract_company(contract)
        stage = renewal.stage or 'new'
        date_end = self._nex_contract_end(contract)
        return {
            'contract_id': contract.id,
            'renewal_id': renewal.id or 0,
            'employee_id': employee.id,
            'name': employee.name,
            'department_id': employee.department_id.id or 0,
            'department': employee.department_id.name or '',
            'job_title': employee.job_title or employee.job_id.name or '',
            'contract_name': self._nex_contract_label(contract) or '',
            'open_model': 'hr.contract',
            'open_id': contract.id,
            'open_context': {},
            'company': company.name if len(self.env.companies) > 1 else '',
            'date_end': fields.Date.to_string(date_end),
            'days_left': (date_end - today).days,
            'stage': stage,
            'allowed_stages': self._nex_allowed_stages(company, stage),
            'steps': self._nex_steps(company, stage, renewal),
            'chips': self._nex_chips(renewal),
            'pic_id': renewal.pic_id.id or 0,
            'pic_name': renewal.pic_id.name or '',
        }

    @api.model
    def get_dashboard_data(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            return {'visible': False, 'rows': []}
        contracts = self._nex_due_contracts()
        rows = [self._nex_dashboard_row(contract, self._nex_find(contract)) for contract in contracts]
        departments = {}
        for row in rows:
            if row['department_id']:
                departments[row['department_id']] = row['department']
        return {
            'visible': True,
            'weeks': self.env.company.nex_renew_notice_weeks,
            'wizard_field': 'contract_id',
            'stages': self._fields['stage']._description_selection(self.env),
            'rows': rows,
            'departments': [{'id': k, 'name': v} for k, v in sorted(departments.items(), key=lambda i: i[1])],
            'pic_options': [
                {'id': e.id, 'name': e.name, 'job': e.job_title or e.job_id.name or ''}
                for e in self._nex_pic_candidates()
            ],
        }

    @api.model
    def set_dashboard_pic(self, contract_id, employee_id):
        self._nex_check_manager()
        contract = self.env['hr.contract'].browse(int(contract_id)).exists()
        if not contract:
            raise UserError(_('The contract does not exist anymore.'))
        pic = self.env['hr.employee'].browse(int(employee_id or 0)).exists()
        if pic and pic not in self._nex_pic_candidates():
            raise UserError(_('%s cannot be chosen as person in charge (see Settings > Employees > '
                              'Contract Renewal).', pic.name))
        renewal = self._nex_get_or_create(contract)
        renewal.pic_id = pic
        return {'id': pic.id or 0, 'name': pic.name or ''}

    # ------------------------------------------------------------------
    # Excel export
    # ------------------------------------------------------------------

    def action_nex_export_xlsx(self):
        url = '/nexa_contract_renewal/export_xlsx'
        if self:
            url += '?ids=' + ','.join(str(i) for i in self.ids)
        return {'type': 'ir.actions.act_url', 'url': url, 'target': 'download'}

    def _nex_export_columns(self):
        stage_labels = dict(self._fields['stage']._description_selection(self.env))
        timing_labels = dict(self._fields['renewal_timing']._description_selection(self.env))
        return [
            (_('Employee'), 28, 'text', lambda r: r.employee_id.name or ''),
            (_('Department'), 22, 'text', lambda r: r.department_id.name or ''),
            (_('Job Position'), 24, 'text', lambda r: r.employee_id.job_title or r.job_id.name or ''),
            (_('Join Date'), 13, 'date', self._nex_join_date),
            (_('Contract End Date'), 13, 'date', lambda r: r.date_end),
            (_('Stage'), 16, 'text', lambda r: stage_labels.get(r.stage, '')),
            (_('Person in Charge'), 22, 'text', lambda r: r.pic_id.name or ''),
            (_('Reminder Sent On'), 13, 'date', lambda r: r.notified_date),
            (_('Appraisal Sent On'), 13, 'date', lambda r: r.appraisal_sent_date),
            (_('Appraisal Returned On'), 13, 'date', lambda r: r.appraisal_returned_date),
            (_('Meeting Date'), 13, 'date', lambda r: r.meeting_date),
            (_('Meeting Led By'), 22, 'text', lambda r: r.meeting_pic_id.name or ''),
            (_('Appraisal Timing'), 14, 'text', lambda r: timing_labels.get(r.appraisal_timing, '')),
            (_('Decision Date'), 13, 'date', lambda r: r.decision_date),
            (_('New End Date'), 13, 'date', lambda r: r.new_date_end),
            (_('Extension (Months)'), 11, 'number', lambda r: r.duration_months or ''),
            (_('Renewal Timing'), 14, 'text', lambda r: timing_labels.get(r.renewal_timing, '')),
            (_('Departure Date'), 13, 'date', lambda r: r.departure_date),
            (_('Departure Reason'), 18, 'text', lambda r: r.departure_reason_id.name or ''),
            (_('Notes'), 48, 'note', lambda r: r.note or ''),
        ]

    def _nex_export_xlsx(self):
        """Excel file (bytes) with one row per renewal of ``self``."""
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet(_('Renewals'))
        base = {'font_name': 'Arial', 'font_size': 9, 'valign': 'vcenter', 'border': 1,
                'border_color': '#BFBFBF'}
        head = workbook.add_format(dict(base, bold=True, font_color='#FFFFFF', bg_color='#1F3864',
                                        align='center', text_wrap=True))
        band = ['#F2F5F9', '#FFFFFF']
        formats = {
            'text': [workbook.add_format(dict(base, bg_color=c)) for c in band],
            'note': [workbook.add_format(dict(base, bg_color=c, text_wrap=True)) for c in band],
            'date': [workbook.add_format(dict(base, bg_color=c, num_format='dd mmm yyyy')) for c in band],
            'number': [workbook.add_format(dict(base, bg_color=c, align='center')) for c in band],
        }
        columns = self._nex_export_columns()
        sheet.set_row(0, 32)
        for col, (title, width, _kind, _getter) in enumerate(columns):
            sheet.set_column(col, col, width)
            sheet.write(0, col, title, head)
        sheet.freeze_panes(1, 1)
        for index, renewal in enumerate(self):
            row, shade = index + 1, index % 2
            for col, (_title, _width, kind, getter) in enumerate(columns):
                value = getter(renewal)
                if kind == 'date':
                    if value:
                        sheet.write_datetime(row, col, fields.Datetime.to_datetime(value), formats['date'][shade])
                    else:
                        sheet.write_blank(row, col, None, formats['date'][shade])
                else:
                    sheet.write(row, col, value, formats[kind][shade])
        sheet.autofilter(0, 0, max(len(self), 1), len(columns) - 1)
        workbook.close()
        return output.getvalue()
