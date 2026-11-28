import io
from pathlib import Path

import docx
from fastapi.testclient import TestClient

from app.declarations import filled_dir
from app.main import app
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


def _form(payload, form_id="tva"):
    return next(item for item in payload["declarations"] if item["id"] == form_id)


def _exercise(payload, year=2026, form_id="tva"):
    return _form(payload, form_id)["exercices"][str(year)]


def _complete(exercise):
    valeurs = {}
    for field_id, current in exercise["valeurs"].items():
        value = current.get("valeur")
        valeurs[field_id] = value if value is not None else _fallback(field_id)
    return valeurs


def _fallback(field_id):
    if "date" in field_id:
        return "2026-04-30"
    if field_id == "acomptes":
        return 0
    return "Renseigné"


def test_pieces_fill_the_vat_return_and_leave_it_incomplete():
    payload = load_demo()
    assert {item["id"] for item in payload["declarations"]} == {"tva", "is", "cel-vl", "cel-va"}
    exercise = _exercise(payload)
    assert exercise["valeurs"]["l5"]["valeur"] == 12_000_000
    assert exercise["valeurs"]["l90"]["valeur"] == 540_000
    assert exercise["valeurs"]["l55"]["valeur"] == 2_160_000
    assert exercise["valeurs"]["l110"]["valeur"] == 1_620_000
    assert exercise["valeurs"]["l115"]["valeur"] == 0
    assert exercise["valeurs"]["centre_fiscal"]["valeur"] is None
    assert exercise["complet"] is False
    assert any(label.startswith("Centre fiscal") for label in exercise["manquants"])
    assert exercise["statut"] == "brouillon"
    rental = _exercise(payload, form_id="cel-vl")
    assert rental["valeurs"]["l15"]["valeur"] == 18_000_000
    assert rental["valeurs"]["l20"]["valeur"] == 18_000_000
    assert rental["valeurs"]["l80"]["valeur"] == 252_000


def test_save_keeps_a_draft_and_validate_requires_every_field():
    load_demo()
    client = TestClient(app)
    bootstrap = client.get("/api/bootstrap").json()
    exercise = _exercise(bootstrap)
    partial = _complete(exercise)
    partial["centre_fiscal"] = None
    saved = client.post("/api/declarations/tva/enregistrer", json={"annee": 2026, "valeurs": partial})
    assert saved.status_code == 200
    assert _exercise(saved.json())["statut"] == "brouillon"
    assert list(filled_dir().glob("*.xlsx")) == []

    refused = client.post("/api/declarations/tva/valider", json={"annee": 2026, "valeurs": partial})
    assert refused.status_code == 400
    assert any(label.startswith("Centre fiscal") for label in refused.json()["manquants"])
    assert "entièrement renseigné" in refused.json()["detail"]
    assert list(filled_dir().glob("*.xlsx")) == []

    partial["centre_fiscal"] = "DAKAR-PLATEAU"
    validated = client.post("/api/declarations/tva/valider", json={"annee": 2026, "valeurs": partial})
    assert validated.status_code == 200
    done = _exercise(validated.json())
    assert done["statut"] == "valide"
    assert done["complet"] is True
    workbook = client.get("/api/declarations/tva/export", params={"annee": 2026, "format": "xlsx"})
    pdf = client.get("/api/declarations/tva/export", params={"annee": 2026, "format": "pdf"})
    assert workbook.status_code == 200
    assert workbook.content.startswith(b"PK")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert any(path.suffix == ".xlsx" for path in filled_dir().iterdir())
    blocked = client.get("/api/declarations/is/export", params={"annee": 2026, "format": "pdf"})
    assert blocked.status_code == 409


def test_a_validated_form_stays_put_when_a_new_invoice_arrives():
    payload = load_demo()
    exercise = _exercise(payload)
    valeurs = _complete(exercise)
    client = TestClient(app)
    assert client.post("/api/declarations/tva/valider", json={"annee": 2026, "valeurs": valeurs}).status_code == 200
    import_files([("facture-expresso.docx", _docx(INVOICE.replace("SONATEL", "Expresso").replace("FAC-2026-100", "FAC-2026-200")))])
    refreshed = client.get("/api/bootstrap").json()
    assert _exercise(refreshed)["valeurs"]["l5"]["valeur"] == 12_000_000
    assert _exercise(refreshed)["statut"] == "valide"


def test_uploaded_template_is_filled_from_the_same_pieces():
    reset()
    client = TestClient(app)
    form = _docx("Déclaration locale\nRaison sociale :\nChiffre d'affaires HT :\nCentre des impôts :\n")
    added = client.post(
        "/api/declarations/modeles",
        files=[("files", ("declaration-locale.docx", form, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
    )
    assert added.status_code == 200
    local = _form(added.json(), "declaration-locale")
    assert local["fichier"] == "declaration-locale.docx"
    imported = import_files([("facture-sonatel.docx", _docx(INVOICE))])
    filled = _form(imported, "declaration-locale")["exercices"]["2026"]
    assert filled["valeurs"]["raison-sociale"]["valeur"] == "2TIC"
    assert filled["valeurs"]["chiffre-d-affaires-ht"]["valeur"] == 2_000_000
    assert "Centre des impôts" in filled["manquants"]


def test_an_empty_month_receives_the_filing_from_two_months_earlier():
    payload = load_demo()
    vat = _form(payload)
    assert vat["periode_a_deposer"] == "2026-10"
    assert vat["report"]["fait"] is True
    assert "septembre 2026" in vat["report"]["message"]
    assert "octobre 2026" in vat["report"]["message"]
    october = vat["mois"]["2026-10"]
    september = vat["mois"]["2026-09"]
    assert september["statut"] == "reference"
    assert september["valeurs"]["l5"]["valeur"] == 3_492_000
    assert september["valeurs"]["l55"]["valeur"] == 628_560
    assert september["valeurs"]["l110"]["valeur"] == 628_560
    assert september["valeurs"]["l90"]["valeur"] == 0
    assert october["report_de"] == "2026-09"
    assert october["valeurs"]["l5"]["valeur"] == 3_492_000
    assert october["valeurs"]["l55"]["valeur"] == 628_560
    assert october["valeurs"]["l110"]["valeur"] == 628_560
    assert october["valeurs"]["periode"]["valeur"] == "OCTOBRE 2026"
    assert october["valeurs"]["debut"]["valeur"] == "01/10/2026"
    assert october["valeurs"]["fin"]["valeur"] == "31/10/2026"
    assert october["valeurs"]["numero_document"]["valeur"] is None
    rental = _form(payload, "cel-vl")
    january = rental["mois"]["2024-01"]
    assert january["statut"] == "reference"
    assert january["valeurs"]["l50"]["valeur"] == 1_200_000
    assert january["valeurs"]["l95"]["valeur"] == 450_000
    assert january["valeurs"]["centre_fiscal"]["valeur"] == "DAKAR-PLATEAU"
    assert rental["report"]["fait"] is False
    assert "2026-10" not in rental["mois"]


def test_a_movement_in_the_filing_month_replaces_the_carried_return():
    load_demo()
    invoice = INVOICE.replace("Date : 02/04/2026", "Date : 15/10/2026").replace("FAC-2026-100", "FAC-2026-310")
    payload = import_files([("facture-octobre.docx", _docx(invoice))])
    october = _form(payload)["mois"]["2026-10"]
    assert october["report_de"] is None
    assert october["valeurs"]["l5"]["valeur"] == 2_000_000
    assert october["valeurs"]["l55"]["valeur"] == 360_000
    assert _form(payload)["mois"]["2026-09"]["valeurs"]["l5"]["valeur"] == 3_492_000


def test_an_already_finished_form_can_be_imported_once():
    reset()
    client = TestClient(app)
    payload = Path("/home/ubuntu/.cursor/projects/workspace/uploads/declaration_TVA_c129.pdf").read_bytes()
    files = [("files", ("declaration_TVA.pdf", payload, "application/pdf"))]
    first = client.post("/api/declarations/finalises", files=files)
    assert first.status_code == 200
    stored = first.json()["declarations_finalisees"]
    assert stored[0]["filename"] == "declaration_TVA.pdf"
    assert first.json()["new_alerts"] == []
    second = client.post("/api/declarations/finalises", files=files)
    assert second.status_code == 200
    alert = second.json()["new_alerts"][0]
    assert "declaration_TVA.pdf" in alert["message"]
    assert alert["files"] == ["declaration_TVA.pdf"]
    assert len(second.json()["declarations_finalisees"]) == 1
    downloaded = client.get(f"/api/declarations/finalises/{stored[0]['id']}/fichier")
    assert downloaded.status_code == 200
    assert downloaded.content == payload
