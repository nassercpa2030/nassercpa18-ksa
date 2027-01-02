from datetime import timedelta
from collections import defaultdict
from odoo import api, fields, models
from odoo.exceptions import ValidationError, AccessError
from markupsafe import Markup, escape

STATUS = [('office','على رأس العمل'),('no_contract','دون عقد أو مسير'),('leave','إجازة طويلة'),('egypt','مكتب مصر'),('remote','عن بعد'),('suspended','موقوف'),('external','متعاون خارجي'),('excluded','مستبعد')]
CATEGORY = [('saudi','سعودي'),('resident','مقيم'),('nonresident','غير مقيم'),('unknown','غير محدد')]

class EmployeeHistory(models.Model):
    _name = 'nk.employee.allocation.history'
    _description = 'Employee allocation history'
    _order = 'date_start desc, id desc'
    employee_id = fields.Many2one('hr.employee', required=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', required=True, default=lambda s:s.env.company)
    date_start = fields.Date(required=True)
    date_end = fields.Date()
    status = fields.Selection(STATUS, required=True, default='office')
    category = fields.Selection(CATEGORY)
    share_ids = fields.One2many('nk.employee.allocation.share','history_id')
    notes = fields.Text()

    @api.constrains('employee_id','company_id','date_start','date_end')
    def _check_dates(self):
        for r in self:
            if r.employee_id.company_id != r.company_id or (r.date_end and r.date_end < r.date_start):
                raise ValidationError('راجع الشركة وتواريخ السريان.')
            domain = [('id','!=',r.id),('employee_id','=',r.employee_id.id),('company_id','=',r.company_id.id),'|',('date_end','=',False),('date_end','>=',r.date_start)]
            if r.date_end:
                domain.append(('date_start','<=',r.date_end))
            if self.search_count(domain):
                raise ValidationError('توجد فترة متداخلة لنفس الموظف.')

class EmployeeShare(models.Model):
    _name = 'nk.employee.allocation.share'
    _description = 'Employee allocation share'
    history_id = fields.Many2one('nk.employee.allocation.history', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='history_id.company_id', store=True)
    plan_id = fields.Many2one('account.analytic.plan', required=True)
    percentage = fields.Float(required=True, default=100)
    @api.constrains('percentage','plan_id','history_id')
    def _check_share(self):
        for r in self:
            if not 0 < r.percentage <= 100:
                raise ValidationError('النسبة يجب أن تكون أكبر من صفر وحتى 100.')
            if sum(r.history_id.share_ids.mapped('percentage')) > 100.000001:
                raise ValidationError('مجموع النسب يتجاوز 100%.')
            if len(r.history_id.share_ids.filtered(lambda x:x.plan_id == r.plan_id)) > 1:
                raise ValidationError('المركز مكرر.')

class EmployeeBasis(models.Model):
    _inherit = 'nk.allocation.basis'
    method = fields.Selection(selection_add=[('employee_month','عدد الموظفين الشهري')], ondelete={'employee_month':'set default'})
    employee_category = fields.Selection([('all','الجميع')]+CATEGORY, default='all', required=True)
    employee_status_ids = fields.Many2many('nk.employee.allocation.status', string='الحالات المشمولة')
    allow_provisional = fields.Boolean(string='السماح بالأوزان التقديرية في عمليات التوزيع', default=False)

    def _employee_evidence(self, employees, start, end):
        result = {}
        if 'hr.payslip' not in self.env.registry:
            return result
        slips = self.env['hr.payslip'].with_context(active_test=False).search([
            ('employee_id','in',employees.ids),('company_id','=',self.company_id.id),
            ('state','in',['done','paid']),('date_from','<=',end),('date_to','>=',start)])
        by_move = defaultdict(set)
        by_employee = defaultdict(list)
        for slip in slips:
            by_employee[slip.employee_id.id].append(slip)
            if slip.move_id and slip.move_id.state == 'posted':
                by_move[slip.move_id.id].add(slip.employee_id.id)
        partner_owners = defaultdict(set)
        for e in employees:
            for partner in (e.related_partner_id,e.work_contact_id,e.user_partner_id):
                if partner:
                    partner_owners[partner.id].add(e.id)
        accounts = self.env['account.analytic.account'].with_context(active_test=False).search([('company_id','in',[False,self.company_id.id])])
        account_plan = {a.id:a.plan_id.id for a in accounts}
        lines = self.env['account.move.line'].search([('company_id','=',self.company_id.id),('move_id','in',list(by_move)),('parent_state','=','posted'),('account_id.code','=','41011001')])
        amounts = defaultdict(lambda: defaultdict(float))
        totals = defaultdict(float)
        for line in lines:
            owners = partner_owners.get(line.partner_id.id,set()) & by_move[line.move_id.id]
            if len(owners)!=1 or line.balance<=0:
                continue
            eid = next(iter(owners))
            totals[eid]+=line.balance
            for key,pct in (line.analytic_distribution or {}).items():
                plan_ids = {account_plan.get(int(x)) for x in key.split(',') if x.isdigit()} - {None}
                for pid in plan_ids:
                    amounts[eid][pid]+=line.balance*pct/100
        for eid, records in by_employee.items():
            shares = {p:v/totals[eid] for p,v in amounts[eid].items()} if totals[eid] else {}
            if abs(sum(shares.values())-1)>0.000001:
                shares={}
            result[eid]={'slips':records,'shares':shares}
        return result

    def _employee_rows(self,start,end):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system') or self.company_id != self.env.company:
            raise AccessError('غير مصرح.')
        employees = self.env['hr.employee'].with_context(active_test=False).search([('company_id','=',self.company_id.id)])
        evidence = self._employee_evidence(employees,start,end)
        histories = self.env['nk.employee.allocation.history'].search([('company_id','=',self.company_id.id),('date_start','<=',end),'|',('date_end','=',False),('date_end','>=',start)])
        by_employee = defaultdict(list)
        for h in histories:
            by_employee[h.employee_id.id].append(h)
        allowed = set(self.employee_status_ids.mapped('code')) or {'office','no_contract','leave','egypt'}
        rows = []
        identities = defaultdict(list)
        for e in employees:
            raw = str(e.residency_visa_number or e.identification_id or '').strip()
            if len(raw)==10 and raw.isdigit():
                identities[raw].append(e.id)
        duplicate_ids = {i for ids in identities.values() if len(ids)>1 for i in ids}
        for e in employees:
            raw = str(e.residency_visa_number or e.identification_id or '').strip()
            valid = len(raw)==10 and raw.isdigit()
            country = e.country_id.code or ''
            cat = 'saudi' if (valid and raw.startswith('1')) or country=='SA' else 'nonresident' if e.is_non_resident else 'resident' if valid and raw.startswith('2') else 'unknown'
            ev = evidence.get(e.id,{})
            joining = e.ywt_joining_date or e.first_contract_date
            if not joining and ev.get('slips'):
                joining = min(x.date_from for x in ev['slips'])
            departure = e.departure_date
            history = by_employee[e.id]
            if not history and ((joining and joining>end) or (departure and departure<start)):
                continue
            warnings = set()
            if e.id in duplicate_ids:
                warnings.add('هوية مكررة')
            weights = defaultdict(float)
            eligible = 0
            day = start
            while day<=end:
                h = next((x for x in history if x.date_start<=day and (not x.date_end or x.date_end>=day)),None)
                if h:
                    status = h.status
                    category = h.category or cat
                    shares = [(s.plan_id.id,s.percentage/100) for s in h.share_ids]
                else:
                    if (joining and day<joining) or (departure and day>departure):
                        day += timedelta(days=1)
                        continue
                    slip_day = any(x.date_from<=day<=x.date_to for x in ev.get('slips',[]))
                    if not joining or (not e.active and not departure and not slip_day):
                        warnings.add('تواريخ خدمة غير مكتملة')
                        day += timedelta(days=1)
                        continue
                    status = 'remote' if e.work_location_type=='home' else 'office'
                    category = cat
                    shares = list(ev.get('shares',{}).items()) or ([(e.analytic_plan.id,1)] if e.analytic_plan else [])
                    warnings.add('تقديري: الحالة الحالية' if ev.get('shares') else 'تقديري: الحالة والمركز الحاليان')
                if status in allowed and (self.employee_category=='all' or category==self.employee_category):
                    eligible += 1
                    if category=='unknown':
                        warnings.add('تصنيف غير محدد')
                    if abs(sum(v for _,v in shares)-1)>0.000001:
                        warnings.add('توزيع غير مكتمل')
                    for plan,v in shares:
                        weights[plan]+=v
                day += timedelta(days=1)
            if eligible or warnings:
                rows.append((e,cat,eligible,{p:v/eligible for p,v in weights.items()} if eligible else {},sorted(warnings)))
        return rows

    def _nk_weights(self,recipients,start,end):
        if self.method!='employee_month':
            return super()._nk_weights(recipients,start,end)
        self.ensure_one()
        if not self.active:
            raise ValidationError('الأساس غير نشط.')
        rows=self._employee_rows(start,end)
        if not self.env.context.get('nk_employee_preview') and not self.allow_provisional and any(r[4] for r in rows):
            raise ValidationError('راجع نتائج الموظفين والتحذيرات أولاً، أو فعّل السماح بالأوزان التقديرية صراحة.')
        result=dict.fromkeys(recipients.ids,0.0)
        for e,cat,days,shares,warnings in rows:
            if 'هوية مكررة' in warnings:
                continue
            for p,v in shares.items():
                if p in result:
                    result[p]+=v
        return result

class EmployeeStatus(models.Model):
    _name = 'nk.employee.allocation.status'
    _description = 'Employee allocation status'
    name=fields.Char(required=True)
    code=fields.Selection(STATUS,required=True)
    _sql_constraints=[('unique_code','unique(code)','الحالة مكررة')]

class EmployeePreview(models.TransientModel):
    _inherit='nk.basis.weight.preview'
    employee_details=fields.Html(readonly=True,sanitize=True)
    employee_filter=fields.Selection([('all','الجميع'),('eligible','المؤهلون'),('review','تحتاج مراجعة'),('excluded','غير المؤهلين')],default='all',string='عرض الموظفين')
    employee_search=fields.Char(string='بحث بالاسم')
    def action_compute(self):
        self.ensure_one()
        if self.basis_id.method!='employee_month':
            self.employee_details=False
            return super().action_compute()
        import calendar
        start=self.month.replace(day=1)
        end=start.replace(day=calendar.monthrange(start.year,start.month)[1])
        rows=self.basis_id._employee_rows(start,end)
        plans=self.env['account.analytic.plan']
        config=plans.nk_profit_centers()
        weights=self.basis_id.with_context(nk_employee_preview=True)._nk_weights(plans.browse([x['id'] for x in config]),start,end)
        self.result='\n'.join([f"{x['code']}: {weights[x['id']]:.4f}" for x in config]+[f"الإجمالي للمراكز المختارة: {sum(weights.values()):.4f}",f"الموظفون المؤهلون: {sum(bool(r[2]) for r in rows)}",f"سجلات تحتاج مراجعة: {sum(bool(r[4]) for r in rows)}"])
        parts=[]
        all_weights=defaultdict(float)
        for e,cat,days,shares,warnings in rows:
            if 'هوية مكررة' not in warnings:
                for pid,v in shares.items():
                    all_weights[pid]+=v
        self.result += '\\nأوزان جميع الخطط (بما فيها التكلفة):\\n'+'\\n'.join(f'{plans.browse(pid).display_name}: {v:.4f}' for pid,v in sorted(all_weights.items()))
        self.result += f'\\nإجمالي أوزان جميع الخطط: {sum(all_weights.values()):.4f}'
        for e,cat,days,shares,warnings in rows:
            if self.employee_search and self.employee_search.casefold() not in e.name.casefold():
                continue
            if self.employee_filter=='eligible' and not days or self.employee_filter=='review' and not warnings or self.employee_filter=='excluded' and days:
                continue
            names=', '.join(f'{plans.browse(p).display_name}: {v:.4f}' for p,v in shares.items())
            vals=[e.name,dict(CATEGORY).get(cat,cat),str(days),names,'؛ '.join(warnings)]
            parts.append(Markup('<tr>')+Markup('').join(Markup('<td>%s</td>')%escape(v) for v in vals)+Markup('</tr>'))
        self.employee_details=Markup('<table class="table table-sm" dir="rtl"><thead><tr><th>الموظف</th><th>التصنيف الأساسي</th><th>أيام مؤهلة</th><th>الأوزان</th><th>ملاحظات</th></tr></thead><tbody>')+Markup('').join(parts)+Markup('</tbody></table>')
        return {'type':'ir.actions.act_window','name':'معاينة الأوزان','res_model':self._name,'res_id':self.id,'view_mode':'form','target':'current'}
