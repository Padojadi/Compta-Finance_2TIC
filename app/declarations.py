"""Formulaires de déclaration : modèles, remplissage, validation, export.

Les modèles vivent dans le dossier « déclaration ». Les formulaires
entièrement renseignés puis validés sont écrits dans
« formulaire declarations renseigné ».
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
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
from . import store

FILLED_DIRNAME = "formulaire declarations renseigné"
TEMPLATE_DIRNAME = "déclaration"
TEMPLATE_EXTENSIONS = {".pdf", ".doc", ".docx", ".xlsx", ".json", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}
MAX_BYTES = 20 * 1024 * 1024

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


def public_list(state: dict, statements: dict) -> list[dict]:
    templates = list_templates()
    years = statements["annees"]
    forms = []
    for template in templates:
        exercices = {}
        for year in years:
            draft = store.get_declaration(template["id"], year) or _blank_draft(template["id"], year)
            missing = _missing(template, draft["values"])
            exercices[str(year)] = {
                "statut": draft["status"],
                "valeurs": draft["values"],
                "complet": not missing,
                "manquants": missing,
                "valide_le": draft.get("validated_at"),
                "xlsx": draft.get("xlsx_name") if draft["status"] == "valide" else None,
                "pdf": draft.get("pdf_name") if draft["status"] == "valide" else None,
            }
        forms.append(
            {
                "id": template["id"],
                "titre": template["titre"],
                "organisme": template.get("organisme") or "",
                "fichier": template.get("fichier") or "",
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


def enregistrer(state: dict, statements: dict, template_id: str, year: int, submitted: dict) -> dict:
    template, index = _locate(statements, template_id, year)
    draft = store.get_declaration(template_id, year) or _blank_draft(template_id, year)
    _apply(template, draft, submitted, build_context(state, statements, index))
    _apply_formulas(template, draft)
    draft["status"] = "brouillon"
    draft["validated_at"] = None
    _remove_exports(draft)
    store.save_declaration(draft)
    return draft


def valider(state: dict, statements: dict, template_id: str, year: int, submitted: dict) -> dict:
    template, index = _locate(statements, template_id, year)
    draft = store.get_declaration(template_id, year) or _blank_draft(template_id, year)
    context = build_context(state, statements, index)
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
    stem = f"{template_id}-{year}-{company}"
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


def export_path(template_id: str, year: int, fmt: str) -> Path:
    if fmt not in {"xlsx", "pdf"}:
        raise ValueError("Format d'export inconnu.")
    draft = store.get_declaration(template_id, year)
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


def _locate(statements: dict, template_id: str, year: int) -> tuple[dict, int]:
    templates = {item["id"]: item for item in list_templates()}
    template = templates.get(template_id)
    if template is None:
        raise ValueError("Formulaire de déclaration introuvable dans le dossier déclaration.")
    try:
        year = int(year)
    except (TypeError, ValueError) as error:
        raise ValueError("Exercice invalide.") from error
    if year not in statements["annees"]:
        raise ValueError("Cet exercice n'est pas couvert par les états financiers.")
    return template, statements["annees"].index(year)


def _apply_formulas(template: dict, draft: dict) -> bool:
    changed = False
    for field in template["champs"]:
        formule = field.get("formule")
        if not formule:
            continue
        blocked = any(_truthy((draft["values"].get(item) or {}).get("valeur")) for item in field.get("formule_sauf") or [])
        if blocked:
            continue
        value = _coerce(field, _evaluate(formule, draft["values"]))
        current = draft["values"].get(field["id"])
        if current is None or current.get("valeur") != value or current.get("origine") != "pieces":
            draft["values"][field["id"]] = {"valeur": value, "origine": "pieces"}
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


def _blank_draft(template_id: str, year: int) -> dict:
    return {
        "template_id": template_id,
        "annee": int(year),
        "values": {},
        "status": "brouillon",
        "validated_at": None,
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
