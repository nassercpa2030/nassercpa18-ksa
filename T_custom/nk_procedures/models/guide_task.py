from odoo import fields, models

class GuideTask(models.Model):
    _name = 'nk.guide.task'
    _description = 'Guide Task'
    _order = 'name, id'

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
