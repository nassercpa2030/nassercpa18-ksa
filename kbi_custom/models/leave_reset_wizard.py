from odoo import models, fields


class LeaveResetWizard(models.TransientModel):
    _name = 'leave.reset.wizard'
    _description = 'Leave Reset Confirmation'

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees'
    )

    def action_yes(self):
        self.ensure_one()

        self.employee_ids.action_process_leave_allocation_after_confirmation()

        return {'type': 'ir.actions.act_window_close'}

    def action_no(self):

        #Close without doing Anything
        return {'type': 'ir.actions.act_window_close'}
