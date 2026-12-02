from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nex_renew_notice_weeks = fields.Integer(
        related='company_id.nex_renew_notice_weeks', readonly=False)
    nex_renew_emails = fields.Char(
        related='company_id.nex_renew_emails', readonly=False)
    nex_renew_pic_department_ids = fields.Many2many(
        related='company_id.nex_renew_pic_department_ids', readonly=False)
    nex_renew_pic_employee_ids = fields.Many2many(
        related='company_id.nex_renew_pic_employee_ids', readonly=False)
    nex_renew_use_appraisal = fields.Boolean(
        related='company_id.nex_renew_use_appraisal', readonly=False)
    nex_renew_use_meeting = fields.Boolean(
        related='company_id.nex_renew_use_meeting', readonly=False)
