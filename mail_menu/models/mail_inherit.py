from odoo import api, exceptions, fields, models, _
import datetime


class MailMail(models.Model):
    _inherit = 'mail.mail'

    all_user_bool = fields.Boolean(string="All User")
    body_content_bool = fields.Boolean("Edit Body")
    body_content_html = fields.Html("Body")

    @api.onchange('body_content_html')
    def body_content_html_onchange(self):
        self.write({
            'body_html': self.body_content_html,
        })

    @api.onchange('all_user_bool')
    def all_user_bool_onchange(self):
        if self.all_user_bool:
            user = self.env['res.partner'].search([])
            partner_ids = []
            for i in user:
                partner_ids.append(i.id)
            self.write({
                'recipient_ids': [(6, 0, partner_ids)]
            })
        else:
            self.write({
                'recipient_ids': False,
            })
