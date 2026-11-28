import io

import docx
from fastapi.testclient import TestClient

from app.export_pdf import build_pdf
from app.export_xlsx import build_workbook
from app.main import app
from app.parser import parse_document
from app.services import import_files, load_demo, reset
from tests.test_parser_duplicates import INVOICE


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


def test_sales_invoice_text_still_parses_after_docx_roundtrip():
    text = "\n".join(paragraph.text for paragraph in docx.Document(io.BytesIO(_docx(INVOICE))).paragraphs)
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["sens"] == "client"
    assert parsed["ttc"] == 2_360_000
