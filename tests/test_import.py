import io
import shutil
import subprocess
import zipfile
from pathlib import Path

import docx
from fastapi.testclient import TestClient

from app.export_pdf import build_pdf
from app.export_xlsx import build_workbook
from app.main import app
from app.parser import parse_document
from app.services import import_files, load_demo, reset
from tests.test_parser_duplicates import CHEQUE, INVOICE, SUPPLIER


def _docx(text: str) -> bytes:
    document = docx.Document()
    for line in text.splitlines():
        if line.strip():
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def setup_function():
    reset()


def test_import_invoice_then_duplicate_names_both_files():
    first = _docx(INVOICE)
    second = _docx(INVOICE + "\nCopie pour le dossier.")
    result = import_files([("facture-sonatel.docx", first), ("scan-sonatel.docx", second)])
    assert result["state"]["clients"][0]["client"]
    assert result["statements"]["reel"]["annees"][0]["ca"] == 2_000_000
    assert result["statements"]["reel"]["annees"][0]["ecart_rapprochement"] == 0
    assert result["statements"]["reel"]["annees"][0]["total_actif"] == result["statements"]["reel"]["annees"][0]["total_passif"]
    assert len(result["state"]["clients"]) == 1
    assert result["new_alerts"]
    message = result["new_alerts"][0]["message"]
    assert "scan-sonatel.docx" in message
    assert "facture-sonatel.docx" in message
    assert result["new_alerts"][0]["files"] == ["scan-sonatel.docx", "facture-sonatel.docx"]
    debit = sum(row["debit"] for row in result["state"]["journal"])
    credit = sum(row["credit"] for row in result["state"]["journal"])
    assert debit == credit


def test_manual_entry_blocks_same_invoice_file():
    from app import store

    state = store.load_state()
    state["clients"].append(
        {
            "id": "manuel",
            "client": "SONATEL",
            "facture": "FAC-2026-100",
            "date_facture": "2026-04-02",
            "montant_ht": 2_000_000,
            "tva": 360_000,
            "ttc": 2_360_000,
            "encaissement": 0,
            "statut": "emise",
            "fichier": "",
        }
    )
    store.save_state(state)
    result = import_files([("facture-sonatel.docx", _docx(INVOICE))])
    assert result["new_alerts"]
    assert "facture-sonatel.docx" in result["new_alerts"][0]["message"]
    assert len(result["state"]["clients"]) == 1


def test_api_accepts_several_files_and_exports():
    client = TestClient(app)
    payload = _docx("Note interne\nRéunion de lancement du projet cybersécurité du 4 mars 2026.\nAucun montant sur cette note de travail, seulement un compte rendu.")
    response = client.post(
        "/api/import",
        files=[
            ("files", ("note-a.docx", payload, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("note-b.docx", payload, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ],
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["documents"]) == 2
    assert body["new_alerts"]
    assert "note-b.docx" in body["new_alerts"][0]["message"]
    assert "note-a.docx" in body["new_alerts"][0]["message"]
    state = body["state"]
    assert build_workbook(state)[:2] == b"PK"
    assert build_pdf(state).startswith(b"%PDF")
    demo = load_demo()
    for scenario in (demo["statements"]["prevision"], demo["statements"]["reel"]):
        for year in scenario["annees"]:
            assert year["total_actif"] == year["total_passif"]
            assert year["ecart_rapprochement"] == 0


RECEIPT = """
RECU
Reçu de Aminata Ndiaye
au nom de Paul Diouf
Date : 11/03/2026
Montant : 250 000 FCFA
"""

CHEQUE_PAUL = """
CHEQUE N° 100200
Date : 01/02/2026
À l'ordre de : Paul Diouf
De la part de : Moussa Ba
Montant : 75 000 FCFA
"""

PAYMENT = """
Paiement à 2TIC
Date : 04/02/2026
Montant : 80 000 FCFA
Virement reçu de Awa Sarr
"""


def test_general_books_revenue_and_expense_and_still_names_a_duplicate():
    result = import_files(
        [
            ("facture-sonatel.docx", _docx(INVOICE)),
            ("facture-orange.docx", _docx(SUPPLIER)),
            ("copie-sonatel.docx", _docx(INVOICE)),
        ],
        "general",
    )
    assert any("SONATEL" in row["client"] for row in result["state"]["clients"])
    assert any("Orange" in row["fournisseur"] for row in result["state"]["fournisseurs"])
    assert len(result["state"]["clients"]) == 1
    message = result["new_alerts"][0]["message"]
    assert "copie-sonatel.docx" in message
    assert "facture-sonatel.docx" in message


def test_revenue_button_books_a_receipt_a_cheque_and_a_payment_and_refuses_an_expense():
    result = import_files(
        [
            ("recu-aminata.docx", _docx(RECEIPT)),
            ("cheque-paul.docx", _docx(CHEQUE_PAUL)),
            ("paiement-2tic.docx", _docx(PAYMENT)),
            ("facture-orange.docx", _docx(SUPPLIER)),
        ],
        "recette",
    )
    incoming = sum(row["encaissements"] for row in result["state"]["tresorerie"])
    assert incoming == 250_000 + 75_000 + 80_000
    assert result["state"]["fournisseurs"] == []
    refused = next(item for item in result["warnings"] if "facture-orange.docx" in item["message"])
    assert "dépense" in refused["message"]
    assert "facture-orange.docx" in refused["files"]


def test_expense_button_books_a_supplier_invoice_and_refuses_revenue():
    result = import_files(
        [
            ("facture-orange.docx", _docx(SUPPLIER)),
            ("cheque-orange.docx", _docx(CHEQUE)),
            ("recu-aminata.docx", _docx(RECEIPT)),
        ],
        "depense",
    )
    assert any("Orange" in row["fournisseur"] for row in result["state"]["fournisseurs"])
    assert sum(row["decaissements"] for row in result["state"]["tresorerie"]) == 0
    assert sum(row["encaissements"] for row in result["state"]["tresorerie"]) == 0
    refused = next(item for item in result["warnings"] if "recu-aminata.docx" in item["message"])
    assert "recette" in refused["message"]
    refused_cheque = next(item for item in result["warnings"] if "cheque-orange.docx" in item["message"])
    assert "recette" in refused_cheque["message"]


STATEMENT = """
RELEVE DE COMPTE
Titulaire : Paul Dominique Jacques Diouf
12/03/2026 Virement reçu de SONATEL Crédit 1 500 000 FCFA
13/03/2026 Frais Débit 5 000 FCFA
14/03/2026 Versement de Awa Sarr Crédit 80 000 FCFA
"""


def test_general_books_a_third_party_cheque_and_each_account_credit_as_revenue():
    result = import_files(
        [
            ("cheque-orange.docx", _docx(CHEQUE)),
            ("releve-paul.docx", _docx(STATEMENT)),
        ],
        "general",
    )
    incoming = sorted(row["encaissements"] for row in result["state"]["tresorerie"])
    assert incoming == [80_000, 500_000, 1_500_000]
    assert result["state"]["fournisseurs"] == []
    labels = " ".join(row["libelle"] for row in result["state"]["tresorerie"])
    assert "SONATEL" in labels
    assert "Awa Sarr" in labels
    assert "Orange" in labels
    debit = sum(row["debit"] for row in result["state"]["journal"])
    credit = sum(row["credit"] for row in result["state"]["journal"])
    assert debit == credit
    assert not any(row["debit"] == 5_000 or row["credit"] == 5_000 for row in result["state"]["journal"])


def test_a_file_refused_on_one_button_can_be_booked_on_the_other():
    refused = import_files([("facture-orange.docx", _docx(SUPPLIER))], "recette")
    assert refused["state"]["fournisseurs"] == []
    booked = import_files([("facture-orange.docx", _docx(SUPPLIER))], "depense")
    assert any("Orange" in row["fournisseur"] for row in booked["state"]["fournisseurs"])
    assert not booked["new_alerts"]


def test_api_revenue_button_sends_the_lane():
    client = TestClient(app)
    response = client.post(
        "/api/import",
        data={"voie": "recette"},
        files=[("files", ("facture-orange.docx", _docx(SUPPLIER), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["state"]["fournisseurs"] == []
    assert "facture-orange.docx" in body["warnings"][0]["message"]


def _zip(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def test_zip_on_revenue_reads_each_file_refuses_an_expense_and_names_a_duplicate():
    archive = _zip(
        {
            "recu-aminata.docx": _docx(RECEIPT),
            "facture-orange.docx": _docx(SUPPLIER),
            "copie-recu.docx": _docx(RECEIPT),
            "notes.txt": b"a ignorer",
        }
    )
    result = import_files([("pieces.zip", archive)], "recette")
    assert sum(row["encaissements"] for row in result["state"]["tresorerie"]) == 250_000
    assert result["state"]["fournisseurs"] == []
    refused = next(item for item in result["warnings"] if "facture-orange.docx" in item["message"])
    assert "pieces.zip/facture-orange.docx" in refused["message"]
    assert "dépense" in refused["message"]
    duplicate = result["new_alerts"][0]["message"]
    assert "pieces.zip/copie-recu.docx" in duplicate
    assert "pieces.zip/recu-aminata.docx" in duplicate
    assert any("notes.txt" in item["message"] for item in result["warnings"])


def test_rar_on_expenses_books_the_supplier_invoice_and_refuses_revenue():
    if not shutil.which("rar"):
        return
    folder = Path("/tmp/compta-rar-src")
    folder.mkdir(exist_ok=True)
    (folder / "facture-orange.docx").write_bytes(_docx(SUPPLIER))
    (folder / "recu-aminata.docx").write_bytes(_docx(RECEIPT))
    archive = Path("/tmp/compta-pieces.rar")
    if archive.exists():
        archive.unlink()
    subprocess.run(["rar", "a", "-ep", str(archive), str(folder / "facture-orange.docx"), str(folder / "recu-aminata.docx")], check=True, capture_output=True)
    result = import_files([("pieces.rar", archive.read_bytes())], "depense")
    assert any("Orange" in row["fournisseur"] for row in result["state"]["fournisseurs"])
    assert result["state"]["tresorerie"] == []
    refused = next(item for item in result["warnings"] if "recu-aminata.docx" in item["message"])
    assert "pieces.rar/recu-aminata.docx" in refused["message"]
    assert "recette" in refused["message"]


def test_general_zip_books_revenue_and_expense():
    archive = _zip({"facture-sonatel.docx": _docx(INVOICE), "facture-orange.docx": _docx(SUPPLIER)})
    result = import_files([("lot.zip", archive)], "general")
    assert any("SONATEL" in row["client"] for row in result["state"]["clients"])
    assert any("Orange" in row["fournisseur"] for row in result["state"]["fournisseurs"])


def test_a_zip_path_cannot_escape_the_archive():
    archive = _zip({"../facture-orange.docx": _docx(SUPPLIER)})
    result = import_files([("lot.zip", archive)], "depense")
    assert result["documents"][0]["filename"] == "lot.zip/facture-orange.docx"


def test_sales_invoice_text_still_parses_after_docx_roundtrip():
    text = "\n".join(paragraph.text for paragraph in docx.Document(io.BytesIO(_docx(INVOICE))).paragraphs)
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["sens"] == "client"
    assert parsed["ttc"] == 2_360_000
