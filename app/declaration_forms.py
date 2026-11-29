"""Déclarations DGID du Sénégal jointes au dossier.

TVA, impôt sur les sociétés, CEL sur la valeur locative et CEL sur la
valeur ajoutée. Une source remplit la ligne depuis les états. Une formule
recalcule les totaux du formulaire. Une ligne facultative peut rester vide.
"""

from __future__ import annotations


def _text(field_id, label, source=None, facultatif=False):
    return {"id": field_id, "label": label, "type": "text", "source": source, "formule": None, "facultatif": facultatif}


def _money(number, label, source="const:0", formule=None, facultatif=False, formule_sauf=None):
    return {
        "id": f"l{number}",
        "label": f"L{number} — {label}",
        "type": "money",
        "source": None if formule else source,
        "formule": formule,
        "formule_sauf": formule_sauf or [],
        "facultatif": facultatif,
        "ligne": number,
    }


def _yn(number, label):
    return {
        "id": f"l{number}",
        "label": f"L{number} — {label}",
        "type": "text",
        "source": "const:NON",
        "formule": None,
        "facultatif": False,
        "ligne": number,
    }


def _identite():
    return [
        _text("ninea", "NINEA", "societe.ninea"),
        _text("nom", "Nom du contribuable", "societe.raison_sociale"),
        _text("centre_fiscal", "Centre fiscal"),
        _text("centre_perception", "Centre de perception", facultatif=True),
        _text("etablissement", "Établissement", facultatif=True),
        _text("objet", "Objet imposable", facultatif=True),
        _text("periode", "Période d'imposition", "exercice"),
        _text("debut", "Début de la période", "debut_periode"),
        _text("fin", "Fin de la période", "fin_periode"),
        _text("date_limite_depot", "Date limite de dépôt", facultatif=True),
        _text("date_limite_paiement", "Date limite de paiement", facultatif=True),
        _text("date_soumission", "Date de soumission", facultatif=True),
        _text("adresse", "Adresse de correspondance", "societe.adresse"),
        _text("localisation", "Localisation", "societe.adresse", facultatif=True),
        _text("numero_document", "N° document", facultatif=True),
    ]


_REINTEGRATIONS = [
    (20, "Amortissements non déductibles"),
    (30, "Impôt sur les sociétés ou impôt minimum forfaitaire"),
    (40, "Provisions et charges à payer non déductibles"),
    (50, "Amendes et pénalités"),
    (60, "Fraction non déductible des loyers"),
    (70, "Intérêts excédentaires des comptes courants d'associés"),
    (80, "Taxe spéciale sur les voitures particulières des personnes morales"),
    (90, "Dons et subventions non déductibles"),
    (100, "Quote-part des frais de siège non déductible"),
    (110, "Charges concourant à la formation d'un produit exonéré"),
    (120, "Œuvres sociales au profit du personnel non déductibles"),
    (130, "Taxe sur les excédents de provisions techniques d'assurance non déductible"),
    (140, "Frais de recherche et de prospection non déductibles"),
    (150, "Sommes versées dans un régime fiscal privilégié"),
    (160, "Autres réintégrations"),
]
_DEDUCTIONS = [
    (210, "Provisions et charges déductibles"),
    (220, "Plus-values exonérées"),
    (230, "Bénéfices exonérés"),
    (240, "Provision spéciale de réévaluation de bilan"),
    (250, "Régime des sociétés mères et filiales"),
    (260, "Régime des participations"),
    (270, "Autres déductions"),
]


SEED_FORMS = [
    {
        "id": "tva",
        "titre": "Taxe sur la valeur ajoutée",
        "organisme": "DGID — déclaration de TVA",
        "fichier": "declaration-tva.pdf",
        "champs": _identite() + [
            _money(5, "Montant des opérations", "ca"),
            _money(10, "Affaires à l'exportation"),
            _money(15, "Affaires réalisées à l'intérieur non taxées"),
            _money(20, "Affaires réalisées en suspension de la TVA"),
            _money(25, "Total affaires non soumises à la TVA (L10+L15+L20)", formule="l10+l15+l20"),
            _money(30, "Prélèvements et livraisons ou prestations à soi-même"),
            _money(35, "Montant total taxable (L5-L25)", formule="l5-l25"),
            _money(40, "Montant taxable — taux réduit"),
            _money(45, "Montant taxable — taux normal (L35-L40)", formule="l35-l40"),
            _money(50, "Montant de la TVA — taux réduit (L40×10%)", formule="l40*0.10"),
            _money(55, "Montant de la TVA — taux normal (L45×18%)", formule="l45*0.18"),
            _money(60, "Montant de la TVA brute (L50+L55)", formule="l50+l55"),
            _money(65, "Affaires soumises au précompte"),
            _money(70, "Précompte de TVA"),
            _money(75, "Imputation de chèques DDI"),
            _money(76, "Total des avances (L70+L75)", formule="l70+l75"),
            _money(80, "Montant des importations du mois", "importations"),
            _money(85, "TVA acquittée sur les importations du mois", "tva_importations"),
            _money(90, "TVA acquittée sur les achats intérieurs du mois", "tva_deductible"),
            _money(91, "Déductions sur achats (L85+L90)", formule="l85+l90"),
            _money(92, "Total déductions pour le mois (L76+L91)", formule="l76+l91"),
            _money(93, "Solde total exigible pour la période", formule="max(0,l60-l92)"),
            _money(95, "Montant des remboursements demandés et accordés"),
            _money(100, "Crédit de TVA du mois précédent"),
            _money(105, "Montant total déductible pour le mois (L70+L75+L85+L90+L100)", formule="l70+l75+l85+l90+l100"),
            _money(110, "Solde total exigible (L60-L105 si positif)", formule="max(0,l60-l105)"),
            _money(115, "Crédit de TVA à reporter (L105-L60 si positif)", formule="max(0,l105-l60)"),
            _money(120, "Montant des remboursements demandés et en instruction"),
        ],
    },
    {
        "id": "is",
        "titre": "Impôt sur les sociétés",
        "organisme": "DGID — déclaration d'impôt sur les sociétés",
        "fichier": "declaration-is.pdf",
        "champs": _identite() + [
            _money(5, "Chiffre d'affaires de l'année d'imposition", "ca"),
            _money(10, "Bénéfice comptable de l'exercice", "benefice"),
            *[_money(number, label) for number, label in _REINTEGRATIONS],
            _money(190, "Total des réintégrations", formule="l10+l20+l30+l40+l50+l60+l70+l80+l90+l100+l110+l120+l130+l140+l150+l160"),
            _money(200, "Perte comptable de l'exercice", "perte"),
            *[_money(number, label) for number, label in _DEDUCTIONS],
            _money(290, "Total des déductions", formule="l200+l210+l220+l230+l240+l250+l260+l270"),
            _money(300, "Bénéfice avant imputation des déficits et amortissements réputés différés", formule="l190-l290"),
            _money(310, "Déficit avant imputation des amortissements", formule="max(0,0-l300)"),
            _money(315, "Résultat de l'exercice", formule="max(0,l300)"),
            _money(320, "Amortissements réputés différés créés au titre de l'exercice"),
            _money(330, "Déficits antérieurs imputés sur le résultat de l'exercice"),
            _money(340, "Amortissements réputés différés imputés"),
            _yn(350, "Abattement de 15 % applicable ? (réel simplifié membre d'un CGA)"),
            _money(360, "Aide fiscale à l'investissement"),
            _money(370, "Crédit d'impôt pour investissements"),
            _yn(380, "Réduction de base pour exportation ?"),
            _money(400, "Bénéfice imposable net ou après abattement", formule="si(l350,max(0,l315-l330-l340-l360-l370)*0.85,max(0,l315-l330-l340-l360-l370))"),
            _money(405, "Déficit reportable", formule="max(0,0-l300)"),
            _text("l406", "L406 — Détails du déficit reportable", facultatif=True),
            _yn(410, "Premier exercice fiscal ?"),
            _yn(415, "Entreprise franche d'exportation ?"),
            _yn(416, "Point franc, située dans une ZFI ou exonérée ?"),
            _yn(417, "Régime stabilisé (convention minière ou pétrolière) ?"),
            {
                "id": "l421",
                "label": "L421 — Taux d'imposition",
                "type": "percent",
                "source": "taux_is",
                "formule": None,
                "facultatif": False,
                "ligne": 421,
            },
            _money(422, "Retenues IRC"),
            _money(423, "Retenues RVM"),
            _money(425, "Montant d'IR retenu à la source"),
            _money(430, "Acompte BIC"),
            _money(435, "Autres retenues"),
            _money(440, "Montant payé par acompte provisionnel"),
            _money(450, "Impôt à payer", formule="l400*l421"),
            _money(460, "Impôt minimum forfaitaire"),
            _money(470, "Impôt applicable", formule="max(l450,l460)"),
            _money(480, "Impôts payés à l'avance"),
            _money(485, "Montant de remise accordée par le directeur de la DGID"),
            _money(490, "Reliquat à payer", formule="max(0,l470-l480-l485)"),
            _money(500, "Crédit reportable", formule="max(0,l480+l485-l470)"),
            _text("l520", "L520 — Associés des SCI", facultatif=True),
            _text("l530", "L530 — État nominatif des associés", facultatif=True),
        ],
    },
    {
        "id": "cel-vl",
        "titre": "CEL sur la valeur locative",
        "organisme": "DGID — contribution économique locale sur la valeur locative",
        "fichier": "declaration-cel-vl.pdf",
        "champs": _identite() + [
            _money(5, "Valeur brute des terrains imposables inscrits à l'actif du bilan", "immo_terrains"),
            _money(10, "Valeur brute des constructions imposables inscrites à l'actif du bilan", "immo_constructions"),
            _money(15, "Valeur brute des agencements et installations imposables inscrits à l'actif du bilan", "immo_agencements"),
            _money(20, "Valeur brute totale des terrains, constructions, agencements et installations (L5+L10+L15)", formule="l5+l10+l15"),
            _money(25, "Valeur locative totale des locaux inscrits au bilan (L20×7%)", formule="l20*0.07", facultatif=True),
            _yn(30, "Société à prépondérance immobilière ? (OUI ou NON)"),
            _money(35, "Valeur locative imposable des locaux des sociétés à prépondérance immobilière (L25×40%)", formule="si(l30,l25*0.40,0)"),
            _money(40, "CEL des sociétés à prépondérance immobilière (L35×20%)", formule="l35*0.20"),
            _money(45, "Loyer versé par l'exploitant locataire", facultatif=True),
            _money(50, "Loyer estimé pour les locaux occupés à titre gratuit", facultatif=True),
            _yn(55, "Établissements hôteliers et d'hébergement touristique agréés ? (OUI ou NON)"),
            _money(60, "CEL des terrains et constructions des établissements hôteliers ((L25×50%)×20%)", formule="si(l55,l25*0.50*0.20,0)"),
            _money(65, "CEL locataire ou occupant à titre gratuit des établissements hôteliers (((L45+L50)×50%)×15%)", formule="si(l55,(l45+l50)*0.50*0.15,0)", facultatif=True),
            _money(70, "Loyer perçu par le loueur professionnel"),
            _money(75, "CEL loueur professionnel (L70×20%)", formule="l70*0.20"),
            _money(80, "CEL des terrains et constructions inscrits au bilan (L25×20%)", formule="si(l30,0,si(l55,0,l25*0.20))"),
            _money(85, "CEL locataire ou occupant à titre gratuit ((L45+L50)×15%)", formule="si(l55,0,(l45+l50)*0.15)"),
            _money(90, "Nombre de mois d'activité", "mois_activite"),
            _money(95, "CEL totale à payer (L40+L60+L65+L75+L80+L85)", formule="l40+l60+l65+l75+l80+l85"),
        ],
    },
    {
        "id": "cel-va",
        "titre": "CEL sur la valeur ajoutée",
        "organisme": "DGID — contribution économique locale sur la valeur ajoutée",
        "fichier": "declaration-cel-va.pdf",
        "champs": _identite() + [
            _money(5, "Chiffre d'affaires de l'exercice précédent", "ca_precedent"),
            _money(10, "Valeur ajoutée déclarée", "valeur_ajoutee"),
            _money(15, "Valeur ajoutée imposable maximum", "valeur_ajoutee"),
            _yn(20, "Entreprise exonérée de CEL ? (OUI ou NON)"),
            _yn(25, "Activité à faible marge ou à prix réglementé ? (OUI ou NON)"),
            _yn(30, "Exploitant agréé de réseau de télécommunications ouvert au public ? (OUI ou NON)"),
            _yn(35, "Exploitant d'installations portuaires ? (OUI ou NON)"),
            _yn(40, "Entreprise sous régime du réel simplifié ? (OUI ou NON)"),
            _money(45, "Contribution minimale au taux de 0,15%", formule="si(l25,0,si(l30,0,si(l35,0,l5*0.0015)))"),
            _money(50, "Contribution minimale au taux de 0,075%", formule="si(l25,l5*0.00075,0)"),
            _money(95, "Montant de la contribution à 1%", formule="si(l20,0,si(l25,0,si(l30,0,si(l35,0,l10*0.01))))"),
            _money(105, "Montant de l'impôt à payer", formule="l95+l45+l50", formule_sauf=["l30", "l35"]),
            _text("l115", "L115 — Annexe générale", facultatif=True),
            _text("l120", "L120 — Annexe assurances", facultatif=True),
            _text("l125", "L125 — Annexe banques", facultatif=True),
        ],
    },
]


def as_records(form: dict) -> dict:
    champs = []
    for item in form["champs"]:
        champs.append(
            {
                "id": item["id"],
                "label": item["label"],
                "type": item["type"],
                "source": item.get("source"),
                "formule": item.get("formule"),
                "formule_sauf": item.get("formule_sauf") or [],
                "facultatif": bool(item.get("facultatif")),
                "ligne": item.get("ligne"),
            }
        )
    return {
        "id": form["id"],
        "titre": form["titre"],
        "organisme": form.get("organisme") or "",
        "fichier": form.get("fichier") or "",
        "champs": champs,
    }
