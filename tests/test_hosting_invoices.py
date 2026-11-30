from pathlib import Path

import pytest

from app.numbers import money
from app.parser import parse_document
from app.services import import_files

UPLOADS = Path("/home/ubuntu/.cursor/projects/workspace/uploads")
PARITE = 655.957


def _xof(euros: float) -> int:
    return money(euros * PARITE)


def test_a_first_vps_invoice_keeps_the_discount_and_zero_vat():
    text = """
    LIGNE WEB SERVICES
    FACTURE Ref: FC-2579005
    Client facturé : 2tic
    Payée le: 04/01/2026
    VPS-117275 - Plan & options pour 1 mois: VPS M OS: debian12_ispconfig3 19.99
    Offre premier engagement sur votre formule vps (75 %) -15
    Montant HT: 4.99
    TVA (0.0 %): 0
    NET A PAYER EUROS TTC: 4,99
    """
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["numero"] == "FC-2579005"
    assert parsed["date"] == "2026-01-04"
    assert parsed["sens"] == "fournisseur"
    assert parsed["partie"] == "Ligne Web Services"
    assert parsed["ttc"] == 4.99
    assert parsed["tva"] == 0
    assert parsed["devise"] == "EUR"
    assert parsed["reglee"] is True


def test_the_uploaded_invoices_feed_the_monthly_statements_and_the_previous_declaration():
    files = sorted(UPLOADS.glob("facture-*.pdf")) if UPLOADS.is_dir() else []
    if len(files) != 11:
        pytest.skip("Les factures jointes ne sont pas dans le dépôt.")
    payload = import_files([(path.name, path.read_bytes()) for path in files])
    posted = [item for item in payload["imported"] if item["status"] == "importe"]
    duplicates = [item for item in payload["imported"] if item["status"] == "doublon"]
    assert len(posted) == 10
    assert len(duplicates) == 1
    alert = payload["new_alerts"][0]
    assert "facture-2762914_6ab7.pdf" in alert["message"]
    assert "facture-2762914__1__3a36.pdf" in alert["message"]
    assert len(alert["files"]) == 2
    months = payload["statements"]["mensuel"][0]
    assert months[0]["autres_charges"] == _xof(4.99)
    assert months[1]["autres_charges"] == _xof(19.99)
    assert months[3]["autres_charges"] == _xof(19.99) * 2
    assert months[4]["autres_charges"] == 0
    assert months[8]["autres_charges"] == 0
    assert months[9]["autres_charges"] == _xof(19.99)
    assert months[9]["decaissements"] == _xof(19.99)
    assert months[9]["tva_deductible"] == 0
    assert months[10]["autres_charges"] == _xof(19.99)
    assert payload["statements"]["details"]["journal_equilibre"] is True
    vat = next(item for item in payload["declarations"] if item["id"] == "tva")
    assert vat["periode_a_deposer"] == "2026-10"
    assert vat["report"]["fait"] is False
    october = vat["mois"]["2026-10"]
    assert october["valeurs"]["l5"]["valeur"] == 0
    assert october["valeurs"]["l90"]["valeur"] == 0
    assert vat["mois"]["2026-09"]["statut"] == "reference"
    assert vat["mois"]["2026-09"]["valeurs"]["l5"]["valeur"] == 3_492_000
