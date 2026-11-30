"""Détection des doublons de pièces et d'opérations déjà saisies."""

from __future__ import annotations

import hashlib
import re
import unicodedata


def fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def normalize_ref(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def ref_key(value: str) -> str:
    """Compare invoice numbers after a common OCR swap of the letter O and the digit 0."""
    return normalize_ref(value).replace("O", "0")


def fingerprint(text: str) -> str | None:
    normalized = fold(text)
    if len(normalized) < 80:
        return None
    return hashlib.sha256(normalized.encode()).hexdigest()


def tokens(text: str) -> set[str]:
    return set(fold(text).split())


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def amounts_close(left, right) -> bool:
    if left is None or right is None:
        return False
    left, right = float(left), float(right)
    return abs(left - right) <= max(1.0, 0.005 * max(abs(left), abs(right)))


def parties_match(left: str, right: str) -> bool:
    left, right = fold(left), fold(right)
    if not left or not right:
        return False
    if left == right:
        return True
    if len(left) >= 5 and len(right) >= 5 and (left in right or right in left):
        return True
    return False


def _files(*names: str) -> list[str]:
    seen = []
    for name in names:
        if name and name not in seen:
            seen.append(name)
    return seen


def _where(prior: dict) -> str:
    if prior.get("same_batch"):
        return "dans ce même envoi"
    if prior.get("filename"):
        return "déjà importé"
    return "déjà saisi"


def _a(prior: dict) -> str:
    if prior.get("filename"):
        return f"au fichier « {prior['filename']} »"
    label = prior.get("label") or prior.get("piece") or "une écriture"
    return f"à la saisie « {label} »"


def _de(prior: dict) -> str:
    if prior.get("filename"):
        return f"du fichier « {prior['filename']} »"
    label = prior.get("label") or prior.get("piece") or "une écriture"
    return f"de la saisie « {label} »"


def _counterpart(prior: dict) -> str:
    if prior.get("filename"):
        return f"le fichier « {prior['filename']} »"
    label = prior.get("label") or prior.get("piece") or "une écriture"
    return f"la saisie « {label} »"


def find_duplicate(candidate: dict, priors: list[dict]) -> dict | None:
    """Compare une pièce aux fichiers et aux écritures déjà connus.

    Un numéro de facture différent empêche un rapprochement flou : deux
    factures du même fournisseur partagent souvent le même texte type.
    """
    new_name = candidate.get("filename") or "fichier"
    new_invoice = normalize_ref(candidate.get("invoice_number") or "")
    new_cheque = normalize_ref(candidate.get("cheque_number") or "")
    new_tokens = candidate.get("tokens") or set()
    for prior in priors:
        old_invoice = normalize_ref(prior.get("invoice_number") or "")
        old_cheque = normalize_ref(prior.get("cheque_number") or "")
        numbers_conflict = bool(new_invoice and ref_key(new_invoice) != ref_key(old_invoice))
        cheque_conflict = bool(new_cheque and old_cheque and new_cheque != old_cheque)
        kind = None
        if candidate.get("sha256") and candidate.get("sha256") == prior.get("sha256"):
            kind = "fichier_identique"
        elif new_cheque and old_cheque and new_cheque == old_cheque:
            kind = "cheque"
        elif new_invoice and old_invoice and ref_key(new_invoice) == ref_key(old_invoice):
            kind = "facture"
        elif not numbers_conflict and not cheque_conflict and candidate.get("fingerprint") and candidate.get("fingerprint") == prior.get("fingerprint"):
            kind = "contenu_identique"
        elif (
            not numbers_conflict
            and not cheque_conflict
            and candidate.get("party")
            and candidate.get("date")
            and candidate.get("date") == prior.get("date")
            and parties_match(candidate.get("party") or "", prior.get("party") or "")
            and amounts_close(candidate.get("amount"), prior.get("amount"))
        ):
            kind = "operation"
        elif (
            not numbers_conflict
            and not cheque_conflict
            and len(new_tokens) >= 25
            and len(prior.get("tokens") or ()) >= 25
            and amounts_close(candidate.get("amount"), prior.get("amount"))
        ):
            union = new_tokens | prior["tokens"]
            if union and len(new_tokens & prior["tokens"]) / len(union) >= 0.92:
                kind = "contenu_similaire"
        if not kind:
            continue
        other = _counterpart(prior)
        where = _where(prior)
        if kind == "fichier_identique":
            message = f"Doublon détecté : le fichier « {new_name} » est identique {_a(prior)} ({where}). Il n'a pas été comptabilisé."
        elif kind == "cheque":
            message = (
                f"Doublon détecté : le fichier « {new_name} » porte le même numéro de chèque "
                f"({candidate.get('cheque_number')}) que {other}. Il n'a pas été comptabilisé."
            )
        elif kind == "facture":
            message = (
                f"Doublon détecté : le fichier « {new_name} » porte le même numéro de facture "
                f"({candidate.get('invoice_number')}) que {other}. Il n'a pas été comptabilisé."
            )
        elif kind == "contenu_identique":
            message = f"Doublon détecté : le fichier « {new_name} » a le même contenu que {other}. Il n'a pas été comptabilisé."
        elif kind == "operation":
            amount = candidate.get("amount")
            pretty = f"{amount:,.0f} XOF".replace(",", " ") if isinstance(amount, (int, float)) else ""
            message = (
                f"Doublon détecté : le fichier « {new_name} » reprend une opération déjà enregistrée "
                f"({candidate.get('party') or 'tiers'}, {candidate.get('date') or 'date inconnue'}"
                + (f", {pretty}" if pretty else "")
                + f") dans {other}. Il n'a pas été comptabilisé."
            )
        else:
            message = (
                f"Doublon détecté : le fichier « {new_name} » est très proche {_de(prior)} "
                f"(même montant). Il n'a pas été comptabilisé."
            )
        return {
            "kind": kind,
            "message": message,
            "files": _files(new_name, prior.get("filename") or ""),
            "prior_id": prior.get("id"),
        }
    return None
