/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { localization } from "@web/core/l10n/localization";

import { useService } from "@web/core/utils/hooks";

class DistributionDashboard extends Component {
    static template = "nk_distribution.Dashboard";
    setup() {
        this.orm = useService("orm");
        this.state = useState({page:"home",centers:[],loading:false,error:false,selected:0,rows:[],config:[],plans:[],from:"",to:"",resultError:false,resultReady:false,account:null,insights:null,insightLoading:false,insightError:false,showInsights:true});
        this.request = 0;
        this.insightRequest = 0;
    }
    async openProfit() {
        this.state.page="profit"; this.state.loading=true; this.state.error=false;
        this.state.selected=0; this.state.account=null; this.state.insights=null; this.state.rows=[]; this.state.resultReady=false;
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
    selectCenter(id) {
        if (this.state.selected === id) return;
        this.state.selected=id; this.state.account=null; this.state.rows=[];
        this.state.insights=null; this.state.resultReady=false;
        this.request++; this.insightRequest++;
        if(this.state.from && this.state.to) this.loadResults();
    }
    selectAccount(row) { this.state.account=row; this.loadInsights(); }
    clearAccount() { this.state.account=null; this.loadInsights(); }
    async loadResults() {
        const request=++this.request;
        this.insightRequest++;
        this.state.resultError=false; this.state.resultReady=false;
        this.state.rows=[]; this.state.account=null; this.state.insights=null;
        if(!this.state.from || !this.state.to || this.state.from>this.state.to){
            this.state.resultError=true; return;
        }
        const selected=this.state.selected, from=this.state.from, to=this.state.to;
        try {
            const rows=await this.orm.call("account.analytic.plan","nk_profit_results",[selected,from,to]);
            if(request===this.request){this.state.rows=rows;this.state.resultReady=true;this.loadInsights();}
        } catch { if(request===this.request)this.state.resultError=true; }
    }
    async loadInsights() {
        const request=++this.insightRequest;
        this.state.insights=null; this.state.insightError=false;
        if(!this.state.resultReady || !this.state.from || !this.state.to)return;
        this.state.insightLoading=true;
        const selected=this.state.selected;
        const code=this.state.account ? this.state.account.code : null;
        try {
            const data=await this.orm.call("account.analytic.plan","nk_profit_insights",[selected,this.state.from,this.state.to,code]);
            if(request===this.insightRequest)this.state.insights=data;
        }catch{if(request===this.insightRequest)this.state.insightError=true;}
        finally{if(request===this.insightRequest)this.state.insightLoading=false;}
    }
    get centerTitle(){
        if(this.state.selected==="general")return "عام · بدون توزيع تحليلي";
        if(this.state.selected===0)return "جميع مراكز الربحية";
        const center=this.state.centers.find(x=>x.id===this.state.selected);
        return center ? center.code+" · "+(center.manager_name||"مركز الربحية") : "مركز الربحية";
    }
    get contextTitle(){return this.state.account?this.state.account.code+" · "+this.state.account.name:this.centerTitle;}
    get monthBars(){
        const xs=this.state.insights?.months||[];
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.map(x=>({...x,height:Math.max(4,Math.round(100*Math.abs(x.amount)/max))}));
    }
    get partnerBars(){
        const xs=this.state.insights?.partners||[];
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.slice(0,6).map(x=>({...x,width:Math.max(3,Math.round(100*Math.abs(x.amount)/max))}));
    }
    get accountBars(){
        const xs=this.state.rows.filter(x=>x.code!=="61011001").sort((a,b)=>Math.abs(b.amount)-Math.abs(a.amount)).slice(0,6);
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.map(x=>({...x,width:Math.max(3,Math.round(100*Math.abs(x.amount)/max))}));
    }
    get revenue(){return this.state.rows.filter(x=>x.code==="61011001").reduce((s,x)=>s+x.amount,0);}
    get direct(){return this.state.rows.filter(x=>x.code==="41031001").reduce((s,x)=>s+x.amount,0);}
    get expenses(){return this.state.rows.filter(x=>x.code.startsWith("410") && x.code!=="41031001").reduce((s,x)=>s+x.amount,0);}
    fmt(v){return Number(v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
    home() { this.request++; this.insightRequest++; this.state.page = "home"; }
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
