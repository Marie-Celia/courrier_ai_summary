from odoo import models, fields, api


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    courrier_ai_anthropic_api_key = fields.Char(
        string="Clé API Anthropic",
        config_parameter='courrier_ai_summary.anthropic_api_key',
        help="Clé API Anthropic pour le résumé automatique des courriers.",
    )
