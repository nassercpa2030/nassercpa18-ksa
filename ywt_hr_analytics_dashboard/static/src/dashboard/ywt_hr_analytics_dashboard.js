/** @odoo-module **/
// Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.

import { Component, markRaw, onWillStart, useExternalListener, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { download } from "@web/core/network/download";
import { registry } from "@web/core/registry";
import { formatFloat } from "@web/core/utils/numbers";
import { useService } from "@web/core/utils/hooks";
import { YwtHrChart } from "./ywt_hr_chart";

const MODEL = "ywt.hr.analytics.dashboard";
const BRAND = "#E30D31";
const NAVY = "#1F3A5F";
const GREEN = "#10B981";
const GREY = "#94A3B8";
const PALETTE = [
    "#E30D31", "#1F3A5F", "#F59E0B", "#10B981", "#6366F1",
    "#EC4899", "#14B8A6", "#8B5CF6", "#64748B", "#84CC16",
];

export class YwtHrAnalyticsDashboard extends Component {
    static template = "ywt_hr_analytics_dashboard.Dashboard";
    static components = { YwtHrChart };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = useState({
            loading: true,
            refreshing: false,
            exporting: false,
            error: null,
            options: null,
            data: null,
            tab: "overview",
            openDropdown: null,
            departmentSearch: "",
            alertType: null,
            dirty: false,
            filters: {
                company_ids: [],
                department_ids: [],
                period: "last_12_months",
                date_from: "",
                date_to: "",
                comparison: "previous_period",
            },
        });
        this.charts = markRaw({});
        useExternalListener(window, "click", this.onWindowClick);
        onWillStart(async () => {
            await this.loadOptions();
            await this.loadData();
        });
    }

    // ------------------------------------------------------------------
    // Data loading
    // ------------------------------------------------------------------
    async loadOptions() {
        const options = await this.orm.call(MODEL, "get_filter_options", []);
        this.state.options = options;
        this.state.filters.period = options.defaults.period;
        this.state.filters.comparison = options.defaults.comparison;
    }

    get filterPayload() {
        const filters = this.state.filters;
        return {
            company_ids: [...filters.company_ids],
            department_ids: [...filters.department_ids],
            period: filters.period,
            date_from: filters.period === "custom" ? filters.date_from : false,
            date_to: filters.period === "custom" ? filters.date_to : false,
            comparison: filters.comparison,
        };
    }

    async loadData(forceRefresh = false) {
        if (this.state.data) {
            this.state.refreshing = true;
        } else {
            this.state.loading = true;
        }
        this.state.error = null;
        this.state.dirty = false;
        try {
            const data = await this.orm.call(MODEL, "get_dashboard_data", [this.filterPayload], {
                force_refresh: forceRefresh,
            });
            this.charts = markRaw(this.buildCharts(data));
            this.state.data = data;
            if (["cost", "pay"].includes(this.state.tab) && !data.meta.can_see_cost) {
                this.state.tab = "overview";
            }
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("Unable to load the dashboard.");
        } finally {
            this.state.loading = false;
            this.state.refreshing = false;
        }
    }

    refresh() {
        return this.loadData(true);
    }

    // ------------------------------------------------------------------
    // Filters
    // ------------------------------------------------------------------
    toggleDropdown(name, ev) {
        ev.stopPropagation();
        const closing = this.state.openDropdown === name;
        this.state.openDropdown = closing ? null : name;
        if (closing && this.state.dirty) {
            this.loadData();
        }
    }

    onWindowClick(ev) {
        if (this.state.openDropdown && !ev.target.closest(".o_ywt_hr_dropdown")) {
            this.state.openDropdown = null;
            if (this.state.dirty) {
                this.loadData();
            }
        }
    }

    toggleFilterValue(field, id) {
        const values = this.state.filters[field];
        const index = values.indexOf(id);
        if (index >= 0) {
            values.splice(index, 1);
        } else {
            values.push(id);
        }
        this.state.dirty = true;
    }

    clearFilter(field) {
        this.state.filters[field].splice(0);
        this.state.dirty = true;
    }

    get companyLabel() {
        const { options, filters } = this.state;
        if (!filters.company_ids.length || filters.company_ids.length === options.companies.length) {
            return options.companies.length > 1 ? _t("All Companies") : options.companies[0]?.name || "";
        }
        if (filters.company_ids.length === 1) {
            return options.companies.find((c) => c.id === filters.company_ids[0])?.name || "";
        }
        return _t("%s Companies", filters.company_ids.length);
    }

    get departmentLabel() {
        const { options, filters } = this.state;
        if (!filters.department_ids.length) {
            return options.restricted ? _t("My Scope") : _t("All Departments");
        }
        if (filters.department_ids.length === 1) {
            return options.departments.find((d) => d.id === filters.department_ids[0])?.name || "";
        }
        return _t("%s Departments", filters.department_ids.length);
    }

    get visibleDepartments() {
        const { options, filters, departmentSearch } = this.state;
        const search = departmentSearch.trim().toLowerCase();
        const companyIds = filters.company_ids;
        return options.departments.filter(
            (d) =>
                (!companyIds.length || !d.company_id || companyIds.includes(d.company_id)) &&
                (!search || d.name.toLowerCase().includes(search))
        );
    }

    onPeriodChange(ev) {
        this.state.filters.period = ev.target.value;
        if (this.state.filters.period !== "custom") {
            this.loadData();
        } else if (this.state.data && !this.state.filters.date_from) {
            this.state.filters.date_from = this.state.data.meta.date_from;
            this.state.filters.date_to = this.state.data.meta.date_to;
        }
    }

    onComparisonChange(ev) {
        this.state.filters.comparison = ev.target.value;
        this.loadData();
    }

    applyCustomRange() {
        const { date_from, date_to } = this.state.filters;
        if (date_from && date_to) {
            this.loadData();
        }
    }

    setTab(tab) {
        this.state.tab = tab;
    }

    get tabs() {
        const tabs = [
            { key: "overview", label: _t("Overview"), icon: "fa-tachometer" },
            { key: "workforce", label: _t("Headcount"), icon: "fa-users" },
            { key: "attrition", label: _t("Attrition"), icon: "fa-exchange" },
            {
                key: "risk", label: _t("Retention Risk"), icon: "fa-heartbeat",
                badge: this.state.data?.risk.summary.high || 0,
            },
        ];
        if (this.state.data?.meta.can_see_cost) {
            tabs.push(
                { key: "cost", label: _t("Cost"), icon: "fa-money" },
                { key: "pay", label: _t("Pay Equity"), icon: "fa-balance-scale" }
            );
        }
        tabs.push(
            { key: "leave", label: _t("Time Off"), icon: "fa-plane" },
            { key: "distribution", label: _t("Tenure & Distribution"), icon: "fa-pie-chart" },
            { key: "alerts", label: _t("Alerts"), icon: "fa-bell", badge: this.state.data?.alerts.total || 0 }
        );
        return tabs;
    }

    // ------------------------------------------------------------------
    // Actions
    // ------------------------------------------------------------------
    get canDrill() {
        return this.state.options?.can_drilldown;
    }

    get canDrillLeave() {
        return this.state.options?.can_drilldown_leave;
    }

    async drill(kind, extra = {}) {
        const isLeave = kind === "leaves" || kind === "pending_leaves";
        if (isLeave ? !this.canDrillLeave : !this.canDrill) {
            return;
        }
        const action = await this.orm.call(MODEL, "get_drilldown_action", [this.filterPayload, kind, extra]);
        await this.actionService.doAction(action);
    }

    drillDepartment(kind, department) {
        return this.drill(kind, { department_id: department.id || false });
    }

    openEmployee(employeeId) {
        return this.drill("employee", { employee_id: employeeId });
    }

    setAlertType(type) {
        this.state.alertType = this.state.alertType === type ? null : type;
    }

    get visibleAlerts() {
        const { items } = this.state.data.alerts;
        return this.state.alertType ? items.filter((a) => a.type === this.state.alertType) : items;
    }

    bandClass(band) {
        return { high: "bg-danger", medium: "bg-warning text-dark", low: "bg-success" }[band] || "bg-light text-dark";
    }

    gapClass(item) {
        return item && item.alert ? "text-danger fw-bold" : "";
    }

    fmtGap(value) {
        return value === null || value === undefined ? "-" : this.fmtPct(value);
    }

    async exportXlsx() {
        this.state.exporting = true;
        try {
            await download({
                url: "/ywt/hr_analytics/export_xlsx",
                data: { filters: JSON.stringify(this.filterPayload) },
            });
        } finally {
            this.state.exporting = false;
        }
    }

    openSettings() {
        this.actionService.doAction("ywt_hr_analytics_dashboard.action_ywt_hr_analytics_settings");
    }

    openHistory() {
        this.actionService.doAction("ywt_hr_analytics_dashboard.action_ywt_hr_analytics_snapshot");
    }

    // ------------------------------------------------------------------
    // Formatting
    // ------------------------------------------------------------------
    fmtInt(value) {
        return formatFloat(Number(value || 0), { digits: [false, 0] });
    }

    fmtNum(value, digits = 1) {
        return formatFloat(Number(value || 0), { digits: [false, digits] });
    }

    fmtPct(value) {
        return `${this.fmtNum(value, 1)}%`;
    }

    fmtMoney(value, digits = 0) {
        const currency = this.state.data?.meta.currency || { symbol: "", position: "before" };
        const amount = formatFloat(Number(value || 0), { digits: [false, digits] });
        return currency.position === "after" ? `${amount} ${currency.symbol}` : `${currency.symbol} ${amount}`;
    }

    fmtValue(value, format) {
        switch (format) {
            case "pct":
                return this.fmtPct(value);
            case "money":
                return this.fmtMoney(value);
            case "years":
                return _t("%s yrs", this.fmtNum(value, 1));
            case "days":
                return this.fmtNum(value, 1);
            default:
                return this.fmtInt(value);
        }
    }

    fmtDelta(card) {
        const kpi = card.kpi;
        if (!kpi || kpi.delta === null || kpi.delta === undefined) {
            return "";
        }
        const sign = kpi.delta > 0 ? "+" : "";
        let text;
        if (card.format === "pct") {
            text = `${sign}${this.fmtNum(kpi.delta, 1)} ${_t("pts")}`;
        } else if (card.format === "money") {
            text = `${sign}${this.fmtMoney(kpi.delta)}`;
        } else if (card.format === "years" || card.format === "days") {
            text = `${sign}${this.fmtNum(kpi.delta, 1)}`;
        } else {
            text = `${sign}${this.fmtInt(kpi.delta)}`;
        }
        if (kpi.delta_pct !== null && card.format !== "pct") {
            text += ` (${sign}${this.fmtNum(kpi.delta_pct, 1)}%)`;
        }
        return text;
    }

    deltaClass(kpi) {
        if (!kpi || kpi.delta === null) {
            return "";
        }
        return `o_ywt_hr_delta_${kpi.sentiment}`;
    }

    deltaIcon(kpi) {
        if (!kpi || kpi.trend === "flat") {
            return "fa-minus";
        }
        return kpi.trend === "up" ? "fa-arrow-up" : "fa-arrow-down";
    }

    get kpiCards() {
        const { kpis, meta, leave } = this.state.data;
        const cards = [
            {
                key: "headcount", label: _t("Headcount"), icon: "fa-users", format: "int",
                kpi: kpis.headcount, drill: "headcount",
                sub: _t("as of %s", meta.date_to_label),
            },
            {
                key: "joiners", label: _t("Joiners"), icon: "fa-user-plus", format: "int",
                kpi: kpis.joiners, drill: "joiners", sub: _t("new hires in the period"),
            },
            {
                key: "leavers", label: _t("Leavers"), icon: "fa-user-times", format: "int",
                kpi: kpis.leavers, drill: "leavers", sub: _t("departures in the period"),
            },
            {
                key: "attrition_rate", label: _t("Attrition Rate"), icon: "fa-exchange", format: "pct",
                kpi: kpis.attrition_rate,
                sub: _t("Annualized: %s", this.fmtPct(kpis.annualized_attrition.value)),
            },
            {
                key: "retention_rate", label: _t("Retention Rate"), icon: "fa-shield", format: "pct",
                kpi: kpis.retention_rate, sub: _t("of opening headcount retained"),
            },
            {
                key: "avg_tenure", label: _t("Average Tenure"), icon: "fa-hourglass-half", format: "years",
                kpi: kpis.avg_tenure, sub: _t("current employees"),
            },
            {
                key: "absence_rate", label: _t("Absence Rate"), icon: "fa-plane", format: "pct",
                kpi: kpis.absence_rate, drill: "leaves", drillLeave: true,
                sub: _t("%s days of time off taken", this.fmtNum(leave.days, 1)),
            },
        ];
        if (kpis.monthly_cost) {
            cards.push({
                key: "monthly_cost", label: _t("Monthly Cost"), icon: "fa-money", format: "money",
                kpi: kpis.monthly_cost,
                sub: _t("Avg %s / employee", this.fmtMoney(kpis.avg_cost.value)),
            });
        } else {
            cards.push({
                key: "early_attrition", label: _t("First-Year Leavers"), icon: "fa-hourglass-start",
                format: "pct", kpi: kpis.early_attrition, sub: _t("share of leavers with < 1 year tenure"),
            });
        }
        return cards;
    }

    isCardClickable(card) {
        return card.drill && (card.drillLeave ? this.canDrillLeave : this.canDrill);
    }

    onCardClick(card) {
        if (this.isCardClickable(card)) {
            this.drill(card.drill);
        }
    }

    attritionTypeLabel(type) {
        return { voluntary: _t("Voluntary"), involuntary: _t("Involuntary") }[type] || _t("Other");
    }

    // ------------------------------------------------------------------
    // Charts
    // ------------------------------------------------------------------
    baseOptions(extra = {}) {
        const { plugins = {}, ...rest } = extra;
        return {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            ...rest,
            plugins: {
                legend: { position: "bottom", labels: { boxWidth: 12, usePointStyle: true } },
                ...plugins,
            },
        };
    }

    doughnut(labels, values, colors = PALETTE, onClick = null) {
        return () => ({
            type: "doughnut",
            data: {
                labels,
                datasets: [{ data: values, backgroundColor: labels.map((_, i) => colors[i % colors.length]) }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "62%",
                onClick,
                plugins: { legend: { position: "right", labels: { boxWidth: 12, usePointStyle: true } } },
            },
        });
    }

    horizontalBar(labels, values, label, color, onClick = null, formatter = null, keepStart = false) {
        return () => ({
            type: "bar",
            data: { labels, datasets: [{ label, data: values, backgroundColor: color, borderRadius: 4 }] },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: "y",
                onClick,
                plugins: {
                    legend: { display: false },
                    tooltip: formatter ? { callbacks: { label: (ctx) => formatter(ctx.parsed.x) } } : {},
                },
                scales: {
                    x: { beginAtZero: true },
                    y: {
                        ticks: {
                            autoSkip: false,
                            callback(value) {
                                const text = String(this.getLabelForValue(value));
                                if (text.length <= 32) {
                                    return text;
                                }
                                return keepStart ? `${text.slice(0, 31)}…` : `…${text.slice(-31)}`;
                            },
                        },
                    },
                },
            },
        });
    }

    verticalBar(labels, values, label, color) {
        return () => ({
            type: "bar",
            data: { labels, datasets: [{ label, data: values, backgroundColor: color, borderRadius: 4 }] },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
            },
        });
    }

    onBarClick(items, handler) {
        return (event, elements) => {
            if (elements?.length && items[elements[0].index]) {
                handler(items[elements[0].index]);
            }
        };
    }

    buildCharts(data) {
        const charts = {};
        const labels = data.trend.map((r) => r.label);
        const compare = data.trend_compare || [];
        const hasCompare = compare.length > 0;
        const topDepartments = data.departments.slice(0, 10);
        const drillDept = (kind) =>
            this.canDrill ? this.onBarClick(topDepartments, (d) => this.drillDepartment(kind, d)) : null;

        // Workforce movement (overview)
        const movementDatasets = [
            {
                type: "line", label: _t("Headcount"), data: data.trend.map((r) => r.closing),
                borderColor: NAVY, backgroundColor: NAVY, yAxisID: "y1", tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 3, order: 0,
            },
        ];
        if (hasCompare) {
            movementDatasets.push({
                type: "line", label: _t("Headcount (comparison)"),
                data: labels.map((_, i) => (compare[i] ? compare[i].closing : null)),
                borderColor: GREY, backgroundColor: GREY, borderDash: [6, 4], yAxisID: "y1",
                tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 0, order: 1,
            });
        }
        movementDatasets.push(
            {
                type: "bar", label: _t("Joiners"), data: data.trend.map((r) => r.joiners),
                backgroundColor: GREEN, borderRadius: 4, yAxisID: "y", order: 2,
            },
            {
                type: "bar", label: _t("Leavers"), data: data.trend.map((r) => r.leavers),
                backgroundColor: BRAND, borderRadius: 4, yAxisID: "y", order: 3,
            }
        );
        charts.movement = () => ({
            type: "bar",
            data: { labels, datasets: movementDatasets },
            options: this.baseOptions({
                scales: {
                    y: { beginAtZero: true, position: "left", ticks: { precision: 0 },
                         title: { display: true, text: _t("Joiners / Leavers") } },
                    y1: { position: "right", grid: { drawOnChartArea: false }, ticks: { precision: 0 },
                          title: { display: true, text: _t("Headcount") } },
                },
            }),
        });

        charts.departmentHeadcount = this.horizontalBar(
            topDepartments.map((d) => d.name), topDepartments.map((d) => d.headcount),
            _t("Headcount"), NAVY, drillDept("headcount"));

        // Attrition
        const attritionDatasets = [
            {
                type: "line", label: _t("Attrition Rate %"), data: data.trend.map((r) => r.attrition_rate),
                borderColor: BRAND, backgroundColor: BRAND, yAxisID: "y1", tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 3, order: 0,
            },
        ];
        if (hasCompare) {
            attritionDatasets.push({
                type: "line", label: _t("Attrition Rate % (comparison)"),
                data: labels.map((_, i) => (compare[i] ? compare[i].attrition_rate : null)),
                borderColor: GREY, backgroundColor: GREY, borderDash: [6, 4], yAxisID: "y1",
                tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 0, order: 1,
            });
        }
        attritionDatasets.push(
            {
                type: "bar", label: _t("Joiners"), data: data.trend.map((r) => r.joiners),
                backgroundColor: GREEN, borderRadius: 4, yAxisID: "y", order: 2,
            },
            {
                type: "bar", label: _t("Leavers"), data: data.trend.map((r) => r.leavers),
                backgroundColor: NAVY, borderRadius: 4, yAxisID: "y", order: 3,
            }
        );
        charts.attritionTrend = () => ({
            type: "bar",
            data: { labels, datasets: attritionDatasets },
            options: this.baseOptions({
                scales: {
                    y: { beginAtZero: true, position: "left", ticks: { precision: 0 },
                         title: { display: true, text: _t("Employees") } },
                    y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false },
                          title: { display: true, text: _t("Attrition %") } },
                },
            }),
        });
        const reasons = data.attrition.reasons;
        charts.reasons = this.doughnut(reasons.map((r) => r.name), reasons.map((r) => r.count));
        const split = data.attrition.split.filter((s) => s.count);
        charts.split = this.doughnut(split.map((s) => s.label), split.map((s) => s.count), [BRAND, NAVY, GREY]);
        const attritionDepartments = data.attrition.departments.slice(0, 10);
        charts.departmentAttrition = this.horizontalBar(
            attritionDepartments.map((d) => d.name), attritionDepartments.map((d) => d.attrition_rate),
            _t("Attrition %"), BRAND,
            this.canDrill ? this.onBarClick(attritionDepartments, (d) => this.drillDepartment("leavers", d)) : null,
            (value) => this.fmtPct(value));

        // Cost
        if (data.cost) {
            const costDepartments = data.cost.departments.slice(0, 10);
            charts.costDepartment = this.horizontalBar(
                costDepartments.map((d) => d.name), costDepartments.map((d) => d.cost),
                _t("Monthly Cost"), NAVY,
                this.canDrill ? this.onBarClick(costDepartments, (d) => this.drillDepartment("headcount", d)) : null,
                (value) => this.fmtMoney(value));
            const costLabels = data.cost.trend.map((r) => r.label);
            const costCompare = data.cost_compare || [];
            const costDatasets = [
                {
                    label: _t("Monthly Cost"), data: data.cost.trend.map((r) => r.cost), borderColor: BRAND,
                    backgroundColor: "rgba(227, 13, 49, 0.12)", fill: true, tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 3,
                },
            ];
            if (costCompare.length) {
                costDatasets.push({
                    label: _t("Monthly Cost (comparison)"),
                    data: costLabels.map((_, i) => (costCompare[i] ? costCompare[i].cost : null)),
                    borderColor: GREY, borderDash: [6, 4], tension: 0.3, cubicInterpolationMode: "monotone", pointRadius: 0,
                });
            }
            charts.costTrend = () => ({
                type: "line",
                data: { labels: costLabels, datasets: costDatasets },
                options: this.baseOptions({
                    plugins: {
                        tooltip: { callbacks: { label: (ctx) => `${ctx.dataset.label}: ${this.fmtMoney(ctx.parsed.y)}` } },
                    },
                    scales: { y: { beginAtZero: true } },
                }),
            });
        }

        // Time off
        const leave = data.leave;
        charts.leaveType = this.doughnut(
            leave.by_type.map((t) => t.name), leave.by_type.map((t) => t.days), PALETTE,
            this.canDrillLeave
                ? this.onBarClick(leave.by_type, (t) => this.drill("leaves", { leave_type_id: t.id }))
                : null);
        charts.leaveTrend = () => ({
            type: "bar",
            data: {
                labels: leave.trend.labels,
                datasets: leave.trend.series.map((serie, i) => ({
                    label: serie.name, data: serie.values, backgroundColor: PALETTE[i % PALETTE.length],
                    borderRadius: 2,
                })),
            },
            options: this.baseOptions({
                scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true,
                                                   title: { display: true, text: _t("Days") } } },
            }),
        });
        const leaveDepartments = leave.by_department.slice(0, 10);
        charts.leaveDepartment = this.horizontalBar(
            leaveDepartments.map((d) => d.name), leaveDepartments.map((d) => d.days_per_employee),
            _t("Days per Employee"), "#F59E0B",
            this.canDrillLeave
                ? this.onBarClick(leaveDepartments, (d) => this.drill("leaves", { department_id: d.id || false }))
                : null);

        // Distribution
        const dist = data.distribution;
        charts.tenure = this.verticalBar(dist.tenure.map((b) => b.label), dist.tenure.map((b) => b.count),
            _t("Employees"), NAVY);
        charts.age = this.verticalBar(dist.age.map((b) => b.label), dist.age.map((b) => b.count),
            _t("Employees"), BRAND);
        charts.gender = this.doughnut(dist.gender.map((g) => g.label), dist.gender.map((g) => g.count));
        charts.employeeType = this.doughnut(
            dist.employee_type.map((g) => g.label), dist.employee_type.map((g) => g.count),
            [NAVY, BRAND, "#F59E0B", GREEN, "#6366F1", GREY]);
        charts.tenureDepartment = this.horizontalBar(
            dist.tenure_by_department.map((d) => d.name), dist.tenure_by_department.map((d) => d.avg_tenure),
            _t("Average Tenure (yrs)"), "#6366F1", null, (value) => _t("%s yrs", this.fmtNum(value, 1)));
        charts.jobs = this.horizontalBar(
            dist.jobs.map((j) => j.name), dist.jobs.map((j) => j.count), _t("Headcount"), GREEN,
            this.canDrill ? this.onBarClick(dist.jobs, (j) => this.drill("headcount", { job_id: j.id || false })) : null);
        // Retention risk
        const risk = data.risk;
        charts.riskBands = this.doughnut(
            [_t("High"), _t("Medium"), _t("Low")],
            [risk.summary.high, risk.summary.medium, risk.summary.low],
            [BRAND, "#F59E0B", GREEN],
            this.canDrill ? (event, elements) => {
                if (elements?.length && elements[0].index === 0) {
                    this.drill("risk_high");
                }
            } : null);
        charts.riskSignals = this.horizontalBar(
            risk.signals.map((s) => s.label), risk.signals.map((s) => s.count), _t("Employees"), NAVY,
            null, null, true);

        // Pay equity
        if (data.pay_gap) {
            const quartiles = data.pay_gap.quartiles;
            charts.payQuartiles = () => ({
                type: "bar",
                data: {
                    labels: quartiles.map((q) => q.label),
                    datasets: [
                        { label: _t("Women %"), data: quartiles.map((q) => q.female_share), backgroundColor: BRAND },
                        { label: _t("Men %"), data: quartiles.map((q) => q.male_share), backgroundColor: NAVY },
                    ],
                },
                options: this.baseOptions({
                    indexAxis: "y",
                    scales: { x: { stacked: true, max: 100, beginAtZero: true }, y: { stacked: true } },
                }),
            });
        }
        return charts;
    }
}

registry.category("actions").add("ywt_hr_analytics_dashboard", YwtHrAnalyticsDashboard);
