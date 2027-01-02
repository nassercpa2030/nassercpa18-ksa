import json
from odoo import api, models, fields
from odoo.exceptions import AccessError, ValidationError

class AnalyticPlan(models.Model):
    _inherit = 'account.analytic.plan'

    @api.model
    def nk_profit_config(self, values=None):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('إدارة مراكز الربحية متاحة لمسؤول النظام فقط.')
        key = 'nk_distribution.centers.%s' % self.env.company.id
        params = self.env['ir.config_parameter']
        if values is not None:
            clean = []
            seen = set()
            for row in values:
                plan = self.search([('id', '=', int(row['id']))], limit=1)
                if not plan or plan.id in seen:
                    raise ValidationError('اختر خطة تحليلية موجودة وغير مكررة لكل صف.')
                seen.add(plan.id)
                clean.append({'id': plan.id, 'code': str(row['code']).strip(), 'manager_name': str(row.get('manager_name') or '').strip(), 'active': bool(row.get('active'))})
            if any(not x['code'] for x in clean) or len({x['code'] for x in clean}) != len(clean):
                raise ValidationError('يجب إدخال رمز غير مكرر لكل مركز، بما في ذلك المراكز غير النشطة.')
            costs = json.loads(params.get_param('nk_distribution.cost_centers.%s' % self.env.company.id, '[]'))
            if seen.intersection(int(x['id']) for x in costs):
                raise ValidationError('الخطة مسجلة ضمن مراكز التكلفة.')
            params.set_param(key, json.dumps(clean, ensure_ascii=False))
        return json.loads(params.get_param(key, '[]'))

    @api.model
    def nk_cost_config(self, values=None):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('إدارة مراكز التكلفة متاحة لمسؤول النظام فقط.')
        key = 'nk_distribution.cost_centers.%s' % self.env.company.id
        params = self.env['ir.config_parameter']
        if values is not None:
            clean = []
            seen = set()
            for row in values:
                plan = self.search([('id', '=', int(row['id']))], limit=1)
                if not plan or plan.id in seen:
                    raise ValidationError('اختر خطة تحليلية موجودة وغير مكررة لكل صف.')
                seen.add(plan.id)
                clean.append({'id': plan.id, 'code': str(row['code']).strip(), 'manager_name': str(row.get('manager_name') or '').strip(), 'active': bool(row.get('active'))})
            if any(not x['code'] for x in clean) or len({x['code'] for x in clean}) != len(clean):
                raise ValidationError('يجب إدخال رمز غير مكرر لكل مركز، بما في ذلك المراكز غير النشطة.')
            profit = json.loads(params.get_param('nk_distribution.centers.%s' % self.env.company.id, '[]'))
            if seen.intersection(int(x['id']) for x in profit):
                raise ValidationError('الخطة مسجلة ضمن مراكز الربحية.')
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
    def nk_cost_centers(self):
        key = 'nk_distribution.cost_centers.%s' % self.env.company.id
        config = json.loads(self.env['ir.config_parameter'].sudo().get_param(key, '[]'))
        plans = self.search([('id', 'in', [int(x['id']) for x in config if x['active']])])
        names = {p.id: p.name for p in plans}
        return sorted([{**x, 'name': names[x['id']]} for x in config if x['active'] and x['id'] in names], key=lambda x: (int(x['code']) if x['code'].isdigit() else float('inf'), x['code']))

    @api.model
    def _nk_analytic_ratio(self, allocation, ids):
        ratio = 0.0
        for key, percent in (allocation or {}).items():
            try:
                analytical_ids = {int(x.strip()) for x in str(key).split(',')}
                if ids.intersection(analytical_ids):
                    ratio += float(percent) / 100.0
            except (ValueError, TypeError):
                continue
        return ratio

    def _nk_profit_collect(self, center_id, date_from, date_to, account_code=None, detail_account_id=None, cost_mode=False):
        start, end = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        if not start or not end or start > end:
            raise ValidationError('Invalid date range.')
        general = center_id == 'general'
        if cost_mode and general:
            raise AccessError('Center not available.')
        if general:
            ids = set()
        else:
            allowed = {int(x['id']) for x in (self.nk_cost_centers() if cost_mode else self.nk_profit_centers())}
            try:
                center = int(center_id)
            except (TypeError, ValueError):
                raise AccessError('Center not available.')
            if center != 0 and center not in allowed:
                raise AccessError('Center not available.')
            plans = [center] if center else list(allowed)
            accounts = self.env['account.analytic.account'].search([
                ('plan_id', 'in', plans),
                ('company_id', 'in', [False, self.env.company.id]),
            ])
            ids = set(accounts.ids)
        totals, monthly, partners, journals, distributions = {}, {}, {}, {}, {}
        details = []
        moves = set()
        gross = {}
        negative = 0
        if not general and not ids:
            return {'rows': [], 'months': [], 'partners': [], 'journals': [], 'distributions': [], 'entries': 0, 'negative': 0, 'move_ids': [], 'distribution_gross': []}
        lines = self.env['account.move.line'].search([
            ('company_id', '=', self.env.company.id),
            ('parent_state', '=', 'posted'),
            ('date', '>=', start), ('date', '<=', end),
            '|', ('account_id.code', '=', '61011001'),
            ('account_id.code', '=like', '410%'),
        ])
        if cost_mode:
            lines = lines.filtered(lambda l: l.account_id.code.startswith('410'))
        if detail_account_id:
            lines = lines.filtered(lambda l: l.account_id.id == detail_account_id)
        for line in lines:
            allocation = line.analytic_distribution or {}
            if general:
                # Any analytic allocation, including to an indirect cost plan,
                # excludes the entire line from General.
                if allocation:
                    continue
                ratio = 1.0
            else:
                ratio = self._nk_analytic_ratio(allocation, ids)
                if not ratio:
                    continue
            account = line.account_id
            code = account.code
            amount = line.balance * ratio * (-1 if code == '61011001' else 1)
            row = totals.setdefault(account.id, {
                'id': account.id, 'code': code, 'name': account.name, 'amount': 0.0,
            })
            row['amount'] += amount
            if detail_account_id:
                move = line.move_id
                order = False
                order_id = False
                if code in ('41031001', '61011001'):
                    for record, field in ((line, 'sale_order_id'), (move, 'sale_order_id'), (move, 'sale_order_id_finance')):
                        if field in record._fields:
                            try:
                                order = record[field]
                                if order:
                                    if getattr(order, '_name', None) == 'sale.order' and len(order) == 1:
                                        order.check_access('read')
                                        order_id = order.id
                                        order = order.display_name
                                        break
                                    order = False
                            except AccessError:
                                order = False
                                order_id = False
                details.append({
                    'id': line.id, 'move_id': move.id, 'move_name': move.name,
                    'date': fields.Date.to_string(line.date),
                    'partner': line.partner_id.display_name or '',
                    'sale_order': order or '', 'sale_order_id': order_id,
                    'debit': line.debit, 'credit': line.credit,
                    'total': line.balance, 'ratio': ratio * 100,
                    'loaded': amount,
                })
            if account_code and code != account_code:
                continue
            month = line.date.strftime('%Y-%m')
            bucket = monthly.setdefault(month, dict(amount=0.0, revenue=0.0, cost=0.0, expenses=0.0, profit=0.0))
            bucket['amount'] += amount
            category = 'revenue' if code == '61011001' else ('cost' if code == '41031001' else 'expenses')
            bucket[category] += amount
            bucket['profit'] += amount if category == 'revenue' else -amount
            partner = line.partner_id.display_name if line.partner_id else 'بدون جهة اتصال'
            partners[partner] = partners.get(partner, 0.0) + amount
            journal = line.journal_id.display_name if line.journal_id else 'بدون دفتر'
            journals[journal] = journals.get(journal, 0.0) + amount
            shape = 'بدون توزيع' if general else ('توزيع مركب' if len(allocation) > 1 or any(',' in str(k) or float(v) != 100.0 for k, v in allocation.items()) else 'توزيع مفرد')
            distributions[shape] = distributions.get(shape, 0.0) + amount
            gross[shape] = gross.get(shape, 0.0) + abs(amount)
            moves.add(line.move_id.id)
            if amount < 0:
                negative += 1
        ranked = lambda data: sorted(
            [{'name': k, 'amount': round(v, 2)} for k, v in data.items()],
            key=lambda x: abs(x['amount']), reverse=True,
        )[:8]
        return {
            'rows': sorted(totals.values(), key=lambda x: (x['code'], x['id'])),
            'months': [{'period': k, **{a: round(b, 2) for a, b in v.items()}} for k, v in sorted(monthly.items())],
            'partners': ranked(partners),
            'journals': ranked(journals),
            'distributions': ranked(distributions),
            'entries': len(moves),
            'move_ids': sorted(moves),
            'distribution_gross': ranked(gross),
            'negative': negative,
            'details': sorted(details, key=lambda x: (x['date'], x['id'])),
        }

    @api.model
    def nk_profit_results(self, center_id, date_from, date_to):
        return self._nk_profit_collect(center_id, date_from, date_to)['rows']

    @api.model
    def nk_profit_insights(self, center_id, date_from, date_to, account_code=None):
        if account_code and not (account_code == '61011001' or account_code.startswith('410')):
            raise ValidationError('Unsupported account code.')
        return self._nk_profit_collect(center_id, date_from, date_to, account_code)

    @api.model
    def nk_profit_details(self, center_id, date_from, date_to, account_id):
        account = self.env['account.account'].search([('id', '=', int(account_id))], limit=1)
        if not account or not (account.code == '61011001' or account.code.startswith('410')):
            raise AccessError('Account not available.')
        result = self._nk_profit_collect(center_id, date_from, date_to, detail_account_id=account.id)
        return result.get('details', [])

    @api.model
    def nk_cost_results(self, center_id, date_from, date_to):
        return self._nk_profit_collect(center_id, date_from, date_to, cost_mode=True)['rows']

    @api.model
    def nk_cost_insights(self, center_id, date_from, date_to, account_code=None):
        if account_code and not account_code.startswith('410'):
            raise ValidationError('Unsupported account code.')
        return self._nk_profit_collect(center_id, date_from, date_to, account_code, cost_mode=True)

    @api.model
    def nk_cost_details(self, center_id, date_from, date_to, account_id):
        account = self.env['account.account'].search([('id', '=', int(account_id))], limit=1)
        if not account or not account.code.startswith('410'):
            raise AccessError('Account not available.')
        return self._nk_profit_collect(center_id, date_from, date_to, detail_account_id=account.id, cost_mode=True).get('details', [])
