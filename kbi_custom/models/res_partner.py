# -*- coding: utf-8 -*-
from odoo import models , fields , api , _
import logging
from odoo.exceptions import UserError , ValidationError
import re
from dateutil.relativedelta import relativedelta
from datetime import timedelta


class HrPayrollStructure ( models.Model ) :
    _inherit = 'hr.payroll.structure'

    type_id = fields.Many2one (
        'hr.payroll.structure.type' ,
        string='Type' ,
        required=False
    )
    name = fields.Char ( string="name" , required=False )


class ResCity ( models.Model ) :
    _name = 'res.country.state.city'
    _rec_name = 'name'
    _description = 'City'

    country_id = fields.Many2one ( comodel_name='res.country' , string='Country' , required=True )
    state_id = fields.Many2one ( comodel_name='res.country.state' , string='State' , required=True )
    name = fields.Char ( string='Name' , required=True )
    code = fields.Char ( string='Code' )


class ResCity ( models.Model ) :
    _inherit = 'res.users'

    analytic_plan_ids = fields.Many2many (
        'account.analytic.plan' ,
        string='Allowed Analytic Plans'
    )
    analytic_account_ids = fields.Many2many (
        'account.analytic.account' ,
        'account_analytic_account_res_users_rel' ,  # relation table
        'res_users_id' ,  # column 1
        'account_analytic_account_id' ,  # column 2
        string='الحسابات التحليلية' ,
        readonly=False )
    # ===== المالية =====
    finance923_perc_101 = fields.Float ( string="نسبة توزيع المالية علي 101" , store=True , readonly=False )
    finance923_perc_104 = fields.Float ( string="نسبة توزيع المالية علي 104" , store=True , readonly=False )
    finance923_perc_110 = fields.Float ( string="نسبة توزيع المالية علي 110" , store=True , readonly=False )
    finance923_perc_111 = fields.Float ( string="نسبة توزيع المالية علي 111" , store=True , readonly=False )
    finance923_perc_200 = fields.Float ( string="نسبة توزيع المالية علي 200" , store=True , readonly=False )
    finance923_perc_103 = fields.Float ( string="نسبة توزيع المالية علي 103" , store=True , readonly=False )

    # ===== الجودة =====
    quality901_perc_101 = fields.Float ( string="نسبة توزيع الجودة علي 101" , store=True , readonly=False )
    quality901_perc_104 = fields.Float ( string="نسبة توزيع الجودة علي 104" , store=True , readonly=False )
    quality901_perc_110 = fields.Float ( string="نسبة توزيع الجودة علي 110" , store=True , readonly=False )

    quality901_perc_111 = fields.Float ( string="نسبة توزيع الجودة علي 111" , store=True , readonly=False )
    quality901_perc_200 = fields.Float ( string="نسبة توزيع الجودة علي 200" , store=True , readonly=False )
    quality901_perc_103 = fields.Float ( string="نسبة توزيع الجودة علي 103" , store=True , readonly=False )

    # ===== الدعم التشغيلي =====
    oper_supp902_perc_101 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 101" , store=True , readonly=False )
    oper_supp902_perc_104 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 104" , store=True , readonly=False )
    oper_supp902_perc_110 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 110" , store=True , readonly=False )
    oper_supp902_perc_111 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 111" , store=True , readonly=False )
    oper_supp902_perc_200 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 200" , store=True , readonly=False )
    oper_supp902_perc_103 = fields.Float ( string="نسبة توزيع الدعم التشغيلي علي 103" , store=True , readonly=False )

    # ===== التسويق عام =====
    sale_gen911_perc_101 = fields.Float ( string="نسبة توزيع التسويق عام علي 101" , store=True , readonly=False )
    sale_gen911_perc_104 = fields.Float ( string="نسبة توزيع التسويق عام علي 104" , store=True , readonly=False )
    sale_gen911_perc_110 = fields.Float ( string="نسبة توزيع التسويق عام علي 110" , store=True , readonly=False )
    sale_gen911_perc_111 = fields.Float ( string="نسبة توزيع التسويق عام علي 111" , store=True , readonly=False )
    sale_gen911_perc_200 = fields.Float ( string="نسبة توزيع التسويق عام علي 200" , store=True , readonly=False )
    sale_gen911_perc_103 = fields.Float ( string="نسبة توزيع التسويق عام علي 103" , store=True , readonly=False )

    # ===== المستلزمات المكتبية =====
    office_supp_perc_101 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 101" , store=True ,
                                          readonly=False )
    office_supp_perc_104 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 104" , store=True ,
                                          readonly=False )
    office_supp_perc_110 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 110" , store=True ,
                                          readonly=False )
    office_supp_perc_111 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 111" , store=True ,
                                          readonly=False )
    office_supp_perc_200 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 200" , store=True ,
                                          readonly=False )
    office_supp_perc_103 = fields.Float ( string="نسبة توزيع المستلزمات المكتبية علي 103" , store=True ,
                                          readonly=False )

    # ===== الشئون الإدارية =====
    manage_921_perc_101 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 101" , store=True , readonly=False )
    manage_921_perc_104 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 104" , store=True , readonly=False )
    manage_921_perc_110 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 110" , store=True , readonly=False )
    manage_921_perc_111 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 111" , store=True , readonly=False )
    manage_921_perc_200 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 200" , store=True , readonly=False )
    manage_921_perc_103 = fields.Float ( string="نسبة توزيع الشئون الإدارية علي 103" , store=True , readonly=False )

    # ===== الدعم التقني =====
    it_922_perc_101 = fields.Float ( string="نسبة توزيع الدعم التقني علي 101" , store=True , readonly=False )
    it_922_perc_104 = fields.Float ( string="نسبة توزيع الدعم التقني علي 104" , store=True , readonly=False )
    it_922_perc_110 = fields.Float ( string="نسبة توزيع الدعم التقني علي 110" , store=True , readonly=False )
    it_922_perc_111 = fields.Float ( string="نسبة توزيع الدعم التقني علي 111" , store=True , readonly=False )
    it_922_perc_200 = fields.Float ( string="نسبة توزيع الدعم التقني علي 200" , store=True , readonly=False )
    it_922_perc_103 = fields.Float ( string="نسبة توزيع الدعم التقني علي 103" , store=True , readonly=False )

    # ===== المباني والمرافق =====
    build_facil950_perc_101 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 101" , store=True ,
                                             readonly=False )
    build_facil950_perc_104 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 104" , store=True ,
                                             readonly=False )
    build_facil950_perc_110 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 110" , store=True ,
                                             readonly=False )
    build_facil950_perc_111 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 111" , store=True ,
                                             readonly=False )
    build_facil950_perc_200 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 200" , store=True ,
                                             readonly=False )
    build_facil950_perc_103 = fields.Float ( string="نسبة توزيع المباني والمرافق علي 103" , store=True ,
                                             readonly=False )

    # ===== القهوة والضيافة والنضافة (الرياض) =====
    coff_clean_ryd_perc_101 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 101" ,
                                             store=True , readonly=False )
    coff_clean_ryd_perc_104 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 104" ,
                                             store=True , readonly=False )
    coff_clean_ryd_perc_110 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 110" ,
                                             store=True , readonly=False )
    coff_clean_ryd_perc_111 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 111" ,
                                             store=True , readonly=False )
    coff_clean_ryd_perc_200 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 200" ,
                                             store=True , readonly=False )
    coff_clean_ryd_perc_103 = fields.Float ( string="نسبة توزيع القهوة والضيافة والنضافة (الرياض) علي 103" ,
                                             store=True , readonly=False )

    # ===== التوطين العام =====
    pub_loc903_perc_101 = fields.Float ( string="نسبة توزيع التوطين العام علي 101" , store=True , readonly=False )
    pub_loc903_perc_104 = fields.Float ( string="نسبة توزيع التوطين العام علي 104" , store=True , readonly=False )
    pub_loc903_perc_110 = fields.Float ( string="نسبة توزيع التوطين العام علي 110" , store=True , readonly=False )
    pub_loc903_perc_111 = fields.Float ( string="نسبة توزيع التوطين العام علي 111" , store=True , readonly=False )
    pub_loc903_perc_200 = fields.Float ( string="نسبة توزيع التوطين العام علي 200" , store=True , readonly=False )
    pub_loc903_perc_103 = fields.Float ( string="نسبة توزيع التوطين العام علي 103" , store=True , readonly=False )
    # =====مكتب مصر =====
    egy_nk_perc_101 = fields.Float ( string="نسبة توزيع مكتب مصر علي 101" , store=True , readonly=False )
    egy_nk_perc_104 = fields.Float ( string="نسبة توزيع مكتب مصر علي 104" , store=True , readonly=False )
    egy_nk_perc_110 = fields.Float ( string="نسبة توزيع مكتب مصر علي 110" , store=True , readonly=False )
    egy_nk_perc_111 = fields.Float ( string="نسبة توزيع مكتب مصر علي 111" , store=True , readonly=False )
    egy_nk_perc_200 = fields.Float ( string="نسبة توزيع مكتب مصر علي 200" , store=True , readonly=False )
    egy_nk_perc_103 = fields.Float ( string="نسبة توزيع مكتب مصر علي 103" , store=True , readonly=False )

    # 🔥 Constrain واحد فقط لكل المجموعات
    # @api.constrains (
    #     'finance923_perc_101' , 'finance923_perc_104' , 'finance923_perc_110' ,
    #     'finance923_perc_111' , 'finance923_perc_200' , 'finance923_perc_103' ,
    #     'quality901_perc_101' , 'quality901_perc_104' , 'quality901_perc_110' ,
    #     'quality901_perc_111' , 'quality901_perc_200' , 'quality901_perc_103' ,
    #     'oper_supp902_perc_101' , 'oper_supp902_perc_104' , 'oper_supp902_perc_110' ,
    #     'oper_supp902_perc_111' , 'oper_supp902_perc_200' , 'oper_supp902_perc_103' ,
    #     'sale_gen911_perc_101' , 'sale_gen911_perc_104' , 'sale_gen911_perc_110' ,
    #     'sale_gen911_perc_111' , 'sale_gen911_perc_200' , 'sale_gen911_perc_103' ,
    #     'office_supp_perc_101' , 'office_supp_perc_104' , 'office_supp_perc_110' ,
    #     'office_supp_perc_111' , 'office_supp_perc_200' , 'office_supp_perc_103' ,
    #     'manage_921_perc_101' , 'manage_921_perc_104' , 'manage_921_perc_110' ,
    #     'manage_921_perc_111' , 'manage_921_perc_200' , 'manage_921_perc_103' ,
    #     'it_922_perc_101' , 'it_922_perc_104' , 'it_922_perc_110' ,
    #     'it_922_perc_111' , 'it_922_perc_200' , 'it_922_perc_103' ,
    #     'build_facil950_perc_101' , 'build_facil950_perc_104' , 'build_facil950_perc_110' ,
    #     'build_facil950_perc_111' , 'build_facil950_perc_200' , 'build_facil950_perc_103' ,
    #     'coff_clean_ryd_perc_101' , 'coff_clean_ryd_perc_104' , 'coff_clean_ryd_perc_110' ,
    #     'coff_clean_ryd_perc_111' , 'coff_clean_ryd_perc_200' , 'coff_clean_ryd_perc_103' ,
    #     'pub_loc903_perc_101' , 'pub_loc903_perc_104' , 'pub_loc903_perc_110' ,
    #     'pub_loc903_perc_111' , 'pub_loc903_perc_200' , 'pub_loc903_perc_103'
    # )
    # def _check_all_percentages(self) :
    #     groups = {
    #         "المالية" : "finance923" ,
    #         "الجودة" : "quality901" ,
    #         "الدعم التشغيلي" : "oper_supp902" ,
    #         "التسويق عام" : "sale_gen911" ,
    #         "المستلزمات المكتبية" : "office_supp" ,
    #         "الشئون الإدارية" : "manage_921" ,
    #         "الدعم التقني" : "it_922" ,
    #         "المباني والمرافق" : "build_facil950" ,
    #         "القهوة والضيافة والنضافة (الرياض)" : "coff_clean_ryd" ,
    #         "التوطين العام" : "pub_loc903" ,
    #     }

    #     codes = ['101' , '104' , '110' , '111' , '200' , '103']

    #     for rec in self :
    #         for label , prefix in groups.items () :
    #             total = sum ( getattr ( rec , f"{prefix}_perc_{code}" ) or 0.0 for code in codes )
    #             total = round ( total , 2 )
    #             if total not in (0.0 , 100.0) :
    #                 diff = total - 100
    #                 diff_msg = _ ( "أكبر من 100 بنسبة %.2f%%" ) % diff if diff > 0 else _ (
    #                     "أقل من 100 بنسبة %.2f%%" ) % (-diff)
    #                 raise ValidationError ( _ (
    #                     "خطأ في توزيع %s (%s)\n"
    #                     "الإجمالي الحالي: %.2f%%\n"
    #                     "(المسموح فقط: 0%% أو 100%%)"
    #                 ) % (label , diff_msg , total) )


_logger = logging.getLogger ( __name__ )


class HrPayslip ( models.Model ) :
    _inherit = 'hr.payslip'

    basic_wage = fields.Monetary ( string="(Basic)الراتـب الأسـاسـي " , related='contract_id.monthly_yearly_costs' ,
                                   readonly=False , store=False )
    gross_wage = fields.Monetary ( string="(Gross)الراتـب الشـامل" , compute='_compute_gross_salary' , readonly=False ,
                                   store=False )
    net_wage = fields.Monetary ( string="(Net)صــافي الراتـب" , compute='_compute_gross_salary' , readonly=False ,
                                 store=False )
    housing = fields.Monetary ( string="بدل الســـكن" , compute='_compute_gross_salary' , readonly=False , store=False )
    transportation = fields.Monetary ( string="بدل المواصــلات" , compute='_compute_gross_salary' , readonly=False ,
                                       store=False )
    other_allowance = fields.Monetary ( string="بدلات أخــري" , compute='_compute_gross_salary' , readonly=False ,
                                        store=False )
    loan = fields.Monetary ( string="إستقطــاع ســلفة" , compute='_compute_gross_salary' , readonly=False ,
                             store=False )
    gosi = fields.Monetary ( string=" خصم حصـة التـأمينات علي الموظف" , compute='_compute_gross_salary' ,
                             readonly=False ,
                             store=False )
    other_gosi = fields.Monetary ( string="مصروف التـأمينات علي الشركة" , compute='_compute_gross_salary' ,
                                   readonly=False ,
                                   store=False )
    vac_allowance = fields.Monetary ( string=" مصروف بــدل الإجازة السنــويــة " , compute='_compute_gross_salary' ,
                                      readonly=False ,
                                      store=False )
    end_service_benefit = fields.Monetary ( string="مصروف نهايــة الخــدمة" , compute='_compute_gross_salary' ,
                                            readonly=False ,
                                            store=False )
    vac_deduction = fields.Monetary ( string="أجازة بدون راتـب" , compute="_compute_gross_salary" , readonly=False ,
                                      store=False )
    other_deduction = fields.Monetary ( string="خصــومـات أخـــري" , compute="_compute_gross_salary" , readonly=False ,
                                        store=False )

    # contract.l10n_sa_housing_allowance بدل السكن
    # contract.l10n_sa_transportation_allowance بدل المواصلات
    # contract.l10n_sa_other_allowances بدلات أخري
    # @api.depends('basic_wage','contract.l10n_sa_housing_allowance','contract.l10n_sa_transportation_allowance','contract.l10n_sa_other_allowances')
    def _compute_gross_salary(self) :
        for rec in self :
            rec.housing = rec.contract_id.l10n_sa_housing_allowance
            rec.transportation = rec.contract_id.l10n_sa_transportation_allowance
            rec.other_allowance = rec.contract_id.l10n_sa_other_allowances
            # basic = sum(rec.line_ids.filtered(lambda l: l.code == 'BASIC').mapped('total'))
            # allowance = sum(rec.line_ids.filtered(lambda l: l.code == 'ALW').mapped('total'))
            loan = sum ( rec.input_line_ids.filtered ( lambda l : l.code == 'LOAN' ).mapped ( 'amount' ) )
            othdeductions = sum ( rec.input_line_ids.filtered ( lambda l : l.code == 'DEDUCTION' ).mapped ( 'amount' ) )
            rec.other_deduction = -othdeductions
            rec.loan = loan
            rec.gross_wage = rec.basic_wage + rec.contract_id.l10n_sa_housing_allowance + rec.contract_id.l10n_sa_transportation_allowance + rec.contract_id.l10n_sa_other_allowances
            base = rec._get_contract_wage () + rec.contract_id.l10n_sa_housing_allowance + rec.contract_id.l10n_sa_transportation_allowance
            ###########################################
            leave90 = rec.worked_days_line_ids.filtered ( lambda l : l.code == 'LEAVE90' )
            if leave90 :
                daily_wage = (
                                     rec.contract_id.wage
                                     + rec.contract_id.l10n_sa_housing_allowance
                                     + rec.contract_id.l10n_sa_transportation_allowance
                                     + rec.contract_id.l10n_sa_other_allowances
                             ) / 30

                rec.vac_deduction = - (leave90.number_of_days * daily_wage)
            else :
                rec.vac_deduction = 0
            ###########################################

            if rec.employee_id.country_id.code == 'SA' and not rec.contract_id.x_gosi_employee_exempt :
                rate = 0.1025 if rec.contract_id.x_gosi_225 else 0.0975
                rate_company = 0.1225 if rec.contract_id.x_gosi_225 else 0.1175
                rec.gosi = base * -rate
                rec.other_gosi = base * rate_company
                rec.net_wage = rec.gross_wage - loan + rec.gosi + rec.other_deduction + rec.vac_deduction

            elif rec.employee_id.country_id.code == 'SA' and rec.contract_id.x_gosi_employee_exempt :

                rate_all_saudi = 0.2250 if rec.contract_id.x_gosi_225 else 0.2150
                rec.other_gosi = base * rate_all_saudi
                rec.net_wage = rec.gross_wage - loan + rec.other_deduction + rec.vac_deduction

            elif rec.employee_id.country_id.code != 'SA' :
                rec.other_gosi = (rec._get_contract_wage () + rec.contract_id.l10n_sa_housing_allowance) * 0.02
                rec.net_wage = rec.gross_wage - loan + rec.other_deduction + rec.vac_deduction

                # rec.net_wage = rec.gross_wage - loan + rec.gosi + rec.other_deduction
            if rec.employee_id.contract_id.state == 'open' :
                # تحديد تاريخ بداية الخدمة
                start_date = rec.employee_id.contract_id.first_contract_date if rec.employee_id.contract_id.first_contract_date else rec.employee_id.contract_id.date_start
                end_date = rec.date_to
                # حساب سنوات الخدمة الكاملة
                years_of_service = (end_date.year - start_date.year) - (
                        (end_date.month , end_date.day) < (start_date.month , start_date.day))
                # تحديد "الأجر الأساسي للاحتساب"
                # يشمل: الراتب الأساسي + بدل السكن + بدل المواصلات
                wage_for_annual = rec._get_contract_wage () + (
                        rec.employee_id.contract_id.l10n_sa_housing_allowance or 0) + (
                                          rec.employee_id.contract_id.l10n_sa_transportation_allowance or 0)
                # حساب الأجر اليومي
                daily_wage = wage_for_annual / 30
                # تطبيق نظام العمل السعودي لحساب المخصص الشهري
                if years_of_service < 5 :
                    # أقل من 5 سنوات: 21 يوم إجازة في السنة (1.75 يوم شهرياً)
                    rec.vac_allowance = daily_wage * (21 / 12)
                else :
                    # 5 سنوات فأكثر: 30 يوم إجازة في السنة (2.5 يوم شهرياً)
                    rec.vac_allowance = daily_wage * (30 / 12)

                    #####  for calculating end of service benefit  ####
                # تحديد تاريخ بداية الخدمة
                start_service_date = rec.employee_id.contract_id.date_start
                end_service_date = rec.date_to
                # حساب عدد أيام الخدمة
                service_days_difference = (end_service_date - start_service_date).days
                if service_days_difference < 0 :
                    service_days_difference = 0

                service_years = service_days_difference / 365.0
                # تحديد "الراتب الأساسي للاحتساب" (شامل الأساسي + السكن + النقل + بدلات أخرى)
                wage_for_eosp = rec._get_contract_wage () + rec.contract_id.l10n_sa_housing_allowance + rec.contract_id.l10n_sa_transportation_allowance + rec.contract_id.l10n_sa_other_allowances
                # قانون العمل السعودي:
                # أول 5 سنوات: نصف راتب عن كل سنة.
                # ما بعد 5 سنوات: راتب كامل عن كل سنة.
                if service_years <= 5 :
                    # (نصف الراتب السنوي مقسوماً على 12 شهر)
                    rec.end_service_benefit = (wage_for_eosp * 0.5) / 12
                else :
                    # (راتب سنوي كامل مقسوماً على 12 شهر)
                    rec.end_service_benefit = wage_for_eosp / 12


def action_payslip_done(self) :
    result = super ().action_payslip_done ()

    for slip in self :
        employee = slip.employee_id

        if not employee :
            continue

        if employee.related_partners_count > 0 and employee.related_partner_id :
            employee_partner = employee.related_partner_id
        else :
            employee_partner = self.env['res.partner'].create ( {
                'name' : employee.name ,
                'email' : employee.work_email ,
                'phone' : employee.work_phone ,
                'is_company' : False ,
            } )

        move = slip.move_id

        if move :
            analytic_account_id = employee.analytic_account_id

            analytic_vals = (
                {analytic_account_id.id : 100}
                if analytic_account_id
                else {}
            )

            for line in move.line_ids :
                line.analytic_account_id = analytic_account_id
                line.analytic_distribution = analytic_vals
                line.partner_id = employee_partner.id

    return result


# def action_payslip_done(self) :
#     result = super ().action_payslip_done ()
#
#     messages = []  # لتجميع الرسائل لكل slip
#
#     for slip in self :
#         employee = slip.employee_id
#         if not employee :
#             continue
#
#         # جلب partner الموظف أو إنشاء واحد جديد إذا لم يكن موجود
#         employee_partner = getattr ( employee , 'user_id' , False ) and getattr ( employee.user_id , 'partner_id' ,
#                                                                                   False )
#         if not employee_partner :
#             employee_partner = self.env['res.partner'].create ( {
#                 'name' : employee.name ,
#                 'email' : getattr ( employee , 'work_email' , False ) ,
#                 'phone' : getattr ( employee , 'work_phone' , False ) ,
#                 'is_company' : False ,
#             } )
#
#         # جلب القيود المرتبطة بالرواتب
#         move = slip.move_id
#         if move :
#             # جلب الحساب التحليلي من الموظف
#             analytic_account_id = getattr ( employee , 'analytic_account_id' , False )
#
#             # صياغة الحساب التحليلي بشكل dict حسب Odoo 18
#             analytic_vals = {analytic_account_id.id : 100} if analytic_account_id else {}
#
#             for line in move.line_ids :
#                 line.analytic_account_id = analytic_account_id
#                 line.analytic_distribution = analytic_vals
#                 line.partner_id = employee_partner
#
#     return result


class SalaryAttachements ( models.Model ) :
    _inherit = 'hr.salary.attachment'

    paid_amount = fields.Monetary (
        string="المبــلغ المـدفوع" ,
        compute="_compute_loan_remaing_paid" ,
        readonly=False )

    remaining_amount = fields.Monetary ( string="المبــلغ الـمتبقــي" , compute="_compute_loan_remaing_paid" ,
                                         readonly=False )

    @api.depends ( 'payslip_ids.state' , 'payslip_ids.line_ids.total' )
    def _compute_loan_remaing_paid(self) :
        for rec in self :
            amount = 0

            paid_slips = rec.payslip_ids.filtered (
                lambda p : p.state in [('paid') , ('done')]
            )
            # not_paid_slips = rec.payslip_ids.filtered(
            #     lambda p: p.state not in ['paid','cancel']
            # )

            amount = sum ( paid_slips.mapped ( 'loan' ) )

            # not_paid_amount= sum(not_paid_slips.mapped('loan'))

            rec.paid_amount = amount

            remaining = rec.total_amount - amount
            rec.remaining_amount = max ( remaining , 0 )


# ---------------- EMPLOYEE Contract -----------------
class Recruiter ( models.Model ) :
    _inherit = 'hr.contract'
    housing_allowance = fields.Monetary ( 'بدل السكن ' , help="Same field as housing allowance for employee contract" ,
                                          readonly=False , store=True )
    transportation_allowance = fields.Monetary ( 'بدل المواصلات' ,
                                                 help="Same field as housing allowance for employee contract" ,
                                                 readonly=False , store=True )
    other_allowance = fields.Monetary ( 'بدلات أخري ' , help="Same field as Other allowance for employee contract" ,
                                        readonly=False , store=True )
    x_gosi_225 = fields.Boolean ( "تأمينات  %22.5" ,
                                  help="عند إختيار هذا الحقل يتم  إحتساب نسب التأمينات الحديثة للموظف السعودي بنسبة والشركة12.25 % , للموظف %10.25  " ,
                                  Tracking=True ,
                                  store=True );
    vacation_allowance_removal = fields.Boolean ( "إزالة بدل الإجازة" ,
                                                  help="عند إختيار هذا الحقل يتم حذف بدل الإجازة  للموظف  " ,
                                                  Tracking=True , store=True , );
    end_service_allowance_removal = fields.Boolean ( "إزالة بدل نهاية الخدمة" ,
                                                     help="عند إختيار هذا الحقل يتم حذف بدل نهاية الخدمة للموظف  " ,
                                                     Tracking=True , store=True );
    leave_accrual_plan_id = fields.Many2one ( comodel_name="hr.leave.accrual.plan" , string="خطة إستحقاق الأجازة" ,
                                              tracking=True , ondelete="restrict" )


# ---------------- EMPLOYEES leaves  -----------------
class leave_computing ( models.Model ) :
    _inherit = 'hr.leave'
    allocation_days = fields.Float ( string="عدد أيام الأجازة" , compute="_compute_no_days" , tracking=True )

    # get number of days for leaves active
    @api.depends ( 'request_date_from' , 'request_date_to' )
    def _compute_no_days(self) :
        for rec in self :
            if rec.request_date_from and rec.request_date_to :
                rec.allocation_days = (rec.request_date_to - rec.request_date_from).days + 1
            else :
                rec.allocation_days = 0.0


# ---------------- EMPLOYEES  -----------------
class Recruiter ( models.Model ) :
    _inherit = 'hr.employee'

    analytic_plan = fields.Many2one ( 'account.analytic.plan' , string='Anaytic Plan' ,
                                      help="Same field as in Journal Entry (account.move) for analytic distribution" ,
                                      placeholder="Enter Analytic Plan" )
    old_vacance_days = fields.Float ( string='رصيد أجــازات سـابق' ,
                                      # compute='_compute_employee_vacance_days' ,
                                      stored=True , readonly=False )
    reversed_vacance_days = fields.Float ( string='رصيد أجــازات باقي (بعد الأجازة)' ,
                                           compute='_compute_employee_vacance_days' ,
                                           readonly=False )
    # compute='_compute_employee_vacance_days',readonly=False)
    resumption_work_after_leave = fields.Date ( string="إستلام العـمل(بعد الأجازة)" , required=True , readonly=False ,
                                                )
    vacance_days = fields.Float ( string="رصيد الأجازات الحالي" , compute='_compute_employee_vacance_days' ,
                                  readonly=False )
    used_vacance_days = fields.Float ( string="أيـام الإجازة المستخدمة" , readonly=False , tracking=True ,
                                       compute='_compute_employee_vacance_days' , )
    active_vacances = fields.Integer ( string="عدد الأجازات الحالية " , tracking=True ,
                                       compute='_compute_employee_vacance_days' , readonly=False )
    # compute='_compute_employee_vacance_days' ,

    related_partner_id = fields.Many2one ( 'res.partner' , string='Related Partner' , store=True ,
                                           help="this field get partner from contact" , readonly=False ,
                                           placeholder="Enter Related Contact" )
    request_employee_manager = fields.Many2one ( 'res.users' , string='المـديـر ' , required=True , store=True )
    # request_employee_manager = fields.Many2one ( string='المـديـر ' , compute='_compute_request_employee_manager' ,
    #                                              required=True , store=True , readonly=True )
    # parent_id = fields.Many2one ( string='Manager',compute = '_compute_request_employee_manager' , required = True , store = True , readonly = True  )
    user_partner_id = fields.Many2one ( comodel_name='res.partner' , string='User Partner' ,
                                        related='user_id.partner_id' , store=True , readonly=False )
    contract_state = fields.Selection ( related='contract_id.state' , string='حالة العقد' , store=True )
    total_leave_duration = fields.Float ( string="Total Leave Duration" , compute="_compute_total_leave_duration" , )
    residency_visa_number = fields.Integer ( string="رقم الهوية /رقم الإقامة" , store=True )
    border_number = fields.Integer ( string="رقم  الحدود" , store=True )
    loans_count = fields.Integer ( compute='_compute_employee_counts' , )
    payslips_count = fields.Integer ( compute='_compute_employee_counts' , )
    discount_count = fields.Integer ( compute='_compute_employee_counts' , )
    iqama_expiry_date = fields.Date ( string="تاريخ انتهاء الإقامة" , store=True )
    leave_allocation_count = fields.Integer ( string="Leave Allocations Count" ,
                                              compute="_compute_leave_allocation_count" , )
    start_working_date = fields.Date ( string="تاريخ المباشرة" , compute="_compute_start_working_date" )
    passport_expiry_date = fields.Date ( string="تاريخ انتهاء الجواز" )
    analytic_account_id = fields.Many2one ( 'account.analytic.account' , string='Analytic Account' ,
                                            domain="[('plan_id', '=', analytic_plan)]" , readonly=False , store=True )
    wage = fields.Float ( 'الأساسي' , help="Same field as Wage for employee contract" , compute="get_employee_wage" ,
                          readonly=False , store=True )
    housing_allowance = fields.Monetary ( 'بدل السكن ' , related="contract_id.housing_allowance" ,
                                          help="Same field as housing allowance for employee contract" ,
                                          readonly=False , store=True )
    other_allowance = fields.Monetary ( 'بدلات أخري ' , related="contract_id.other_allowance" ,
                                        help="Same field as Other allowance for employee contract" , readonly=False ,
                                        store=True )
    transportation_allowance = fields.Monetary ( 'بدل المواصلات' , related="contract_id.transportation_allowance" ,
                                                 help="Same field as housing allowance for employee contract" ,
                                                 readonly=False , store=True )

    ### create allocation for employee ###

    def action_create_leave_allocation(self) :
        return {
            'type' : 'ir.actions.act_window' ,
            'name' : '💼 استلام العمل بعد الإجازة' ,
            'res_model' : 'leave.reset.wizard' ,
            'view_mode' : 'form' ,
            'view_id' : self.env.ref (
                'kbi_custom.view_leave_reset_wizard_form'
            ).id ,
            'target' : 'new' ,
            'context' : {
                'default_employee_ids' : [(6 , 0 , self.ids)] ,
            } ,
        }

    def action_process_leave_allocation_after_confirmation(self) :
        Allocation = self.env['hr.leave.allocation']
        today = fields.Date.context_today ( self )

        for employee in self :

            if employee.leave_allocation_count > 0 :
                raise UserError (
                    f"تم إنشاء مخصصات الإجازة للموظف {employee.name} بالفعل."
                )

            contract = self.env['hr.contract'].search ( [
                ('employee_id' , '=' , employee.id) ,
                ('state' , '=' , 'open') ,
                '|' ,
                ('date_end' , '=' , False) ,
                ('date_end' , '>=' , fields.Date.today ()) ,
            ] , limit=1 , order='date_start desc' )

            if not contract :
                raise UserError (
                    _ ( 'لا يوجد عقد حالي وساري للموظف %s.' ) % employee.name
                )

            if not contract.leave_accrual_plan_id :
                raise UserError (
                    "يجب تحديد خطة استحقاق الإجازة في العقد."
                )

            start_date = employee.resumption_work_after_leave

            if not start_date :
                raise UserError (
                    "يجب تحديد تاريخ استلام العمل بعد الإجازة."
                )

            if start_date > today :
                raise UserError (
                    "تاريخ استلام العمل بعد الإجازة لا يمكن أن يكون في المستقبل."
                )

            leave_type = self.env['hr.leave.type'].browse ( 1 ).exists ()

            if not leave_type :
                raise UserError (
                    "نوع الإجازة بالرقم ID = 1 (Paid Time Off) غير موجود."
                )

            allocation = Allocation.create ( {
                'name' : f'Accrual Allocation - {employee.name}' ,
                'employee_id' : employee.id ,
                'holiday_status_id' : leave_type.id ,
                'allocation_type' : 'accrual' ,
                'accrual_plan_id' : contract.leave_accrual_plan_id.id ,
                'date_from' : start_date ,
                'number_of_days' : 0.0 ,
            } )

            allocation.update (
                allocation._get_initialize_accrual_plan_values ( start_date )
            )

            allocation._process_accrual_plans ( date_to=today )

            allocation.invalidate_recordset ( [
                'number_of_days' ,
                'number_of_days_display' ,
                'number_of_hours_display' ,
                'nextcall' ,
                'lastcall' ,
            ] )

            if allocation.state == 'confirm' :
                allocation.action_approve ()

            if allocation.state == 'validate1' :
                allocation.action_validate ()

            if allocation.state != 'validate' :
                raise UserError (
                    f"لم يتم اعتماد مخصصات الإجازة للموظف {employee.name}. "
                    f"الحالة الحالية: {allocation.state}"
                )

            # تصفير رصيد الإجازات المستخدمة بعد نجاح العملية
            employee.write ( {
                'used_vacance_days' : 0.0 ,
            } )

            allocation.invalidate_recordset ()

            employee.invalidate_recordset ( [
                'old_vacance_days' ,
                'allocation_display' ,
                'vacance_days' ,
                'reversed_vacance_days' ,
                'used_vacance_days' ,
                'active_vacances' ,
            ] )

        return True

    # def action_create_leave_allocation(self) :
    #     Allocation = self.env['hr.leave.allocation']
    #     today = fields.Date.context_today ( self )
    #
    #     for employee in self :
    #         if employee.leave_allocation_count > 0 :
    #             raise UserError (
    #                 f"تم إنشاء مخصصات الإجازة للموظف {employee.name} بالفعل."
    #             )
    #
    #         # contract = employee.contract_id
    #         contract = employee.env['hr.contract'].search ( [
    #             ('employee_id' , '=' , employee.id) ,
    #             ('state' , '=' , 'open') ,
    #             '|' ,
    #             ('date_end' , '=' , False) ,
    #             ('date_end' , '>=' , fields.Date.today ()) ,
    #         ] , limit=1 , order='date_start desc' )
    #
    #         if not contract :
    #             raise UserError ( _ (
    #                 'لا يوجد عقد حالي وساري للموظف %s.'
    #             ) % employee.name )
    #         # if not contract :
    #         #     raise UserError ( "لا يوجد عقد مرتبط بالموظف." )
    #
    #         if not contract.leave_accrual_plan_id :
    #             raise UserError ( "يجب تحديد خطة استحقاق الإجازة في العقد." )
    #
    #         start_date = employee.resumption_work_after_leave
    #         if not start_date :
    #             raise UserError ( "يجب تحديد تاريخ استلام العمل بعد الإجازة." )
    #
    #         if start_date > today :
    #             raise UserError (
    #                 "تاريخ استلام العمل بعد الإجازة لا يمكن أن يكون في المستقبل."
    #             )
    #
    #         leave_type = self.env['hr.leave.type'].browse ( 1 ).exists ()
    #         if not leave_type :
    #             raise UserError (
    #                 "نوع الإجازة بالرقم ID = 1 (Paid Time Off) غير موجود."
    #             )
    #
    #         allocation = Allocation.create ( {
    #             'name' : f'Accrual Allocation - {employee.name}' ,
    #             'employee_id' : employee.id ,
    #             'holiday_status_id' : leave_type.id ,
    #             'allocation_type' : 'accrual' ,
    #             'accrual_plan_id' : contract.leave_accrual_plan_id.id ,
    #             'date_from' : start_date ,
    #             'number_of_days' : 0.0 ,
    #             # 'allocation_days' : 0.0 ,
    #         } )
    #
    #         allocation.update (
    #             allocation._get_initialize_accrual_plan_values ( start_date )
    #         )
    #
    #         allocation._process_accrual_plans ( date_to=today )
    #
    #         allocation.invalidate_recordset ( [
    #             'number_of_days' ,
    #             'number_of_days_display' ,
    #             'number_of_hours_display' ,
    #             'nextcall' ,
    #             'lastcall' ,
    #         ] )
    #
    #         if allocation.state == 'confirm' :
    #             allocation.action_approve ()
    #
    #         if allocation.state == 'validate1' :
    #             allocation.action_validate ()
    #
    #         if allocation.state != 'validate' :
    #             raise UserError (
    #                 f"لم يتم اعتماد مخصصات الإجازة للموظف {employee.name}. "
    #                 f"الحالة الحالية: {allocation.state}"
    #             )
    #
    #         allocation.invalidate_recordset ()
    #
    #         employee.invalidate_recordset ( [
    #             'old_vacance_days' ,
    #             'allocation_display' ,
    #             'vacance_days' ,
    #             'reversed_vacance_days' ,
    #             'used_vacance_days' ,
    #             'active_vacances' ,
    #         ] )
    #
    #
    #     return {
    #         'type' : 'ir.actions.act_window' ,
    #         'name' : '💼استلام العمل بعد الإجازة' ,
    #         'res_model' : 'leave.reset.wizard' ,
    #         'view_mode' : 'form' ,
    #         'view_id' : self.env.ref (
    #             'kbi_custom.view_leave_reset_wizard_form'
    #         ).id ,
    #         'target' : 'new' ,
    #         'context' : {
    #             'default_employee_ids' : [(6 , 0 , self.ids)] ,
    #         } ,
    #     }
    # return True
    # {
    #     'type' : 'ir.actions.act_window' ,
    #     'name' : 'Leave Allocations' ,
    #     'res_model' : 'hr.leave.allocation' ,
    #     'view_mode' : 'list,form' ,
    #     'domain' : [('id' , 'in' , allocations.ids)] ,
    #     'target' : 'current' ,
    # }

    # @api.depends ( 'coach_id' )
    # def _compute_request_employee_manager(self) :
    #     for employee in self :
    #         employee.request_employee_manager = False
    #         employee.parent_id = False

    #         if employee.coach_id and employee.coach_id.id :
    #             employee.request_employee_manager = employee.coach_id.id
    #             employee.parent_id = employee.coach_id.id

    def action_open_employee_leave_wizard(self) :
        self.ensure_one ()

        return {
            'type' : 'ir.actions.act_window' ,
            'name' : 'Create Leave' ,
            'res_model' : 'employee.leave.wizard' ,
            'view_mode' : 'form' ,
            'view_id' : self.env.ref (
                'kbi_custom.view_employee_leave_wizard_form'
            ).id ,
            'target' : 'new' ,
            'context' : {
                'default_employee_id' : self.id ,
            } ,
        }

    # @api.depends ( 'employee_id' )
    def _compute_employee_counts(self) :
        Loan = self.env['hr.salary.attachment']
        payslip = self.env['hr.payslip']

        for employee in self :
            # Loans
            employee.loans_count = Loan.search_count ( [
                ('employee_ids' , 'in' , employee.id) ,
            ] )
            # ==========payslip
            employee.payslips_count = payslip.search_count ( [
                ('employee_id' , '=' , employee.id) ,

            ] )

    ###get allocation number ##
    # @api.depends ( "leave_allocation_ids" )
    def _compute_leave_allocation_count(self) :
        for employee in self :
            employee.leave_allocation_count = self.env[
                "hr.leave.allocation"
            ].search_count ( [
                ("employee_id" , "=" , employee.id) ,
            ] )

    # get employee  vacances allocations
    def action_list_leaves(self) :
        self.ensure_one ()

        return {
            "name" : _ ( "Leave Allocations" ) ,
            "type" : "ir.actions.act_window" ,
            "res_model" : "hr.leave.allocation" ,
            "view_mode" : "list,form" ,
            "domain" : [
                ("employee_id" , "=" , self.id) ,
            ] ,
            "context" : {
                "default_employee_id" : self.id ,
                # "search_default_employee_id" : self.id ,
            } ,
        }

    # get number of days for leaves active
    @api.depends ()
    def _compute_total_leave_duration(self) :
        today = fields.Date.today ()

        for employee in self :
            leaves = self.env["hr.leave"].search ( [
                ("employee_id" , "=" , employee.id) ,
                ("state" , "=" , "validate") ,
                ("requested_date_from" , "<=" , today) ,
                ("request_date_to" , ">=" , today) ,
            ] )

            employee.total_leave_duration = sum (
                leaves.mapped ( "number_of_days" )
            )

    def _create_recruitment_interviewers(self) :
        return True

    def _remove_recruitment_interviewers(self) :
        return True

    ##### retrive employee loans####
    def action_view_employee_loans(self) :
        self.ensure_one ()

        return {
            'type' : 'ir.actions.act_window' ,
            'name' : 'Employee Loans' ,
            'res_model' : 'hr.salary.attachment' ,
            'view_mode' : 'list,form' ,
            'domain' : [
                ('employee_ids' , 'in' , self.id) ,
            ] ,
            'context' : {
                'default_employee_ids' : self.id ,
            } ,
        }

    ##### retrive employee payslip####
    def action_view_employee_payslip(self) :
        self.ensure_one ()

        return {
            'type' : 'ir.actions.act_window' ,
            'name' : 'Employee Payslips' ,
            'res_model' : 'hr.payslip' ,
            'view_mode' : 'list,form' ,
            'domain' : [
                ('employee_id' , '=' , self.id) ,
            ] ,
            'context' : {
                'default_employee_id' : self.id ,
            } ,
        }

    def action_open_employee_leaves(self) :
        self.ensure_one ()

        tree_view = self.env.ref ( "hr_holidays.hr_leave_view_tree" )
        form_view = self.env.ref ( "hr_holidays.hr_leave_view_form" , raise_if_not_found=False )

        views = [(tree_view.id , "list")]
        if form_view :
            views.append ( (form_view.id , "form") )

        return {
            "type" : "ir.actions.act_window" ,
            "name" : "Time Off" ,
            "res_model" : "hr.leave" ,
            "view_mode" : "list,form" ,
            "views" : views ,
            "domain" : [("employee_id" , "=" , self.id)] ,
            "context" : {
                "default_employee_id" : self.id ,
            } ,
            "target" : "current" ,
        }

    @api.onchange ( 'start_working_date' )
    def _onchange_start_working_date(self) :
        if not self.resumption_work_after_leave :
            self.resumption_work_after_leave = self.start_working_date

    ### calculate leave days  then edit if there is a leave ###

    @api.depends (
        'resumption_work_after_leave' ,
        'old_vacance_days' ,
        'allocation_display' ,
        'start_working_date' ,
    )
    def _compute_employee_vacance_days(self) :
        today = fields.Date.today ()
        Allocation = self.env['hr.leave.allocation']
        Leave = self.env['hr.leave']

        for rec in self :
            rec.vacance_days = 0.0
            rec.reversed_vacance_days = 0.0
            rec.used_vacance_days = 0.0
            rec.active_vacances = 0

            # الإجازات الحالية والمستقبلية لاحتساب العدد المعروض
            leaves = Leave.search ( [
                ('employee_id' , '=' , rec.id) ,
                ('state' , '=' , 'validate') ,
                '|' ,
                ('request_date_to' , '>=' , today) ,
                ('request_date_from' , '>=' , today) ,
            ] )

            rec.active_vacances = len ( leaves )

            # جميع الإجازات المدفوعة وغير المدفوعة المعتمدة، بما فيها السابقة
            all_employee_leaves = Leave.search ( [
                ('employee_id' , '=' , rec.id) ,
                ('state' , '=' , 'validate') ,
                ('holiday_status_id' , 'in' , [1 , 4]) ,
                ('date_from' , '!=' , False) ,
                ('date_to' , '!=' , False) ,
            ] )

            # حساب الأيام التقويمية شاملًا البداية والنهاية
            used_days = 0.0

            for leave in all_employee_leaves :
                start_date = fields.Date.to_date ( leave.date_from )
                end_date = fields.Date.to_date ( leave.date_to )

                if start_date and end_date and end_date >= start_date :
                    used_days += (end_date - start_date).days + 1

            rec.used_vacance_days = used_days

            # جميع التخصيصات المعتمدة للإجازة المدفوعة فقط
            allocations = Allocation.search ( [
                ('employee_id' , '=' , rec.id) ,
                ('holiday_status_id' , '=' , 1) ,
                ('state' , '=' , 'validate') ,
            ] )

            allocation_days = sum (
                allocations.mapped ( 'number_of_days' )
            )

            # إجمالي الرصيد = التخصيصات المعتمدة + الرصيد القديم
            total_days = (
                    float ( allocation_days or 0.0 )
                    + float ( rec.old_vacance_days or 0.0 )
            )

            rec.vacance_days = total_days

            # الرصيد المتبقي بعد خصم جميع الإجازات المدفوعة وغير المدفوعة
            rec.reversed_vacance_days = (
                    total_days - rec.used_vacance_days
            )

    # def _compute_employee_vacance_days(self) :
    #     today = fields.Date.today ()
    #     Allocation = self.env['hr.leave.allocation']
    #     Leave = self.env['hr.leave']
    #
    #     for rec in self :
    #         rec.vacance_days = 0.0
    #         rec.reversed_vacance_days = 0.0
    #         rec.used_vacance_days = 0.0
    #         rec.active_vacances = 0
    #
    #         leaves = Leave.search ( [
    #             ('employee_id' , '=' , rec.id) ,
    #             ('state' , '=' , 'validate') ,
    #             '|' ,
    #             ('request_date_to' , '>=' , today) ,
    #             ('request_date_from' , '>=' , today) ,
    #         ] )
    #
    #         rec.active_vacances = len ( leaves )
    #
    #         for leave in leaves :
    #             if leave.request_date_from and leave.request_date_to :
    #                 rec.used_vacance_days += (
    #                                                  leave.request_date_to - leave.request_date_from
    #                                          ).days + 1
    #
    #         allocations = Allocation.search ( [
    #             ('employee_id' , '=' , rec.id) ,
    #             ('holiday_status_id' , '=' , 1) ,
    #             ('state' , '=' , 'validate') ,
    #         ] , limit=1 )
    #
    #         # لا يوجد تخصيص معتمد، أو توجد إجازة حالية/مستقبلية
    #         if not allocations or leaves :
    #             rec.vacance_days = 0.0
    #             # rec.old_vacance_days = 0.0
    #             rec.reversed_vacance_days = 0.0
    #             continue
    #
    #         if rec.start_working_date :
    #             rec.vacance_days = (
    #                     float ( rec.allocation_display or 0.0 )
    #                     + float ( rec.old_vacance_days or 0.0 )
    #             )
    #             rec.reversed_vacance_days = (
    #                     rec.vacance_days - rec.used_vacance_days
    #             )

    # @api.depends ( 'resumption_work_after_leave' , 'country_id' )
    # def _compute_employee_vacance_days(self) :
    #     today = fields.Date.today ()
    #
    #     for rec in self :
    #         rec.vacance_days = 0
    #
    #         leaves = self.env['hr.leave'].search ( [
    #             ('employee_id' , '=' , rec.id) ,
    #             ('state' , '=' , 'validate') ,
    #             '|' ,
    #             ('request_date_to' , '>=' , today) ,
    #             ('request_date_from' , '>=' , today) ,
    #         ] )
    #
    #         # عدد الإجازات الحالية
    #         rec.active_vacances = len ( leaves )
    #
    #         for leave in leaves :
    #             if leave.request_date_from and leave.request_date_to :
    #                 days = (
    #                                leave.request_date_to - leave.request_date_from
    #                        ).days + 1
    #
    #                 rec.used_vacance_days += days
    #
    #         # if not rec.resumption_work_after_leave :
    #         #     continue
    #
    #         if rec.start_working_date :
    #             rec.vacance_days = (float ( rec.allocation_display or 0.0 ) + rec.old_vacance_days)
    #             rec.reversed_vacance_days = (rec.vacance_days - rec.used_vacance_days)

    #     delta_vacance = relativedelta ( today , rec.start_working_date )

    # # delta_vacance = relativedelta ( today , rec.start_working_date )
    # # delta = relativedelta ( today , rec.start_working_date )
    # delta = relativedelta ( today , rec.resumption_work_after_leave )
    # months_of_service = delta.years * 12 + delta.months

    # # الموظف سعودي
    # if rec.country_id.code == 'SA' :
    #     annual_days = 21 if delta.years < 5 else 30

    # # الموظف غير سعودي
    # else :
    #     annual_days = 21 if delta.years < 2 else 30

    # if rec.resumption_work_after_leave and rec.resumption_work_after_leave >= fields.Date.from_string (
    #         '2026-07-30' ) :
    #     rec.old_vacance_days = 0

    # else :
    #     continue
    # الرصيد المستحق حتى اليوم
    # rec.vacance_days = (months_of_service * (annual_days / 12)) + rec.old_vacance_days
    # rec.reversed_vacance_days = rec.vacance_days - rec.used_vacance_days

    @api.depends ( 'contract_ids.date_start' )
    def _compute_start_working_date(self) :
        for rec in self :
            if rec.contract_ids :
                first_contract = rec.contract_ids.sorted ( key=lambda c : c.date_start )[0]
                rec.start_working_date = first_contract.date_start
            else :
                rec.start_working_date = False

    @api.depends ( 'contract_id' )
    def get_employee_wage(self) :
        for rec in self :
            rec.wage = rec.contract_id.wage if rec.contract_id else 0.0
            # rec.housing_allowance = rec.contract_id.l10n_sa_housing_allowance if rec.contract_id else 0.0اً
            # rec.other_allowance = rec.contract_id.l10n_sa_other_allowances if rec.contract_id else 0.0

    class Recruiter ( models.Model ) :
        _inherit = 'hr.job'
        recruiter_id = fields.Many2one ( 'hr.employee' , string="Recruiter" , readonly=False )
        interviewer_ids = fields.Many2many ( 'hr.employee' , string="Interviewers" , readonly=False ,
                                             domain=lambda self : [
                                                 ('id' , 'in' , self.env['hr.employee'].sudo ().search ( [] ).ids)] )

    # class Recruiter ( models.Model ) :
    #     _inherit = 'hr.employee'
    #
    #     def _create_recruitment_interviewers(self) :
    #         return True
    #
    #     def _remove_recruitment_interviewers(self) :
    #         return True


################## HR ATTACHMENTS###################
class HrAttachement ( models.Model ) :
    _inherit = 'hr.salary.attachment'
    monthly_amount = fields.Monetary (
        string="Amount" ,
        required=True ,  # الحقل إجباري
        readonly=False ,  # يمكن تعديله
        store=True ,  # يُخزن في قاعدة البيانات
        index=True ,  # يتم فهرسته
        copy=True ,  # يتم نسخه عند نسخ السجل
        tracking=True ,  # تتبع التغييرات
        currency_field='currency_id' )


class ResPartner ( models.Model ) :
    _inherit = 'res.partner'
    city_id = fields.Many2one ( comodel_name='res.country.state.city' , string='City' )
    analytic_account_id = fields.Many2one ( 'account.analytic.account' , related="employee_ids.analytic_account_id" ,
                                            string='الحساب التحليلي' , readonly=True ,
                                            placeholder="Enter Analytic Account for employee" )
    building_no = fields.Char ( string="رقم المبنى" , size=4 )
    key_information = fields.Boolean ( string="المعلومات الرئيسية" , default=False ,
                                       help="عند تفعيل هذا الحقل يتم عرض المعلومات الرئيسية الخاصة بجهة الاتصال الحالية." )
    call_information = fields.Boolean ( string="معلومات الإتصال " , default=False ,
                                        help="عند تفعيل هذا الحقل يتم عرض معلومات الإتصال الخاصة بجهة الاتصال الحالية." )
    history_information = fields.Boolean ( string=" عقود  العميل " , default=False ,
                                           help="عند تفعيل هذا الحقل يتم عرض معلومات العقود الخاصة بجهة الاتصال الحالية." )
    additional_information = fields.Boolean ( string="المعلومات الفرعية" , default=True ,
                                              help="عند تفعيل هذا الحقل يتم عرض المعلومات الفرعية او الغير أساسسية الخاصة بجهة الاتصال الحالية." )

    zip = fields.Char ( string="الرمز البريدي" , size=5 , readonly=False )
    district2 = fields.Char ( string="الحي" , size=10 , readonly=False )
    identification_number = fields.Char ( string="Identification_number" , store=True , readonly=False )
    additional_no = fields.Char ( string="الرقم الإضافي" , size=4 , readonly=False )
    political_kyan = fields.Selection ( [
        ('a' , 'شركة ذات مسؤلية محدودة') ,
        ('aa' , 'شركة ذات مسؤلية محدودة أجنبية') ,
        ('b' , 'شركة ذات مسؤلية محدودة مختلطة') ,
        ('bbb' , 'شركة مساهمة') ,
        ('bb' , 'مؤسسة فردية')] , string="الكـــــيان القـــــانونـي" , store=True )

    national_address = fields.Char ( string="العنوان الوطني " , compute="_compute_national_address" , readonly=False )
    nationality = fields.Char ( "Nationality" )
    leadline = fields.Char ( "الرقم الأرضي" , required=True , store=True ,
                             placeholder="أدخل الرقم الأرضي الخاص بالشركة " )
    email = fields.Char ( "Main Email" , required=True , store=True )
    another_email = fields.Char ( "Another Email" , store=True )
    real_company_name = fields.Char ( string="أسم الشركة لتقرير التسعير" , readonly=False , store=True )
    agreement_id = fields.Many2one ( 'kbi.sale.agreement' , string='Agreements' )
    nationality = fields.Char ( "Nationality" )
    manager_team = fields.Many2one ( comodel_name="res.users" , string='Manager' ,
                                     related="x_studio_related_field_7pm_1j7mp6p7k" , store=True , readonly=False )
    is_broker = fields.Boolean ( string='Broker' )
    ref = fields.Char ( string=_ ( "1 Audit No" ) , store=True , index=True )
    name_english = fields.Char ( string="English name" , readonly=False , store=True )
    partner_vat_placeholder = fields.Char ( string="Vat Number" , related="vat" , readonly=False )
    number_700 = fields.Char ( string="700 Number" , readonly=False )
    identification_number = fields.Char ( string="Identification_number" , store=True , readonly=False )
    manager_name = fields.Many2one ( string="Manager" , comodel_name='res.users' ,
                                     store=True , readonly=False )
    financial_manager_name = fields.Char ( string="Financial Manager" , store=True , readonly=False )
    company_main_location = fields.Char ( string="المقر الرئيسي للشركة" , store=True , readonly=False )
    last_auditor = fields.Char ( string="اسم المراجع  السابق" , store=True , readonly=False )
    manager_id = fields.Integer ( string="Manager Id" , store=True , readonly=False )
    # cr_number_sale = fields.Char ( related="sale_order_ids.cr_number_sale" , string="Commercial number" ,
    # readonly=False , store=True )
    cr_number_sale = fields.Char ( string="Commercial number" , compute="_compute_cr_number_sale" , readonly=False ,
                                   store=True )
    property_account_payable_id = fields.Many2one ( comodel_name="account.account" ,
                                                    domain=[('code' , '=' , '21011001')] , store=True , readonly=False ,
                                                    string='Account Payable' ,
                                                    default=lambda self : self.env['account.account'].search (
                                                        [('code' , '=' , '21011001')] , limit=1 ).id )
    attachment_ids = fields.Many2many ( 'ir.attachment' , string='Attachments' , compute='_compute_attachments' ,
                                        store=False )
    fax_number = fields.Char ( string='أسم الشخص للتواصل' , readonly=False , required=False )
    all_sale_order_count = fields.Integer ( string='Sale Order Count' )

    # @api.depends('building_no', 'street', 'city', 'zip', 'additional_no')
    @api.depends ( 'l10n_sa_edi_building_number' , 'street' , 'city' , 'zip' , 'additional_no' )
    def _compute_national_address(self) :
        for rec in self :
            parts = []

            if rec.building_no :
                parts.append ( str ( rec.l10n_sa_edi_building_number ) )

            if rec.street :
                parts.append ( str ( rec.street ) )

            if rec.district2 :
                parts.append ( str ( rec.district2 ) )

            if rec.city :
                parts.append ( str ( rec.city ) )

            if rec.zip and rec.additional_no :
                parts.append ( f"{rec.zip}-{rec.additional_no}" )
            elif rec.zip :
                parts.append ( str ( rec.zip ) )

            rec.national_address = "، ".join ( parts )

    # @api.onchange ( 'name' , 'cr_number_sale' , 'name_english' )
    # def _onchange_unique_fields(self) :

    # if self.name and self.name.strip () :

    # name = self.name.strip ()

    # existing = self.env['res.partner'].search ( [
    # ('name' , '=' , name) ,
    # ('id' , '!=' , self._origin.id)
    # ] , limit=1 )

    # if existing :
    #    raise ValidationError ( "❌ الاسم مستخدم بالفعل" )

    # CR check
    # if self.cr_number_sale :
    # cr = self.cr_number_sale.strip ()

    # existing = self.env['res.partner'].search ( [
    # ('cr_number_sale' , '=' , cr) ,
    # ('id' , '!=' , self._origin.id)
    # ] , limit=1 )

    # if existing :
    # raise ValidationError ( "❌ رقم السجل التجاري مستخدم بالفعل" )

    # English name check
    # if self.name_english :
    # en = self.name_english.strip ()

    # existing = self.env['res.partner'].search ( [
    # ('name_english' , '=' , en) ,
    # ('id' , '!=' , self._origin.id)
    # ] , limit=1 )

    # if existing :
    # raise ValidationError ( "❌ الاسم الإنجليزي مستخدم بالفعل" )

    @api.onchange ( 'employee_ids' )
    def _onchange_name_lock(self) :
        for rec in self :
            if rec.employee_ids :
                # لو Many2one
                rec.identification_number = rec.employee_ids.identification_id or False

                # لو عايز تفعل الفلاج
                rec.employee = True

    def name_get(self) :
        res = []
        for rec in self :
            name = rec.name or ''

            # if rec.vat  or :
            # name += f' | VAT: {rec.vat}'

            # if rec.identification_number :
            # name += f' | ID: {rec.identification_number}'

            res.append ( (rec.id , name) )

        return res

    @api.model
    def name_search(self , name='' , args=None , operator='ilike' , limit=100) :
        args = args or []

        domain = args

        if name :
            domain = ['|' , '|' ,
                      ('name' , operator , name) ,
                      ('vat' , operator , name) ,
                      ('identification_number' , operator , name) ,
                      ] + args

        return self.search ( domain , limit=limit ).name_get ()

    @api.onchange ( 'name' )
    def _onchange_name_lock(self) :
        for rec in self :
            # لو الاسم موجود واتغير والمستخدم مش سوبر أدمن
            if rec.id and rec.name and rec._origin.name != rec.name :
                if not rec.env.user.has_group ( 'base.group_system' ) :
                    # ارجع الاسم القديم
                    rec.name = rec._origin.name
                    # رسالة تحذيرية
                    return {
                        'warning' : {
                            'title' : "تغيير غير مسموح" ,
                            'message' : "لا يجوز تغيير اسم العميل، الصلاحية موجودة مع أ/ ناصر عوض"}}

                # else:
                # continue

    def write(self , vals) :
        if 'name' in vals :
            for rec in self :
                if rec.name and rec.name != vals['name'] and not self.env.user.has_group ( 'base.group_system' ) :
                    raise UserError ( "لا يجوز تغيير اسم العميل، الصلاحية موجودة مع أ/ ناصر عوض" )
        return super ().write ( vals )

    @api.onchange ( 'sale_order_count' )
    def _onchange_sale_order_count(self) :
        for rec in self :
            rec.all_sale_order_count = rec.sale_order_count

    def action_copy_sale_order_count(self) :
        """
        دالة يتم استدعائها عند الضغط على الزر
        لنسخ قيمة sale_order_count لكل سجل مختار
        """
        for rec in self :  # self = السجلات المختارة
            rec.all_sale_order_count = rec.sale_order_count

    def _compute_attachments(self) :
        for rec in self :
            rec.attachment_ids = self.env['ir.attachment'].search ( [
                ('res_model' , '=' , 'res.partner') ,
                ('res_id' , '=' , rec.id)
            ] )

    @api.depends ( 'sale_order_ids' )
    def _compute_cr_number_sale(self) :
        for partner in self :
            partner.cr_number_sale = partner.sale_order_ids[-1].cr_number_sale if partner.sale_order_ids else False

    @api.constrains ( 'number_700' , 'cr_number_sale' , 'company_type' )
    def _check_numbers(self) :
        pattern_700 = r'^7\d*$'
        pattern_cr = r'^\d+$'

        allowed_user_ids = [2 , 394 , 18]
        admin_group = self.env.ref ( 'base.group_system' )  # مجموعة الـ Admin

        for rec in self :
            # إذا المستخدم الحالي Admin → تخطى التحقق
            if self.env.user in admin_group.users :
                continue

            # إذا المستخدم الحالي غير مسموح له
            user_not_allowed = self.env.user.id not in allowed_user_ids
            # ===== phone_customer_contact =====
            if rec.company_type != 'person' and user_not_allowed :
                if not rec.phone and rec.fax_number :
                    raise ValidationError ( "حقل Phone + Contact_name مطلوب لغير الأشخاص وغير المسؤولين." )

            # ===== number_700 =====
            if rec.company_type != 'person' and user_not_allowed :
                if not rec.number_700 :
                    raise ValidationError ( "حقل Number 700 مطلوب لغير الأشخاص وغير المسؤولين." )
                if not re.match ( pattern_700 , rec.number_700 ) :
                    raise ValidationError ( "Number 700 must start with 7 and contain numbers only." )

            # ===== cr_number_sale =====
            if rec.company_type != 'person' and user_not_allowed :
                if not rec.cr_number_sale :
                    continue
                # raise ValidationError("حقل CR Number Sale مطلوب لغير الأشخاص وغير المسؤولين.")
            # if not re.match(pattern_cr, rec.cr_number_sale):
            # raise ValidationError("CR Number Sale must contain numbers only.")

    @api.depends ( 'manager_id' )
    def _compute_manager_name(self) :
        for rec in self :
            rec.manager_name = rec.manager_id if rec.manager_id else False

    def action_merge_specific_duplicates(self) :
        """
        دمج كل الشركاء المكررة بناءً على الاسم فقط.
        السجل الأول يصبح الرئيسي، والباقي يتم دمجهم فيه.
        """
        # الحصول على الأسماء المكررة
        self._cr.execute ( """
            SELECT name
            FROM res_partner
            WHERE active=TRUE
            GROUP BY name
            HAVING COUNT(*) > 1
        """ )
        duplicate_names = [row[0] for row in self._cr.fetchall ()]
        if not duplicate_names :
            return {'type' : 'ir.actions.act_window_close'}

        for name in duplicate_names :
            # جميع الشركاء بنفس الاسم
            partners = self.env['res.partner'].search ( [('name' , '=' , name) , ('active' , '=' , True)] )
            main_partner = partners[0]  # السجل الرئيسي
            for dup in partners[1 :] :
                # تحديث كل المراجع على السجل الرئيسي
                self.env['account.move'].search ( [('partner_id' , '=' , dup.id)] ).write (
                    {'partner_id' : main_partner.id} )
                self.env['sale.order'].search ( [('partner_id' , '=' , dup.id)] ).write (
                    {'partner_id' : main_partner.id} )
                self.env['purchase.order'].search ( [('partner_id' , '=' , dup.id)] ).write (
                    {'partner_id' : main_partner.id} )
                # نقل الـ child partners إذا وجدت
                dup.child_ids.write ( {'parent_id' : main_partner.id} )
                # حذف السجل المكرر
                dup.unlink ()

        return {'type' : 'ir.actions.act_window_close'}


### approval request ###
class ApprovalRequest ( models.Model ) :
    _inherit = 'approval.request'

    # Approval workflow: manager -> HR -> final
    approval_stage = fields.Selection (
        [('manager', 'Manager Approval'), ('hr', 'HR Approval'), ('done', 'Completed')],
        string='Approval Stage', default='manager', copy=False, tracking=True,
    )
    final_action_done = fields.Boolean (string='Final Action Done', default=False, copy=False)

    # Used only for category 12 (postpone an existing loan). HR must select
    # the exact open attachment and enter the new deduction start date.
    loan_attachment_to_delay_id = fields.Many2one (
        'hr.salary.attachment', string='Loan to Postpone', copy=False,
        domain="[('employee_ids', 'in', [request_owner_employee_id])]",
    )
    loan_postpone_date = fields.Date (string='New Deduction Start Date', copy=False)

    request_owner_identification_id = fields.Char ( string="Employee Identification ID" ,
                                                    related="request_owner_employee_id.identification_id" , store=True ,
                                                    readonly=True , )
    not_reach_loan_higher_level = fields.Boolean ( "لم يتجاوز الحـد الأعلي" ,
                                                   help="(المرتب الشهريx3) الموظف لم يتجاوز الحد الأعلي للسلفة" ,
                                                   Tracking=True , store=True );
    not_reach_release_month_level = fields.Boolean ( "عدد الأشهر في عقد الموظف كافي لسداد السلفة" ,
                                                     help="باقي عدد الأشهر في العقد الساري للموظف كافي لسداد السلفة " ,
                                                     compute="_compute_salary_attachment_totals" );
    loan_below_ten_thouthand = fields.Boolean ( "السلفة لم تتجاوز 10000 ريال سعودي" ,
                                                help="السلفة لم تتجاوز 10000 ريال سعودي تتطلب موافقة المدير المباشر فقط أكثر من ذلك تتطلب موافقة شئون العاملين" ,
                                                Tracking=True , store=True );
    emp_months_release = fields.Float ( string="باقي أشهر العقد الساري " , compute="_compute_salary_attachment_totals" ,
                                        Tracking=True , digits=(16 , 2) , )
    distribute_loan_on_emr = fields.Float ( string="قسمة السلفة علي باقي اشهر عقد  الموظف " ,
                                            compute="_compute_salary_attachment_totals" , digits=(16 , 2) , )
    request_owner_starting_working_date = fields.Date ( string="Starting Working Date" ,
                                                        related="request_owner_employee_id.start_working_date" ,
                                                        store=True , readonly=True , )
    loan_months = fields.Integer ( string="Loan Duration (Months)" , compute="_compute_loan_details" , store=True , )

    monthly_deduction = fields.Float ( string="Monthly Deduction" , compute="_compute_loan_details" , store=True ,
                                       digits=(16 , 2) , )

    employee_open_loans_amount = fields.Float ( string="Total Outstanding Employee Loans" ,
                                                compute="_compute_employee_open_loans_amount" , digits=(16 , 2) , )

    employee_name = fields.Char ( string='Employee Name' , compute='_compute_employee_details' , store=True , )
    project_code = fields.Char ( string='Code_' , default="" , store=True , )

    identification_id = fields.Char ( string='Identification ID' , compute='_compute_employee_details' , store=True , )

    start_working_date = fields.Date ( string='Start Working Date' , compute='_compute_employee_details' ,
                                       store=True , )

    # فئات طلبات الموافقات التي نعرض لها مرفقات الرواتب
    SALARY_ATTACHMENT_CATEGORY_IDS = (10 , 12 , 16)

    salary_attachment_ids = fields.Many2many (
        comodel_name="hr.salary.attachment" ,
        string="Salary Attachments" ,
        compute="_compute_salary_attachments" ,
        readonly=True , )

    salary_attachments_total_amount = fields.Float (
        string="إجمالي المبالغ" ,
        compute="_compute_salary_attachment_totals" ,
        readonly=True , )

    salary_attachments_monthly_amount = fields.Float (
        string="إجمالي الخصم الشهري" ,
        compute="_compute_salary_attachment_totals" ,
        readonly=True , )

    salary_attachments_paid_amount = fields.Float (
        string="إجمالي المدفوع" ,
        compute="_compute_salary_attachment_totals" ,
        readonly=True , )

    salary_attachments_remaining_amount = fields.Float (
        string="إجمالي المتبقي" ,
        compute="_compute_salary_attachment_totals" ,
        readonly=True , )

    @api.depends (
        "request_owner_employee_id" ,
        "category_id" ,
    )
    def _compute_salary_attachments(self) :
        Attachment = self.env["hr.salary.attachment"]

        for request in self :
            attachments = Attachment.browse ()

            if (
                    request.request_owner_employee_id
                    and request.category_id
                    and request.category_id.id
                    in self.SALARY_ATTACHMENT_CATEGORY_IDS
            ) :
                attachments = Attachment.search ( [
                    (
                        "employee_ids" ,
                        "in" ,
                        request.request_owner_employee_id.id ,
                    ) ,
                ] )

            request.salary_attachment_ids = attachments

    @api.depends (
        'request_owner_employee_id' ,
        'request_owner_employee_id.name' ,
        'request_owner_employee_id.identification_id' ,
        'request_owner_employee_id.start_working_date' , )
    def _compute_employee_details(self) :
        for record in self :
            employee = record.request_owner_employee_id[:1]

            record.employee_name = employee.name if employee else False
            record.identification_id = employee.identification_id if employee else False
            record.start_working_date = employee.start_working_date if employee else False

    # ------------------------------------------------------------------
    # Approval workflow helpers
    # ------------------------------------------------------------------
    def _approval_manager_user(self):
        self.ensure_one()
        employee = self.request_owner_employee_id
        if not employee:
            raise UserError(_("Request owner employee is missing."))
        manager = employee.parent_id
        if not manager or not manager.user_id:
            raise UserError(_("The employee's direct manager has no linked system user."))
        return manager.user_id

    def _approval_hr_group(self):
        group = self.env.ref('hr.group_hr_user', raise_if_not_found=False)
        if not group:
            raise UserError(_("The HR user group (hr.group_hr_user) was not found."))
        users = group.users.filtered(lambda user: user.active)
        if not users:
            raise UserError(_("There are no active users in the HR group."))
        return users

    def _approval_get_or_create_approver(self, user, status='pending', sequence=1):
        self.ensure_one()
        Approver = self.env['approval.approver']
        approver = self.approver_ids.filtered(lambda line: line.user_id == user)[:1]
        vals = {'required': True, 'status': status}
        if approver:
            approver.write(vals)
            return approver
        vals.update({
            'request_id': self.id,
            'user_id': user.id,
            'sequence': sequence,
        })
        return Approver.create(vals)

    def _approval_notify_users(self, users, title, body):
        self.ensure_one()
        users = users.filtered(lambda user: user.active)
        partners = users.mapped('partner_id')
        if partners:
            self.message_subscribe(partner_ids=partners.ids)
            self.message_post(
                body=body, partner_ids=partners.ids,
                message_type='notification', subtype_xmlid='mail.mt_note',
            )
        for user in users:
            self.activity_schedule(
                'mail.mail_activity_data_todo', user_id=user.id,
                summary=title, note=body,
            )

    def _approval_set_all_required_approved(self):
        self.ensure_one()
        pending = self.approver_ids.filtered(
            lambda line: line.required and line.status not in ('approved', 'refused', 'cancel')
        )
        if pending:
            pending.write({'status': 'approved'})

    def _approval_finish(self):
        self.ensure_one()
        if self.final_action_done:
            raise UserError(_("The final approval action has already been completed."))

        category_id = self.category_id.id if self.category_id else False
        if category_id == 10:
            self._create_loan_salary_attachment()
        elif category_id == 12:
            self._postpone_existing_loan_attachment()
        elif category_id == 16:
            self._create_approved_employee_leave()
        else:
            raise UserError(_("This approval category is not configured for this workflow."))

        self._approval_set_all_required_approved()
        self.write({'approval_stage': 'done', 'final_action_done': True})
        self.message_post(body=_("The request has been finally approved and its HR action was completed."))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Approved'),
                'message': _('The request was finally approved successfully.'),
                'type': 'success', 'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            },
        }

    def _create_loan_salary_attachment(self):
        self.ensure_one()
        employee = self.request_owner_employee_id
        if not employee:
            raise UserError(_("The request owner employee is missing."))
        if not self.amount or self.amount <= 0:
            raise UserError(_("Enter a valid loan amount before HR approval."))
        if not self.date_start or not self.date_end:
            raise UserError(_("Loan start date and end date are required."))
        if not self.monthly_deduction or self.monthly_deduction <= 0:
            raise UserError(_("The monthly deduction must be greater than zero."))

        Attachment = self.env['hr.salary.attachment']
        model_fields = Attachment._fields
        start_date = fields.Date.to_date(self.date_start)
        end_date = fields.Date.to_date(self.date_end)
        vals = {}

        if 'name' in model_fields:
            vals['name'] = self.name or _('Loan - %s') % employee.name
        elif 'description' in model_fields:
            vals['description'] = self.name or _('Loan - %s') % employee.name

        if 'employee_ids' in model_fields:
            vals['employee_ids'] = [(6, 0, [employee.id])]
        elif 'employee_id' in model_fields:
            vals['employee_id'] = employee.id
        else:
            raise UserError(_("The salary attachment model has no employee relation field."))

        for required_field in ('date_start', 'date_end', 'total_amount', 'monthly_amount'):
            if required_field not in model_fields:
                raise UserError(_("The salary attachment model is missing the required field: %s") % required_field)

        vals.update({
            'date_start': start_date,
            'date_end': end_date,
            'total_amount': self.amount,
            'monthly_amount': self.monthly_deduction,
        })

        if 'state' in model_fields and not model_fields['state'].default:
            selection = model_fields['state'].selection
            if callable(selection):
                selection = selection(Attachment)
            if any(key == 'open' for key, _label in (selection or [])):
                vals['state'] = 'open'

        # Do not guess mandatory custom fields (e.g. attachment type).
        missing = []
        for field_name, field in model_fields.items():
            if (
                field.required and field_name not in vals
                and field_name not in ('id', 'display_name', 'create_uid', 'create_date', 'write_uid', 'write_date')
                and not field.compute and not field.related and not field.default
            ):
                missing.append(field_name)
        if missing:
            raise UserError(_(
                "Cannot create the salary attachment. These required fields need values/defaults: %s"
            ) % ', '.join(missing))

        if 'total_amount' not in vals or 'monthly_amount' not in vals:
            raise UserError(_("The salary attachment model must contain total_amount and monthly_amount fields."))
        attachment = Attachment.create(vals)
        self.message_post(body=_("Salary attachment created: %s") % attachment.display_name)
        return attachment

    def _postpone_existing_loan_attachment(self):
        self.ensure_one()
        attachment = self.loan_attachment_to_delay_id
        employee = self.request_owner_employee_id
        new_date = self.loan_postpone_date
        if not employee or not attachment:
            raise UserError(_("Select the employee loan that must be postponed."))
        if employee not in attachment.employee_ids:
            raise UserError(_("The selected salary attachment does not belong to the request owner."))
        if 'state' in attachment._fields and attachment.state != 'open':
            raise UserError(_("Only an open salary attachment can be postponed."))
        if not new_date:
            raise UserError(_("Enter the new deduction start date."))
        date_field = attachment._fields.get('date_start')
        if not date_field or date_field.readonly or date_field.compute or date_field.related:
            raise UserError(_("The salary attachment date_start field is not available for updating."))
        attachment.write({'date_start': new_date})
        self.message_post(body=_("Salary attachment %s postponed to %s.") % (attachment.display_name, new_date))
        return attachment

    def _create_approved_employee_leave(self):
        self.ensure_one()
        employee = self.request_owner_employee_id
        if not employee:
            raise UserError(_("The request owner employee is missing."))
        if not self.date_start or not self.date_end:
            raise UserError(_("Leave start date and end date are required."))
        date_from = fields.Date.to_date(self.date_start)
        date_to = fields.Date.to_date(self.date_end)
        if date_to < date_from:
            raise UserError(_("Leave end date cannot be earlier than start date."))

        wizard = self.env['employee.leave.wizard'].create({
            'employee_id': employee.id,
            'date_from': date_from,
            'date_to': date_to,
        })
        # Reuse the existing leave balance/accrual logic without duplicating it.
        wizard.action_create_leave()
        self.message_post(body=_("Employee leave records were created and approved."))
        return True

    # ------------------------------------------------------------------
    # Button 1: Direct Manager Approve
    # ------------------------------------------------------------------
    def action_manager_approve(self):
        for request in self:
            if request.approval_stage not in ('manager', False):
                raise UserError(_("This request is not waiting for manager approval."))
            if request.final_action_done:
                raise UserError(_("This request has already been completed."))

            manager_user = request._approval_manager_user()
            if self.env.user != manager_user and not self.env.user.has_group('hr.group_hr_user'):
                raise UserError(_("Only the employee's direct manager can approve this request."))

            request._approval_get_or_create_approver(manager_user, status='approved', sequence=1)
            is_small_loan = (
                request.category_id and request.category_id.id == 10
                and request.loan_below_ten_thouthand
                and request.not_reach_loan_higher_level
                and request.not_reach_release_month_level
            )

            if is_small_loan:
                # Final manager approval also creates the salary attachment.
                request._approval_finish()
                continue

            hr_users = request._approval_hr_group()
            sequence = 2
            for hr_user in hr_users:
                request._approval_get_or_create_approver(hr_user, status='pending', sequence=sequence)
                sequence += 1
            request.write({'approval_stage': 'hr'})
            request._approval_notify_users(
                hr_users, _('HR Approval Required'),
                _('The manager approved this request preliminarily. Please complete the HR approval.'),
            )
            request.message_post(body=_("Manager approval completed. The request was sent to HR for final approval."))

        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {
                'title': _('Done'),
                'message': _('Manager approval was recorded.'),
                'type': 'success', 'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            },
        }

    # ------------------------------------------------------------------
    # Button 2: HR Final Approve
    # ------------------------------------------------------------------
    def action_hr_approve(self):
        if not self.env.user.has_group('hr.group_hr_user'):
            raise UserError(_("Only an HR user can perform the final approval."))
        for request in self:
            if request.approval_stage != 'hr':
                raise UserError(_("This request is not waiting for HR approval."))
            if request.final_action_done:
                raise UserError(_("This request has already been completed."))

            # Any active user in the HR group may complete the HR approval.
            hr_approvers = request.approver_ids.filtered(
                lambda line: line.user_id.has_group('hr.group_hr_user')
            )
            if hr_approvers:
                hr_approvers.write({'status': 'approved', 'required': True})
            else:
                request._approval_get_or_create_approver(self.env.user, status='approved', sequence=2)

            return request._approval_finish()

        return True

    def action_reject_request(self):
        for request in self:
            manager_user = request._approval_manager_user()
            is_manager = self.env.user == manager_user
            is_hr = self.env.user.has_group('hr.group_hr_user')
            if not (is_manager or is_hr):
                raise UserError(_("Only the direct manager or HR can reject this request."))
            if request.final_action_done:
                raise UserError(_("A completed request cannot be rejected."))
            pending = request.approver_ids.filtered(
                lambda line: line.required and line.status not in ('approved', 'refused', 'cancel')
            )
            if pending:
                pending.write({'status': 'refused'})
            request.message_post(body=_("The request was rejected by %s.") % self.env.user.display_name)
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    ### get all loans of employee
    @api.depends (
        "request_owner_employee_id" ,
        "amount" ,
        "request_owner_employee_id.salary_attachment_ids" ,
        "request_owner_employee_id.salary_attachment_ids.total_amount" ,
        "request_owner_employee_id.salary_attachment_ids.monthly_amount" ,
        "request_owner_employee_id.salary_attachment_ids.paid_amount" ,
        "request_owner_employee_id.salary_attachment_ids.remaining_amount" ,
    )
    def _compute_salary_attachment_totals(self) :

        today = fields.Date.today ()

        for request in self :

            employee = request.request_owner_employee_id

            # ==================================
            # 1. Get Active Employee Contract
            # ==================================

            contract = False

            if employee :
                contract = self.env['hr.contract'].search ( [
                    ('employee_id' , '=' , employee.id) ,
                    ('state' , '=' , 'open') ,
                ] , limit=1 , order='date_start desc' )

            # ==================================
            # Remaining Contract Months
            # ==================================

            months = 0

            if contract and contract.date_end :
                delta = relativedelta ( contract.date_end , today )

                months = max (
                    0 ,
                    delta.years * 12 + delta.months
                )

            request.emp_months_release = months
            # ===employee payslip === ##
            payslip = self.env['hr.payslip'].search (
                [('employee_id' , '=' , employee.id) , ('state' , '=' , 'done') , ] , order='date_to desc' , limit=1 )
            net_wage = payslip.net_wage if payslip else 0.0

            # ==================================
            # 3. Calculate Loan Distribution
            # ==================================

            if months > 0 :
                request.distribute_loan_on_emr = (
                        (request.amount or 0.0) / months
                )
            else :
                request.distribute_loan_on_emr = 0.0

            # ==================================
            # 4. Get Employee Outstanding Loans
            # ==================================

            attachments = (
                employee.salary_attachment_ids.filtered (
                    lambda loan : loan.remaining_amount > 0
                )
                if employee
                else self.env['hr.salary.attachment']
            )

            # ==================================
            # 5. Calculate Loan Totals
            # ==================================

            request.salary_attachments_total_amount = sum (
                attachments.mapped ( 'total_amount' )
            )

            request.salary_attachments_monthly_amount = sum (
                attachments.mapped ( 'monthly_amount' )
            )

            request.salary_attachments_paid_amount = sum (
                attachments.mapped ( 'paid_amount' )
            )

            request.salary_attachments_remaining_amount = sum (
                attachments.mapped ( 'remaining_amount' )
            )

            # ==================================
            # 6. Check Monthly Loan Limit
            # ==================================
            request.not_reach_loan_higher_level = ((request.amount or 0.0) + (
                        request.salary_attachments_remaining_amount or 0.0)) <= (
                                                              3 * net_wage) if net_wage > 0 else False
            request.loan_below_ten_thouthand = ((request.amount or 0.0) <= 10000)

            request.not_reach_release_month_level = (
                    request.distribute_loan_on_emr
                    <= request.salary_attachments_monthly_amount
            )

    # @api.depends (
    #     "salary_attachment_ids" ,
    #     "salary_attachment_ids.total_amount" ,
    #     "salary_attachment_ids.monthly_amount" ,
    #     "salary_attachment_ids.paid_amount" ,
    #     "salary_attachment_ids.remaining_amount" , )
    # def _compute_salary_attachment_totals(self) :
    #     today = fields.Date.today ()
    #     emp_months_release = 0
    #     for request in self :
    #         employee = request.request_owner_employee_id
    #         contract = self.env['hr.contract'].search (
    #             [('employee_id' , '=' , employee.id) , ('state' , '=' , 'open') , ] , limit=1 ,
    #             order='date_start desc' )
    #
    #         if contract and contract.date_start :
    #             delta = relativedelta ( today , contract.date_start )
    #             request.emp_months_release = delta.years * 12 + delta.months
    #
    #         request.distribute_loan_on_emr = request.amount / request.emp_months_release
    #
    #         attachments = employee.salary_attachment_ids.filtered (
    #             lambda loan : loan.remaining_amount > 0 ) if employee else self.env["hr.salary.attachment"]
    #
    #         request.salary_attachments_total_amount = sum (
    #             attachments.mapped ( "total_amount" )
    #         )
    #
    #         request.salary_attachments_monthly_amount = sum (
    #             attachments.mapped ( "monthly_amount" )
    #         )
    #
    #         request.salary_attachments_paid_amount = sum (
    #             attachments.mapped ( "paid_amount" )
    #         )
    #
    #         request.salary_attachments_remaining_amount = sum (
    #             attachments.mapped ( "remaining_amount" )
    #         )
    #         if request.distribute_loan_on_emr <= request.salary_attachments_monthly_amount :
    #             request.not_reach_release_month_level = True
    #         else :
    #             request.not_reach_release_month_level = False

    @api.depends ( 'date_start' , 'date_end' , 'amount' )
    def _compute_loan_details(self) :
        for rec in self :
            months = 0

            if rec.date_start and rec.date_end :
                start = fields.Date.to_date ( rec.date_start )
                end = fields.Date.to_date ( rec.date_end )

                if end >= start :
                    months = (
                            (end.year - start.year) * 12
                            + end.month - start.month + 1
                    )

            rec.loan_months = months
            rec.monthly_deduction = (
                rec.amount / months
                if months > 0 and rec.amount
                else 0.0
            )

    @api.depends ( 'request_owner_employee_id' )
    def _compute_employee_open_loans_amount(self) :
        Attachment = self.env['hr.salary.attachment']

        for rec in self :
            total = 0.0

            if rec.request_owner_employee_id :
                attachments = Attachment.search ( [
                    ('employee_ids' , 'in' , [rec.request_owner_employee_id.id]) ,
                    ('state' , '=' , 'open') ,
                ] )

                total = sum ( attachments.mapped ( 'remaining_amount' ) )

            rec.employee_open_loans_amount = total


### class of new employee leave
class EmployeeLeaveWizard ( models.TransientModel ) :
    _name = 'employee.leave.wizard'
    _description = 'Create Employee Leave'

    employee_id = fields.Many2one (
        'hr.employee' ,
        required=True ,
        readonly=True ,

    )

    date_from = fields.Date (
        string='Start Date' ,
        required=True ,
    )

    date_to = fields.Date (
        string='End Date' ,
        required=True ,
    )

    def action_create_leave(self) :
        self.ensure_one ()

        employee = self.employee_id

        if not employee :
            raise UserError ( _ ( 'Employee is required.' ) )

        # Save original balances before creating the leave.
        vacance_days_before = employee.vacance_days
        reversed_days_before = employee.reversed_vacance_days

        if not self.date_from or not self.date_to :
            raise UserError ( _ (
                'Start date and end date are required.'
            ) )

        if self.date_to < self.date_from :
            raise UserError ( _ (
                'End date must be after start date.'
            ) )

        # Calendar days, including both start and end dates.
        total_days = (self.date_to - self.date_from).days + 1

        paid_type = self.env['hr.leave.type'].browse ( 1 ).exists ()
        unpaid_type = self.env['hr.leave.type'].browse ( 4 ).exists ()

        if not paid_type or not unpaid_type :
            raise UserError ( _ (
                'Leave type ID 1 (Paid leave) or '
                'ID 4 (Unpaid leave) does not exist.'
            ) )

        # Get the current contract of the same employee.
        contract = self.env['hr.contract'].search ( [
            ('employee_id' , '=' , employee.id) ,
            ('state' , '=' , 'open') ,
            '|' ,
            ('date_end' , '=' , False) ,
            ('date_end' , '>=' , fields.Date.today ()) ,
        ] , limit=1 , order='date_start desc' )

        if not contract :
            raise UserError ( _ (
                'لا يوجد عقد حالي وساري للموظف %s.'
            ) % employee.name )

        # Get the accrual plan from this employee's contract.
        plan = contract.leave_accrual_plan_id

        if not plan :
            raise UserError ( _ (
                'لا توجد خطة استحقاق إجازات في عقد الموظف %s.'
            ) % employee.name )

        # Read the current paid leave balance.
        paid_type_employee = paid_type.with_context (
            employee_id=employee.id ,
            default_employee_id=employee.id ,
        )

        remaining = max (
            0.0 ,
            paid_type_employee.virtual_remaining_leaves ,
        )

        # Calculate projected accrual until the leave start date.
        today = fields.Date.today ()
        leave_start = self.date_from

        days_until_leave = max (
            0 ,
            (leave_start - today).days ,
        )

        # Read daily accrual levels from the contract plan.
        levels = plan.level_ids.filtered (
            lambda level : level.frequency == 'daily'
        ).sorted ( 'sequence' )

        if not levels :
            raise UserError ( _ (
                'خطة الإجازة الموجودة في عقد الموظف لا تحتوي '
                'على مستوى استحقاق يومي.'
            ) )

        # Use the daily rate configured in the contract plan.
        daily_rate = levels[0].added_value

        projected_accrual = days_until_leave * daily_rate
        projected_balance = remaining + projected_accrual

        # Split the leave into paid and unpaid calendar days.
        paid_days = min (
            total_days ,
            int ( projected_balance ) ,
        )

        unpaid_days = total_days - paid_days

        Leave = self.env['hr.leave']

        def create_leave(leave_type , start_date , days) :
            end_date = start_date + timedelta ( days=days - 1 )

            leave = Leave.create ( {
                'name' : _ ( 'Employee Leave - %s' ) % employee.name ,
                'employee_id' : employee.id ,
                'holiday_status_id' : leave_type.id ,
                'request_date_from' : start_date ,
                'request_date_to' : end_date ,
            } )

            # Approve according to the Odoo leave workflow.
            if leave.state == 'confirm' :
                leave.action_approve ()

            if leave.state == 'validate1' :
                leave.action_validate ()

            if leave.state != 'validate' :
                raise UserError ( _ (
                    'The leave was not fully approved. '
                    'Current state: %s'
                ) % leave.state )

            return leave

        # Create paid leave first.
        if paid_days :
            create_leave (
                paid_type ,
                self.date_from ,
                paid_days ,
            )

        # Create unpaid leave for the remaining days.
        if unpaid_days :
            unpaid_start = self.date_from + timedelta (
                days=paid_days
            )

            create_leave (
                unpaid_type ,
                unpaid_start ,
                unpaid_days ,
            )

        # Stop current accrual allocations from the leave start date.
        allocations = self.env['hr.leave.allocation'].search ( [
            ('employee_id' , '=' , employee.id) ,
            ('holiday_status_id' , '=' , paid_type.id) ,
            ('allocation_type' , '=' , 'accrual') ,
            ('state' , '=' , 'validate') ,
            ('date_from' , '<=' , leave_start) ,
            '|' ,
            ('date_to' , '=' , False) ,
            ('date_to' , '>=' , leave_start) ,
        ] )

        for allocation in allocations :
            allocation.write ( {
                'date_to' : leave_start ,
            } )

            allocation._update_accrual ()

        # Save the original balance minus the original reversed balance.
        employee.write ( {
            'old_vacance_days' :
                vacance_days_before - reversed_days_before ,
        } )

        employee.invalidate_recordset ( [
            'vacance_days' ,
            'reversed_vacance_days' ,
            'old_vacance_days' ,
        ] )

        # Reload the Odoo page.
        return {
            'type' : 'ir.actions.client' ,
            'tag' : 'reload' ,
        }

    # def action_create_leave(self) :
    #     self.ensure_one ()
    #
    #     employee = self.employee_id
    #
    #     if not employee :
    #         raise UserError ( _ ( 'Employee is required.' ) )
    #
    #     if self.date_to < self.date_from :
    #         raise UserError ( _ ( 'End date must be after start date.' ) )
    #
    #     # Calendar days, including both start and end dates.
    #     total_days = (self.date_to - self.date_from).days + 1
    #
    #     paid_type = self.env['hr.leave.type'].browse ( 1 ).exists ()
    #     unpaid_type = self.env['hr.leave.type'].browse ( 4 ).exists ()
    #
    #     if not paid_type or not unpaid_type :
    #         raise UserError (
    #             _ ( 'Leave type ID 1(Paid leave type) or ID 4 (not paid leave type) does not exist.' )
    #         )
    #
    #     # Read the employee's available paid leave balance.
    #     # balance = paid_type.get_days(employee.id)
    #     # remaining = max(
    #     #     0.0,
    #     #     balance.get('virtual_remaining_leaves', 0.0),
    #     # )
    #     paid_type_employee = paid_type.with_context (
    #         employee_id=employee.id ,
    #         default_employee_id=employee.id ,
    #     )
    #
    #     remaining = max (
    #         0.0 ,
    #         paid_type_employee.virtual_remaining_leaves
    #     )
    #     if remaining <= 0 :
    #         raise UserError ( _ (
    #             'الموظف لا يملك رصيد إجازة مدفوعة كافٍ. '
    #             'يمكنك تسجيل إجازة غير مدفوعة إذا كان ذلك مسموحًا.'
    #         ) )
    #
    #     # Split into whole calendar days.
    #     paid_days = min ( total_days , int ( remaining ) )
    #     unpaid_days = total_days - paid_days
    #
    #     Leave = self.env['hr.leave']
    #
    #     def create_leave(leave_type , start_date , days) :
    #         end_date = start_date + timedelta ( days=days - 1 )
    #
    #         leave = Leave.create ( {
    #             'name' : _ ( 'Employee Leave - %s' ) % employee.name ,
    #             'employee_id' : employee.id ,
    #             'holiday_status_id' : leave_type.id ,
    #             'request_date_from' : start_date ,
    #             'request_date_to' : end_date ,
    #         } )
    #
    #         # Approve the leave according to Odoo 18 workflow.
    #         if leave.state == 'confirm' :
    #             leave.action_approve ()
    #
    #         if leave.state == 'validate1' :
    #             leave.action_validate ()
    #
    #         if leave.state != 'validate' :
    #             raise UserError ( _ (
    #                 'The leave was not fully approved. '
    #                 'Current state: %s' % leave.state
    #             ) )
    #
    #         return leave
    #
    #     # Paid leave first.
    #     if paid_days :
    #         create_leave (
    #             paid_type ,
    #             self.date_from ,
    #             paid_days ,
    #         )
    #
    #     # Remaining days become unpaid leave.
    #     if unpaid_days :
    #         unpaid_start = self.date_from + timedelta ( days=paid_days )
    #
    #         create_leave (
    #             unpaid_type ,
    #             unpaid_start ,
    #             unpaid_days ,
    #         )
    #
    #     # إيقاف الاستحقاق التراكمي بعد إنشاء الإجازة
    #     today = fields.Date.today ()
    #
    #     allocations = self.env['hr.leave.allocation'].search ( [
    #         ('employee_id' , '=' , employee.id) ,
    #         ('holiday_status_id' , '=' , 1) ,
    #         ('allocation_type' , '=' , 'accrual') ,
    #         ('state' , '=' , 'validate') ,
    #         ('date_from' , '<=' , today) ,
    #     ] )
    #
    #     allocations.write ( {
    #         'date_to' : today ,
    #     } )
    #
    #     # تصفير الأرصدة بعد إنشاء الإجازة
    #     employee.write ( {
    #         'old_vacance_days' : 0.0 ,
    #     } )
    #     employee.invalidate_recordset ( [
    #         'vacance_days' ,
    #         'reversed_vacance_days' ,
    #         'old_vacance_days' ,
    #     ] )
    #
    #     return {'type' : 'ir.actions.act_window_close'}
