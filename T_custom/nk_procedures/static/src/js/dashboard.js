/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";


class GuideDashboard extends Component {
    static template = "nk_procedures.Dashboard";
    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.state = useState({ query: "", tasks: [], categories: [], error: false });
        onWillStart(async () => {
            try {
                this.state.categories = await this.orm.searchRead("nk.guide.category", [], ["name", "icon"], {order: "sequence, id"});
                this.state.tasks = await this.orm.searchRead("nk.guide.task", [], ["name", "category_id"], { limit: 500 });
            } catch {
                this.state.error = true;
            }
        });
    }
    get categories() {
        const q = this.state.query.trim().toLowerCase();
        return this.state.categories.filter(c => !q || c.name.toLowerCase().includes(q));
    }
    get matchingTasks() {
        const q = this.state.query.trim().toLowerCase();
        return q ? this.state.tasks.filter(t => t.name.toLowerCase().includes(q)) : [];
    }
    openCategory(key) {
        return this.action.doAction({
            type: "ir.actions.act_window", name: this.state.categories.find(c => c.id === key).name,
            res_model: "nk.guide.task", views: [[false, "list"], [false, "form"]],
            domain: [["category_id", "=", key]], context: { default_category_id: key }, target: "current",
        });
    }
    openTask(id) {
        return this.action.doAction({
            type: "ir.actions.act_window", name: "المهمة", res_model: "nk.guide.task",
            res_id: id, views: [[false, "form"]], target: "current",
        });
    }
    openAll() { return this.action.doAction("nk_procedures.action_guide_tasks"); }
}
registry.category("actions").add("nk_procedures.dashboard", GuideDashboard);
