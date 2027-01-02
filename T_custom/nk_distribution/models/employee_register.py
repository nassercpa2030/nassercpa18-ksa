from collections import defaultdict
import base64
import io
import xlsxwriter
from markupsafe import Markup, escape
from datetime import date
from calendar import monthrange
from odoo import fields, models
from odoo.exceptions import AccessError, ValidationError

class EmployeeRegister(models.TransientModel):
    _name = 'nk.employee.register'
    _description = 'Employee register inspection'
    date_start = fields.Date(required=True, default=lambda s: date(fields.Date.today().year-1,10,1), string='من شهر')
    date_end = fields.Date(required=True, default=fields.Date.today, string='إلى شهر')
    account_id = fields.Many2one('account.account', required=True, string='حساب مصدر التوزيع', default=lambda s:s.env['account.account'].search([('code','=','41011001'),('company_ids','in',s.env.company.ids)],limit=1))
    line_ids = fields.One2many('nk.employee.register.line','register_id',readonly=True)
    reliable_from = fields.Date(string='بداية البيانات المعتمدة', required=True, default=lambda s: date(2025,10,1))
    contract_summary = fields.Html(readonly=True, sanitize=True)
    movements_only = fields.Boolean(string='موظفون لديهم حركات فقط')
    filter_plan_id = fields.Many2one('account.analytic.plan', string='تصفية بالخطة الحالية')
    exceptions = fields.Html(readonly=True, sanitize=True)
    matrix = fields.Html(readonly=True, sanitize=True)
    export_file = fields.Binary(readonly=True, attachment=False)
    export_name = fields.Char(readonly=True)
    def action_load(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('غير مصرح.')
        start = self.date_start.replace(day=1)
        end = self.date_end.replace(day=monthrange(self.date_end.year,self.date_end.month)[1])
        if end < start or (end.year-start.year)*12+end.month-start.month >= 36:
            raise ValidationError('حدد فترة صحيحة لا تتجاوز 36 شهراً.')
        company = self.env.company
        if company not in self.account_id.company_ids:
            raise ValidationError('الحساب لا يتبع الشركة الحالية.')
        employees = self.env['hr.employee'].with_context(active_test=False).search([('company_id','=',company.id)],order='name,id')
        contracts = self.env['hr.contract'].with_context(active_test=False).search([('company_id','=',company.id),('employee_id','in',employees.ids)])
        contracts_by_employee = defaultdict(list)
        for contract in contracts:
            contracts_by_employee[contract.employee_id.id].append(contract)
        identities = defaultdict(list)
        def identity(e):
            return str(e.residency_visa_number or e.identification_id or '').strip()
        for e in employees:
            if identity(e):
                identities[identity(e)].append(e.id)
        owners = defaultdict(list)
        for e in employees:
            if e.related_partner_id:
                owners[e.related_partner_id.id].append(e.id)
        lines = self.env['account.move.line'].search([('company_id','=',company.id),('parent_state','=','posted'),('account_id','=',self.account_id.id),('date','>=',start),('date','<=',end),('partner_id','in',list(owners))])
        by_month = defaultdict(list)
        for line in lines:
            by_month[(line.partner_id.id,line.date.replace(day=1))].append(line)
        accounts = self.env['account.analytic.account'].with_context(active_test=False).search([('company_id','in',[False,company.id])])
        names = {a.id: a.plan_id.display_name + ' / ' + a.display_name for a in accounts}
        months = []
        m = start
        while m <= end:
            months.append(m)
            m = date(m.year+(m.month==12),m.month%12+1,1)
        vals = []
        for e in employees:
            if self.filter_plan_id and e.analytic_plan != self.filter_plan_id:
                continue
            if self.movements_only and not any(by_month.get((e.related_partner_id.id,m)) for m in months):
                continue
            raw = identity(e)
            valid = len(raw)==10 and raw.isascii() and raw.isdigit()
            category = 'سعودي' if valid and raw.startswith('1') else 'مقيم' if valid and raw.startswith('2') else 'غير محدد'
            basic_warnings = []
            if category == 'غير محدد': basic_warnings.append('هوية ناقصة أو غير مطابقة')
            if raw and len(identities[raw])>1: basic_warnings.append('هوية مكررة')
            if e.country_id and category != 'غير محدد' and ((e.country_id.code=='SA') != (category=='سعودي')):
                basic_warnings.append('تعارض الهوية والجنسية')
            if e.is_non_resident: basic_warnings.append('غير مقيم حسب بطاقة الموظف')
            if e.related_partner_id and len(owners[e.related_partner_id.id])>1: basic_warnings.append('جهة اتصال مشتركة - لا يعتمد الربط')
            if not e.related_partner_id: basic_warnings.append('جهة اتصال غير مرتبطة')
            if not (e.ywt_joining_date or e.first_contract_date): basic_warnings.append('تاريخ تعيين مفقود')
            if not e.active and not e.departure_date: basic_warnings.append('مؤرشف دون تاريخ انتهاء')
            joining = e.ywt_joining_date or e.first_contract_date
            departure = e.departure_date
            partner = e.related_partner_id
            for m in months:
                last = m.replace(day=monthrange(m.year,m.month)[1])
                evidence = by_month.get((partner.id,m),[])
                outside = bool((joining and joining>last) or (departure and departure<m))
                overlapping = [c for c in contracts_by_employee[e.id] if c.date_start and c.date_start<=last and (not c.date_end or c.date_end>=m)]
                valid_contracts = [c for c in overlapping if c.state in ('open','close') and not outside and max(m,c.date_start,joining or m)<=min(last,c.date_end or last,departure or last)]
                shared = bool(partner and len(owners[partner.id])>1)
                if outside:
                    verification = 'حركة خارج الخدمة' if evidence else 'خارج الخدمة'
                elif last < self.reliable_from:
                    verification = 'قبل بداية البيانات المعتمدة'
                elif shared and evidence:
                    verification = 'ربط مشترك يحتاج مراجعة'
                elif valid_contracts and evidence:
                    verification = 'عقد وحركة - مراجعة التوزيع'
                elif valid_contracts:
                    verification = 'عقد دون حركة'
                elif evidence:
                    verification = 'حركة دون عقد صالح'
                else:
                    verification = 'أدلة غير كافية'
                contract_text = '\n'.join('%s | %s | %s | %s | %s' % (c.id,c.date_start or '',c.date_end or 'مستمر',c.state,'مؤرشف' if not c.active else 'نشط') for c in overlapping)
                patterns = set()
                for line in evidence:
                    dist = line.analytic_distribution or {}
                    parts = []
                    for key,pct in sorted(dist.items()):
                        label = ' + '.join(names.get(int(x),'#'+x) for x in key.split(',') if x.isdigit())
                        parts.append(f'{label}: {pct:g}%')
                    patterns.add(' | '.join(parts) or 'بدون توزيع')
                warnings = []
                if len(valid_contracts)>1: warnings.append('عقود صالحة متعددة')
                if overlapping and not valid_contracts: warnings.append('عقد متداخل غير مؤهل')
                if not evidence: warnings.append('لا توجد حركة')
                if len(patterns)>1: warnings.append('توزيعات متعددة')
                if 'بدون توزيع' in patterns: warnings.append('حركة دون توزيع')
                if evidence and ((joining and joining>last) or (departure and departure<m)): warnings.append('حركة خارج الخدمة')
                vals.append({'register_id':self.id,'employee_id':e.id,'contract_ids':[(6,0,[c.id for c in overlapping])],'contract_info':contract_text,'valid_contract_count':len(valid_contracts),'has_movement':bool(evidence),'verification':verification,'identity_number':raw,'nationality':e.country_id.name or '', 'category':category,'basic_notes':'؛ '.join(basic_warnings),'partner_id':partner.id,'joining':joining,'departure':departure,'plan_id':e.analytic_plan.id,'archived':not e.active,'month':m,'distribution':'\n'.join(sorted(patterns)),'notes':'؛ '.join(warnings),'move_line_ids':[(6,0,[l.id for l in evidence])]})
        self.line_ids.unlink()
        self.env['nk.employee.register.line'].create(vals)
        self._build_matrix(months)
        return {'type':'ir.actions.act_window','res_model':self._name,'res_id':self.id,'view_mode':'form','target':'current','name':'سجل الموظفين الشهري'}

    def _build_matrix(self, months):
        self.ensure_one()
        grouped = defaultdict(dict)
        for line in self.line_ids:
            grouped[line.employee_id.id][line.month] = line
        base_headers = ['معرف الموظف','الموظف','رقم الهوية','الجنسية','التصنيف المبدئي','معرف جهة الاتصال','جهة الاتصال','تاريخ التعيين','تاريخ انتهاء الخدمة','الخطة الحالية','مؤرشف','ملاحظات أساسية']
        n = len(base_headers)
        headers = base_headers + [m.strftime('%Y-%m') for m in months]
        stream = io.BytesIO()
        book = xlsxwriter.Workbook(stream, {'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False})
        sheet = book.add_worksheet('سجل الموظفين')
        detail = book.add_worksheet('التفاصيل الشهرية')
        fmt = book.add_format({'bold':True,'bg_color':'#344E62','font_color':'white','text_wrap':True})
        wrap = book.add_format({'text_wrap':True,'valign':'top'})
        for ws in (sheet,detail):
            ws.right_to_left()
            ws.freeze_panes(1,2)
            ws.set_column(0,1,30)
            ws.set_column(2,5,20)
        sheet.set_column(2,n-1,20)
        detail.set_column(2,n-1,20)
        sheet.set_column(n,len(headers)-1,32)
        detail.set_column(n,n+8,32)
        sheet.write_row(0,0,headers,fmt)
        detail.write_row(0,0,base_headers+['الشهر','التوزيع','ملاحظات','معرفات الحركات','العقود المتداخلة','عدد العقود الصالحة','وجود حركة','حالة التحقق'],fmt)
        html = [Markup('<div style="overflow-x:auto"><table class="table table-sm table-bordered" dir="rtl"><thead><tr>') + Markup('').join(Markup('<th>%s</th>') % escape(h) for h in headers) + Markup('</tr></thead><tbody>')]
        dr = 1
        issues = []
        counts = defaultdict(int)
        contract_sheet = book.add_worksheet('العقود')
        contract_sheet.right_to_left()
        contract_sheet.freeze_panes(1,2)
        contract_sheet.set_column(0,7,25)
        contract_sheet.write_row(0,0,['معرف الموظف','الموظف','معرف العقد','العقد','البداية','النهاية','الحالة الحالية','مؤرشف'],fmt)
        seen_contracts = set()
        cr = 1
        for i, records in enumerate(sorted(grouped.values(),key=lambda x:next(iter(x.values())).employee_id.name),1):
            first = next(iter(records.values()))
            basic = [str(first.employee_id.id),first.employee_id.name,first.identity_number or '',first.nationality or '',first.category or '',str(first.partner_id.id or ''),first.partner_id.display_name or '',str(first.joining or ''),str(first.departure or ''),first.plan_id.display_name or '', 'نعم' if first.archived else 'لا',first.basic_notes or '']
            if first.basic_notes:
                issues.append((first.employee_id.name,first.basic_notes))
            cells = list(basic)
            for m in months:
                l = records.get(m)
                if not l:
                    cells.append('خارج الفترة')
                    continue
                value = l.distribution or 'لا توجد حركة'
                if l.notes and l.distribution:
                    value += ' ⚠'
                cells.append(value + '\n' + l.verification)
                counts[(m.strftime('%Y-%m'),l.verification)] += 1
                for c in l.contract_ids:
                    if c.id not in seen_contracts:
                        seen_contracts.add(c.id)
                        contract_sheet.write_row(cr,0,[str(l.employee_id.id),l.employee_id.name,str(c.id),c.name,str(c.date_start or ''),str(c.date_end or ''),c.state,'نعم' if not c.active else 'لا'],wrap)
                        cr += 1
                detail.write_row(dr,0,basic+[m.strftime('%Y-%m'),l.distribution or '',l.notes or '',', '.join(map(str,l.move_line_ids.ids)),l.contract_info or '',l.valid_contract_count,'نعم' if l.has_movement else 'لا',l.verification],wrap)
                dr += 1
            sheet.write_row(i,0,cells,wrap)
            html.append(Markup('<tr>')+Markup('').join(Markup('<td style="min-width:110px;white-space:pre-wrap">%s</td>') % escape(v) for v in cells)+Markup('</tr>'))
        sheet.autofilter(0,0,len(grouped),len(headers)-1)
        detail.autofilter(0,0,dr-1,n+7)
        contract_sheet.autofilter(0,0,cr-1,7)
        summary = book.add_worksheet('ملخص التحقق')
        summary.right_to_left()
        summary.set_column(0,2,35)
        summary.write_row(0,0,['الشهر','حالة التحقق','عدد السجلات'],fmt)
        for idx, ((month,status),count) in enumerate(sorted(counts.items()),1):
            summary.write_row(idx,0,[month,status,count])
        self.contract_summary = Markup('<table class="table table-sm" dir="rtl"><thead><tr><th>الشهر</th><th>حالة التحقق</th><th>عدد السجلات</th></tr></thead><tbody>') + Markup('').join(Markup('<tr><td>%s</td><td>%s</td><td>%s</td></tr>') % (escape(m),escape(s),count) for (m,s),count in sorted(counts.items())) + Markup('</tbody></table>')
        review = book.add_worksheet('مراجعة البيانات')
        review.right_to_left()
        review.set_column(0,0,35)
        review.set_column(1,1,90)
        review.write_row(0,0,['الموظف','ملاحظات أساسية'],fmt)
        for idx, issue in enumerate(issues,1):
            review.write_row(idx,0,issue,wrap)
        self.exceptions = Markup('<table class="table table-sm" dir="rtl"><thead><tr><th>الموظف</th><th>ملاحظات أساسية</th></tr></thead><tbody>') + Markup('').join(Markup('<tr><td>%s</td><td>%s</td></tr>') % (escape(a),escape(b)) for a,b in issues) + Markup('</tbody></table>')
        book.close()
        self.matrix = Markup('').join(html)+Markup('</tbody></table></div>')
        self.export_file = base64.b64encode(stream.getvalue())
        self.export_name = 'employee_register.xlsx'

class EmployeeRegisterLine(models.TransientModel):
    _name = 'nk.employee.register.line'
    _description = 'Employee monthly register row'
    _order = 'employee_id,month,id'
    register_id = fields.Many2one('nk.employee.register',required=True,ondelete='cascade')
    employee_id = fields.Many2one('hr.employee',string='الموظف')
    partner_id = fields.Many2one('res.partner',string='جهة الاتصال')
    identity_number = fields.Char(string='رقم الهوية', readonly=True)
    nationality = fields.Char(string='الجنسية', readonly=True)
    category = fields.Char(string='التصنيف المبدئي', readonly=True)
    basic_notes = fields.Char(string='ملاحظات أساسية', readonly=True)
    contract_ids = fields.Many2many('hr.contract', string='العقود المتداخلة', readonly=True)
    contract_info = fields.Text(string='تفاصيل العقود', readonly=True)
    valid_contract_count = fields.Integer(string='العقود الصالحة', readonly=True)
    has_movement = fields.Boolean(string='وجود حركة', readonly=True)
    verification = fields.Char(string='حالة التحقق', readonly=True)
    joining = fields.Date(string='تاريخ التعيين')
    departure = fields.Date(string='تاريخ انتهاء الخدمة')
    plan_id = fields.Many2one('account.analytic.plan',string='الخطة الحالية')
    archived = fields.Boolean(string='مؤرشف')
    month = fields.Date(string='الشهر')
    distribution = fields.Text(string='التوزيع الفعلي في القيود')
    notes = fields.Char(string='ملاحظات')
    move_line_ids = fields.Many2many('account.move.line',string='الحركات المصدرية')
