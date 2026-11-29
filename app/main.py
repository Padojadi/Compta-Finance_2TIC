"""Application web des états financiers."""

from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from io import BytesIO

from . import declarations, services, store

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Compta 2TIC", docs_url=None, redoc_url=None)
app.mount("/assets", StaticFiles(directory=ROOT / "static"), name="assets")


def _password() -> str:
    return os.environ.get("COMPTA_PASSWORD", "")


def _secret() -> str:
    path = store.data_dir() / "secret.key"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    value = secrets.token_hex(32)
    path.write_text(value, encoding="utf-8")
    return value


def _signature(password: str) -> str:
    return hmac.new(_secret().encode(), password.encode(), "sha256").hexdigest()


def _authorized(request: Request) -> bool:
    password = _password()
    if not password:
        return True
    cookie = request.cookies.get("compta_session", "")
    return hmac.compare_digest(cookie, _signature(password)) if cookie else False


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path in {"/api/health", "/api/login", "/api/logout"}:
        return await call_next(request)
    if request.url.path.startswith("/api/") and not _authorized(request):
        return JSONResponse({"detail": "Authentification requise."}, status_code=401)
    return await call_next(request)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "auth": bool(_password())}


@app.post("/api/login")
async def login(request: Request):
    payload = await request.json()
    password = str(payload.get("password") or "")
    expected = _password()
    if not expected or not hmac.compare_digest(password, expected):
        raise HTTPException(status_code=401, detail="Mot de passe incorrect.")
    response = JSONResponse({"ok": True})
    response.set_cookie("compta_session", _signature(expected), httponly=True, samesite="lax", path="/")
    return response


@app.post("/api/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie("compta_session", path="/")
    return response


@app.get("/api/bootstrap")
def bootstrap():
    return services.snapshot()


@app.put("/api/state")
async def put_state(request: Request):
    payload = await request.json()
    if isinstance(payload, dict) and "societe" not in payload and isinstance(payload.get("state"), dict):
        payload = payload["state"]
    try:
        return services.save(payload)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/import")
async def import_documents(files: list[UploadFile] = File(...), voie: str = Form("general")):
    uploads = []
    for item in files:
        uploads.append((item.filename or "piece", await item.read()))
    try:
        return services.import_files(uploads, voie)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/documents/{document_id}/qualify")
async def qualify(document_id: str, request: Request):
    payload = await request.json()
    try:
        return services.qualify_document(document_id, str(payload.get("sens") or ""))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/documents/{document_id}/force")
def force(document_id: str):
    try:
        return services.force_document(document_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str):
    try:
        return services.remove_document(document_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/api/documents/{document_id}/file")
def download_document(document_id: str):
    document = store.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Pièce introuvable.")
    folder = (store.data_dir() / "uploads").resolve()
    path = (folder / document["stored_name"]).resolve()
    if folder not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Fichier introuvable.")
    return FileResponse(path, filename=document["filename"])


@app.post("/api/alerts/{alert_id}/ack")
def ack_alert(alert_id: str):
    store.acknowledge_alert(alert_id)
    return services.snapshot()


@app.post("/api/demo")
def demo():
    return services.load_demo()


@app.post("/api/reset")
def reset():
    return services.reset()


@app.post("/api/declarations/finalises")
async def upload_finalized_declarations(files: list[UploadFile] = File(...)):
    uploads = [(item.filename or "formulaire", await item.read()) for item in files]
    try:
        _saved, alerts = declarations.import_finalized(uploads)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    payload = services.snapshot()
    payload["new_alerts"] = alerts
    return payload


@app.get("/api/declarations/finalises/{form_id}/fichier")
def download_finalized_declaration(form_id: str):
    row = store.get_finalized(form_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Formulaire finalisé introuvable.")
    try:
        path = declarations.finalized_path(form_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FileResponse(path, filename=row["filename"])


@app.get("/api/declarations/{template_id}/modele")
def download_declaration_template(template_id: str):
    try:
        path = declarations.official_template_path(template_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FileResponse(path, filename=path.name)


@app.post("/api/declarations/modeles")
async def upload_declaration_templates(files: list[UploadFile] = File(...)):
    uploads = [(item.filename or "formulaire", await item.read()) for item in files]
    try:
        declarations.install_templates(uploads)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return services.snapshot()


@app.post("/api/declarations/{template_id}/enregistrer")
async def save_declaration(template_id: str, request: Request):
    payload = await request.json()
    state = store.load_state()
    statements = services.snapshot()["statements"]
    try:
        declarations.enregistrer(
            state, statements, template_id, payload.get("annee"), payload.get("valeurs") or {}, payload.get("mois") or 0
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return services.snapshot()


@app.post("/api/declarations/{template_id}/valider")
async def validate_declaration(template_id: str, request: Request):
    payload = await request.json()
    state = store.load_state()
    statements = services.snapshot()["statements"]
    try:
        declarations.valider(
            state, statements, template_id, payload.get("annee"), payload.get("valeurs") or {}, payload.get("mois") or 0
        )
    except declarations.DeclarationIncomplete as error:
        return JSONResponse({"detail": error.message, "manquants": error.missing}, status_code=400)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return services.snapshot()


@app.get("/api/declarations/references/{filename}")
def download_reference_file(filename: str):
    try:
        path = declarations.reference_file(filename)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FileResponse(path, filename=path.name)


@app.get("/api/declarations/{template_id}/export")
def export_declaration(template_id: str, annee: int, format: str = "xlsx", mois: int = 0):
    try:
        path = declarations.export_path(template_id, annee, format, mois)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    media = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return FileResponse(path, media_type=media, filename=path.name)


@app.get("/api/export/xlsx")
def export_xlsx():
    from .export_xlsx import build_workbook

    payload = build_workbook(store.load_state())
    name = _export_name("xlsx")
    return StreamingResponse(
        BytesIO(payload),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@app.get("/api/export/pdf")
def export_pdf():
    from .export_pdf import build_pdf

    payload = build_pdf(store.load_state())
    name = _export_name("pdf")
    return Response(payload, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _export_name(extension: str) -> str:
    state = store.load_state()
    company = "".join(char if char.isalnum() else "-" for char in state["societe"]["raison_sociale"]).strip("-") or "societe"
    year = state["hypotheses"]["annee_depart"]
    return f"etats-financiers-{company}-{year}.{extension}"
