from odoo import fields, models

from .nexa_contract_renewal import STAGES


class HrContract(models.Model):
    _inherit = 'hr.contract'

    nex_renewal_ids = fields.One2many(
        'nex.contract.renewal', 'contract_id', string='Renewals',
        groups='hr_contract.group_hr_contract_manager')
    nex_renewal_count = fields.Integer(
        compute='_compute_nex_renewal', string='Renewal Count',
        groups='hr_contract.group_hr_contract_manager')
    nex_renewal_stage = fields.Selection(
        STAGES, compute='_compute_nex_renewal', string='Renewal Stage',
        groups='hr_contract.group_hr_contract_manager',
        help='Stage of the renewal of the current end date.')

    def _compute_nex_renewal(self):
        Renewal = self.env['nex.contract.renewal']
        saved = self._origin
        counts = dict(Renewal._read_group(
            [('contract_id', 'in', saved.ids)], ['contract_id'], ['__count'])) if saved else {}
        for contract in self:
            origin = contract._origin
            contract.nex_renewal_count = counts.get(origin, 0)
            contract.nex_renewal_stage = Renewal._nex_find(origin).stage if origin else False

    def action_nex_renewal_step(self):
        self.ensure_one()
        return self.env['nex.contract.renewal.wizard']._nex_open_action(self)

    def action_nex_not_renewed(self):
        self.ensure_one()
        return self.env['nex.contract.renewal.wizard']._nex_open_action(self, 'not_renewed')

    def action_nex_open_renewals(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'nexa_contract_renewal.nexa_action_contract_renewal')
        action['domain'] = [('contract_id', '=', self.id)]
        action['context'] = {'create': False}
        return action
