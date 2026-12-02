# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.

{
    # App Information
    "name": "HR Analytics Dashboard",
    "category": "Human Resources",
    "version": "1.0.0",
    "license": "LGPL-3",
    "sequence": 1,

    # Author
    "author": "YoungWings Technologies",
    "maintainer": "YoungWings Technologies",
    "website": "https://www.youngwingstechnologies.com/",
    "support": "support@youngwingstechnologies.com",

    # Dependencies
    "external_dependencies": {"python": ["xlsxwriter"]},
    "depends": ["hr", "hr_contract", "hr_holidays", "web"],

    # Banner
    "images": ["static/description/banner.png"],

    # Views
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "data/ywt_hr_analytics_band_data.xml",
        "views/ywt_hr_analytics_dashboard_action.xml",
        "views/ywt_hr_analytics_snapshot_views.xml",
        "views/hr_employee_views.xml",
        "views/hr_departure_reason_views.xml",
        "views/res_config_settings_views.xml",
        "views/menu_views.xml",
    ],

    # Assets
    "assets": {
        "web.assets_backend": [
            "ywt_hr_analytics_dashboard/static/src/scss/ywt_hr_analytics_dashboard.scss",
            "ywt_hr_analytics_dashboard/static/src/dashboard/ywt_hr_chart.xml",
            "ywt_hr_analytics_dashboard/static/src/dashboard/ywt_hr_chart.js",
            "ywt_hr_analytics_dashboard/static/src/dashboard/ywt_hr_analytics_dashboard.xml",
            "ywt_hr_analytics_dashboard/static/src/dashboard/ywt_hr_analytics_insights.xml",
            "ywt_hr_analytics_dashboard/static/src/dashboard/ywt_hr_analytics_dashboard.js",
        ],
        "web.assets_tests": [
            "ywt_hr_analytics_dashboard/static/tests/tours/ywt_hr_analytics_tour.js",
        ],
    },

    # Hooks
    "post_init_hook": "post_init_hook",

    # Technical
    "installable": True,
    "auto_install": False,
    "application": True,

    # Price
    "price": 0.00,
    "currency": "EUR",

    # Summary & Description
    "summary": "HR Analytics Dashboard turns Odoo employee, contract and time off data into the workforce metrics leadership asks for: live headcount, attrition and joiner/leaver trends, headcount cost by department, leave trends and balances, retention risk scores, gender pay gap, unused leave liability, HR alerts, tenure and demographic distribution, period comparison and Excel export, all in one secure, multi-company dashboard.",
    "description": """HR Analytics Dashboard gives HR managers, HR business partners, CEOs and CFOs a single, live view of the workforce inside Odoo, without spreadsheets or manual consolidation.

The dashboard reports total headcount with a department, company and job breakdown. It calculates the attrition rate on a configurable basis (average monthly, average, opening or closing headcount), with an annualized rate, the retention rate, the voluntary and involuntary split, new-hire (first-year) turnover and a monthly joiners and leavers trend.

Headcount cost by department and job is calculated from running contract wages. It includes an employer overhead percentage, multi-currency conversion and a monthly cost trend. Cost figures are visible only to authorized roles.

Time Off analytics cover days taken by leave type, department and month, the absence rate, pending approvals, a leave balances overview (allocated, taken, pending, remaining) and a Bradford Factor ranking of frequent short absences.

Tenure, age, gender and employee type distributions use configurable bands. Every KPI is compared with the previous period or the same period last year. Automatic insights highlight departments whose attrition runs well above the company average.

A retention risk score (0-100) explains, for every employee, the signals behind it and the action to take. The pay equity report gives the mean and median gender pay gap, pay quartiles and gaps by job and department. Unused leave is valued as a liability, and an alerts list tracks contracts ending, trial periods, visa and work permit expiry, planned departures and work anniversaries. Line managers can be limited to their departments and their direct and indirect reports.

Monthly headcount snapshots feed standard Odoo pivot and graph analysis, every figure drills down to the underlying employees or leave requests, and the complete dashboard exports to Excel in one click.""",
}
