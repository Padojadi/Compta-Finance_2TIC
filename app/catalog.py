"""Rubriques du modèle financier et état initial.

Le classeur d'origine couvre une société de services télécoms, IT,
technologie et cybersécurité, sur cinq exercices. Les identifiants
ci-dessous sont stables : les formulaires, les pièces et les états
s'y réfèrent.
"""

from __future__ import annotations

from copy import deepcopy

from .numbers import as_int, as_rate, as_year, blank_money

ACTIVITES = [
    ("telecoms", "Télécoms / IPX / Roaming"),
    ("sms", "A2P SMS / Messaging"),
    ("connectivite", "Connectivité / Internet"),
    ("cloud", "Cloud / Datacenter"),
    ("cyber", "Cybersécurité"),
    ("it", "Services IT / Intégration"),
    ("conseil", "Conseil / Audit"),
    ("support", "Support / Maintenance"),
    ("licences", "Licences / Abonnements"),
    ("autres", "Autres services"),
]

CHARGES_NATURE = [
    ("loyers", "Loyers et charges locatives"),
    ("energie", "Énergie"),
    ("telecoms_internes", "Télécoms et connectivité interne"),
    ("assurances", "Assurances"),
    ("honoraires", "Honoraires"),
    ("deplacements", "Déplacements et missions"),
    ("marketing", "Marketing et développement"),
    ("fournitures", "Fournitures et petit équipement"),
    ("maintenance", "Maintenance"),
    ("licences_opex", "Licences et abonnements"),
    ("autres_externes", "Autres charges externes"),
]

PNL_LIGNES = [
    ("ca", "Chiffre d'affaires", False),
    ("couts_directs", "Coûts directs / achats de services", False),
    ("marge_brute", "Marge brute", True),
    ("marge_brute_pct", "Marge brute %", True),
    ("personnel", "Charges de personnel", False),
    ("autres_charges", "Autres charges opérationnelles", False),
    ("autres_impots", "Autres impôts et taxes", False),
    ("ebitda", "EBITDA", True),
    ("ebitda_pct", "EBITDA %", True),
    ("dotations", "Dotations aux amortissements", False),
    ("ebit", "EBIT / résultat d'exploitation", True),
    ("ebit_pct", "EBIT %", True),
    ("charges_financieres", "Charges financières", False),
    ("resultat_avant_impot", "Résultat avant impôt", True),
    ("impot", "Impôt sur les sociétés", False),
    ("resultat_net", "Résultat net", True),
    ("marge_nette_pct", "Marge nette %", True),
    ("dividendes", "Dividendes", True),
]

PNL_SAISIES = [
    "ca",
    "couts_directs",
    "personnel",
    "autres_charges",
    "autres_impots",
    "dotations",
    "charges_financieres",
    "impot",
]

BILAN_SAISIES = [
    "immobilisations_nettes",
    "stocks",
    "creances_clients",
    "autres_creances",
    "tresorerie",
    "dettes_financieres",
    "fournisseurs",
    "dettes_fiscales",
    "autres_passifs",
]

BUDGET_POSTES = [
    "ca",
    "couts_directs",
    "marge_brute",
    "personnel",
    "autres_charges",
    "ebitda",
    "dotations",
    "ebit",
    "charges_financieres",
    "impot",
    "resultat_net",
]

AMELIORATIONS = [
    "L'impôt sur les sociétés utilise le taux d'IS. Le classeur d'origine le calculait avec la cellule de TVA.",
    "Le bilan est articulé avec le résultat, le BFR et les flux. L'écart éventuel est isolé, il n'est plus ajouté à la trésorerie.",
    "La paie, les immobilisations, les dettes, les délais clients et fournisseurs et les pièces alimentent les états.",
    "Un SIG, un tableau de flux et un contrôle de cohérence complètent le modèle à cinq ans.",
    "Chaque pièce (PDF, Word, image) est lue. Un doublon — fichier identique, même facture ou opération déjà saisie — est signalé avec le nom des fichiers et n'est pas comptabilisé.",
    "Les formulaires DGID (TVA, impôt sur les sociétés, CEL valeur locative et CEL valeur ajoutée) sont remplis en même temps que les pièces. Les déclarations déjà faites servent de référence. Au mois n, si le mois n-1 n'a aucun mouvement, il reprend les montants du mois n-2. Un formulaire n'est validé que s'il est entièrement renseigné, hors lignes facultatives.",
    "Le compte de résultat et les soldes intermédiaires se lisent aussi mois par mois, à partir des pièces datées. Une facture en euros est convertie au cours fixe 1 EUR = 655,957 XOF.",
]


def _five(value=None):
    return [value for _ in range(5)]


def _budget_year():
    return {poste: {"montant": None, "commentaire": ""} for poste in BUDGET_POSTES}


def default_state() -> dict:
    activites = [{"id": key, "nom": label} for key, label in ACTIVITES]
    return {
        "societe": {
            "raison_sociale": "2TIC",
            "forme": "SARL",
            "secteur": "Services télécoms, IT, technologie et cybersécurité",
            "adresse": "",
            "ville": "Dakar",
            "pays": "Sénégal",
            "ninea": "",
            "rccm": "",
            "email": "",
            "telephone": "",
        },
        "hypotheses": {
            "devise": "XOF",
            "parite_eur": 655.957,
            "annee_depart": 2026,
            "taux_is": 0.30,
            "tva": 0.18,
            "dso": 60,
            "dpo": 45,
            "delai_stock": 15,
            "marge_brute_cible": 0.35,
            "croissance": [0.10, 0.10, 0.08, 0.08],
            "inflation_charges": 0.05,
            "capex_sur_ca": 0.08,
            "duree_amortissement": 5,
            "taux_distribution": 0.20,
            "tresorerie_minimale": 50_000_000,
            "tresorerie_initiale": 0,
            "capital": 0,
            "reserves": 0,
        },
        "activites": activites,
        "ca": {key: _five(None) for key, _label in ACTIVITES},
        "charges_nature": [
            {"id": key, "nom": label, "montants": _five(None)}
            for key, label in CHARGES_NATURE
        ],
        "personnel": [],
        "clients": [],
        "fournisseurs": [],
        "tresorerie": [],
        "immobilisations": [],
        "dettes": [],
        "fiscalite": [
            {"id": "is", "impot": "Impôt sur les sociétés", "base": None, "taux": None, "montant": None, "echeance": "", "paye": None, "annee": None},
            {"id": "tva", "impot": "TVA", "base": None, "taux": None, "montant": None, "echeance": "", "paye": None, "annee": None},
            {"id": "patente", "impot": "Patente", "base": None, "taux": None, "montant": None, "echeance": "", "paye": None, "annee": None},
            {"id": "cfce", "impot": "Contribution forfaitaire à la charge des employeurs", "base": None, "taux": None, "montant": None, "echeance": "", "paye": None, "annee": None},
        ],
        "projets": [],
        "journal": [],
        "budgets": [_budget_year() for _ in range(5)],
        "kpi_cibles": {
            "marge_brute_pct": 0.35,
            "ebitda_pct": 0.15,
            "marge_nette_pct": 0.08,
            "dso": 60,
            "dpo": 45,
            "tresorerie": 50_000_000,
        },
        "saisies": {
            "pnl": {key: _five(None) for key in PNL_SAISIES},
            "bilan": {key: _five(None) for key in BILAN_SAISIES},
        },
        "affichage": {"mode": "prevision", "annee": 0, "portee": "cinq"},
        "next_piece": 1,
        "demo": False,
    }


def _merge_series(incoming, length=5):
    series = list(incoming or [])
    if len(series) < length:
        series.extend([None] * (length - len(series)))
    return series[:length]


def normalize_state(data: dict | None) -> dict:
    """Complète un instantané partiel sans perdre les rubriques saisies."""
    base = default_state()
    if not isinstance(data, dict):
        return base
    societe = dict(base["societe"])
    societe.update({k: v for k, v in (data.get("societe") or {}).items() if k in societe})
    hypotheses = dict(base["hypotheses"])
    raw_h = data.get("hypotheses") or {}
    for key in ("devise",):
        if raw_h.get(key):
            hypotheses[key] = str(raw_h[key])[:12]
    try:
        hypotheses["parite_eur"] = float(raw_h.get("parite_eur") or hypotheses["parite_eur"])
    except (TypeError, ValueError):
        hypotheses["parite_eur"] = 655.957
    hypotheses["annee_depart"] = as_year(raw_h.get("annee_depart"), hypotheses["annee_depart"])
    for key, default in (
        ("taux_is", hypotheses["taux_is"]),
        ("tva", hypotheses["tva"]),
        ("marge_brute_cible", hypotheses["marge_brute_cible"]),
        ("inflation_charges", hypotheses["inflation_charges"]),
        ("capex_sur_ca", hypotheses["capex_sur_ca"]),
        ("taux_distribution", hypotheses["taux_distribution"]),
    ):
        hypotheses[key] = as_rate(raw_h.get(key), default)
    for key in ("dso", "dpo", "delai_stock", "duree_amortissement"):
        hypotheses[key] = max(0, as_int(raw_h.get(key), hypotheses[key]))
    hypotheses["duree_amortissement"] = max(1, hypotheses["duree_amortissement"])
    for key in ("tresorerie_minimale", "tresorerie_initiale", "capital", "reserves"):
        hypotheses[key] = blank_money(raw_h.get(key)) or 0
        if raw_h.get(key) in (None, ""):
            hypotheses[key] = base["hypotheses"][key]
    growth = list(raw_h.get("croissance") or hypotheses["croissance"])
    hypotheses["croissance"] = [
        as_rate(growth[i], 0.0) if i < len(growth) and growth[i] not in (None, "") else as_rate(hypotheses["croissance"][i], 0.0)
        for i in range(4)
    ]

    activites = []
    seen = set()
    for item in data.get("activites") or base["activites"]:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        key = str(item["id"])[:40]
        if key in seen:
            continue
        seen.add(key)
        activites.append({"id": key, "nom": str(item.get("nom") or key)[:80]})
    if not activites:
        activites = base["activites"]

    ca_in = data.get("ca") or {}
    ca = {}
    for act in activites:
        ca[act["id"]] = _merge_series(ca_in.get(act["id"]))

    charges = []
    incoming_charges = data.get("charges_nature")
    if not isinstance(incoming_charges, list) or not incoming_charges:
        charges = base["charges_nature"]
    else:
        for item in incoming_charges:
            if not isinstance(item, dict):
                continue
            charges.append(
                {
                    "id": str(item.get("id") or item.get("nom") or "charge")[:40],
                    "nom": str(item.get("nom") or "Charge")[:80],
                    "montants": _merge_series(item.get("montants")),
                }
            )

    def rows(key):
        value = data.get(key)
        return value if isinstance(value, list) else []

    saisies = deepcopy(base["saisies"])
    raw_saisies = data.get("saisies") or {}
    for group, keys in (("pnl", PNL_SAISIES), ("bilan", BILAN_SAISIES)):
        raw_group = raw_saisies.get(group) or {}
        for key in keys:
            saisies[group][key] = _merge_series(raw_group.get(key))

    budgets = []
    raw_budgets = data.get("budgets") if isinstance(data.get("budgets"), list) else []
    for index in range(5):
        year = _budget_year()
        if index < len(raw_budgets) and isinstance(raw_budgets[index], dict):
            for poste in BUDGET_POSTES:
                cell = raw_budgets[index].get(poste) or {}
                if isinstance(cell, dict):
                    year[poste]["montant"] = cell.get("montant")
                    year[poste]["commentaire"] = str(cell.get("commentaire") or "")[:240]
        budgets.append(year)

    kpi = dict(base["kpi_cibles"])
    for key, value in (data.get("kpi_cibles") or {}).items():
        if key in kpi and value not in (None, ""):
            kpi[key] = as_rate(value, kpi[key]) if "pct" in key else as_int(value, kpi[key])

    affichage = dict(base["affichage"])
    raw_aff = data.get("affichage") or {}
    if raw_aff.get("mode") in {"prevision", "reel", "compare"}:
        affichage["mode"] = raw_aff["mode"]
    if raw_aff.get("portee") in {"annee", "cinq"}:
        affichage["portee"] = raw_aff["portee"]
    affichage["annee"] = min(4, max(0, as_int(raw_aff.get("annee"), 0)))
    if "mois" in raw_aff and raw_aff.get("mois") not in (None, ""):
        affichage["mois"] = min(12, max(0, as_int(raw_aff.get("mois"), 0)))
    else:
        affichage["mois"] = None

    return {
        "societe": societe,
        "hypotheses": hypotheses,
        "activites": activites,
        "ca": ca,
        "charges_nature": charges or base["charges_nature"],
        "personnel": rows("personnel"),
        "clients": rows("clients"),
        "fournisseurs": rows("fournisseurs"),
        "tresorerie": rows("tresorerie"),
        "immobilisations": rows("immobilisations"),
        "dettes": rows("dettes"),
        "fiscalite": rows("fiscalite") or base["fiscalite"],
        "projets": rows("projets"),
        "journal": rows("journal"),
        "budgets": budgets,
        "kpi_cibles": kpi,
        "saisies": saisies,
        "affichage": affichage,
        "next_piece": max(1, as_int(data.get("next_piece"), 1)),
        "demo": bool(data.get("demo")),
    }
