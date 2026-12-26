{
    'name': 'التوزيع والربحية',
    'summary': 'Direct profitability dashboard',
    'version': '18.0.1.1.2',
    'category': 'Accounting/Accounting',
    'depends': ['base', 'web', 'analytic'],
    'data': ['security/security.xml', 'security/ir.model.access.csv', 'data/centers.xml', 'views/dashboard.xml'],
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
