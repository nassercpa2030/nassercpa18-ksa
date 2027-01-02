{
    'name': 'التوزيع والربحية',
    'summary': 'Direct profitability dashboard',
    'version': '18.0.1.17.3',
    'category': 'Accounting/Accounting',
    'depends': ['base', 'web', 'analytic', 'account', 'hr', 'hr_contract'],
    'data': ['views/dashboard.xml', 'views/basis.xml', 'views/allocation_rule.xml', 'views/allocation_preview.xml', 'views/employee_basis.xml', 'views/employee_register.xml'],
    'assets': {'web.assets_backend': [
        'nk_distribution/static/src/js/dashboard.js',
        'nk_distribution/static/src/xml/dashboard.xml',
        'nk_distribution/static/src/scss/dashboard.scss',
    ]},
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
