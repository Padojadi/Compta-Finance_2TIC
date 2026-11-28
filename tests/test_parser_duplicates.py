from app.duplicates import find_duplicate, fingerprint, tokens
from app.parser import parse_document

INVOICE = """
2TIC
FACTURE N° FAC-2026-100
Date : 02/04/2026
Facturé à : SONATEL
Total HT : 2 000 000
TVA 18% : 360 000
Total TTC : 2 360 000 FCFA
Prestation cybersécurité annuelle
"""

SUPPLIER = """
FACTURE N° FAC-2026-014
Date : 12/03/2026
Fournisseur : Orange Sénégal
Facturé à : 2TIC
Total HT : 1 000 000
TVA 18% : 180 000
Total TTC : 1 180 000 FCFA
Loyer fibre optique
"""

CHEQUE = """
CHEQUE N° 458721
Date : 05/06/2026
À l'ordre de : Orange Sénégal
Montant : 500 000 FCFA
Banque : BICIS
"""


def test_parse_sales_invoice_and_supplier_invoice():
    sales = parse_document(INVOICE, "2TIC", 0.18)
    assert sales["sens"] == "client"
    assert sales["numero"] == "FAC-2026-100"
    assert sales["date"] == "2026-04-02"
    assert sales["montant_ht"] == 2_000_000
    assert sales["tva"] == 360_000
    assert sales["ttc"] == 2_360_000
    assert sales["activite"] == "cyber"
    assert "SONATEL" in sales["partie"]

    supplier = parse_document(SUPPLIER, "2TIC", 0.18)
    assert supplier["sens"] == "fournisseur"
    assert supplier["numero"] == "FAC-2026-014"
    assert supplier["ttc"] == 1_180_000
    assert "Orange" in supplier["partie"]
    assert supplier["activite"] == "connectivite"


def test_parse_cheque():
    parsed = parse_document(CHEQUE, "2TIC", 0.18)
    assert parsed["doc_type"] == "cheque"
    assert parsed["sens"] == "decaissement"
    assert parsed["numero_cheque"] == "458721"
    assert parsed["ttc"] == 500_000
    assert parsed["date"] == "2026-06-05"


def test_same_invoice_number_is_a_duplicate_and_names_both_files():
    parsed = parse_document(INVOICE, "2TIC")
    candidate = {
        "filename": "scan-sonatel.png",
        "sha256": "abc",
        "fingerprint": fingerprint(INVOICE),
        "tokens": tokens(INVOICE),
        "invoice_number": parsed["numero"],
        "cheque_number": "",
        "party": parsed["partie"],
        "date": parsed["date"],
        "amount": parsed["ttc"],
    }
    prior = {
        "id": "doc-1",
        "filename": "facture-sonatel.pdf",
        "sha256": "zzz",
        "fingerprint": fingerprint(INVOICE),
        "tokens": tokens(INVOICE),
        "invoice_number": "FAC-2026-100",
        "amount": 2_360_000,
        "party": "SONATEL",
        "date": "2026-04-02",
    }
    alert = find_duplicate(candidate, [prior])
    assert alert is not None
    assert alert["kind"] == "facture"
    assert "scan-sonatel.png" in alert["message"]
    assert "facture-sonatel.pdf" in alert["message"]
    assert alert["files"] == ["scan-sonatel.png", "facture-sonatel.pdf"]


def test_two_invoices_from_same_supplier_are_not_duplicates():
    first = SUPPLIER
    second = SUPPLIER.replace("FAC-2026-014", "FAC-2026-015").replace("1 000 000", "1 250 000").replace("180 000", "225 000").replace("1 180 000", "1 475 000")
    parsed = parse_document(second, "2TIC")
    alert = find_duplicate(
        {
            "filename": "facture-015.pdf",
            "sha256": "b",
            "fingerprint": fingerprint(second),
            "tokens": tokens(second),
            "invoice_number": parsed["numero"],
            "cheque_number": "",
            "party": parsed["partie"],
            "date": parsed["date"],
            "amount": parsed["ttc"],
        },
        [
            {
                "filename": "facture-014.pdf",
                "sha256": "a",
                "fingerprint": fingerprint(first),
                "tokens": tokens(first),
                "invoice_number": "FAC-2026-014",
                "party": "Orange Sénégal",
                "date": "2026-03-12",
                "amount": 1_180_000,
            }
        ],
    )
    assert alert is None


def test_manual_entry_blocks_the_same_operation():
    alert = find_duplicate(
        {
            "filename": "recu-loyer.jpg",
            "sha256": "img",
            "fingerprint": None,
            "tokens": set(),
            "invoice_number": "",
            "cheque_number": "",
            "party": "Orange Sénégal",
            "date": "2026-03-12",
            "amount": 1_180_000,
        },
        [
            {
                "filename": "",
                "label": "MAN-0004 — Orange Sénégal",
                "invoice_number": "",
                "party": "Orange Senegal",
                "date": "2026-03-12",
                "amount": 1_180_000,
            }
        ],
    )
    assert alert is not None
    assert "recu-loyer.jpg" in alert["message"]
    assert "MAN-0004" in alert["message"]
    assert alert["files"] == ["recu-loyer.jpg"]


def test_identical_file_alert_names_both_files():
    alert = find_duplicate(
        {
            "filename": "facture-b.docx",
            "sha256": "abc",
            "fingerprint": None,
            "tokens": set(),
            "invoice_number": "FAC-1",
            "cheque_number": "",
            "party": "",
            "date": "",
            "amount": 1,
        },
        [{"filename": "facture-a.docx", "sha256": "abc", "same_batch": True}],
    )
    assert alert is not None
    assert alert["kind"] == "fichier_identique"
    assert "au fichier « facture-a.docx »" in alert["message"]
    assert "facture-b.docx" in alert["message"]
    assert alert["files"] == ["facture-b.docx", "facture-a.docx"]
