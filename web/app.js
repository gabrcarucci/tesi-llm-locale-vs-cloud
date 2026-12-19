// Pagina del banco di prova: chiama le API di server.py e disegna le viste.

const $ = (s) => document.querySelector(s);
let info = null;          // richieste e configurazioni delle due serie
let righe = [];           // esecuzioni del file selezionato
let ultimoFile = null;    // file dell'ultima esecuzione lanciata dalla pagina

async function api(percorso, opzioni) {
  const r = await fetch(percorso, opzioni);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (e) { /* risposta non JSON */ }
    throw new Error(msg);
  }
  return r.json();
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function num(x, dec = 2) {
  if (x === null || x === undefined) return "–";
  return x.toLocaleString("it-IT", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function esito(r) {
  if (!("corretta" in r)) return '<span class="tag neutro">valutata a parte</span>';
  return r.corretta ? '<span class="tag ok">corretta</span>' : '<span class="tag ko">errata</span>';
}

// ---------- navigazione

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => mostra(b.dataset.vista)));

function mostra(vista) {
  history.replaceState(null, "", "#" + vista);
  document.querySelectorAll(".vista").forEach((s) => (s.hidden = s.id !== vista));
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("attivo", b.dataset.vista === vista));
}

// ---------- tabelle

async function caricaTabelle() {
  const t = await api(`/api/tabelle?serie=${$("#tab-serie").value}`);
  $("#tabelle").innerHTML = t.html;
}
$("#tab-serie").addEventListener("change", caricaTabelle);
$("#rigenera").addEventListener("click", async () => {
  $("#rigenera-esito").textContent = "rigenerazione in corso…";
  try {
    await api("/api/tabelle", { method: "POST" });
    $("#rigenera-esito").textContent = "fatto";
    caricaTabelle();
  } catch (e) {
    $("#rigenera-esito").textContent = "errore: " + e.message;
  }
});

// ---------- risultati

async function caricaFonti(seleziona) {
  const fonti = await api("/api/fonti");
  $("#fonte").innerHTML = fonti.map((f) => `<option value="${esc(f.id)}">${esc(f.nome)} – ${f.righe} righe</option>`).join("");
  if (seleziona) $("#fonte").value = seleziona;
  caricaRisultati();
}

async function caricaRisultati() {
  const dati = await api(`/api/risultati?fonte=${encodeURIComponent($("#fonte").value)}`);
  righe = dati.righe;
  $("#riepilogo").innerHTML = `<table><thead><tr><th>Configurazione</th><th>Esecuzioni</th><th>Corrette</th>
    <th>TTFT (s)</th><th>Durata (s)</th><th>Token in uscita</th><th>Token/s</th><th>Costo per richiesta</th></tr></thead><tbody>
    ${dati.riepilogo.map((c) => `<tr><td>${esc(c.configurazione)}</td><td>${c.esecuzioni}</td>
      <td>${c.valutate ? `${c.corrette}/${c.valutate}` : "–"}</td><td>${num(c.ttft)}</td><td>${num(c.durata)}</td>
      <td>${num(c.token_out, 0)}</td><td>${num(c.vel_generazione, 1)}</td>
      <td>${c.costo === null ? "–" : num(c.costo, 5) + (c.valuta === "EUR" ? " €" : " $")}</td></tr>`).join("")}
    </tbody></table>`;
  const opzioni = (campo) => [...new Set(righe.map((r) => r[campo]))];
  $("#f-conf").innerHTML = '<option value="">tutte</option>' + opzioni("configurazione").map((c) => `<option>${esc(c)}</option>`).join("");
  $("#f-cat").innerHTML = '<option value="">tutte</option>' + opzioni("categoria").map((c) => `<option>${esc(c)}</option>`).join("");
  $("#dettaglio").innerHTML = '<p class="nota">Clicca un\'esecuzione per vedere richiesta e risposta.</p>';
  disegnaElenco();
}

function disegnaElenco() {
  const conf = $("#f-conf").value, cat = $("#f-cat").value, es = $("#f-esito").value;
  const visibili = righe
    .map((r, i) => ({ r, i }))
    .filter(({ r }) => (!conf || r.configurazione === conf) && (!cat || r.categoria === cat))
    .filter(({ r }) => !es || (es === "nv" ? !("corretta" in r) : "corretta" in r && r.corretta === (es === "si")));
  $("#conteggio").textContent = `(${visibili.length} di ${righe.length})`;
  $("#elenco").innerHTML = `<table class="cliccabile"><thead><tr><th>ID</th><th>Configurazione</th><th>#</th>
    <th>Esito</th><th>Durata (s)</th><th>Token</th></tr></thead><tbody>
    ${visibili.map(({ r, i }) => `<tr data-i="${i}"><td>${esc(r.id)}</td><td>${esc(r.configurazione)}</td>
      <td>${r.ripetizione}</td><td>${esito(r)}</td><td>${num(r.durata)}</td><td>${r.token_out ?? "–"}</td></tr>`).join("")}
    </tbody></table>`;
  document.querySelectorAll("#elenco tr[data-i]").forEach((tr) =>
    tr.addEventListener("click", () => {
      document.querySelectorAll("#elenco tr.scelta").forEach((x) => x.classList.remove("scelta"));
      tr.classList.add("scelta");
      dettaglio(righe[tr.dataset.i]);
    }));
}
["#f-conf", "#f-cat", "#f-esito"].forEach((s) => $(s).addEventListener("change", disegnaElenco));
$("#fonte").addEventListener("change", caricaRisultati);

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

async function dettaglio(r) {
  const v = await api(`/api/richiesta/${encodeURIComponent(r.id)}`);
  const verifica = [];
  if ("formato_valido" in r) verifica.push(`formato valido: <b>${r.formato_valido ? "sì" : "no"}</b>`);
  if ("campi_corretti" in r) verifica.push(`campi corretti: <b>${num(100 * r.campi_corretti, 0)}%</b>`);
  if (r.campi_errati?.length) verifica.push(`campi errati: ${r.campi_errati.map(esc).join(", ")}`);
  if (r.risposta_estratta) verifica.push(`risposta letta: <b>${esc(r.risposta_estratta)}</b>`);
  const tentativi = (r.testi || []).length > 1
    ? `<h3>Tentativi della pipeline (${r.testi.length})</h3>` + r.testi.map((t, k) => `<p class="nota">tentativo ${k + 1}</p><pre>${esc(t)}</pre>`).join("")
    : "";
  $("#dettaglio").innerHTML = `
    <h3>${esc(r.id)} · ${esc(r.categoria)} · ${esc(r.configurazione)} #${r.ripetizione}</h3>
    <p>${esito(r)} ${verifica.join(" · ")}</p>
    <p class="nota">modello ${esc(r.modello)} · TTFT ${num(r.ttft)} s · durata ${num(r.durata)} s ·
      token ${r.token_in ?? "–"} in / ${r.token_out ?? "–"} out${r.token_stimati ? " (stimati)" : ""} · chiamate ${r.chiamate}</p>
    <h3>Richiesta</h3>${testoRichiesta(v)}
    <h3>Risposta</h3><pre>${esc(r.testo)}</pre>
    ${r.oggetto ? `<h3>Oggetto JSON letto dal programma</h3><pre>${esc(JSON.stringify(r.oggetto, null, 2))}</pre>` : ""}
    ${tentativi}`;
}

// ---------- richieste

function disegnaRichieste() {
  const ric = info.serie[$("#ric-serie").value].richieste;
  $("#elenco-richieste").innerHTML = ric.map((v) => `<details class="scheda"><summary><b>${esc(v.id)}</b> · ${esc(v.categoria)} ·
    ${esc((v.richiesta || v.compito || "").slice(0, 110))}</summary>${testoRichiesta(v)}</details>`).join("");
}
$("#ric-serie").addEventListener("change", disegnaRichieste);

// ---------- esecuzione

function disegnaModulo() {
  const s = info.serie[$("#es-serie").value];
  $("#es-conf").innerHTML = s.configurazioni.map((c) =>
    `<label class="check"><input type="checkbox" name="conf" value="${esc(c)}" checked> ${esc(c)}</label>`).join("");
  $("#es-ric").innerHTML = s.richieste.map((v) =>
    `<label class="check" title="${esc(v.richiesta || v.compito)}"><input type="checkbox" name="ric" value="${esc(v.id)}"> ${esc(v.id)}</label>`).join("");
  $("#es-server").placeholder = s.indirizzo_locale.replace(/\/v1$/, "");
}
$("#es-serie").addEventListener("change", disegnaModulo);

$("#preset-demo").addEventListener("click", () => {
  $("#es-serie").value = "1";
  disegnaModulo();
  document.querySelectorAll("#es-ric input").forEach((c) => (c.checked = info.richieste_demo.includes(c.value)));
  $("#modulo").ripetizioni.value = 1;
});
$("#preset-tutto").addEventListener("click", () => {
  document.querySelectorAll("#es-ric input").forEach((c) => (c.checked = false));
  document.querySelectorAll("#es-conf input").forEach((c) => (c.checked = true));
  $("#modulo").ripetizioni.value = "";
});

$("#modulo").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = $("#modulo");
  const corpo = {
    serie: f.serie.value,
    configurazioni: [...document.querySelectorAll("#es-conf input:checked")].map((c) => c.value),
    ids: [...document.querySelectorAll("#es-ric input:checked")].map((c) => c.value),
    ripetizioni: f.ripetizioni.value ? Number(f.ripetizioni.value) : null,
    server: f.server.value.trim() || null,
    cloud_api: f.cloud_api.checked,
  };
  if (!corpo.configurazioni.length) { $("#es-stato").textContent = "scegli almeno una configurazione"; return; }
  try {
    const r = await api("/api/esegui", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
    ultimoFile = r.file;
    $("#apri-risultati").hidden = true;
    segui();
  } catch (e) {
    $("#es-stato").textContent = "errore: " + e.message;
  }
});

$("#ferma").addEventListener("click", () => api("/api/lavoro/ferma", { method: "POST" }));
$("#apri-risultati").addEventListener("click", async () => {
  mostra("risultati");
  await caricaFonti(ultimoFile);
});

async function segui() {
  const l = await api("/api/lavoro");
  ultimoFile = l.file || ultimoFile;
  const log = $("#log");
  const inFondo = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
  log.textContent = l.log.join("\n");
  if (inFondo) log.scrollTop = log.scrollHeight;
  $("#es-stato").textContent = l.stato === "fermo" ? "" : `stato: ${l.stato}`;
  const attivo = l.stato === "in corso";
  $("#avvia").disabled = attivo;
  $("#ferma").disabled = !attivo;
  if (attivo) setTimeout(segui, 1000);
  else if (l.file) $("#apri-risultati").hidden = false;
}

// ---------- ambiente

async function controlla() {
  const srv = $("#amb-server").value.trim();
  $("#stato-ambiente").innerHTML = '<p class="nota">controllo…</p>';
  try {
    const s = await api("/api/stato" + (srv ? `?server=${encodeURIComponent(srv)}` : ""));
    const riga = (ok, testo) => `<li><span class="tag ${ok ? "ok" : "ko"}">${ok ? "ok" : "no"}</span> ${testo}</li>`;
    $("#stato-ambiente").innerHTML = `<ul class="stato">
      ${riga(true, `Python ${esc(s.python)}`)}
      ${Object.entries(s.librerie).map(([n, ok]) => riga(ok, `libreria ${esc(n)}`)).join("")}
      ${riga(s.server.raggiungibile, `server locale ${esc(s.server.url)}${s.server.raggiungibile ? ": " + s.server.modelli.map(esc).join(", ") : " non raggiungibile"}`)}
      ${riga(s.chiave_anthropic, "ANTHROPIC_API_KEY " + (s.chiave_anthropic ? "impostata" : "non impostata (serve solo per le API vere)"))}
    </ul>
    <p class="nota">Senza server e senza chiave si possono comunque consultare i risultati, rigenerare le tabelle
      ed eseguire la parte cloud rileggendo le risposte salvate.</p>`;
  } catch (e) {
    $("#stato-ambiente").innerHTML = `<p class="ko">${esc(e.message)}</p>`;
  }
}
$("#controlla").addEventListener("click", controlla);

// ---------- avvio

(async () => {
  info = await api("/api/info");
  disegnaRichieste();
  disegnaModulo();
  caricaTabelle();
  caricaFonti();
  controlla();
  segui();
  const iniziale = location.hash.slice(1);
  if (document.getElementById(iniziale)?.classList.contains("vista")) mostra(iniziale);
})();
