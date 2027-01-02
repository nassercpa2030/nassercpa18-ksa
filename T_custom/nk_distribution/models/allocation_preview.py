import calendar
from collections import defaultdict
from markupsafe import Markup, escape
from odoo.tools.misc import formatLang
import math
from datetime import timedelta
from odoo import api, fields, models, Command
from odoo.exceptions import ValidationError, AccessError

class AllocationPreview(models.TransientModel):
    _name = 'nk.allocation.preview'
    _description = 'Monthly allocation preview'

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = 'معاينة التوزيع'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(string='من شهر', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    month_to = fields.Date(string='إلى شهر', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    rule_id = fields.Many2one('nk.allocation.rule', string='قاعدة التوزيع (فارغ = جميع القواعد)')
    line_ids = fields.One2many('nk.allocation.preview.line', 'preview_id', readonly=True)
    source_total = fields.Monetary(string='تكلفة المصدر', readonly=True)
    target_total = fields.Monetary(string='المبلغ المطلوب توزيعه', readonly=True)
    allocated_total = fields.Monetary(string='المبلغ الموزع', readonly=True)
    difference = fields.Monetary(string='فرق المطابقة', readonly=True)
    remaining = fields.Monetary(string='غير موزع', readonly=True)
    result_note = fields.Char(readonly=True)

    center_matrix = fields.Html(compute='_compute_summaries', sanitize=True)
    account_matrix = fields.Html(compute='_compute_summaries', sanitize=True)
    rule_matrix = fields.Html(compute='_compute_summaries', sanitize=True)

    @api.depends('line_ids.amount', 'line_ids.period', 'line_ids.recipient_id', 'line_ids.account_id', 'line_ids.rule_id', 'currency_id')
    def _compute_summaries(self):
        for rec in self:
            for field, relation, heading in [
                ('center_matrix', 'recipient_id', 'مركز الربحية'),
                ('account_matrix', 'account_id', 'الحساب المالي'),
                ('rule_matrix', 'rule_id', 'قاعدة التوزيع'),
            ]:
                months = sorted(set(line.period for line in rec.line_ids if line.period))
                values = defaultdict(float)
                labels = {}
                for line in rec.line_ids:
                    item = line[relation]
                    if not item or not line.period:
                        continue
                    labels[item.id] = item.display_name
                    values[item.id, line.period] += line.amount
                if not labels:
                    rec[field] = '<p>لا توجد نتائج. اضغط معاينة الاحتساب.</p>'
                    continue
                def money(value):
                    return escape(formatLang(rec.env, value, currency_obj=rec.currency_id))
                html = [Markup('<div class="table-responsive" dir="rtl"><table class="table table-bordered table-sm"><thead><tr><th>') + escape(heading) + Markup('</th>')]
                for month in months:
                    html.append(Markup('<th class="text-nowrap">%s</th>') % month.strftime('%Y-%m'))
                html.append(Markup('<th>الإجمالي</th></tr></thead><tbody>'))
                for key in sorted(labels, key=lambda key: (labels[key], key)):
                    html.append(Markup('<tr><th>%s</th>') % labels[key])
                    for month in months:
                        html.append(Markup('<td class="text-nowrap">%s</td>') % money(values[key, month]))
                    html.append(Markup('<td><strong>%s</strong></td></tr>') % money(sum(values[key, month] for month in months)))
                html.append(Markup('</tbody><tfoot><tr><th>الإجمالي</th>'))
                for month in months:
                    html.append(Markup('<th>%s</th>') % money(sum(values[key, month] for key in labels)))
                html.append(Markup('<th>%s</th></tr></tfoot></table></div>') % money(sum(values.values())))
                rec[field] = Markup('').join(html)

    @api.onchange('month','month_to','rule_id')
    def _clear_preview(self):
        self.line_ids = [Command.clear()]
        self.source_total = self.target_total = self.allocated_total = self.difference = self.remaining = 0
        self.result_note = False

    def action_preview(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('المعاينة متاحة لمسؤول النظام فقط.')
        if self.company_id != self.env.company:
            raise ValidationError('اختر الشركة الحالية.')
        start = self.month.replace(day=1)
        last = self.month_to.replace(day=1)
        if last < start or (last.year-start.year)*12+last.month-start.month >= 36:
            raise ValidationError('اختر فترة صحيحة لا تتجاوز 36 شهراً.')
        currency = self.currency_id
        commands = [Command.clear()]
        source_total = target_total = allocated_total = 0.0
        Rule = self.env['nk.allocation.rule']
        if self.rule_id and (not self.rule_id.active or self.rule_id.company_id != self.company_id):
            raise ValidationError('اختر قاعدة نشطة للشركة الحالية.')
        processed = 0
        while start <= last:
            end = start.replace(day=calendar.monthrange(start.year,start.month)[1])
            domain = [('company_id','=',self.company_id.id),('active','=',True),('date_start','<=',end),'|',('date_end','=',False),('date_end','>=',start)]
            if self.rule_id:
                domain.append(('id','=',self.rule_id.id))
            for rule in Rule.search(domain):
                rule._validate_rule()
                if rule.date_start > start or (rule.date_end and rule.date_end < end):
                    raise ValidationError('القاعدة %s لا تسري طوال الشهر %s.' % (rule.name,start))
                processed += 1
                plans = self.env['account.analytic.plan']
                recipients = rule.effective_recipient_ids.sorted('id')
                if not recipients:
                    raise ValidationError('لا توجد مراكز مستفيدة.')
                others = self.env['nk.allocation.rule'].search([('id','!=',rule.id),('company_id','=',self.company_id.id),('cost_plan_id','=',rule.cost_plan_id.id),('active','=',True),('date_start','<=',end),'|',('date_end','=',False),('date_end','>=',start)])
                for other in others:
                    if rule.account_mode == 'all' or other.account_mode == 'all' or rule.account_ids & other.account_ids:
                        raise ValidationError('توجد قاعدة متداخلة على نفس التكلفة. المعاينة الحالية لا تدعم القواعد المتداخلة.')
                # Match the existing cost-center dashboard's accounting scope.
                rows = plans._nk_profit_collect(rule.cost_plan_id.id, start, end, cost_mode=True)['rows']
                if rule.account_mode == 'selected':
                    rows = [row for row in rows if row['id'] in rule.account_ids.ids]
                if not rows:
                    continue
                weights = rule.basis_id._nk_weights(recipients, start, end)
                total_weight = sum(weights.values())
                if not total_weight:
                    raise ValidationError('مجموع الأوزان صفر للقاعدة %s في الشهر %s.' % (rule.name, start))
                for row in rows:
                    source = currency.round(row['amount'])
                    if source < 0 and not rule.allow_negative:
                        raise ValidationError('توجد تكلفة سالبة في الحساب %s.' % row['code'])
                    target = currency.round(source * rule.percentage / 100)
                    source_total += source
                    target_total += target
                    previous = 0.0
                    cumulative_weight = 0.0
                    for recipient in recipients:
                        weight = weights[recipient.id]
                        cumulative_weight += weight
                        cumulative = currency.round(target * cumulative_weight / total_weight)
                        amount = currency.round(cumulative - previous)
                        previous = cumulative
                        allocated_total += amount
                        commands.append(Command.create({'period': start, 'rule_id': rule.id, 'account_id': row['id'], 'recipient_id': recipient.id, 'weight': weight, 'ratio': 100.0 * weight / total_weight, 'amount': amount}))
            start = end + timedelta(days=1)
        if not processed:
            raise ValidationError('لا توجد قواعد سارية في الفترة المختارة.')
        self.write({'line_ids': commands, 'source_total': currency.round(source_total), 'target_total': currency.round(target_total), 'allocated_total': currency.round(allocated_total), 'difference': currency.round(target_total-allocated_total), 'remaining': currency.round(source_total-allocated_total), 'result_note': 'معاينة شهرية — التقريب لكل حساب وشهر، المراكز حسب الإعدادات الحالية.'})
        return {'type':'ir.actions.act_window','res_model':self._name,'res_id':self.id,'view_mode':'form','target':'current'}

class AllocationPreviewLine(models.TransientModel):
    _name = 'nk.allocation.preview.line'
    _description = 'Allocation preview detail'
    _order = 'period, rule_id, account_id, recipient_id'

    preview_id = fields.Many2one('nk.allocation.preview', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='preview_id.currency_id')
    period = fields.Date(string='الشهر', readonly=True)
    rule_id = fields.Many2one('nk.allocation.rule', string='القاعدة', readonly=True)
    account_id = fields.Many2one('account.account', string='الحساب المالي', required=True)
    recipient_id = fields.Many2one('account.analytic.plan', string='مركز الربحية', required=True)
    weight = fields.Float(string='الوزن')
    ratio = fields.Float(string='النسبة %')
    amount = fields.Monetary(string='المبلغ الموزع')
