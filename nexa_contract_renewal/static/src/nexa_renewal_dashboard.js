/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { deserializeDate } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const URGENT_DAYS = 14;

export class NexaRenewalDashboard extends Component {
    static template = "nexa_contract_renewal.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loaded: false,
            visible: true,
            weeks: 0,
            stages: [],
            rows: [],
            departments: [],
            picOptions: [],
            wizardField: "contract_id",
            search: "",
            department: 0,
            filter: "all",
            stageMenu: null,
            picMenu: null,
        });
        onWillStart(() => this.load());
    }

    async load() {
        const res = await this.orm.call("nex.contract.renewal", "get_dashboard_data", []);
        Object.assign(this.state, {
            loaded: true,
            visible: res.visible,
            weeks: res.weeks || 0,
            stages: res.stages || [],
            rows: res.rows || [],
            departments: res.departments || [],
            picOptions: res.pic_options || [],
            wizardField: res.wizard_field || "contract_id",
            stageMenu: null,
            picMenu: null,
        });
    }

    // ── Filters ────────────────────────────────────────────────────────
    get counts() {
        const rows = this.state.rows;
        return {
            all: rows.length,
            urgent: rows.filter((r) => this.isUrgent(r)).length,
            new: rows.filter((r) => r.stage === "new").length,
            progress: rows.filter((r) => this.inProgress(r)).length,
        };
    }

    get visibleRows() {
        const q = this.state.search.trim().toLowerCase();
        return this.state.rows.filter((r) => {
            if (this.state.department && r.department_id !== this.state.department) {
                return false;
            }
            if (this.state.filter === "urgent" && !this.isUrgent(r)) {
                return false;
            }
            if (this.state.filter === "new" && r.stage !== "new") {
                return false;
            }
            if (this.state.filter === "progress" && !this.inProgress(r)) {
                return false;
            }
            if (!q) {
                return true;
            }
            return [r.name, r.department, r.job_title, r.contract_name, r.pic_name]
                .some((v) => (v || "").toLowerCase().includes(q));
        });
    }

    isUrgent(row) {
        return row.days_left <= URGENT_DAYS;
    }

    inProgress(row) {
        return ["appraisal", "meeting"].includes(row.stage);
    }

    setFilter(filter) {
        this.state.filter = this.state.filter === filter && filter !== "all" ? "all" : filter;
    }

    tileClass(filter) {
        return "o_nex_rn_tile" + (this.state.filter === filter ? " o_nex_rn_tile_on" : "");
    }

    onSearch(ev) {
        this.state.search = ev.target.value;
    }

    onDepartment(ev) {
        this.state.department = parseInt(ev.target.value) || 0;
    }

    // ── Display ────────────────────────────────────────────────────────
    get subtitle() {
        return _t("Running contracts that end in the next %s weeks", this.state.weeks);
    }

    dateLabel(iso) {
        return deserializeDate(iso).toFormat("d MMM yyyy");
    }

    daysLabel(row) {
        if (row.days_left <= 0) {
            return _t("Ends today");
        }
        return row.days_left === 1 ? _t("1 day left") : _t("%s days left", row.days_left);
    }

    daysClass(row) {
        return "o_nex_rn_days " + (this.isUrgent(row) ? "o_nex_rn_days_danger" : "o_nex_rn_days_warn");
    }

    subline(row) {
        return [row.department, row.job_title, row.company].filter(Boolean).join(" · ") || "-";
    }

    avatar(employeeId) {
        return `/web/image/hr.employee/${employeeId}/avatar_128`;
    }

    onAvatarError(ev) {
        ev.target.src = "/base/static/img/avatar_grey.png";
    }

    stageLabel(stage) {
        const found = this.state.stages.find((s) => s[0] === stage);
        return found ? found[1] : "";
    }

    stageButtonClass(row) {
        let cls = "o_nex_rn_pill_btn";
        if (row.stage === "not_renewed") {
            cls += " o_nex_rn_is_danger";
        } else if (row.stage !== "new") {
            cls += " o_nex_rn_is_set";
        }
        if (this.state.stageMenu === row.contract_id) {
            cls += " o_nex_rn_is_open";
        }
        return cls;
    }

    picButtonClass(row) {
        let cls = "o_nex_rn_pill_btn o_nex_rn_pic_btn";
        if (row.pic_id) {
            cls += " o_nex_rn_is_filled";
        }
        if (this.state.picMenu === row.contract_id) {
            cls += " o_nex_rn_is_open";
        }
        return cls;
    }

    cardClass(row) {
        const raised = this.state.stageMenu === row.contract_id || this.state.picMenu === row.contract_id;
        return "o_nex_rn_card" + (raised ? " o_nex_rn_card_raised" : "");
    }

    menuItems(row) {
        return row.steps.map((step, index) => ({
            ...step,
            num: index + 1,
            status: step.status === "done" ? "done" : row.allowed_stages.includes(step.key) ? "next" : "locked",
        }));
    }

    // ── Menus ──────────────────────────────────────────────────────────
    toggleStageMenu(row) {
        this.state.picMenu = null;
        this.state.stageMenu = this.state.stageMenu === row.contract_id ? null : row.contract_id;
    }

    togglePicMenu(row) {
        this.state.stageMenu = null;
        this.state.picMenu = this.state.picMenu === row.contract_id ? null : row.contract_id;
    }

    closeMenus() {
        this.state.stageMenu = null;
        this.state.picMenu = null;
    }

    async pickPic(row, employeeId) {
        this.closeMenus();
        if ((row.pic_id || 0) === (employeeId || 0)) {
            return;
        }
        const res = await this.orm.call("nex.contract.renewal", "set_dashboard_pic", [
            row.contract_id,
            employeeId || 0,
        ]);
        row.pic_id = res.id;
        row.pic_name = res.name;
    }

    pickStage(row, stage) {
        if (!row.allowed_stages.includes(stage)) {
            return;
        }
        this.closeMenus();
        this.action.doAction(
            {
                type: "ir.actions.act_window",
                name: _t("Renewal Step"),
                res_model: "nex.contract.renewal.wizard",
                views: [[false, "form"]],
                target: "new",
                context: {
                    [`default_${this.state.wizardField}`]: row.contract_id,
                    default_stage: stage,
                },
            },
            { onClose: () => this.load() }
        );
    }

    // ── Navigation ─────────────────────────────────────────────────────
    openContract(row) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: row.open_model,
            res_id: row.open_id,
            views: [[false, "form"]],
            target: "current",
            context: row.open_context || {},
        });
    }

    openHistory() {
        this.action.doAction("nexa_contract_renewal.nexa_action_contract_renewal");
    }

    exportXlsx() {
        let url = "/nexa_contract_renewal/export_xlsx";
        if (this.state.department) {
            url += `?department_id=${this.state.department}`;
        }
        window.location.href = url;
    }
}

registry.category("actions").add("nexa_contract_renewal.dashboard", NexaRenewalDashboard);
