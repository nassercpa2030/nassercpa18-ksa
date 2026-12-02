from odoo import models


class ApprovalRequest(models.Model):
    _inherit = 'approval.request'

    def action_approve(self):
        result = super().action_approve()

        if self.env.user.id == 562:
            for request in self:
                if request.id == 16:
                    employee = request.request_owner_employee_id

                    if employee:
                        employee.write({
                            'resumption_work_after_leave':
                                request.resumption_work_after_leave,
                            'old_vacance_days':
                                request.old_vacance_days,
                        })

                        employee.action_create_leave_allocation()

        return result