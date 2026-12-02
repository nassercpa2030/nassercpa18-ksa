from odoo import fields, http
from odoo.http import content_disposition, request


class NexaContractRenewalExport(http.Controller):

    @http.route('/nexa_contract_renewal/export_xlsx', type='http', auth='user', methods=['GET'])
    def nex_export_xlsx(self, ids=None, department_id=None, **kwargs):
        Renewal = request.env['nex.contract.renewal']
        Renewal._nex_check_manager()
        domain = [('company_id', 'in', request.env.companies.ids)]
        if ids:
            domain.append(('id', 'in', [int(i) for i in ids.split(',') if i.strip().isdigit()]))
        if department_id and str(department_id).isdigit() and int(department_id):
            domain.append(('department_id', 'child_of', int(department_id)))
        renewals = Renewal.search(domain, order='date_end, id')
        filename = 'Contract Renewals %s.xlsx' % fields.Date.context_today(Renewal)
        return request.make_response(renewals._nex_export_xlsx(), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(filename)),
        ])
