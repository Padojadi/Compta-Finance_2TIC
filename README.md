# Compta 2TIC

Application de gestion pour produire les états financiers d'une société de services télécoms, IT et cybersécurité, à partir du modèle Excel joint et d'un formulaire couvrant toutes ses rubriques.

Les pièces (factures, reçus, chèques) se déposent en une fois : PDF, Word, JPEG, TIFF et PNG. Le texte de chaque fichier est lu. Un doublon — fichier identique, même numéro, ou opération déjà saisie — ouvre une alerte qui cite le nom des fichiers et n'est pas comptabilisé. Une facture en euros est convertie au cours fixe du franc CFA, 1 EUR = 655,957 XOF.

Le tableau de bord, le compte de résultat et les soldes intermédiaires se lisent par mois. À l'ouverture, le mois affiché est le mois précédent, celui de la déclaration à déposer. Le bouton Année retrouve la vue de l'exercice. Le bilan, les flux et le BFR restent ceux de l'exercice.

Le dossier `déclaration` contient les formulaires DGID joints : TVA, impôt sur les sociétés, CEL sur la valeur locative et CEL sur la valeur ajoutée. Le dossier `déclaration/references` conserve les déclarations déjà faites (TVA de septembre 2026, annexe et lettre rectificative de CEL VL de janvier 2024). Au mois n, si le mois n-1 n'a aucun mouvement, son formulaire reprend les montants du mois n-2. D'autres modèles PDF, Word, Excel, JSON ou images peuvent y être ajoutés par le bouton **Ajouter un formulaire**. L'import des pièces renseigne les lignes en même temps que les états. **Enregistrer** garde un brouillon. **Valider** n'accepte qu'un formulaire entièrement renseigné, hors lignes facultatives, et le dépose dans `formulaire declarations renseigné`. **Importer un formulaire finalisé** y range aussi un formulaire déjà produit dans un autre système ; un doublon est signalé avec le nom du fichier.

## Lancer en local

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# Lecture des images et des PDF scannés :
# sudo apt install tesseract-ocr tesseract-ocr-fra poppler-utils antiword
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Ouvrir http://127.0.0.1:8080. Le bouton **Exemple** charge un jeu de démonstration, clairement indiqué comme tel.

Sans `COMPTA_PASSWORD`, l'application est ouverte. Avant de l'exposer, définissez ce mot de passe : un formulaire de connexion apparaît.

## États produits

Prévisionnel sur cinq ans, réel alimenté par les pièces, et comparatif. Le classeur et le PDF reprennent le compte de résultat, le bilan, les flux, le SIG, le BFR, la paie, les immobilisations, la dette, les clients, les fournisseurs, la fiscalité, les KPI, le budget, les projets et le journal.

Corrections par rapport au classeur d'origine :

- l'impôt utilise le taux d'IS, et non la cellule de TVA ;
- le bilan est articulé avec le résultat et les flux ; l'écart éventuel reste visible ;
- la paie, les immobilisations, les dettes et les factures alimentent les états.

## Déploiement

Le script `deploy/deploy.sh` copie l'application et lance `deploy/install.sh` (venv, nginx, systemd). Il lui faut la **clé privée** SSH :

```bash
SSH_KEY=~/.ssh/id_ed25519 ./deploy/deploy.sh root@195.110.35.45
```

Un fichier `.pub` ne permet pas d'ouvrir la session. Le mot de passe d'accès est écrit une seule fois dans `/etc/compta-2tic.env` sur le serveur.
