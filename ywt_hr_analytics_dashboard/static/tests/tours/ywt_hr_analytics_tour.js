/** @odoo-module **/
// Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.

import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("ywt_hr_analytics_dashboard_tour", {
    url: "/odoo/action-ywt_hr_analytics_dashboard.action_ywt_hr_analytics_dashboard",
    steps: () => [
        { content: "Dashboard KPIs are displayed", trigger: ".o_ywt_hr_analytics .o_ywt_hr_kpi_headcount" },
        { content: "Movement chart is rendered", trigger: ".o_ywt_hr_chart canvas" },
        {
            content: "The dashboard scrolls",
            trigger: ".o_content.o_ywt_hr_analytics",
            run() {
                const el = document.querySelector(".o_content.o_ywt_hr_analytics");
                el.scrollTop = 300;
                if (el.scrollHeight <= el.clientHeight || el.scrollTop === 0) {
                    throw new Error("The HR Analytics dashboard cannot be scrolled.");
                }
                el.scrollTop = 0;
            },
        },
        { content: "Open the Headcount tab", trigger: ".o_ywt_hr_tabs button[data-tab='workforce']", run: "click" },
        { content: "Department summary", trigger: ".o_ywt_hr_table th:contains('Manager')" },
        { content: "Open the Attrition tab", trigger: ".o_ywt_hr_tabs button[data-tab='attrition']", run: "click" },
        { content: "Departure reasons", trigger: "h3:contains('Departure Reasons')" },
        { content: "Open the Cost tab", trigger: ".o_ywt_hr_tabs button[data-tab='cost']", run: "click" },
        { content: "Cost KPIs", trigger: ".o_ywt_hr_stat_label:contains('Monthly Headcount Cost')" },
        { content: "Open the Time Off tab", trigger: ".o_ywt_hr_tabs button[data-tab='leave']", run: "click" },
        { content: "Balances overview", trigger: "h3:contains('Balances Overview')" },
        { content: "Open the Distribution tab", trigger: ".o_ywt_hr_tabs button[data-tab='distribution']", run: "click" },
        { content: "Tenure bands", trigger: "h3:contains('Tenure Bands')" },
        { content: "Open the Retention Risk tab", trigger: ".o_ywt_hr_tabs button[data-tab='risk']", run: "click" },
        { content: "Employees to retain", trigger: "h3:contains('Employees to Retain')" },
        { content: "Open the Pay Equity tab", trigger: ".o_ywt_hr_tabs button[data-tab='pay']", run: "click" },
        { content: "Pay quartiles", trigger: "h3:contains('Pay Quartiles')" },
        { content: "Open the Alerts tab", trigger: ".o_ywt_hr_tabs button[data-tab='alerts']", run: "click" },
        { content: "Upcoming events", trigger: "h3:contains('Upcoming Events')" },
        { content: "Filter on anniversaries", trigger: ".o_ywt_hr_alert_count[data-alert='anniversary']", run: "click" },
        { content: "Back to the Cost tab", trigger: ".o_ywt_hr_tabs button[data-tab='cost']", run: "click" },
        { content: "Unused leave liability", trigger: "h3:contains('Unused Leave Liability')" },
        { content: "Open the department filter", trigger: ".o_ywt_hr_filter_btn:contains('Departments')", run: "click" },
        { content: "Department search box", trigger: ".o_ywt_hr_dropdown_menu input[type='text']" },
        { content: "Back to the overview", trigger: ".o_ywt_hr_tabs button[data-tab='overview']", run: "click" },
        { content: "Drill down into the headcount", trigger: ".o_ywt_hr_kpi_headcount", run: "click" },
        { content: "Employee list is opened", trigger: ".o_list_view" },
    ],
});
