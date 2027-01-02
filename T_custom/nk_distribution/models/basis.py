from odoo import api, fields, models
from odoo.exceptions import ValidationError, AccessError
from ast import literal_eval
import calendar
import math
from odoo.osv import expression

class AllocationBasis(models.Model):
    _name = 'nk.allocation.basis'
    _description = 'Allocation basis definition'
    _order = 'name, id'

    name = fields.Char(string='اسم الأساس', required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    model_id = fields.Many2one('ir.model', string='مصدر البيانات', required=True, ondelete='cascade', domain="[('transient','=',False)]")
    method = fields.Selection([('count','العدد'),('distinct_last','العدد بدون تكرار حسب آخر تاريخ'),('sum','المجموع'),('avg','المتوسط'),('fixed','وزن ثابت')], required=True, default='count', string='طريقة الاحتساب')
    value_field_id = fields.Many2one('ir.model.fields', string='حقل القيمة', ondelete='set null', domain="[('model_id','=',model_id),('ttype','in',['integer','float','monetary']),('store','=',True)]")
    date_field_id = fields.Many2one('ir.model.fields', string='حقل الفترة', ondelete='set null', domain="[('model_id','=',model_id),('ttype','in',['date','datetime']),('store','=',True)]")
    relation_field_id = fields.Many2one('ir.model.fields', string='حقل الربط الأول', ondelete='set null', domain="[('model_id','=',model_id),('ttype','=','many2one'),('store','=',True)]")
    relation_model = fields.Char(related='relation_field_id.relation')
    center_field_id = fields.Many2one('ir.model.fields', string='حقل الربط التالي', ondelete='set null', domain="[('model','=',relation_model),('ttype','=','many2one'),('store','=',True)]")
    distinct_field_id = fields.Many2one('ir.model.fields', string='حقل التمييز الأول', ondelete='set null', domain="[('model_id','=',model_id),('ttype','=','many2one'),('store','=',True)]")
    distinct_model = fields.Char(related='distinct_field_id.relation')
    distinct_next_field_id = fields.Many2one('ir.model.fields', string='حقل التمييز التالي', ondelete='set null', domain="[('model','=',distinct_model),('ttype','=','many2one'),('store','=',True)]")
    fixed_weight = fields.Float(string='الوزن الثابت', default=1)
    source_model = fields.Char(related='model_id.model')
    source_domain = fields.Char(string='شروط التصفية', default='[]')
    reverse_sign = fields.Boolean(string='عكس إشارة القيمة')
    attribution = fields.Selection([('direct','ربط مباشر'),('analytic','حسب نسب التوزيع التحليلي')], string='طريقة إسناد القيمة', default='direct', required=True)
    notes = fields.Text(string='ملاحظات')

    @api.onchange('model_id')
    def _reset_source(self):
        self.value_field_id = self.date_field_id = self.relation_field_id = self.center_field_id = False
        self.distinct_field_id = self.distinct_next_field_id = False
        self.source_domain = '[]'
        self.attribution = 'direct'

    @api.onchange('relation_field_id')
    def _reset_relation(self):
        self.center_field_id = False

    @api.onchange('distinct_field_id')
    def _reset_distinct(self):
        self.distinct_next_field_id = False

    @api.constrains('distinct_field_id','distinct_next_field_id','attribution','model_id','method','value_field_id','date_field_id','relation_field_id','center_field_id','fixed_weight','company_id')
    def _validate_definition(self):
        for rec in self:
            if rec.company_id not in self.env.companies:
                raise ValidationError('الشركة خارج نطاق الشركات المسموح بها.')
            if rec.model_id.transient:
                raise ValidationError('لا يمكن اختيار نموذج مؤقت.')
            for field, types in [(rec.value_field_id, ('integer','float','monetary')), (rec.date_field_id, ('date','datetime')), (rec.relation_field_id, ('many2one',))]:
                if field and (field.model_id != rec.model_id or field.ttype not in types or not field.store):
                    raise ValidationError('الحقل لا يطابق النموذج أو نوع البيانات المطلوب.')
            if rec.center_field_id and (not rec.relation_field_id or rec.center_field_id.model != rec.relation_field_id.relation or rec.center_field_id.ttype != 'many2one' or not rec.center_field_id.store):
                raise ValidationError('علاقة الربط التالية غير صحيحة.')
            if rec.method == 'distinct_last':
                first, second = rec.distinct_field_id, rec.distinct_next_field_id
                if not first or first.model_id != rec.model_id or first.ttype != 'many2one' or not first.store:
                    raise ValidationError('حدد حقل تمييز مرتبطاً بالنموذج.')
                if second and (second.model != first.relation or second.ttype != 'many2one' or not second.store):
                    raise ValidationError('حقل التمييز التالي غير صحيح.')
            if rec.method in ('sum','avg','distinct_last') and not rec.value_field_id:
                raise ValidationError('حدد حقل القيمة.')
            if rec.method == 'fixed' and rec.fixed_weight < 0:
                raise ValidationError('الوزن الثابت لا يمكن أن يكون سالباً.')

    def _nk_weights(self, recipients, start, end):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('المعاينة متاحة لمسؤول النظام فقط.')
        if self.company_id != self.env.company or not self.active:
            raise ValidationError('اختر أساساً نشطاً للشركة الحالية.')
        self._validate_definition()
        if self.method == 'fixed':
            if not math.isfinite(self.fixed_weight) or self.fixed_weight <= 0:
                raise ValidationError('حدد وزناً ثابتاً موجباً.')
            return dict.fromkeys(recipients.ids, self.fixed_weight)
        if self.source_model != 'account.move.line' or self.method not in ('sum','distinct_last') or self.attribution != 'analytic':
            raise ValidationError('المعاينة تدعم حالياً الوزن الثابت أو المجموع أو العدد الفريد حسب آخر تاريخ لعناصر اليومية.')
        if self.date_field_id.name != 'date':
            raise ValidationError('اختر تاريخ عنصر اليومية كحقل الفترة.')
        if not self.value_field_id or self.value_field_id.name not in ('balance', 'debit', 'credit'):
            raise ValidationError('اختر الرصيد أو المدين أو الدائن.')
        try:
            filters = literal_eval(self.source_domain or '[]')
            if not isinstance(filters, list) or not filters:
                raise ValueError()
            scope = [('company_id','=',self.company_id.id),('parent_state','=','posted')]
            if self.method != 'distinct_last':
                scope += [('date','>=',start),('date','<=',end)]
            domain = expression.AND([filters, scope])
            lines = self.env['account.move.line'].search(domain)
        except (ValueError, SyntaxError, TypeError) as exc:
            raise ValidationError('حدد شروط تصفية محاسبية صحيحة وغير فارغة.') from exc
        accounts = self.env['account.analytic.account'].search([('plan_id','in',recipients.ids),('company_id','in',[False,self.company_id.id])])
        ids_by_plan = {plan.id: set(accounts.filtered(lambda a: a.plan_id == plan).ids) for plan in recipients}
        plans = self.env['account.analytic.plan']
        weights = dict.fromkeys(recipients.ids, 0.0)
        if self.method == 'distinct_last':
            return self._nk_distinct_last_weights(lines, ids_by_plan, start, end)
        for line in lines:
            value = line[self.value_field_id.name] * (-1 if self.reverse_sign else 1)
            for plan_id, ids in ids_by_plan.items():
                weights[plan_id] += value * plans._nk_analytic_ratio(line.analytic_distribution, ids)
        if any(not math.isfinite(w) or w < 0 for w in weights.values()):
            raise ValidationError('يوجد وزن سالب أو غير صالح. راجع الإشارة والبيانات.')
        return weights

    def _nk_distinct_last_weights(self, lines, ids_by_plan, start, end):
        # Group across all matching posted history before selecting the month.
        weights = dict.fromkeys(ids_by_plan, 0.0)
        groups = {}
        plans = self.env['account.analytic.plan']
        currency = self.company_id.currency_id
        for line in lines:
            record = line[self.distinct_field_id.name]
            if record and self.distinct_next_field_id:
                record = record[self.distinct_next_field_id.name]
            if not record:
                continue
            record.check_access('read')
            group = groups.setdefault(record.id, {'last': line.date, 'net': 0.0, 'shares': dict.fromkeys(ids_by_plan, 0.0)})
            group['last'] = max(group['last'], line.date)
            value = line[self.value_field_id.name] * (-1 if self.reverse_sign else 1)
            group['net'] += value
            for plan_id, ids in ids_by_plan.items():
                group['shares'][plan_id] += value * plans._nk_analytic_ratio(line.analytic_distribution, ids)
        for group in groups.values():
            if not start <= group['last'] <= end or currency.compare_amounts(group['net'], 0) <= 0:
                continue
            shares = group['shares']
            if any(currency.compare_amounts(v, 0) < 0 for v in shares.values()):
                raise ValidationError('يوجد أمر ذو حصة إيراد سالبة لمركز. راجع التسويات التحليلية.')
            if currency.compare_amounts(sum(max(0.0, v) for v in shares.values()), group['net']) > 0:
                raise ValidationError('مجموع حصص المراكز يتجاوز صافي قيمة السجل الفريد.')
            for plan_id, value in shares.items():
                weights[plan_id] += max(0.0, value) / group['net']
        return weights

    def action_weight_preview(self):
        self.ensure_one()
        return {'type':'ir.actions.act_window','name':'معاينة الأوزان','res_model':'nk.basis.weight.preview','view_mode':'form','target':'new','context':{'default_basis_id':self.id}}

class BasisWeightPreview(models.TransientModel):
    _name = 'nk.basis.weight.preview'
    _description = 'Basis weight preview'

    basis_id = fields.Many2one('nk.allocation.basis', required=True, readonly=True)
    month = fields.Date(string='الشهر', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    result = fields.Text(string='الأوزان', readonly=True)

    @api.onchange('month')
    def _clear_result(self):
        self.result = False

    def action_compute(self):
        self.ensure_one()
        start = self.month.replace(day=1)
        end = start.replace(day=calendar.monthrange(start.year,start.month)[1])
        plans = self.env['account.analytic.plan']
        config = plans.nk_profit_centers()
        recipients = plans.browse([x['id'] for x in config])
        weights = self.basis_id._nk_weights(recipients,start,end)
        total = sum(weights.values())
        self.result = '\n'.join([f"{x['code']}: {weights[x['id']]:,.2f} | {100*weights[x['id']]/total if total else 0:.4f}%" for x in config] + [f'الإجمالي: {total:,.2f}'] + (['لا توجد أوزان موجبة في الشهر.'] if not total else []))
        return {'type':'ir.actions.act_window','name':'معاينة الأوزان','res_model':self._name,'res_id':self.id,'view_mode':'form','target':'new'}
