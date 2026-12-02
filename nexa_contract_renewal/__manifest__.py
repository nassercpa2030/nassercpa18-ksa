{
    'name': 'Employee Contract Renewal | Expiry Reminder, Renewal Steps & History',
    'version': '18.0.1.0.0',
    'summary': 'Contract renewal, employee contract renewal, renew contract, contract expiry, contract '
               'expiration, expiring contracts, contract expiry reminder, contract renewal reminder, '
               'contract end date, contract end reminder, fixed term contract, contract renewal '
               'dashboard, contract renewal email, contract renewal history, contract renewal report, '
               'contract appraisal, HR contract, employee contract, HR reminder, PKWT, perpanjangan '
               'kontrak, kontrak karyawan, kontrak habis, HRIS, free',
    'description': """
Nexa Contract Renewal
=====================
Follow every employee contract that is about to end, from the first reminder
to the decision:

* a daily email reminder to HR when a running contract ends within the number
  of weeks set per company;
* a renewal dashboard with the contracts ending soon, the days left, the
  person in charge and the renewal steps (appraisal, meeting, renewal or not
  renewed);
* renewal in one step: the end date of the same contract is extended;
* "not renewed" can register the departure with the standard Departure wizard
  of Odoo;
* renewal history per contract and per end date, with an Excel export.

The module adds menus, a button and a tab; the standard Employees and
Contracts applications keep working as before. It uses no external service.
""",
    'category': 'Human Resources',
    'author': 'NexaCore Solution',
    'maintainer': 'NexaCore Solution',
    'website': 'https://nexacoresolution.id',
    'support': 'halo@nexacoresolution.id',
    'license': 'LGPL-3',
    'images': ['images/main_screenshot.png'],
    'depends': [
        'mail',
        'hr',
        'hr_contract',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/nexa_contract_renewal_security.xml',
        'data/nexa_mail_template_data.xml',
        'data/nexa_ir_cron_data.xml',
        'wizard/nexa_contract_renewal_wizard_views.xml',
        'views/nexa_contract_renewal_views.xml',
        'views/nexa_hr_contract_views.xml',
        'views/nexa_res_config_settings_views.xml',
        'views/nexa_contract_renewal_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'nexa_contract_renewal/static/src/**/*',
        ],
    },
    'installable': True,
    'application': True,
}
