# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
import json

from odoo import http
from odoo.http import content_disposition, request


class YwtHrAnalyticsController(http.Controller):

    @http.route('/ywt/hr_analytics/export_xlsx', type='http', auth='user', methods=['POST'])
    def ywt_export_xlsx(self, filters='{}', **kwargs):
        try:
            filters = json.loads(filters or '{}')
        except ValueError:
            filters = {}
        filename, content = request.env['ywt.hr.analytics.export'].export_xlsx(filters)
        return request.make_response(content, headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(filename)),
        ])
