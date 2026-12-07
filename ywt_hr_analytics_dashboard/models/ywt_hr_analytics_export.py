# -*- coding: utf-8 -*-
# Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.
import io

import xlsxwriter

from odoo import _, api, models

HEADER_COLOR = '#E30D31'


class YwtHrAnalyticsExport(models.AbstractModel):
    _name = 'ywt.hr.analytics.export'
    _description = 'YWT HR Analytics Excel Export'

    @api.model
    def export_xlsx(self, filters=None):
        """Return (filename, xlsx bytes) of the dashboard for the given filters."""
        dashboard = self.env['ywt.hr.analytics.dashboard']
        data = dashboard.get_dashboard_data(filters or {}, force_refresh=True)
        meta = data['meta']
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        fmt = {
            'title': workbook.add_format({'bold': True, 'font_size': 16, 'font_color': HEADER_COLOR}),
            'subtitle': workbook.add_format({'italic': True, 'font_color': '#555555'}),
            'header': workbook.add_format({'bold': True, 'bg_color': HEADER_COLOR, 'font_color': '#FFFFFF',
                                           'border': 1, 'text_wrap': True, 'valign': 'vcenter'}),
            'bold': workbook.add_format({'bold': True}),
            'int': workbook.add_format({'num_format': '#,##0'}),
            'dec': workbook.add_format({'num_format': '#,##0.00'}),
            'pct': workbook.add_format({'num_format': '0.00"%"'}),
            'money': workbook.add_format({'num_format': '#,##0.00'}),
        }

        period_text = _("Period: %(start)s - %(end)s", start=meta['date_from_label'], end=meta['date_to_label'])
        yes, no = _("Yes"), _("No")
        type_labels = {'voluntary': _("Voluntary"), 'involuntary': _("Involuntary"), 'other': _("Other")}

        def sheet(name, title, headers, rows, widths=None):
            ws = workbook.add_worksheet(name[:31])
            ws.write(0, 0, title, fmt['title'])
            ws.write(1, 0, period_text, fmt['subtitle'])
            ws.write_row(3, 0, headers, fmt['header'])
            for row_index, row in enumerate(rows, start=4):
                for col_index, cell in enumerate(row):
                    value, style = cell if isinstance(cell, tuple) else (cell, None)
                    if style:
                        ws.write(row_index, col_index, value, fmt[style])
                    else:
                        ws.write(row_index, col_index, value)
            for col_index, width in enumerate(widths or [28] + [16] * (len(headers) - 1)):
                ws.set_column(col_index, col_index, width)
            ws.freeze_panes(4, 1)
            return ws

        # Summary
        kpi_labels = [
            ('headcount', _("Headcount (period end)"), 'int'),
            ('joiners', _("Joiners"), 'int'),
            ('leavers', _("Leavers"), 'int'),
            ('attrition_rate', _("Attrition Rate (%)"), 'pct'),
            ('annualized_attrition', _("Annualized Attrition (%)"), 'pct'),
            ('retention_rate', _("Retention Rate (%)"), 'pct'),
            ('avg_tenure', _("Average Tenure (years)"), 'dec'),
            ('early_attrition', _("First-Year Leavers (% of leavers)"), 'pct'),
            ('leave_days', _("Time Off Days Taken"), 'dec'),
            ('absence_rate', _("Absence Rate (%)"), 'pct'),
            ('monthly_cost', _("Monthly Headcount Cost (%s)") % meta['currency']['name'], 'money'),
            ('avg_cost', _("Average Cost per Employee (%s)") % meta['currency']['name'], 'money'),
        ]
        summary_rows = []
        for key, label, style in kpi_labels:
            kpi = data['kpis'].get(key)
            if not kpi:
                continue
            summary_rows.append([
                label,
                (kpi['value'], style),
                (kpi['previous'], style) if kpi['previous'] is not None else '',
                (kpi['delta'], style) if kpi['delta'] is not None else '',
                (kpi['delta_pct'], 'pct') if kpi['delta_pct'] is not None else '',
            ])
        ws = sheet(_("Summary"), _("HR Analytics Dashboard"),
                   [_("Metric"), _("Current Period"), _("Comparison Period"), _("Change"), _("Change (%)")],
                   summary_rows, [38, 18, 18, 14, 14])
        info_row = len(summary_rows) + 6
        info = [
            (_("Companies"), ", ".join(meta['companies'])),
            (_("Comparison"), "%s (%s - %s)" % (meta['comparison_label'], meta['cmp_from_label'],
                                                meta['cmp_to_label']) if meta['cmp_from_label'] else
             meta['comparison_label']),
            (_("Attrition Basis"), meta['attrition_basis']),
            (_("Generated On"), meta['generated_at']),
        ]
        for offset, (label, value) in enumerate(info):
            ws.write(info_row + offset, 0, label, fmt['bold'])
            ws.write(info_row + offset, 1, value)
        insight_row = info_row + len(info) + 1
        ws.write(insight_row, 0, _("Insights"), fmt['bold'])
        for offset, insight in enumerate(data['insights'], start=1):
            ws.write(insight_row + offset, 0, insight['text'])

        # Headcount trend
        compare_map = {index: row for index, row in enumerate(data['trend_compare'])}
        sheet(_("Headcount Trend"), _("Headcount & Movement Trend"),
              [_("Month"), _("Opening"), _("Closing"), _("Joiners"), _("Leavers"), _("Attrition Rate (%)"),
               _("Comparison Closing"), _("Comparison Attrition (%)")],
              [[row['label'], (row['opening'], 'int'), (row['closing'], 'int'), (row['joiners'], 'int'),
                (row['leavers'], 'int'), (row['attrition_rate'], 'pct'),
                (compare_map[i]['closing'], 'int') if i in compare_map else '',
                (compare_map[i]['attrition_rate'], 'pct') if i in compare_map else '']
               for i, row in enumerate(data['trend'])])

        # Departments
        dept_headers = [_("Department"), _("Manager"), _("Headcount"), _("Share (%)"), _("Opening"),
                        _("Joiners"), _("Leavers"), _("Attrition Rate (%)"), _("Avg Tenure (yrs)")]
        if meta['can_see_cost']:
            dept_headers += [_("Monthly Cost"), _("Avg Cost / Employee")]
        dept_rows = []
        for dept in data['departments']:
            row = [dept['name'], dept['manager'], (dept['headcount'], 'int'), (dept['share'], 'pct'),
                   (dept['opening'], 'int'), (dept['joiners'], 'int'), (dept['leavers'], 'int'),
                   (dept['attrition_rate'], 'pct'), (dept['avg_tenure'], 'dec')]
            if meta['can_see_cost']:
                row += [(dept.get('monthly_cost', 0.0), 'money'), (dept.get('avg_cost', 0.0), 'money')]
            dept_rows.append(row)
        sheet(_("Departments"), _("Headcount & Attrition by Department"), dept_headers, dept_rows)

        # Attrition
        attrition = data['attrition']
        sheet(_("Departure Reasons"), _("Leavers by Departure Reason"),
              [_("Reason"), _("Attrition Type"), _("Leavers"), _("Excluded from Attrition")],
              [[r['name'], type_labels.get(r['type'], r['type']), (r['count'], 'int'), yes if r['excluded'] else no]
               for r in attrition['reasons']])
        sheet(_("Recent Leavers"), _("Most Recent Leavers"),
              [_("Employee"), _("Department"), _("Job Position"), _("Departure Date"), _("Reason"),
               _("Tenure (yrs)")],
              [[r['name'], r['department'], r['job'], r['departure_date'], r['reason'], (r['tenure'], 'dec')]
               for r in attrition['recent_leavers']])

        # Cost (authorized users only)
        cost = data['cost']
        if cost:
            cost_headers = [_("Name"), _("Headcount"), _("With Contract"), _("Monthly Cost"), _("Annual Cost"),
                            _("Avg Cost / Employee"), _("Share (%)")]

            def cost_rows(items):
                return [[i['name'], (i['headcount'], 'int'), (i['with_contract'], 'int'), (i['cost'], 'money'),
                         (i['annual_cost'], 'money'), (i['avg_cost'], 'money'), (i['share'], 'pct')]
                        for i in items]

            sheet(_("Cost by Department"), _("Headcount Cost by Department (%s)") % meta['currency']['name'],
                  cost_headers, cost_rows(cost['departments']))
            sheet(_("Cost by Job"), _("Headcount Cost by Job Position (Top 10)"),
                  cost_headers, cost_rows(cost['jobs']))
            cost_compare = {index: row for index, row in enumerate(data['cost_compare'])}
            sheet(_("Cost Trend"), _("Monthly Headcount Cost Trend"),
                  [_("Month"), _("Employees with Contract"), _("Monthly Cost"), _("Avg Cost / Employee"),
                   _("Comparison Monthly Cost")],
                  [[row['label'], (row['with_contract'], 'int'), (row['cost'], 'money'), (row['avg_cost'], 'money'),
                    (cost_compare[i]['cost'], 'money') if i in cost_compare else '']
                   for i, row in enumerate(cost['trend'])])

        # Time off
        leave = data['leave']
        sheet(_("Time Off by Type"), _("Time Off Taken by Type"),
              [_("Time Off Type"), _("Requests"), _("Days"), _("Share (%)")],
              [[t['name'], (t['requests'], 'int'), (t['days'], 'dec'), (t['share'], 'pct')] for t in leave['by_type']])
        sheet(_("Time Off by Department"), _("Time Off Taken by Department"),
              [_("Department"), _("Requests"), _("Days"), _("Days per Employee")],
              [[d['name'], (d['requests'], 'int'), (d['days'], 'dec'), (d['days_per_employee'], 'dec')]
               for d in leave['by_department']])
        trend = leave['trend']
        sheet(_("Time Off Trend"), _("Monthly Time Off Days by Type"),
              [_("Time Off Type")] + trend['labels'],
              [[s['name']] + [(v, 'dec') for v in s['values']] for s in trend['series']])
        sheet(_("Time Off Balances"), _("Time Off Balances as of %s") % leave['balances_date'],
              [_("Time Off Type"), _("Employees"), _("Allocated"), _("Taken"), _("Pending"), _("Remaining"),
               _("Utilization (%)")],
              [[b['name'], (b['employees'], 'int'), (b['allocated'], 'dec'), (b['taken'], 'dec'),
                (b['pending'], 'dec'), (b['remaining'], 'dec'), (b['utilization'], 'pct')] for b in leave['balances']])
        sheet(_("Bradford Factor"), _("Bradford Factor - Top Absentees"),
              [_("Employee"), _("Department"), _("Spells"), _("Days"), _("Bradford Score")],
              [[b['name'], b['department'], (b['spells'], 'int'), (b['days'], 'dec'), (b['score'], 'dec')]
               for b in leave['bradford']])

        # Retention risk
        risk = data['risk']
        sheet(_("Retention Risk"), _("Retention Risk as of %s") % risk['date_label'],
              [_("Employee"), _("Department"), _("Job Position"), _("Tenure (yrs)"), _("Score"), _("Band"),
               _("Signals"), _("Suggested Action")],
              [[r['name'], r['department'], r['job'], (r['tenure'], 'dec'), (r['score'], 'int'), r['band_label'],
                ", ".join(r['signals']), r['action']] for r in risk['employees']],
              [28, 24, 22, 12, 10, 10, 60, 36])

        # Alerts
        alerts = data['alerts']
        sheet(_("Alerts"), _("HR Alerts - next %s days") % alerts['horizon_days'],
              [_("Date"), _("Days Left"), _("Alert"), _("Employee"), _("Department"), _("Detail")],
              [[a['date'], (a['days_left'], 'int'), a['type_label'], a['name'], a['department'], a['detail']]
               for a in alerts['items']],
              [14, 10, 22, 28, 26, 22])

        # Leave liability and pay equity (authorized users only)
        liability = data['liability']
        if liability:
            liability_headers = [_("Name"), _("Employees"), _("Unused Days"), _("Liability"), _("Share (%)")]

            def liability_rows(items):
                return [[i['name'], (i['employees'], 'int'), (i['days'], 'dec'), (i['amount'], 'money'),
                         (i['share'], 'pct')] for i in items]

            sheet(_("Leave Liability"), _("Unused Leave Liability by Time Off Type (%s)") % meta['currency']['name'],
                  liability_headers, liability_rows(liability['by_type']))
            sheet(_("Leave Liability by Dept"), _("Unused Leave Liability by Department"),
                  liability_headers, liability_rows(liability['by_department']))
        pay_gap = data['pay_gap']
        if pay_gap:
            overall = pay_gap['overall']
            ws = sheet(_("Pay Equity"), _("Gender Pay Gap as of %s") % pay_gap['date_label'],
                       [_("Metric"), _("Women"), _("Men"), _("Gap (%)")],
                       [[_("Employees with wage"), (overall['female']['count'], 'int'), (overall['male']['count'], 'int'), ''],
                        [_("Mean monthly wage"), (overall['female']['mean'], 'money'), (overall['male']['mean'], 'money'),
                         (overall['mean_gap'], 'pct') if overall['mean_gap'] is not None else ''],
                        [_("Median monthly wage"), (overall['female']['median'], 'money'),
                         (overall['male']['median'], 'money'),
                         (overall['median_gap'], 'pct') if overall['median_gap'] is not None else '']],
                       [30, 16, 16, 12])
            ws.write_row(9, 0, [_("Pay Quartile"), _("Employees"), _("Women (%)"), _("Men (%)")], fmt['header'])
            for offset, quartile in enumerate(pay_gap['quartiles'], start=10):
                ws.write(offset, 0, quartile['label'])
                ws.write(offset, 1, quartile['count'], fmt['int'])
                ws.write(offset, 2, quartile['female_share'], fmt['pct'])
                ws.write(offset, 3, quartile['male_share'], fmt['pct'])
            gap_headers = [_("Group"), _("Women"), _("Men"), _("Women Median"), _("Men Median"), _("Gap (%)")]

            def gap_rows(items):
                return [[i['name'], (i['female_count'], 'int'), (i['male_count'], 'int'), (i['female_median'], 'money'),
                         (i['male_median'], 'money'), (i['gap'], 'pct') if i['gap'] is not None else '']
                        for i in items]

            sheet(_("Pay Gap by Job"), _("Median Gender Pay Gap by Job Position"), gap_headers, gap_rows(pay_gap['jobs']))
            sheet(_("Pay Gap by Department"), _("Median Gender Pay Gap by Department"), gap_headers,
                  gap_rows(pay_gap['departments']))

        # Distribution
        distribution = data['distribution']
        for key, name, title in (
                ('tenure', _("Tenure"), _("Headcount by Tenure Band")),
                ('age', _("Age"), _("Headcount by Age Band")),
                ('gender', _("Gender"), _("Headcount by Gender")),
                ('employee_type', _("Employee Type"), _("Headcount by Employee Type")),
                ('jobs', _("Job Positions"), _("Headcount by Job Position (Top 10)")),
                ('companies', _("Companies"), _("Headcount by Company"))):
            sheet(name, title, [_("Group"), _("Headcount"), _("Share (%)")],
                  [[item.get('label') or item.get('name'), (item['count'], 'int'), (item['share'], 'pct')]
                   for item in distribution[key]])

        workbook.close()
        filename = "HR_Analytics_%s_%s.xlsx" % (meta['date_from'], meta['date_to'])
        return filename, output.getvalue()
