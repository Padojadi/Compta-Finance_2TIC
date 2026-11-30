"""Déclarations déjà faites, lues dans déclaration/references.

La TVA de septembre 2026 vient de la déclaration déposée et de l'état
préparatoire. La CEL sur la valeur locative de janvier 2024 vient de
l'annexe et de la lettre rectificative.
"""

from __future__ import annotations

import calendar
import re
from pathlib import Path

import openpyxl

from .duplicates import fold
from .extract import extract_text
from .numbers import money

MONTH_NAMES = (
    "",
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
_MONTH_NUMBER = {fold(name): index for index, name in enumerate(MONTH_NAMES) if name}

TVA_LINES = {
    5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 76,
    80, 85, 90, 91, 92, 93, 95, 100, 105, 110, 115, 120,
}

_cache: dict = {}


def references_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "déclaration" / "references"


def month_label(year: int, month: int) -> str:
    return f"{MONTH_NAMES[month]} {year}"


def period_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def load_references() -> list[dict]:
    folder = references_dir()
    if not folder.exists():
        return []
    stamp = tuple(
        sorted((path.name, path.stat().st_mtime_ns) for path in folder.iterdir() if path.is_file())
    )
    if _cache.get("stamp") == stamp:
        return _cache["rows"]
    rows = _read(folder)
    _cache["stamp"] = stamp
    _cache["rows"] = rows
    return rows


def _read(folder: Path) -> list[dict]:
    tva_pdf = folder / "2TIC-TVA-septembre-2026.pdf"
    tva_sheet = folder / "etat-tva-2tic.xlsx"
    annex = folder / "annexe-cel-vl-2024.xlsx"
    letter = folder / "lettre-declaration-cel-vl-rectificative-2024.doc"
    tva = _tva(tva_pdf, tva_sheet)
    rental = _rental(annex, letter, tva["identite"])
    return [tva, rental]


def _tva(pdf_path: Path, sheet_path: Path) -> dict:
    text = extract_text(pdf_path.name, pdf_path.read_bytes()).get("text") or ""
    amounts = _tva_amounts(text)
    identity = _tva_identity(text)
    workbook = _tva_workbook(sheet_path)
    if amounts.get(5) != workbook["operations"] or amounts.get(55) != workbook["tva"]:
        raise ValueError("La déclaration de TVA de septembre 2026 et l'état TVA ne portent pas les mêmes montants.")
    year, month = identity["annee"], identity["mois"]
    valeurs = {f"l{number}": amount for number, amount in amounts.items() if amount is not None}
    valeurs.update(identity["champs"])
    return {
        "template_id": "tva",
        "annee": year,
        "mois": month,
        "valeurs": valeurs,
        "fige": [f"l{number}" for number, amount in amounts.items() if amount is not None] + list(identity["champs"]),
        "fichiers": [pdf_path.name, sheet_path.name],
        "mention": (
            f"Référence de {month_label(year, month)} : déclaration déposée "
            f"({pdf_path.name}) et état préparatoire ({sheet_path.name})."
        ),
        "identite": identity,
    }


def _tva_amounts(text: str) -> dict[int, int | None]:
    found: dict[int, int | None] = {}
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw.replace("\t", " ")).strip()
        match = re.search(r"\b(\d{1,3})\b(?:\s+(\d{1,3}(?: \d{3})*|\d+))?\s*$", line)
        if not match:
            continue
        number = int(match.group(1))
        if number not in TVA_LINES or number in found:
            continue
        amount = match.group(2)
        found[number] = money(amount) if amount else None
    if found.get(5) is None or found.get(55) is None or found.get(110) is None:
        raise ValueError("La déclaration de TVA de référence n'a pas les lignes 5, 55 et 110.")
    return found


def _tva_identity(text: str) -> dict:
    flat = re.sub(r"\s+", " ", text.replace("\t", " "))
    ninea = re.search(r"NINEA\s+([0-9A-Z]+)", flat)
    centre = re.search(r"CENTRE FISCAL\s+([A-Z0-9-]+)", flat)
    period = re.search(r"P[ÉE]RIODE D'IMPOSITION\s+([A-Za-zÉéÈèÊêÛû]+)\s+(20\d{2})", flat)
    debut = re.search(r"D[ÉE]BUT DE LA P[ÉE]RIODE\s+(\d{1,2})\s+([A-Za-zÉéÈèÊêÛû]+)\s+(20\d{2})", flat)
    fin = re.search(r"FIN DE LA P[ÉE]RIODE\s+(\d{1,2})\s+([A-Za-zÉéÈèÊêÛû]+)\s+(20\d{2})", flat)
    document = re.search(r"N°\s+document\s+(\d+)", flat)
    name = re.search(r"NOM DU CONTRIBUABLE\s+(.+?)\s+COMPTE D'IMP", flat)
    address = re.search(r"21 RUE JACQUES BUGNICOURT.+?S[ÉE]N[ÉE]GAL", flat)
    if not (ninea and centre and period and debut and fin and name):
        raise ValueError("L'en-tête de la déclaration de TVA de référence est incomplet.")
    month = _MONTH_NUMBER[fold(period.group(1))]
    year = int(period.group(2))
    taxpayer = re.sub(r"\s+", " ", name.group(1)).replace("D ' ", "D'").replace("D '", "D'")
    place = re.sub(r"\s+", " ", address.group(0)).strip() if address else ""
    champs = {
        "ninea": ninea.group(1),
        "nom": taxpayer,
        "centre_fiscal": centre.group(1),
        "periode": f"{MONTH_NAMES[month].upper()} {year}",
        "debut": f"{int(debut.group(1)):02d}/{month:02d}/{year}",
        "fin": f"{int(fin.group(1)):02d}/{month:02d}/{year}",
        "adresse": place,
        "localisation": place,
    }
    if document:
        champs["numero_document"] = document.group(1)
    return {"annee": year, "mois": month, "champs": champs}


def _tva_workbook(path: Path) -> dict:
    workbook = openpyxl.load_workbook(path, data_only=False)
    turnover = workbook["CA0926"]
    collected = []
    for row in turnover.iter_rows(min_row=8, max_row=16, min_col=5, max_col=5):
        if isinstance(row[0].value, (int, float)):
            collected.append(row[0].value)
    previous_credit = workbook["0926"]["G21"].value
    if not collected or previous_credit not in (0, None):
        raise ValueError("L'état TVA de référence n'a pas le chiffre attendu.")
    tax = int(round(sum(collected)))
    return {"operations": int(round(tax / 0.18)), "tva": tax}


def _rental(annex_path: Path, letter_path: Path, identity: dict) -> dict:
    workbook = openpyxl.load_workbook(annex_path, data_only=False)
    sheet = workbook.active
    address = str(sheet["A5"].value or "").strip()
    commune = str(sheet["C5"].value or "").strip()
    rent = money(sheet["J5"].value)
    if not address or not rent:
        raise ValueError("L'annexe CEL VL ne contient pas le loyer estimé.")
    letter = extract_text(letter_path.name, letter_path.read_bytes()).get("text") or ""
    flat = re.sub(r"\s+", " ", letter)
    amount = re.search(r"payer est de\s+([\d\s]+)\s*FCFA", flat, re.IGNORECASE)
    when = re.search(r"au mois de\s+([A-Za-zÉéÈèÊêÛû]+)\s+(20\d{2})", flat, re.IGNORECASE)
    if not amount or not when:
        raise ValueError("La lettre rectificative ne donne pas le mois ni le montant de CEL.")
    month = _MONTH_NUMBER[fold(when.group(1))]
    year = int(when.group(2))
    due = money(amount.group(1))
    place = address if fold(commune) in fold(address) else f"{address}, {commune}".strip(", ")
    champs = {
        "ninea": identity["champs"].get("ninea"),
        "nom": identity["champs"].get("nom"),
        "centre_fiscal": "DAKAR-PLATEAU",
        "periode": f"{MONTH_NAMES[month].upper()} {year}",
        "debut": f"01/{month:02d}/{year}",
        "fin": f"{calendar.monthrange(year, month)[1]:02d}/{month:02d}/{year}",
        "adresse": place,
        "localisation": place,
        "l5": money(sheet["D5"].value),
        "l10": money(sheet["E5"].value),
        "l15": money(sheet["F5"].value),
        "l30": "NON",
        "l55": "NON",
        "l50": rent,
        "l70": money(sheet["K5"].value),
        "l95": due,
    }
    return {
        "template_id": "cel-vl",
        "annee": year,
        "mois": month,
        "valeurs": champs,
        "fige": list(champs),
        "fichiers": [annex_path.name, letter_path.name],
        "mention": (
            f"Référence de {month_label(year, month)} : l'annexe retient un loyer estimé de "
            f"{rent:,} FCFA pour {place}. La lettre rectificative remplace la déclaration à 0 "
            f"par une CEL à payer de {due:,} FCFA.".replace(",", " ")
        ),
        "identite": {"annee": year, "mois": month, "champs": champs},
    }
