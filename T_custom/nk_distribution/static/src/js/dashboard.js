/** @odoo-module **/
import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { localization } from "@web/core/l10n/localization";

class DistributionDashboard extends Component {
    static template = "nk_distribution.Dashboard";
    get direction() { return localization.direction === "rtl" ? "rtl" : "ltr"; }
    get tiles() {
        return [
            {id: "profit", title: "الربحية", description: "تقارير مراكز الربحية والتكاليف المباشرة", icon: "fa-pie-chart"},
            {id: "operations", title: "عمليات التوزيع", description: "إدارة عمليات التوزيع", icon: "fa-calculator"},
            {id: "reports", title: "التقارير", description: "التقارير والمقارنات", icon: "fa-bar-chart"},
            {id: "bases", title: "أسس التوزيع", description: "إدارة أسس التحميل", icon: "fa-percent"},
            {id: "rules", title: "قواعد التوزيع", description: "إدارة قواعد التوزيع", icon: "fa-sliders"},
            {id: "settings", title: "الإعدادات", description: "المراكز وصلاحيات المستخدمين", icon: "fa-cog"},
        ];
    }
}
registry.category("actions").add("nk_distribution.dashboard", DistributionDashboard);
