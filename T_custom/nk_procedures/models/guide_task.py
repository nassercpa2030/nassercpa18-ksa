from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

class GuideTask(models.Model):
    _name = 'nk.guide.task'
    _description = 'Guide Task'
    _order = 'sequence, name, id'

    name = fields.Char(string='المهمة', required=True, translate=True)
    description = fields.Html(string='الإجراءات', translate=True)
    category = fields.Selection([
        ('sales', 'العملاء والمبيعات'),
        ('expenses', 'المصروفات والعهد'),
        ('hr', 'الموظفون والرواتب'),
        ('bank', 'البنوك والتحصيلات'),
        ('assets', 'الأصول الثابتة'),
        ('quality', 'الجودة والأرشيف'),
        ('accounting', 'القيود والتسويات'),
        ('analytics', 'مراكز الربحية والتكلفة'),
        ('development', 'التطوير والتحسين'),
    ], string='مجال العمل', index=True)

    sequence = fields.Integer(default=10, string='الترتيب')
    active = fields.Boolean(default=True)
    category_id = fields.Many2one('nk.guide.category', string='القسم', ondelete='restrict', index=True)
    responsible = fields.Char(string='المسؤول عن التنفيذ', translate=True)
    requirements = fields.Html(string='المستندات والمتطلبات', translate=True)
    controls = fields.Html(string='الضوابط الرقابية', translate=True)
    step_ids = fields.One2many('nk.guide.step', 'task_id', string='خطوات التنفيذ')
    action_id = fields.Many2one('ir.actions.act_window', string='شاشة التنفيذ', groups='base.group_system', ondelete='set null')
    open_new = fields.Boolean(string='فتح سجل جديد')
    has_action = fields.Boolean(compute='_compute_has_action')

    def _compute_has_action(self):
        for rec in self:
            rec.has_action = bool(rec.sudo().action_id)

    def action_execute(self):
        self.ensure_one()
        self.check_access('read')
        if not self.active:
            raise UserError(_('هذه المهمة مؤرشفة'))
        action = self.sudo().action_id
        if not action:
            raise UserError(_('لم يتم تحديد شاشة التنفيذ'))
        # Return only a normal window action; target model permissions remain in force.
        model = self.env[action.res_model]
        model.check_access('create' if self.open_new else 'read')
        result = action.sudo()._get_action_dict()
        if self.open_new:
            result.update(views=[(False, 'form')], view_mode='form', res_id=False, target='current')
        return result


class GuideCategory(models.Model):
    _name = 'nk.guide.category'
    _description = 'Guide Category'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True, string='القسم')
    code = fields.Char(index=True, string='الرمز')
    icon = fields.Char(default='fa-book', string='أيقونة Font Awesome')
    sequence = fields.Integer(default=10, string='الترتيب')
    active = fields.Boolean(default=True)

    @api.model
    def migrate_legacy_tasks(self):
        if not self.env.is_superuser() and not self.env.user.has_group('base.group_system'):
            raise AccessError(_('غير مصرح'))
        for cat in self.with_context(active_test=False).search([('code', '!=', False)]):
            self.env['nk.guide.task'].with_context(active_test=False).search([('category_id', '=', False), ('category', '=', cat.code)]).write({'category_id': cat.id})

class GuideStep(models.Model):
    _name = 'nk.guide.step'
    _description = 'Guide Step'
    _order = 'sequence, id'

    task_id = fields.Many2one('nk.guide.task', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10, string='الترتيب')
    name = fields.Char(required=True, translate=True, string='الخطوة')
    description = fields.Html(translate=True, string='التعليمات')
    attachment_ids = fields.Many2many('ir.attachment', 'nk_guide_step_attachment_rel', 'step_id', 'attachment_id', string='الصور والملفات', copy=False)
