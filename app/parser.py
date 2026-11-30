"""Lecture structurée d'une facture, d'un reçu ou d'un chèque déjà transcrit en texte."""

from __future__ import annotations

import re
import unicodedata

from .numbers import money

MONTHS = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

ACTIVITIES = [
    ("telecoms", ("roaming", "ipx", "terminaison", "interconnexion")),
    ("sms", ("a2p", "sms", "messaging", "messagerie")),
    ("connectivite", ("fibre", "internet", "connectiv", "bande passante", "liaison")),
    ("cloud", ("cloud", "datacenter", "data center", "hebergement", "hébergement", "vps")),
    ("cyber", ("cyber", "securite", "sécurité", "soc", "pentest", "pare-feu", "pare feu")),
    ("it", ("integration", "intégration", "infogerance", "infogérance", "développement", "developpement")),
    ("conseil", ("conseil", "audit")),
    ("support", ("maintenance", "support")),
    ("licences", ("licence", "abonnement", "saas")),
]

AMOUNT = r"(\d{1,3}(?:[ \u00a0.]\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)"


def fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return text.lower()


def parse_amount_token(raw: str) -> float | None:
    if raw is None:
        return None
    token = str(raw).strip().replace("\u00a0", " ").replace(" ", "")
    if not token or not re.search(r"\d", token):
        return None
    if "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            token = token.replace(".", "").replace(",", ".")
        else:
            token = token.replace(",", "")
    elif "," in token:
        left, right = token.rsplit(",", 1)
        token = left.replace(".", "") + "." + right if len(right) <= 2 else token.replace(",", "")
    elif token.count(".") > 1:
        token = token.replace(".", "")
    elif "." in token:
        left, right = token.rsplit(".", 1)
        if len(right) == 3 and left.isdigit():
            token = left + right
    try:
        return float(token)
    except ValueError:
        return None


def _search_amount(text: str, label: str) -> float | None:
    for match in re.finditer(label + r"[^0-9]{0,40}" + AMOUNT, text, flags=re.IGNORECASE):
        start = match.start(1)
        prefix = text[max(0, start - 4):start]
        if re.search(r"FR\s*$", prefix, flags=re.IGNORECASE):
            continue
        value = parse_amount_token(match.group(1))
        if value is None or value >= 1_000_000_000:
            continue
        return value
    return None


def _percent_pair(text: str) -> tuple[float, float, float] | None:
    """Deux montants autour d'un taux : la base est celle dont le taux redonne l'autre."""
    pattern = r"(\d[\d \u00a0.]*,\d{2})\s*€?\s*(\d{1,2}(?:[.,]\d+)?)\s*%\s*(\d[\d \u00a0.]*,\d{2})"
    for match in re.finditer(pattern, text):
        left = parse_amount_token(match.group(1))
        rate = parse_amount_token(match.group(2).replace("%", ""))
        right = parse_amount_token(match.group(3))
        if left is None or right is None or not rate:
            continue
        if abs(left * rate / 100 - right) <= 0.05:
            return round(left, 2), round(right, 2), round(left + right, 2)
        if abs(right * rate / 100 - left) <= 0.05:
            return round(right, 2), round(left, 2), round(left + right, 2)
    return None


def _clean_party(value: str | None) -> str:
    if not value:
        return ""
    line = value.strip().splitlines()[0]
    line = re.split(r"\s{2,}|\||;", line)[0]
    return line.strip(" -:\t")[:80]


def _party_after(text: str, label: str) -> str:
    match = re.search(label + r"\s*[:\-]?\s*(.+)", text, flags=re.IGNORECASE)
    return _clean_party(match.group(1) if match else "")


def _parse_date(text: str) -> str:
    headed = re.search(
        r"(?:pay[eé]e?\s+le|date)[^0-9]{0,30}(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2,4})",
        text,
        flags=re.IGNORECASE,
    )
    match = headed or re.search(r"(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2,4})", text)
    if match:
        day, month, year = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if year < 100:
            year += 2000 if year < 70 else 1900
        if 1 <= day <= 31 and 1 <= month <= 12 and 1990 <= year <= 2200:
            return f"{year:04d}-{month:02d}-{day:02d}"
    months = "|".join(sorted({fold(name) for name in MONTHS}, key=len, reverse=True))
    english = re.search(rf"({months})\s+(\d{{1,2}}),?\s+(\d{{4}})", fold(text), flags=re.IGNORECASE)
    if english:
        month = MONTHS.get(english.group(1).lower()) or MONTHS.get(fold(english.group(1)))
        day = int(english.group(2))
        year = int(english.group(3))
        if month and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    written = re.search(rf"(\d{{1,2}})\s+({months})\s+(\d{{4}})", fold(text), flags=re.IGNORECASE)
    if written:
        day = int(written.group(1))
        month = MONTHS[written.group(2).lower()]
        year = int(written.group(3))
        if 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    return ""


def _reference(text: str, kind: str) -> str:
    if kind == "cheque":
        pattern = r"ch[eè]ques?\s*(?:n[°ºo]|no|num[eé]ro)?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{1,30})"
    else:
        pattern = r"(?:facture|invoice|re[cç]u|quittance|pi[eè]ce)\s*(?:n[°ºo]|no|num(?:[eé]ro|ber)|r[eé]f(?:[eé]rence)?)?\s*[:\-]?\s*([A-Z0-9\-\/]*\d[A-Z0-9\-\/]*)"
    for match in re.finditer(pattern, text, flags=re.IGNORECASE):
        token = match.group(1).strip(" .,:;")
        if re.search(r"\d", token):
            return token[:40]
    return ""


def _guess_activity(text: str) -> str:
    folded = fold(text)
    for activity, words in ACTIVITIES:
        if any(word in folded for word in words):
            return activity
    return "autres"


def _guess_nature(text: str) -> str:
    folded = fold(text)
    if any(word in folded for word in ("immobilisation", "serveur", "materiel informatique", "matériel informatique", "ordinateur", "switch", "routeur")):
        return "immobilisation"
    if any(word in folded for word in ("terminaison", "roaming", "trafic", "interconnexion", "sous-traitance", "sous traitance", "achat de capacite", "achat de capacité")):
        return "direct"
    return "externe"


def _ours(name: str, company: str) -> bool:
    """La société, ou Paul Diouf lorsqu'une pièce est établie à son nom."""
    folded_name = fold(name)
    if not folded_name:
        return False
    folded_company = fold(company)
    if folded_company and (folded_company in folded_name or folded_name in folded_company):
        return True
    compact = folded_name.replace(" ", "")
    if "2tic" in compact:
        return True
    words = set(folded_name.split())
    # Paul Diouf, Paul D Jacques Diouf, Paul Dominique Jacques Diouf.
    # « Paul Diou » est la lecture tronquée du même nom.
    return "paul" in words and any(word.startswith("diou") for word in words)


_HOLDER_LABELS = (
    r"compte\s+au\s+nom\s+de",
    r"titulaire(?:\s+du\s+compte)?",
    r"intitul[eé](?:\s+du\s+compte)?",
    r"nom\s+du\s+compte",
    r"au\s+nom\s+de",
)


def _holder_name(text: str, company: str) -> str:
    """Nom du titulaire quand le compte est celui de 2TIC ou de Paul Diouf."""
    for label in _HOLDER_LABELS:
        party = _party_after(text, label)
        if party and _ours(party, company):
            return party
    head = "\n".join((text or "").splitlines()[:6])
    folded = fold(head)
    compact = re.sub(r"[^a-z0-9]", "", folded)
    if "2tic" in compact:
        return "2TIC SUARL" if "suarl" in folded else (company.strip() or "2TIC")
    if re.search(r"\bpaul\b", folded) and re.search(r"\bdiouf\b", folded):
        if "dominique" in folded:
            return "Paul Dominique Jacques Diouf"
        return "Paul D Jacques Diouf"
    if re.search(r"\bpaul\b", folded) and re.search(r"\bdiou\b", folded):
        return "Paul Diou"
    return ""


def _held_by_us(text: str, company: str) -> bool:
    for label in _HOLDER_LABELS:
        party = _party_after(text, label)
        if party and _ours(party, company):
            return True
    if not re.search(r"\b(releve|avis de credit)\b", fold(text)):
        return False
    return bool(_holder_name(text, company))


def _counterparty(text: str) -> str:
    match = re.search(
        r"(?:re[cç]u\s+de|virement(?:\s+re[cç]u)?\s+(?:de|du)|versement\s+de|de\s+la\s+part\s+de)\s*[:\-]?\s*(.+)",
        text or "",
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    tail = re.split(r"\b(?:cr[eé]dits?|d[eé]bits?|montant)\b|\d", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0]
    party = _clean_party(tail)
    return "" if party.lower() in {"credit", "debit"} else party


def _amount_near_credit(line: str) -> float | None:
    """Montant d'un crédit, hors délai de paiement et hors crédit de TVA."""
    folded_line = fold(line)
    if re.search(r"credit\s+(?:de\s+)?\d+\s+jours", folded_line):
        return None
    if re.search(r"credit\s+de\s+tva", folded_line):
        return None
    if re.search(r"\bdebits?\b", folded_line) and not re.search(r"\bcredits?\b", folded_line):
        return None
    for pattern in (
        r"credits?\s*[:\-]?\s*" + AMOUNT,
        AMOUNT + r"\s*(?:fcfa|xof|f\s*cfa)?\s*credits?\b",
    ):
        match = re.search(pattern, folded_line)
        if not match:
            continue
        value = parse_amount_token(match.group(1))
        if value is not None and 0 < value < 1_000_000_000:
            return value
    return None


def _amount_marked_credit(line: str) -> float | None:
    """Montant en fin de ligne marqué CR ou C, sur un relevé à deux colonnes."""
    folded_line = fold(line)
    if re.search(r"\bdebits?\b", folded_line):
        return None
    match = re.search(r"(?:^|\s)" + AMOUNT + r"\s*(?:cr|c)\s*$", folded_line)
    if not match:
        return None
    value = parse_amount_token(match.group(1))
    if value is None or value <= 0 or value >= 1_000_000_000:
        return None
    return value


def _account_credits(text: str, company: str) -> list[dict]:
    """Chaque crédit d'un compte 2TIC ou Paul Diouf. Un débit n'est pas repris."""
    if not _held_by_us(text, company):
        return []
    folded = fold(text)
    statement = bool(re.search(r"\bdebit", folded) and re.search(r"\bcredit", folded))
    holder = _holder_name(text, company) or company.strip() or "2TIC"
    rows = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        amount = _amount_near_credit(line)
        if amount is None and statement:
            amount = _amount_marked_credit(line)
        if amount is None:
            continue
        party = _counterparty(line)
        if party and _ours(party, company):
            party = ""
        rows.append({"amount": amount, "date": _parse_date(line), "party": party or holder})
    if rows:
        return rows
    if not re.search(r"avis de credit", folded):
        return []
    amount = _search_amount(text, r"(?:montant|somme)")
    if amount is None:
        token = re.search(AMOUNT + r"\s*(?:fcfa|xof|f\s*cfa)\b", folded)
        amount = parse_amount_token(token.group(1)) if token else None
    if amount is None or amount <= 0:
        return []
    party = _counterparty(text)
    if party and _ours(party, company):
        party = ""
    return [{"amount": amount, "date": _parse_date(text), "party": party or holder}]


def _flux(sens: str) -> str:
    if sens in {"client", "encaissement"}:
        return "recette"
    if sens in {"fournisseur", "decaissement", "immobilisation"}:
        return "depense"
    return ""


def _classify(text: str) -> str:
    folded = fold(text)
    if re.search(r"\bcheques?\b", folded):
        return "cheque"
    if re.search(r"facture\s*n", folded):
        return "facture"
    if re.search(r"\brecu\b|\breceipt\b|\bquittance\b", folded):
        return "recu"
    if re.search(r"\bfacture\b|\binvoice\b", folded):
        return "facture"
    if re.search(r"\breleve\b", folded):
        return "releve"
    return "autre"


def _currency(text: str) -> str:
    folded = fold(text)
    if re.search(r"\b(eur|euro|euros)\b", folded):
        return "EUR"
    if re.search(r"\b(usd|dollar|dollars)\b", folded):
        return "USD"
    if re.search(r"\b(xof|fcfa|f cfa|cfa|francs?)\b", folded):
        return "XOF"
    if re.search(r"\$\s*\d", text):
        return "USD"
    return ""


def reconcile(ht, tva, ttc, rate: float) -> tuple[int | None, int | None, int | None]:
    if ht is None and tva is None and ttc is None:
        return None, None, None
    if ht is not None and ttc is not None:
        return money(ht), money(ttc) - money(ht), money(ttc)
    if ht is not None and tva is not None:
        return money(ht), money(tva), money(ht) + money(tva)
    if ttc is not None and tva is not None:
        return money(ttc) - money(tva), money(tva), money(ttc)
    if ht is not None:
        tax = money(float(ht) * rate)
        return money(ht), tax, money(ht) + tax
    tax_base = money(float(ttc) / (1 + rate)) if rate else money(ttc)
    return tax_base, money(ttc) - tax_base, money(ttc)


def _hosting_net(text: str) -> float | None:
    """Net d'une facture VPS. Une remise en fin de ligne est déduite du prix."""
    if "vps" not in fold(text) and "ligne web" not in fold(text):
        return None
    prices = []
    for raw in text.splitlines():
        line = raw.strip()
        folded = fold(line)
        if not line or any(word in folded for word in ("montant ht", "net a payer", "tva (")):
            continue
        if re.search(r"\*\s*\d+[.,]\d{2}\s*$", line) and "euro" not in folded:
            continue
        decimal = re.search(r"(-?\d+[.,]\d{2})\s*$", line)
        if decimal:
            value = parse_amount_token(decimal.group(1))
            if value is not None:
                prices.append(value)
            continue
        if "offre" in folded or "remise" in folded:
            whole = re.search(r"(-?\d+(?:[.,]\d{2})?)\s*$", line)
            if whole:
                value = parse_amount_token(whole.group(1))
                if value is not None:
                    prices.append(-abs(value))
    if not prices:
        return None
    return round(sum(prices), 2)


def parse_document(text: str, company_name: str = "", vat_rate: float = 0.18) -> dict:
    """Retourne un brouillon de pièce. Les montants sont en francs."""
    source = text or ""
    kind = _classify(source)
    currency = _currency(source)
    folded = fold(source)
    explicit_zero_vat = bool(re.search(r"tva\s*\(\s*0(?:[.,]0+)?\s*%\s*\)", folded) or re.search(r"\bhtva\b", folded))
    hosting = _hosting_net(source)
    pair = None if hosting is not None else _percent_pair(source)
    if pair:
        ht, tva, ttc = pair
    else:
        ht = hosting if hosting is not None else _search_amount(source, r"(?:total\s*h\.?\s*t\.?|montant\s*h\.?\s*t\.?|hors\s*taxe)")
        tva = 0.0 if explicit_zero_vat or hosting is not None else _search_amount(source, r"(?:montant\s*de\s*la\s*)?tva(?:\s*\(?\s*\d{1,2}(?:[.,]\d+)?\s*%\s*\)?)?")
        ttc = hosting if hosting is not None else _search_amount(source, r"(?:total\s*t\.?\s*t\.?\s*c\.?|montant\s*t\.?\s*t\.?\s*c\.?|net\s*[àa]\s*payer|total\s*[àa]\s*payer)")
    if ht is None and explicit_zero_vat:
        htva_amount = re.search(
            r"(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)\s*(?:fcfa|f\s*cfa)\s*htva",
            source,
            flags=re.IGNORECASE,
        )
        if htva_amount:
            ht = parse_amount_token(htva_amount.group(1))
    if currency == "USD" and ttc is None and ht is None:
        dollars = re.search(r"\$\s*(\d+[.,]\d{2})", source)
        if dollars:
            ht = ttc = parse_amount_token(dollars.group(1))
            tva = 0.0
    if ttc is None:
        currency_amount = re.search(AMOUNT + r"\s*(?:fcfa|xof|f\s*cfa)\b", source, flags=re.IGNORECASE)
        if currency_amount and kind in {"cheque", "recu", "autre", "releve"}:
            ttc = parse_amount_token(currency_amount.group(1))
        elif currency_amount and ttc is None and ht is None:
            ttc = parse_amount_token(currency_amount.group(1))
    tva_etrangere = None
    if currency == "EUR":
        ht_i = None if ht is None else round(float(ht), 2)
        tva_i = 0.0 if explicit_zero_vat or hosting is not None or tva in (0, 0.0) else (None if tva is None else round(float(tva), 2))
        if ttc is None and ht_i is not None:
            ttc_i = round(ht_i + (tva_i or 0), 2)
        else:
            ttc_i = None if ttc is None else round(float(ttc), 2)
        if explicit_zero_vat or hosting is not None:
            tva_i = 0.0
            if ht_i is not None:
                ttc_i = ht_i
        elif ht_i and tva_i and abs((tva_i / ht_i) - vat_rate) > 0.015:
            tva_etrangere = tva_i
            ht_i = round(ht_i + tva_i, 2)
            tva_i = 0.0
            ttc_i = ht_i
    else:
        stated_vat = bool(re.search(r"\btva\b", folded))
        ht_i, tva_i, ttc_i = reconcile(ht, tva, ttc, 0.0 if explicit_zero_vat or not stated_vat else vat_rate)
    billed_to = _party_after(source, r"factur[eé]e?\s+[àa]") or _party_after(source, r"client factur[eé]")
    supplier = _party_after(source, r"fournisseur")
    client = _party_after(source, r"client")
    beneficiary = _party_after(source, r"[àa]\s+l['’ ]ordre\s+de") or _party_after(source, r"beneficiaire")
    received_from = _party_after(source, r"re[cç]u\s+de")
    company = fold(company_name).strip()
    billed_fold = fold(billed_to)
    sens = "a_qualifier"
    party = supplier or client or billed_to or beneficiary or received_from
    named_for = _party_after(source, r"au nom de")
    paid_to = _party_after(source, r"(?:paiement|versement|virement|r[eè]glement)\s+[àa]")
    if kind == "cheque":
        # Tout chèque est une recette : à l'ordre de 2TIC, de 2TIC SUARL,
        # de Paul Diouf, ou de tout autre bénéficiaire.
        sens = "encaissement"
        drawer = _party_after(source, r"(?:tireur|emetteur|émetteur|de la part de)") or named_for
        if _ours(beneficiary, company):
            party = drawer or "Client"
        else:
            party = drawer or beneficiary or party or "Client"
    elif kind == "recu":
        if received_from or named_for:
            sens = "encaissement"
            party = received_from or named_for
        else:
            sens = "decaissement"
            party = supplier or billed_to or party
    elif kind == "facture":
        if _ours(client, company) or _ours(billed_to, company):
            sens = "fournisseur"
            party = supplier or "Fournisseur"
        elif company and billed_to and company not in billed_fold:
            sens = "client"
            party = billed_to
        elif supplier and not client:
            sens = "fournisseur"
            party = supplier
        elif client and not supplier:
            sens = "client"
            party = client
        else:
            sens = "a_qualifier"
    if paid_to and _ours(paid_to, company) and sens != "fournisseur":
        sens = "encaissement"
        party = "2TIC"
    issuer = ""
    if "ligne web services" in folded:
        issuer = "Ligne Web Services"
    elif "cardalis" in folded:
        issuer = "Cardalis"
    elif "teranga digital" in folded:
        issuer = "Teranga Digital Services"
    elif "fabakhaira" in folded:
        issuer = "Fabakhaira"
    elif "stackblitz" in folded or "bolt.new" in folded:
        issuer = "StackBlitz"
    credit_rows = _account_credits(source, company) if kind not in {"facture", "cheque"} and currency in {"", "XOF"} else []
    if issuer and kind == "autre" and (ht is not None or ttc is not None):
        kind = "facture"
        sens = "fournisseur"
        party = issuer
        credit_rows = []
    elif issuer and kind in {"facture", "recu"}:
        sens = "fournisseur" if kind == "facture" else sens
        party = issuer
        if kind == "facture":
            credit_rows = []
    if credit_rows:
        sens = "encaissement"
        named = next((item["party"] for item in credit_rows if item.get("party")), "")
        party = named or _holder_name(source, company) or party or "Client"
        total = sum(item["amount"] for item in credit_rows)
        ttc_i = money(total)
        ht_i = ttc_i
        tva_i = 0
    net_due = _search_amount(source, r"net\s*[àa]\s*(?:payer|devoir)")
    acompte = _search_amount(source, r"acompte")
    settled = bool(
        re.search(r"pay[eé]e?\s+le|date\s+paid|paiement\s+re[cç]u", source, flags=re.IGNORECASE)
        or net_due == 0
        or (acompte and ttc_i is not None and abs(float(acompte) - float(ttc_i)) < 0.05)
    )
    invoice_number = "" if kind == "cheque" else _reference(source, "piece")
    cheque_number = _reference(source, "cheque") if kind == "cheque" else ""
    confidence = "haute"
    if ttc_i is None:
        confidence = "nulle"
    elif not party or sens == "a_qualifier":
        confidence = "basse"
    elif not invoice_number and not cheque_number:
        confidence = "moyenne"
    result = {
        "doc_type": kind,
        "sens": sens,
        "flux": _flux(sens),
        "partie": party,
        "numero": invoice_number,
        "numero_cheque": cheque_number,
        "date": _parse_date(source),
        "montant_ht": ht_i,
        "tva": tva_i,
        "tva_etrangere": tva_etrangere,
        "ttc": ttc_i,
        "devise": currency or "XOF",
        "activite": _guess_activity(source),
        "nature": _guess_nature(source),
        "reglee": settled,
        "confiance": confidence,
        "contrat": _party_after(source, r"(?:contrat|bon de commande)\s*(?:n[°ºo])?"),
    }
    if credit_rows and sens == "encaissement":
        result["credits"] = [
            {"amount": money(item["amount"]), "date": item.get("date") or "", "party": item.get("party") or party}
            for item in credit_rows
        ]
    return result
