/** @odoo-module **/
import { Component, useState, onMounted, useRef } from "@odoo/owl";
import { registry } from "@web/core/registry";

import { useService } from "@web/core/utils/hooks";

let returnSnapshot = null;
class DistributionDashboard extends Component {
    static template = "nk_distribution.Dashboard";
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({page:"home",centers:[],loading:false,error:false,selected:0,rows:[],config:[],plans:[],from:"",to:"",resultError:false,resultReady:false,account:null,insights:null,insightLoading:false,insightError:false,showInsights:true,metric:"profit",month:null,expanded:{}});
        this.request = 0;
        this.insightRequest = 0;
        this.root = useRef("dashboardRoot");
        const snapshot = returnSnapshot;
        returnSnapshot = null;
        if (snapshot) {
            Object.assign(this.state, snapshot.state);
            this.loadedFrom = snapshot.loadedFrom; this.loadedTo = snapshot.loadedTo;
            onMounted(() => { for (const [selector, top] of snapshot.scroll) { const el = this.root.el?.querySelector(selector); if (el) el.scrollTop = top; } });
        }
    }
    get isCost(){return this.state.reportKind==="cost";}
    async openCost(){return this.openProfit("cost");}
    async openProfit(kind="profit") {
        this.request++; this.insightRequest++;
        this.state.reportKind=kind==="cost"?"cost":"profit"; this.state.metric="profit";
        this.state.page="profit"; this.state.loading=true; this.state.error=false;
        this.state.selected=0; this.state.account=null; this.state.insights=null; this.state.rows=[]; this.state.resultReady=false; this.state.expanded={};
        try { this.state.centers=await this.orm.call("account.analytic.plan",this.isCost?"nk_cost_centers":"nk_profit_centers",[]); }
        catch { this.state.error=true; }
        finally { this.state.loading=false; }
    }
    openOperations() { return this.action.doAction("nk_distribution.action_allocation_preview"); }
    openRules() { return this.action.doAction("nk_distribution.action_allocation_rule"); }
    openBases() { return this.action.doAction("nk_distribution.action_allocation_basis"); }
    openSettings() { this.state.page="settingsMenu"; }
    async openCenterSettings(kind) { 
        this.state.configError=""; this.state.saved=false; this.state.configKind=kind; this.state.config=[]; this.state.plans=[];
        this.state.page="settings"; this.state.error=false; this.state.loading=true;
        try {
            this.state.config=await this.orm.call("account.analytic.plan",this.state.configKind==="cost"?"nk_cost_config":"nk_profit_config",[]);
            this.state.plans=await this.orm.searchRead("account.analytic.plan",[],["name"]);
        } catch(e) { this.state.error=true; this.state.configError=e.data?.message || e.message || "تعذر تحميل الإعدادات."; }
        finally { this.state.loading=false; }
    }
    removeCenter(index) { this.state.config.splice(index,1); this.state.saved=false; }
    addCenter() { this.state.config.push({id:0,code:"",manager_name:"",active:true}); }
    async saveConfig() {
        this.state.error=false; this.state.saved=false; this.state.configError="";
        const rows=this.state.config;
        const missing=rows.filter(x=>!String(x.code||"").trim() || !Number(x.id));
        if(missing.length){this.state.error=true;this.state.configError="أكمل الخطة والرمز للمراكز التالية: "+missing.map(x=>this.state.plans.find(p=>p.id===Number(x.id))?.name || "صف بدون خطة").join("، ");return;}
        if(new Set(rows.map(x=>String(x.code).trim())).size!==rows.length || new Set(rows.map(x=>Number(x.id))).size!==rows.length){this.state.error=true;this.state.configError="يوجد رمز مركز أو خطة تحليلية مكررة.";return;}
        try { this.state.config=await this.orm.call("account.analytic.plan",this.state.configKind==="cost"?"nk_cost_config":"nk_profit_config",[this.state.config.map(x=>({...x,id:Number(x.id)}))]); this.state.saved=true; }
        catch(e) { this.state.error=true; this.state.configError=e.data?.message || e.message || "تعذر حفظ الإعدادات."; }
    }
    selectCenter(id) {
        if (this.state.selected === id) return;
        this.state.expanded={}; this.state.selected=id; this.state.account=null; this.state.rows=[];
        this.state.insights=null; this.state.resultReady=false;
        this.request++; this.insightRequest++;
        if(this.state.from && this.state.to) this.loadResults();
    }
    async toggleDetails(row) {
        if(this.state.expanded[row.id]) { delete this.state.expanded[row.id]; return; }
        this.selectAccount(row);
        this.state.expanded[row.id]={loading:true,rows:[],error:false};
        const request=this.request;
        const entry=this.state.expanded[row.id];
        try {
            const rows=await this.orm.call("account.analytic.plan",this.isCost?"nk_cost_details":"nk_profit_details",[this.state.selected,this.loadedFrom,this.loadedTo,row.id]);
            if(request===this.request && this.state.expanded[row.id]===entry) {entry.rows=rows;entry.loading=false;}
        } catch {if(request===this.request && this.state.expanded[row.id]===entry){entry.error=true;entry.loading=false;}}
    }
    rememberNavigation() {
        const state = JSON.parse(JSON.stringify(this.state));
        for (const [id, entry] of Object.entries(state.expanded)) if (entry.loading) delete state.expanded[id];
        state.insightLoading = false;
        returnSnapshot = {state, loadedFrom:this.loadedFrom, loadedTo:this.loadedTo, scroll:[".nk_profit_results",".nk_insight_panel",".nk_profit_centers"].map(selector=>[selector,this.root.el?.querySelector(selector)?.scrollTop||0])};
    }
    openSaleOrder(line) {
        if (!line.sale_order_id) return;
        this.rememberNavigation();
        return this.action.doAction({type:'ir.actions.act_window',res_model:'sale.order',res_id:line.sale_order_id,views:[[false,'form']],target:'current'});
    }
    openMove(line) {
        this.rememberNavigation();
        return this.action.doAction({type:"ir.actions.act_window",res_model:"account.move",res_id:line.move_id,views:[[false,"form"]],target:"current"});
    }
    hidePartner(row){return /^4104101[0-9]$/.test(row.code) && /إهلاك|اهلاك|استهلاك/.test(row.name);}
    hasSaleOrder(row){return ["41031001","61011001"].includes(row.code);}
    selectAccount(row) { this.state.account=row; this.loadInsights(); }
    clearAccount() { this.state.account=null; this.loadInsights(); }
    async loadResults() {
        const request=++this.request; this.state.expanded={};
        this.insightRequest++;
        this.state.resultError=false; this.state.resultReady=false;
        this.state.rows=[]; this.state.account=null; this.state.insights=null;
        if(!this.state.from || !this.state.to || this.state.from>this.state.to){
            this.state.resultError=true; return;
        }
        const selected=this.state.selected, from=this.state.from, to=this.state.to;
        try {
            const rows=await this.orm.call("account.analytic.plan",this.isCost?"nk_cost_results":"nk_profit_results",[selected,from,to]);
            if(request===this.request){this.loadedFrom=from;this.loadedTo=to;this.state.rows=rows;this.state.resultReady=true;this.loadInsights();}
        } catch { if(request===this.request)this.state.resultError=true; }
    }
    async loadInsights() {
        const request=++this.insightRequest;
        this.state.insights=null; this.state.insightError=false; this.state.month=null;
        if(!this.state.resultReady || !this.state.from || !this.state.to)return;
        this.state.insightLoading=true;
        const selected=this.state.selected;
        const code=this.state.account ? this.state.account.code : null;
        try {
            const data=await this.orm.call("account.analytic.plan",this.isCost?"nk_cost_insights":"nk_profit_insights",[selected,this.loadedFrom,this.loadedTo,code]);
            if(request===this.insightRequest)this.state.insights=data;
        }catch{if(request===this.insightRequest)this.state.insightError=true;}
        finally{if(request===this.insightRequest)this.state.insightLoading=false;}
    }
    get centerTitle(){
        if(this.state.selected==="general")return "عام · بدون توزيع تحليلي";
        if(this.state.selected===0)return this.isCost?"جميع مراكز التكلفة":"جميع مراكز الربحية";
        const center=this.state.centers.find(x=>x.id===this.state.selected);
        return center ? center.code+" · "+(this.isCost?center.name:(center.manager_name||"مركز الربحية")) : (this.isCost?"مركز التكلفة":"مركز الربحية");
    }
    get contextTitle(){return this.state.account?this.state.account.code+" · "+this.state.account.name:this.centerTitle;}
    get monthBars(){
        const key=(this.state.account||this.isCost)?"amount":this.state.metric;
        const xs=this.monthSeries.map(x=>({...x,amount:x[key]||0}));
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.map(x=>({...x,height:Math.abs(x.amount)/max*38}));
    }
    get monthSeries(){
        const rows=this.state.insights?.months||[];
        if(!this.loadedFrom || !this.loadedTo) return rows;
        const start=this.loadedFrom.slice(0,7), end=this.loadedTo.slice(0,7);
        const map=new Map(rows.map(x=>[x.period,x]));
        const result=[];
        let [y,m]=start.split("-").map(Number);
        while(result.length<1200){
            const period=String(y).padStart(4,"0")+"-"+String(m).padStart(2,"0");
            if(period>end) break;
            result.push(map.get(period)||{period,amount:0,revenue:0,cost:0,expenses:0,profit:0});
            if(++m===13){m=1;y++;}
        }
        return result;
    }
    get selectedMonth(){return this.monthSeries.find(x=>x.period===this.state.month);}
    setMetric(v){this.state.metric=v;this.state.month=null;}
    compact(v){return Math.abs(v)>=1000?(v/1000).toLocaleString("en-US",{maximumFractionDigits:1})+"k":this.fmt(v);}
    get distributionParts(){
        const gross=this.state.insights?.distribution_gross||[];
        const net=this.state.insights?.distributions||[];
        const total=gross.reduce((s,x)=>s+x.amount,0);
        return gross.filter(x=>x.amount>0).map(x=>({...x,net:net.find(n=>n.name===x.name)?.amount||0,pct:total?100*x.amount/total:0}));
    }
    get distributionGradient(){
        const single=this.distributionParts.find(x=>x.name==="توزيع مفرد")?.pct||0;
        return "conic-gradient(#79566f 0% "+single+"%, #b89a70 "+single+"% 100%)";
    }
    openEntries(){
        const ids=this.state.insights?.move_ids||[];
        if(ids.length){this.rememberNavigation();this.action.doAction({type:"ir.actions.act_window",name:"القيود المصدرية",res_model:"account.move",views:[[false,"list"],[false,"form"]],domain:[["id","in",ids]],target:"current"});}
    }
    get partnerBars(){
        const xs=(this.state.insights?.partners||[]).filter(x=>Math.abs(x.amount)>=0.005);
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.slice(0,5).map(x=>({...x,width:Math.max(3,Math.round(100*Math.abs(x.amount)/max))}));
    }
    get accountBars(){
        const xs=this.state.rows.filter(x=>x.code!=="61011001" && Math.abs(x.amount)>=0.005).sort((a,b)=>Math.abs(b.amount)-Math.abs(a.amount)).slice(0,6);
        const max=Math.max(1,...xs.map(x=>Math.abs(x.amount)));
        return xs.map(x=>({...x,width:Math.max(3,Math.round(100*Math.abs(x.amount)/max))}));
    }
    get totalCost(){return this.state.rows.reduce((s,x)=>s+x.amount,0);}
    get revenue(){return this.state.rows.filter(x=>x.code==="61011001").reduce((s,x)=>s+x.amount,0);}
    get direct(){return this.state.rows.filter(x=>x.code==="41031001").reduce((s,x)=>s+x.amount,0);}
    get expenses(){return this.state.rows.filter(x=>x.code.startsWith("410") && x.code!=="41031001").reduce((s,x)=>s+x.amount,0);}
    fmt(v){return Number(v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
    home() { returnSnapshot=null; this.request++; this.insightRequest++; this.state.page = "home"; }
    get direction() { return "rtl"; }
    get tiles() {
        return [
            {id: "profit", title: "الربحية", description: "تقارير مراكز الربحية والتكاليف المباشرة", icon: "fa-pie-chart"},
            {id: "cost", title: "مراكز التكلفة", description: "تحليل تكاليف المراكز قبل التوزيع", icon: "fa-sitemap"},
            {id: "operations", title: "عمليات التوزيع", description: "إدارة عمليات التوزيع", icon: "fa-calculator"},
            {id: "reports", title: "التقارير", description: "التقارير والمقارنات", icon: "fa-bar-chart"},
            {id: "bases", title: "أسس التوزيع", description: "إدارة أسس التحميل", icon: "fa-percent"},
            {id: "rules", title: "قواعد التوزيع", description: "إدارة قواعد التوزيع", icon: "fa-sliders"},
            {id: "settings", title: "الإعدادات", description: "إعدادات التقارير", icon: "fa-cog"},
        ];
    }
}
registry.category("actions").add("nk_distribution.dashboard", DistributionDashboard);
