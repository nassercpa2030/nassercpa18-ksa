/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const CATEGORIES = [
  {
    "key": "sales",
    "name": "العملاء والمبيعات",
    "icon": "fa-users"
  },
  {
    "key": "expenses",
    "name": "المصروفات والعهد",
    "icon": "fa-money"
  },
  {
    "key": "hr",
    "name": "الموظفون والرواتب",
    "icon": "fa-id-card"
  },
  {
    "key": "bank",
    "name": "البنوك والتحصيلات",
    "icon": "fa-bank"
  },
  {
    "key": "assets",
    "name": "الأصول الثابتة",
    "icon": "fa-building"
  },
  {
    "key": "quality",
    "name": "الجودة والأرشيف",
    "icon": "fa-shield"
  },
  {
    "key": "accounting",
    "name": "القيود والتسويات",
    "icon": "fa-book"
  },
  {
    "key": "analytics",
    "name": "مراكز الربحية والتكلفة",
    "icon": "fa-pie-chart"
  },
  {
    "key": "development",
    "name": "التطوير والتحسين",
    "icon": "fa-cogs"
  }
];

class GuideDashboard extends Component {
    static template = "nk_procedures.Dashboard";
    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.state = useState({ query: "", tasks: [], error: false });
        onWillStart(async () => {
            try {
                this.state.tasks = await this.orm.searchRead("nk.guide.task", [], ["name", "category"], { limit: 500 });
            } catch {
                this.state.error = true;
            }
        });
    }
    get categories() {
        const q = this.state.query.trim().toLowerCase();
        return CATEGORIES.filter(c => !q || c.name.toLowerCase().includes(q));
    }
    get matchingTasks() {
        const q = this.state.query.trim().toLowerCase();
        return q ? this.state.tasks.filter(t => t.name.toLowerCase().includes(q)) : [];
    }
    openCategory(key) {
        return this.action.doAction({
            type: "ir.actions.act_window", name: CATEGORIES.find(c => c.key === key).name,
            res_model: "nk.guide.task", views: [[false, "list"], [false, "form"]],
            domain: [["category", "=", key]], context: { default_category: key }, target: "current",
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
