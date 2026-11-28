"""Persistance SQLite : rubriques, pièces et alertes de doublon."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from .catalog import normalize_state

_LOCK = threading.Lock()


def data_dir() -> Path:
    folder = Path(os.environ.get("COMPTA_DATA", "data")).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "uploads").mkdir(exist_ok=True)
    return folder


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(data_dir() / "compta.sqlite", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS snapshot (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            data TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            fingerprint TEXT,
            doc_type TEXT,
            status TEXT,
            extracted_json TEXT,
            raw_text TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS alerts (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            message TEXT NOT NULL,
            files_json TEXT NOT NULL,
            kind TEXT,
            document_id TEXT,
            acknowledged INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS declarations_finalisees (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS declarations (
            template_id TEXT NOT NULL,
            annee INTEGER NOT NULL,
            mois INTEGER NOT NULL DEFAULT 0,
            values_json TEXT NOT NULL,
            status TEXT NOT NULL,
            validated_at TEXT,
            xlsx_name TEXT,
            pdf_name TEXT,
            report_de TEXT,
            reference_fichier TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (template_id, annee, mois)
        );
        """
    )
    _migrate_declarations(connection)
    return connection


def _migrate_declarations(connection: sqlite3.Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(declarations)")}
    if "mois" in columns and "report_de" in columns:
        return
    connection.execute("ALTER TABLE declarations RENAME TO declarations_v1")
    connection.execute(
        """
        CREATE TABLE declarations (
            template_id TEXT NOT NULL,
            annee INTEGER NOT NULL,
            mois INTEGER NOT NULL DEFAULT 0,
            values_json TEXT NOT NULL,
            status TEXT NOT NULL,
            validated_at TEXT,
            xlsx_name TEXT,
            pdf_name TEXT,
            report_de TEXT,
            reference_fichier TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (template_id, annee, mois)
        )
        """
    )
    connection.execute(
        """
        INSERT INTO declarations (
            template_id, annee, mois, values_json, status, validated_at, xlsx_name, pdf_name, updated_at
        )
        SELECT template_id, annee, 0, values_json, status, validated_at, xlsx_name, pdf_name, updated_at
        FROM declarations_v1
        """
    )
    connection.execute("DROP TABLE declarations_v1")
    connection.commit()


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_state() -> dict:
    with _LOCK:
        connection = _connect()
        try:
            row = connection.execute("SELECT data FROM snapshot WHERE id = 1").fetchone()
            if row is None:
                state = normalize_state(None)
                connection.execute(
                    "INSERT INTO snapshot (id, data, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(state, ensure_ascii=False), now()),
                )
                connection.commit()
                return state
            return normalize_state(json.loads(row["data"]))
        finally:
            connection.close()


def save_state(state: dict) -> dict:
    clean = normalize_state(state)
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO snapshot (id, data, updated_at) VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at
                """,
                (json.dumps(clean, ensure_ascii=False), now()),
            )
            connection.commit()
            return clean
        finally:
            connection.close()


def list_documents() -> list[dict]:
    with _LOCK:
        connection = _connect()
        try:
            rows = connection.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
            return [_document(row) for row in rows]
        finally:
            connection.close()


def get_document(document_id: str) -> dict | None:
    with _LOCK:
        connection = _connect()
        try:
            row = connection.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            return _document(row) if row else None
        finally:
            connection.close()


def insert_document(document: dict) -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO documents
                (id, filename, stored_name, sha256, fingerprint, doc_type, status, extracted_json, raw_text, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document["id"],
                    document["filename"],
                    document["stored_name"],
                    document["sha256"],
                    document.get("fingerprint"),
                    document.get("doc_type"),
                    document.get("status"),
                    json.dumps(document.get("extracted") or {}, ensure_ascii=False),
                    document.get("raw_text") or "",
                    document.get("created_at") or now(),
                ),
            )
            connection.commit()
        finally:
            connection.close()


def update_document(document_id: str, **fields) -> None:
    if not fields:
        return
    assignments = []
    values = []
    for key, value in fields.items():
        column = "extracted_json" if key == "extracted" else key
        if key == "extracted":
            value = json.dumps(value or {}, ensure_ascii=False)
        assignments.append(f"{column} = ?")
        values.append(value)
    values.append(document_id)
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(f"UPDATE documents SET {', '.join(assignments)} WHERE id = ?", values)
            connection.commit()
        finally:
            connection.close()


def delete_document_row(document_id: str) -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            connection.commit()
        finally:
            connection.close()


def list_alerts(include_acknowledged: bool = True) -> list[dict]:
    with _LOCK:
        connection = _connect()
        try:
            query = "SELECT * FROM alerts"
            if not include_acknowledged:
                query += " WHERE acknowledged = 0"
            query += " ORDER BY created_at DESC"
            return [_alert(row) for row in connection.execute(query).fetchall()]
        finally:
            connection.close()


def insert_alert(alert: dict) -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO alerts (id, created_at, message, files_json, kind, document_id, acknowledged)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    alert["id"],
                    alert.get("created_at") or now(),
                    alert["message"],
                    json.dumps(alert.get("files") or [], ensure_ascii=False),
                    alert.get("kind"),
                    alert.get("document_id"),
                ),
            )
            connection.commit()
        finally:
            connection.close()


def get_declaration(template_id: str, year: int, month: int = 0) -> dict | None:
    with _LOCK:
        connection = _connect()
        try:
            row = connection.execute(
                "SELECT * FROM declarations WHERE template_id = ? AND annee = ? AND mois = ?",
                (template_id, int(year), int(month)),
            ).fetchone()
            return _declaration(row) if row else None
        finally:
            connection.close()


def list_declarations(template_id: str) -> list[dict]:
    with _LOCK:
        connection = _connect()
        try:
            rows = connection.execute(
                "SELECT * FROM declarations WHERE template_id = ? ORDER BY annee, mois",
                (template_id,),
            ).fetchall()
            return [_declaration(row) for row in rows]
        finally:
            connection.close()


def save_declaration(draft: dict) -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO declarations (
                    template_id, annee, mois, values_json, status, validated_at,
                    xlsx_name, pdf_name, report_de, reference_fichier, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(template_id, annee, mois) DO UPDATE SET
                    values_json = excluded.values_json,
                    status = excluded.status,
                    validated_at = excluded.validated_at,
                    xlsx_name = excluded.xlsx_name,
                    pdf_name = excluded.pdf_name,
                    report_de = excluded.report_de,
                    reference_fichier = excluded.reference_fichier,
                    updated_at = excluded.updated_at
                """,
                (
                    draft["template_id"],
                    int(draft["annee"]),
                    int(draft.get("mois") or 0),
                    json.dumps(draft.get("values") or {}, ensure_ascii=False),
                    draft.get("status") or "brouillon",
                    draft.get("validated_at"),
                    draft.get("xlsx_name"),
                    draft.get("pdf_name"),
                    draft.get("report_de"),
                    draft.get("reference_fichier"),
                    now(),
                ),
            )
            connection.commit()
        finally:
            connection.close()


def list_finalized() -> list[dict]:
    with _LOCK:
        connection = _connect()
        try:
            rows = connection.execute("SELECT * FROM declarations_finalisees ORDER BY created_at DESC").fetchall()
            return [_finalized(row) for row in rows]
        finally:
            connection.close()


def get_finalized(form_id: str) -> dict | None:
    with _LOCK:
        connection = _connect()
        try:
            row = connection.execute("SELECT * FROM declarations_finalisees WHERE id = ?", (form_id,)).fetchone()
            return _finalized(row) if row else None
        finally:
            connection.close()


def save_finalized(row: dict) -> dict:
    import uuid

    stored = {
        "id": row.get("id") or uuid.uuid4().hex[:12],
        "filename": row["filename"],
        "stored_name": row["stored_name"],
        "sha256": row["sha256"],
        "created_at": now(),
    }
    with _LOCK:
        connection = _connect()
        try:
            connection.execute(
                """
                INSERT INTO declarations_finalisees (id, filename, stored_name, sha256, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (stored["id"], stored["filename"], stored["stored_name"], stored["sha256"], stored["created_at"]),
            )
            connection.commit()
            return stored
        finally:
            connection.close()


def acknowledge_alert(alert_id: str) -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
            connection.commit()
        finally:
            connection.close()


def reset_database() -> None:
    with _LOCK:
        connection = _connect()
        try:
            connection.execute("DELETE FROM documents")
            connection.execute("DELETE FROM alerts")
            connection.execute("DELETE FROM declarations")
            connection.execute("DELETE FROM declarations_finalisees")
            connection.execute("DELETE FROM snapshot")
            connection.commit()
        finally:
            connection.close()
    folder = data_dir() / "uploads"
    if folder.exists():
        for path in folder.iterdir():
            if path.is_file():
                path.unlink()


def _document(row: sqlite3.Row) -> dict:
    extracted = {}
    if row["extracted_json"]:
        extracted = json.loads(row["extracted_json"])
    return {
        "id": row["id"],
        "filename": row["filename"],
        "stored_name": row["stored_name"],
        "sha256": row["sha256"],
        "fingerprint": row["fingerprint"],
        "doc_type": row["doc_type"],
        "status": row["status"],
        "extracted": extracted,
        "raw_text": row["raw_text"] or "",
        "created_at": row["created_at"],
    }


def _declaration(row: sqlite3.Row) -> dict:
    names = set(row.keys())
    return {
        "template_id": row["template_id"],
        "annee": row["annee"],
        "mois": row["mois"] if "mois" in names else 0,
        "values": json.loads(row["values_json"] or "{}"),
        "status": row["status"],
        "validated_at": row["validated_at"],
        "xlsx_name": row["xlsx_name"],
        "pdf_name": row["pdf_name"],
        "report_de": row["report_de"] if "report_de" in names else None,
        "reference_fichier": row["reference_fichier"] if "reference_fichier" in names else None,
    }


def _finalized(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "filename": row["filename"],
        "stored_name": row["stored_name"],
        "sha256": row["sha256"],
        "created_at": row["created_at"],
    }


def _alert(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "message": row["message"],
        "files": json.loads(row["files_json"] or "[]"),
        "kind": row["kind"],
        "document_id": row["document_id"],
        "acknowledged": bool(row["acknowledged"]),
    }
