from odoo import api, fields, models
from odoo.exceptions import ValidationError

class AllocationRule(models.Model):
    _name = 'nk.allocation.rule'
    _description = 'Allocation rule definition'
    _order = 'sequence, id'
    _check_company_auto = True

    name = fields.Char(string='اسم القاعدة', required=True)
    active = fields.Boolean(string='نشط', default=True)
    sequence = fields.Integer(string='ترتيب التنفيذ', default=10)
    company_id = fields.Many2one('res.company', string='الشركة', required=True, default=lambda self: self.env.company)
    basis_id = fields.Many2one('nk.allocation.basis', string='أساس التوزيع', required=True, ondelete='restrict', check_company=True)
    cost_plan_id = fields.Many2one('account.analytic.plan', string='مركز التكلفة المصدر', required=True, ondelete='restrict')
    allowed_cost_ids = fields.Many2many('account.analytic.plan', compute='_compute_allowed_plans')
    allowed_profit_ids = fields.Many2many('account.analytic.plan', compute='_compute_allowed_plans')
    recipient_mode = fields.Selection([('all','جميع مراكز الربحية النشطة'),('selected','مراكز محددة')], string='المراكز المستفيدة', required=True, default='all')
    recipient_ids = fields.Many2many('account.analytic.plan', 'nk_rule_recipient_rel', 'rule_id', 'plan_id', string='المراكز المحددة')
    excluded_ids = fields.Many2many('account.analytic.plan', 'nk_rule_excluded_rel', 'rule_id', 'plan_id', string='المراكز المستثناة')
    account_mode = fields.Selection([('all','جميع حسابات تكلفة المصدر'),('selected','حسابات محددة')], string='الحسابات المالية', required=True, default='all')
    account_ids = fields.Many2many('account.account', 'nk_rule_account_rel', 'rule_id', 'account_id', string='الحسابات المحددة', check_company=True)
    percentage = fields.Float(string='نسبة التحميل %', required=True, default=100)
    date_start = fields.Date(string='بداية التطبيق', required=True)
    date_end = fields.Date(string='نهاية التطبيق')
    frequency = fields.Selection([('monthly','شهري')], string='الدورية', required=True, default='monthly')
    allow_negative = fields.Boolean(string='السماح بالتكلفة السالبة', default=True)
    notes = fields.Text(string='ملاحظات')
    effective_recipient_ids = fields.Many2many('account.analytic.plan', compute='_compute_recipients', string='المراكز المستفيدة فعلياً')

    @api.depends('company_id')
    def _compute_allowed_plans(self):
        for rec in self:
            plans = self.env['account.analytic.plan']
            if rec.company_id and rec.company_id in self.env.companies:
                plans = plans.with_company(rec.company_id)
                rec.allowed_cost_ids = plans.browse([x['id'] for x in plans.nk_cost_centers()])
                rec.allowed_profit_ids = plans.browse([x['id'] for x in plans.nk_profit_centers()])
            else:
                rec.allowed_cost_ids = rec.allowed_profit_ids = plans.browse([])

    @api.depends('allowed_profit_ids','recipient_mode','recipient_ids','excluded_ids')
    def _compute_recipients(self):
        for rec in self:
            selected = rec.allowed_profit_ids if rec.recipient_mode == 'all' else rec.recipient_ids & rec.allowed_profit_ids
            rec.effective_recipient_ids = selected - rec.excluded_ids

    @api.onchange('company_id')
    def _onchange_company(self):
        self.cost_plan_id = self.basis_id = False
        self.recipient_ids = self.excluded_ids = self.account_ids = False

    @api.constrains('company_id','basis_id','cost_plan_id','recipient_mode','recipient_ids','excluded_ids','account_mode','account_ids','percentage','date_start','date_end','active')
    def _validate_rule(self):
        for rec in self:
            if rec.company_id not in self.env.companies:
                raise ValidationError('الشركة خارج نطاق الصلاحيات.')
            if rec.basis_id.company_id != rec.company_id or (rec.active and not rec.basis_id.active):
                raise ValidationError('اختر أساساً نشطاً من الشركة نفسها.')
            if not 0 < rec.percentage <= 100:
                raise ValidationError('نسبة التحميل يجب أن تكون أكبر من صفر ولا تتجاوز 100.')
            if rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError('تاريخ النهاية يسبق البداية.')
            if not rec.active:
                continue
            if rec.cost_plan_id not in rec.allowed_cost_ids:
                raise ValidationError('اختر مركز تكلفة نشطاً من الإعدادات.')
            if (rec.recipient_ids | rec.excluded_ids) - rec.allowed_profit_ids:
                raise ValidationError('اختر مراكز ربحية نشطة من الإعدادات.')
            if not rec.effective_recipient_ids:
                raise ValidationError('يجب وجود مركز ربحية مستفيد واحد على الأقل.')
            if rec.account_mode == 'selected' and not rec.account_ids:
                raise ValidationError('حدد الحسابات المالية المطلوبة.')
