{
    'name': 'التوزيع والربحية',
    'summary': 'Direct profitability dashboard',
    'version': '18.0.1.5.4',
    'category': 'Accounting/Accounting',
    'depends': ['base', 'web', 'analytic', 'account'],
    'data': ['views/dashboard.xml'],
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
