from odoo import fields, models

class GuideTask(models.Model):
    _name = 'nk.guide.task'
    _description = 'Guide Task'
    _order = 'name, id'

    name = fields.Char(required=True, translate=True)
    description = fields.Html(translate=True)
