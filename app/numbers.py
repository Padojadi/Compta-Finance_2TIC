"""Conversions numériques partagées (montants XOF, taux)."""

from __future__ import annotations


def money(value) -> int:
    """Arrondit un montant au franc CFA le plus proche."""
    if value is None or value == "":
        return 0
    if isinstance(value, str):
        raw = value.strip().replace("\u00a0", "").replace(" ", "")
        if not raw:
            return 0
        if "," in raw and "." in raw:
            if raw.rfind(",") > raw.rfind("."):
                raw = raw.replace(".", "").replace(",", ".")
            else:
                raw = raw.replace(",", "")
        elif "," in raw:
            left, right = raw.rsplit(",", 1)
            if len(right) <= 2:
                raw = left.replace(".", "") + "." + right
            else:
                raw = raw.replace(",", "")
        value = raw
    return int(round(float(value)))


def blank_money(value):
    """None si la cellule est vide, sinon un montant entier."""
    if value is None or value == "":
        return None
    return money(value)


def as_rate(value, default: float = 0.0) -> float:
    """Accepte 0,30 ou 30 pour un taux de 30 %."""
    if value is None or value == "":
        return default
    rate = float(value)
    if rate > 1:
        rate = rate / 100.0
    if rate < 0:
        return 0.0
    return rate


def as_int(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    return int(round(float(value)))


def as_year(value, default: int) -> int:
    year = as_int(value, default)
    if year < 1990 or year > 2200:
        return default
    return year


def ratio(numerator: int, denominator: int) -> float:
    if not denominator:
        return 0.0
    return numerator / denominator
