"""Ouvre un dossier déjà à plat, un zip ou un rar, et en sort les pièces."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath

DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}
ARCHIVE_EXTENSIONS = {".zip", ".rar"}
MAX_DOCUMENTS = 80
MAX_TOTAL_BYTES = 60 * 1024 * 1024
MAX_DEPTH = 4


class ArchiveError(Exception):
    pass


def expand_uploads(uploads: list[tuple[str, bytes]]) -> tuple[list[tuple[str, bytes]], list[dict]]:
    """Retourne les pièces lisibles et les avertissements pour le reste."""
    documents: list[tuple[str, bytes]] = []
    warnings: list[dict] = []
    total = 0
    for name, payload in uploads:
        total = _collect(_safe_relative(name) or "piece", payload or b"", documents, warnings, 0, total)
    if len(documents) > MAX_DOCUMENTS:
        raise ArchiveError(f"{MAX_DOCUMENTS} documents au maximum par envoi.")
    return documents, warnings


def _collect(name: str, payload: bytes, documents: list, warnings: list, depth: int, total: int) -> int:
    if _ignored(name):
        return total
    extension = _extension(name)
    if extension in ARCHIVE_EXTENSIONS:
        if depth >= MAX_DEPTH:
            _warn(warnings, name, "L'archive est trop imbriquée et n'a pas été ouverte.")
            return total
        try:
            members = _members(name, payload)
        except ArchiveError as error:
            _warn(warnings, name, str(error))
            return total
        if not members:
            _warn(warnings, name, "L'archive ne contient aucun fichier.")
            return total
        for member_name, member_payload in members:
            child = f"{name}/{member_name}"
            total = _collect(child, member_payload, documents, warnings, depth + 1, total)
        return total
    if extension not in DOCUMENT_EXTENSIONS:
        _warn(warnings, name, "Ce n'est pas une pièce PDF, Word, JPEG, PNG ou TIFF. Il n'a pas été lu.")
        return total
    if not payload:
        _warn(warnings, name, "Le fichier est vide.")
        return total
    total += len(payload)
    if total > MAX_TOTAL_BYTES:
        raise ArchiveError("L'envoi dépasse 60 Mo une fois ouvert.")
    documents.append((name, payload))
    return total


def _members(name: str, payload: bytes) -> list[tuple[str, bytes]]:
    extension = _extension(name)
    if extension == ".zip":
        return _zip_members(name, payload)
    return _rar_members(name, payload)


def _zip_members(name: str, payload: bytes) -> list[tuple[str, bytes]]:
    try:
        archive = zipfile.ZipFile(BytesIO(payload))
    except zipfile.BadZipFile as error:
        raise ArchiveError(f"« {name} » n'est pas un zip lisible.") from error
    members = []
    for info in archive.infolist():
        if info.is_dir() or info.flag_bits & 0x1:
            if info.flag_bits & 0x1:
                raise ArchiveError(f"« {name} » est protégé par un mot de passe.")
            continue
        member_name = _safe_relative(info.filename)
        if not member_name or _ignored(member_name):
            continue
        try:
            members.append((member_name, archive.read(info)))
        except RuntimeError as error:
            raise ArchiveError(f"« {name} » n'a pas pu être ouvert.") from error
    return members


def _rar_members(name: str, payload: bytes) -> list[tuple[str, bytes]]:
    extractor = shutil.which("unrar") or shutil.which("rar")
    unar = shutil.which("unar")
    if not extractor and not unar:
        raise ArchiveError("La lecture des fichiers RAR n'est pas disponible sur ce serveur.")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        archive_path = root / "archive.rar"
        archive_path.write_bytes(payload)
        output = root / "out"
        output.mkdir()
        if extractor:
            command = [extractor, "x", "-o+", "-idq", "-p-", "-y", str(archive_path), f"{output}/"]
        else:
            command = [unar, "-o", str(output), "-D", "-f", "-nr", "-q", "-forks", "skip", str(archive_path)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip().lower()
            if "password" in detail or "encrypted" in detail or "mot de passe" in detail:
                raise ArchiveError(f"« {name} » est protégé par un mot de passe.")
            raise ArchiveError(f"« {name} » n'est pas un rar lisible.")
        members = []
        for path in sorted(output.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            member_name = _safe_relative(path.relative_to(output).as_posix())
            if not member_name or _ignored(member_name):
                continue
            members.append((member_name, path.read_bytes()))
        return members


def _extension(name: str) -> str:
    suffixes = PurePosixPath(name).suffixes
    return suffixes[-1].lower() if suffixes else ""


def display_name(name: str) -> str:
    return _safe_relative(name) or "piece"


def _safe_relative(name: str) -> str:
    parts = []
    for part in PurePosixPath((name or "").replace("\\", "/")).parts:
        if part in {"", ".", ".."}:
            continue
        parts.append(part)
    return "/".join(parts)


def _ignored(name: str) -> bool:
    parts = PurePosixPath(name).parts
    if any(part == "__MACOSX" or part.startswith(".") for part in parts):
        return True
    return PurePosixPath(name).name in {"Thumbs.db", "desktop.ini"}


def _warn(warnings: list, name: str, message: str) -> None:
    warnings.append({"level": "info", "message": f"« {name} » : {message}", "files": [name]})
