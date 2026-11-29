"""Moteur des états financiers.

Deux scénarios sont produits à partir des mêmes rubriques :

- prévisionnel : activités, barèmes, paie, grille de charges, registre
  d'immobilisations et dettes ;
- réel : saisie directe, sinon pièces comptables, sinon le prévisionnel.

La trésorerie théorique est déroulée à partir du résultat, du BFR et des
flux. Le bilan publié reste additif. S'il reste un écart — ouverture non
équilibrée, journal de banque différent du flux théorique, ajustement de
trésorerie — il est isolé sur la ligne « Écart de rapprochement ».
"""

from __future__ import annotations

from datetime import date

from .catalog import BUDGET_POSTES, PNL_LIGNES, normalize_state
from .numbers import blank_money, money, ratio

SKIP_STATUS = {"annule", "annulee", "annulée", "brouillon"}


def _fold(value: str) -> str:
    import unicodedata

    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return text.lower()


def _is_tax_row(name: str) -> bool:
    label = _fold(name)
    return "impot sur" in label or "benefice" in label or label.strip() in {"is", "impot"}


def _is_vat_row(name: str) -> bool:
    return "tva" in _fold(name)


def _status_ok(row: dict) -> bool:
    return str(row.get("statut") or "emise").strip().lower() not in SKIP_STATUS


def _year_index(row: dict, years: list[int], date_keys: tuple[str, ...]) -> tuple[int | None, str]:
    for key in date_keys:
        raw = row.get(key)
        if not raw:
            continue
        try:
            year = int(str(raw)[:4])
        except ValueError:
            continue
        if year in years:
            return years.index(year), "date"
        return None, "hors"
    raw_year = row.get("annee")
    if raw_year not in (None, ""):
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            return 0, "sans_date"
        if year in years:
            return years.index(year), "annee"
        return None, "hors"
    return 0, "sans_date"


def _dedupe(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    seen: set[str] = set()
    kept, skipped = [], []
    for row in rows:
        number = "".join(char for char in str(row.get("facture") or "").upper() if char.isalnum())
        if number:
            if number in seen:
                skipped.append(row)
                continue
            seen.add(number)
        kept.append(row)
    return kept, skipped


def _forecast_ca(state: dict) -> tuple[list[int], list[bool]]:
    hypotheses = state["hypotheses"]
    growth = hypotheses["croissance"]
    totals: list[int | None] = []
    for index in range(5):
        entered = False
        total = 0
        for activity in state["activites"]:
            series = state["ca"].get(activity["id"]) or [None] * 5
            raw = series[index] if index < len(series) else None
            if raw not in (None, ""):
                entered = True
                total += money(raw)
        totals.append(total if entered else None)
    projected = [False] * 5
    if totals[0] is None:
        totals[0] = 0
    for index in range(1, 5):
        if totals[index] is None:
            rate = growth[index - 1] if index - 1 < len(growth) else 0
            totals[index] = money((totals[index - 1] or 0) * (1 + rate))
            projected[index] = True
    return [int(value or 0) for value in totals], projected


def _personnel(state: dict, years: list[int]) -> tuple[list[int], list[float], list[dict]]:
    inflation = state["hypotheses"]["inflation_charges"]
    costs = [0] * 5
    headcount = [0.0] * 5
    details = []
    for row in state["personnel"]:
        base = float(row.get("effectif") or 0) * float(row.get("salaire_mensuel") or 0) * 12 * (1 + float(row.get("charges_pct") or 0))
        per_year = [0] * 5
        raw_year = row.get("annee")
        if raw_year in (None, ""):
            for index in range(5):
                per_year[index] = money(base * ((1 + inflation) ** index))
                headcount[index] += float(row.get("effectif") or 0)
        else:
            try:
                year = int(raw_year)
            except (TypeError, ValueError):
                year = years[0]
            if year in years:
                index = years.index(year)
                per_year[index] = money(base)
                headcount[index] += float(row.get("effectif") or 0)
        for index in range(5):
            costs[index] += per_year[index]
        details.append({**row, "cout_par_annee": per_year, "cout_annuel": per_year[0]})
    return costs, headcount, details


def _charge_grid(state: dict) -> tuple[list[int], dict]:
    inflation = state["hypotheses"]["inflation_charges"]
    totals = [0] * 5
    by_id = {}
    for row in state["charges_nature"]:
        amounts = list(row.get("montants") or [])
        expanded = []
        last = None
        last_index = None
        for index in range(5):
            raw = amounts[index] if index < len(amounts) else None
            if raw not in (None, ""):
                last = money(raw)
                last_index = index
                expanded.append(last)
            elif last is not None:
                expanded.append(money(last * ((1 + inflation) ** (index - last_index))))
            else:
                expanded.append(0)
        by_id[row.get("id")] = expanded
        for index in range(5):
            totals[index] += expanded[index]
    return totals, by_id


def _schedule_asset(value: int, life: int, acquired: int, years: list[int]):
    life = max(int(life or 1), 1)
    value = money(value)
    if value <= 0:
        return [0] * 5, [0] * 5, 0, [0] * 5
    annual = value // life
    parts = [annual] * life
    parts[-1] = value - annual * (life - 1)
    start = years[0]
    depreciation = [0] * 5
    capex = [0] * 5
    opening = 0
    if acquired < start:
        elapsed = min(max(start - acquired, 0), life)
        opening = value - sum(parts[:elapsed])
        for step in range(elapsed, life):
            year = acquired + step
            if year in years:
                depreciation[years.index(year)] += parts[step]
    elif acquired > years[-1]:
        return depreciation, capex, 0, [0] * 5
    else:
        capex[years.index(acquired)] += value
        for step in range(life):
            year = acquired + step
            if year in years:
                depreciation[years.index(year)] += parts[step]
    net = []
    running = opening
    for index in range(5):
        running += capex[index] - depreciation[index]
        net.append(running)
    return depreciation, capex, opening, net


def _asset_year(row: dict, years: list[int]) -> int:
    raw = row.get("date_acquisition") or row.get("annee") or ""
    try:
        return int(str(raw)[:4])
    except ValueError:
        return years[0]


def _assets(state: dict, years: list[int], ca: list[int]):
    hypotheses = state["hypotheses"]
    details = []
    depreciation = [0] * 5
    capex = [0] * 5
    opening = 0
    net = [0] * 5
    if state["immobilisations"]:
        source = "registre"
        for row in state["immobilisations"]:
            life = int(row.get("duree") or hypotheses["duree_amortissement"] or 5)
            da, cx, opened, vnc = _schedule_asset(row.get("valeur_brute"), life, _asset_year(row, years), years)
            opening += opened
            for index in range(5):
                depreciation[index] += da[index]
                capex[index] += cx[index]
                net[index] += vnc[index]
            details.append({**row, "dotation": da, "amortissement_annuel": next((item for item in da if item), da[0]), "vnc": vnc})
    else:
        source = "bareme"
        for index, revenue in enumerate(ca):
            amount = money(revenue * hypotheses["capex_sur_ca"])
            if amount <= 0:
                continue
            da, cx, opened, vnc = _schedule_asset(amount, hypotheses["duree_amortissement"], years[index], years)
            opening += opened
            for cursor in range(5):
                depreciation[cursor] += da[cursor]
                capex[cursor] += cx[cursor]
                net[cursor] += vnc[cursor]
    return {"dotations": depreciation, "capex": capex, "ouverture": opening, "nettes": net, "source": source, "details": details}


def _debts(state: dict, years: list[int]):
    balances = [0] * 5
    interest = [0] * 5
    for row in state["dettes"]:
        balance = row.get("solde")
        if balance in (None, ""):
            balance = row.get("montant_initial")
        balance = money(balance)
        rate = float(row.get("taux") or 0)
        if rate > 1:
            rate = rate / 100.0
        raw_end = row.get("echeance") or ""
        end_year = None
        if raw_end:
            try:
                end_year = int(str(raw_end)[:4])
            except ValueError:
                end_year = None
        for index, year in enumerate(years):
            if end_year is not None and year > end_year:
                continue
            balances[index] += balance
            interest[index] += money(balance * rate)
    opening = balances[0]
    return balances, interest, opening


def _invoice_views(rows: list[dict], years: list[int], paid_key: str):
    active = [row for row in rows if _status_ok(row)]
    kept, skipped = _dedupe(active)
    ht = [0] * 5
    tva = [0] * 5
    counts = [0] * 5
    hors, undated = [], []
    enriched = []
    for row in kept:
        index, flag = _year_index(row, years, ("date_facture", "date"))
        if flag == "hors":
            hors.append(row)
            continue
        if flag == "sans_date":
            undated.append(row)
        if index is None:
            continue
        amount_ht = money(row.get("montant_ht"))
        amount_tva = money(row.get("tva"))
        amount_ttc = money(row.get("ttc"))
        if not amount_ttc:
            amount_ttc = amount_ht + amount_tva
        if amount_ht and not amount_tva and amount_ttc:
            amount_tva = amount_ttc - amount_ht
        paid = money(row.get(paid_key))
        remaining = max(0, amount_ttc - paid)
        ht[index] += amount_ht
        tva[index] += amount_tva
        counts[index] += 1
        enriched.append({**row, "reste": remaining, "annee_index": index, "ttc_calcule": amount_ttc})
    open_balances = [0] * 5
    for index, year in enumerate(years):
        for item in enriched:
            if years[item["annee_index"]] <= year and item["reste"] > 0:
                open_balances[index] += item["reste"]
    return {
        "ht": ht,
        "tva": tva,
        "counts": counts,
        "open": open_balances,
        "hors": hors,
        "undated": undated,
        "skipped": skipped,
        "rows": enriched,
        "present": bool(kept),
    }


def _fiscalite(state: dict, years: list[int], rate: float):
    is_override = [None] * 5
    is_paid = [0] * 5
    vat_paid = [0] * 5
    other_expense = [0] * 5
    other_paid = [0] * 5
    details = []
    for row in state["fiscalite"]:
        index, flag = _year_index(row, years, ("echeance",))
        base = blank_money(row.get("base"))
        raw_rate = row.get("taux")
        row_rate = None if raw_rate in (None, "") else float(raw_rate)
        if row_rate is not None and row_rate > 1:
            row_rate = row_rate / 100.0
        explicit = blank_money(row.get("montant"))
        computed = explicit
        if computed is None and base is not None:
            computed = money(base * (row_rate if row_rate is not None else rate))
        paid = money(row.get("paye"))
        usable = flag != "hors" and computed is not None
        target = index if index is not None else None
        if usable and target is not None:
            if _is_tax_row(row.get("impot") or ""):
                is_override[target] = computed
                is_paid[target] += paid
            elif _is_vat_row(row.get("impot") or ""):
                vat_paid[target] += paid
            else:
                other_expense[target] += computed or 0
                other_paid[target] += paid
        details.append(
            {
                **row,
                "montant_calcule": computed,
                "solde": None if computed is None else max(0, computed - paid),
                "annee_index": target,
            }
        )
    return {
        "is_override": is_override,
        "is_paid": is_paid,
        "vat_paid": vat_paid,
        "autres": other_expense,
        "autres_payes": other_paid,
        "details": details,
    }


def _pick(override, actual, actual_on: bool, fallback, fallback_source: str, actual_source: str = "pieces"):
    if override is not None:
        return override, "saisie"
    if actual_on:
        return actual, actual_source
    return fallback, fallback_source


def _scenario(state: dict, mode: str, years: list[int], shared: dict) -> dict:
    hypotheses = state["hypotheses"]
    ca_forecast = shared["ca"]
    personnel = shared["personnel"]
    grid = shared["grid"]
    assets = shared["assets"]
    debt_balances, interest, opening_debt = shared["debt"]
    clients = shared["clients"]
    suppliers = shared["suppliers"]
    fiscal = shared["fiscal"]
    use_books = mode == "reel"
    saisies_pnl = state["saisies"]["pnl"] if use_books else {}
    saisies_bs = state["saisies"]["bilan"] if use_books else {}

    direct_supplier = [0] * 5
    external_supplier = [0] * 5
    supplier_year = [False] * 5
    if use_books:
        for row in suppliers["rows"]:
            if row.get("nature") == "immobilisation":
                supplier_year[row["annee_index"]] = True
                continue
            supplier_year[row["annee_index"]] = True
            if row.get("nature") == "direct":
                direct_supplier[row["annee_index"]] += money(row.get("montant_ht"))
            else:
                external_supplier[row["annee_index"]] += money(row.get("montant_ht"))

    years_out = []
    cash = money(hypotheses["tresorerie_initiale"])
    previous_wc = 0
    previous_vat_liability = 0
    previous_vat_credit = 0
    previous_debt = opening_debt
    vat_position = 0
    is_liability = 0
    other_liability = 0
    report = 0
    for index, year in enumerate(years):
        ca_value, ca_source = _pick(
            blank_money((saisies_pnl.get("ca") or [None] * 5)[index]) if use_books else None,
            clients["ht"][index],
            use_books and clients["counts"][index] > 0,
            ca_forecast[index],
            "prevision",
        )
        direct_formula = money(ca_value * (1 - hypotheses["marge_brute_cible"]))
        direct, direct_source = _pick(
            blank_money((saisies_pnl.get("couts_directs") or [None] * 5)[index]) if use_books else None,
            direct_supplier[index],
            use_books and supplier_year[index],
            direct_formula,
            "bareme",
        )
        payroll_value, payroll_source = _pick(
            blank_money((saisies_pnl.get("personnel") or [None] * 5)[index]) if use_books else None,
            personnel[index],
            False,
            personnel[index],
            "paie" if any(personnel) else "prevision",
        )
        external, external_source = _pick(
            blank_money((saisies_pnl.get("autres_charges") or [None] * 5)[index]) if use_books else None,
            external_supplier[index],
            use_books and supplier_year[index],
            grid[index],
            "grille",
        )
        other_taxes, other_tax_source = _pick(
            blank_money((saisies_pnl.get("autres_impots") or [None] * 5)[index]) if use_books else None,
            fiscal["autres"][index],
            fiscal["autres"][index] > 0,
            fiscal["autres"][index],
            "fiscalite" if fiscal["autres"][index] else "prevision",
            "fiscalite",
        )
        depreciation, depreciation_source = _pick(
            blank_money((saisies_pnl.get("dotations") or [None] * 5)[index]) if use_books else None,
            assets["dotations"][index],
            False,
            assets["dotations"][index],
            assets["source"],
        )
        financial, financial_source = _pick(
            blank_money((saisies_pnl.get("charges_financieres") or [None] * 5)[index]) if use_books else None,
            interest[index],
            False,
            interest[index],
            "dette" if any(interest) else "prevision",
        )
        gross = ca_value - direct
        ebitda = gross - payroll_value - external - other_taxes
        ebit = ebitda - depreciation
        before_tax = ebit - financial
        computed_tax = money(max(0, before_tax) * hypotheses["taux_is"])
        if fiscal["is_override"][index] is not None:
            computed_tax = fiscal["is_override"][index]
            tax_source = "fiscalite"
        else:
            tax_source = "bareme"
        tax_value, tax_source = _pick(
            blank_money((saisies_pnl.get("impot") or [None] * 5)[index]) if use_books else None,
            computed_tax,
            False,
            computed_tax,
            tax_source,
        )
        net = before_tax - tax_value
        dividends = money(max(0, net) * hypotheses["taux_distribution"])
        capex = assets["capex"][index]

        collected = clients["tva"][index] if use_books else 0
        deductible = suppliers["tva"][index] if use_books else 0
        vat_position += collected - deductible - fiscal["vat_paid"][index]
        vat_liability = max(0, vat_position)
        vat_credit = max(0, -vat_position)
        is_liability = max(0, is_liability + tax_value - fiscal["is_paid"][index])
        other_liability = max(0, other_liability + other_taxes - fiscal["autres_payes"][index])

        if use_books and clients["present"]:
            receivables, receivables_source = clients["open"][index], "pieces"
        else:
            receivables, receivables_source = money(ca_value * hypotheses["dso"] / 365), "delai"
        if use_books and suppliers["present"]:
            payables, payables_source = suppliers["open"][index], "pieces"
        else:
            payables, payables_source = money((direct + external) * hypotheses["dpo"] / 365), "delai"
        inventory, inventory_source = money(direct * hypotheses["delai_stock"] / 365), "delai"
        other_receivables, other_receivables_source = vat_credit, "pieces" if vat_credit else "prevision"
        other_liabilities = 0
        financial_debt, debt_source = debt_balances[index], "dette"
        fixed_assets = assets["nettes"][index]
        # Les dotations ajustées à la main remplacent la dotation de l'année
        # dans le résultat et dans la valeur nette, pour rester articulé.
        if depreciation != assets["dotations"][index]:
            fixed_assets += assets["dotations"][index] - depreciation

        if use_books:
            override_map = {
                "immobilisations_nettes": "fixed_assets",
                "stocks": "inventory",
                "creances_clients": "receivables",
                "autres_creances": "other_receivables",
                "dettes_financieres": "financial_debt",
                "fournisseurs": "payables",
                "autres_passifs": "other_liabilities",
            }
            local = {
                "fixed_assets": fixed_assets,
                "inventory": inventory,
                "receivables": receivables,
                "other_receivables": other_receivables,
                "financial_debt": financial_debt,
                "payables": payables,
                "other_liabilities": other_liabilities,
            }
            sources_bs = {
                "fixed_assets": depreciation_source,
                "inventory": inventory_source,
                "receivables": receivables_source,
                "other_receivables": other_receivables_source,
                "financial_debt": debt_source,
                "payables": payables_source,
                "other_liabilities": "prevision",
            }
            for key, local_key in override_map.items():
                forced = blank_money((saisies_bs.get(key) or [None] * 5)[index])
                if forced is not None:
                    local[local_key] = forced
                    sources_bs[local_key] = "saisie"
            fixed_assets = local["fixed_assets"]
            inventory = local["inventory"]
            receivables = local["receivables"]
            other_receivables = local["other_receivables"]
            financial_debt = local["financial_debt"]
            payables = local["payables"]
            other_liabilities = local["other_liabilities"]
            forced_tax_debt = blank_money((saisies_bs.get("dettes_fiscales") or [None] * 5)[index])
        else:
            sources_bs = {}
            forced_tax_debt = None

        working_capital = inventory + receivables + other_receivables - payables - other_liabilities
        delta_wc = working_capital - previous_wc
        operating_cash = (
            net
            + tax_value
            + depreciation
            - delta_wc
            - fiscal["is_paid"][index]
            + (vat_liability - previous_vat_liability)
            - (vat_credit - previous_vat_credit)
            + (other_taxes - fiscal["autres_payes"][index])
        )
        debt_delta = financial_debt - previous_debt if debt_source != "saisie" else debt_balances[index] - previous_debt
        # Une dette saisie à la main ne fabrique pas un encaissement fictif :
        # le flux suit la dette calculée, l'écart reste visible au bilan.
        if use_books and blank_money((saisies_bs.get("dettes_financieres") or [None] * 5)[index]) is not None:
            debt_delta = debt_balances[index] - previous_debt
        financing_cash = -dividends + debt_delta
        investing_cash = -capex
        theoretical_cash = cash + operating_cash + investing_cash + financing_cash

        cash_source = "flux"
        retained_cash = theoretical_cash
        if use_books and shared["journal_cash"] is not None:
            retained_cash = shared["journal_cash"][index]
            cash_source = "journal"
        if use_books:
            forced_cash = blank_money((saisies_bs.get("tresorerie") or [None] * 5)[index])
            if forced_cash is not None:
                retained_cash = forced_cash
                cash_source = "saisie"

        tax_debt = is_liability + vat_liability + other_liability
        tax_debt_source = "fiscalite"
        if forced_tax_debt is not None:
            tax_debt = forced_tax_debt
            tax_debt_source = "saisie"

        report_before = report
        equity = money(hypotheses["capital"]) + money(hypotheses["reserves"]) + report_before + net - dividends
        assets_sum = fixed_assets + inventory + receivables + other_receivables + retained_cash
        liabilities_sum = equity + financial_debt + payables + tax_debt + other_liabilities
        gap = assets_sum - liabilities_sum
        suspense_asset = max(0, -gap)
        suspense_liability = max(0, gap)
        total_assets = assets_sum + suspense_asset
        total_liabilities = liabilities_sum + suspense_liability

        flat = {
            "annee": year,
            "ca": ca_value,
            "couts_directs": direct,
            "marge_brute": gross,
            "marge_brute_pct": ratio(gross, ca_value),
            "personnel": payroll_value,
            "autres_charges": external,
            "autres_impots": other_taxes,
            "ebitda": ebitda,
            "ebitda_pct": ratio(ebitda, ca_value),
            "dotations": depreciation,
            "ebit": ebit,
            "ebit_pct": ratio(ebit, ca_value),
            "charges_financieres": financial,
            "resultat_avant_impot": before_tax,
            "impot": tax_value,
            "resultat_net": net,
            "marge_nette_pct": ratio(net, ca_value),
            "dividendes": dividends,
            "capex": capex,
            "stocks": inventory,
            "creances_clients": receivables,
            "autres_creances": other_receivables,
            "immobilisations_nettes": fixed_assets,
            "tresorerie": retained_cash,
            "tresorerie_theorique": theoretical_cash,
            "capital": money(hypotheses["capital"]),
            "reserves": money(hypotheses["reserves"]),
            "report_a_nouveau": report_before,
            "dettes_financieres": financial_debt,
            "fournisseurs": payables,
            "dettes_fiscales": tax_debt,
            "autres_passifs": other_liabilities,
            "ecart_actif": suspense_asset,
            "ecart_passif": suspense_liability,
            "ecart_rapprochement": gap,
            "total_actif": total_assets,
            "total_passif": total_liabilities,
            "bfr": inventory + receivables + other_receivables - payables - tax_debt - other_liabilities,
            "variation_bfr": delta_wc,
            "flux_exploitation": operating_cash,
            "flux_investissement": investing_cash,
            "flux_financement": financing_cash,
            "variation_tresorerie": operating_cash + investing_cash + financing_cash,
            "tresorerie_ouverture": cash,
            "tva_collectee": collected,
            "tva_deductible": deductible,
            "dette_nette": financial_debt - retained_cash,
            "effectif": shared["headcount"][index],
            "ca_par_employe": money(ca_value / shared["headcount"][index]) if shared["headcount"][index] else 0,
            "croissance_ca": ratio(ca_value - (years_out[-1]["ca"] if years_out else 0), years_out[-1]["ca"]) if years_out and years_out[-1]["ca"] else 0.0,
            "sources": {
                "ca": ca_source,
                "couts_directs": direct_source,
                "personnel": payroll_source,
                "autres_charges": external_source,
                "autres_impots": other_tax_source,
                "dotations": depreciation_source,
                "charges_financieres": financial_source,
                "impot": tax_source,
                "creances_clients": receivables_source if not use_books else sources_bs.get("receivables", receivables_source),
                "fournisseurs": payables_source if not use_books else sources_bs.get("payables", payables_source),
                "stocks": inventory_source if not use_books else sources_bs.get("inventory", inventory_source),
                "tresorerie": cash_source,
                "dettes_fiscales": tax_debt_source,
                "immobilisations_nettes": sources_bs.get("fixed_assets", assets["source"]) if use_books else assets["source"],
            },
        }
        years_out.append(flat)
        previous_wc = working_capital
        previous_vat_liability = vat_liability
        previous_vat_credit = vat_credit
        previous_debt = debt_balances[index]
        cash = theoretical_cash
        report = report_before + net - dividends
    return {"mode": mode, "annees": years_out}


def _controles(state: dict, years: list[int], shared: dict, prevision: dict, reel: dict) -> list[dict]:
    checks = []
    hypotheses = state["hypotheses"]
    opening_assets = money(hypotheses["tresorerie_initiale"]) + shared["assets"]["ouverture"]
    opening_liabilities = money(hypotheses["capital"]) + money(hypotheses["reserves"]) + shared["debt"][2]
    opening_gap = opening_assets - opening_liabilities
    if opening_gap != 0:
        checks.append(
            {
                "niveau": "attention",
                "code": "ouverture",
                "message": (
                    "L'ouverture n'est pas équilibrée de "
                    f"{opening_gap:,.0f} XOF. La trésorerie initiale et les immobilisations "
                    "déjà en stock doivent correspondre au capital, aux réserves et aux dettes déjà tirées."
                ).replace(",", " "),
            }
        )
    today = date.today().isoformat()
    for collection, label in ((shared["clients"], "client"), (shared["suppliers"], "fournisseur")):
        for row in collection["skipped"]:
            checks.append(
                {
                    "niveau": "alerte",
                    "code": "doublon",
                    "message": (
                        f"Doublon exclu des états : la pièce {row.get('facture') or 'sans numéro'} "
                        f"({label} {row.get('client') or row.get('fournisseur') or '—'}) "
                        "répète un numéro déjà présent."
                    ),
                    "fichiers": [name for name in [row.get("fichier")] if name],
                }
            )
        for row in collection["hors"]:
            checks.append(
                {
                    "niveau": "info",
                    "code": "hors_periode",
                    "message": f"La pièce {row.get('facture') or ''} datée hors des cinq exercices n'entre pas dans les états.",
                    "fichiers": [name for name in [row.get("fichier")] if name],
                }
            )
        for row in collection["rows"]:
            due = str(row.get("echeance") or "")
            if due and due < today and row.get("reste", 0) > 0:
                party = row.get("client") or row.get("fournisseur") or label
                checks.append(
                    {
                        "niveau": "attention",
                        "code": "echeance",
                        "message": f"Échéance dépassée : {party}, pièce {row.get('facture') or '—'}, reste {row['reste']:,.0f} XOF.".replace(",", " "),
                        "fichiers": [name for name in [row.get("fichier")] if name],
                    }
                )
    minimum = money(hypotheses["tresorerie_minimale"])
    for year in reel["annees"]:
        if year["tresorerie"] < minimum:
            checks.append(
                {
                    "niveau": "attention",
                    "code": "tresorerie",
                    "message": f"Trésorerie {year['annee']} sous le minimum cible ({year['tresorerie']:,.0f} XOF).".replace(",", " "),
                }
            )
        if year["ecart_rapprochement"]:
            checks.append(
                {
                    "niveau": "attention",
                    "code": "ecart",
                    "message": (
                        f"Écart de rapprochement {year['annee']} : {year['ecart_rapprochement']:,.0f} XOF. "
                        "Le détail est isolé au bilan, il n'est pas fondu dans la trésorerie."
                    ).replace(",", " "),
                }
            )
    debit = sum(money(row.get("debit")) for row in state["journal"])
    credit = sum(money(row.get("credit")) for row in state["journal"])
    if state["journal"] and debit != credit:
        checks.append(
            {
                "niveau": "alerte",
                "code": "journal",
                "message": f"Le journal n'est pas équilibré : débits {debit:,.0f} XOF, crédits {credit:,.0f} XOF.".replace(",", " "),
            }
        )
    if hypotheses["taux_is"] == hypotheses["tva"]:
        checks.append(
            {
                "niveau": "info",
                "code": "taux",
                "message": "Le taux d'IS est égal au taux de TVA. Vérifiez les hypothèses : le modèle d'origine confondait ces deux cellules.",
            }
        )
    return checks


def _budget(state: dict, years: list[int], reel: dict) -> list[dict]:
    labels = {key: label for key, label, _total in PNL_LIGNES}
    view = []
    for index, year in enumerate(years):
        lines = []
        sheet = state["budgets"][index]
        for poste in BUDGET_POSTES:
            cell = sheet.get(poste) or {}
            budget = blank_money(cell.get("montant"))
            actual = reel["annees"][index][poste]
            gap = None if budget is None else actual - budget
            lines.append(
                {
                    "poste": poste,
                    "label": labels.get(poste, poste),
                    "budget": budget,
                    "reel": actual,
                    "ecart": gap,
                    "ecart_pct": None if not budget else gap / budget,
                    "commentaire": cell.get("commentaire") or "",
                }
            )
        view.append({"annee": year, "lignes": lines})
    return view


def _kpis(state: dict, years: list[int], scenario: dict) -> list[dict]:
    targets = state["kpi_cibles"]
    definitions = [
        ("ca", "Chiffre d'affaires", "ca", False),
        ("croissance_ca", "Croissance du CA", "croissance_ca", True),
        ("marge_brute", "Marge brute", "marge_brute", False),
        ("marge_brute_pct", "Marge brute %", "marge_brute_pct", True),
        ("ebitda", "EBITDA", "ebitda", False),
        ("ebitda_pct", "EBITDA %", "ebitda_pct", True),
        ("resultat_net", "Résultat net", "resultat_net", False),
        ("marge_nette_pct", "Marge nette %", "marge_nette_pct", True),
        ("dso", "DSO clients (jours)", None, False),
        ("dpo", "DPO fournisseurs (jours)", None, False),
        ("bfr", "BFR", "bfr", False),
        ("tresorerie", "Trésorerie", "tresorerie", False),
        ("dette_nette", "Dette nette", "dette_nette", False),
        ("flux_exploitation", "Cash-flow opérationnel", "flux_exploitation", False),
        ("capex", "CAPEX", "capex", False),
        ("effectif", "Effectif", "effectif", False),
        ("ca_par_employe", "CA / employé", "ca_par_employe", False),
    ]
    rows = []
    for key, label, source, is_percent in definitions:
        values = []
        for index in range(5):
            if key == "dso":
                values.append(state["hypotheses"]["dso"])
            elif key == "dpo":
                values.append(state["hypotheses"]["dpo"])
            else:
                values.append(scenario["annees"][index][source])
        target = targets.get(key)
        if key == "dso":
            target = targets.get("dso", state["hypotheses"]["dso"])
        if key == "dpo":
            target = targets.get("dpo", state["hypotheses"]["dpo"])
        rows.append({"indicateur": key, "label": label, "valeurs": values, "cible": target, "pourcent": is_percent, "annees": years})
    pipeline = 0
    for project in state["projets"]:
        if str(project.get("statut") or "ouvert").lower() in {"clos", "perdu", "annule"}:
            continue
        pipeline += money(project.get("ca_prevu")) - money(project.get("ca_realise"))
    rows.append({"indicateur": "carnet", "label": "Carnet de commandes", "valeurs": [pipeline] + [None] * 4, "cible": None, "pourcent": False, "annees": years})
    return rows


def build_statements(raw_state: dict | None) -> dict:
    state = normalize_state(raw_state)
    years = [state["hypotheses"]["annee_depart"] + offset for offset in range(5)]
    ca, projected = _forecast_ca(state)
    personnel, headcount, personnel_details = _personnel(state, years)
    grid, grid_details = _charge_grid(state)
    assets = _assets(state, years, ca)
    debt = _debts(state, years)
    clients = _invoice_views(state["clients"], years, "encaissement")
    suppliers = _invoice_views(state["fournisseurs"], years, "paiement")
    fiscal = _fiscalite(state, years, state["hypotheses"]["taux_is"])
    journal_cash = _journal_cash(state, years)
    shared = {
        "ca": ca,
        "projected": projected,
        "personnel": personnel,
        "headcount": headcount,
        "grid": grid,
        "assets": assets,
        "debt": debt,
        "clients": clients,
        "suppliers": suppliers,
        "fiscal": fiscal,
        "journal_cash": journal_cash,
    }
    prevision = _scenario(state, "prevision", years, shared)
    reel = _scenario(state, "reel", years, shared)
    return {
        "annees": years,
        "devise": state["hypotheses"]["devise"],
        "societe": state["societe"],
        "prevision": prevision,
        "reel": reel,
        "budget": _budget(state, years, reel),
        "kpis": {
            "prevision": _kpis(state, years, prevision),
            "reel": _kpis(state, years, reel),
        },
        "controles": _controles(state, years, shared, prevision, reel),
        "details": {
            "ca_projete": projected,
            "ca_prevision": ca,
            "charges": grid_details,
            "personnel": personnel_details,
            "immobilisations": assets["details"],
            "clients": clients["rows"],
            "fournisseurs": suppliers["rows"],
            "fiscalite": fiscal["details"],
            "journal_equilibre": sum(money(row.get("debit")) for row in state["journal"]) == sum(money(row.get("credit")) for row in state["journal"]),
        },
        "lignes_pnl": [{"key": key, "label": label, "total": total, "pourcent": key.endswith("_pct")} for key, label, total in PNL_LIGNES],
        "mensuel": _monthly_actuals(state, years),
    }


def _monthly_actuals(state: dict, years: list[int]) -> list[list[dict]]:
    """Réel de chaque mois, limité aux pièces datées. Le prévisionnel reste annuel."""
    months = []
    for year in years:
        row = []
        for month in range(1, 13):
            prefix = f"{year:04d}-{month:02d}"
            turnover = collected = direct = external = deductible = 0
            incoming = outgoing = 0
            count = 0
            for item in state.get("clients") or []:
                if not str(item.get("date_facture") or "").startswith(prefix) or not _status_ok(item):
                    continue
                turnover += money(item.get("montant_ht"))
                collected += money(item.get("tva"))
                count += 1
            for item in state.get("fournisseurs") or []:
                if not str(item.get("date_facture") or "").startswith(prefix) or not _status_ok(item):
                    continue
                amount = money(item.get("montant_ht"))
                if item.get("nature") == "direct":
                    direct += amount
                elif item.get("nature") != "immobilisation":
                    external += amount
                deductible += money(item.get("tva"))
                count += 1
            for item in state.get("tresorerie") or []:
                if not str(item.get("date") or "").startswith(prefix):
                    continue
                incoming += money(item.get("encaissements"))
                outgoing += money(item.get("decaissements"))
            net = turnover - direct - external
            gross = turnover - direct
            row.append(
                {
                    "annee": year,
                    "mois": month,
                    "ca": turnover,
                    "couts_directs": direct,
                    "marge_brute": gross,
                    "marge_brute_pct": ratio(gross, turnover),
                    "personnel": 0,
                    "autres_charges": external,
                    "autres_impots": 0,
                    "ebitda": net,
                    "ebitda_pct": ratio(net, turnover),
                    "dotations": 0,
                    "ebit": net,
                    "ebit_pct": ratio(net, turnover),
                    "charges_financieres": 0,
                    "resultat_avant_impot": net,
                    "impot": 0,
                    "resultat_net": net,
                    "marge_nette_pct": ratio(net, turnover),
                    "tresorerie": incoming - outgoing,
                    "encaissements": incoming,
                    "decaissements": outgoing,
                    "dividendes": 0,
                    "tva_collectee": collected,
                    "tva_deductible": deductible,
                    "pieces": count,
                    "sources": {"ca": "pieces", "autres_charges": "pieces", "tva_deductible": "pieces"},
                }
            )
        months.append(row)
    return months


def _journal_cash(state: dict, years: list[int]):
    rows = state.get("tresorerie") or []
    if not rows:
        return None
    opening = money(state["hypotheses"]["tresorerie_initiale"])
    before = 0
    per_year = [0] * 5
    for row in rows:
        movement = money(row.get("encaissements")) - money(row.get("decaissements"))
        raw = row.get("date") or ""
        try:
            year = int(str(raw)[:4]) if raw else years[0]
        except ValueError:
            year = years[0]
        if year < years[0]:
            before += movement
        elif year > years[-1]:
            continue
        else:
            per_year[years.index(year)] += movement
        if not raw:
            # déjà compté sur l'année de départ via years[0]
            pass
    running = opening + before
    balances = []
    for index in range(5):
        running += per_year[index]
        balances.append(running)
    return balances
