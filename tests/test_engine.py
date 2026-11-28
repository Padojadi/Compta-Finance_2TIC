from app.catalog import default_state
from app.engine import build_statements


def _balanced(state):
    built = build_statements(state)
    for scenario in (built["prevision"], built["reel"]):
        for year in scenario["annees"]:
            assert year["total_actif"] == year["total_passif"]
    return built


def test_is_uses_income_tax_rate_not_vat():
    state = default_state()
    state["ca"]["cyber"][0] = 1_000_000
    state["hypotheses"].update(
        {
            "capex_sur_ca": 0,
            "dso": 0,
            "dpo": 0,
            "delai_stock": 0,
            "taux_distribution": 0,
            "marge_brute_cible": 0.35,
            "taux_is": 0.30,
            "tva": 0.18,
        }
    )
    year = _balanced(state)["prevision"]["annees"][0]
    assert year["ca"] == 1_000_000
    assert year["couts_directs"] == 650_000
    assert year["marge_brute"] == 350_000
    assert year["impot"] == 105_000
    assert year["resultat_net"] == 245_000
    assert year["ecart_rapprochement"] == 0
    assert year["impot"] != int(round(350_000 * 0.18))


def test_five_years_stay_balanced_with_growth_capex_and_working_capital():
    state = default_state()
    state["hypotheses"].update(
        {
            "capital": 100_000_000,
            "tresorerie_initiale": 120_000_000,
            "taux_distribution": 0.2,
            "capex_sur_ca": 0.08,
            "dso": 60,
            "dpo": 45,
            "delai_stock": 15,
        }
    )
    state["ca"]["telecoms"][0] = 90_000_000
    state["ca"]["cyber"][0] = 70_000_000
    state["ca"]["it"][0] = 40_000_000
    state["personnel"] = [
        {"id": "dir", "fonction": "Direction", "effectif": 1, "salaire_mensuel": 1_500_000, "charges_pct": 0.22, "annee": None}
    ]
    state["charges_nature"][0]["montants"][0] = 12_000_000
    state["dettes"] = [
        {"id": "bq", "preteur": "Banque", "type": "Prêt", "montant_initial": 20_000_000, "solde": 20_000_000, "taux": 0.09, "echeance": "2030-12-31"}
    ]
    built = _balanced(state)
    years = built["prevision"]["annees"]
    assert years[1]["ca"] == int(round(years[0]["ca"] * 1.10))
    assert years[0]["ca"] == 200_000_000
    assert all(year["ecart_rapprochement"] == 0 for year in years)
    assert years[0]["sources"]["impot"] == "bareme"
    assert years[0]["personnel"] > 0
    assert years[1]["personnel"] > years[0]["personnel"]
    assert years[1]["autres_charges"] > years[0]["autres_charges"]


def test_customer_invoice_feeds_real_not_forecast():
    state = default_state()
    state["ca"]["cyber"][0] = 5_000_000
    state["hypotheses"].update({"capex_sur_ca": 0, "dso": 0, "dpo": 0, "delai_stock": 0, "taux_distribution": 0, "capital": 0, "tresorerie_initiale": 0})
    state["clients"] = [
        {
            "id": "c1",
            "client": "SONATEL",
            "facture": "FAC-2026-100",
            "date_facture": "2026-04-02",
            "montant_ht": 2_000_000,
            "tva": 360_000,
            "ttc": 2_360_000,
            "encaissement": 0,
            "statut": "emise",
            "fichier": "facture-sonatel.pdf",
        }
    ]
    built = _balanced(state)
    assert built["prevision"]["annees"][0]["ca"] == 5_000_000
    assert built["reel"]["annees"][0]["ca"] == 2_000_000
    assert built["reel"]["annees"][0]["sources"]["ca"] == "pieces"
    assert built["reel"]["annees"][0]["creances_clients"] == 2_360_000
    assert built["reel"]["annees"][0]["ecart_rapprochement"] == 0


def test_duplicate_invoice_number_is_excluded_from_totals():
    state = default_state()
    state["hypotheses"].update({"capex_sur_ca": 0, "dso": 0, "dpo": 0, "delai_stock": 0, "taux_distribution": 0})
    invoice = {
        "client": "SONATEL",
        "facture": "FAC-9",
        "date_facture": "2026-01-15",
        "montant_ht": 100_000,
        "tva": 18_000,
        "ttc": 118_000,
        "encaissement": 0,
        "statut": "emise",
    }
    state["clients"] = [{**invoice, "id": "a", "fichier": "a.pdf"}, {**invoice, "id": "b", "fichier": "b.pdf"}]
    built = build_statements(state)
    assert built["reel"]["annees"][0]["ca"] == 100_000
    assert any(item["code"] == "doublon" and "b.pdf" in item.get("fichiers", []) for item in built["controles"])
