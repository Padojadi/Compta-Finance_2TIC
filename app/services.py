"""Import des pièces, écritures et jeu de démonstration."""

from __future__ import annotations

import uuid
from pathlib import Path

from .catalog import AMELIORATIONS, normalize_state
from .archives import ArchiveError, display_name, expand_uploads
from .duplicates import find_duplicate, fingerprint, sha256_bytes, tokens
from .engine import build_statements
from .extract import ExtractError, extract_text
from .numbers import money
from .parser import parse_document
from . import declarations, store


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def snapshot() -> dict:
    state = store.load_state()
    statements = build_statements(state)
    declarations.sync(state, statements)
    documents = [_public_document(item) for item in store.list_documents()]
    alerts = store.list_alerts()
    return {
        "state": state,
        "statements": statements,
        "documents": documents,
        "alerts": alerts,
        "declarations": declarations.public_list(state, statements),
        "declarations_finalisees": store.list_finalized(),
        "ameliorations": AMELIORATIONS,
        "calendrier": _calendar(),
    }


def _calendar() -> dict:
    from .declarations import app_today
    from .reference_declarations import shift_month

    current = app_today()
    year, month = shift_month(current.year, current.month, -1)
    return {
        "aujourdhui": current.isoformat(),
        "annee_declaration": year,
        "mois_declaration": month,
    }


def save(payload: dict) -> dict:
    store.save_state(payload)
    return snapshot()


def reset() -> dict:
    store.reset_database()
    declarations.clear_filled()
    store.save_state(normalize_state(None))
    return snapshot()


def load_demo() -> dict:
    state = normalize_state(None)
    state["demo"] = True
    state["societe"]["raison_sociale"] = "2TIC"
    state["societe"]["forme"] = "SARL"
    state["societe"]["adresse"] = "Sacré-Cœur 3, Dakar"
    state["societe"]["ninea"] = "0000000 2A2"
    state["societe"]["rccm"] = "SN-DKR-2026-B-00000"
    state["hypotheses"].update(
        {
            "annee_depart": 2026,
            "capital": 80_000_000,
            "reserves": 0,
            "tresorerie_initiale": 100_000_000,
            "taux_distribution": 0.15,
        }
    )
    state["ca"]["telecoms"][0] = 90_000_000
    state["ca"]["cyber"][0] = 70_000_000
    state["ca"]["it"][0] = 40_000_000
    state["ca"]["conseil"][0] = 15_000_000
    state["personnel"] = [
        {"id": new_id(), "fonction": "Direction", "effectif": 1, "salaire_mensuel": 1_500_000, "charges_pct": 0.22, "annee": None},
        {"id": new_id(), "fonction": "Ingénierie", "effectif": 4, "salaire_mensuel": 700_000, "charges_pct": 0.22, "annee": None},
        {"id": new_id(), "fonction": "Support", "effectif": 2, "salaire_mensuel": 350_000, "charges_pct": 0.22, "annee": None},
    ]
    for row in state["charges_nature"]:
        if row["id"] == "loyers":
            row["montants"][0] = 12_000_000
        if row["id"] == "telecoms_internes":
            row["montants"][0] = 4_000_000
        if row["id"] == "assurances":
            row["montants"][0] = 1_500_000
    state["immobilisations"] = [
        {
            "id": new_id(),
            "actif": "Baie serveurs et pare-feu",
            "date_acquisition": "2026-01-15",
            "valeur_brute": 18_000_000,
            "duree": 5,
            "projet": "Socle cloud",
        }
    ]
    state["dettes"] = [
        {
            "id": new_id(),
            "preteur": "Banque locale",
            "type": "Prêt d'équipement",
            "montant_initial": 20_000_000,
            "solde": 20_000_000,
            "taux": 0.09,
            "echeance": "2030-12-31",
            "mensualite": 450_000,
            "garantie": "Nantissement du matériel",
        }
    ]
    state["clients"] = [
        {
            "id": new_id(),
            "client": "SONATEL",
            "contrat": "SOC-2026",
            "facture": "FAC-2026-014",
            "date_facture": "2026-03-02",
            "echeance": "2026-05-01",
            "montant_ht": 12_000_000,
            "tva": 2_160_000,
            "ttc": 14_160_000,
            "encaissement": 0,
            "statut": "emise",
            "activite": "cyber",
            "fichier": "",
        }
    ]
    state["fournisseurs"] = [
        {
            "id": new_id(),
            "fournisseur": "Orange Sénégal",
            "contrat": "FIBRE-12",
            "facture": "OR-88421",
            "date_facture": "2026-02-10",
            "echeance": "2026-03-27",
            "montant_ht": 3_000_000,
            "tva": 540_000,
            "ttc": 3_540_000,
            "paiement": 0,
            "statut": "emise",
            "nature": "externe",
            "fichier": "",
        }
    ]
    state["projets"] = [
        {
            "id": new_id(),
            "client": "SONATEL",
            "projet": "Centre opérationnel de sécurité",
            "type": "Cybersécurité",
            "valeur_contrat": 48_000_000,
            "date_debut": "2026-03-01",
            "date_fin": "2027-02-28",
            "ca_prevu": 48_000_000,
            "ca_realise": 12_000_000,
            "marge_prevue": 0.32,
            "marge_realisee": 0.30,
            "statut": "en cours",
        }
    ]
    state["affichage"] = {"mode": "compare", "annee": 0, "portee": "cinq"}
    store.reset_database()
    declarations.clear_filled()
    store.save_state(state)
    return snapshot()


def import_files(uploads: list[tuple[str, bytes]], voie: str = "general") -> dict:
    if not uploads:
        raise ValueError("Aucun fichier reçu.")
    if len(uploads) > 200:
        raise ValueError("200 fichiers au maximum par envoi.")
    if voie not in {"general", "recette", "depense"}:
        raise ValueError("Choisissez Général, Recettes ou Dépenses.")
    try:
        uploads, unpack_warnings = expand_uploads(uploads)
    except ArchiveError as error:
        raise ValueError(str(error)) from error
    if not uploads:
        message = unpack_warnings[0]["message"] if unpack_warnings else "Aucun document à lire."
        raise ValueError(message)
    state = store.load_state()
    figures_avant = declarations.form_figures()
    company = state["societe"]["raison_sociale"]
    rate = state["hypotheses"]["tva"]
    priors = _priors(state, store.list_documents())
    imported, alerts, warnings = [], [], []
    for filename, payload in uploads:
        outcome = _import_one(state, priors, filename, payload, company, rate, voie)
        imported.append(outcome["row"])
        alerts.extend(outcome["alerts"])
        warnings.extend(outcome["warnings"])
        if outcome.get("prior"):
            priors.append(outcome["prior"])
    store.save_state(state)
    result = snapshot()
    result["imported"] = imported
    result["new_alerts"] = alerts
    result["warnings"] = unpack_warnings + warnings
    result["declarations_maj"] = declarations.form_changes(figures_avant)
    return result


def qualify_document(document_id: str, sens: str) -> dict:
    if sens not in {"client", "fournisseur", "encaissement", "decaissement", "immobilisation"}:
        raise ValueError("Sens de pièce inconnu.")
    document = store.get_document(document_id)
    if document is None:
        raise ValueError("Pièce introuvable.")
    if document["status"] == "doublon":
        raise ValueError("Cette pièce est un doublon. Comptabilisez-la explicitement si le rapprochement est erroné.")
    state = store.load_state()
    _strip_document(state, document_id)
    parsed = dict(document.get("extracted") or {})
    parsed["sens"] = "fournisseur" if sens == "immobilisation" else sens
    if sens == "immobilisation":
        parsed["nature"] = "immobilisation"
    _apply_parsed(state, document, parsed, warnings := [])
    store.update_document(document_id, status="importe", doc_type=parsed.get("doc_type"), extracted=parsed)
    store.save_state(state)
    result = snapshot()
    result["warnings"] = warnings
    return result


def force_document(document_id: str) -> dict:
    document = store.get_document(document_id)
    if document is None:
        raise ValueError("Pièce introuvable.")
    state = store.load_state()
    _strip_document(state, document_id)
    parsed = dict(document.get("extracted") or {})
    warnings = []
    if not parsed.get("ttc") and not parsed.get("montant_ht"):
        raise ValueError("Cette pièce ne contient pas de montant exploitable.")
    if parsed.get("sens") == "a_qualifier":
        raise ValueError("Indiquez d'abord s'il s'agit d'une facture client, fournisseur ou d'un paiement.")
    _apply_parsed(state, document, parsed, warnings)
    store.update_document(document_id, status="importe", extracted=parsed)
    for alert in store.list_alerts():
        if alert.get("document_id") == document_id:
            store.acknowledge_alert(alert["id"])
    store.save_state(state)
    result = snapshot()
    result["warnings"] = warnings
    return result


def remove_document(document_id: str) -> dict:
    document = store.get_document(document_id)
    if document is None:
        raise ValueError("Pièce introuvable.")
    state = store.load_state()
    for effect in (document.get("extracted") or {}).get("_effects") or []:
        for row in state.get(effect.get("collection")) or []:
            if row.get("id") == effect.get("id"):
                row[effect["field"]] = max(0, money(row.get(effect["field"])) - money(effect.get("amount")))
                total = money(row.get("ttc"))
                paid = money(row.get(effect["field"]))
                if paid <= 0:
                    row["statut"] = "emise"
                elif paid < total:
                    row["statut"] = "partielle"
    _strip_document(state, document_id)
    stored = store.data_dir() / "uploads" / document["stored_name"]
    if stored.exists():
        stored.unlink()
    store.delete_document_row(document_id)
    store.save_state(state)
    return snapshot()


def _import_one(state, priors, filename, payload, company, rate, voie: str = "general") -> dict:
    safe_name = display_name(filename)
    try:
        extracted = extract_text(safe_name, payload)
    except ExtractError as error:
        return {
            "row": {"filename": safe_name, "status": "rejete", "message": str(error)},
            "alerts": [],
            "warnings": [{"level": "attention", "message": f"{safe_name} : {error}", "files": [safe_name]}],
        }
    text = extracted["text"]
    parsed = parse_document(text, company, rate) if text else {}
    parsed["method"] = extracted["method"]
    _apply_lane(parsed, voie)
    digest = sha256_bytes(payload)
    finger = fingerprint(text)
    candidate = {
        "filename": safe_name,
        "sha256": digest,
        "fingerprint": finger,
        "tokens": tokens(text),
        "invoice_number": parsed.get("numero") or "",
        "cheque_number": parsed.get("numero_cheque") or "",
        "party": parsed.get("partie") or "",
        "date": parsed.get("date") or "",
        "amount": parsed.get("ttc") if parsed.get("ttc") is not None else parsed.get("montant_ht"),
    }
    duplicate = find_duplicate(candidate, priors) if text else None
    document_id = new_id()
    extension = Path(safe_name).suffix.lower()
    stored_name = f"{document_id}{extension}"
    (store.data_dir() / "uploads" / stored_name).write_bytes(payload)
    document = {
        "id": document_id,
        "filename": safe_name,
        "stored_name": stored_name,
        "sha256": digest,
        "fingerprint": finger,
        "doc_type": parsed.get("doc_type") or "autre",
        "status": "importe",
        "extracted": parsed,
        "raw_text": text[:20000],
        "created_at": store.now(),
    }
    alerts, warnings = [], []
    if not text:
        document["status"] = "non_lu"
        message = f"Le fichier « {safe_name} » n'a pas pu être lu. Il est conservé, mais aucune écriture n'a été passée."
        warnings.append({"level": "attention", "message": message, "files": [safe_name]})
    elif duplicate:
        document["status"] = "doublon"
        duplicate["document_id"] = document_id
        duplicate["id"] = new_id()
        store.insert_alert(duplicate)
        alerts.append(duplicate)
    elif parsed.get("devise") == "EUR":
        _convert_euro(state, parsed, warnings, safe_name)
        if parsed.get("sens") == "a_qualifier":
            document["status"] = "a_qualifier"
        else:
            _apply_parsed(state, document, parsed, warnings, alerts)
    elif parsed.get("devise") not in {"", "XOF"}:
        document["status"] = "devise"
        lane = " Il reste classé en recette." if voie == "recette" else " Il reste classé en dépense." if voie == "depense" else ""
        message = (
            f"Le fichier « {safe_name} » est en {parsed['devise']}. "
            "Il n'a pas été converti en XOF : saisissez le montant en francs dans le formulaire."
            + lane
        )
        warnings.append({"level": "attention", "message": message, "files": [safe_name]})
    elif parsed.get("ttc") is None and parsed.get("montant_ht") is None:
        document["status"] = "a_qualifier"
        lane = " Il est classé en recette." if voie == "recette" else " Il est classé en dépense." if voie == "depense" else ""
        message = f"Le fichier « {safe_name} » a été lu, sans montant exploitable.{lane} Qualifiez-le dans Pièces avant de le comptabiliser."
        warnings.append({"level": "info", "message": message, "files": [safe_name]})
    elif parsed.get("sens") == "a_qualifier":
        document["status"] = "a_qualifier"
        message = (
            f"Le fichier « {safe_name} » contient un montant, mais pas le sens de l'opération "
            "(facture client, fournisseur ou paiement). Choisissez-le dans Pièces."
        )
        warnings.append({"level": "info", "message": message, "files": [safe_name]})
    else:
        _apply_parsed(state, document, parsed, warnings, alerts)
    store.insert_document(document)
    prior = {
        "id": document_id,
        "filename": safe_name,
        "sha256": digest,
        "fingerprint": finger,
        "tokens": candidate["tokens"],
        "invoice_number": candidate["invoice_number"],
        "cheque_number": candidate["cheque_number"],
        "party": candidate["party"],
        "date": candidate["date"],
        "amount": candidate["amount"],
        "same_batch": True,
    }
    return {
        "row": {"filename": safe_name, "status": document["status"], "id": document_id, "message": alerts[0]["message"] if alerts else ""},
        "alerts": alerts,
        "warnings": warnings,
        "prior": None if document.get("status") == "rejete" else prior,
    }


def _convert_euro(state: dict, parsed: dict, warnings: list, filename: str) -> None:
    """Le franc CFA a une parité fixe avec l'euro : 1 EUR = 655,957 XOF."""
    parite = float(state["hypotheses"].get("parite_eur") or 655.957)
    origine = parsed.get("ttc")
    for key in ("montant_ht", "tva", "ttc"):
        if parsed.get(key) is not None:
            parsed[key] = money(float(parsed[key]) * parite)
    if parsed.get("tva_etrangere") is not None:
        parsed["tva_etrangere_origine"] = parsed["tva_etrangere"]
        parsed["tva_etrangere"] = money(float(parsed["tva_etrangere"]) * parite)
    parsed["montant_origine"] = origine
    parsed["devise_origine"] = "EUR"
    parsed["parite"] = parite
    parsed["devise"] = "XOF"
    shown = str(parite).replace(".", ",")
    warnings.append(
        {
            "level": "info",
            "message": (
                f"« {filename} » : {origine} EUR convertis au cours fixe "
                f"1 EUR = {shown} XOF, soit {parsed.get('ttc')} XOF."
            ),
            "files": [filename],
        }
    )


def _apply_lane(parsed: dict, voie: str) -> None:
    """Recettes comptabilise chaque fichier en recette, Dépenses en dépense."""
    if voie not in {"recette", "depense"} or not parsed:
        return
    sens = parsed.get("sens") or ""
    kind = parsed.get("doc_type") or ""
    payment = sens in {"encaissement", "decaissement"} or kind in {"cheque", "recu", "releve"} or bool(parsed.get("credits"))
    if voie == "recette":
        parsed["sens"] = "encaissement" if payment else "client"
        parsed["flux"] = "recette"
        if parsed["sens"] == "client":
            parsed["nature"] = "externe"
    elif sens == "immobilisation" or parsed.get("nature") == "immobilisation":
        parsed["sens"] = "fournisseur"
        parsed["flux"] = "depense"
    else:
        parsed["sens"] = "decaissement" if payment else "fournisseur"
        parsed["flux"] = "depense"


def _apply_parsed(state: dict, document: dict, parsed: dict, warnings: list, alerts: list | None = None) -> None:
    credits = parsed.get("credits") or []
    if parsed.get("sens") in {"encaissement", "decaissement"} and credits:
        effects = []
        direction = parsed.get("sens")
        for item in credits:
            one = {key: value for key, value in parsed.items() if key not in {"credits", "_effects"}}
            one["ttc"] = item.get("amount")
            one["montant_ht"] = item.get("amount")
            one["tva"] = 0
            one["sens"] = direction
            one["numero"] = ""
            one["numero_cheque"] = ""
            if item.get("date"):
                one["date"] = item["date"]
            if item.get("party"):
                one["partie"] = item["party"]
            _apply_payment(state, document, one, warnings, alerts if alerts is not None else [])
            effects.extend(one.get("_effects") or [])
        if effects:
            parsed["_effects"] = effects
        return
    sens = parsed.get("sens")
    if sens in {"encaissement", "decaissement"}:
        _apply_payment(state, document, parsed, warnings, alerts if alerts is not None else [])
        return
    if sens == "client":
        _insert_invoice(state, document, parsed, "clients", warnings)
        return
    if sens == "fournisseur":
        _insert_invoice(state, document, parsed, "fournisseurs", warnings)
        return
    warnings.append(
        {
            "level": "info",
            "message": f"Le fichier « {document['filename']} » est conservé sans écriture.",
            "files": [document["filename"]],
        }
    )


def _insert_invoice(state, document, parsed, collection, warnings):
    amount_ht = parsed.get("montant_ht")
    amount_tva = parsed.get("tva")
    amount_ttc = parsed.get("ttc")
    if amount_ttc is None:
        warnings.append({"level": "attention", "message": f"Montant absent dans « {document['filename']} ».", "files": [document["filename"]]})
        return
    row_id = new_id()
    number = parsed.get("numero") or f"PIECE-{state['next_piece']:04d}"
    state["next_piece"] = int(state.get("next_piece") or 1) + 1
    party = parsed.get("partie") or ("Client" if collection == "clients" else "Fournisseur")
    common = {
        "id": row_id,
        "document_id": document["id"],
        "fichier": document["filename"],
        "contrat": parsed.get("contrat") or "",
        "facture": number,
        "date_facture": parsed.get("date") or "",
        "echeance": "",
        "montant_ht": amount_ht or 0,
        "tva": amount_tva or 0,
        "ttc": amount_ttc,
        "statut": "emise",
    }
    if collection == "clients":
        state["clients"].append({**common, "client": party, "encaissement": 0, "activite": parsed.get("activite") or "autres"})
        _journal(
            state,
            document,
            parsed.get("date") or "",
            number,
            party,
            [
                ("411 Clients", amount_ttc, 0),
                ("706 Services vendus", 0, amount_ht or 0),
                ("443 TVA facturée", 0, amount_tva or 0),
            ],
        )
    else:
        nature = parsed.get("nature") or "externe"
        paid = bool(parsed.get("reglee"))
        state["fournisseurs"].append({**common, "fournisseur": party, "paiement": amount_ttc if paid else 0, "nature": nature, "statut": "soldee" if paid else common["statut"]})
        if nature == "immobilisation":
            state["immobilisations"].append(
                {
                    "id": new_id(),
                    "document_id": document["id"],
                    "fichier": document["filename"],
                    "actif": f"{party} — {number}",
                    "date_acquisition": parsed.get("date") or "",
                    "valeur_brute": amount_ht or 0,
                    "duree": state["hypotheses"]["duree_amortissement"],
                    "projet": "",
                }
            )
            charge_account = "241 Matériel"
            credit_account = "404 Fournisseurs d'immobilisations"
        elif nature == "direct":
            charge_account = "605 Achats de prestations"
            credit_account = "401 Fournisseurs"
        else:
            charge_account = "628 Charges externes"
            credit_account = "401 Fournisseurs"
        _journal(
            state,
            document,
            parsed.get("date") or "",
            number,
            party,
            [
                (charge_account, amount_ht or 0, 0),
                ("445 TVA récupérable", amount_tva or 0, 0),
                (credit_account, 0, amount_ttc),
            ],
        )
        if parsed.get("reglee"):
            _journal(
                state,
                document,
                parsed.get("date") or "",
                number,
                party,
                [(credit_account, amount_ttc, 0), ("521 Banques", 0, amount_ttc)],
            )
            _cash(state, document, parsed, amount_ttc, False, f"Règlement {number}")
    if not parsed.get("date"):
        warnings.append(
            {
                "level": "info",
                "message": f"« {document['filename']} » n'a pas de date : la pièce est affectée au premier exercice.",
                "files": [document["filename"]],
            }
        )


def _apply_payment(state, document, parsed, warnings, alerts=None):
    alerts = alerts if alerts is not None else []
    incoming = parsed.get("sens") == "encaissement"
    amount = money(parsed.get("ttc") if parsed.get("ttc") is not None else parsed.get("montant_ht"))
    if amount <= 0:
        warnings.append({"level": "attention", "message": f"Paiement illisible dans « {document['filename']} ».", "files": [document["filename"]]})
        return
    collection = "clients" if incoming else "fournisseurs"
    party_key = "client" if incoming else "fournisseur"
    paid_key = "encaissement" if incoming else "paiement"
    target = _match_invoice(state[collection], parsed, party_key, paid_key, document.get("raw_text") or "")
    piece = parsed.get("numero_cheque") or parsed.get("numero") or f"REG-{state['next_piece']:04d}"
    state["next_piece"] = int(state.get("next_piece") or 1) + 1
    if target:
        ttc = money(target.get("ttc"))
        already = money(target.get(paid_key))
        remaining = max(0, ttc - already)
        if remaining <= 0:
            message = (
                f"Doublon détecté : le fichier « {document['filename']} » correspond à la pièce "
                f"{target.get('facture') or 'déjà soldée'}"
                + (f" du fichier « {target.get('fichier')} »" if target.get("fichier") else " déjà saisie")
                + ", qui est déjà réglée. Il n'a pas été comptabilisé."
            )
            alert = {
                "id": new_id(),
                "message": message,
                "files": [name for name in [document["filename"], target.get("fichier")] if name],
                "kind": "reglement",
                "document_id": document["id"],
            }
            store.insert_alert(alert)
            alerts.append(alert)
            document["status"] = "doublon"
            return
        applied = min(amount, remaining)
        target[paid_key] = already + applied
        parsed.setdefault("_effects", []).append(
            {"collection": collection, "id": target.get("id"), "field": paid_key, "amount": applied}
        )
        target["statut"] = "soldee" if target[paid_key] >= ttc else "partielle"
        account = "411 Clients" if incoming else ("404 Fournisseurs d'immobilisations" if target.get("nature") == "immobilisation" else "401 Fournisseurs")
        lines = [("521 Banques", applied, 0), (account, 0, applied)] if incoming else [(account, applied, 0), ("521 Banques", 0, applied)]
        _journal(state, document, parsed.get("date") or "", piece, parsed.get("partie") or "", lines)
        _cash(state, document, parsed, applied, incoming, f"Règlement {target.get('facture') or ''}".strip())
        warnings.append(
            {
                "level": "info",
                "message": (
                    f"Le fichier « {document['filename']} » a été rapproché de la facture {target.get('facture') or '—'}"
                    + (f" ({target.get('fichier')})" if target.get("fichier") else "")
                    + ". Il est enregistré comme paiement, sans nouvelle charge ni nouveau produit."
                ),
                "files": [document["filename"]],
            }
        )
        return
    _cash(state, document, parsed, amount, incoming, parsed.get("partie") or "Paiement")
    if incoming:
        _journal(state, document, parsed.get("date") or "", piece, parsed.get("partie") or "", [("521 Banques", amount, 0), ("471 Compte d'attente", 0, amount)])
    else:
        _journal(state, document, parsed.get("date") or "", piece, parsed.get("partie") or "", [("471 Compte d'attente", amount, 0), ("521 Banques", 0, amount)])
    warnings.append(
        {
            "level": "attention",
            "message": (
                f"Le fichier « {document['filename']} » est enregistré en trésorerie, sans facture rapprochée. "
                "Le montant est en compte d'attente : rattachez-le à une facture pour qu'il entre au résultat."
            ),
            "files": [document["filename"]],
        }
    )


def _match_invoice(rows, parsed, party_key, paid_key, text=""):
    from .duplicates import amounts_close, normalize_ref, parties_match

    blob = normalize_ref(f"{text} {parsed.get('numero') or ''}")
    if blob:
        for row in rows:
            reference = normalize_ref(row.get("facture"))
            if reference and len(reference) >= 4 and reference in blob:
                return row
    party = parsed.get("partie") or ""
    amount = parsed.get("ttc")
    matches = []
    for row in rows:
        if str(row.get("statut") or "").lower() in {"annule", "annulee", "annulée"}:
            continue
        remaining = money(row.get("ttc")) - money(row.get(paid_key))
        if remaining <= 0:
            continue
        if parties_match(party, row.get(party_key) or "") and (amounts_close(amount, remaining) or amounts_close(amount, row.get("ttc"))):
            matches.append(row)
    if len(matches) == 1:
        return matches[0]
    return None


def _cash(state, document, parsed, amount, incoming, label):
    state["tresorerie"].append(
        {
            "id": new_id(),
            "document_id": document["id"],
            "fichier": document["filename"],
            "date": parsed.get("date") or "",
            "libelle": label,
            "encaissements": amount if incoming else 0,
            "decaissements": 0 if incoming else amount,
            "categorie": "Encaissement client" if incoming else "Décaissement fournisseur",
            "projet": "",
            "numero_cheque": parsed.get("numero_cheque") or "",
        }
    )


def _journal(state, document, when, piece, label, entries):
    debit = sum(money(item[1]) for item in entries)
    credit = sum(money(item[2]) for item in entries)
    if debit != credit:
        gap = debit - credit
        if gap > 0:
            entries = list(entries) + [("471 Compte d'attente", 0, gap)]
        elif gap < 0:
            entries = list(entries) + [("471 Compte d'attente", -gap, 0)]
    for account, left, right in entries:
        if not left and not right:
            continue
        state["journal"].append(
            {
                "id": new_id(),
                "document_id": document["id"],
                "fichier": document["filename"],
                "date": when,
                "piece": piece,
                "compte": account,
                "libelle": label,
                "debit": money(left),
                "credit": money(right),
                "centre": "",
                "projet": "",
            }
        )


def _strip_document(state: dict, document_id: str) -> None:
    for key in ("clients", "fournisseurs", "tresorerie", "immobilisations", "journal", "personnel", "projets", "dettes"):
        state[key] = [row for row in state[key] if row.get("document_id") != document_id]


def _priors(state: dict, documents: list[dict]) -> list[dict]:
    priors = []
    for document in documents:
        if document.get("status") == "rejete":
            continue
        parsed = document.get("extracted") or {}
        priors.append(
            {
                "id": document["id"],
                "filename": document["filename"],
                "sha256": document["sha256"],
                "fingerprint": document.get("fingerprint"),
                "tokens": tokens(document.get("raw_text") or ""),
                "invoice_number": parsed.get("numero") or "",
                "cheque_number": parsed.get("numero_cheque") or "",
                "party": parsed.get("partie") or "",
                "date": parsed.get("date") or "",
                "amount": parsed.get("ttc") if parsed.get("ttc") is not None else parsed.get("montant_ht"),
            }
        )
    for row in state["clients"]:
        if row.get("document_id"):
            continue
        priors.append(_manual_prior(row, row.get("client"), row.get("facture"), row.get("date_facture"), row.get("ttc")))
    for row in state["fournisseurs"]:
        if row.get("document_id"):
            continue
        priors.append(_manual_prior(row, row.get("fournisseur"), row.get("facture"), row.get("date_facture"), row.get("ttc")))
    for row in state["tresorerie"]:
        if row.get("document_id"):
            continue
        priors.append(
            {
                "id": row.get("id"),
                "filename": row.get("fichier") or "",
                "label": row.get("libelle") or "trésorerie",
                "cheque_number": row.get("numero_cheque") or "",
                "party": row.get("libelle") or "",
                "date": row.get("date") or "",
                "amount": money(row.get("encaissements")) or money(row.get("decaissements")),
                "tokens": set(),
            }
        )
    return priors


def _manual_prior(row, party, number, when, amount):
    return {
        "id": row.get("id"),
        "filename": row.get("fichier") or "",
        "label": f"{number or 'manuel'} — {party or 'tiers'}",
        "invoice_number": number or "",
        "cheque_number": "",
        "party": party or "",
        "date": when or "",
        "amount": amount,
        "tokens": set(),
    }


def _public_document(document: dict) -> dict:
    text = document.get("raw_text") or ""
    return {
        "id": document["id"],
        "filename": document["filename"],
        "doc_type": document.get("doc_type"),
        "status": document.get("status"),
        "created_at": document.get("created_at"),
        "extracted": {key: value for key, value in (document.get("extracted") or {}).items() if not str(key).startswith("_")},
        "excerpt": text[:600],
    }
