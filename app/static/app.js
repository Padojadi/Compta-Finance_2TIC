const NAV = [
  ["tableau", "Tableau de bord"],
  ["societe", "Société et hypothèses"],
  ["ca", "CA par activité"],
  ["resultat", "Compte de résultat"],
  ["sig", "SIG"],
  ["bilan", "Bilan"],
  ["flux", "Flux de trésorerie"],
  ["bfr", "BFR"],
  ["tresorerie", "Journal de trésorerie"],
  ["immos", "Immobilisations"],
  ["dettes", "Dette et financements"],
  ["clients", "Clients et créances"],
  ["fournisseurs", "Fournisseurs"],
  ["charges", "Charges par nature"],
  ["personnel", "Charges de personnel"],
  ["fiscalite", "Fiscalité"],
  ["kpis", "KPIs"],
  ["budget", "Budget vs réel"],
  ["previsions", "Prévisions 5 ans"],
  ["projets", "Projets et contrats"],
  ["journal", "Journal comptable"],
  ["declarations", "Déclarations"],
  ["pieces", "Pièces et alertes"],
];

const MODE_LABEL = { prevision: "Prévisionnel", reel: "Réel", compare: "Comparé" };
const SOURCE = {
  prevision: "Prévision", pieces: "Pièces", saisie: "Saisie", bareme: "Barème", paie: "Paie",
  grille: "Grille", registre: "Registre", delai: "Délais", journal: "Journal", dette: "Dette",
  fiscalite: "Fiscalité", flux: "Flux",
};
const PNL = [
  ["ca", "Chiffre d'affaires"], ["couts_directs", "Coûts directs / achats de services"],
  ["marge_brute", "Marge brute", true], ["marge_brute_pct", "Marge brute %", true, true],
  ["personnel", "Charges de personnel"], ["autres_charges", "Autres charges opérationnelles"],
  ["autres_impots", "Autres impôts et taxes"], ["ebitda", "EBITDA", true], ["ebitda_pct", "EBITDA %", true, true],
  ["dotations", "Dotations aux amortissements"], ["ebit", "EBIT", true], ["ebit_pct", "EBIT %", true, true],
  ["charges_financieres", "Charges financières"], ["resultat_avant_impot", "Résultat avant impôt", true],
  ["impot", "Impôt sur les sociétés"], ["resultat_net", "Résultat net", true],
  ["marge_nette_pct", "Marge nette %", true, true], ["dividendes", "Dividendes", true],
];
const ADJUSTABLE = ["ca", "couts_directs", "personnel", "autres_charges", "autres_impots", "dotations", "charges_financieres", "impot"];
const BILAN = [
  ["immobilisations_nettes", "Immobilisations nettes"], ["stocks", "Stocks"],
  ["creances_clients", "Créances clients"], ["autres_creances", "Autres créances"],
  ["tresorerie", "Trésorerie"], ["ecart_actif", "Écart de rapprochement (actif)"],
  ["total_actif", "Total actif", true], ["capital", "Capital"], ["reserves", "Réserves"],
  ["report_a_nouveau", "Report à nouveau"], ["resultat_net", "Résultat de l'exercice"],
  ["dividendes", "Dividendes à déduire"], ["dettes_financieres", "Dettes financières"],
  ["fournisseurs", "Fournisseurs"], ["dettes_fiscales", "Dettes fiscales et sociales"],
  ["autres_passifs", "Autres passifs"], ["ecart_passif", "Écart de rapprochement (passif)"],
  ["total_passif", "Total passif", true],
];
const BILAN_EDIT = ["immobilisations_nettes", "stocks", "creances_clients", "autres_creances", "tresorerie", "dettes_financieres", "fournisseurs", "dettes_fiscales", "autres_passifs"];
const SIG = [
  ["ca", "Ventes de services"], ["couts_directs", "Coûts directs"], ["marge_brute", "Marge brute", true],
  ["autres_charges", "Charges externes"], ["personnel", "Charges de personnel"],
  ["autres_impots", "Autres impôts et taxes"], ["ebitda", "Excédent brut d'exploitation", true],
  ["dotations", "Dotations"], ["ebit", "Résultat d'exploitation", true],
  ["charges_financieres", "Charges financières"], ["resultat_avant_impot", "Résultat courant", true],
  ["impot", "Impôt sur les sociétés"], ["resultat_net", "Résultat net", true],
];
const FLUX = [
  ["ebitda", "EBITDA"], ["variation_bfr", "Variation du BFR d'exploitation"],
  ["flux_exploitation", "Flux d'exploitation", true], ["capex", "Investissements"],
  ["flux_investissement", "Flux d'investissement", true], ["dividendes", "Dividendes"],
  ["flux_financement", "Flux de financement", true], ["variation_tresorerie", "Variation de trésorerie", true],
  ["tresorerie_ouverture", "Trésorerie d'ouverture"], ["tresorerie_theorique", "Trésorerie théorique"],
  ["tresorerie", "Trésorerie retenue", true],
];
const BFR = [
  ["stocks", "Stocks"], ["creances_clients", "Créances clients"], ["autres_creances", "Autres créances"],
  ["fournisseurs", "Fournisseurs (−)"], ["dettes_fiscales", "Dettes fiscales et sociales (−)"],
  ["bfr", "BFR", true], ["variation_bfr", "Variation du BFR d'exploitation"],
];
const STATUS = [["emise", "Émise"], ["partielle", "Partielle"], ["soldee", "Soldée"], ["annule", "Annulée"], ["brouillon", "Brouillon"]];
const NATURES = [["direct", "Coût direct"], ["externe", "Charge externe"], ["immobilisation", "Immobilisation"]];
const CASH = ["Encaissement client", "Décaissement fournisseur", "Salaires", "Impôts", "CAPEX", "Emprunt", "Dividendes", "Autre"];
const REGISTERS = {
  tresorerie: {
    title: "Journal de trésorerie",
    hint: "Encaissements et décaissements. Si ce journal contient des lignes, il devient la trésorerie du réel.",
    columns: [
      ["date", "Date", "date"], ["libelle", "Libellé", "text"], ["encaissements", "Encaissements", "money"],
      ["decaissements", "Décaissements", "money"], ["categorie", "Catégorie", "select", CASH], ["projet", "Projet / contrat", "text"],
    ],
  },
  immos: {
    state: "immobilisations", detail: "immobilisations",
    title: "Immobilisations",
    hint: "La valeur nette et la dotation alimentent le bilan et le compte de résultat. Sans registre, le CAPEX suit le ratio des hypothèses.",
    columns: [
      ["actif", "Actif", "text"], ["date_acquisition", "Date d'acquisition", "date"], ["valeur_brute", "Valeur brute", "money"],
      ["duree", "Durée (ans)", "int"], ["projet", "Projet / service", "text"],
    ],
    computed: [{ label: "VNC de l'exercice", render: (_row, detail) => money((detail.vnc || [])[yearIndex()] || 0) }],
  },
  dettes: {
    state: "dettes",
    title: "Dette et financements",
    hint: "Le solde et le taux calculent la charge financière et la dette au bilan jusqu'à l'échéance.",
    columns: [
      ["preteur", "Prêteur", "text"], ["type", "Type", "text"], ["montant_initial", "Montant initial", "money"],
      ["solde", "Solde", "money"], ["taux", "Taux", "percent"], ["echeance", "Échéance", "date"],
      ["mensualite", "Mensualité", "money"], ["garantie", "Garantie", "text"],
    ],
  },
  clients: {
    state: "clients", detail: "clients",
    title: "Clients et créances",
    hint: "Chaque facture alimente le chiffre d'affaires réel et le poste clients. Le prévisionnel continue de venir du CA par activité.",
    columns: [
      ["client", "Client", "text"], ["contrat", "Contrat", "text"], ["facture", "Facture", "text"],
      ["date_facture", "Date facture", "date"], ["echeance", "Échéance", "date"], ["montant_ht", "Montant HT", "money"],
      ["tva", "TVA", "money"], ["ttc", "TTC", "money"], ["encaissement", "Encaissement", "money"],
      ["statut", "Statut", "select", STATUS], ["activite", "Activité", "activity"],
    ],
    computed: [{ label: "Reste", render: (row, detail) => money(detail.reste ?? remaining(row, "encaissement")) }],
  },
  fournisseurs: {
    state: "fournisseurs", detail: "fournisseurs",
    title: "Fournisseurs",
    hint: "Nature « coût direct » ou « charge externe » pour le résultat. « Immobilisation » crée aussi une ligne d'actif.",
    columns: [
      ["fournisseur", "Fournisseur", "text"], ["contrat", "Contrat", "text"], ["facture", "Facture", "text"],
      ["date_facture", "Date facture", "date"], ["echeance", "Échéance", "date"], ["montant_ht", "Montant HT", "money"],
      ["tva", "TVA", "money"], ["ttc", "TTC", "money"], ["paiement", "Paiement", "money"],
      ["nature", "Nature", "select", NATURES], ["statut", "Statut", "select", STATUS],
    ],
    computed: [{ label: "Reste", render: (row, detail) => money(detail.reste ?? remaining(row, "paiement")) }],
  },
  personnel: {
    state: "personnel", detail: "personnel",
    title: "Charges de personnel",
    hint: "Une ligne sans année est reconduite et inflatée. Le coût annuel entre dans l'EBITDA.",
    columns: [
      ["fonction", "Fonction", "text"], ["effectif", "Effectif", "int"], ["salaire_mensuel", "Salaire mensuel moyen", "money"],
      ["charges_pct", "Charges sociales %", "percent"], ["annee", "Année", "int"],
    ],
    computed: [{ label: "Coût de l'exercice", render: (_row, detail) => money((detail.cout_par_annee || [])[yearIndex()] || 0) }],
  },
  fiscalite: {
    state: "fiscalite", detail: "fiscalite",
    title: "Fiscalité",
    hint: "L'impôt sur les sociétés du compte de résultat suit le taux d'IS, sauf si vous saisissez ici une base ou un montant. La TVA payée réduit la dette de TVA.",
    columns: [
      ["impot", "Impôt / taxe", "text"], ["base", "Base", "money"], ["taux", "Taux", "percent"],
      ["montant", "Montant", "money"], ["echeance", "Échéance", "date"], ["paye", "Payé", "money"], ["annee", "Année", "int"],
    ],
    computed: [{ label: "Solde", render: (_row, detail) => detail.solde == null ? "—" : money(detail.solde) }],
  },
  projets: {
    state: "projets",
    title: "Projets et contrats",
    hint: "Le carnet de commandes est suivi ici. Il n'est pas ajouté automatiquement au CA, pour éviter un double comptage.",
    columns: [
      ["client", "Client", "text"], ["projet", "Projet", "text"], ["type", "Type", "text"],
      ["valeur_contrat", "Valeur contrat", "money"], ["date_debut", "Début", "date"], ["date_fin", "Fin", "date"],
      ["ca_prevu", "CA prévu", "money"], ["ca_realise", "CA réalisé", "money"],
      ["marge_prevue", "Marge prévue", "percent"], ["marge_realisee", "Marge réalisée", "percent"],
      ["statut", "Statut", "select", ["ouvert", "en cours", "clos", "perdu"]],
    ],
  },
  journal: {
    state: "journal",
    title: "Journal comptable",
    hint: "Les pièces génèrent un journal de travail inspiré du SYSCOHADA. Les états sont calculés depuis les rubriques ; le journal doit rester équilibré.",
    columns: [
      ["date", "Date", "date"], ["piece", "N° pièce", "text"], ["compte", "Compte", "text"],
      ["libelle", "Libellé", "text"], ["debit", "Débit", "money"], ["credit", "Crédit", "money"],
      ["centre", "Centre de coût", "text"], ["projet", "Projet", "text"],
    ],
  },
};

let model = null;
let route = "tableau";
let dirty = false;
let declDirty = false;
const declPeriod = {};
let busy = false;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}
function money(value) {
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(Math.round(Number(value) || 0));
}
function pct(value) {
  return new Intl.NumberFormat("fr-FR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(Number(value) || 0);
}
const MONTHS = ["", "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
function yearIndex() { return model.state.affichage.annee || 0; }
function years() { return model.statements.annees; }
function selectedMonth() {
  const value = model.state.affichage.mois;
  if (value === 0) return 0;
  if (value) return Number(value);
  const calendar = model.calendrier || {};
  if (years()[yearIndex()] === calendar.annee_declaration) return calendar.mois_declaration || 0;
  return 0;
}
function monthReel() {
  const month = selectedMonth();
  if (!month) return null;
  return model.statements.mensuel?.[yearIndex()]?.[month - 1] || null;
}
function uid() {
  const raw = (window.crypto && crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(16).slice(2)).replace(/-/g, "");
  return raw.slice(0, 12);
}
function remaining(row, paidKey) {
  return Math.max(0, (Number(row.ttc) || 0) - (Number(row[paidKey]) || 0));
}
function parseNumber(raw) {
  let value = String(raw).replace(/\s|\u00a0/g, "");
  if (value.includes(",") && value.includes(".")) {
    value = value.lastIndexOf(",") > value.lastIndexOf(".") ? value.replace(/\./g, "").replace(",", ".") : value.replace(/,/g, "");
  } else if (value.includes(",")) {
    const parts = value.split(",");
    const right = parts.pop();
    value = right.length <= 2 ? parts.join("").replace(/\./g, "") + "." + right : value.replace(/,/g, "");
  } else if ((value.match(/\./g) || []).length > 1) {
    value = value.replace(/\./g, "");
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
}
function cast(element) {
  const type = element.dataset.type || "text";
  const raw = "value" in element ? String(element.value).trim() : "";
  if (!raw) {
    if (element.dataset.empty === "keep") return null;
    if (type === "text" || type === "date" || type === "select") return "";
    return 0;
  }
  if (type === "percent") return parseNumber(raw) / 100;
  if (type === "money" || type === "int" || type === "number") return type === "int" ? Math.round(parseNumber(raw)) : parseNumber(raw);
  return element.value;
}
function setPath(root, path, value) {
  const parts = path.split(".");
  let cursor = root;
  for (let index = 0; index < parts.length - 1; index += 1) cursor = cursor[parts[index]];
  cursor[parts[parts.length - 1]] = value;
}
function toast(message) {
  let node = document.getElementById("toast");
  if (!node) {
    node = document.createElement("div");
    node.id = "toast";
    document.body.appendChild(node);
  }
  node.textContent = message;
  node.classList.add("on");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => node.classList.remove("on"), 4600);
}
async function api(url, options) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (response.status === 401) {
    renderLogin();
    const error = new Error("auth");
    error.auth = true;
    throw error;
  }
  if (!response.ok) {
    const error = new Error(typeof payload.detail === "string" ? payload.detail : "La requête n'a pas abouti.");
    error.manquants = payload.manquants;
    throw error;
  }
  return payload;
}
function readDom() {
  if (!model) return;
  document.querySelectorAll("[data-path]").forEach((element) => setPath(model.state, element.dataset.path, cast(element)));
  document.querySelectorAll("[data-grid='ca']").forEach((element) => {
    model.state.ca[element.dataset.id][Number(element.dataset.index)] = cast(element);
  });
  document.querySelectorAll("[data-grid='charge']").forEach((element) => {
    const row = model.state.charges_nature.find((item) => item.id === element.dataset.id);
    if (row) row.montants[Number(element.dataset.index)] = cast(element);
  });
  document.querySelectorAll("[data-activity-name]").forEach((element) => {
    const activity = model.state.activites.find((item) => item.id === element.dataset.activityName);
    if (activity) activity.nom = element.value;
  });
  document.querySelectorAll("[data-charge-name]").forEach((element) => {
    const row = model.state.charges_nature.find((item) => item.id === element.dataset.chargeName);
    if (row) row.nom = element.value;
  });
  const rebuilt = {};
  document.querySelectorAll("tr[data-collection]").forEach((tr) => {
    const name = tr.dataset.collection;
    rebuilt[name] = rebuilt[name] || [];
    const row = { id: tr.dataset.rowId };
    if (tr.dataset.documentId) row.document_id = tr.dataset.documentId;
    if (tr.dataset.fichier) row.fichier = tr.dataset.fichier;
    if (tr.dataset.cheque) row.numero_cheque = tr.dataset.cheque;
    tr.querySelectorAll("[data-field]").forEach((element) => { row[element.dataset.field] = cast(element); });
    rebuilt[name].push(row);
  });
  Object.entries(rebuilt).forEach(([name, rows]) => { model.state[name] = rows; });
}
function localDuplicates() {
  const found = [];
  ["clients", "fournisseurs"].forEach((name) => {
    const seen = new Map();
    (model.state[name] || []).forEach((row) => {
      const key = String(row.facture || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
      if (!key) return;
      if (seen.has(key)) found.push([seen.get(key), row]);
      else seen.set(key, row);
    });
  });
  return found;
}
async function persist() {
  readDom();
  const duplicates = localDuplicates();
  if (duplicates.length) {
    showNotice(duplicates.map(([first, second]) => ({
      message: `Doublon détecté : la pièce ${first.facture || "sans numéro"} est saisie deux fois${filePhrase(first, second)}. La seconde n'est pas additionnée dans les états.`,
      files: [first.fichier, second.fichier].filter(Boolean),
    })), "Doublon détecté");
  }
  const saved = await api("/api/state", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(model.state),
  });
  model = saved;
  dirty = false;
  render();
}
function filePhrase(first, second) {
  const names = [first.fichier, second.fichier].filter(Boolean);
  if (names.length === 2) return `, dans les fichiers « ${names[0]} » et « ${names[1]} »`;
  if (names.length === 1) return `, dans le fichier « ${names[0]} »`;
  return " (saisies manuelles)";
}
function markDirty() { dirty = true; const button = document.querySelector("[data-action='save']"); if (button) { button.classList.add("dirty"); button.textContent = "Enregistrer"; } }

function inputValue(value, type) {
  if (value == null || value === "") return "";
  if (type === "percent") return String(Math.round(Number(value) * 1000) / 10);
  return String(value);
}
function field(label, path, type, value, hint = "") {
  const shown = inputValue(value, type);
  const empty = type === "money" || type === "percent" || type === "int" ? "" : "";
  const htmlType = type === "date" ? "date" : "text";
  return `<label class="field"><span>${esc(label)}</span><input data-path="${esc(path)}" data-type="${type}"${empty} type="${htmlType}" value="${esc(shown)}">${hint ? `<small>${esc(hint)}</small>` : ""}</label>`;
}
function options(list, current) {
  return list.map((item) => {
    const id = Array.isArray(item) ? item[0] : item;
    const label = Array.isArray(item) ? item[1] : item;
    return `<option value="${esc(id)}"${String(current) === String(id) ? " selected" : ""}>${esc(label)}</option>`;
  }).join("");
}
function visibleIndexes() {
  if (model.state.affichage.portee === "annee") return [yearIndex()];
  return [0, 1, 2, 3, 4];
}
function sheet(scenario, lines) {
  const indexes = visibleIndexes();
  const head = indexes.map((index) => `<th>${years()[index]}</th>`).join("");
  const body = lines.map((line) => {
    const [key, label, total, percent] = line;
    const cells = indexes.map((index) => {
      const value = scenario.annees[index][key];
      return `<td class="${total ? "strong" : ""} ${!percent && Number(value) < 0 ? "neg" : ""}">${percent ? pct(value) : money(value)}</td>`;
    }).join("");
    const source = scenario.annees[yearIndex()].sources?.[key];
    const badge = source && !total ? `<em class="src">${esc(SOURCE[source] || source)}</em>` : "";
    return `<tr class="${total ? "total" : ""}"><th>${esc(label)} ${badge}</th>${cells}</tr>`;
  }).join("");
  return `<div class="scroll"><table class="sheet"><thead><tr><th>Poste</th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function compareSheet(lines) {
  const index = yearIndex();
  const year = years()[index];
  const left = model.statements.prevision.annees[index];
  const right = model.statements.reel.annees[index];
  const body = lines.map((line) => {
    const [key, label, total, percent] = line;
    const gap = percent ? null : (Number(right[key]) || 0) - (Number(left[key]) || 0);
    return `<tr class="${total ? "total" : ""}"><th>${esc(label)}</th><td>${percent ? pct(left[key]) : money(left[key])}</td><td>${percent ? pct(right[key]) : money(right[key])}</td><td class="${gap < 0 ? "neg" : ""}">${percent ? "—" : money(gap)}</td></tr>`;
  }).join("");
  return `<div class="scroll"><table class="sheet"><thead><tr><th>Poste</th><th>Prévision ${year}</th><th>Réel ${year}</th><th>Écart</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
function monthSheet(lines, row) {
  const body = lines.map((line) => {
    const [key, label, total, percent] = line;
    const value = row[key];
    return `<tr class="${total ? "total" : ""}"><th>${esc(label)}</th><td class="${!percent && Number(value) < 0 ? "neg" : ""}">${percent ? pct(value) : money(value)}</td></tr>`;
  }).join("");
  const label = `${MONTHS[row.mois]} ${row.annee}`;
  return `<div class="scroll"><table class="sheet"><thead><tr><th>Poste</th><th>${esc(label)}</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
function statement(lines, intro) {
  const row = monthReel();
  const covered = row && lines.every((line) => line[0] in row);
  if (covered) {
    return `<section class="card"><h2>${esc(intro.title)} — ${esc(MONTHS[row.mois])} ${row.annee}</h2><p>Mois réel, constitué des pièces datées de ce mois. Le prévisionnel du modèle reste annuel.</p>${monthSheet(lines, row)}</section>`;
  }
  const mode = model.state.affichage.mode;
  const body = mode === "compare" ? compareSheet(lines) : sheet(mode === "reel" ? model.statements.reel : model.statements.prevision, lines);
  const note = row ? ` Ce tableau reste celui de l'exercice ${years()[yearIndex()]}. Le mois choisi s'applique au tableau de bord, au compte de résultat et aux soldes intermédiaires.` : "";
  return `<section class="card"><h2>${esc(intro.title)}</h2><p>${esc(intro.text)}${esc(note)}</p>${body}</section>`;
}
function adjustmentForm(group, keys, labels) {
  const index = yearIndex();
  const fields = keys.map((key) => field(labels[key] || key, `saisies.${group}.${key}.${index}`, "money", model.state.saisies[group][key][index], "Laisser vide pour garder le calcul.")).join("");
  return `<section class="card"><h2>Ajuster le réel ${years()[index]}</h2><p>Une valeur saisie ici remplace le calcul de la colonne Réel pour cet exercice. Effacez-la pour revenir au calcul.</p><div class="form-grid">${fields}</div></section>`;
}
function labelMap(lines) {
  return Object.fromEntries(lines.map((line) => [line[0], line[1]]));
}

function renderDashboard() {
  const index = yearIndex();
  const year = years()[index];
  const row = monthReel();
  const cards = row
    ? [["Chiffre d'affaires", "ca"], ["Charges externes", "autres_charges"], ["Résultat du mois", "resultat_net"], ["Décaissements", "decaissements"]].map(([label, key]) => `
    <article class="kpi"><span>${esc(label)} ${esc(MONTHS[row.mois])} ${year}</span><strong>${money(row[key])}</strong><em>${row.pieces} pièce${row.pieces > 1 ? "s" : ""} datée${row.pieces > 1 ? "s" : ""} de ce mois</em></article>`).join("")
    : [["Chiffre d'affaires", "ca"], ["EBITDA", "ebitda"], ["Résultat net", "resultat_net"], ["Trésorerie", "tresorerie"]].map(([label, key]) => `
    <article class="kpi"><span>${esc(label)} ${year}</span><strong>${money(model.statements.reel.annees[index][key])}</strong><em>Prévision ${money(model.statements.prevision.annees[index][key])}</em></article>`).join("");
  const checks = model.statements.controles.length
    ? `<ul class="list">${model.statements.controles.map((item) => `<li><strong>${esc(item.niveau)}</strong> — ${esc(item.message)}${item.fichiers?.length ? ` <em class="src">${item.fichiers.map(esc).join(" · ")}</em>` : ""}</li>`).join("")}</ul>`
    : "<p>Aucun écart signalé sur les contrôles automatiques.</p>";
  const openAlerts = (model.alerts || []).filter((item) => !item.acknowledged);
  return `
    ${model.state.demo ? `<div class="banner demo">Jeu de démonstration chargé. Les montants servent à lire les états, ils ne sont pas ceux d'une société réelle.</div>` : ""}
    <div class="kpi-grid">${cards}</div>
    <section class="card"><div class="card-head"><div><h2>Importer les pièces</h2><p>PDF, Word, JPEG, JPG, PNG, TIFF, scans, dossier, zip ou rar. Plusieurs fichiers partent en une fois. Recettes comptabilise chaque fichier comme une recette. Dépenses comptabilise chaque fichier comme une dépense. Général suit le contenu. Un doublon est signalé avec le nom des fichiers et n'est pas comptabilisé.</p></div></div>${importLanes(false)}</section>
    <section class="card"><h2>Contrôles ${year}</h2>${checks}${openAlerts.length ? `<p class="note">${openAlerts.length} alerte(s) de doublon non lue(s). Voir Pièces et alertes.</p>` : ""}</section>
    <section class="card"><h2>Ce que cet état ajoute au modèle</h2><ul class="list">${(model.ameliorations || []).map((item) => `<li>${esc(item)}</li>`).join("")}</ul></section>`;
}
function renderSociete() {
  const society = model.state.societe;
  const hypothesis = model.state.hypotheses;
  const identity = [
    field("Raison sociale", "societe.raison_sociale", "text", society.raison_sociale),
    field("Forme", "societe.forme", "text", society.forme),
    field("Secteur", "societe.secteur", "text", society.secteur),
    field("Adresse", "societe.adresse", "text", society.adresse),
    field("Ville", "societe.ville", "text", society.ville),
    field("Pays", "societe.pays", "text", society.pays),
    field("NINEA", "societe.ninea", "text", society.ninea),
    field("RCCM", "societe.rccm", "text", society.rccm),
    field("Email", "societe.email", "text", society.email),
    field("Téléphone", "societe.telephone", "text", society.telephone),
  ].join("");
  const params = [
    field("Devise", "hypotheses.devise", "text", hypothesis.devise),
    field("Année de départ", "hypotheses.annee_depart", "int", hypothesis.annee_depart, "Le modèle Excel partait de 2027. Cinq exercices sont construits à partir de cette année."),
    field("Taux IS %", "hypotheses.taux_is", "percent", hypothesis.taux_is, "Utilisé pour l'impôt. Le classeur d'origine prenait par erreur la cellule de TVA."),
    field("TVA %", "hypotheses.tva", "percent", hypothesis.tva),
    field("DSO clients (jours)", "hypotheses.dso", "int", hypothesis.dso),
    field("DPO fournisseurs (jours)", "hypotheses.dpo", "int", hypothesis.dpo),
    field("Délai de stock (jours)", "hypotheses.delai_stock", "int", hypothesis.delai_stock),
    field("Marge brute cible %", "hypotheses.marge_brute_cible", "percent", hypothesis.marge_brute_cible),
    field("Inflation des charges %", "hypotheses.inflation_charges", "percent", hypothesis.inflation_charges),
    field("CAPEX / CA %", "hypotheses.capex_sur_ca", "percent", hypothesis.capex_sur_ca, "Utilisé seulement s'il n'y a pas de registre d'immobilisations."),
    field("Durée d'amortissement (ans)", "hypotheses.duree_amortissement", "int", hypothesis.duree_amortissement),
    field("Distribution de dividendes %", "hypotheses.taux_distribution", "percent", hypothesis.taux_distribution),
    field("Trésorerie minimale", "hypotheses.tresorerie_minimale", "money", hypothesis.tresorerie_minimale),
    field("Trésorerie initiale", "hypotheses.tresorerie_initiale", "money", hypothesis.tresorerie_initiale, "Pour un bilan d'ouverture équilibré : capital + réserves + dettes déjà tirées − immobilisations déjà en stock."),
    field("Capital", "hypotheses.capital", "money", hypothesis.capital),
    field("Réserves", "hypotheses.reserves", "money", hypothesis.reserves),
  ].join("");
  const growth = hypothesis.croissance.map((rate, index) => field(`Croissance CA année ${index + 2} %`, `hypotheses.croissance.${index}`, "percent", rate)).join("");
  return `<section class="card"><h2>Identification</h2><div class="form-grid">${identity}</div></section><section class="card"><h2>Hypothèses</h2><div class="form-grid">${params}${growth}</div></section>`;
}
function renderCa() {
  const head = years().map((year) => `<th>${year}</th>`).join("");
  const body = model.state.activites.map((activity) => {
    const cells = years().map((_year, index) => `<td><input data-grid="ca" data-id="${esc(activity.id)}" data-index="${index}" data-type="money" data-empty="keep" value="${esc(inputValue(model.state.ca[activity.id][index], "money"))}"></td>`).join("");
    return `<tr><th><input data-activity-name="${esc(activity.id)}" value="${esc(activity.nom)}"></th>${cells}<td><button type="button" class="ghost" data-action="del-activity" data-id="${esc(activity.id)}">Retirer</button></td></tr>`;
  }).join("");
  const totals = model.statements.details.ca_prevision.map((value, index) => `<td class="strong">${money(value)}${model.statements.details.ca_projete[index] ? `<div class="src">croissance</div>` : ""}</td>`).join("");
  return `<section class="card"><div class="card-head"><div><h2>CA par activité</h2><p>Ces montants alimentent le prévisionnel. Une année entièrement vide est projetée avec le taux de croissance. Les factures clients alimentent, elles, le réel.</p></div><button type="button" class="secondary" data-action="add-activity">Ajouter une activité</button></div><div class="scroll"><table class="sheet editable"><thead><tr><th>Activité</th>${head}<th></th></tr></thead><tbody>${body}<tr class="total"><th>Total prévisionnel</th>${totals}<td></td></tr></tbody></table></div></section>`;
}
function renderCharges() {
  const head = years().map((year) => `<th>${year}</th>`).join("");
  const body = model.state.charges_nature.map((row) => {
    const cells = years().map((_year, index) => `<td><input data-grid="charge" data-id="${esc(row.id)}" data-index="${index}" data-type="money" data-empty="keep" value="${esc(inputValue(row.montants[index], "money"))}" placeholder="${esc(money((model.statements.details.charges[row.id] || [])[index] || 0))}"></td>`).join("");
    return `<tr><th><input data-charge-name="${esc(row.id)}" value="${esc(row.nom)}"></th>${cells}</tr>`;
  }).join("");
  return `<section class="card"><div class="card-head"><div><h2>Charges par nature</h2><p>Saisissez l'année de départ : les suivantes reprennent le montant et l'inflation tant que la cellule est vide. Le montant grisé en indice est celui retenu.</p></div><button type="button" class="secondary" data-action="add-charge">Ajouter une nature</button></div><div class="scroll"><table class="sheet"><thead><tr><th>Nature</th>${head}</tr></thead><tbody>${body}</tbody></table></div></section>`;
}
function renderResultat() {
  const labels = labelMap(PNL);
  return statement(PNL, { title: "Compte de résultat", text: "Le prévisionnel suit le modèle : activités, marge cible, paie, charges, amortissements et taux d'IS. Le réel prend les pièces et les ajustements, puis revient au prévisionnel pour ce qui n'est pas encore documenté." })
    + adjustmentForm("pnl", ADJUSTABLE, labels);
}
function renderSig() { return statement(SIG, { title: "Soldes intermédiaires de gestion", text: "Lecture française du même résultat : marge, valeur transitant par l'EBE, résultat d'exploitation, résultat courant et résultat net." }); }
function renderBilan() {
  return statement(BILAN, { title: "Bilan", text: "Actif et passif sont additionnés à partir des rubriques. L'écart de rapprochement est une ligne visible : il n'est pas ajouté en silence à la trésorerie." })
    + adjustmentForm("bilan", BILAN_EDIT, labelMap(BILAN));
}
function renderFlux() { return statement(FLUX, { title: "Flux de trésorerie", text: "Méthode indirecte : résultat, variation du BFR, impôt payé, investissements, dividendes et variation de dette. La trésorerie retenue suit le journal dès qu'il contient un mouvement." }); }
function renderBfr() { return statement(BFR, { title: "Besoin en fonds de roulement", text: "Sans facture, les postes clients, stocks et fournisseurs viennent des délais d'hypothèses. Avec des factures, le réel suit les restes à payer et à encaisser." }); }
function renderKpis() {
  const pack = model.state.affichage.mode === "reel" ? model.statements.kpis.reel : model.statements.kpis.prevision;
  const head = years().map((year) => `<th>${year}</th>`).join("");
  const body = pack.map((item) => {
    const cells = item.valeurs.map((value) => `<td>${value == null ? "—" : item.pourcent ? pct(value) : money(value)}</td>`).join("");
    const target = item.cible == null ? "—" : item.pourcent ? pct(item.cible) : money(item.cible);
    return `<tr><th>${esc(item.label)}</th>${cells}<td>${target}</td></tr>`;
  }).join("");
  const targets = [
    field("Cible marge brute %", "kpi_cibles.marge_brute_pct", "percent", model.state.kpi_cibles.marge_brute_pct),
    field("Cible EBITDA %", "kpi_cibles.ebitda_pct", "percent", model.state.kpi_cibles.ebitda_pct),
    field("Cible marge nette %", "kpi_cibles.marge_nette_pct", "percent", model.state.kpi_cibles.marge_nette_pct),
    field("Cible DSO", "kpi_cibles.dso", "int", model.state.kpi_cibles.dso),
    field("Cible DPO", "kpi_cibles.dpo", "int", model.state.kpi_cibles.dpo),
    field("Cible trésorerie", "kpi_cibles.tresorerie", "money", model.state.kpi_cibles.tresorerie),
  ].join("");
  return `<section class="card"><h2>Indicateurs</h2><p>Les valeurs suivent le mode ${esc(MODE_LABEL[model.state.affichage.mode] || "")}. Le carnet de commandes est lu dans Projets et contrats.</p><div class="scroll"><table class="sheet"><thead><tr><th>Indicateur</th>${head}<th>Cible</th></tr></thead><tbody>${body}</tbody></table></div><div class="form-grid">${targets}</div></section>`;
}
function renderBudget() {
  const index = yearIndex();
  const sheetYear = model.statements.budget[index];
  const body = sheetYear.lignes.map((line) => `<tr><th>${esc(line.label)}</th><td><input data-path="budgets.${index}.${line.poste}.montant" data-type="money" data-empty="keep" value="${esc(inputValue(model.state.budgets[index][line.poste].montant, "money"))}"></td><td>${money(line.reel)}</td><td class="${(line.ecart || 0) < 0 ? "neg" : ""}">${line.ecart == null ? "—" : money(line.ecart)}</td><td>${line.ecart_pct == null ? "—" : pct(line.ecart_pct)}</td><td><input data-path="budgets.${index}.${line.poste}.commentaire" data-type="text" value="${esc(model.state.budgets[index][line.poste].commentaire || "")}"></td></tr>`).join("");
  return `<section class="card"><div class="card-head"><div><h2>Budget vs réel ${sheetYear.annee}</h2><p>Le réel est celui des pièces et des saisies. Le bouton reprend la prévision comme budget de cet exercice.</p></div><button type="button" class="secondary" data-action="copy-budget">Reprendre la prévision</button></div><div class="scroll"><table class="sheet"><thead><tr><th>Poste</th><th>Budget</th><th>Réel</th><th>Écart</th><th>Écart %</th><th>Commentaire</th></tr></thead><tbody>${body}</tbody></table></div></section>`;
}
function renderPrevisions() {
  const lines = [["ca", "Chiffre d'affaires"], ["marge_brute", "Marge brute"], ["ebitda", "EBITDA"], ["resultat_net", "Résultat net"], ["tresorerie", "Trésorerie"], ["bfr", "BFR"], ["dette_nette", "Dette nette"]];
  const growth = model.state.hypotheses.croissance.map((rate, index) => field(`Croissance année ${index + 2} %`, `hypotheses.croissance.${index}`, "percent", rate)).join("");
  return statement(lines, { title: "Prévisions 5 ans", text: "Trajectoire issue du CA par activité, des taux de croissance et des hypothèses. Les années non ventilées par activité portent la mention de croissance dans le CA." }) + `<section class="card"><h2>Taux de croissance</h2><div class="form-grid">${growth}</div></section>`;
}
function cellInput(row, column) {
  const [key, , type, choices] = column;
  const value = row[key];
  if (type === "select") return `<select data-field="${esc(key)}" data-type="select">${options(choices, value || choices[0][0] || choices[0])}</select>`;
  if (type === "activity") return `<select data-field="activite" data-type="select">${options(model.state.activites.map((item) => [item.id, item.nom]), row.activite || "autres")}</select>`;
  const empty = type === "money" || type === "int" || type === "percent" ? ' data-empty="keep"' : "";
  return `<input data-field="${esc(key)}" data-type="${type}"${empty} type="${type === "date" ? "date" : "text"}" value="${esc(inputValue(value, type))}">`;
}
function renderRegister(name) {
  const config = REGISTERS[name];
  const stateKey = config.state || name;
  const rows = model.state[stateKey] || [];
  const head = config.columns.map((column) => `<th>${esc(column[1])}</th>`).join("");
  const computedHead = (config.computed || []).map((column) => `<th>${esc(column.label)}</th>`).join("");
  const body = rows.map((row) => {
    const detail = ((config.detail && model.statements.details[config.detail]) || []).find((item) => item.id === row.id) || {};
    const cells = config.columns.map((column) => `<td>${cellInput(row, column)}</td>`).join("");
    const extras = (config.computed || []).map((column) => `<td class="calc">${esc(column.render(row, detail))}</td>`).join("");
    const file = row.fichier ? `<div class="src">${esc(row.fichier)}</div>` : "";
    return `<tr data-collection="${esc(stateKey)}" data-row-id="${esc(row.id)}" data-document-id="${esc(row.document_id || "")}" data-fichier="${esc(row.fichier || "")}" data-cheque="${esc(row.numero_cheque || "")}">${cells}${extras}<td>${file}<button type="button" class="ghost" data-action="del-row" data-collection="${esc(stateKey)}" data-id="${esc(row.id)}">Retirer</button></td></tr>`;
  }).join("");
  const empty = rows.length ? "" : `<tr><td colspan="${config.columns.length + (config.computed || []).length + 1}">Aucune ligne pour le moment.</td></tr>`;
  const tax = stateKey === "clients" || stateKey === "fournisseurs" ? `<button type="button" class="ghost" data-action="fill-tax" data-collection="${esc(stateKey)}">Calculer la TVA manquante</button>` : "";
  return `<section class="card"><div class="card-head"><div><h2>${esc(config.title)}</h2><p>${esc(config.hint)}</p></div><div class="actions">${tax}<button type="button" class="secondary" data-action="add-row" data-collection="${esc(stateKey)}">Ajouter une ligne</button></div></div><div class="scroll"><table class="sheet editable"><thead><tr>${head}${computedHead}<th></th></tr></thead><tbody>${body}${empty}</tbody></table></div></section>`;
}
function declShown(field, value) {
  if (value == null || value === "") return "";
  if (field.type === "percent") return String(Math.round(Number(value) * 1000) / 10);
  if (field.type === "int") return String(Math.round(Number(value)));
  return String(value);
}
function declarationPeriod(form) {
  if (form.periodicite !== "mois") {
    const year = years()[yearIndex()];
    return { key: String(year), annee: year, mois: 0, exercise: (form.exercices || {})[String(year)] || { statut: "brouillon", valeurs: {}, manquants: [] } };
  }
  const months = form.mois || {};
  const preferred = declPeriod[form.id] && months[declPeriod[form.id]]
    ? declPeriod[form.id]
    : (months[form.periode_a_deposer] ? form.periode_a_deposer : Object.keys(months).sort().at(-1));
  const [annee, mois] = String(preferred || "0-0").split("-");
  return { key: preferred || "", annee: Number(annee), mois: Number(mois), exercise: months[preferred] || { statut: "brouillon", valeurs: {}, manquants: [] } };
}
function renderDeclarations() {
  const forms = model.declarations || [];
  const intro = `<section class="card"><div class="card-head"><div><h2>Déclarations</h2><p>Les formulaires DGID sont remplis avec les fichiers déjà importés. Un import par Général, Recettes ou Dépenses met à jour le mois ou l'exercice seulement si le fichier apporte un montant nouveau. Une déclaration déjà validée ou déposée en référence n'est pas réécrite.</p></div><div class="actions"><button type="button" class="secondary" data-action="decl-import">Ajouter un formulaire</button><button type="button" class="primary" data-action="decl-final">Importer un formulaire finalisé</button></div></div></section>`;
  if (!forms.length) return intro + `<section class="card"><p>Aucun formulaire pour le moment.</p></section>`;
  const cards = forms.map((form) => {
    const period = declarationPeriod(form);
    const year = period.annee;
    const exercise = period.exercise;
    const missing = new Set(exercise.manquants || []);
    const fields = form.champs.map((field) => {
      const current = (exercise.valeurs || {})[field.id] || {};
      const hint = missing.has(field.label)
        ? "À compléter pour valider."
        : field.formule
          ? "Calculé par le formulaire."
          : String(field.source || "").startsWith("const:")
            ? "Valeur proposée, à confirmer."
            : current.origine === "pieces"
              ? "Rempli depuis les pièces et les états."
              : field.facultatif ? "Facultatif." : "";
      return `<label class="field${missing.has(field.label) ? " missing" : ""}"><span>${esc(field.label)}</span><input data-decl-field="${esc(field.id)}" data-type="${esc(field.type)}" data-empty="keep" type="${field.type === "date" ? "date" : "text"}" value="${esc(declShown(field, current.valeur))}">${hint ? `<small>${esc(hint)}</small>` : ""}</label>`;
    }).join("");
    const validated = exercise.statut === "valide";
    const referenced = exercise.statut === "reference";
    const reported = Boolean(exercise.report_de);
    const statusText = validated ? "Validé" : referenced ? "Référence" : reported ? "Reporté" : "Brouillon";
    const downloads = validated
      ? `<a class="ghost" href="/api/declarations/${esc(form.id)}/export?annee=${year}&mois=${period.mois}&format=xlsx">Exporter Excel</a><a class="ghost" href="/api/declarations/${esc(form.id)}/export?annee=${year}&mois=${period.mois}&format=pdf">Exporter PDF</a>`
      : "";
    const official = form.fichier ? `<a class="ghost" href="/api/declarations/${esc(form.id)}/modele">Modèle DGID</a>` : "";
    const sources = referenced
      ? (exercise.fichiers || []).map((name) => `<a class="ghost" href="/api/declarations/references/${encodeURIComponent(name)}">${esc(name)}</a>`).join("")
      : (exercise.pieces || []).filter((item) => item.id).map((item) => `<a class="ghost" href="/api/documents/${esc(item.id)}/file">${esc(item.nom)}</a>`).join("");
    const months = form.periodicite === "mois"
      ? `<div class="actions">${Object.keys(form.mois || {}).sort().map((key) => `<button type="button" class="pill ${key === period.key ? "on" : ""}" data-action="decl-month" data-id="${esc(form.id)}" data-period="${esc(key)}">${esc(key)}</button>`).join("")}</div>`
      : "";
    const notice = form.report?.message || exercise.mention
      ? `<div class="banner">${esc(form.report?.message || "")}${exercise.mention ? `<div>${esc(exercise.mention)}</div>` : ""}</div>`
      : "";
    return `<section class="card" data-declaration="${esc(form.id)}" data-annee="${year}" data-mois="${period.mois}"><div class="card-head"><div><h2>${esc(form.titre)}</h2><p>${esc(form.organisme || "Formulaire")} · ${esc(form.fichier || "")}</p></div><span class="status ${validated || referenced ? "importe" : "a_qualifier"}">${statusText}</span></div>${months}${notice}<div class="form-grid">${fields}</div><div class="actions decl-actions">${official}${sources}${downloads}<button type="button" class="ghost" data-action="decl-save" data-id="${esc(form.id)}">Enregistrer</button><button type="button" class="primary" data-action="decl-validate" data-id="${esc(form.id)}">Valider</button></div></section>`;
  }).join("");
  const finalized = model.declarations_finalisees || [];
  const imported = finalized.length
    ? finalized.map((item) => `<article class="piece"><div><strong>${esc(item.filename)}</strong> <span class="status importe">Finalisé</span><div class="note">Importé depuis un autre système, déposé dans le dossier formulaire declarations renseigné.</div></div><div class="actions"><a class="ghost" href="/api/declarations/finalises/${esc(item.id)}/fichier">Exporter</a></div></article>`).join("")
    : "<p>Aucun formulaire finalisé importé pour le moment.</p>";
  const archive = `<section class="card" data-finalized><div class="card-head"><div><h2>Formulaires déjà finalisés</h2><p>Un formulaire produit et validé dans un autre système se dépose ici. Un fichier identique ou déjà présent est signalé avec son nom et n'est pas recopié.</p></div><div class="actions"><button type="button" class="primary" data-action="decl-final">Importer un formulaire finalisé</button></div></div>${imported}</section>`;
  return intro + cards + archive;
}
function renderPieces() {
  const documents = model.documents || [];
  const alerts = model.alerts || [];
  const statusLabel = { importe: "Comptabilisée", doublon: "Doublon écarté", a_qualifier: "À qualifier", non_lu: "Illisible", devise: "Devise étrangère", rejete: "Rejetée" };
  const cards = documents.length ? documents.map((document) => {
    const extracted = document.extracted || {};
    const qualify = document.status === "a_qualifier" || document.status === "devise" ? `<div class="actions">${["client", "Facture client", "fournisseur", "Facture fournisseur", "immobilisation", "Immobilisation", "encaissement", "Encaissement", "decaissement", "Décaissement"].reduce((html, item, index, all) => index % 2 ? html : html + `<button type="button" class="ghost" data-action="qualify" data-id="${esc(document.id)}" data-sens="${esc(item)}">${esc(all[index + 1])}</button>`, "")}</div>` : "";
    const force = document.status === "doublon" ? `<button type="button" class="secondary" data-action="force" data-id="${esc(document.id)}">Comptabiliser malgré l'alerte</button>` : "";
    const origin = extracted.devise_origine ? ` · ${extracted.montant_origine} ${esc(extracted.devise_origine)}` : "";
    const flux = extracted.flux === "recette" ? "Recette" : extracted.flux === "depense" ? "Dépense" : "";
    const amount = extracted.ttc == null
      ? ""
      : extracted.devise_origine || !extracted.devise || extracted.devise === "XOF"
        ? ` · ${money(extracted.ttc)} XOF`
        : ` · ${extracted.ttc} ${esc(extracted.devise)}`;
    return `<article class="piece"><div><strong>${esc(document.filename)}</strong> <span class="status ${esc(document.status)}">${esc(statusLabel[document.status] || document.status)}</span><div class="note">${flux ? esc(flux) + " · " : ""}${esc(extracted.partie || "")} ${extracted.numero ? "· " + esc(extracted.numero) : ""}${amount}${origin}</div>${document.excerpt ? `<pre>${esc(document.excerpt)}</pre>` : ""}${qualify}</div><div class="actions"><a class="ghost" href="/api/documents/${esc(document.id)}/file">Télécharger</a>${force}<button type="button" class="danger" data-action="delete-doc" data-id="${esc(document.id)}">Supprimer</button></div></article>`;
  }).join("") : "<p>Aucune pièce importée.</p>";
  const alertCards = alerts.length ? alerts.map((alert) => `<article class="banner ${alert.acknowledged ? "" : "alert"}"><div>${esc(alert.message)}</div><div class="files">${(alert.files || []).map((name) => `<span>${esc(name)}</span>`).join("")}</div>${alert.acknowledged ? "" : `<button type="button" class="ghost" data-action="ack" data-id="${esc(alert.id)}">Marquer comme lue</button>`}</article>`).join("") : "<p>Aucune alerte de doublon.</p>";
  return `<section class="card"><div class="card-head"><div><h2>Pièces</h2><p>Le contenu de chaque fichier est lu. Recettes comptabilise chaque fichier comme une recette. Dépenses comptabilise chaque fichier comme une dépense. Général suit le contenu. Un fichier identique, une même facture ou une opération déjà saisie déclenche une alerte et n'entre pas dans les états.</p></div></div>${importLanes(true)}${cards}</section><section class="card"><h2>Alertes de doublon</h2>${alertCards}</section>`;
}

const PAGES = {
  tableau: renderDashboard, societe: renderSociete, ca: renderCa, resultat: renderResultat, sig: renderSig,
  bilan: renderBilan, flux: renderFlux, bfr: renderBfr, tresorerie: () => renderRegister("tresorerie"),
  immos: () => renderRegister("immos"), dettes: () => renderRegister("dettes"), clients: () => renderRegister("clients"),
  fournisseurs: () => renderRegister("fournisseurs"), charges: renderCharges, personnel: () => renderRegister("personnel"),
  fiscalite: () => renderRegister("fiscalite"), kpis: renderKpis, budget: renderBudget, previsions: renderPrevisions,
  declarations: renderDeclarations,
  projets: () => renderRegister("projets"), journal: () => renderRegister("journal"), pieces: renderPieces,
};

function shell() {
  const society = model.state.societe;
  const hypothesis = model.state.hypotheses;
  const links = NAV.map(([id, label]) => `<button type="button" data-action="nav" data-route="${id}" class="${route === id ? "on" : ""}">${esc(label)}</button>`).join("");
  const modes = Object.entries(MODE_LABEL).map(([id, label]) => `<button type="button" class="pill ${model.state.affichage.mode === id ? "on" : ""}" data-action="mode" data-mode="${id}">${label}</button>`).join("");
  const yearPills = years().map((year, index) => `<button type="button" class="pill ${yearIndex() === index ? "on" : ""}" data-action="year" data-year="${index}">${year}</button>`).join("");
  const monthLabels = ["Année", "Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Aoû", "Sep", "Oct", "Nov", "Déc"];
  const activeMonth = selectedMonth();
  const monthPills = monthLabels.map((label, index) => `<button type="button" class="pill ${activeMonth === index ? "on" : ""}" data-action="month" data-month="${index}">${label}</button>`).join("");
  const portee = model.state.affichage.portee === "cinq" ? "annee" : "cinq";
  return `<div class="shell"><aside class="sidebar"><div class="brand"><span class="mark"><i></i></span><div><strong>2TIC</strong><span>États financiers</span></div></div><nav class="nav">${links}</nav><div class="foot">Brouillon de gestion · ${esc(hypothesis.devise)} · non certifié</div></aside><div class="workspace"><header class="topbar"><div><h1>${esc(society.raison_sociale || "Société")}</h1><p>${esc(society.secteur || "")} · exercices ${years()[0]}–${years()[4]}</p></div><div class="top-actions no-print"><button type="button" class="primary ${dirty ? "dirty" : ""}" data-action="save">${dirty ? "Enregistrer" : "Enregistré"}</button>${importLanes(true)}<a class="ghost" href="/api/export/xlsx">Excel</a><a class="ghost" href="/api/export/pdf">PDF</a></div></header><div class="view"><div class="actions no-print">${modes}${yearPills}${monthPills}<button type="button" class="pill" data-action="portee" data-portee="${portee}">${model.state.affichage.portee === "cinq" ? "Vue 5 ans" : "Vue annuelle"}</button><button type="button" class="ghost" data-action="demo">Exemple</button><button type="button" class="ghost" data-action="reset">Réinitialiser</button></div>${dirty ? `<div class="banner dirty">Modifications non enregistrées.</div>` : ""}<div id="view">${(PAGES[route] || renderDashboard)()}</div></div></div></div>`;
}
function render() {
  document.getElementById("app").innerHTML = shell();
}
function renderLogin() {
  document.getElementById("app").innerHTML = `<main class="view"><section class="card" style="max-width:460px;margin:10vh auto;"><h2>Compta 2TIC</h2><p>Entrez le mot de passe de l'application pour ouvrir les états financiers.</p><form id="login"><label class="field"><span>Mot de passe</span><input name="password" type="password" autofocus></label><div class="actions" style="margin-top:12px"><button class="primary" type="submit">Entrer</button></div></form></section></main>`;
  document.getElementById("login").addEventListener("submit", async (event) => {
    event.preventDefault();
    const password = new FormData(event.target).get("password");
    const response = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password }) });
    if (!response.ok) { toast("Mot de passe incorrect."); return; }
    await boot();
  });
}
function showNotice(items, title) {
  const modal = document.getElementById("modal");
  modal.classList.remove("hidden");
  modal.innerHTML = `<div class="modal-card"><h2 id="modal-title">${esc(title)}</h2>${items.map((item) => `<article class="banner alert" role="alert"><div>${esc(item.message)}</div><div class="files">${(item.files || []).map((name) => `<span>${esc(name)}</span>`).join("")}</div></article>`).join("")}<div class="actions"><button type="button" class="primary" data-action="close-modal">Fermer</button></div></div>`;
  modal.querySelector("button").focus();
}
function closeModal() { document.getElementById("modal").classList.add("hidden"); document.getElementById("modal").innerHTML = ""; }
function blankRow(collection) {
  const row = { id: uid() };
  const definition = Object.entries(REGISTERS).find(([key, value]) => (value.state || key) === collection)[1];
  definition.columns.forEach((column) => {
    row[column[0]] = column[2] === "select" ? (Array.isArray(column[3][0]) ? column[3][0][0] : column[3][0]) : null;
  });
  if (collection === "clients" || collection === "fournisseurs") row.statut = "emise";
  if (collection === "fournisseurs") row.nature = "externe";
  if (collection === "clients") row.activite = model.state.activites[0]?.id || "autres";
  return row;
}
async function saveOpenDeclarations() {
  if (!declDirty) return;
  const cards = [...document.querySelectorAll("[data-declaration]")];
  for (const card of cards) {
    const valeurs = {};
    card.querySelectorAll("[data-decl-field]").forEach((element) => { valeurs[element.dataset.declField] = cast(element); });
    model = await api(`/api/declarations/${card.dataset.declaration}/enregistrer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ annee: Number(card.dataset.annee), mois: Number(card.dataset.mois || 0), valeurs }),
    });
  }
  declDirty = false;
}
async function postDeclaration(templateId, action) {
  const card = document.querySelector(`[data-declaration="${CSS.escape(templateId)}"]`);
  const valeurs = {};
  card.querySelectorAll("[data-decl-field]").forEach((element) => { valeurs[element.dataset.declField] = cast(element); });
  try {
    model = await api(`/api/declarations/${templateId}/${action}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ annee: Number(card.dataset.annee), mois: Number(card.dataset.mois || 0), valeurs }),
    });
  } catch (error) {
    if (error.manquants) {
      showNotice([{ message: error.message, files: error.manquants }], "Formulaire incomplet");
      return;
    }
    throw error;
  }
  declDirty = false;
  render();
  toast(action === "valider"
    ? "Déclaration validée et déposée dans le dossier formulaire declarations renseigné."
    : "Déclaration enregistrée. La validation attend que chaque champ soit renseigné.");
}
let importVoie = "general";

function importLanes(compact) {
  const lanes = [
    ["general", "Général (tout)", "Fichiers, dossier, zip ou rar. Le contenu décide entre recette et dépense."],
    ["recette", "Recettes", "Chaque fichier déposé ici est une recette. Dossier, zip ou rar."],
    ["depense", "Dépenses", "Chaque fichier déposé ici est une dépense. Dossier, zip ou rar."],
  ];
  return `<div class="lanes">${lanes.map(([voie, label, hint]) => `<div class="${compact ? "lane lane-compact" : "drop lane"}" data-voie="${voie}"><button type="button" class="${compact ? "secondary" : ""}" data-action="import" data-voie="${voie}"><strong>${label}</strong>${compact ? "" : `<span>${hint}</span>`}</button><button type="button" class="ghost" data-action="import-folder" data-voie="${voie}">Dossier</button></div>`).join("")}</div>`;
}

function readBatch(reader) {
  return new Promise((resolve, reject) => {
    const all = [];
    const next = () => reader.readEntries((batch) => {
      if (!batch.length) resolve(all);
      else { all.push(...batch); next(); }
    }, reject);
    next();
  });
}

async function filesFromEntry(entry) {
  if (!entry) return [];
  if (entry.isFile) {
    const file = await new Promise((resolve, reject) => entry.file(resolve, reject));
    const name = String(entry.fullPath || file.name).replace(/^\/+/, "");
    return [{ file, name }];
  }
  if (entry.isDirectory) {
    const children = await readBatch(entry.createReader());
    const found = [];
    for (const child of children) found.push(...await filesFromEntry(child));
    return found;
  }
  return [];
}

async function collectDropped(dataTransfer) {
  const items = [...(dataTransfer?.items || [])];
  const entries = items.map((item) => item.webkitGetAsEntry && item.webkitGetAsEntry()).filter(Boolean);
  if (entries.length) {
    const found = [];
    for (const entry of entries) found.push(...await filesFromEntry(entry));
    if (found.length) return found;
  }
  return [...(dataTransfer?.files || [])];
}

function namedUploads(fileList) {
  return [...fileList].map((item) => {
    if (item && item.file) return item;
    return { file: item, name: item.webkitRelativePath || item.name };
  }).filter((item) => item.file);
}

async function upload(fileList, voie) {
  const named = namedUploads(fileList);
  if (!named.length) return;
  if (declDirty) await saveOpenDeclarations();
  if (dirty) await persist();
  const body = new FormData();
  body.append("voie", voie || "general");
  named.forEach((item) => body.append("files", item.file, item.name));
  toast(`Lecture de ${named.length} fichier${named.length > 1 ? "s" : ""}…`);
  const payload = await api("/api/import", { method: "POST", body });
  model = payload;
  dirty = false;
  const maj = payload.declarations_maj || [];
  if (maj.length) {
    route = "declarations";
    maj.forEach((item) => {
      if (item.periode && String(item.periode).includes("-")) declPeriod[item.formulaire] = item.periode;
    });
  } else {
    route = "pieces";
  }
  render();
  const notices = [...(payload.new_alerts || []), ...(payload.warnings || [])];
  if (notices.length) showNotice(notices, payload.new_alerts?.length ? "Doublon détecté" : "Lecture des pièces");
  if (maj.length) toast(`Déclarations mises à jour : ${maj.map((item) => item.libelle).join(", ")}.`);
  else toast("Les déclarations restent inchangées : ces fichiers n'apportent pas de nouvelle information.");
}
async function onClick(event) {
  const button = event.target.closest("[data-action]");
  if (!button || busy) return;
  const action = button.dataset.action;
  if (action === "close-modal") { closeModal(); return; }
  if (action === "decl-month") {
    declPeriod[button.dataset.id] = button.dataset.period;
    render();
    return;
  }
  if (action === "import") { importVoie = button.dataset.voie || "general"; document.getElementById("picker").click(); return; }
  if (action === "import-folder") { importVoie = button.dataset.voie || "general"; document.getElementById("folder-picker").click(); return; }
  if (action === "nav") {
    if (button.dataset.route === route) return;
    busy = true;
    try { await saveOpenDeclarations(); if (dirty) await persist(); route = button.dataset.route; history.replaceState(null, "", `#${route}`); render(); }
    catch (error) { if (!error.auth) toast(error.message); }
    finally { busy = false; }
    return;
  }
  busy = true;
  try {
    if (action === "save") { await saveOpenDeclarations(); await persist(); }
    else if (action === "decl-import") { document.getElementById("declaration-picker").click(); }
    else if (action === "decl-final") { document.getElementById("finalized-picker").click(); }
    else if (action === "decl-save" || action === "decl-validate") {
      await postDeclaration(button.dataset.id, action === "decl-save" ? "enregistrer" : "valider");
    } else if (action === "mode" || action === "year" || action === "month" || action === "portee") {
      await saveOpenDeclarations();
      readDom();
      if (action === "mode") model.state.affichage.mode = button.dataset.mode;
      if (action === "year") model.state.affichage.annee = Number(button.dataset.year);
      if (action === "month") model.state.affichage.mois = Number(button.dataset.month);
      if (action === "portee") model.state.affichage.portee = button.dataset.portee;
      dirty = true;
      await persist();
    } else if (action === "add-row") {
      readDom();
      model.state[button.dataset.collection].push(blankRow(button.dataset.collection));
      dirty = true;
      render();
    } else if (action === "del-row") {
      readDom();
      model.state[button.dataset.collection] = model.state[button.dataset.collection].filter((row) => row.id !== button.dataset.id);
      dirty = true;
      render();
    } else if (action === "add-activity") {
      readDom();
      const id = `act-${uid()}`;
      model.state.activites.push({ id, nom: "Nouvelle activité" });
      model.state.ca[id] = [null, null, null, null, null];
      dirty = true;
      render();
    } else if (action === "del-activity") {
      readDom();
      if (model.state.activites.length === 1) { toast("Conservez au moins une activité."); return; }
      model.state.activites = model.state.activites.filter((item) => item.id !== button.dataset.id);
      delete model.state.ca[button.dataset.id];
      dirty = true;
      render();
    } else if (action === "add-charge") {
      readDom();
      model.state.charges_nature.push({ id: `chg-${uid()}`, nom: "Nouvelle charge", montants: [null, null, null, null, null] });
      dirty = true;
      render();
    } else if (action === "fill-tax") {
      readDom();
      const rate = Number(model.state.hypotheses.tva) || 0;
      model.state[button.dataset.collection].forEach((row) => {
        const ht = Number(row.montant_ht) || 0;
        if (ht && !Number(row.tva) && !Number(row.ttc)) {
          row.tva = Math.round(ht * rate);
          row.ttc = ht + row.tva;
        }
      });
      dirty = true;
      render();
    } else if (action === "copy-budget") {
      readDom();
      const index = yearIndex();
      const source = model.statements.prevision.annees[index];
      Object.keys(model.state.budgets[index]).forEach((poste) => {
        if (source[poste] != null) model.state.budgets[index][poste].montant = source[poste];
      });
      dirty = true;
      render();
    } else if (action === "demo") {
      if (!window.confirm("Remplacer les données actuelles par l'exemple ?")) return;
      model = await api("/api/demo", { method: "POST" });
      dirty = false;
      route = "tableau";
      render();
    } else if (action === "reset") {
      if (!window.confirm("Effacer toutes les rubriques, pièces et alertes ?")) return;
      model = await api("/api/reset", { method: "POST" });
      dirty = false;
      route = "tableau";
      render();
    } else if (action === "ack") {
      model = await api(`/api/alerts/${button.dataset.id}/ack`, { method: "POST" });
      render();
    } else if (action === "qualify") {
      model = await api(`/api/documents/${button.dataset.id}/qualify`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sens: button.dataset.sens }) });
      dirty = false;
      render();
      if (model.warnings?.length) showNotice(model.warnings, "Pièce comptabilisée");
    } else if (action === "force") {
      model = await api(`/api/documents/${button.dataset.id}/force`, { method: "POST" });
      dirty = false;
      render();
    } else if (action === "delete-doc") {
      if (!window.confirm("Supprimer cette pièce et les écritures qui en viennent ?")) return;
      model = await api(`/api/documents/${button.dataset.id}`, { method: "DELETE" });
      dirty = false;
      render();
    }
  } catch (error) {
    if (!error.auth) toast(error.message);
  } finally {
    busy = false;
  }
}
function wire() {
  document.body.addEventListener("click", onClick);
  document.body.addEventListener("input", (event) => {
    if (event.target.matches("[data-decl-field]")) { declDirty = true; return; }
    if (event.target.matches("input, select, textarea")) markDirty();
  });
  document.getElementById("finalized-picker").addEventListener("change", async (event) => {
    const files = [...event.target.files];
    event.target.value = "";
    if (!files.length) return;
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    busy = true;
    try {
      const payload = await api("/api/declarations/finalises", { method: "POST", body });
      model = payload;
      route = "declarations";
      render();
      if (payload.new_alerts?.length) showNotice(payload.new_alerts, "Doublon détecté");
      else toast(`${files.length} formulaire${files.length > 1 ? "s" : ""} finalisé${files.length > 1 ? "s" : ""} déposé${files.length > 1 ? "s" : ""} dans le dossier des formulaires renseignés.`);
    } catch (error) {
      if (!error.auth) toast(error.message);
    } finally {
      busy = false;
    }
  });
  document.getElementById("declaration-picker").addEventListener("change", async (event) => {
    const files = [...event.target.files];
    event.target.value = "";
    if (!files.length) return;
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    busy = true;
    try {
      model = await api("/api/declarations/modeles", { method: "POST", body });
      declDirty = false;
      route = "declarations";
      render();
      toast(`${files.length} formulaire${files.length > 1 ? "s" : ""} ajouté${files.length > 1 ? "s" : ""} au dossier déclaration.`);
    } catch (error) {
      if (!error.auth) toast(error.message);
    } finally {
      busy = false;
    }
  });
  async function onPicked(event) {
    const files = [...event.target.files];
    event.target.value = "";
    if (!files.length) return;
    busy = true;
    try { await upload(files, importVoie); } catch (error) { if (!error.auth) toast(error.message); } finally { busy = false; }
  }
  document.getElementById("picker").addEventListener("change", onPicked);
  document.getElementById("folder-picker").addEventListener("change", onPicked);
  const mask = document.getElementById("dropmask");
  window.addEventListener("dragover", (event) => { event.preventDefault(); mask.classList.remove("hidden"); });
  window.addEventListener("drop", async (event) => {
    event.preventDefault();
    mask.classList.add("hidden");
    const voie = event.target.closest?.("[data-voie]")?.dataset.voie || "general";
    let entries = [];
    try { entries = await collectDropped(event.dataTransfer); }
    catch (error) { toast(error.message || "Le dossier n'a pas pu être lu."); return; }
    if (!entries.length) return;
    busy = true;
    try { await upload(entries, voie); } catch (error) { if (!error.auth) toast(error.message); } finally { busy = false; }
  });
  mask.addEventListener("dragleave", () => mask.classList.add("hidden"));
  window.addEventListener("keydown", (event) => { if (event.key === "Escape") closeModal(); });
  window.addEventListener("beforeunload", (event) => { if (dirty || declDirty) { event.preventDefault(); event.returnValue = ""; } });
  window.addEventListener("hashchange", () => {
    const next = location.hash.replace("#", "");
    if (NAV.some(([id]) => id === next) && next !== route) onClick({ target: { closest: () => ({ dataset: { action: "nav", route: next } }) } });
  });
}
async function boot() {
  const health = await fetch("/api/health").then((response) => response.json());
  const response = await fetch("/api/bootstrap");
  if (health.auth && response.status === 401) { renderLogin(); return; }
  model = await response.json();
  const hashed = location.hash.replace("#", "");
  if (NAV.some(([id]) => id === hashed)) route = hashed;
  render();
}
wire();
boot().catch((error) => { document.getElementById("app").textContent = error.message; });
