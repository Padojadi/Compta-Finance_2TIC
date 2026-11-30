"""État financier imprimable."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .engine import build_statements

_FONTS = False


def _ensure_fonts():
    global _FONTS
    if _FONTS:
        return
    regular = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    bold = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("DejaVu", str(regular)))
        pdfmetrics.registerFont(TTFont("DejaVuBold", str(bold)))
    _FONTS = True


def _font(bold=False) -> str:
    _ensure_fonts()
    if "DejaVu" in pdfmetrics.getRegisteredFontNames():
        return "DejaVuBold" if bold else "DejaVu"
    return "Helvetica-Bold" if bold else "Helvetica"


def _amount(value) -> str:
    return f"{int(round(value or 0)):,}".replace(",", " ")


def _percent(value) -> str:
    return f"{(value or 0) * 100:.1f} %".replace(".", ",")


def _table(headers, rows, col_widths):
    data = [headers] + rows
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), _font(True)),
                ("FONTNAME", (0, 1), (-1, -1), _font(False)),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), "#1C2B29"),
                ("TEXTCOLOR", (0, 0), (-1, 0), "white"),
                ("BACKGROUND", (0, 1), (-1, -1), "#FFFcf7"),
                ("TEXTCOLOR", (0, 1), (-1, -1), "#1C2B29"),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.2, "#E4D9C8"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return table


def build_pdf(state: dict) -> bytes:
    statements = build_statements(state)
    years = statements["annees"]
    company = state["societe"]
    mode = state["affichage"]["mode"]
    scenario = statements["reel"] if mode == "reel" else statements["prevision"]
    mode_label = {"prevision": "Prévisionnel", "reel": "Réel", "compare": "Prévisionnel (le réel figure au comparatif)"}[mode]
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"États financiers {company['raison_sociale']}",
    )
    story = []
    story.append(Paragraph(f"<font face='{_font(True)}' size='16'>{company['raison_sociale']}</font>", style=_style()))
    story.append(Paragraph(f"{company.get('forme') or ''} · {company.get('ville') or 'Dakar'} · {company.get('secteur') or ''}", _style(9)))
    identity = " · ".join(part for part in [company.get("ninea") and f"NINEA {company['ninea']}", company.get("rccm") and f"RCCM {company['rccm']}"] if part)
    if identity:
        story.append(Paragraph(identity, _style(9)))
    story.append(Paragraph(f"États financiers {years[0]}–{years[-1]} · {mode_label} · montants en {state['hypotheses']['devise']}", _style(10)))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Compte de résultat", _style(13, True)))
    story.append(Spacer(1, 2 * mm))
    headers = ["Poste"] + [str(year) for year in years]
    pnl_keys = ["ca", "couts_directs", "marge_brute", "personnel", "autres_charges", "ebitda", "dotations", "ebit", "charges_financieres", "resultat_avant_impot", "impot", "resultat_net"]
    labels = {item["key"]: item["label"] for item in statements["lignes_pnl"]}
    rows = []
    for key in pnl_keys:
        rows.append([labels[key]] + [_amount(year[key]) for year in scenario["annees"]])
    rows.append(["Marge nette"] + [_percent(year["marge_nette_pct"]) for year in scenario["annees"]])
    width = 270 * mm
    story.append(_table(headers, rows, [70 * mm] + [(width - 70 * mm) / 5] * 5))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Bilan", _style(13, True)))
    story.append(Spacer(1, 2 * mm))
    balance_keys = [
        ("immobilisations_nettes", "Immobilisations nettes"),
        ("stocks", "Stocks"),
        ("creances_clients", "Créances clients"),
        ("autres_creances", "Autres créances"),
        ("tresorerie", "Trésorerie"),
        ("total_actif", "Total actif"),
        ("capital", "Capital"),
        ("reserves", "Réserves"),
        ("report_a_nouveau", "Report à nouveau"),
        ("resultat_net", "Résultat"),
        ("dettes_financieres", "Dettes financières"),
        ("fournisseurs", "Fournisseurs"),
        ("dettes_fiscales", "Dettes fiscales"),
        ("total_passif", "Total passif"),
    ]
    balance_rows = [[label] + [_amount(year[key]) for year in scenario["annees"]] for key, label in balance_keys]
    story.append(_table(headers, balance_rows, [70 * mm] + [(width - 70 * mm) / 5] * 5))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Flux de trésorerie", _style(13, True)))
    story.append(Spacer(1, 2 * mm))
    flow_keys = [
        ("flux_exploitation", "Exploitation"),
        ("flux_investissement", "Investissement"),
        ("flux_financement", "Financement"),
        ("variation_tresorerie", "Variation"),
        ("tresorerie", "Trésorerie de clôture"),
    ]
    flow_rows = [[label] + [_amount(year[key]) for year in scenario["annees"]] for key, label in flow_keys]
    story.append(_table(headers, flow_rows, [70 * mm] + [(width - 70 * mm) / 5] * 5))
    if statements["controles"]:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph("Contrôles", _style(13, True)))
        for item in statements["controles"][:12]:
            story.append(Paragraph(f"{item['niveau'].capitalize()} — {item['message']}", _style(8)))
    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "Document de gestion. L'impôt est calculé avec le taux d'IS des hypothèses. L'écart de rapprochement, s'il existe, est isolé au bilan.",
            _style(8),
        )
    )
    document.build(story)
    return buffer.getvalue()


def _style(size=11, bold=False):
    from reportlab.lib.styles import ParagraphStyle

    return ParagraphStyle(
        "body",
        fontName=_font(bold),
        fontSize=size,
        leading=size + 3,
        textColor="#1C2B29",
    )
