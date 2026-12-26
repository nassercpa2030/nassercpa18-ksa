import json
from odoo import api, models, fields
from odoo.exceptions import AccessError, ValidationError

class AnalyticPlan(models.Model):
    _inherit = 'account.analytic.plan'

    @api.model
    def nk_profit_config(self, values=None):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('Only system administrators may configure profitability.')
        key = 'nk_distribution.centers.%s' % self.env.company.id
        params = self.env['ir.config_parameter']
        if values is not None:
            clean = []
            seen = set()
            for row in values:
                plan = self.search([('id', '=', int(row['id']))], limit=1)
                if not plan or plan.id in seen:
                    raise ValidationError('Select a unique existing analytic plan.')
                seen.add(plan.id)
                clean.append({'id': plan.id, 'code': str(row['code']).strip(), 'manager_name': str(row.get('manager_name') or '').strip(), 'active': bool(row.get('active'))})
            if any(not x['code'] for x in clean) or len({x['code'] for x in clean}) != len(clean):
                raise ValidationError('Center codes must be nonempty and unique.')
            params.set_param(key, json.dumps(clean, ensure_ascii=False))
        return json.loads(params.get_param(key, '[]'))

    @api.model
    def nk_profit_centers(self):
        key = 'nk_distribution.centers.%s' % self.env.company.id
        # Only configuration metadata is elevated; analytic and accounting access is not.
        config = json.loads(self.env['ir.config_parameter'].sudo().get_param(key, '[]'))
        accounts = self.env['account.analytic.account'].search([('company_id', 'in', [False, self.env.company.id])])
        allowed = set(accounts.mapped('plan_id').ids)
        return sorted([x for x in config if x['active'] and x['id'] in allowed], key=lambda x: x['code'])

    @api.model
    def nk_profit_results(self, center_id, date_from, date_to):
        start, end = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        if not start or not end or start > end:
            raise ValidationError('Invalid date range.')
        allowed = {x['id'] for x in self.nk_profit_centers()}
        if center_id and center_id not in allowed:
            raise AccessError('Center not available.')
        plans = [center_id] if center_id else list(allowed)
        accounts = self.env['account.analytic.account'].search([('plan_id','in',plans),('company_id','in',[False,self.env.company.id])])
        ids = set(accounts.ids)
        if not ids:
            return []
        lines = self.env['account.move.line'].search([('company_id','=',self.env.company.id),('parent_state','=','posted'),('date','>=',start),('date','<=',end),'|',('account_id.code','=','61011001'),('account_id.code','=like','410%')])
        totals = {}
        for line in lines:
            ratio = 0.0
            for key, percent in (line.analytic_distribution or {}).items():
                if ids.intersection(int(x) for x in key.split(',')):
                    ratio += percent / 100.0
            if not ratio:
                continue
            account = line.account_id
            code = account.code
            row = totals.setdefault(account.id, {'code':code,'name':account.name,'amount':0.0})
            row['amount'] += line.balance * ratio * (-1 if code == '61011001' else 1)
        return sorted(totals.values(), key=lambda x:x['code'])
