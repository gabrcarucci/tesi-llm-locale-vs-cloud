// Pagina del banco di prova: chiama le API di server.py e disegna le viste.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

const CATEGORIE = ["conoscenza", "ragionamento", "classificazione", "estrazione", "riassunto", "codice"];
const PIPELINE = ["classificazione", "estrazione"];
const PRESET_LOCALI = [
  ["vLLM", "http://localhost:8000/v1"], ["Ollama", "http://localhost:11434/v1"],
  ["LM Studio", "http://localhost:1234/v1"], ["llama.cpp", "http://localhost:8080/v1"],
];

const st = {
  info: null, stato: null, fornitori: [], modelli: [], fonti: [], righe: [],
  sel: { serie: "1", ids: new Set() },
  elenchi: {},          // modelli disponibili per fornitore, caricati a richiesta
  ultimoFile: null, inSeguito: false,
};

// ---------------------------------------------------------------- utilità

async function api(percorso, opzioni = {}) {
  const o = { ...opzioni, headers: { ...(opzioni.headers || {}) } };
  if (o.method && o.method !== "GET") o.headers["X-Banco"] = "1";
  if (o.json !== undefined) {
    o.body = JSON.stringify(o.json);
    o.headers["Content-Type"] = "application/json";
    delete o.json;
  }
  const r = await fetch(percorso, o);
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const d = (await r.json()).detail;
      msg = typeof d === "string" ? d : (d?.[0]?.msg || msg);
    } catch (e) { /* risposta non JSON */ }
    throw new Error(msg);
  }
  return r.json();
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function num(x, dec = 2) {
  if (x === null || x === undefined) return "–";
  return x.toLocaleString("it-IT", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function durata(s) {
  if (s === null || s === undefined) return "–";
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
}

function avviso(msg, tipo = "") {
  const t = document.createElement("div");
  t.className = "toast " + tipo;
  t.textContent = msg;
  $("#avvisi").append(t);
  setTimeout(() => t.remove(), tipo === "ko" ? 7000 : 3500);
}

function esito(r) {
  if (!("corretta" in r)) return '<span class="pill">valutata a parte</span>';
  return r.corretta ? '<span class="pill ok">corretta</span>' : '<span class="pill ko">errata</span>';
}

function segmenti(id, cb) {
  $$(`#${id} button`).forEach((b) => b.addEventListener("click", () => {
    $$(`#${id} button`).forEach((x) => x.classList.toggle("attivo", x === b));
    cb(b.dataset.v);
  }));
}
const valoreSegmenti = (id) => $(`#${id} button.attivo`).dataset.v;
function impostaSegmenti(id, v) {
  $$(`#${id} button`).forEach((x) => x.classList.toggle("attivo", x.dataset.v === v));
}

// ---------------------------------------------------------------- navigazione

function mostra(vista) {
  if (!document.getElementById(vista)?.classList.contains("vista")) vista = "home";
  if (location.hash.slice(1) !== vista) history.replaceState(null, "", "#" + vista);
  $$(".vista").forEach((s) => (s.hidden = s.id !== vista));
  $$("#menu a").forEach((a) => a.classList.toggle("attivo", a.dataset.vista === vista));
  window.scrollTo(0, 0);
  if (vista === "confronto" && st.info) caricaConfronto();
  if (vista === "sicurezza") window.onVistaSicurezza?.();
  if (vista === "matrice") window.onVistaMatrice?.();
}
window.addEventListener("hashchange", () => mostra(location.hash.slice(1)));

$$("[data-vai]").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.preset === "demo") presetDemo();
  location.hash = b.dataset.vai;
}));

// ---------------------------------------------------------------- stato generale

async function aggiornaStato() {
  try { st.stato = await api("/api/stato"); } catch (e) { st.stato = null; }
  disegnaLato();
}

function fornitoriPronti() {
  return st.fornitori.filter((f) => !f.locale && f.pronto);
}

function disegnaLato() {
  const s = st.stato?.server;
  const pronti = fornitoriPronti().length;
  $("#lato-stato").innerHTML = `
    <div class="voce"><span class="punto ${s?.raggiungibile ? "ok" : "ko"}"></span>
      LLM locale ${s?.raggiungibile ? "raggiungibile" : "non raggiungibile"}</div>
    <div class="voce"><span class="punto ${pronti ? "ok" : ""}"></span>${pronti} fornitori cloud configurati</div>
    <div class="voce"><span class="punto ${st.modelli.length ? "ok" : ""}"></span>${st.modelli.length} modelli aggiunti</div>`;
  disegnaHomeStato();
}

// ---------------------------------------------------------------- panoramica

function disegnaHomeStato() {
  const s = st.stato?.server;
  const ultima = st.fonti.find((f) => !f.tesi);
  const pronti = fornitoriPronti();
  $("#home-stato").innerHTML = `
    <div class="stato-card"><div class="etichetta"><span class="punto ${s?.raggiungibile ? "ok" : "ko"}"></span>LLM locale</div>
      <div class="valore">${s ? (s.raggiungibile ? "Raggiungibile" : "Non raggiungibile") : "…"}</div>
      <div class="dettaglio-sc">${esc(s?.url || "")}</div></div>
    <div class="stato-card"><div class="etichetta">Fornitori cloud</div>
      <div class="valore">${pronti.length} configurati</div>
      <div class="dettaglio-sc">${pronti.length ? esc(pronti.map((f) => f.nome).join(", ")) : "nessuna chiave salvata"}</div></div>
    <div class="stato-card"><div class="etichetta">I tuoi modelli</div>
      <div class="valore">${st.modelli.length}</div>
      <div class="dettaglio-sc">${st.modelli.length ? esc(st.modelli.map((m) => m.nome).join(", ")) : "nessun modello aggiunto"}</div></div>
    <div class="stato-card"><div class="etichetta">Ultima esecuzione</div>
      <div class="valore">${ultima ? `${ultima.righe} risposte` : "Nessuna"}</div>
      <div class="dettaglio-sc">${ultima ? esc(ultima.nome) : "lanciala da Esegui test"}</div></div>`;
}

async function disegnaHomeSerie() {
  for (const n of ["1", "2"]) {
    try {
      const d = await api(`/api/risultati?fonte=tesi-${n}`);
      $(`#home-serie-${n}`).innerHTML = d.riepilogo.filter((c) => c.valutate).map((c) => {
        const pct = (100 * c.corrette) / c.valutate;
        return `<div class="barra-riga"><span title="${esc(c.modello)}">${esc(c.configurazione)}</span>
          <div class="tr"><div class="${c.configurazione.startsWith("Cloud") ? "cloud" : ""}" style="width:${pct}%"></div></div>
          <span class="pct">${num(pct, 0)}%</span></div>`;
      }).join("");
    } catch (e) {
      $(`#home-serie-${n}`).innerHTML = `<p class="nota">${esc(e.message)}</p>`;
    }
  }
}

// ---------------------------------------------------------------- esegui test

function serieCorrente() { return st.info.serie[st.sel.serie]; }

function disegnaRichiesteEsegui() {
  const ric = serieCorrente().richieste;
  const presenti = CATEGORIE.filter((c) => ric.some((v) => v.categoria === c));
  $("#es-categorie").innerHTML = '<span class="nota">Per categoria:</span>' + presenti.map((c) => {
    const ids = ric.filter((v) => v.categoria === c).map((v) => v.id);
    const tutte = ids.every((i) => st.sel.ids.has(i));
    return `<button class="chip ${tutte ? "attivo" : ""}" data-cat="${c}">${c}<small>${ids.length}</small></button>`;
  }).join("");
  $("#es-ric").innerHTML = ric.map((v) =>
    `<button class="chip ${st.sel.ids.has(v.id) ? "attivo" : ""}" data-id="${esc(v.id)}"
       title="${esc((v.richiesta || v.compito || "").slice(0, 200))}">${esc(v.id)}</button>`).join("");
  const n = st.sel.ids.size;
  $("#es-ric-nota").textContent = n ? `${n} richieste selezionate.` : `Nessuna selezionata: verranno eseguite tutte le ${ric.length} richieste.`;
  $$("#es-categorie [data-cat]").forEach((b) => b.addEventListener("click", () => {
    const ids = ric.filter((v) => v.categoria === b.dataset.cat).map((v) => v.id);
    const tutte = ids.every((i) => st.sel.ids.has(i));
    ids.forEach((i) => (tutte ? st.sel.ids.delete(i) : st.sel.ids.add(i)));
    disegnaRichiesteEsegui();
    aggiornaStima();
  }));
  $$("#es-ric [data-id]").forEach((b) => b.addEventListener("click", () => {
    const i = b.dataset.id;
    st.sel.ids.has(i) ? st.sel.ids.delete(i) : st.sel.ids.add(i);
    disegnaRichiesteEsegui();
    aggiornaStima();
  }));
}

function disegnaModelliEsegui() {
  const s = st.stato?.server;
  const scelte = new Set($$("#es-conf input:checked").map((c) => c.value));
  const primaVolta = !$("#es-conf").children.length;
  $("#es-conf").innerHTML = serieCorrente().configurazioni.map((c) => {
    let pill = "";
    if (c.locale && s && !s.raggiungibile) pill = '<span class="pill attenzione">server spento</span>';
    else if (c.locale && s && !s.ha_modello_tesi) pill = '<span class="pill attenzione">modello assente</span>';
    else if (c.replay) pill = '<span class="pill">risposte salvate</span>';
    const tipo = c.locale ? "locale" : "cloud";
    const sel = primaVolta ? !c.locale || s?.ha_modello_tesi : scelte.has(c.nome);
    return `<label class="scelta"><input type="checkbox" value="${esc(c.nome)}" ${sel ? "checked" : ""}>
      <span class="testo"><b>${esc(c.nome)}</b><small>${esc(c.modello)} · ${tipo} · ${c.ripetizioni} ${c.ripetizioni === 1 ? "ripetizione" : "ripetizioni"}</small></span>${pill}</label>`;
  }).join("");

  const sceltiM = new Set($$("#es-modelli input:checked").map((c) => c.value));
  $("#es-modelli").innerHTML = st.modelli.length ? st.modelli.map((m) => {
    let pill = "";
    if (!m.pronto) pill = '<span class="pill attenzione">manca la chiave</span>';
    else if (m.locale && s && !s.raggiungibile) pill = '<span class="pill attenzione">server spento</span>';
    return `<label class="scelta"><input type="checkbox" value="${esc(m.id)}" ${sceltiM.has(m.id) ? "checked" : ""}>
      <span class="testo"><b>${esc(m.nome)}</b><small>${esc(m.nome_fornitore)} · ${esc(m.modello)}</small></span>${pill}</label>`;
  }).join("") : `<div class="vuoto">Non hai ancora aggiunto modelli.<br>
      <button class="btn piccolo" style="margin-top:10px" onclick="location.hash='modelli'">Aggiungi un modello</button></div>`;
  $("#es-modalita-riga").hidden = !st.modelli.length;

  const anth = st.fornitori.find((f) => f.id === "anthropic");
  const haChiave = !!anth?.chiave;
  $("#es-cloud-api").disabled = !haChiave;
  if (!haChiave) $("#es-cloud-api").checked = false;
  $("#es-cloud-api").closest(".interruttore").classList.toggle("disattivo", !haChiave);
  $("#es-cloud-api-nota").textContent = haChiave
    ? "Usa la tua chiave Anthropic (a pagamento). Se spento, le configurazioni cloud rileggono le risposte salvate."
    : "Serve una chiave Anthropic in Modelli e chiavi. Senza, le configurazioni cloud rileggono le risposte salvate.";
  $$("#es-conf input, #es-modelli input").forEach((c) => c.addEventListener("change", aggiornaStima));
  aggiornaStima();
}

function calcolaStima() {
  const s = serieCorrente();
  const ric = st.sel.ids.size ? s.richieste.filter((v) => st.sel.ids.has(v.id)) : s.richieste;
  const nPipe = ric.filter((v) => PIPELINE.includes(v.categoria)).length;
  const ripScelte = Number($("#es-rip").value) || null;
  const cloudApi = $("#es-cloud-api").checked;
  let totale = 0;
  const conf = $$("#es-conf input:checked").map((c) => s.configurazioni.find((x) => x.nome === c.value));
  for (const c of conf) {
    const rip = ripScelte || (c.replay && cloudApi ? s.ripetizioni : c.ripetizioni);
    totale += (c.modalita === "pipeline" ? nPipe : ric.length) * rip;
  }
  const modelli = $$("#es-modelli input:checked").map((c) => st.modelli.find((m) => m.id === c.value));
  const modalita = $$("input[name=modalita]:checked").map((c) => c.value);
  for (const m of modelli) {
    for (const mod of modalita) totale += (mod === "pipeline" ? nPipe : ric.length) * (ripScelte || 1);
  }
  return { totale, conf, modelli, modalita };
}

function aggiornaStima() {
  const { totale, conf, modelli, modalita } = calcolaStima();
  const s = st.stato?.server;
  const avvisi = [];
  if (conf.some((c) => c.locale) && s && !s.raggiungibile) {
    avvisi.push(["", `<b>LLM locale non raggiungibile</b> (${esc(s.url)}): le configurazioni locali della tesi verranno saltate.
      Imposta l'indirizzo in Modelli e chiavi.`]);
  } else if (conf.some((c) => c.locale) && s && !s.ha_modello_tesi) {
    avvisi.push(["", `Il server locale non ha il modello della tesi (<code>${esc(s.modello_tesi)}</code>):
      le configurazioni locali della tesi falliranno. Per provare il tuo modello aggiungilo in Modelli e chiavi.`]);
  }
  const senzaChiave = modelli.filter((m) => !m.pronto);
  if (senzaChiave.length) avvisi.push(["", `Manca la chiave per ${senzaChiave.map((m) => `<b>${esc(m.nome)}</b>`).join(", ")}: verranno saltati.`]);
  if (modelli.length && !modalita.length) avvisi.push(["ko", "Scegli almeno una modalità per i tuoi modelli."]);
  if (!conf.length && !modelli.length) avvisi.push(["info", "Scegli almeno una configurazione della tesi o uno dei tuoi modelli."]);
  if (totale > 150) avvisi.push(["info", "Esecuzione lunga: puoi fermarla in qualsiasi momento, i risultati già ottenuti restano visibili."]);
  $("#es-avvisi").innerHTML = avvisi.map(([t, m]) => `<div class="avviso ${t}">${m}</div>`).join("");
  $("#es-stima").innerHTML = `<b>${totale}</b> esecuzioni previste`;
  const occupato = $("#lavoro").dataset.stato === "in corso";
  $("#avvia").disabled = occupato || !totale || (modelli.length && !modalita.length);
}

function presetDemo() {
  st.sel.serie = "1";
  impostaSegmenti("es-serie", "1");
  st.sel.ids = new Set(st.info.richieste_demo);
  $("#es-rip").value = 1;
  disegnaRichiesteEsegui();
  disegnaModelliEsegui();
}

segmenti("es-serie", (v) => {
  st.sel.serie = v;
  st.sel.ids.clear();
  $("#es-conf").innerHTML = "";
  disegnaRichiesteEsegui();
  disegnaModelliEsegui();
});
$("#sel-demo").addEventListener("click", presetDemo);
$("#sel-tutte").addEventListener("click", () => {
  st.sel.ids = new Set(serieCorrente().richieste.map((v) => v.id));
  disegnaRichiesteEsegui(); aggiornaStima();
});
$("#sel-nessuna").addEventListener("click", () => {
  st.sel.ids.clear(); $("#es-rip").value = "";
  disegnaRichiesteEsegui(); aggiornaStima();
});
["#es-rip", "#es-cloud-api"].forEach((s) => $(s).addEventListener("input", aggiornaStima));
$$("input[name=modalita]").forEach((c) => c.addEventListener("change", aggiornaStima));

$("#avvia").addEventListener("click", async () => {
  const { conf, modelli, modalita } = calcolaStima();
  const corpo = {
    serie: st.sel.serie, ids: [...st.sel.ids],
    configurazioni: conf.map((c) => c.nome), modelli: modelli.map((m) => m.id), modalita,
    ripetizioni: Number($("#es-rip").value) || null, cloud_api: $("#es-cloud-api").checked,
  };
  try {
    $("#avvia").disabled = true;
    const r = await api("/api/esegui", { method: "POST", json: corpo });
    st.ultimoFile = r.file;
    $("#lav-dettagli").open = false;
    seguiLavoro();
    $("#lavoro").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    avviso(e.message, "ko");
    aggiornaStima();
  }
});

$("#ferma").addEventListener("click", async () => {
  await api("/api/lavoro/ferma", { method: "POST" });
  avviso("Esecuzione fermata: i risultati già ottenuti restano visibili.");
});
$("#apri-risultati").addEventListener("click", async () => {
  await caricaFonti(st.ultimoFile);
  location.hash = "risultati";
});

async function seguiLavoro() {
  if (st.inSeguito) return;
  st.inSeguito = true;
  try {
    for (;;) {
      const l = await api("/api/lavoro");
      disegnaLavoro(l);
      if (l.stato !== "in corso") {
        if (l.file && st.ultimoFile === l.file && $("#lavoro").dataset.visto !== l.file) {
          $("#lavoro").dataset.visto = l.file;
          caricaFonti();
        }
        break;
      }
      await new Promise((ok) => setTimeout(ok, 1000));
    }
  } finally {
    st.inSeguito = false;
    aggiornaStima();
  }
}

function disegnaLavoro(l) {
  const card = $("#lavoro");
  card.dataset.stato = l.stato;
  if (l.stato === "fermo") { card.hidden = true; return; }
  card.hidden = false;
  st.ultimoFile = l.file || st.ultimoFile;
  const etichette = { "in corso": ["accento", "in corso"], completato: ["ok", "completata"], interrotto: ["attenzione", "fermata"], errore: ["ko", "terminata con errore"] };
  const [cls, testo] = etichette[l.stato] || ["", l.stato];
  $("#lav-stato").className = "pill " + cls;
  $("#lav-stato").textContent = testo;
  const pct = l.totale ? Math.min(100, (100 * l.fatte) / l.totale) : (l.stato === "in corso" ? 0 : 100);
  $(".progresso").classList.toggle("indeterminato", l.stato === "in corso" && !l.totale);
  $("#lav-barra").style.width = pct + "%";
  $("#lav-numeri").innerHTML = `
    <span><b>${l.fatte}</b>${l.totale ? ` di <b>${l.totale}</b>` : ""} esecuzioni</span>
    <span class="ok"><b>${l.corrette}</b> corrette</span><span class="ko"><b>${l.errate}</b> errate</span>
    <span class="nota">tempo ${durata(l.secondi)}</span>`;
  const log = $("#log");
  const inFondo = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
  log.textContent = l.log.join("\n");
  if (inFondo) log.scrollTop = log.scrollHeight;
  $("#ferma").hidden = l.stato !== "in corso";
  $("#apri-risultati").hidden = l.stato === "in corso" || !l.file;
  if (l.stato === "errore") $("#lav-dettagli").open = true;
}

// ---------------------------------------------------------------- risultati

async function caricaFonti(seleziona) {
  st.fonti = await api("/api/fonti");
  const prima = seleziona || $("#fonte").value || "tesi-1";
  const gruppi = [["Dati della tesi", st.fonti.filter((f) => f.tesi)],
    ["Questa sessione (non salvate)", st.fonti.filter((f) => f.provvisoria)],
    ["Salvate da riga di comando", st.fonti.filter((f) => !f.tesi && !f.provvisoria)]];
  $("#fonte").innerHTML = gruppi.filter(([, fs]) => fs.length).map(([g, fs]) => `<optgroup label="${g}">${fs.map((f) =>
    `<option value="${esc(f.id)}">${esc(f.nome)} (${f.righe})</option>`).join("")}</optgroup>`).join("");
  $("#fonte").value = st.fonti.some((f) => f.id === prima) ? prima : "tesi-1";
  disegnaHomeStato();
  await caricaRisultati();
}

let confFiltro = "";
async function caricaRisultati() {
  const fonte = $("#fonte").value;
  $("#elimina-fonte").hidden = fonte.startsWith("tesi-");
  const dati = await api(`/api/risultati?fonte=${encodeURIComponent(fonte)}`);
  st.righe = dati.righe;
  confFiltro = "";
  $("#riepilogo").innerHTML = dati.riepilogo.length ? dati.riepilogo.map((c) => {
    const pct = c.valutate ? (100 * c.corrette) / c.valutate : null;
    const valuta = c.valuta === "EUR" ? "€" : "$";
    return `<button class="scheda-conf" data-conf="${esc(c.configurazione)}">
      <div class="nome">${esc(c.configurazione)}</div><div class="mod">${esc(c.modello || "")}</div>
      <div class="grande">${pct === null ? "–" : num(pct, 0) + "%"}<small>${c.valutate ? `${c.corrette}/${c.valutate} corrette` : "nessuna verifica automatica"}</small></div>
      <div class="tr"><div style="width:${pct ?? 0}%"></div></div>
      <div class="metriche">
        <span>Durata <b>${num(c.durata)} s</b></span><span>Primo token <b>${num(c.ttft)} s</b></span>
        <span>Token/s <b>${num(c.vel_generazione, 1)}</b></span><span>Costo <b>${c.costo === null ? "–" : num(c.costo, 5) + " " + valuta}</b></span>
      </div></button>`;
  }).join("") : '<div class="card vuoto">Nessuna risposta in questo file.</div>';
  $$(".scheda-conf").forEach((b) => b.addEventListener("click", () => {
    confFiltro = confFiltro === b.dataset.conf ? "" : b.dataset.conf;
    $("#f-conf").value = confFiltro;
    disegnaElenco();
  }));
  const opzioni = (campo) => [...new Set(st.righe.map((r) => r[campo]))];
  $("#f-conf").innerHTML = '<option value="">tutte</option>' + opzioni("configurazione").map((c) => `<option>${esc(c)}</option>`).join("");
  $("#f-cat").innerHTML = '<option value="">tutte</option>' + opzioni("categoria").map((c) => `<option>${esc(c)}</option>`).join("");
  chiudiDettaglio();
  $("#dettaglio").innerHTML = '<div class="vuoto">Seleziona un\'esecuzione dall\'elenco.</div>';
  disegnaElenco();
}

function disegnaElenco() {
  const conf = $("#f-conf").value, cat = $("#f-cat").value, es = $("#f-esito").value;
  const testo = $("#f-testo").value.trim().toLowerCase();
  confFiltro = conf;
  $$(".scheda-conf").forEach((b) => b.classList.toggle("attiva", b.dataset.conf === conf));
  const visibili = st.righe.map((r, i) => ({ r, i }))
    .filter(({ r }) => (!conf || r.configurazione === conf) && (!cat || r.categoria === cat))
    .filter(({ r }) => !es || (es === "nv" ? !("corretta" in r) : "corretta" in r && r.corretta === (es === "si")))
    .filter(({ r }) => !testo || r.id.toLowerCase().includes(testo) || (r.testo || "").toLowerCase().includes(testo));
  $("#elenco").innerHTML = visibili.length ? `<table class="cliccabile"><thead><tr><th>ID</th><th>Configurazione</th><th class="num">#</th>
    <th>Esito</th><th class="num">Durata</th><th class="num">Token</th></tr></thead><tbody>
    ${visibili.map(({ r, i }) => `<tr data-i="${i}"><td><b>${esc(r.id)}</b></td><td>${esc(r.configurazione)}</td>
      <td class="num">${r.ripetizione}</td><td>${esito(r)}</td><td class="num">${num(r.durata)}</td><td class="num">${r.token_out ?? "–"}</td></tr>`).join("")}
    </tbody></table>` : '<div class="vuoto">Nessuna esecuzione corrisponde ai filtri.</div>';
  $$("#elenco tr[data-i]").forEach((tr) => tr.addEventListener("click", () => {
    $$("#elenco tr.scelta-riga").forEach((x) => x.classList.remove("scelta-riga"));
    tr.classList.add("scelta-riga");
    dettaglio(st.righe[tr.dataset.i]);
  }));
}
["#f-conf", "#f-cat", "#f-esito"].forEach((s) => $(s).addEventListener("change", disegnaElenco));
$("#f-testo").addEventListener("input", disegnaElenco);
$("#fonte").addEventListener("change", caricaRisultati);
$("#elimina-fonte").addEventListener("click", async () => {
  const f = $("#fonte").value;
  if (!confirm(`Eliminare il file ${f}? L'operazione non si può annullare.`)) return;
  try {
    await api(`/api/fonti/${encodeURIComponent(f)}`, { method: "DELETE" });
    avviso("File eliminato");
    await caricaFonti("tesi-1");
  } catch (e) { avviso(e.message, "ko"); }
});

function testoRichiesta(v) {
  let out = "";
  if (v.richiesta) out += `<pre>${esc(v.richiesta)}</pre>`;
  if (v.compito) out += `<p><b>Compito:</b> ${esc(v.compito)}</p>`;
  if (v.testo) out += `<pre>${esc(v.testo)}</pre>`;
  if (v.etichette) out += `<p><b>Etichette ammesse:</b> ${v.etichette.map(esc).join(", ")}</p>`;
  if (v.campi) out += `<p><b>Campi da estrarre:</b></p><ul>${Object.entries(v.campi)
    .map(([n, c]) => `<li><code>${esc(n)}</code> (${esc(c.tipo)}): ${esc(c.descrizione)}</li>`).join("")}</ul>`;
  if (v.attesa !== undefined) out += `<p><b>Risposta attesa:</b></p><pre>${esc(JSON.stringify(v.attesa, null, 2))}</pre>`;
  if (v.criteri) out += `<p><b>Criteri di valutazione:</b> ${esc(v.criteri)}</p>`;
  if (v.test) out += `<p><b>Test automatici:</b> ${esc(v.test.tipo)}${v.test.casi ? `, ${v.test.casi.length} casi` : ""}</p>`;
  return out;
}

function chiudiDettaglio() { $("#dettaglio").classList.remove("aperto"); }

async function dettaglio(r) {
  const v = await api(`/api/richiesta/${encodeURIComponent(r.id)}`);
  const verifica = [];
  if ("formato_valido" in r) verifica.push(`<span class="pill ${r.formato_valido ? "ok" : "ko"}">formato ${r.formato_valido ? "valido" : "non valido"}</span>`);
  if ("campi_corretti" in r) verifica.push(`<span class="pill">campi corretti ${num(100 * r.campi_corretti, 0)}%</span>`);
  const tentativi = (r.testi || []).length > 1
    ? `<h3>Tentativi della pipeline (${r.testi.length})</h3>` + r.testi.map((t, k) => `<p class="nota">tentativo ${k + 1}</p><pre>${esc(t)}</pre>`).join("")
    : "";
  $("#dettaglio").innerHTML = `
    <button class="btn piccolo chiudi" id="chiudi-dettaglio">Chiudi</button>
    <button class="btn piccolo" id="dettaglio-confronta" style="float:right;margin-left:6px">Confronta ⇄</button>
    <h2>${esc(r.id)} <small>${esc(r.categoria)}</small></h2>
    <div class="nota">${esc(r.configurazione)} · ripetizione ${r.ripetizione} · ${esc(r.modello)}</div>
    <div class="meta">${esito(r)} ${verifica.join(" ")}</div>
    ${r.campi_errati?.length ? `<p class="nota">Campi errati: ${r.campi_errati.map(esc).join(", ")}</p>` : ""}
    ${r.risposta_estratta ? `<p class="nota">Risposta letta dal programma: <b>${esc(r.risposta_estratta)}</b></p>` : ""}
    <div class="meta">
      <span class="pill">primo token ${num(r.ttft)} s</span><span class="pill">durata ${num(r.durata)} s</span>
      <span class="pill">token ${r.token_in ?? "–"} → ${r.token_out ?? "–"}${r.token_stimati ? " (stimati)" : ""}</span>
      <span class="pill">${r.chiamate} ${r.chiamate === 1 ? "chiamata" : "chiamate"}</span></div>
    <h3>Risposta</h3><pre>${esc(r.testo)}</pre>
    ${r.oggetto ? `<h3>Oggetto JSON letto dal programma</h3><pre>${esc(JSON.stringify(r.oggetto, null, 2))}</pre>` : ""}
    ${tentativi}
    <h3>Richiesta</h3>${testoRichiesta(v)}`;
  $("#dettaglio").classList.add("aperto");
  $("#dettaglio").scrollTop = 0;
  $("#chiudi-dettaglio").addEventListener("click", chiudiDettaglio);
  $("#dettaglio-confronta").addEventListener("click", () => apriConfronto(r.id, `${$("#fonte").value}|${r.configurazione}`));
}

// ---------------------------------------------------------------- confronto

const cf = { gruppi: [], richiesta: null, a: null, b: null, rip: { a: 0, b: 0 }, giro: 0 };

function cfRichieste() { return st.info.serie[$("#cf-serie").value].richieste; }

function cfPopolaRichieste(rid) {
  const ric = cfRichieste();
  $("#cf-ric").innerHTML = ric.map((v) => `<option value="${esc(v.id)}">${esc(v.id)} – ${esc(v.categoria)}</option>`).join("");
  $("#cf-ric").value = ric.some((v) => v.id === rid) ? rid : ric[0]?.id;
}

function apriConfronto(rid, chiaveA) {
  const serie = Object.keys(st.info.serie).find((n) => st.info.serie[n].richieste.some((v) => v.id === rid));
  if (serie) $("#cf-serie").value = serie;
  cfPopolaRichieste(rid);
  if (chiaveA) { cf.a = chiaveA; cf.b = null; }
  if (location.hash === "#confronto") caricaConfronto(); else location.hash = "confronto";
}

function cfScegli() {
  const g = cf.gruppi, c = (k) => g.find((x) => x.chiave === k);
  if (!c(cf.a)) {
    cf.a = (g.find((x) => x.locale && x.provvisoria) || g.find((x) => x.locale && x.tesi && x.modalita === "diretta")
      || g.find((x) => x.locale) || g[0])?.chiave ?? null;
  }
  if (!c(cf.b) || cf.b === cf.a) {
    const ga = c(cf.a);
    cf.b = (g.find((x) => !x.locale && x.modalita === ga?.modalita) || g.find((x) => !x.locale)
      || g.find((x) => x.chiave !== cf.a) || ga)?.chiave ?? null;
  }
}

async function caricaConfronto() {
  const rid = $("#cf-ric").value;
  if (!rid) return;
  const giro = ++cf.giro;   // con le frecce le richieste possono accavallarsi
  const d = await api(`/api/confronto/${encodeURIComponent(rid)}`);
  if (giro !== cf.giro) return;
  cf.gruppi = d.gruppi; cf.richiesta = d.richiesta; cf.rip = { a: 0, b: 0 };
  cfScegli();
  disegnaConfronto();
}

function cfOpzioni() {
  const perFonte = new Map();
  cf.gruppi.forEach((g) => { if (!perFonte.has(g.fonte_nome)) perFonte.set(g.fonte_nome, []); perFonte.get(g.fonte_nome).push(g); });
  return [...perFonte].map(([fonte, gs]) => `<optgroup label="${esc(fonte)}">${gs.map((g) =>
    `<option value="${esc(g.chiave)}">${esc(g.configurazione)}${g.modello ? " · " + esc(g.modello) : ""}</option>`).join("")}</optgroup>`).join("");
}

function cfColonna(lato) {
  const g = cf.gruppi.find((x) => x.chiave === cf[lato]);
  if (!g) return '<div class="card cf-col vuoto">Nessuna risposta a questa richiesta.</div>';
  const k = Math.min(cf.rip[lato], g.risposte.length - 1), r = g.risposte[k];
  const valuta = g.locale ? "€" : "$";
  const verifica = [];
  if ("formato_valido" in r) verifica.push(`<span class="pill ${r.formato_valido ? "ok" : "ko"}">formato ${r.formato_valido ? "valido" : "non valido"}</span>`);
  if ("campi_corretti" in r) verifica.push(`<span class="pill">campi corretti ${num(100 * r.campi_corretti, 0)}%</span>`);
  const tentativi = (r.testi || []).length > 1
    ? `<h3>Tentativi della pipeline (${r.testi.length})</h3>` + r.testi.map((t, i) => `<p class="nota">tentativo ${i + 1}</p><pre>${esc(t)}</pre>`).join("")
    : "";
  return `<div class="card cf-col">
    <div class="testa"><div><h2>${esc(g.configurazione)}</h2>
      <div class="sotto">${esc(g.modello || "")} · ${esc(g.fonte_nome)}</div></div>
      <span class="cf-tipo ${g.locale ? "locale" : "cloud"}">${g.locale ? "locale" : "cloud"}</span></div>
    ${g.risposte.length > 1 ? `<div class="cf-rip">Ripetizione ${g.risposte.map((x, i) =>
      `<button class="btn ${i === k ? "attivo" : ""}" data-lato="${lato}" data-k="${i}">${x.ripetizione ?? i + 1}</button>`).join("")}</div>` : ""}
    <div class="meta">${esito(r)} ${verifica.join(" ")}</div>
    ${r.campi_errati?.length ? `<p class="nota">Campi errati: ${r.campi_errati.map(esc).join(", ")}</p>` : ""}
    ${r.risposta_estratta ? `<p class="nota">Risposta letta dal programma: <b>${esc(r.risposta_estratta)}</b></p>` : ""}
    <div class="meta">
      <span class="pill">durata ${r.durata == null ? "–" : num(r.durata) + " s"}</span>
      <span class="pill">primo token ${r.ttft == null ? "–" : num(r.ttft) + " s"}</span>
      <span class="pill">token ${r.token_in ?? "–"} → ${r.token_out ?? "–"}${r.token_stimati ? " (stimati)" : ""}</span>
      <span class="pill">costo ${r.costo == null ? "–" : num(r.costo, 5) + " " + valuta}</span></div>
    <h3>Risposta</h3><pre class="risposta">${esc(r.testo)}</pre>
    ${r.oggetto ? `<h3>Oggetto JSON letto dal programma</h3><pre>${esc(JSON.stringify(r.oggetto, null, 2))}</pre>` : ""}
    ${tentativi}</div>`;
}

function disegnaConfronto() {
  const v = cf.richiesta;
  $("#cf-richiesta").innerHTML = `<summary><span>${esc(v.id)}</span><span class="pill">${esc(v.categoria)}</span>
    <span class="anteprima">${esc(v.richiesta || v.compito || "")}</span></summary><div class="corpo">${testoRichiesta(v)}</div>`;
  if (!cf.gruppi.length) {
    $("#cf-a").innerHTML = $("#cf-b").innerHTML = "";
    $("#cf-colonne").innerHTML = '<div class="card vuoto" style="grid-column:1/-1">Nessuna risposta a questa richiesta nei file disponibili.</div>';
    return;
  }
  $("#cf-a").innerHTML = $("#cf-b").innerHTML = cfOpzioni();
  $("#cf-a").value = cf.a; $("#cf-b").value = cf.b;
  $("#cf-colonne").innerHTML = cfColonna("a") + cfColonna("b");
  $$("#cf-colonne [data-lato]").forEach((b) => b.addEventListener("click", () => {
    cf.rip[b.dataset.lato] = +b.dataset.k; disegnaConfronto();
  }));
}

function cfSposta(passo) {
  const ric = cfRichieste(), i = ric.findIndex((v) => v.id === $("#cf-ric").value) + passo;
  if (i < 0 || i >= ric.length) return;
  $("#cf-ric").value = ric[i].id;
  caricaConfronto();
}
$("#cf-serie").addEventListener("change", () => { cfPopolaRichieste(); caricaConfronto(); });
$("#cf-ric").addEventListener("change", caricaConfronto);
$("#cf-prec").addEventListener("click", () => cfSposta(-1));
$("#cf-succ").addEventListener("click", () => cfSposta(1));
$("#cf-a").addEventListener("change", (e) => { cf.a = e.target.value; cf.rip.a = 0; disegnaConfronto(); });
$("#cf-b").addEventListener("change", (e) => { cf.b = e.target.value; cf.rip.b = 0; disegnaConfronto(); });
$("#cf-scambia").addEventListener("click", () => {
  [cf.a, cf.b] = [cf.b, cf.a]; [cf.rip.a, cf.rip.b] = [cf.rip.b, cf.rip.a]; disegnaConfronto();
});
document.addEventListener("keydown", (e) => {
  if (location.hash !== "#confronto" || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.target.closest?.("input, select, textarea, dialog[open]")) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); cfSposta(-1); }
  if (e.key === "ArrowRight") { e.preventDefault(); cfSposta(1); }
});

// ---------------------------------------------------------------- modelli e chiavi

async function caricaFornitori() {
  [st.fornitori, st.modelli] = await Promise.all([api("/api/fornitori"), api("/api/modelli")]);
  disegnaLocale();
  disegnaFornitori();
  disegnaMieiModelli();
  disegnaLato();
  if (st.info) disegnaModelliEsegui();
  window.aggiornaModelliSicurezza?.();
}

function disegnaLocale() {
  const f = st.fornitori.find((x) => x.id === "locale");
  const s = st.stato?.server;
  let esitoHtml = '<p class="nota">Verifica in corso…</p>';
  if (s) {
    if (s.raggiungibile) {
      esitoHtml = `<div class="avviso ok">Server raggiungibile: ${s.modelli.length} ${s.modelli.length === 1 ? "modello disponibile" : "modelli disponibili"}.
        Clicca un modello per aggiungerlo.</div>
        <div class="elenco-modelli-server">${s.modelli.map((m) => `<button class="chip" data-aggiungi="${esc(m)}">+ ${esc(m)}</button>`).join("")}</div>
        ${s.ha_modello_tesi ? '<p class="nota">Il server ha il modello della tesi: le configurazioni locali della tesi funzioneranno.</p>'
          : `<p class="nota">Il modello della tesi (<code>${esc(s.modello_tesi)}</code>) non è su questo server: usa i tuoi modelli.</p>`}`;
    } else {
      esitoHtml = `<div class="avviso ko"><span><b>Server non raggiungibile</b> su ${esc(s.url)}. Avvialo (per esempio <code>ollama serve</code>
        o <code>vllm serve &lt;modello&gt;</code>) oppure correggi l'indirizzo.</span></div>`;
    }
  }
  $("#card-locale").innerHTML = `
    <div class="locale-testa">
      <div><h2 style="margin:0">LLM locale ${s ? `<span class="pill ${s.raggiungibile ? "ok" : "ko"}">${s.raggiungibile ? "collegato" : "non raggiungibile"}</span>` : ""}</h2>
        <p>${esc(f.descrizione)} Lo stesso indirizzo vale per le configurazioni locali della tesi.</p></div>
      <button class="btn" id="loc-verifica">Esegui test connessione</button>
    </div>
    <div class="locale-campi">
      <label class="campo">Indirizzo del server (con /v1)<input id="loc-url" value="${esc(f.base_url)}" placeholder="http://localhost:8000/v1"></label>
      <label class="campo">Chiave del server (facoltativa)<input id="loc-key" type="password" autocomplete="off"
        placeholder="${f.chiave ? esc(f.chiave) : "nessuna"}"></label>
      <button class="btn primario" id="loc-salva">Salva</button>
    </div>
    <div class="preset"><span class="nota">Indirizzi tipici:</span>${PRESET_LOCALI.map(([n, u]) =>
      `<button class="chip" data-url="${esc(u)}">${n} <small>${esc(u.replace("http://localhost", ""))}</small></button>`).join("")}
      ${f.provenienza === "file" ? '<button class="btn collegamento" id="loc-rimuovi">rimuovi chiave</button>' : ""}</div>
    <div style="margin-top:12px">${esitoHtml}</div>`;
  $$("#card-locale [data-url]").forEach((b) => b.addEventListener("click", () => { $("#loc-url").value = b.dataset.url; }));
  $$("#card-locale [data-aggiungi]").forEach((b) => b.addEventListener("click", () =>
    apriDialogo(null, { fornitore: "locale", modello: b.dataset.aggiungi })));
  $("#loc-verifica").addEventListener("click", async () => {
    st.stato = null; disegnaLocale(); await aggiornaStato(); disegnaLocale(); disegnaModelliEsegui();
  });
  $("#loc-salva").addEventListener("click", async () => {
    const corpo = { base_url: $("#loc-url").value.trim() };
    if ($("#loc-key").value.trim()) corpo.api_key = $("#loc-key").value.trim();
    try {
      await api("/api/fornitori/locale", { method: "PUT", json: corpo });
      avviso("Impostazioni del server locale salvate");
      st.stato = null;
      await caricaFornitori();
      await aggiornaStato();
      disegnaLocale(); disegnaModelliEsegui();
    } catch (e) { avviso(e.message, "ko"); }
  });
  $("#loc-rimuovi")?.addEventListener("click", () => salvaFornitore("locale", { rimuovi_chiave: true }, "Chiave rimossa"));
}

$("#test-tutte").addEventListener("click", async () => {
  const btn = $("#test-tutte"), out = $("#test-esito");
  btn.disabled = true;
  out.innerHTML = '<p class="nota">Test in corso…</p>';
  try {
    const r = await api("/api/connessioni/test", { method: "POST" });
    const riga = (x) => {
      const pill = x.stato === "ok" ? '<span class="pill ok">risponde</span>'
        : x.stato === "errore" ? '<span class="pill ko">errore</span>' : '<span class="pill">non configurato</span>';
      const det = x.stato === "ok" ? `${x.modelli} modelli · ${x.durata} s`
        : x.stato === "errore" ? esc(x.errore) : "manca chiave o indirizzo";
      return `<tr><td><b>${esc(x.nome)}</b>${x.url ? `<div class="sotto"><code>${esc(x.url)}</code></div>` : ""}</td><td>${pill}</td><td>${det}</td></tr>`;
    };
    out.innerHTML = `<div class="tabella"><table><thead><tr><th>Servizio</th><th>Esito</th><th>Dettaglio</th></tr></thead>
      <tbody>${r.risultati.map(riga).join("")}</tbody></table></div>`;
  } catch (e) {
    out.innerHTML = `<div class="avviso ko">${esc(e.message)}</div>`;
  } finally { btn.disabled = false; }
});

function etichettaChiave(f) {
  if (f.provenienza === "file") return `<span class="pill ok">chiave in .env ${esc(f.chiave)}</span>`;
  if (f.provenienza === "ambiente") return `<span class="pill ok">da ${esc(f.env)}</span>`;
  if (!f.chiave_obbligatoria && f.base_url) return '<span class="pill ok">pronto</span>';
  return '<span class="pill">da configurare</span>';
}

function disegnaFornitori() {
  $("#fornitori").innerHTML = st.fornitori.filter((f) => !f.locale).map((f) => `
    <div class="card fornitore" data-f="${f.id}">
      <div class="testa"><b>${esc(f.nome)}</b>${etichettaChiave(f)}</div>
      <p>${esc(f.descrizione)}</p>
      ${f.url_modificabile ? `<label class="campo">Indirizzo (con /v1)<input class="f-url" value="${esc(f.base_url)}" placeholder="https://…/v1"></label>` : ""}
      <div class="campo-chiave">
        <input class="f-chiave" type="password" autocomplete="off" spellcheck="false"
          placeholder="${f.provenienza === "file" ? "sostituisci la chiave" : "incolla la chiave API"}">
        <button class="btn piccolo f-mostra" type="button" title="Mostra o nascondi">👁</button>
      </div>
      <div class="azioni">
        <button class="btn primario piccolo f-salva">Salva</button>
        <button class="btn piccolo f-verifica" ${f.pronto ? "" : "disabled"}>Test connessione</button>
        ${f.provenienza === "file" ? '<button class="btn piccolo pericolo f-rimuovi">Rimuovi</button>' : ""}
        <span class="sep"></span>
        ${f.link ? `<a href="${esc(f.link)}" target="_blank" rel="noopener" class="nota">Ottieni una chiave ↗</a>` : ""}
      </div>
      <div class="esito"></div>
    </div>`).join("");
  $$("#fornitori .fornitore").forEach((card) => {
    const fid = card.dataset.f;
    $(".f-mostra", card).addEventListener("click", () => {
      const i = $(".f-chiave", card);
      i.type = i.type === "password" ? "text" : "password";
    });
    $(".f-salva", card).addEventListener("click", () => {
      const corpo = {};
      const k = $(".f-chiave", card).value.trim();
      if (k) corpo.api_key = k;
      if ($(".f-url", card)) corpo.base_url = $(".f-url", card).value.trim();
      if (!Object.keys(corpo).length) { avviso("Incolla prima la chiave", "ko"); return; }
      salvaFornitore(fid, corpo, "Salvato", true);
    });
    $(".f-chiave", card).addEventListener("keydown", (ev) => { if (ev.key === "Enter") $(".f-salva", card).click(); });
    $(".f-verifica", card).addEventListener("click", () => verificaFornitore(fid, card));
    $(".f-rimuovi", card)?.addEventListener("click", () => {
      if (confirm("Rimuovere la chiave salvata?")) salvaFornitore(fid, { rimuovi_chiave: true }, "Chiave rimossa");
    });
  });
}

async function salvaFornitore(fid, corpo, messaggio, verifica = false) {
  try {
    await api(`/api/fornitori/${fid}`, { method: "PUT", json: corpo });
    delete st.elenchi[fid];
    avviso(messaggio);
    await caricaFornitori();
    if (verifica) {
      const card = $(`#fornitori [data-f="${fid}"]`);
      if (card && st.fornitori.find((f) => f.id === fid)?.pronto) verificaFornitore(fid, card);
    }
  } catch (e) { avviso(e.message, "ko"); }
}

async function verificaFornitore(fid, card) {
  const out = $(".esito", card);
  out.innerHTML = '<span class="nota">verifica in corso…</span>';
  try {
    const r = await api(`/api/fornitori/${fid}/modelli`);
    st.elenchi[fid] = r.modelli;
    out.innerHTML = `<div class="avviso ok">Funziona: ${r.modelli.length} modelli disponibili.
      <button class="btn collegamento" type="button">Aggiungi un modello</button></div>`;
    $("button", out).addEventListener("click", () => apriDialogo(null, { fornitore: fid }));
  } catch (e) {
    out.innerHTML = `<div class="avviso ko">${esc(e.message)}</div>`;
  }
}

function disegnaMieiModelli() {
  if (!st.modelli.length) {
    $("#miei-modelli").innerHTML = `<div class="vuoto">Nessun modello aggiunto.<br>Configura un fornitore qui sopra, poi usa
      <b>+ Aggiungi modello</b>.</div>`;
    return;
  }
  $("#miei-modelli").innerHTML = `<table class="mod-tabella"><thead><tr><th>Modello</th><th>Parametri</th><th>Stato</th><th></th></tr></thead><tbody>
    ${st.modelli.map((m) => {
      const par = [`temperatura ${m.temperatura ?? "del fornitore"}`, `max ${m.max_token} token`];
      if (m.thinking !== null) par.push(`ragionamento ${m.thinking ? "attivo" : "spento"}`);
      if (m.prezzo_ingresso !== null) par.push(`$${m.prezzo_ingresso}/${m.prezzo_uscita ?? "–"} per M`);
      if (m.costo_orario_eur !== null) par.push(`${m.costo_orario_eur} €/h`);
      return `<tr data-m="${esc(m.id)}"><td><b>${esc(m.nome)}</b><div class="sotto">${esc(m.nome_fornitore)} · <code>${esc(m.modello)}</code></div></td>
        <td class="sotto">${esc(par.join(" · "))}</td>
        <td>${m.pronto ? '<span class="pill ok">pronto</span>' : '<span class="pill attenzione">manca la chiave</span>'}</td>
        <td><button class="btn piccolo m-prova">Prova</button> <button class="btn piccolo m-modifica">Modifica</button>
          <button class="btn piccolo pericolo m-elimina">Elimina</button></td></tr>`;
    }).join("")}</tbody></table>`;
  $$("#miei-modelli tr[data-m]").forEach((tr) => {
    const m = st.modelli.find((x) => x.id === tr.dataset.m);
    $(".m-modifica", tr).addEventListener("click", () => apriDialogo(m));
    $(".m-elimina", tr).addEventListener("click", async () => {
      if (!confirm(`Eliminare il modello «${m.nome}»? I risultati già salvati restano.`)) return;
      try {
        await api(`/api/modelli/${m.id}`, { method: "DELETE" });
        avviso("Modello eliminato");
        caricaFornitori();
      } catch (e) { avviso(e.message, "ko"); }
    });
    $(".m-prova", tr).addEventListener("click", async (ev) => {
      const b = ev.currentTarget;
      b.disabled = true; b.textContent = "…";
      try {
        const r = await api("/api/modelli/prova", { method: "POST", json: m });
        avviso(`${m.nome} ha risposto in ${num(r.durata)} s: «${r.testo.slice(0, 80) || "(risposta vuota)"}»`);
      } catch (e) { avviso(`${m.nome}: ${e.message}`, "ko"); }
      b.disabled = false; b.textContent = "Prova";
    });
  });
}

// ---------- finestra del modello

let modelloInModifica = null;

function datiForm() {
  const f = $("#form-modello");
  const n = (campo) => (f[campo].value === "" ? null : Number(f[campo].value));
  const locale = f.fornitore.value === "locale";
  return {
    fornitore: f.fornitore.value, modello: f.modello.value.trim(), nome: f.nome.value.trim(),
    temperatura: n("temperatura"), max_token: n("max_token"),
    thinking: locale && f.thinking.value ? f.thinking.value === "true" : null,
    costo_orario_eur: locale ? n("costo_orario_eur") : null,
    prezzo_ingresso: locale ? null : n("prezzo_ingresso"), prezzo_uscita: locale ? null : n("prezzo_uscita"),
  };
}

function aggiornaDialogo() {
  const f = $("#form-modello");
  const forn = st.fornitori.find((x) => x.id === f.fornitore.value);
  $$(".solo-locale").forEach((x) => (x.hidden = !forn.locale));
  $$(".solo-cloud").forEach((x) => (x.hidden = forn.locale));
  $("#m-fornitore-nota").innerHTML = forn.pronto ? esc(forn.descrizione)
    : `<span class="ko">Questo fornitore non è ancora configurato: aggiungi la chiave nella sua scheda.</span>`;
  const elenco = st.elenchi[forn.id];
  $("#m-elenco").innerHTML = (elenco || []).map((m) => `<option value="${esc(m)}">`).join("");
  $("#m-elenco-nota").textContent = elenco ? `${elenco.length} modelli disponibili: scrivi per filtrare.` : "";
  $("#m-carica").disabled = !forn.pronto;
}

function apriDialogo(m, preset = {}) {
  modelloInModifica = m;
  const f = $("#form-modello");
  f.reset();
  $("#m-prova-esito").innerHTML = "";
  $("#dlg-titolo").textContent = m ? "Modifica modello" : "Aggiungi modello";
  $("#m-fornitore").innerHTML = st.fornitori.map((x) =>
    `<option value="${x.id}">${esc(x.nome)}${x.pronto ? "" : " (da configurare)"}</option>`).join("");
  const v = m || { fornitore: preset.fornitore || st.fornitori.find((x) => x.pronto && !x.locale)?.id || "locale",
    modello: preset.modello || "", nome: "", temperatura: 0, max_token: 2048 };
  f.fornitore.value = v.fornitore;
  f.modello.value = v.modello;
  f.nome.value = v.nome || nomeDa(v.modello);
  f.nome.dataset.auto = m ? "" : "1";
  f.temperatura.value = v.temperatura ?? "";
  f.max_token.value = v.max_token ?? 2048;
  f.thinking.value = v.thinking === null || v.thinking === undefined ? "" : String(v.thinking);
  f.costo_orario_eur.value = v.costo_orario_eur ?? "";
  f.prezzo_ingresso.value = v.prezzo_ingresso ?? "";
  f.prezzo_uscita.value = v.prezzo_uscita ?? "";
  aggiornaDialogo();
  $("#dlg-modello").showModal();
  (v.modello ? f.nome : f.modello).focus();
  if (!st.elenchi[v.fornitore] && st.fornitori.find((x) => x.id === v.fornitore)?.pronto) caricaElenco(true);
}

function nomeDa(modello) {
  return (modello || "").split("/").pop().replace(/[^\w .,:()+\-/]/g, "").slice(0, 40);
}

async function caricaElenco(silenzioso = false) {
  const fid = $("#m-fornitore").value;
  $("#m-elenco-nota").textContent = "caricamento dell'elenco…";
  try {
    st.elenchi[fid] = (await api(`/api/fornitori/${fid}/modelli`)).modelli;
    if ($("#m-fornitore").value === fid) aggiornaDialogo();
  } catch (e) {
    $("#m-elenco-nota").textContent = silenzioso ? "" : "Elenco non disponibile: " + e.message;
  }
}

$("#nuovo-modello").addEventListener("click", () => apriDialogo(null));
$("#m-fornitore").addEventListener("change", () => {
  aggiornaDialogo();
  if (!st.elenchi[$("#m-fornitore").value]) caricaElenco(true);
});
$("#m-carica").addEventListener("click", () => caricaElenco());
$("#m-modello").addEventListener("input", () => {
  const f = $("#form-modello");
  if (f.nome.dataset.auto) f.nome.value = nomeDa(f.modello.value);
});
$("#m-nome").addEventListener("input", () => { $("#m-nome").dataset.auto = ""; });
$("#m-annulla").addEventListener("click", () => $("#dlg-modello").close());
$("#m-prova").addEventListener("click", async () => {
  const d = datiForm();
  if (!d.nome) d.nome = nomeDa(d.modello) || "prova";
  $("#m-prova-esito").innerHTML = '<div class="avviso info">Invio di una richiesta di prova…</div>';
  try {
    const r = await api("/api/modelli/prova", { method: "POST", json: d });
    $("#m-prova-esito").innerHTML = `<div class="avviso ok"><span>Risposta in ${num(r.durata)} s
      (${r.token_out ?? "?"} token): «${esc(r.testo.slice(0, 120) || "(vuota)")}»</span></div>`;
  } catch (e) {
    $("#m-prova-esito").innerHTML = `<div class="avviso ko">${esc(e.message)}</div>`;
  }
});
$("#form-modello").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const d = datiForm();
  try {
    if (modelloInModifica) await api(`/api/modelli/${modelloInModifica.id}`, { method: "PUT", json: d });
    else await api("/api/modelli", { method: "POST", json: d });
    $("#dlg-modello").close();
    avviso(modelloInModifica ? "Modello aggiornato" : `Modello «${d.nome}» aggiunto: lo trovi in Esegui test`);
    caricaFornitori();
  } catch (e) {
    $("#m-prova-esito").innerHTML = `<div class="avviso ko">${esc(e.message)}</div>`;
  }
});

function disegnaAmbiente() {
  const s = st.stato;
  if (!s) { $("#ambiente").innerHTML = '<p class="nota">…</p>'; return; }
  $("#ambiente").innerHTML = `<div class="riga">
    <span class="pill ok">Python ${esc(s.python)}</span>
    ${Object.entries(s.librerie).map(([n, ok]) => `<span class="pill ${ok ? "ok" : "ko"}">libreria ${esc(n)} ${ok ? "installata" : "mancante"}</span>`).join("")}
  </div>
  <p class="nota">Senza server locale e senza chiavi si possono comunque consultare i risultati, rigenerare le tabelle
    ed eseguire le configurazioni cloud della tesi rileggendo le risposte salvate.</p>`;
}

// ---------------------------------------------------------------- tabelle

async function caricaTabelle() {
  $("#tabelle-md").innerHTML = '<p class="nota">caricamento…</p>';
  const t = await api(`/api/tabelle?serie=${valoreSegmenti("tab-serie")}`);
  $("#tabelle-md").innerHTML = t.html;
}
segmenti("tab-serie", caricaTabelle);
$("#rigenera").addEventListener("click", async (ev) => {
  const b = ev.currentTarget;
  b.disabled = true; b.textContent = "Rigenerazione…";
  try {
    await api("/api/tabelle", { method: "POST" });
    avviso("Tabelle rigenerate dai risultati");
    caricaTabelle();
  } catch (e) { avviso(e.message, "ko"); }
  b.disabled = false; b.textContent = "Rigenera dai risultati";
});

// ---------------------------------------------------------------- richieste

let catRichieste = "";
function disegnaRichieste() {
  const ric = st.info.serie[valoreSegmenti("ric-serie")].richieste;
  const cerca = $("#ric-cerca").value.trim().toLowerCase();
  const presenti = CATEGORIE.filter((c) => ric.some((v) => v.categoria === c));
  if (!presenti.includes(catRichieste)) catRichieste = "";
  $("#ric-categorie").innerHTML = [["", "tutte"], ...presenti.map((c) => [c, c])].map(([v, t]) =>
    `<button class="chip ${catRichieste === v ? "attivo" : ""}" data-c="${v}">${t}</button>`).join("");
  $$("#ric-categorie .chip").forEach((b) => b.addEventListener("click", () => { catRichieste = b.dataset.c; disegnaRichieste(); }));
  const visibili = ric.filter((v) => (!catRichieste || v.categoria === catRichieste)
    && (!cerca || JSON.stringify(v).toLowerCase().includes(cerca)));
  $("#elenco-richieste").innerHTML = visibili.length ? visibili.map((v) => `<details class="richiesta">
    <summary><b>${esc(v.id)}</b><span class="pill">${esc(v.categoria)}</span>
      <span class="anteprima">${esc(v.richiesta || v.compito || "")}</span></summary>
    <div class="corpo">${testoRichiesta(v)}</div></details>`).join("") : '<div class="card vuoto">Nessuna richiesta trovata.</div>';
}
segmenti("ric-serie", disegnaRichieste);
$("#ric-cerca").addEventListener("input", disegnaRichieste);

// ---------------------------------------------------------------- avvio

window.BancoUI = { $, $$, api, esc, num, durata, avviso, st, mostra, testoRichiesta, caricaFornitori };

(async () => {
  mostra(location.hash.slice(1) || "home");
  st.info = await api("/api/info");
  cfPopolaRichieste();
  if (location.hash === "#confronto") caricaConfronto();
  disegnaRichieste();
  disegnaRichiesteEsegui();
  disegnaHomeSerie();
  caricaTabelle();
  await Promise.all([aggiornaStato(), caricaFonti()]);
  await caricaFornitori();   // disegna anche LLM locale e modelli di Esegui test
  disegnaAmbiente();
  seguiLavoro();
  await window.initSicurezza?.();
})();
