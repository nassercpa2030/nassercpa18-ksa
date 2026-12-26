/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { localization } from "@web/core/l10n/localization";

import { useService } from "@web/core/utils/hooks";

class DistributionDashboard extends Component {
    static template = "nk_distribution.Dashboard";
    setup() {
        this.orm = useService("orm");
        this.state = useState({page:"home",centers:[],loading:false,error:false,selected:0,rows:[],config:[],plans:[],from:"",to:"",resultError:false,resultReady:false});
        this.request = 0;
    }
    async openProfit() {
        this.state.page="profit"; this.state.loading=true; this.state.error=false;
        this.state.selected=0; this.state.rows=[]; this.state.resultReady=false;
        try { this.state.centers=await this.orm.call("account.analytic.plan","nk_profit_centers",[]); }
        catch { this.state.error=true; }
        finally { this.state.loading=false; }
    }
    async openSettings() {
        this.state.page="settings"; this.state.error=false; this.state.loading=true;
        try {
            this.state.config=await this.orm.call("account.analytic.plan","nk_profit_config",[]);
            this.state.plans=await this.orm.searchRead("account.analytic.plan",[],["name"]);
        } catch { this.state.error=true; }
        finally { this.state.loading=false; }
    }
    addCenter() { this.state.config.push({id:0,code:"",manager_name:"",active:true}); }
    async saveConfig() {
        this.state.error=false;
        try { this.state.config=await this.orm.call("account.analytic.plan","nk_profit_config",[this.state.config.map(x=>({...x,id:Number(x.id)}))]); }
        catch { this.state.error=true; }
    }
    selectCenter(id) { this.state.selected=id; this.state.rows=[]; this.state.resultReady=false; if(this.state.from && this.state.to) this.loadResults(); }
    async loadResults() {
        const request=++this.request;
        this.state.resultError=false; this.state.resultReady=false; this.state.rows=[];
        try {
            const rows=await this.orm.call("account.analytic.plan","nk_profit_results",[this.state.selected,this.state.from,this.state.to]);
            if(request===this.request){this.state.rows=rows;this.state.resultReady=true;}
        } catch { if(request===this.request)this.state.resultError=true; }
    }
    get revenue(){return this.state.rows.filter(x=>x.code==="61011001").reduce((s,x)=>s+x.amount,0);}
    get direct(){return this.state.rows.filter(x=>x.code==="41031001").reduce((s,x)=>s+x.amount,0);}
    get expenses(){return this.state.rows.filter(x=>x.code.startsWith("410") && x.code!=="41031001").reduce((s,x)=>s+x.amount,0);}
    fmt(v){return Number(v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
    home() { this.state.page = "home"; }
    get direction() { return localization.direction === "rtl" ? "rtl" : "ltr"; }
    get tiles() {
        return [
            {id: "profit", title: "الربحية", description: "تقارير مراكز الربحية والتكاليف المباشرة", icon: "fa-pie-chart"},
            {id: "operations", title: "عمليات التوزيع", description: "إدارة عمليات التوزيع", icon: "fa-calculator"},
            {id: "reports", title: "التقارير", description: "التقارير والمقارنات", icon: "fa-bar-chart"},
            {id: "bases", title: "أسس التوزيع", description: "إدارة أسس التحميل", icon: "fa-percent"},
            {id: "rules", title: "قواعد التوزيع", description: "إدارة قواعد التوزيع", icon: "fa-sliders"},
            {id: "settings", title: "الإعدادات", description: "إعدادات التقارير", icon: "fa-cog"},
        ];
    }
}
registry.category("actions").add("nk_distribution.dashboard", DistributionDashboard);
