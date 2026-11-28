"""Formulaires de déclaration livrés avec l'application.

Chaque champ dont la source est renseignée est rempli à partir des états
financiers. Les champs sans source restent à compléter avant validation.
"""

from __future__ import annotations

SEED_FORMS = [
    {
        "id": "tva",
        "titre": "Déclaration de TVA",
        "organisme": "Direction générale des impôts et des domaines",
        "champs": [
            ("raison_sociale", "Raison sociale", "text", "societe.raison_sociale"),
            ("forme", "Forme juridique", "text", "societe.forme"),
            ("ninea", "NINEA", "text", "societe.ninea"),
            ("rccm", "RCCM", "text", "societe.rccm"),
            ("adresse", "Adresse", "text", "societe.adresse"),
            ("ville", "Ville", "text", "societe.ville"),
            ("exercice", "Exercice", "text", "exercice"),
            ("devise", "Devise", "text", "devise"),
            ("ca_ht", "Chiffre d'affaires imposable HT", "money", "ca"),
            ("taux_tva", "Taux de TVA", "percent", "taux_tva"),
            ("tva_collectee", "TVA collectée", "money", "tva_collectee"),
            ("tva_deductible", "TVA déductible", "money", "tva_deductible"),
            ("tva_nette", "TVA nette à payer", "money", "tva_nette"),
            ("credit_tva", "Crédit de TVA", "money", "credit_tva"),
            ("regime", "Régime de TVA", "text", None),
            ("centre", "Centre des impôts", "text", None),
            ("date_declaration", "Date de la déclaration", "date", None),
            ("signataire", "Nom du signataire", "text", None),
            ("qualite", "Qualité du signataire", "text", None),
        ],
    },
    {
        "id": "is",
        "titre": "Déclaration d'impôt sur les sociétés",
        "organisme": "Direction générale des impôts et des domaines",
        "champs": [
            ("raison_sociale", "Raison sociale", "text", "societe.raison_sociale"),
            ("forme", "Forme juridique", "text", "societe.forme"),
            ("ninea", "NINEA", "text", "societe.ninea"),
            ("rccm", "RCCM", "text", "societe.rccm"),
            ("adresse", "Adresse", "text", "societe.adresse"),
            ("ville", "Ville", "text", "societe.ville"),
            ("exercice", "Exercice", "text", "exercice"),
            ("resultat_fiscal", "Résultat fiscal / résultat avant impôt", "money", "resultat_avant_impot"),
            ("taux_is", "Taux d'IS", "percent", "taux_is"),
            ("impot", "Impôt sur les sociétés", "money", "impot"),
            ("resultat_net", "Résultat net", "money", "resultat_net"),
            ("acomptes", "Acomptes déjà versés", "money", None),
            ("centre", "Centre des impôts", "text", None),
            ("date_declaration", "Date de la déclaration", "date", None),
            ("signataire", "Nom du signataire", "text", None),
            ("qualite", "Qualité du signataire", "text", None),
        ],
    },
    {
        "id": "salaires",
        "titre": "Déclaration des traitements, salaires et cotisations",
        "organisme": "Organismes sociaux et administration fiscale",
        "champs": [
            ("raison_sociale", "Raison sociale", "text", "societe.raison_sociale"),
            ("ninea", "NINEA", "text", "societe.ninea"),
            ("adresse", "Adresse", "text", "societe.adresse"),
            ("ville", "Ville", "text", "societe.ville"),
            ("exercice", "Exercice", "text", "exercice"),
            ("effectif", "Effectif", "int", "effectif"),
            ("masse_salariale", "Masse salariale brute", "money", "masse_salariale"),
            ("cotisations", "Cotisations sociales", "money", "cotisations"),
            ("personnel", "Charges de personnel", "money", "personnel"),
            ("centre", "Centre de dépôt", "text", None),
            ("date_declaration", "Date de la déclaration", "date", None),
            ("signataire", "Nom du signataire", "text", None),
            ("qualite", "Qualité du signataire", "text", None),
        ],
    },
    {
        "id": "liasse",
        "titre": "Déclaration annuelle de résultat",
        "organisme": "Liasse fiscale — compte de résultat et bilan",
        "champs": [
            ("raison_sociale", "Raison sociale", "text", "societe.raison_sociale"),
            ("forme", "Forme juridique", "text", "societe.forme"),
            ("ninea", "NINEA", "text", "societe.ninea"),
            ("rccm", "RCCM", "text", "societe.rccm"),
            ("adresse", "Adresse", "text", "societe.adresse"),
            ("ville", "Ville", "text", "societe.ville"),
            ("exercice", "Exercice", "text", "exercice"),
            ("devise", "Devise", "text", "devise"),
            ("ca", "Chiffre d'affaires", "money", "ca"),
            ("couts_directs", "Coûts directs", "money", "couts_directs"),
            ("personnel", "Charges de personnel", "money", "personnel"),
            ("autres_charges", "Autres charges opérationnelles", "money", "autres_charges"),
            ("dotations", "Dotations aux amortissements", "money", "dotations"),
            ("charges_financieres", "Charges financières", "money", "charges_financieres"),
            ("resultat_avant_impot", "Résultat avant impôt", "money", "resultat_avant_impot"),
            ("impot", "Impôt sur les sociétés", "money", "impot"),
            ("resultat_net", "Résultat net", "money", "resultat_net"),
            ("immobilisations", "Immobilisations nettes", "money", "immobilisations_nettes"),
            ("stocks", "Stocks", "money", "stocks"),
            ("creances", "Créances clients", "money", "creances_clients"),
            ("tresorerie", "Trésorerie", "money", "tresorerie"),
            ("total_actif", "Total actif", "money", "total_actif"),
            ("capital", "Capital", "money", "capital"),
            ("dettes_financieres", "Dettes financières", "money", "dettes_financieres"),
            ("fournisseurs", "Dettes fournisseurs", "money", "fournisseurs"),
            ("dettes_fiscales", "Dettes fiscales et sociales", "money", "dettes_fiscales"),
            ("total_passif", "Total passif", "money", "total_passif"),
            ("date_declaration", "Date de la déclaration", "date", None),
            ("signataire", "Nom du signataire", "text", None),
            ("qualite", "Qualité du signataire", "text", None),
        ],
    },
]


def as_records(form: dict) -> dict:
    """Passe les champs du tuple (id, libellé, type, source) au dictionnaire lu par l'application."""
    champs = []
    for item in form["champs"]:
        field_id, label, kind, source = item
        champs.append({"id": field_id, "label": label, "type": kind, "source": source})
    return {
        "id": form["id"],
        "titre": form["titre"],
        "organisme": form.get("organisme") or "",
        "champs": champs,
    }
