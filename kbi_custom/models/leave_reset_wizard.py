from odoo import models, fields


class LeaveResetWizard(models.TransientModel):
    _name = 'leave.reset.wizard'
    _description = 'Leave Reset Confirmation'

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees'
    )

    def action_yes(self):
        self.employee_ids.write({
            'used_vacance_days': 0.0,
        })
        return {'type': 'ir.actions.act_window_close'}

    def action_no(self):
        return {'type': 'ir.actions.act_window_close'}