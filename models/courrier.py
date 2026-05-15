from dotenv import load_dotenv
from odoo import models, fields, api
import base64
import os
import re
from anthropic import Anthropic
import PyPDF2
import io
from odoo.exceptions import UserError
from datetime import datetime, date
import time
import json
import logging

_logger = logging.getLogger(__name__)

MODULE_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_KEY = 'courrier_ai_summary.anthropic_api_key'
MODEL_CLAUDE = 'claude-sonnet-4-20250514'
MAX_CHARS = 15000


class Courrier(models.Model):
    _inherit = 'mails.tracker'

    resume_ai = fields.Text("Résumé IA")
    object_courrier = fields.Char("Objet du courrier")
    service = fields.Char("Service concerné")
    ai_nature = fields.Char("Nature (IA)")
    ai_theme = fields.Char("Thème/Affaire (IA)")
    ai_deadline = fields.Date("Échéance (IA)")
    ai_reception = fields.Date("Date réception (IA)")
    priorite = fields.Selection([
        ('haute', 'Haute'),
        ('moyenne', 'Moyenne'),
        ('basse', 'Basse'),
    ], string="Priorité IA", default='moyenne')

    similar_mail_ids = fields.Many2many(
        'mails.tracker',
        'courrier_similar_rel',
        'mail_id', 'similar_id',
        string="Courriers similaires"
    )
    similar_mail_count = fields.Integer(
        string="Nb similaires",
        compute='_compute_similar_mail_count'
    )

    def _compute_similar_mail_count(self):
        for rec in self:
            rec.similar_mail_count = len(rec.similar_mail_ids)

    def action_view_similar_mails(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Courriers similaires',
            'res_model': 'mails.tracker',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.similar_mail_ids.ids)],
            'context': {'create': False},
        }

    def _find_similar_mails(self, keywords, sender_id=None, nature_id=None):
        self.ensure_one()
        domain = []
        if keywords:
            for keyword in keywords[:5]:
                keyword = keyword.strip().lower()
                if len(keyword) < 3:
                    continue
                domain += [
                    '|', ('name', 'ilike', keyword),
                    '|', ('theme_affair', 'ilike', keyword),
                    '|', ('object_courrier', 'ilike', keyword),
                    '|', ('resume_ai', 'ilike', keyword),
                    ('ai_nature', 'ilike', keyword),
                ]
        if sender_id and not domain:
            domain += [('sender_id', '=', sender_id)]
        elif sender_id:
            domain = ['|'] + domain + [('sender_id', '=', sender_id)]

        if nature_id:
            if domain:
                domain = ['|'] + domain + [('nature_of_mail_id', '=', nature_id)]
            else:
                domain += [('nature_of_mail_id', '=', nature_id)]

        if not domain:
            return False

        domain += [('id', '!=', self.id)]
        similar = self.search(domain, limit=5)
        if similar:
            self.similar_mail_ids = [(6, 0, similar.ids)]
            return similar
        return False

    def _get_api_key(self):
        api_key = self.env['ir.config_parameter'].sudo().get_param(CONFIG_KEY, '').strip()
        if not api_key:
            env_path = os.path.join(MODULE_PATH, '.env')
            load_dotenv(env_path)
            api_key = os.getenv('ANTHROPIC_API_KEY', '').strip()
        if not api_key:
            raise UserError(
                "Clé API Anthropic non configurée.\n"
                "Configurez-la dans Paramètres > Paramètres généraux > Clé API Anthropic,\n"
                "ou créez un fichier .env avec ANTHROPIC_API_KEY=votre_cle"
            )
        return api_key

    def _parse_french_date(self, date_str):
        if not date_str or date_str.strip().lower() in ('null', 'none', '', 'à déterminer'):
            return False
        date_str = date_str.strip()
        formats = ['%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d %m %Y']
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except (ValueError, TypeError):
                continue
        fr_months = {
            'janvier': '01', 'février': '02', 'mars': '03', 'avril': '04',
            'mai': '05', 'juin': '06', 'juillet': '07', 'août': '08',
            'septembre': '09', 'octobre': '10', 'novembre': '11', 'décembre': '12'
        }
        for fr_name, num in fr_months.items():
            if fr_name in date_str.lower():
                try:
                    date_clean = re.sub(rf'\s*{fr_name}\s*', f'/{num}/', date_str, flags=re.IGNORECASE)
                    date_clean = re.sub(r'[^0-9/]', '', date_clean)
                    parts = [p for p in date_clean.split('/') if p]
                    if len(parts) == 3:
                        day, month, year = parts
                        if len(year) == 2:
                            year = '20' + year
                        return datetime.strptime(f'{day}/{month}/{year}', '%d/%m/%Y').date()
                except (ValueError, IndexError):
                    continue
        return False

    def _find_nature(self, nature_name):
        if not nature_name:
            return False
        domain = [('name', '=ilike', nature_name.strip())]
        nature = self.env['mails.tracker.nature'].search(domain, limit=1)
        if not nature:
            nature = self.env['mails.tracker.nature'].search([('name', 'ilike', nature_name.strip())], limit=1)
        if not nature:
            nature = self.env['mails.tracker.nature'].create({'name': nature_name.strip().title()})
        return nature.id

    def _find_impute_by(self, service_name):
        if not service_name:
            return False
        partners = self.env['res.partner'].search([
            ('name', 'ilike', service_name.strip())
        ], limit=1)
        if partners:
            impute = self.env['impute.by'].search([
                ('name_ids', '=', partners.id)
            ], limit=1)
            if impute:
                return impute.id
        return False

    def _extract_json(self, text):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r'\{.*\}', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            return None

    def action_generate_summary(self):
        for rec in self:
            if not rec.add_annexe:
                raise UserError("Aucun fichier trouvé dans 'Joindre le courrier'.")

            pdf_data = base64.b64decode(rec.add_annexe)
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_data))
            texte = ""
            for page in pdf_reader.pages:
                texte += (page.extract_text() or "") + "\n"

            if len(texte.strip()) < 50:
                raise UserError(
                    "Le PDF semble vide ou scanné. "
                    "Fournissez un PDF avec du texte sélectionnable."
                )

            tronque = len(texte) > MAX_CHARS
            texte = texte[:MAX_CHARS]

            api_key = rec._get_api_key()

            prompt = f"""
                Tu es un assistant administratif expert. Analyse ce courrier et réponds UNIQUEMENT en JSON valide :
                {{
                "objet": "titre/sujet en une phrase",
                "resume": "résumé en 3-5 lignes max",
                "priorite": "haute|moyenne|basse",
                "service": "nom du service/direction destinataire",
                "nature": "type de courrier (Lettre, Note, Rapport, Facture, Convention, etc.)",
                "theme_affaire": "thème ou affaire concerné(e)",
                "date_emission": "JJ/MM/AAAA ou null",
                "date_reception": "JJ/MM/AAAA ou null",
                "deadline": "JJ/MM/AAAA ou null",
                "actions": ["action 1", "action 2"],
                "dates_cles": ["date importante 1", "date importante 2"],
                "mots_cles": ["mot clé 1", "mot clé 2", "mot clé 3"]
                }}
                Contraintes : français, professionnel, format dates JJ/MM/AAAA. Aucun texte hors JSON.
                --- COURRIER ---
                {texte}
                --- FIN ---
            """

            rec.message_post(body="⏳ Analyse IA en cours (classification, dates, aiguillage)...", message_type='notification')

            client = Anthropic(api_key=api_key)
            response = None
            for attempt in range(3):
                try:
                    response = client.messages.create(
                        model=MODEL_CLAUDE,
                        max_tokens=2048,
                        messages=[{"role": "user", "content": prompt}]
                    )
                    break
                except Exception as e:
                    if attempt == 2:
                        raise UserError(f"Erreur API Anthropic après 3 tentatives : {e}")
                    time.sleep(2 ** attempt)

            raw_text = response.content[0].text
            data = rec._extract_json(raw_text)

            if data is None:
                data = {"resume": raw_text}

            rec.resume_ai = data.get('resume', '')
            rec.object_courrier = data.get('objet', '')
            rec.priorite = data.get('priorite', 'moyenne')
            rec.service = data.get('service', '')
            rec.ai_nature = data.get('nature', '')
            rec.ai_theme = data.get('theme_affaire', '')

            nature_id = rec._find_nature(data.get('nature', ''))
            if nature_id:
                rec.nature_of_mail_id = nature_id
            if data.get('theme_affaire'):
                rec.theme_affair = data['theme_affaire']

            emission = rec._parse_french_date(data.get('date_emission', ''))
            reception = rec._parse_french_date(data.get('date_reception', ''))
            deadline = rec._parse_french_date(data.get('deadline', ''))

            if emission:
                rec.date_of_delivery = emission
            if reception:
                rec.date_of_receipt = reception
            if deadline:
                rec.deadline = deadline

            if data.get('priorite', '').lower() == 'haute':
                rec.priority = '3'
            elif data.get('priorite', '').lower() == 'basse':
                rec.priority = '2'
            else:
                rec.priority = '2'

            impute_id = rec._find_impute_by(data.get('service', ''))
            if impute_id:
                rec.impute_by_ids = impute_id

            keywords = data.get('mots_cles', [])
            similar = rec._find_similar_mails(
                keywords,
                sender_id=rec.sender_id.id if rec.sender_id else None,
                nature_id=rec.nature_of_mail_id.id if rec.nature_of_mail_id else None,
            )

            note_parts = [f"Résumé généré par {self.env.user.name}"]
            if data.get('nature'):
                note_parts.append(f"Nature: {data['nature']}")
            if data.get('service'):
                note_parts.append(f"Service: {data['service']}")
            if data.get('deadline'):
                note_parts.append(f"Date butoir: {data['deadline']}")
            if similar:
                note_parts.append(f"🔗 {len(similar)} courrier(s) similaire(s) trouvé(s)")
            if tronque:
                note_parts.append("Document tronqué à 15 000 caractères")
            rec.message_post(body=" | ".join(note_parts), message_type='notification')

            rec.message_post(
                body=f"✅ Analyse terminée : {data.get('objet', '')}",
                message_type='notification',
                subtype_xmlid='mail.mt_comment'
            )