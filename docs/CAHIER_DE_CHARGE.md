# Cahier de Charge — Module Courrier MTNIT

## Thème : Classification et Assistance Automatisée des Courriers
### Cas : Ministère de la Transition Numérique et de l'Innovation Technologique (MTNIT)

---

## 1. Contexte

Le MTNIT reçoit quotidiennement des courriers qu'il faut :
- Classifier par nature, priorité, service destinataire
- Acheminer vers le bon service
- Suivre le traitement de bout en bout
- Archiver intelligemment

---

## 2. Modules du Projet

### 2.1. Module `mails_tracker` (Base)
**Gestion du cycle de vie** : Service courrier → Cabinet → Traitement → Traité

Fonctionnalités :
- Enregistrement des courriers entrants/sortants
- Workflow de validation (statuts)
- Imputation aux services
- Pièces jointes et annexes
- Impression des fiches de transmission

### 2.2. Module `courrier_ai_summary` (IA)
**Assistance intelligente** par IA (Claude Anthropic)

Fonctionnalités implémentées :

#### ✅ Classification automatique (#1)
- Détection de la **nature** du courrier (Lettre, Note, Rapport, Convention, Facture…)
- Détection du **thème/affaire**
- Attribution de la **priorité** (Haute / Moyenne / Basse)
- Proposition de **service destinataire**

#### ✅ Aiguillage intelligent (#2)
- Extraction du service/direction destinataire depuis le contenu
- Correspondance automatique avec les entités `Imputer par`
- Pré-remplissage du champ d'imputation

#### ✅ Dates intelligentes (#4)
- Extraction de la **date d'émission**
- Extraction de la **date de réception**
- Extraction du **délai/deadline**
- Support des formats : JJ/MM/AAAA, "15 mai 2026", etc.

#### ✅ Résumé automatique
- Résumé en 3-5 lignes du courrier
- Gain de temps : pas besoin de lire tout le document

---

## 3. Fonctionnalités Complémentaires Proposées

| # | Fonctionnalité | Description | Utilité |
|---|---|---|---|
| 5 | **Détection de similarité** | Compare le nouveau courrier aux existants pour trouver des doublons ou des courriers liés | Évite les redondances |
| 6 | **Génération de projet de réponse** | L'IA rédige un brouillon de réponse basé sur le courrier reçu | Accélère le traitement |
| 7 | **Tableau de bord analytique** | Statistiques : volume par service, délais moyens, goulots d'étranglement | Pilotage MTNIT |
| 8 | **Recherche sémantique** | Chercher par sens et pas seulement par mot-clé ("courrier urgent sur le budget") | Recherche intelligente |
| 9 | **Détection de ton/urgence** | Analyse si le courrier est une réclamation, demande, information, injonction | Priorisation fine |
| 10 | **Extraction des montants financiers** | Détecte les montants, budgets, devis dans les courriers | Utile pour la DAF |
| 11 | **Workflow automatique** | Routage automatique basé sur la classification IA | Zéro saisie manuelle |
| 12 | **Signature électronique** | Intégration avec un système de signature | Validation dématérialisée |

---

## 4. Architecture Technique

```
Courrier (PDF)
    ↓
[Claude API] ← clé API depuis Paramètres ou .env
    ↓
Extraction JSON : {objet, resume, nature, priorite, service, dates, theme, ...}
    ↓
Mise à jour du modèle mails.tracker :
    ├── nature_of_mail_id (classification)
    ├── theme_affair (thème)
    ├── priority (priorité étoiles)
    ├── impute_by_ids (aiguillage)
    ├── date_of_delivery (date émission)
    ├── date_of_receipt (date réception)
    ├── deadline (délai)
    └── resume_ai / object_courrier / service (champs IA)
```

---

## 5. Dépendances

- Odoo 17
- `mails_tracker` (module personnalisé)
- Python : `anthropic`, `PyPDF2`, `python-dotenv`
- API : Claude Sonnet 4 (`claude-sonnet-4-20250514`)

---

## 6. Guide d'utilisation

1. **Créer un courrier** → Joindre le PDF
2. **Cliquer "Analyser avec IA"** → L'IA analyse et remplit automatiquement :
   - Résumé, objet, service, nature, thème, dates, priorité, aiguillage
3. **Vérifier** les suggestions → Modifier si nécessaire
4. **Traiter** le courrier normalement (imputer, instruire, suivre)

---

## 7. Évolutions Futures

- Analyses par lots (plusieurs courriers à la fois)
- OCR pour les PDF scannés
- Modèle IA spécialisé sur le vocabulaire administratif MTNIT
- Interface mobile
- Dashboard temps réel
