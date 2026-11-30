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
    assert sales["flux"] == "recette"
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
    assert parsed["sens"] == "encaissement"
    assert parsed["flux"] == "recette"
    assert parsed["numero_cheque"] == "458721"
    assert parsed["ttc"] == 500_000
    assert parsed["date"] == "2026-06-05"
    assert "Orange" in parsed["partie"]


def test_every_cheque_is_a_receipt_whoever_the_payee():
    payees = ("2TIC", "2TIC SUARL", "Paul D Jacques Diouf", "Paul Dominique Jacques Diouf", "Paul Diou", "Orange Sénégal")
    for payee in payees:
        text = f"CHEQUE N° 77\nDate : 02/02/2026\nÀ l'ordre de : {payee}\nDe la part de : Moussa Ba\nMontant : 40 000 FCFA\n"
        parsed = parse_document(text, "2TIC", 0.18)
        assert parsed["flux"] == "recette", payee
        assert parsed["sens"] == "encaissement", payee
        assert parsed["ttc"] == 40_000
        assert "Moussa" in parsed["partie"]


def test_account_credits_are_receipts_and_debits_are_left_out():
    text = """
RELEVE DE COMPTE
Titulaire : Paul Dominique Jacques Diouf
Date : 15/03/2026
12/03/2026 Virement reçu de SONATEL Crédit 1 500 000 FCFA
13/03/2026 Frais Débit 5 000 FCFA
14/03/2026 Versement de Awa Sarr Crédit 80 000 FCFA
"""
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["flux"] == "recette"
    assert parsed["ttc"] == 1_580_000
    assert [(row["party"], row["amount"], row["date"]) for row in parsed["credits"]] == [
        ("SONATEL", 1_500_000, "2026-03-12"),
        ("Awa Sarr", 80_000, "2026-03-14"),
    ]


def test_credit_on_each_named_account_is_a_receipt():
    accounts = ("2TIC", "2TIC SUARL", "Paul D Jacques Diouf", "Paul Dominique Jacques Diouf", "Paul Diou")
    for account in accounts:
        text = f"AVIS DE CREDIT\nCompte au nom de {account}\nDate : 04/04/2026\nMontant : 120 000 FCFA\nVirement reçu de CBAO\n"
        parsed = parse_document(text, "2TIC", 0.18)
        assert parsed["flux"] == "recette", account
        assert parsed["ttc"] == 120_000
        assert parsed["credits"][0]["amount"] == 120_000
        assert "CBAO" in parsed["credits"][0]["party"]


def test_credit_marked_on_a_statement_column_is_a_receipt():
    text = """
RELEVE DE COMPTE
Titulaire : 2TIC SUARL
Date Libellé Débit Crédit
03/05/2026 Virement SONATEL 250 000 CR
04/05/2026 Retrait 10 000 D
"""
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["flux"] == "recette"
    assert parsed["ttc"] == 250_000
    assert len(parsed["credits"]) == 1


def test_a_credit_on_someone_elses_account_is_not_a_receipt():
    text = """
RELEVE DE COMPTE
Titulaire : Orange Sénégal
01/02/2026 Virement Crédit 90 000 FCFA
"""
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["flux"] != "recette"


def test_payment_terms_do_not_turn_a_supplier_invoice_into_a_receipt():
    text = SUPPLIER + "\nRèglement : crédit 30 jours\nBanque : BICIS\n"
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["sens"] == "fournisseur"
    assert parsed["flux"] == "depense"
    assert "credits" not in parsed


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


CARDALIS = """
Facture N° : FA2503936
04/07/25
SARL CARDALIS
PAUL DOMINIQUE JACQUES DIOUF
418,00 € 20% 83,60 €
Net à Payer 00,00 €
Totaux en Euros
"""

TERANGA = """
TERANGA DIGITAL SERVICES
Facture N°01220625
Le 22/06/2025
Client : 2TIC
TOTAL  150 000 FCFA
La présente facture est arrêtée à Cent cinquante mille Francs CFA HTVA (150 000 FCFA HTVA).
"""

FABAKHAIRA = """
FABAKHAIRA EQUIPEMENT ET SERVICE TELECOMS
Date CLIENT
28/06/2025 NOM 2TIC
Net à payer 1 000 000 F CFA
"""


def test_cardalis_euro_invoice_keeps_the_french_vat_inside_the_cost():
    parsed = parse_document(CARDALIS, "2TIC", 0.18)
    assert parsed["numero"] == "FA2503936"
    assert parsed["date"] == "2025-07-04"
    assert parsed["partie"] == "Cardalis"
    assert parsed["sens"] == "fournisseur"
    assert parsed["devise"] == "EUR"
    assert parsed["montant_ht"] == 501.60
    assert parsed["tva"] == 0
    assert parsed["tva_etrangere"] == 83.60
    assert parsed["ttc"] == 501.60
    assert parsed["reglee"] is True


def test_a_cramped_euro_vat_line_keeps_the_tax_beside_the_cost():
    text = "CARDALIS\nFacture N° FA2400648\n31/01/2024\nPAUL DIOUF\n289,89 €20%1449,45 €\nTotaux en Euros\n"
    parsed = parse_document(text, "2TIC", 0.18)
    assert parsed["tva_etrangere"] == 289.89
    assert parsed["tva"] == 0
    assert parsed["montant_ht"] == 1739.34


def test_teranga_invoice_to_2tic_is_a_supplier_charge_without_vat():
    parsed = parse_document(TERANGA, "2TIC", 0.18)
    assert parsed["numero"] == "01220625"
    assert parsed["date"] == "2025-06-22"
    assert parsed["sens"] == "fournisseur"
    assert parsed["partie"] == "Teranga Digital Services"
    assert parsed["montant_ht"] == 150_000
    assert parsed["tva"] == 0
    assert parsed["ttc"] == 150_000


def test_a_numbered_invoice_is_not_the_same_operation_as_an_unnumbered_one():
    alert = find_duplicate(
        {
            "filename": "Invoice-MOMYXD4J-0002_aa1c.pdf",
            "sha256": "b",
            "fingerprint": "fp-b",
            "tokens": set(),
            "invoice_number": "MOMYXD4J-0002",
            "cheque_number": "",
            "party": "StackBlitz",
            "date": "2025-12-20",
            "amount": 25,
        },
        [
            {
                "filename": "Invoice-MOMYXD4J-0001_0d35.pdf",
                "sha256": "a",
                "fingerprint": "fp-a",
                "tokens": set(),
                "invoice_number": "",
                "cheque_number": "",
                "party": "StackBlitz",
                "date": "2025-12-20",
                "amount": 25,
            }
        ],
    )
    assert alert is None


def test_english_invoice_number_is_kept():
    parsed = parse_document(
        "Invoice number MOMYXD4J-0002\nDate of issue December 20, 2025\n$25.00 USD\nStackBlitz",
        "2TIC",
        0.18,
    )
    assert parsed["numero"] == "MOMYXD4J-0002"
    assert parsed["date"] == "2025-12-20"
    assert parsed["devise"] == "USD"
    assert parsed["ttc"] == 25


def test_a_dollar_amount_without_the_word_usd_is_kept_in_dollars():
    parsed = parse_document(
        "Receipt\n\nInvoice number MOMYXD4J-0005\nDate paid April 17, 2026\n$25.00 paid on April 17, 2026\nStackBlitz",
        "2TIC",
        0.18,
    )
    assert parsed["numero"] == "MOMYXD4J-0005"
    assert parsed["devise"] == "USD"
    assert parsed["ttc"] == 25
    assert parsed["date"] == "2026-04-17"


def test_a_zero_read_as_the_letter_o_is_the_same_invoice():
    alert = find_duplicate(
        {
            "filename": "Receipt-2521-1187_fcf0.pdf",
            "sha256": "r",
            "fingerprint": "fp-r",
            "tokens": set(),
            "invoice_number": "CHONMAKB-0001",
            "cheque_number": "",
            "party": "StackBlitz",
            "date": "2026-03-19",
            "amount": 30,
        },
        [
            {
                "filename": "Invoice-CH0NMAKB-0001_9e2e.pdf",
                "sha256": "i",
                "fingerprint": "fp-i",
                "tokens": set(),
                "invoice_number": "CH0NMAKB-0001",
                "cheque_number": "",
                "party": "StackBlitz",
                "date": "2026-03-19",
                "amount": 30,
            }
        ],
    )
    assert alert is not None
    assert "Receipt-2521-1187_fcf0.pdf" in alert["message"]
    assert "Invoice-CH0NMAKB-0001_9e2e.pdf" in alert["message"]


def test_a_title_line_does_not_hide_the_invoice_number():
    parsed = parse_document(
        "Invoice\n\nInvoice number MOMYXD4J-0002\nDate of issue December 20, 2025\n$25.00 USD\nStackBlitz",
        "2TIC",
        0.18,
    )
    assert parsed["numero"] == "MOMYXD4J-0002"


def test_fabakhaira_net_is_not_split_into_invented_vat():
    parsed = parse_document(FABAKHAIRA, "2TIC", 0.18)
    assert parsed["date"] == "2025-06-28"
    assert parsed["partie"] == "Fabakhaira"
    assert parsed["sens"] == "fournisseur"
    assert parsed["ttc"] == 1_000_000
    assert parsed["tva"] == 0
    assert parsed["reglee"] is False
