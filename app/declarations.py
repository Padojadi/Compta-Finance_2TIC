"""Formulaires de déclaration : modèles, remplissage, validation, export.

Les modèles vivent dans le dossier « déclaration ». Les formulaires
entièrement renseignés puis validés sont écrits dans
« formulaire declarations renseigné ».
"""

from __future__ import annotations

import calendar
import json
import os
import re
import unicodedata
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .declaration_forms import SEED_FORMS, as_records
from .duplicates import fold
from .export_pdf import _font
from .extract import ExtractError, extract_text
from .numbers import money
from .parser import parse_document
from .reference_declarations import MONTH_NAMES, load_references, month_label, period_key, references_dir, shift_month
from . import store

FILLED_DIRNAME = "formulaire declarations renseigné"
TEMPLATE_DIRNAME = "déclaration"
TEMPLATE_EXTENSIONS = {".pdf", ".doc", ".docx", ".xlsx", ".json", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}
MAX_BYTES = 20 * 1024 * 1024
MONTHLY_FORMS = {"tva", "cel-vl"}
_PERIOD_FIELDS = {"periode", "debut", "fin"}
_CLEARED_ON_REPORT = {"date_limite_depot", "date_limite_paiement", "date_soumission", "numero_document"}

# Phrases les plus longues d'abord : la première qui est contenue dans le libellé gagne.
_PHRASES = sorted(
    [
        ("tva collectee", "tva_collectee"),
        ("tva deductible", "tva_deductible"),
        ("credit de tva", "credit_tva"),
        ("tva nette a payer", "tva_nette"),
        ("tva nette", "tva_nette"),
        ("tva a payer", "tva_nette"),
        ("taux de tva", "taux_tva"),
        ("taux tva", "taux_tva"),
        ("taux d is", "taux_is"),
        ("taux is", "taux_is"),
        ("impot sur les societes", "impot"),
        ("resultat avant impot", "resultat_avant_impot"),
        ("resultat fiscal", "resultat_avant_impot"),
        ("resultat d exploitation", "ebit"),
        ("resultat net", "resultat_net"),
        ("chiffre d affaires imposable", "ca"),
        ("chiffre d affaires", "ca"),
        ("ca imposable", "ca"),
        ("ca ht", "ca"),
        ("charges de personnel", "personnel"),
        ("masse salariale brute", "masse_salariale"),
        ("masse salariale", "masse_salariale"),
        ("cotisations sociales", "cotisations"),
        ("couts directs", "couts_directs"),
        ("autres charges operationnelles", "autres_charges"),
        ("autres charges", "autres_charges"),
        ("charges financieres", "charges_financieres"),
        ("dotations aux amortissements", "dotations"),
        ("immobilisations nettes", "immobilisations_nettes"),
        ("creances clients", "creances_clients"),
        ("dettes financieres", "dettes_financieres"),
        ("dettes fiscales et sociales", "dettes_fiscales"),
        ("dettes fiscales", "dettes_fiscales"),
        ("dettes fournisseurs", "fournisseurs"),
        ("total actif", "total_actif"),
        ("total passif", "total_passif"),
        ("raison sociale", "societe.raison_sociale"),
        ("forme juridique", "societe.forme"),
        ("nom du signataire", None),
        ("qualite du signataire", None),
        ("date de la declaration", None),
        ("centre des impots", None),
        ("centre de depot", None),
        ("regime de tva", None),
        ("acomptes deja verses", None),
        ("effectif", "effectif"),
        ("ninea", "societe.ninea"),
        ("rccm", "societe.rccm"),
        ("adresse", "societe.adresse"),
        ("ville", "societe.ville"),
        ("exercice", "exercice"),
        ("devise", "devise"),
        ("capital", "capital"),
        ("stocks", "stocks"),
        ("tresorerie", "tresorerie"),
    ],
    key=lambda item: len(item[0]),
    reverse=True,
)


class DeclarationIncomplete(Exception):
    def __init__(self, message: str, missing: list[str]):
        super().__init__(message)
        self.message = message
        self.missing = missing


def project_root() -> Path:
    return Path(os.environ.get("COMPTA_ROOT", Path(__file__).resolve().parents[1])).resolve()


def declarations_dir() -> Path:
    folder = project_root() / TEMPLATE_DIRNAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def filled_dir() -> Path:
    folder = project_root() / FILLED_DIRNAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def ensure_seeds() -> None:
    """Écrit les quatre déclarations DGID. Les PDF officiels déjà présents sont conservés."""
    folder = declarations_dir()
    for obsolete in ("salaires", "liasse"):
        for path in folder.glob(f"declaration-{obsolete}.*"):
            path.unlink()
    for form in SEED_FORMS:
        record = as_records(form)
        json_path = folder / f"declaration-{record['id']}.json"
        xlsx_path = folder / f"declaration-{record['id']}.xlsx"
        json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        xlsx_path.write_bytes(_workbook_bytes(record, {}))


def clear_filled() -> None:
    folder = filled_dir()
    for path in folder.iterdir():
        if path.is_file() and path.name != ".gitkeep":
            path.unlink()


def list_templates() -> list[dict]:
    ensure_seeds()
    folder = declarations_dir()
    json_stems = {path.stem for path in folder.iterdir() if path.suffix.lower() == ".json"}
    found: dict[str, dict] = {}
    paths = sorted(folder.iterdir(), key=lambda item: (item.suffix.lower() == ".json", item.name.lower()))
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in TEMPLATE_EXTENSIONS or path.name.startswith("."):
            continue
        if path.suffix.lower() != ".json" and path.stem in json_stems:
            continue
        try:
            template = parse_template(path)
        except (ValueError, ExtractError, OSError):
            continue
        official = declarations_dir() / (template.get("fichier") or "")
        template["fichier"] = official.name if template.get("fichier") and official.exists() else path.name
        found[template["id"]] = template
    order = {form["id"]: index for index, form in enumerate(SEED_FORMS)}
    return sorted(found.values(), key=lambda item: (order.get(item["id"], 100), item["titre"]))


def install_templates(uploads: list[tuple[str, bytes]]) -> list[dict]:
    if not uploads:
        raise ValueError("Aucun formulaire reçu.")
    if len(uploads) > 25:
        raise ValueError("25 formulaires au maximum par envoi.")
    installed = []
    folder = declarations_dir()
    for filename, payload in uploads:
        extension = Path(filename or "").suffix.lower()
        if extension not in TEMPLATE_EXTENSIONS:
            raise ValueError(f"« {filename} » n'est pas un formulaire accepté (PDF, Word, Excel, JSON ou image).")
        if not payload:
            raise ValueError(f"« {filename} » est vide.")
        if len(payload) > MAX_BYTES:
            raise ValueError(f"« {filename} » dépasse 20 Mo.")
        safe = _safe_filename(filename)
        path = folder / safe
        path.write_bytes(payload)
        try:
            template = parse_template(path)
        except (ValueError, ExtractError) as error:
            path.unlink(missing_ok=True)
            raise ValueError(f"« {filename} » : {error}") from error
        template["fichier"] = path.name
        installed.append({"id": template["id"], "titre": template["titre"], "fichier": path.name})
    return installed


def parse_template(path: Path) -> dict:
    extension = path.suffix.lower()
    if extension == ".json":
        record = json.loads(path.read_text(encoding="utf-8"))
        return _normalize_template(record, path.stem)
    if extension == ".xlsx":
        return _template_from_xlsx(path)
    if extension in {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}:
        extracted = extract_text(path.name, path.read_bytes())
        text = extracted.get("text") or ""
        if not text.strip():
            raise ValueError("aucun texte lisible. Le formulaire doit contenir des libellés.")
        champs = _fields_from_text(text)
        if not champs:
            raise ValueError("aucun champ reconnaissable. Utilisez des lignes « Libellé : » ou des balises {{champ}}.")
        return _normalize_template({"id": _slug(path.stem), "titre": _title_from_text(text, path.stem), "champs": champs}, path.stem)
    raise ValueError("format non reconnu.")


def sync(state: dict, statements: dict) -> None:
    """Remplit les brouillons avec les chiffres de l'état, sans toucher à un formulaire validé."""
    templates = list_templates()
    years = statements["annees"]
    for template in templates:
        for index, year in enumerate(years):
            draft = store.get_declaration(template["id"], year) or _blank_draft(template["id"], year)
            if draft["status"] == "valide":
                continue
            context = build_context(state, statements, index)
            changed = draft["values"] == {} and store.get_declaration(template["id"], year) is None
            for field in template["champs"]:
                current = draft["values"].get(field["id"])
                if field.get("formule"):
                    continue
                if current and current.get("origine") == "saisie":
                    continue
                if not field.get("source"):
                    if current is None:
                        draft["values"][field["id"]] = {"valeur": None, "origine": "saisie"}
                        changed = True
                    continue
                value = _from_context(context, field)
                if current is None or current.get("valeur") != value or current.get("origine") != "pieces":
                    draft["values"][field["id"]] = {"valeur": value, "origine": "pieces"}
                    changed = True
            if _apply_formulas(template, draft):
                changed = True
            if changed:
                draft["status"] = "brouillon"
                store.save_declaration(draft)
    _sync_months(state, statements)


def app_today() -> date:
    raw = os.environ.get("COMPTA_TODAY")
    if raw:
        return date.fromisoformat(raw)
    return date.today()


def _sync_months(state: dict, statements: dict) -> None:
    """Pose les références, puis reporte le mois n-2 sur le mois n-1 s'il est vide."""
    templates = {item["id"]: item for item in list_templates()}
    for row in load_references():
        template = templates.get(row["template_id"])
        if template is not None:
            _install_reference(template, row)
    current = app_today()
    target_year, target_month = shift_month(current.year, current.month, -1)
    source_year, source_month = shift_month(current.year, current.month, -2)
    for template_id in MONTHLY_FORMS:
        template = templates.get(template_id)
        if template is None:
            continue
        _file_previous_month(
            state, statements, template, target_year, target_month, source_year, source_month
        )
        for year, month in _months_with_entries(state):
            if (year, month) == (target_year, target_month):
                continue
            draft = store.get_declaration(template_id, year, month)
            if draft and draft["status"] in {"valide", "reference"}:
                continue
            if _month_has_entries(state, year, month):
                _fill_month_from_books(state, statements, template, year, month, draft)


def _install_reference(template: dict, row: dict) -> None:
    existing = store.get_declaration(row["template_id"], row["annee"], row["mois"])
    if existing and existing["status"] != "reference":
        return
    draft = _blank_draft(row["template_id"], row["annee"], row["mois"])
    draft["status"] = "reference"
    draft["reference_fichier"] = row["fichiers"][0]
    known = row["valeurs"]
    for field in template["champs"]:
        if field["id"] not in known:
            continue
        draft["values"][field["id"]] = {"valeur": _coerce(field, known[field["id"]]), "origine": "reference"}
    _apply_formulas(template, draft, origine="reference")
    store.save_declaration(draft)


def _file_previous_month(state, statements, template, year, month, source_year, source_month) -> None:
    draft = store.get_declaration(template["id"], year, month)
    if draft and (draft["status"] in {"valide", "reference"} or _has_saisie(draft)):
        return
    if _month_has_entries(state, year, month):
        _fill_month_from_books(state, statements, template, year, month, draft)
        return
    source = store.get_declaration(template["id"], source_year, source_month)
    if source is None or not source["values"]:
        return
    if draft is None:
        draft = _blank_draft(template["id"], year, month)
    _copy_month(template, source, draft, year, month, period_key(source_year, source_month))
    store.save_declaration(draft)


def _fill_month_from_books(state, statements, template, year, month, draft) -> None:
    if draft is None:
        draft = _blank_draft(template["id"], year, month)
    else:
        draft["values"] = {
            key: value for key, value in (draft.get("values") or {}).items() if value.get("origine") == "saisie"
        }
    context = _month_context(state, statements, year, month)
    for field in template["champs"]:
        current = draft["values"].get(field["id"])
        if field.get("formule") or (current and current.get("origine") == "saisie"):
            continue
        if not field.get("source"):
            if current is None:
                draft["values"][field["id"]] = {"valeur": None, "origine": "saisie"}
            continue
        value = _from_context(context, field)
        draft["values"][field["id"]] = {"valeur": value, "origine": "pieces"}
    _apply_formulas(template, draft)
    draft["status"] = "brouillon"
    draft["report_de"] = None
    draft["reference_fichier"] = None
    draft["validated_at"] = None
    store.save_declaration(draft)


def _copy_month(template, source, draft, year, month, source_key) -> None:
    for field in template["champs"]:
        current = draft["values"].get(field["id"])
        if current and current.get("origine") == "saisie":
            continue
        if field["id"] in _PERIOD_FIELDS:
            draft["values"][field["id"]] = {"valeur": _period_value(field["id"], year, month), "origine": "report"}
            continue
        if field["id"] in _CLEARED_ON_REPORT:
            draft["values"][field["id"]] = {"valeur": None, "origine": "report"}
            continue
        if field.get("formule"):
            continue
        copied = source["values"].get(field["id"]) or {}
        draft["values"][field["id"]] = {
            "valeur": copied.get("valeur"),
            "origine": copied.get("origine") or "report",
        }
    _apply_formulas(template, draft, origine="report")
    draft["status"] = "brouillon"
    draft["report_de"] = source_key
    draft["reference_fichier"] = None
    draft["validated_at"] = None


def _period_value(field_id: str, year: int, month: int) -> str:
    if field_id == "periode":
        return f"{MONTH_NAMES[month].upper()} {year}"
    if field_id == "debut":
        return f"01/{month:02d}/{year}"
    last = calendar.monthrange(year, month)[1]
    return f"{last:02d}/{month:02d}/{year}"


def _month_context(state: dict, statements: dict, year: int, month: int) -> dict:
    years = statements["annees"]
    index = years.index(year) if year in years else 0
    context = build_context(state, statements, index)
    prefix = f"{year:04d}-{month:02d}"
    collected = deductible = turnover = 0
    for row in state.get("clients") or []:
        if str(row.get("date_facture") or "").startswith(prefix):
            turnover += money(row.get("montant_ht"))
            collected += money(row.get("tva"))
    for row in state.get("fournisseurs") or []:
        if str(row.get("date_facture") or "").startswith(prefix):
            deductible += money(row.get("tva"))
    context["ca"] = turnover
    context["tva_collectee"] = collected
    context["tva_deductible"] = deductible
    context["tva_nette"] = max(0, collected - deductible)
    context["credit_tva"] = max(0, deductible - collected)
    context["importations"] = _foreign_purchases(state, year, month)
    context["tva_importations"] = _foreign_vat(state, year, month)
    context["exercice"] = f"{MONTH_NAMES[month].upper()} {year}"
    context["debut_periode"] = _period_value("debut", year, month)
    context["fin_periode"] = _period_value("fin", year, month)
    context["mois_activite"] = 1
    return context


def _months_with_entries(state: dict) -> list[tuple[int, int]]:
    found = set()
    rows = list(state.get("clients") or []) + list(state.get("fournisseurs") or [])
    for row in rows:
        raw = str(row.get("date_facture") or "")
        if len(raw) >= 7 and raw[4] == "-" and (money(row.get("montant_ht")) or money(row.get("tva"))):
            found.add((int(raw[:4]), int(raw[5:7])))
    for row in state.get("immobilisations") or []:
        raw = str(row.get("date_acquisition") or "")
        if len(raw) >= 7 and raw[4] == "-" and money(row.get("valeur_brute")):
            found.add((int(raw[:4]), int(raw[5:7])))
    return sorted(found)


_FIGURES_HORS_MONTANT = {("cel-vl", "l90"), ("is", "l421")}


def source_pieces(state: dict, year: int, month: int = 0) -> list[dict]:
    """Fichiers déjà comptabilisés qui alimentent la période du formulaire."""
    found = []
    seen = set()
    rows = [(row, "date_facture") for row in list(state.get("clients") or []) + list(state.get("fournisseurs") or [])]
    rows += [(row, "date_acquisition") for row in state.get("immobilisations") or []]
    for row, date_key in rows:
        if not _in_period(row.get(date_key), year, month):
            continue
        name = str(row.get("fichier") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        found.append({"nom": name, "id": row.get("document_id") or ""})
    return found


def _pieces_mention(pieces: list[dict]) -> str:
    names = ", ".join(item["nom"] for item in pieces)
    return f"Rempli depuis les fichiers importés : {names}."


def _in_period(raw, year: int, month: int) -> bool:
    text = str(raw or "")
    if month:
        return text.startswith(f"{int(year):04d}-{int(month):02d}")
    return text.startswith(f"{int(year):04d}-")


def _foreign_ids() -> set[str]:
    found = set()
    for document in store.list_documents():
        origin = str((document.get("extracted") or {}).get("devise_origine") or "")
        if origin and origin != "XOF":
            found.add(document["id"])
    return found


def _foreign_purchases(state: dict, year: int, month: int = 0) -> int:
    """Achats déjà convertis depuis une devise étrangère : ce sont les importations de la TVA."""
    foreign = _foreign_ids()
    total = 0
    for row in state.get("fournisseurs") or []:
        if not _in_period(row.get("date_facture"), year, month):
            continue
        origin = str(row.get("devise_origine") or "")
        if row.get("document_id") in foreign or (origin and origin != "XOF"):
            total += money(row.get("montant_ht"))
    return total


def _foreign_vat(state: dict, year: int, month: int = 0) -> int:
    """TVA inscrite sur les factures étrangères, convertie en francs, pour la ligne des importations."""
    parite = float((state.get("hypotheses") or {}).get("parite_eur") or 655.957)
    documents = {item["id"]: item for item in store.list_documents()}
    total = 0
    for row in state.get("fournisseurs") or []:
        if not _in_period(row.get("date_facture"), year, month):
            continue
        total += _vat_of_document(documents.get(row.get("document_id")) or {}, parite)
    return total


def _vat_of_document(document: dict, parite: float) -> int:
    extracted = document.get("extracted") or {}
    stored = extracted.get("tva_etrangere")
    origin = str(extracted.get("devise_origine") or "")
    if stored not in (None, ""):
        if origin or extracted.get("devise") == "XOF":
            return money(stored)
        return money(float(stored) * parite)
    if origin != "EUR" and extracted.get("devise") != "EUR":
        return 0
    text = document.get("raw_text") or ""
    if not text:
        return 0
    amount = parse_document(text).get("tva_etrangere")
    if not amount:
        return 0
    return money(float(amount) * parite)


def form_figures() -> dict:
    """Montants des brouillons, pour voir si un import a vraiment modifié une déclaration."""
    figures = {}
    for template in list_templates():
        for draft in store.list_declarations(template["id"]):
            if draft["status"] in {"valide", "reference"}:
                continue
            key = (template["id"], int(draft["annee"]), int(draft["mois"] or 0))
            figures[key] = _figures(template["id"], draft.get("values") or {})
    return figures


def form_changes(before: dict) -> list[dict]:
    after = form_figures()
    titles = {item["id"]: item["titre"] for item in list_templates()}
    changes = []
    for key in sorted(set(before) | set(after), key=lambda item: (item[0], item[1], item[2])):
        previous = before.get(key)
        current = after.get(key)
        if previous == current:
            continue
        if previous is None and not any(value for _field, value in current or ()):
            continue
        template_id, year, month = key
        if month:
            periode = period_key(year, month)
            libelle = f"{titles.get(template_id, template_id)} · {month_label(year, month)}"
        else:
            periode = str(year)
            libelle = f"{titles.get(template_id, template_id)} · {year}"
        changes.append(
            {
                "formulaire": template_id,
                "titre": titles.get(template_id, template_id),
                "periode": periode,
                "libelle": libelle,
            }
        )
    return changes


def _figures(template_id: str, values: dict) -> tuple:
    items = []
    for field, item in values.items():
        if (template_id, field) in _FIGURES_HORS_MONTANT:
            continue
        if (item or {}).get("origine") != "pieces":
            continue
        value = (item or {}).get("valeur")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        items.append((field, value))
    return tuple(sorted(items))


def _month_has_entries(state: dict, year: int, month: int) -> bool:
    prefix = f"{year:04d}-{month:02d}"
    for row in list(state.get("clients") or []) + list(state.get("fournisseurs") or []):
        if str(row.get("date_facture") or "").startswith(prefix) and (money(row.get("montant_ht")) or money(row.get("tva"))):
            return True
    for row in state.get("immobilisations") or []:
        if str(row.get("date_acquisition") or "").startswith(prefix) and money(row.get("valeur_brute")):
            return True
    return False


def _has_saisie(draft: dict) -> bool:
    """Vrai seulement si quelqu'un a saisi une valeur. Une case vide initialisée ne bloque pas le mois."""
    for item in (draft.get("values") or {}).values():
        if (item or {}).get("origine") != "saisie":
            continue
        if (item or {}).get("valeur") not in (None, ""):
            return True
    return False


def _de_mois(label: str) -> str:
    return f"d'{label}" if fold(label)[:1] in "aeiouy" else f"de {label}"


def _report_notice(template_id: str, state: dict) -> dict:
    current = app_today()
    target = shift_month(current.year, current.month, -1)
    source = shift_month(current.year, current.month, -2)
    target_label = month_label(*target)
    source_label = month_label(*source)
    draft = store.get_declaration(template_id, *target)
    applied = bool(draft and draft.get("report_de") == period_key(*source))
    if _month_has_entries(state, *target):
        message = f"{target_label.capitalize()} a des pièces : le formulaire reprend ces montants."
    elif applied:
        message = (
            f"Aucun mouvement en {target_label}. Les données du formulaire {_de_mois(source_label)} "
            f"ont été inscrites dans le formulaire {_de_mois(target_label)}."
        )
    else:
        message = (
            f"Aucun mouvement en {target_label}. Le formulaire {_de_mois(source_label)} n'est pas disponible, "
            "donc rien n'est reporté."
        )
    return {
        "cible": period_key(*target),
        "source": period_key(*source),
        "fait": applied,
        "message": message,
    }


def _public_period(template: dict, draft: dict, state: dict) -> dict:
    missing = _missing(template, draft["values"])
    mention = ""
    fichiers: list[str] = []
    pieces: list[dict] = []
    if draft["status"] == "reference":
        for row in load_references():
            if row["template_id"] == draft["template_id"] and row["annee"] == draft["annee"] and row["mois"] == draft["mois"]:
                mention = row["mention"]
                fichiers = row["fichiers"]
                break
    else:
        pieces = source_pieces(state, draft["annee"], draft["mois"])
        fichiers = [item["nom"] for item in pieces]
        if pieces:
            mention = _pieces_mention(pieces)
    if draft.get("report_de") and draft["status"] != "reference":
        year_text, month_text = str(draft["report_de"]).split("-")
        mention = f"Inscrit depuis le formulaire de {month_label(int(year_text), int(month_text))}."
    return {
        "statut": draft["status"],
        "valeurs": draft["values"],
        "complet": not missing,
        "manquants": missing,
        "valide_le": draft.get("validated_at"),
        "xlsx": draft.get("xlsx_name") if draft["status"] == "valide" else None,
        "pdf": draft.get("pdf_name") if draft["status"] == "valide" else None,
        "report_de": draft.get("report_de"),
        "mention": mention,
        "fichiers": fichiers,
        "pieces": pieces,
    }


def public_list(state: dict, statements: dict) -> list[dict]:
    templates = list_templates()
    years = statements["annees"]
    forms = []
    for template in templates:
        exercices = {}
        for year in years:
            draft = store.get_declaration(template["id"], year) or _blank_draft(template["id"], year)
            missing = _missing(template, draft["values"])
            pieces = [] if draft["status"] == "reference" else source_pieces(state, year, 0)
            exercices[str(year)] = {
                "statut": draft["status"],
                "valeurs": draft["values"],
                "complet": not missing,
                "manquants": missing,
                "valide_le": draft.get("validated_at"),
                "xlsx": draft.get("xlsx_name") if draft["status"] == "valide" else None,
                "pdf": draft.get("pdf_name") if draft["status"] == "valide" else None,
                "mention": _pieces_mention(pieces) if pieces else "",
                "fichiers": [item["nom"] for item in pieces],
                "pieces": pieces,
            }
        monthly = template["id"] in MONTHLY_FORMS
        mois = {}
        if monthly:
            for draft in store.list_declarations(template["id"]):
                if draft["mois"]:
                    mois[period_key(draft["annee"], draft["mois"])] = _public_period(template, draft, state)
        forms.append(
            {
                "id": template["id"],
                "titre": template["titre"],
                "organisme": template.get("organisme") or "",
                "fichier": template.get("fichier") or "",
                "periodicite": "mois" if monthly else "annee",
                "periode_a_deposer": _report_notice(template["id"], state)["cible"] if monthly else None,
                "report": _report_notice(template["id"], state) if monthly else None,
                "mois": mois,
                "champs": [
                    {
                        "id": field["id"],
                        "label": field["label"],
                        "type": field["type"],
                        "source": field.get("source") or "",
                        "formule": field.get("formule") or "",
                        "facultatif": bool(field.get("facultatif")),
                    }
                    for field in template["champs"]
                ],
                "exercices": exercices,
            }
        )
    return forms


def enregistrer(state: dict, statements: dict, template_id: str, year: int, submitted: dict, month: int = 0) -> dict:
    month = int(month or 0)
    template, index = _locate(statements, template_id, year, month)
    draft = store.get_declaration(template_id, year, month) or _blank_draft(template_id, year, month)
    context = build_context(state, statements, index) if month == 0 else _month_context(state, statements, year, month)
    _apply(template, draft, submitted, context)
    _apply_formulas(template, draft)
    draft["status"] = "brouillon"
    draft["validated_at"] = None
    draft["report_de"] = None
    draft["reference_fichier"] = None
    _remove_exports(draft)
    store.save_declaration(draft)
    return draft


def valider(state: dict, statements: dict, template_id: str, year: int, submitted: dict, month: int = 0) -> dict:
    month = int(month or 0)
    template, index = _locate(statements, template_id, year, month)
    draft = store.get_declaration(template_id, year, month) or _blank_draft(template_id, year, month)
    context = build_context(state, statements, index) if month == 0 else _month_context(state, statements, year, month)
    _apply(template, draft, submitted, context)
    _apply_formulas(template, draft)
    missing = _missing(template, draft["values"])
    if missing:
        draft["status"] = "brouillon"
        draft["validated_at"] = None
        _remove_exports(draft)
        store.save_declaration(draft)
        listed = ", ".join(missing)
        raise DeclarationIncomplete(
            f"Le formulaire « {template['titre']} » {year} n'est pas entièrement renseigné. Il manque : {listed}.",
            missing,
        )
    company = _company_slug(state)
    stem = f"{template_id}-{year}-{month:02d}-{company}" if month else f"{template_id}-{year}-{company}"
    values = {field["id"]: draft["values"].get(field["id"], {}).get("valeur") for field in template["champs"]}
    xlsx_name = f"{stem}.xlsx"
    pdf_name = f"{stem}.pdf"
    folder = filled_dir()
    (folder / xlsx_name).write_bytes(_workbook_bytes(template, values, validated=True))
    (folder / pdf_name).write_bytes(_pdf_bytes(template, values, year, validated=True))
    draft["status"] = "valide"
    draft["validated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    draft["xlsx_name"] = xlsx_name
    draft["pdf_name"] = pdf_name
    store.save_declaration(draft)
    return draft


def official_template_path(template_id: str) -> Path:
    templates = {item["id"]: item for item in list_templates()}
    template = templates.get(template_id)
    if template is None or not template.get("fichier"):
        raise ValueError("Modèle officiel introuvable.")
    folder = declarations_dir().resolve()
    path = (folder / template["fichier"]).resolve()
    if folder not in path.parents or not path.exists():
        raise ValueError("Le modèle officiel est introuvable dans le dossier déclaration.")
    return path


def reference_file(filename: str) -> Path:
    folder = references_dir().resolve()
    path = (folder / Path(filename).name).resolve()
    if folder not in path.parents or not path.is_file():
        raise ValueError("Le fichier de référence est introuvable.")
    return path


def export_path(template_id: str, year: int, fmt: str, month: int = 0) -> Path:
    if fmt not in {"xlsx", "pdf"}:
        raise ValueError("Format d'export inconnu.")
    draft = store.get_declaration(template_id, year, int(month or 0))
    if draft is None or draft["status"] != "valide":
        raise ValueError("Seuls les formulaires validés, entièrement renseignés, peuvent être exportés.")
    name = draft["xlsx_name"] if fmt == "xlsx" else draft["pdf_name"]
    folder = filled_dir().resolve()
    path = (folder / name).resolve()
    if folder not in path.parents or not path.exists():
        raise ValueError("Le fichier validé est introuvable dans le dossier des formulaires renseignés.")
    return path


def build_context(state: dict, statements: dict, index: int) -> dict:
    year_row = statements["reel"]["annees"][index]
    context = {key: value for key, value in year_row.items() if key != "sources"}
    collected = money(year_row.get("tva_collectee"))
    deductible = money(year_row.get("tva_deductible"))
    context["tva_nette"] = max(0, collected - deductible)
    context["credit_tva"] = max(0, deductible - collected)
    year = statements["annees"][index]
    context["exercice"] = str(year)
    context["debut_periode"] = f"01/01/{year}"
    context["fin_periode"] = f"31/12/{year}"
    context["ca_precedent"] = statements["reel"]["annees"][index - 1]["ca"] if index else 0
    context["valeur_ajoutee"] = max(0, money(year_row.get("ca")) - money(year_row.get("couts_directs")) - money(year_row.get("autres_charges")))
    context["benefice"] = max(0, money(year_row.get("resultat_avant_impot")))
    context["perte"] = max(0, -money(year_row.get("resultat_avant_impot")))
    context["mois_activite"] = 12
    terrains, constructions, fittings = _asset_split(state)
    context["immo_terrains"] = terrains
    context["immo_constructions"] = constructions
    context["immo_agencements"] = fittings
    context["taux_tva"] = state["hypotheses"]["tva"]
    context["taux_is"] = state["hypotheses"]["taux_is"]
    context["devise"] = state["hypotheses"]["devise"]
    context["importations"] = _foreign_purchases(state, year)
    context["tva_importations"] = _foreign_vat(state, year)
    for key, value in state["societe"].items():
        text = str(value or "").strip()
        context[f"societe.{key}"] = text or None
    gross, social = _payroll_split(state, statements["annees"])
    context["masse_salariale"] = gross[index]
    context["cotisations"] = social[index]
    if context.get("effectif") is not None:
        context["effectif"] = int(round(float(context["effectif"] or 0)))
    return context


def guess_source(label: str) -> str | None:
    text = f" {fold(label)} "
    for phrase, source in _PHRASES:
        if f" {phrase} " in text:
            return source
    return None


def _locate(statements: dict, template_id: str, year: int, month: int = 0) -> tuple[dict, int]:
    templates = {item["id"]: item for item in list_templates()}
    template = templates.get(template_id)
    if template is None:
        raise ValueError("Formulaire de déclaration introuvable dans le dossier déclaration.")
    try:
        year = int(year)
        month = int(month or 0)
    except (TypeError, ValueError) as error:
        raise ValueError("Exercice invalide.") from error
    if month and (template_id not in MONTHLY_FORMS or not 1 <= month <= 12):
        raise ValueError("Mois de déclaration invalide.")
    if year not in statements["annees"]:
        if month:
            return template, 0
        raise ValueError("Cet exercice n'est pas couvert par les états financiers.")
    return template, statements["annees"].index(year)


def _apply_formulas(template: dict, draft: dict, origine: str = "pieces") -> bool:
    changed = False
    for field in template["champs"]:
        formule = field.get("formule")
        if not formule:
            continue
        current = draft["values"].get(field["id"])
        if current and current.get("origine") == "reference":
            continue
        blocked = any(_truthy((draft["values"].get(item) or {}).get("valeur")) for item in field.get("formule_sauf") or [])
        if blocked:
            continue
        value = _coerce(field, _evaluate(formule, draft["values"]))
        if current is None or current.get("valeur") != value or current.get("origine") != origine:
            draft["values"][field["id"]] = {"valeur": value, "origine": origine}
            changed = True
    return changed


def _evaluate(expression: str, values: dict) -> float:
    parser = _Formula(expression or "0", values)
    try:
        result = parser.parse()
    except (ValueError, ZeroDivisionError, IndexError):
        return 0
    return float(result or 0)


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return fold(str(value or "")) in {"oui", "1", "o", "yes", "true"}


class _Formula:
    """Calcule une formule de lignes (l5+l10, max, si) sans exécuter de code libre."""

    def __init__(self, expression: str, values: dict):
        self.text = (expression or "0").replace(" ", "")
        self.values = values
        self.i = 0

    def parse(self) -> float:
        value = self._expr()
        return value

    def _expr(self) -> float:
        value = self._term()
        while self.i < len(self.text) and self.text[self.i] in "+-":
            operator = self.text[self.i]
            self.i += 1
            right = self._term()
            value = value + right if operator == "+" else value - right
        return value

    def _term(self) -> float:
        value = self._unary()
        while self.i < len(self.text) and self.text[self.i] in "*/":
            operator = self.text[self.i]
            self.i += 1
            right = self._unary()
            value = value * right if operator == "*" else (value / right if right else 0)
        return value

    def _unary(self) -> float:
        if self.i < len(self.text) and self.text[self.i] == "-" and not self.text.startswith("l", self.i):
            self.i += 1
            return -self._unary()
        return self._primary()

    def _primary(self) -> float:
        if self.text.startswith("max(", self.i) or self.text.startswith("si(", self.i):
            name = "max" if self.text.startswith("max(", self.i) else "si"
            self.i += len(name) + 1
            args = self._args()
            if name == "max":
                return max(args) if args else 0
            if len(args) != 3:
                return 0
            return args[1] if args[0] > 0 else args[2]
        if self.i < len(self.text) and self.text[self.i] == "(":
            self.i += 1
            value = self._expr()
            if self.i < len(self.text) and self.text[self.i] == ")":
                self.i += 1
            return value
        if self.i < len(self.text) and self.text[self.i] == "l":
            start = self.i
            self.i += 1
            while self.i < len(self.text) and self.text[self.i].isdigit():
                self.i += 1
            raw = (self.values.get(self.text[start:self.i]) or {}).get("valeur")
            if isinstance(raw, str):
                try:
                    return float(str(raw).replace(" ", "").replace(",", "."))
                except ValueError:
                    return 1.0 if _truthy(raw) else 0.0
            return float(raw or 0)
        start = self.i
        while self.i < len(self.text) and (self.text[self.i].isdigit() or self.text[self.i] == "."):
            self.i += 1
        if start == self.i:
            self.i += 1
            return 0
        return float(self.text[start:self.i])

    def _args(self) -> list[float]:
        args = []
        if self.i < len(self.text) and self.text[self.i] == ")":
            self.i += 1
            return args
        while self.i <= len(self.text):
            args.append(self._expr())
            if self.i < len(self.text) and self.text[self.i] == ",":
                self.i += 1
                continue
            if self.i < len(self.text) and self.text[self.i] == ")":
                self.i += 1
            break
        return args


def _apply(template: dict, draft: dict, submitted: dict, context: dict) -> None:
    for field in template["champs"]:
        if field["id"] not in submitted:
            continue
        value = _coerce(field, submitted[field["id"]])
        source = field.get("source")
        if source and _same(field, value, _from_context(context, field)):
            origine = "pieces"
        else:
            origine = "saisie"
        draft["values"][field["id"]] = {"valeur": value, "origine": origine}


def _from_context(context: dict, field: dict):
    source = field.get("source") or ""
    if not source:
        return None
    if source.startswith("const:"):
        return _coerce(field, source.split(":", 1)[1])
    return _coerce(field, context.get(source))


def _coerce(field: dict, raw):
    kind = field.get("type") or "text"
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if kind == "money":
        return money(raw)
    if kind == "int":
        return int(round(float(str(raw).replace(" ", "").replace(",", "."))))
    if kind == "percent":
        return float(raw)
    return str(raw).strip() or None


def _same(field: dict, left, right) -> bool:
    if left is None and right is None:
        return True
    if left is None or right is None:
        return False
    kind = field.get("type") or "text"
    if kind in {"money", "int"}:
        return int(left) == int(right)
    if kind == "percent":
        return abs(float(left) - float(right)) < 1e-6
    return str(left).strip() == str(right).strip()


def _missing(template: dict, values: dict) -> list[str]:
    missing = []
    for field in template["champs"]:
        if field.get("facultatif"):
            continue
        current = values.get(field["id"]) or {}
        if not _present(field, current.get("valeur")):
            missing.append(field["label"])
    return missing


def _present(field: dict, value) -> bool:
    if value is None:
        return False
    if (field.get("type") or "text") in {"text", "date"}:
        return bool(str(value).strip())
    return True


def _blank_draft(template_id: str, year: int, month: int = 0) -> dict:
    return {
        "template_id": template_id,
        "annee": int(year),
        "mois": int(month or 0),
        "values": {},
        "status": "brouillon",
        "validated_at": None,
        "report_de": None,
        "reference_fichier": None,
        "xlsx_name": None,
        "pdf_name": None,
    }


def _remove_exports(draft: dict) -> None:
    folder = filled_dir().resolve()
    for name in (draft.get("xlsx_name"), draft.get("pdf_name")):
        if not name:
            continue
        path = (folder / name).resolve()
        if folder in path.parents and path.exists():
            path.unlink()
    draft["xlsx_name"] = None
    draft["pdf_name"] = None


def _asset_split(state: dict) -> tuple[int, int, int]:
    terrains = constructions = fittings = 0
    for row in state.get("immobilisations") or []:
        name = fold(str(row.get("actif") or ""))
        value = money(row.get("valeur_brute"))
        if any(word in name for word in ("terrain", "foncier")):
            terrains += value
        elif any(word in name for word in ("batiment", "immeuble", "construction")):
            constructions += value
        else:
            fittings += value
    return terrains, constructions, fittings


def import_finalized(uploads: list[tuple[str, bytes]]) -> tuple[list[dict], list[dict]]:
    """Range un formulaire déjà finalisé ailleurs. Un doublon est signalé et n'est pas recopié."""
    if not uploads:
        raise ValueError("Aucun formulaire reçu.")
    if len(uploads) > 25:
        raise ValueError("25 formulaires au maximum par envoi.")
    from .duplicates import sha256_bytes

    known = store.list_finalized()
    saved, alerts = [], []
    folder = filled_dir()
    for filename, payload in uploads:
        extension = Path(filename or "").suffix.lower()
        if extension not in TEMPLATE_EXTENSIONS:
            raise ValueError(f"« {filename} » n'est pas un formulaire accepté (PDF, Word, Excel, JSON ou image).")
        if not payload:
            raise ValueError(f"« {filename} » est vide.")
        if len(payload) > MAX_BYTES:
            raise ValueError(f"« {filename} » dépasse 20 Mo.")
        digest = sha256_bytes(payload)
        safe = _safe_filename(filename)
        twin = next((item for item in known if item["sha256"] == digest or item["filename"] == safe), None)
        if twin:
            alerts.append(
                {
                    "message": (
                        f"Doublon détecté : le fichier « {safe} » est déjà dans le dossier "
                        f"formulaire declarations renseigné, identique à « {twin['filename']} ». "
                        "Il n'a pas été importé une seconde fois."
                    ),
                    "files": _unique(safe, twin["filename"]),
                }
            )
            continue
        stored = f"importe-{digest[:10]}-{safe}"
        (folder / stored).write_bytes(payload)
        row = store.save_finalized({"filename": safe, "stored_name": stored, "sha256": digest})
        known.append(row)
        saved.append(row)
    return saved, alerts


def finalized_path(form_id: str) -> Path:
    row = store.get_finalized(form_id)
    if row is None:
        raise ValueError("Formulaire finalisé introuvable.")
    folder = filled_dir().resolve()
    path = (folder / row["stored_name"]).resolve()
    if folder not in path.parents or not path.exists():
        raise ValueError("Le fichier finalisé est introuvable dans le dossier des formulaires renseignés.")
    return path


def _unique(*names: str) -> list[str]:
    found = []
    for name in names:
        if name and name not in found:
            found.append(name)
    return found


def _payroll_split(state: dict, years: list[int]) -> tuple[list[int], list[int]]:
    inflation = float(state["hypotheses"].get("inflation_charges") or 0)
    gross = [0] * 5
    social = [0] * 5
    for row in state.get("personnel") or []:
        base = float(row.get("effectif") or 0) * float(row.get("salaire_mensuel") or 0) * 12
        rate = float(row.get("charges_pct") or 0)
        raw_year = row.get("annee")

        def add(index: int, factor: float) -> None:
            gross[index] += money(base * factor)
            social[index] += money(base * rate * factor)

        if raw_year in (None, ""):
            for index in range(5):
                add(index, (1 + inflation) ** index)
        else:
            try:
                year = int(raw_year)
            except (TypeError, ValueError):
                year = years[0]
            if year in years:
                add(years.index(year), 1.0)
    return gross, social


def _normalize_template(record: dict, fallback_id: str) -> dict:
    if not isinstance(record, dict):
        raise ValueError("le modèle n'est pas un objet.")
    champs = []
    seen = set()
    for item in record.get("champs") or []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or item.get("libelle") or "").strip()
        field_id = _slug(str(item.get("id") or label))
        if not label or not field_id or field_id in seen:
            continue
        seen.add(field_id)
        kind = item.get("type") if item.get("type") in {"text", "money", "percent", "date", "int"} else "text"
        source = item.get("source") or None
        if source == "":
            source = None
        formule = item.get("formule") or None
        sauf = item.get("formule_sauf") or []
        champs.append(
            {
                "id": field_id,
                "label": label,
                "type": kind,
                "source": source,
                "formule": formule,
                "formule_sauf": [str(item_id) for item_id in sauf],
                "facultatif": bool(item.get("facultatif")),
                "ligne": item.get("ligne"),
            }
        )
    if not champs:
        raise ValueError("aucun champ dans le modèle.")
    return {
        "id": _slug(str(record.get("id") or fallback_id)),
        "titre": str(record.get("titre") or record.get("title") or fallback_id).strip() or fallback_id,
        "organisme": str(record.get("organisme") or "").strip(),
        "fichier": str(record.get("fichier") or "").strip(),
        "champs": champs,
    }


def _template_from_xlsx(path: Path) -> dict:
    workbook = load_workbook(path, data_only=True)
    sheet = workbook["Champs"] if "Champs" in workbook.sheetnames else workbook[workbook.sheetnames[0]]
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError("le classeur est vide.")
    header = [fold(str(cell or "")) for cell in rows[0]]
    if "libelle" in header or "label" in header or "id" in header:
        index = {name: position for position, name in enumerate(header)}
        champs = []
        for row in rows[1:]:
            def cell(name: str):
                position = index.get(name)
                if position is None or position >= len(row):
                    return None
                return row[position]

            label = str(cell("libelle") or cell("label") or "").strip()
            field_id = str(cell("id") or "").strip()
            kind = str(cell("type") or "text").strip() or "text"
            source_cell = cell("source")
            source = str(source_cell).strip() if source_cell not in (None, "") else None
            if source is None and "source" not in index:
                source = guess_source(label)
            if label or field_id:
                champs.append({"id": field_id or _slug(label), "label": label or field_id, "type": kind, "source": source})
        titre = str(workbook["Formulaire"]["A1"].value) if "Formulaire" in workbook.sheetnames else path.stem
        return _normalize_template({"id": path.stem, "titre": titre, "champs": champs}, path.stem)
    champs = []
    for row in rows:
        label = str(row[0] or "").strip()
        if label and label.lower() not in {"champ", "libellé", "libelle"}:
            champs.append({"id": _slug(label), "label": label, "type": "text", "source": guess_source(label)})
    if not champs:
        raise ValueError("aucune ligne de formulaire dans le classeur.")
    return _normalize_template({"id": path.stem, "titre": path.stem, "champs": champs}, path.stem)


def _fields_from_text(text: str) -> list[dict]:
    champs = []
    seen = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        tokens = re.findall(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}", line)
        if tokens:
            label = re.sub(r"\{\{.*?\}\}", "", line).strip(" :.-") or tokens[0]
            for token in tokens:
                field_id = _slug(token)
                if field_id in seen:
                    continue
                seen.add(field_id)
                source = token if token in _known_sources() else guess_source(label)
                champs.append({"id": field_id, "label": label, "type": _kind_for(source), "source": source})
            continue
        match = re.match(r"^(.{2,80}?)\s*:\s*[_ …\.\-]*$", line)
        if not match:
            continue
        label = match.group(1).strip()
        field_id = _slug(label)
        if not field_id or field_id in seen:
            continue
        seen.add(field_id)
        source = guess_source(label)
        champs.append({"id": field_id, "label": label, "type": _kind_for(source), "source": source})
    return champs


def _known_sources() -> set[str]:
    sources = {source for _phrase, source in _PHRASES if source}
    sources.update({"masse_salariale", "cotisations", "tva_nette", "credit_tva", "taux_tva", "taux_is"})
    return sources


def _kind_for(source: str | None) -> str:
    if source in {"taux_tva", "taux_is"}:
        return "percent"
    if source in {"exercice", "devise"} or (source or "").startswith("societe."):
        return "text"
    if source == "effectif":
        return "int"
    if source:
        return "money"
    return "text"


def _title_from_text(text: str, fallback: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if len(clean) >= 4 and "{{" not in clean and not clean.endswith(":"):
            return clean[:120]
    return fallback


def _slug(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower()
    text = re.sub(r"[^a-z0-9._-]+", "-", text).strip("-.")
    return text[:60]


def _safe_filename(name: str) -> str:
    base = Path(name or "formulaire").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")
    return cleaned or "formulaire"


def _company_slug(state: dict) -> str:
    raw = "".join(char if char.isalnum() else "-" for char in state["societe"].get("raison_sociale") or "societe")
    compact = "-".join(part for part in raw.split("-") if part)
    return compact or "societe"


def _display(field: dict, value) -> str:
    if value is None or value == "":
        return ""
    kind = field.get("type") or "text"
    if kind == "money":
        return f"{int(value):,}".replace(",", " ")
    if kind == "int":
        return str(int(value))
    if kind == "percent":
        return f"{float(value) * 100:.1f} %".replace(".", ",")
    return str(value)


def _workbook_bytes(template: dict, values: dict, validated: bool = False) -> bytes:
    workbook = Workbook()
    form = workbook.active
    form.title = "Formulaire"
    title_font = Font(name="Calibri", bold=True, size=16, color="1C1914")
    form["A1"] = template["titre"]
    form["A1"].font = title_font
    form["A2"] = template.get("organisme") or ""
    form["A3"] = "Validé" if validated else "Modèle"
    form["A5"] = "Champ"
    form["B5"] = "Valeur"
    form["A5"].font = Font(bold=True)
    form["B5"].font = Font(bold=True)
    form["A5"].fill = PatternFill("solid", fgColor="F3ECDF")
    form["B5"].fill = PatternFill("solid", fgColor="F3ECDF")
    for offset, field in enumerate(template["champs"]):
        form.cell(6 + offset, 1, field["label"])
        form.cell(6 + offset, 2, _display(field, values.get(field["id"])))
    form.column_dimensions["A"].width = 48
    form.column_dimensions["B"].width = 28
    champs = workbook.create_sheet("Champs")
    champs.append(["id", "libelle", "type", "source"])
    for field in template["champs"]:
        champs.append([field["id"], field["label"], field.get("type") or "text", field.get("source") or ""])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _pdf_bytes(template: dict, values: dict, year: int, validated: bool) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    title = Paragraph(f"<b>{_xml(template['titre'])}</b>", _paragraph_style(16))
    meta = Paragraph(
        f"{_xml(template.get('organisme') or '')}<br/>Exercice {year} — {'validé' if validated else 'brouillon'}",
        _paragraph_style(10),
    )
    rows = [["Champ", "Valeur"]]
    for field in template["champs"]:
        rows.append([field["label"], _display(field, values.get(field["id"]))])
    table = Table(rows, colWidths=[110 * mm, 60 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), _font(True)),
                ("FONTNAME", (0, 1), (-1, -1), _font(False)),
                ("BACKGROUND", (0, 0), (-1, 0), "#F3ECDF"),
                ("GRID", (0, 0), (-1, -1), 0.3, "#E4D3BC"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    document.build([title, Spacer(1, 6 * mm), meta, Spacer(1, 6 * mm), table])
    return buffer.getvalue()


def _paragraph_style(size: int):
    from reportlab.lib.styles import ParagraphStyle

    return ParagraphStyle("decl", fontName=_font(False), fontSize=size, leading=size + 3)


def _xml(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
