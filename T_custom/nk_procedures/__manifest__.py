{
    'name': 'دليل المهام والإجراءات - الجديد',
    'version': '18.0.2.3.2',
    'summary': 'Tasks and Procedures Guide',
    'category': 'Productivity',
    'depends': ['base', 'web'],
    'data': ['security/ir.model.access.csv', 'data/categories.xml', 'views/guide_views.xml'],
    'assets': {'web.assets_backend': [
        'nk_procedures/static/src/js/dashboard.js',
        'nk_procedures/static/src/js/clipboard_field.js',
        'nk_procedures/static/src/xml/clipboard_field.xml',
        'nk_procedures/static/src/xml/dashboard.xml',
        'nk_procedures/static/src/scss/dashboard.scss',
    ]},
    'application': True,
    'installable': True,
    'license': 'LGPL-3',
}
