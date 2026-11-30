"""Classeur d'états financiers, repris du modèle et complété."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .catalog import PNL_LIGNES
from .engine import build_statements

INK = "1C2B29"
PAPER = "F7F3EA"
TEAL = "0F5C56"
LINE = "E4D9C8"
TOTAL = "E7F0EE"

thin = Border(
    left=Side(style="thin", color=LINE),
    right=Side(style="thin", color=LINE),
    top=Side(style="thin", color=LINE),
    bottom=Side(style="thin", color=LINE),
)


def _fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def _header(cell, value):
    cell.value = value
    cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    cell.fill = _fill(INK)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _title(ws, text, subtitle):
    ws["A1"] = text
    ws["A1"].font = Font(name="Calibri", bold=True, size=16, color=INK)
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Calibri", italic=True, size=10, color="6E6256")
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.oddHeader.left.text = subtitle
    ws.page_setup.paperSize = ws.PAPERSIZE_A4


def _money(cell, value):
    cell.value = int(round(value or 0))
    cell.number_format = '#,##0'
    cell.font = Font(name="Calibri", size=10)
    cell.border = thin
    cell.alignment = Alignment(horizontal="right")


def _text(cell, value, bold=False, fill=None):
    cell.value = value
    cell.font = Font(name="Calibri", size=10, bold=bold, color=INK)
    cell.border = thin
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    if fill:
        cell.fill = _fill(fill)


def _widths(ws, widths):
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width


def _scenario_block(ws, start_row, title, scenario, years, lines):
    ws.cell(start_row, 1, title).font = Font(name="Calibri", bold=True, size=13, color=TEAL)
    header_row = start_row + 1
    _header(ws.cell(header_row, 1), "Poste")
    for offset, year in enumerate(years):
        _header(ws.cell(header_row, 2 + offset), str(year))
    for line_index, (key, label, total) in enumerate(lines):
        row = header_row + 1 + line_index
        percent = key.endswith("_pct")
        _text(ws.cell(row, 1), label, bold=total, fill=TOTAL if total else None)
        for offset, year in enumerate(scenario["annees"]):
            cell = ws.cell(row, 2 + offset)
            if percent:
                cell.value = year[key]
                cell.number_format = '0.0%'
                cell.font = Font(name="Calibri", size=10, italic=True)
                cell.border = thin
                cell.alignment = Alignment(horizontal="right")
            else:
                _money(cell, year[key])
            if total:
                cell.fill = _fill(TOTAL)
                cell.font = Font(name="Calibri", size=10, bold=True)
    return header_row + 1 + len(lines) + 1


def build_workbook(state: dict) -> bytes:
    statements = build_statements(state)
    years = statements["annees"]
    company = state["societe"]["raison_sociale"] or "Société"
    subtitle = f"{company} — services télécoms, IT et cybersécurité"
    workbook = Workbook()

    board = workbook.active
    board.title = "Tableau de bord"
    _title(board, "Tableau de bord", subtitle)
    _header(board.cell(4, 1), "Indicateur")
    _header(board.cell(4, 2), "Prévision année 1")
    _header(board.cell(4, 3), "Réel année 1")
    indicators = [
        ("Chiffre d'affaires", "ca"),
        ("Marge brute", "marge_brute"),
        ("EBITDA", "ebitda"),
        ("Résultat net", "resultat_net"),
        ("Trésorerie", "tresorerie"),
        ("Créances clients", "creances_clients"),
        ("Dette financière", "dettes_financieres"),
        ("Marge nette", "marge_nette_pct"),
    ]
    for index, (label, key) in enumerate(indicators):
        row = 5 + index
        _text(board.cell(row, 1), label, bold=True)
        for column, scenario in ((2, statements["prevision"]), (3, statements["reel"])):
            cell = board.cell(row, column)
            if key.endswith("_pct"):
                cell.value = scenario["annees"][0][key]
                cell.number_format = '0.0%'
                cell.border = thin
            else:
                _money(cell, scenario["annees"][0][key])
    board["A15"] = "Ce classeur reprend le modèle de gestion et corrige le taux d'IS, le bilan et les liens entre rubriques."
    board["A15"].font = Font(name="Calibri", italic=True, size=10, color="6E6256")
    board.merge_cells("A15:F16")
    _widths(board, [42, 24, 24, 24, 24, 24])

    hypotheses = workbook.create_sheet("Hypothèses")
    _title(hypotheses, "Hypothèses", subtitle)
    _header(hypotheses.cell(4, 1), "Paramètre")
    _header(hypotheses.cell(4, 2), "Valeur")
    rows = [
        ("Raison sociale", state["societe"]["raison_sociale"]),
        ("Devise", state["hypotheses"]["devise"]),
        ("Année de départ", state["hypotheses"]["annee_depart"]),
        ("Taux IS", state["hypotheses"]["taux_is"]),
        ("TVA", state["hypotheses"]["tva"]),
        ("DSO clients (jours)", state["hypotheses"]["dso"]),
        ("DPO fournisseurs (jours)", state["hypotheses"]["dpo"]),
        ("Délai stock (jours)", state["hypotheses"]["delai_stock"]),
        ("Marge brute cible", state["hypotheses"]["marge_brute_cible"]),
        ("Inflation des charges", state["hypotheses"]["inflation_charges"]),
        ("CAPEX / CA", state["hypotheses"]["capex_sur_ca"]),
        ("Durée d'amortissement", state["hypotheses"]["duree_amortissement"]),
        ("Distribution de dividendes", state["hypotheses"]["taux_distribution"]),
        ("Trésorerie minimale", state["hypotheses"]["tresorerie_minimale"]),
        ("Trésorerie initiale", state["hypotheses"]["tresorerie_initiale"]),
        ("Capital", state["hypotheses"]["capital"]),
        ("Réserves", state["hypotheses"]["reserves"]),
    ]
    for index, (label, value) in enumerate(rows):
        _text(hypotheses.cell(5 + index, 1), label)
        cell = hypotheses.cell(5 + index, 2, value)
        cell.border = thin
        cell.font = Font(name="Calibri", size=10)
        if isinstance(value, float) and value <= 1:
            cell.number_format = '0.00%'
        elif isinstance(value, int) and abs(value) > 366:
            cell.number_format = '#,##0'
    growth = state["hypotheses"]["croissance"]
    for index, rate in enumerate(growth):
        _text(hypotheses.cell(23 + index, 1), f"Croissance CA année {index + 2}")
        cell = hypotheses.cell(23 + index, 2, rate)
        cell.number_format = '0.00%'
        cell.border = thin
    _widths(hypotheses, [46, 28])

    revenue = workbook.create_sheet("CA par activité")
    _title(revenue, "CA par activité", subtitle)
    _header(revenue.cell(4, 1), "Activité")
    for offset, year in enumerate(years):
        _header(revenue.cell(4, 2 + offset), str(year))
    for index, activity in enumerate(state["activites"]):
        _text(revenue.cell(5 + index, 1), activity["nom"])
        series = state["ca"].get(activity["id"]) or [None] * 5
        for offset in range(5):
            raw = series[offset]
            if raw in (None, ""):
                _text(revenue.cell(5 + index, 2 + offset), "—")
            else:
                _money(revenue.cell(5 + index, 2 + offset), raw)
    total_row = 5 + len(state["activites"])
    _text(revenue.cell(total_row, 1), "TOTAL CA prévisionnel", bold=True, fill=TOTAL)
    for offset, value in enumerate(statements["details"]["ca_prevision"]):
        _money(revenue.cell(total_row, 2 + offset), value)
        revenue.cell(total_row, 2 + offset).fill = _fill(TOTAL)
        revenue.cell(total_row, 2 + offset).font = Font(name="Calibri", bold=True, size=10)
    _widths(revenue, [40, 18, 18, 18, 18, 18])

    pnl = workbook.create_sheet("Compte de résultat")
    _title(pnl, "Compte de résultat", subtitle)
    cursor = _scenario_block(pnl, 4, "Prévisionnel", statements["prevision"], years, PNL_LIGNES)
    _scenario_block(pnl, cursor + 1, "Réel — pièces, saisies, sinon prévision", statements["reel"], years, PNL_LIGNES)
    _widths(pnl, [46, 18, 18, 18, 18, 18])

    sig_lines = [
        ("ca", "Ventes de services", False),
        ("couts_directs", "Coûts directs", False),
        ("marge_brute", "Marge brute", True),
        ("autres_charges", "Charges externes", False),
        ("personnel", "Charges de personnel", False),
        ("autres_impots", "Autres impôts et taxes", False),
        ("ebitda", "Excédent brut d'exploitation", True),
        ("dotations", "Dotations", False),
        ("ebit", "Résultat d'exploitation", True),
        ("charges_financieres", "Charges financières", False),
        ("resultat_avant_impot", "Résultat courant", True),
        ("impot", "Impôt sur les sociétés", False),
        ("resultat_net", "Résultat net", True),
    ]
    sig = workbook.create_sheet("SIG")
    _title(sig, "Soldes intermédiaires de gestion", subtitle)
    _scenario_block(sig, 4, "Prévisionnel", statements["prevision"], years, sig_lines)
    _widths(sig, [46, 18, 18, 18, 18, 18])

    balance_lines = [
        ("immobilisations_nettes", "Immobilisations nettes", False),
        ("stocks", "Stocks", False),
        ("creances_clients", "Créances clients", False),
        ("autres_creances", "Autres créances", False),
        ("tresorerie", "Trésorerie", False),
        ("ecart_actif", "Écart de rapprochement (actif)", False),
        ("total_actif", "TOTAL ACTIF", True),
        ("capital", "Capital", False),
        ("reserves", "Réserves", False),
        ("report_a_nouveau", "Report à nouveau", False),
        ("resultat_net", "Résultat de l'exercice", False),
        ("dividendes", "Dividendes à déduire", False),
        ("dettes_financieres", "Dettes financières", False),
        ("fournisseurs", "Fournisseurs", False),
        ("dettes_fiscales", "Dettes fiscales et sociales", False),
        ("autres_passifs", "Autres passifs", False),
        ("ecart_passif", "Écart de rapprochement (passif)", False),
        ("total_passif", "TOTAL PASSIF", True),
    ]
    balance = workbook.create_sheet("Bilan")
    _title(balance, "Bilan", subtitle)
    cursor = _scenario_block(balance, 4, "Prévisionnel", statements["prevision"], years, balance_lines)
    _scenario_block(balance, cursor + 1, "Réel", statements["reel"], years, balance_lines)
    _widths(balance, [46, 18, 18, 18, 18, 18])

    flow_lines = [
        ("ebitda", "EBITDA", False),
        ("variation_bfr", "Variation du besoin en fonds de roulement", False),
        ("flux_exploitation", "Flux d'exploitation", True),
        ("capex", "Investissements", False),
        ("flux_investissement", "Flux d'investissement", True),
        ("dividendes", "Dividendes", False),
        ("flux_financement", "Flux de financement", True),
        ("variation_tresorerie", "Variation de trésorerie", True),
        ("tresorerie_ouverture", "Trésorerie d'ouverture", False),
        ("tresorerie_theorique", "Trésorerie de clôture théorique", False),
        ("tresorerie", "Trésorerie retenue", True),
    ]
    flow = workbook.create_sheet("Trésorerie")
    _title(flow, "Flux et journal de trésorerie", subtitle)
    cursor = _scenario_block(flow, 4, "Flux prévisionnels", statements["prevision"], years, flow_lines)
    _list_sheet_rows(
        flow,
        cursor + 1,
        ["Date", "Libellé", "Encaissements", "Décaissements", "Catégorie", "Projet", "Fichier"],
        [
            [row.get("date"), row.get("libelle"), row.get("encaissements"), row.get("decaissements"), row.get("categorie"), row.get("projet"), row.get("fichier")]
            for row in state["tresorerie"]
        ],
    )
    _widths(flow, [46, 18, 18, 18, 18, 22, 28])

    bfr = workbook.create_sheet("BFR")
    _title(bfr, "Besoin en fonds de roulement", subtitle)
    bfr_lines = [
        ("stocks", "Stocks", False),
        ("creances_clients", "Créances clients", False),
        ("autres_creances", "Autres créances", False),
        ("fournisseurs", "Fournisseurs", False),
        ("dettes_fiscales", "Dettes fiscales et sociales", False),
        ("bfr", "BFR", True),
        ("variation_bfr", "Variation du BFR d'exploitation", False),
    ]
    _scenario_block(bfr, 4, "Prévisionnel", statements["prevision"], years, bfr_lines)
    _widths(bfr, [52, 18, 18, 18, 18, 18])

    _register(
        workbook,
        "Immobilisations",
        subtitle,
        ["Actif", "Date", "Valeur brute", "Durée", "Projet", "Fichier"],
        [[row.get("actif"), row.get("date_acquisition"), row.get("valeur_brute"), row.get("duree"), row.get("projet"), row.get("fichier")] for row in state["immobilisations"]],
    )
    _register(
        workbook,
        "Dette & financements",
        subtitle,
        ["Prêteur", "Type", "Montant initial", "Solde", "Taux", "Échéance", "Mensualité", "Garantie"],
        [[row.get("preteur"), row.get("type"), row.get("montant_initial"), row.get("solde"), row.get("taux"), row.get("echeance"), row.get("mensualite"), row.get("garantie")] for row in state["dettes"]],
    )
    _register(
        workbook,
        "Clients & créances",
        subtitle,
        ["Client", "Contrat", "Facture", "Date", "Échéance", "HT", "TVA", "TTC", "Encaissement", "Statut", "Fichier"],
        [[row.get("client"), row.get("contrat"), row.get("facture"), row.get("date_facture"), row.get("echeance"), row.get("montant_ht"), row.get("tva"), row.get("ttc"), row.get("encaissement"), row.get("statut"), row.get("fichier")] for row in state["clients"]],
    )
    _register(
        workbook,
        "Fournisseurs",
        subtitle,
        ["Fournisseur", "Contrat", "Facture", "Date", "Échéance", "HT", "TVA", "TTC", "Paiement", "Nature", "Statut", "Fichier"],
        [[row.get("fournisseur"), row.get("contrat"), row.get("facture"), row.get("date_facture"), row.get("echeance"), row.get("montant_ht"), row.get("tva"), row.get("ttc"), row.get("paiement"), row.get("nature"), row.get("statut"), row.get("fichier")] for row in state["fournisseurs"]],
    )

    charges = workbook.create_sheet("Charges par nature")
    _title(charges, "Charges par nature", subtitle)
    _header(charges.cell(4, 1), "Nature")
    for offset, year in enumerate(years):
        _header(charges.cell(4, 2 + offset), str(year))
    for index, row in enumerate(state["charges_nature"]):
        _text(charges.cell(5 + index, 1), row["nom"])
        for offset, value in enumerate(statements["details"]["charges"].get(row["id"]) or [0] * 5):
            _money(charges.cell(5 + index, 2 + offset), value)
    _widths(charges, [42, 18, 18, 18, 18, 18])

    _register(
        workbook,
        "Charges de personnel",
        subtitle,
        ["Fonction", "Effectif", "Salaire mensuel", "Charges sociales", "Année"],
        [[row.get("fonction"), row.get("effectif"), row.get("salaire_mensuel"), row.get("charges_pct"), row.get("annee")] for row in state["personnel"]],
    )
    _register(
        workbook,
        "Fiscalité",
        subtitle,
        ["Impôt / taxe", "Base", "Taux", "Montant", "Échéance", "Payé", "Année"],
        [[row.get("impot"), row.get("base"), row.get("taux"), row.get("montant"), row.get("echeance"), row.get("paye"), row.get("annee")] for row in state["fiscalite"]],
    )

    kpis = workbook.create_sheet("KPIs")
    _title(kpis, "Indicateurs", subtitle)
    _header(kpis.cell(4, 1), "Indicateur")
    for offset, year in enumerate(years):
        _header(kpis.cell(4, 2 + offset), str(year))
    _header(kpis.cell(4, 7), "Cible")
    for index, item in enumerate(statements["kpis"]["prevision"]):
        _text(kpis.cell(5 + index, 1), item["label"])
        for offset, value in enumerate(item["valeurs"]):
            cell = kpis.cell(5 + index, 2 + offset)
            if value is None:
                _text(cell, "—")
            elif item["pourcent"]:
                cell.value = value
                cell.number_format = '0.0%'
                cell.border = thin
            else:
                _money(cell, value)
        target = kpis.cell(5 + index, 7, item.get("cible"))
        target.border = thin
    _widths(kpis, [36, 16, 16, 16, 16, 16, 16])

    budget = workbook.create_sheet("Budget vs Réel")
    _title(budget, "Budget vs réel", subtitle)
    _header(budget.cell(4, 1), "Poste")
    _header(budget.cell(4, 2), "Budget")
    _header(budget.cell(4, 3), "Réel")
    _header(budget.cell(4, 4), "Écart")
    _header(budget.cell(4, 5), "Écart %")
    _header(budget.cell(4, 6), "Commentaire")
    sheet = statements["budget"][state["affichage"]["annee"]]
    budget["A3"] = f"Exercice {sheet['annee']}"
    for index, line in enumerate(sheet["lignes"]):
        row = 5 + index
        _text(budget.cell(row, 1), line["label"], bold=True)
        if line["budget"] is None:
            _text(budget.cell(row, 2), "—")
        else:
            _money(budget.cell(row, 2), line["budget"])
        _money(budget.cell(row, 3), line["reel"])
        if line["ecart"] is None:
            _text(budget.cell(row, 4), "—")
            _text(budget.cell(row, 5), "—")
        else:
            _money(budget.cell(row, 4), line["ecart"])
            cell = budget.cell(row, 5, line["ecart_pct"])
            cell.number_format = '0.0%'
            cell.border = thin
        _text(budget.cell(row, 6), line["commentaire"])
    _widths(budget, [40, 18, 18, 18, 14, 40])

    forecast = workbook.create_sheet("Prévisions 5 ans")
    _title(forecast, "Prévisions 5 ans", subtitle)
    preview_lines = [item for item in PNL_LIGNES if item[0] in {"ca", "marge_brute", "ebitda", "ebit", "resultat_net", "tresorerie"} or item[0] in {"ca", "marge_brute", "ebitda", "resultat_net"}]
    # tresorerie is not a PNL line; add it via balance fields
    preview = [item for item in PNL_LIGNES if item[0] in {"ca", "marge_brute", "marge_brute_pct", "ebitda", "ebitda_pct", "resultat_net", "marge_nette_pct"}]
    preview += [("tresorerie", "Trésorerie", True), ("bfr", "BFR", False), ("dette_nette", "Dette nette", False)]
    _scenario_block(forecast, 4, "Trajectoire prévisionnelle", statements["prevision"], years, preview)
    _widths(forecast, [42, 18, 18, 18, 18, 18])

    _register(
        workbook,
        "Projets & contrats",
        subtitle,
        ["Client", "Projet", "Type", "Valeur", "Début", "Fin", "CA prévu", "CA réalisé", "Marge prévue", "Marge réalisée", "Statut"],
        [[row.get("client"), row.get("projet"), row.get("type"), row.get("valeur_contrat"), row.get("date_debut"), row.get("date_fin"), row.get("ca_prevu"), row.get("ca_realise"), row.get("marge_prevue"), row.get("marge_realisee"), row.get("statut")] for row in state["projets"]],
    )
    _register(
        workbook,
        "Journal comptable",
        subtitle,
        ["Date", "N° pièce", "Compte", "Libellé", "Débit", "Crédit", "Centre", "Projet", "Fichier"],
        [[row.get("date"), row.get("piece"), row.get("compte"), row.get("libelle"), row.get("debit"), row.get("credit"), row.get("centre"), row.get("projet"), row.get("fichier")] for row in state["journal"]],
    )

    controls = workbook.create_sheet("Contrôles")
    _title(controls, "Contrôles de cohérence", subtitle)
    _header(controls.cell(4, 1), "Niveau")
    _header(controls.cell(4, 2), "Message")
    if not statements["controles"]:
        _text(controls.cell(5, 1), "OK")
        _text(controls.cell(5, 2), "Aucun écart signalé.")
    for index, item in enumerate(statements["controles"]):
        _text(controls.cell(5 + index, 1), item["niveau"])
        _text(controls.cell(5 + index, 2), item["message"])
    _widths(controls, [18, 120])

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _list_sheet_rows(ws, start, headers, rows):
    for offset, header in enumerate(headers):
        _header(ws.cell(start, 1 + offset), header)
    if not rows:
        _text(ws.cell(start + 1, 1), "Aucune ligne")
        return
    for row_index, values in enumerate(rows):
        for column, value in enumerate(values):
            cell = ws.cell(start + 1 + row_index, 1 + column)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and abs(float(value)) >= 1000:
                _money(cell, value)
            else:
                _text(cell, "" if value is None else value)


def _register(workbook, title, subtitle, headers, rows):
    ws = workbook.create_sheet(title[:31])
    _title(ws, title, subtitle)
    _list_sheet_rows(ws, 4, headers, rows)
    _widths(ws, [24] * max(6, len(headers)))
    ws.column_dimensions["A"].width = 32
    return ws
