/** @odoo-module **/
import { Component, useState, onWillStart, markup } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { localization } from "@web/core/l10n/localization";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class GuideImageDialog extends Component {
    static template = "nk_procedures.ImageDialog";
    static components = { Dialog };
    static props = { file: Object, close: Function };
    setup() { this.state = useState({ zoom: false }); }
}
class GuideDashboard extends Component {
    static template = "nk_procedures.Dashboard";
    setup() {
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({ query: "", tasks: [], categories: [], error: false, category: null, all: false, detail: null, steps: [], busy: false });
        onWillStart(async () => {
            try {
                this.state.categories = await this.orm.searchRead("nk.guide.category", [], ["name", "icon"], {order: "sequence, id"});
                this.state.tasks = await this.orm.searchRead("nk.guide.task", [], ["name", "category_id", "responsible", "has_action"], {order: "sequence, name, id"});
            } catch { this.state.error = true; }
        });
    }
    get direction() { return localization.direction === "rtl" ? "rtl" : "ltr"; }
    get categories() {
        const q = this.state.query.trim().toLowerCase();
        return this.state.categories.filter(c => !q || c.name.toLowerCase().includes(q));
    }
    get matchingTasks() {
        const q = this.state.query.trim().toLowerCase();
        return this.state.tasks.filter(t => (!this.state.category || (t.category_id && t.category_id[0] === this.state.category.id)) && (!q || [t.name, t.responsible, t.category_id && t.category_id[1]].some(v => String(v || "").toLowerCase().includes(q))));
    }
    count(id) { return this.state.tasks.filter(t => t.category_id && t.category_id[0] === id).length; }
    home() { Object.assign(this.state, {category: null, all: false, detail: null, query: ""}); }
    back() { this.state.detail = null; }
    openCategory(id) { Object.assign(this.state, {category: this.state.categories.find(c => c.id === id), all: false, detail: null, query: ""}); }
    openAll() { Object.assign(this.state, {category: null, all: true, detail: null, query: ""}); }
    html(value) { return markup(value || ""); }
    async openTask(id) {
        if (this.state.busy) return;
        this.state.busy = true;
        try {
            const [task] = await this.orm.read("nk.guide.task", [id], ["name","category_id","responsible","description","requirements","controls","has_action"]);
            if (!task) throw new Error("Task unavailable");
            this.state.steps = await this.orm.searchRead("nk.guide.step", [["task_id","=",id]], ["name","description","attachment_ids"], {order:"sequence, id"});
            const ids = [...new Set(this.state.steps.flatMap(s => s.attachment_ids || []))];
            let attachments = [];
            if (ids.length) {
                try { attachments = await this.orm.searchRead("ir.attachment", [["id", "in", ids]], ["name", "mimetype"]); }
                catch { this.notification.add("تعذر تحميل بعض المرفقات", {type:"warning"}); }
            }
            for (const step of this.state.steps) {
                step.files = attachments.filter(a => step.attachment_ids.includes(a.id));
            }
            this.state.detail = task;
        } catch { this.notification.add("تعذر فتح المهمة", {type:"danger"}); }
        finally { this.state.busy = false; }
    }
    showImage(file) { this.dialog.add(GuideImageDialog, { file }); }
    async execute() {
        if (this.state.busy || !this.state.detail) return;
        this.state.busy = true;
        try {
            const action = await this.orm.call("nk.guide.task", "action_execute", [[this.state.detail.id]]);
            await this.action.doAction(action);
        } finally { this.state.busy = false; }
    }
}
registry.category("actions").add("nk_procedures.dashboard", GuideDashboard);
