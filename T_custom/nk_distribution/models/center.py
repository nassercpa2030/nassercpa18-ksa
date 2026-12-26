from odoo import api, fields, models

class ProfitCenter(models.Model):
    _name = 'nk.distribution.center'
    _description = 'Profitability center'
    _order = 'code, id'

    code = fields.Char(required=True)
    plan_id = fields.Many2one('account.analytic.plan', required=True, ondelete='restrict')
    manager_name = fields.Char()
    user_ids = fields.Many2many('res.users', string='Authorized users')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    _sql_constraints = [('center_company_code_unique', 'unique(company_id, code)', 'Center code must be unique per company.')]

    @api.model
    def _seed_centers(self):
        names = {'101': 'محمد عطية', '103': 'عمرو عبد المجيد', '104': 'محمد شاكر', '110': 'محمد عثمان', '111': 'محمد خليفة', '200': 'عبد الله جمال'}
        company = self.env.ref('base.main_company')
        for code, manager in names.items():
            if self.with_context(active_test=False).search_count([('company_id', '=', company.id), ('code', '=', code)]):
                continue
            plans = self.env['account.analytic.plan'].search([('name', '=', code)], limit=2)
            if len(plans) == 1:
                self.create({'code': code, 'plan_id': plans.id, 'manager_name': manager, 'company_id': company.id})
