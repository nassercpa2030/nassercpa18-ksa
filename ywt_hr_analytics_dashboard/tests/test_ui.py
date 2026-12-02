# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install', 'ywt_hr_analytics')
class TestYwtHrAnalyticsUi(HttpCase):

    def test_dashboard_tour(self):
        self.env['ywt.hr.analytics.dashboard'].ywt_clear_cache()
        self.start_tour(
            "/odoo/action-ywt_hr_analytics_dashboard.action_ywt_hr_analytics_dashboard",
            'ywt_hr_analytics_dashboard_tour', login='admin', timeout=180)
