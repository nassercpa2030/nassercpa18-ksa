from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.nexa_contract_renewal import STAGES


class NexContractRenewalWizard(models.TransientModel):
    _name = 'nex.contract.renewal.wizard'
    _description = 'Contract Renewal Step'

    contract_id = fields.Many2one('hr.contract', string='Contract', required=True, readonly=True,
                                  ondelete='cascade')
    employee_id = fields.Many2one(related='contract_id.employee_id')
    company_id = fields.Many2one(related='contract_id.company_id')
    date_start = fields.Date(related='contract_id.date_start', string='Contract Start Date')
    date_end = fields.Date(related='contract_id.date_end', string='Current End Date')
    renewal_id = fields.Many2one('nex.contract.renewal', compute='_compute_renewal_id')
    current_stage = fields.Selection(STAGES, compute='_compute_renewal_id', string='Current Stage')
    stage = fields.Selection(STAGES, string='Step', required=True)
    allowed_stages = fields.Char(compute='_compute_renewal_id')

    appraisal_sent_date = fields.Date(
        'Appraisal Sent On', compute='_compute_from_renewal', store=True, readonly=False)
    appraisal_returned_date = fields.Date(
        'Appraisal Returned On', compute='_compute_from_renewal', store=True, readonly=False)
    meeting_date = fields.Date(
        'Meeting Date', compute='_compute_from_renewal', store=True, readonly=False)
    meeting_pic_id = fields.Many2one(
        'hr.employee', 'Meeting Led By', compute='_compute_from_renewal', store=True,
        readonly=False, domain="[('id', 'in', pic_employee_ids)]")
    pic_employee_ids = fields.Many2many(
        'hr.employee', compute='_compute_pic_employee_ids', string='Allowed Persons in Charge')
    decision_date = fields.Date('Decision Date', default=fields.Date.context_today)
    new_date_end = fields.Date(
        'New End Date', compute='_compute_from_renewal', store=True, readonly=False,
        help='Proposed: same length as the current contract.')

    register_departure = fields.Boolean(
        'Register the Departure Now',
        help='Archive the employee now with the standard Departure wizard of Odoo: the running '
             'contract ends on the departure date. Leave it unchecked to let the contract run '
             'until its end date.')
    departure_reason_id = fields.Many2one(
        'hr.departure.reason', 'Departure Reason',
        default=lambda self: self.env['hr.departure.reason'].search([], limit=1))
    departure_date = fields.Date(
        'Departure Date', compute='_compute_from_renewal', store=True, readonly=False)
    departure_description = fields.Html('Additional Information')
    archive_user = fields.Boolean(
        'Archive the User', help='Archive the user of the employee too (needs the Access Rights '
                                 'role).')

    @api.depends('contract_id')
    def _compute_renewal_id(self):
        Renewal = self.env['nex.contract.renewal']
        for wizard in self:
            renewal = Renewal._nex_find(wizard.contract_id)
            wizard.renewal_id = renewal
            wizard.current_stage = renewal.stage or 'new'
            wizard.allowed_stages = ','.join(Renewal._nex_allowed_stages(
                wizard.contract_id.company_id, wizard.current_stage))

    @api.depends('contract_id')
    def _compute_from_renewal(self):
        today = fields.Date.context_today(self)
        Renewal = self.env['nex.contract.renewal']
        for wizard in self:
            contract = wizard.contract_id
            renewal = Renewal._nex_find(contract)
            wizard.appraisal_sent_date = renewal.appraisal_sent_date
            wizard.appraisal_returned_date = renewal.appraisal_returned_date
            wizard.meeting_date = renewal.meeting_date or today
            wizard.meeting_pic_id = renewal.meeting_pic_id or renewal.pic_id
            if contract.date_start and contract.date_end:
                length = relativedelta(contract.date_end + relativedelta(days=1), contract.date_start)
                wizard.new_date_end = contract.date_end + length
            else:
                wizard.new_date_end = False
            wizard.departure_date = (
                contract.date_end if contract.date_end and contract.date_end >= today else today)

    @api.depends('contract_id')
    def _compute_pic_employee_ids(self):
        candidates = self.env['nex.contract.renewal']._nex_pic_candidates()
        for wizard in self:
            wizard.pic_employee_ids = candidates

    @api.model
    def _nex_open_action(self, contract, stage=None):
        """Wizard of ``stage`` (default: the next step) for ``contract``."""
        Renewal = self.env['nex.contract.renewal']
        Renewal._nex_check_manager()
        if not contract.date_end:
            raise UserError(_('The contract %s has no end date: there is nothing to renew.', contract.name))
        current = Renewal._nex_find(contract).stage or 'new'
        allowed = Renewal._nex_allowed_stages(contract.company_id, current)
        if not allowed:
            raise UserError(_('The renewal of this contract is already decided.'))
        stage = stage or allowed[0]
        if stage not in allowed:
            raise UserError(_('This step is not available for this contract.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Renewal Step'),
            'res_model': self._name,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_contract_id': contract.id, 'default_stage': stage},
        }

    def _nex_check_inputs(self):
        self.ensure_one()
        if self.stage == 'appraisal':
            if not (self.appraisal_sent_date and self.appraisal_returned_date):
                raise UserError(_('Fill in the dates the appraisal was sent and returned.'))
            if self.appraisal_returned_date < self.appraisal_sent_date:
                raise UserError(_('The appraisal cannot come back before it was sent.'))
        elif self.stage == 'meeting':
            if not (self.meeting_date and self.meeting_pic_id):
                raise UserError(_('Fill in the meeting date and who led the meeting.'))
            if self.meeting_pic_id not in self.pic_employee_ids:
                raise UserError(_('%s cannot lead the renewal meeting (see Settings > Employees > '
                                  'Contract Renewal).', self.meeting_pic_id.name))
        elif self.stage == 'renewed':
            if not (self.new_date_end and self.decision_date):
                raise UserError(_('Fill in the new end date and the decision date.'))
        elif self.stage == 'not_renewed':
            if not self.decision_date:
                raise UserError(_('Fill in the decision date.'))
            if self.register_departure:
                if not (self.departure_reason_id and self.departure_date):
                    raise UserError(_('Fill in the departure reason and the departure date.'))
                if self.date_start and self.departure_date < self.date_start:
                    raise UserError(_('The departure date cannot be before the start of the contract.'))

    def action_confirm(self):
        self.ensure_one()
        Renewal = self.env['nex.contract.renewal']
        Renewal._nex_check_manager()
        self._nex_check_inputs()
        renewal = Renewal._nex_get_or_create(self.contract_id)
        if self.stage == 'renewed':
            renewal._nex_renew(self.new_date_end, self.decision_date)
        elif self.stage == 'not_renewed':
            departure = None
            if self.register_departure:
                departure = {
                    'reason': self.departure_reason_id,
                    'date': self.departure_date,
                    'description': self.departure_description,
                    'archive_user': self.archive_user,
                }
            renewal._nex_mark_not_renewed(self.decision_date, departure)
        else:
            renewal._nex_check_stage(self.stage)
            if self.stage == 'appraisal':
                vals = {
                    'appraisal_sent_date': self.appraisal_sent_date,
                    'appraisal_returned_date': self.appraisal_returned_date,
                }
            else:
                vals = {'meeting_date': self.meeting_date, 'meeting_pic_id': self.meeting_pic_id.id}
            renewal.write(dict(vals, stage=self.stage))
        return {'type': 'ir.actions.act_window_close'}
