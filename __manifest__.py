{
    'name': 'courrier_ai_summary',
    'version': '17.0.1.0.0',
    'category': 'Communication',
    'summary': 'Résumé automatique des emails reçus avec l\'IA',
    'description': """
        Module de tracking et résumé automatique des emails.
        - Résumé automatique des emails reçus via IA
        - Tableau de bord des emails
        - Tracking du statut des emails
    """,
    'author': 'Celia',
    'depends': ['base', 'mail','mails_tracker' ],
    'data': [
        'security/ir.model.access.csv',
        'views/mail_tracker_view.xml',
        'views/res_config_settings_view.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}