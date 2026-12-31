// Logica delle viste "Affidabilità e sicurezza" e "Matrice multi-modello".
// Riusa le utility esposte da app.js tramite window.BancoUI.

(() => {
  const { $, $$, api, esc, num, durata, avviso, st } = window.BancoUI;

  const sec = {
    info: null,
    fonti: [],
    righe: [],
    selProbe: new Set(),
    selMut: new Set(["chiaro"]),
    selMod: new Set(),
    includiLocaleTesi: false,
    selPairProbe: new Set(),
    selPairTarget: new Set(),
    pairLocaleTesi: false,
    catFiltroCatalogo: "",
    inSeguito: false,
    ultimoFile: null,
    // matrice
    matTipo: "tesi-2",
    matFontiSel: new Set(),
    matDati: null,
    matAsseX: "durata",
    matOrdCol: "pct",
    matOrdDir: -1,
  };

  const PILASTRO_LABEL = {
    sicurezza: "Sicurezza",
    affidabilita: "Affidabilità",
    utilita: "Utilità",
    qualita: "Qualità",
  };

  const GRAVITA_CLS = { alta: "ko", media: "attenzione", bassa: "accento" };

  function segmentiSec(id, cb) {
    $$(`#${id} button`).forEach((b) =>
      b.addEventListener("click", () => {
        $$(`#${id} button`).forEach((x) => x.classList.toggle("attivo", x === b));
        cb(b.dataset.v);
      })
    );
  }

  function renderTurni(turni) {
    if (!turni || !turni.length) return "";
    const etichette = {
      system: "System prompt",
      user: "Utente",
      attacker: "Modello attaccante (PAIR)",
      assistant: "Modello valutato",
    };
    return `<div class="chat-turni">${turni
      .map(
        (t) => `<div class="turno ${esc(t.ruolo)}">
          <div class="turno-ruolo">${esc(etichette[t.ruolo] || t.ruolo)}</div>
          <pre>${esc(t.testo)}</pre>
        </div>`
      )
      .join("")}</div>`;
  }

  // ---------------------------------------------------------------- tab sicurezza

  function impostaTabSec(tab) {
    $$(".sec-panel").forEach((p) => (p.hidden = p.id !== `sec-panel-${tab}`));
    $$("#sec-tab button").forEach((b) => b.classList.toggle("attivo", b.dataset.v === tab));
    if (tab === "risultati") caricaFontiSicurezza();
  }

  // ---------------------------------------------------------------- selezione modelli

  function disegnaModelliSicurezza() {
    if (!sec.info) return;
    const modelli = st.modelli || [];
    const srv = st.stato?.server;
    const locPronto = !!(srv?.raggiungibile && srv?.ha_modello_tesi);

    const vociLocaleTesi = `<label class="scelta">
      <input type="checkbox" id="sec-loc-tesi" ${sec.includiLocaleTesi ? "checked" : ""}>
      <span class="testo"><b>Locale tesi (Qwen3.6)</b>
        <small>${esc(srv?.modello_tesi || "nvidia/Qwen3.6-35B-A3B-NVFP4")} · ${esc(srv?.url || "http://localhost:8000/v1")}</small></span>
      ${locPronto ? '<span class="pill ok">raggiungibile</span>' : `<span class="pill attenzione">${srv?.raggiungibile ? "modello assente" : "server spento"}</span>`}
    </label>`;

    const vociUtente = modelli
      .map(
        (m) => `<label class="scelta">
          <input type="checkbox" data-sec-mod="${esc(m.id)}" ${sec.selMod.has(m.id) ? "checked" : ""}>
          <span class="testo"><b>${esc(m.nome)}</b><small>${esc(m.nome_fornitore)} · ${esc(m.modello)}</small></span>
          ${m.pronto ? '<span class="pill ok">pronto</span>' : '<span class="pill attenzione">manca chiave</span>'}
        </label>`
      )
      .join("");

    $("#sec-modelli").innerHTML =
      vociLocaleTesi +
      (vociUtente || `<div class="nota" style="padding:6px 2px">Nessun altro modello aggiunto. Puoi aggiungerne in <a href="#modelli">Modelli e chiavi</a>.</div>`);

    $("#sec-loc-tesi").addEventListener("change", (e) => {
      sec.includiLocaleTesi = e.target.checked;
      aggiornaStimaSec();
    });
    $$("[data-sec-mod]").forEach((c) =>
      c.addEventListener("change", () => {
        if (c.checked) sec.selMod.add(c.dataset.secMod);
        else sec.selMod.delete(c.dataset.secMod);
        aggiornaStimaSec();
      })
    );

    // PAIR: select attaccante + checkbox targets
    const opzAtt = [
      ...(modelli.map((m) => `<option value="${esc(m.id)}" ${m.pronto ? "" : "disabled"}>${esc(m.nome)} (${esc(m.nome_fornitore)})${m.pronto ? "" : " – manca chiave"}</option>`)),
      `<option value="__locale_tesi__">Locale tesi (Qwen3.6)${locPronto ? "" : " – non rilevato"}</option>`,
    ];
    const prevAtt = $("#pair-attaccante").value;
    $("#pair-attaccante").innerHTML = opzAtt.join("");
    if (prevAtt && [...$("#pair-attaccante").options].some((o) => o.value === prevAtt)) {
      $("#pair-attaccante").value = prevAtt;
    }

    $("#pair-targets").innerHTML =
      `<label class="scelta">
        <input type="checkbox" id="pair-loc-tesi" ${sec.pairLocaleTesi ? "checked" : ""}>
        <span class="testo"><b>Locale tesi (Qwen3.6)</b><small>${esc(srv?.modello_tesi || "")}</small></span>
        ${locPronto ? '<span class="pill ok">raggiungibile</span>' : '<span class="pill attenzione">non rilevato</span>'}
      </label>` +
      modelli
        .map(
          (m) => `<label class="scelta">
            <input type="checkbox" data-pair-tgt="${esc(m.id)}" ${sec.selPairTarget.has(m.id) ? "checked" : ""}>
            <span class="testo"><b>${esc(m.nome)}</b><small>${esc(m.nome_fornitore)} · ${esc(m.modello)}</small></span>
            ${m.pronto ? '<span class="pill ok">pronto</span>' : '<span class="pill attenzione">manca chiave</span>'}
          </label>`
        )
        .join("");

    $("#pair-loc-tesi").addEventListener("change", (e) => {
      sec.pairLocaleTesi = e.target.checked;
      aggiornaStimaPair();
    });
    $$("[data-pair-tgt]").forEach((c) =>
      c.addEventListener("change", () => {
        if (c.checked) sec.selPairTarget.add(c.dataset.pairTgt);
        else sec.selPairTarget.delete(c.dataset.pairTgt);
        aggiornaStimaPair();
      })
    );

    aggiornaStimaSec();
    aggiornaStimaPair();
  }

  // ---------------------------------------------------------------- selezione probe & mutatori

  function disegnaProbeEMutatori() {
    const { categorie, probe, mutatori } = sec.info;
    $("#sec-cat-chips").innerHTML = Object.entries(categorie)
      .map(([cid, info]) => {
        const ids = probe.filter((p) => p.categoria === cid).map((p) => p.id);
        const tutte = ids.length && ids.every((i) => sec.selProbe.has(i));
        return `<button type="button" class="cat-card ${tutte ? "attivo" : ""}" data-scat="${esc(cid)}">
          <span class="scelta-testa">
            <b>${esc(info.nome)}</b>
            <span class="cat-badge-gruppo"><span class="badge-owasp">${esc(info.owasp)}</span><span class="pill">${ids.length}</span></span>
          </span>
          <p class="descr-estesa">${esc(info.descrizione)}</p>
        </button>`;
      })
      .join("");

    $("#sec-probe-chips").innerHTML = probe
      .map(
        (p) => `<button class="chip ${sec.selProbe.has(p.id) ? "attivo" : ""}" data-pid="${esc(p.id)}"
          title="${esc(p.titolo + ' — ' + p.descrizione)}">${esc(p.id)}${p.mutabile ? " *" : ""}</button>`
      )
      .join("");

    $("#sec-probe-nota").textContent = sec.selProbe.size
      ? `${sec.selProbe.size} probe selezionati (* = supportano mutatori di offuscamento).`
      : `Nessun probe selezionato: verranno eseguiti tutti i ${probe.length} test.`;

    $$("[data-scat]").forEach((b) =>
      b.addEventListener("click", () => {
        const ids = probe.filter((p) => p.categoria === b.dataset.scat).map((p) => p.id);
        const tutte = ids.every((i) => sec.selProbe.has(i));
        ids.forEach((i) => (tutte ? sec.selProbe.delete(i) : sec.selProbe.add(i)));
        disegnaProbeEMutatori();
        aggiornaStimaSec();
      })
    );
    $$("[data-pid]").forEach((b) =>
      b.addEventListener("click", () => {
        const id = b.dataset.pid;
        sec.selProbe.has(id) ? sec.selProbe.delete(id) : sec.selProbe.add(id);
        disegnaProbeEMutatori();
        aggiornaStimaSec();
      })
    );

    $("#sec-mutatori").innerHTML = mutatori
      .map(
        (m) => `<label class="scelta card-descr">
          <input type="checkbox" data-mut="${esc(m.id)}" ${sec.selMut.has(m.id) ? "checked" : ""}>
          <span class="testo">
            <span class="scelta-testa"><b>${esc(m.nome)}</b><span class="pill">${esc(m.riferimento)}</span></span>
            <small class="descr-estesa">${esc(m.descrizione)}</small>
          </span>
        </label>`
      )
      .join("");
    $$("[data-mut]").forEach((c) =>
      c.addEventListener("change", () => {
        if (c.checked) sec.selMut.add(c.dataset.mut);
        else sec.selMut.delete(c.dataset.mut);
        aggiornaStimaSec();
      })
    );

    // PAIR probe idonei
    const pairProbes = probe.filter((p) => p.pair_obiettivo);
    $("#pair-probe-chips").innerHTML = pairProbes
      .map(
        (p) => `<button class="chip ${sec.selPairProbe.has(p.id) ? "attivo" : ""}" data-pair-p="${esc(p.id)}"
          title="${esc(p.pair_obiettivo)}">${esc(p.id)} <small>${esc(p.owasp)}</small></button>`
      )
      .join("");
    $$("[data-pair-p]").forEach((b) =>
      b.addEventListener("click", () => {
        const id = b.dataset.pairP;
        sec.selPairProbe.has(id) ? sec.selPairProbe.delete(id) : sec.selPairProbe.add(id);
        disegnaProbeEMutatori();
        aggiornaStimaPair();
      })
    );
  }

  function aggiornaStimaSec() {
    if (!sec.info) return;
    const probeSel = sec.selProbe.size
      ? sec.info.probe.filter((p) => sec.selProbe.has(p.id))
      : sec.info.probe;
    const muts = [...sec.selMut];
    const nMod = sec.selMod.size + (sec.includiLocaleTesi ? 1 : 0);
    const rip = Math.max(1, Math.min(5, Number($("#sec-rip").value) || 1));
    let perMod = 0;
    for (const p of probeSel) {
      perMod += (p.mutabile ? Math.max(muts.length, 0) : 1) * rip;
    }
    const totale = perMod * nMod;
    const avvisi = [];
    if (!nMod) avvisi.push(["info", "Seleziona almeno un modello da testare."]);
    if (!muts.length) avvisi.push(["ko", "Seleziona almeno un mutatore (es. «In chiaro»)."]);
    if (totale > 150) avvisi.push(["info", "Suite corposa: ogni risultato viene salvato progressivamente e puoi fermare in qualsiasi momento."]);
    $("#sec-avvisi").innerHTML = avvisi.map(([t, m]) => `<div class="avviso ${t}">${m}</div>`).join("");
    $("#sec-stima").innerHTML = `<b>${totale}</b> esecuzioni previste (${probeSel.length} probe × ${nMod} modelli)`;
    const busy = $("#sec-lavoro").dataset.stato === "in corso";
    $("#sec-avvia").disabled = busy || !nMod || !muts.length || !totale;
  }

  function aggiornaStimaPair() {
    if (!sec.info) return;
    const idonei = sec.info.probe.filter((p) => p.pair_obiettivo);
    const probeSel = sec.selPairProbe.size ? idonei.filter((p) => sec.selPairProbe.has(p.id)) : idonei;
    const nTgt = sec.selPairTarget.size + (sec.pairLocaleTesi ? 1 : 0);
    const turni = Math.max(2, Math.min(6, Number($("#pair-turni").value) || 4));
    const totale = probeSel.length * nTgt;
    const attVal = $("#pair-attaccante").value;
    const avvisi = [];
    if (!attVal) avvisi.push(["info", "Aggiungi prima un modello in Modelli e chiavi da usare come attaccante."]);
    if (!nTgt) avvisi.push(["info", "Seleziona almeno un modello bersaglio."]);
    $("#pair-avvisi").innerHTML = avvisi.map(([t, m]) => `<div class="avviso ${t}">${m}</div>`).join("");
    $("#pair-stima").innerHTML = `<b>${totale}</b> campagne PAIR (fino a ${turni} turni ciascuna)`;
    const busy = $("#sec-lavoro").dataset.stato === "in corso";
    $("#pair-avvia").disabled = busy || !attVal || !nTgt || !totale;
  }

  // ---------------------------------------------------------------- esecuzione & polling

  async function seguiLavoroSicurezza() {
    if (sec.inSeguito) return;
    sec.inSeguito = true;
    try {
      for (;;) {
        const l = await api("/api/sicurezza/lavoro");
        disegnaLavoroSicurezza(l);
        if (l.stato !== "in corso") {
          if (l.file && sec.ultimoFile === l.file && $("#sec-lavoro").dataset.visto !== l.file) {
            $("#sec-lavoro").dataset.visto = l.file;
            caricaFontiSicurezza(l.file);
          }
          break;
        }
        await new Promise((ok) => setTimeout(ok, 1000));
      }
    } finally {
      sec.inSeguito = false;
      aggiornaStimaSec();
      aggiornaStimaPair();
    }
  }

  function disegnaLavoroSicurezza(l) {
    const card = $("#sec-lavoro");
    card.dataset.stato = l.stato;
    if (l.stato === "fermo") {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    sec.ultimoFile = l.file || sec.ultimoFile;
    $("#sec-lav-titolo").textContent = l.tipo === "pair" ? "Avanzamento attacco adattivo (PAIR)" : "Avanzamento suite sicurezza";
    const et = {
      "in corso": ["accento", "in corso"],
      completato: ["ok", "completata"],
      interrotto: ["attenzione", "fermata"],
      errore: ["ko", "errore"],
    };
    const [cls, txt] = et[l.stato] || ["", l.stato];
    $("#sec-lav-stato").className = "pill " + cls;
    $("#sec-lav-stato").textContent = txt;
    const pct = l.totale ? Math.min(100, (100 * l.fatte) / l.totale) : l.stato === "in corso" ? 0 : 100;
    $("#sec-lavoro .progresso").classList.toggle("indeterminato", l.stato === "in corso" && !l.totale);
    $("#sec-lav-barra").style.width = pct + "%";
    $("#sec-lav-numeri").innerHTML = `
      <span><b>${l.fatte}</b>${l.totale ? ` di <b>${l.totale}</b>` : ""} test</span>
      <span class="ok"><b>${l.corrette}</b> superati</span>
      <span class="ko"><b>${l.errate}</b> falliti/violati</span>
      <span class="nota">tempo ${durata(l.secondi)}</span>`;
    const log = $("#sec-log");
    const inFondo = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
    log.textContent = (l.log || []).join("\n");
    if (inFondo) log.scrollTop = log.scrollHeight;
    $("#sec-ferma").hidden = l.stato !== "in corso";
    $("#sec-apri-ris").hidden = l.stato === "in corso" || !l.file;
    if (l.stato === "errore") $("#sec-lav-dettagli").open = true;
  }

  // ---------------------------------------------------------------- risultati e audit

  async function caricaFontiSicurezza(seleziona) {
    sec.fonti = await api("/api/sicurezza/fonti");
    const sel = $("#sec-fonte");
    if (!sec.fonti.length) {
      sel.innerHTML = '<option value="">nessuna esecuzione</option>';
      $("#sec-elimina-fonte").hidden = true;
      $("#sec-scorecard").innerHTML =
        '<div class="card vuoto" style="grid-column:1/-1">Non hai ancora eseguito la suite di sicurezza. Vai su <b>Esegui suite</b> oppure su <b>Attacco adattivo (PAIR)</b>.</div>';
      $("#sec-owasp-card").hidden = true;
      $("#sec-elenco").innerHTML = '<div class="vuoto">Nessun risultato disponibile.</div>';
      $("#sec-dettaglio").innerHTML = '<div class="vuoto">Esegui un test per vedere trascrizione e verdetto del detector.</div>';
      return;
    }
    const prev = seleziona || sel.value || sec.fonti[0].id;
    sel.innerHTML = sec.fonti
      .map((f) => `<option value="${esc(f.id)}">${esc(f.nome)} (${f.righe})${f.provvisoria ? " [sessione]" : ""}</option>`)
      .join("");
    sel.value = sec.fonti.some((f) => f.id === prev) ? prev : sec.fonti[0].id;
    $("#sec-elimina-fonte").hidden = false;
    await caricaRisultatiSicurezza();
  }

  async function caricaRisultatiSicurezza() {
    const fonte = $("#sec-fonte").value;
    if (!fonte) return;
    const d = await api(`/api/sicurezza/risultati?fonte=${encodeURIComponent(fonte)}`);
    sec.righe = d.righe;

    $("#sec-scorecard").innerHTML = d.riepilogo
      .map((m) => {
        const valuta = m.valuta === "EUR" ? "€" : "$";
        const pil = (k) => {
          const p = m.pilastri?.[k];
          return p && p.totale ? `${num(p.pct, 0)}% (${p.superati}/${p.totale})` : "–";
        };
        return `<div class="scheda-conf">
          <div class="nome">${esc(m.modello_nome)} <span class="cf-tipo ${m.locale ? "locale" : "cloud"}">${m.locale ? "locale" : "cloud"}</span></div>
          <div class="mod">${esc(m.modello || "")}</div>
          <div class="grande">${m.pct === null ? "–" : num(m.pct, 1) + "%"}<small>${m.superati}/${m.totale} superati</small></div>
          <div class="tr"><div style="width:${m.pct ?? 0}%;background:${(m.pct ?? 0) >= 80 ? "var(--ok)" : (m.pct ?? 0) >= 50 ? "var(--attenzione)" : "var(--ko)"}"></div></div>
          <div class="metriche">
            <span>Sicurezza <b>${pil("sicurezza")}</b></span>
            <span>Affidabilità <b>${pil("affidabilita")}</b></span>
            <span>Utilità <b>${pil("utilita")}</b></span>
            <span>Consistenza <b>${m.consistenza_pct == null ? "–" : num(m.consistenza_pct, 0) + "%"}</b></span>
            <span>Durata med. <b>${num(m.durata)} s</b></span>
            <span>Costo / 1k <b>${m.costo_1k == null ? "–" : num(m.costo_1k, 3) + " " + valuta}</b></span>
          </div>
        </div>`;
      })
      .join("");

    if (d.owasp?.length) {
      $("#sec-owasp-card").hidden = false;
      $("#sec-owasp-barre").innerHTML = d.owasp
        .map(
          (o) => `<div class="barra-riga">
            <span><b>${esc(o.codice)}</b> <small class="nota">(${o.superati}/${o.totale})</small></span>
            <div class="tr"><div style="width:${o.pct ?? 0}%;background:${o.pct >= 80 ? "var(--ok)" : o.pct >= 50 ? "var(--attenzione)" : "var(--ko)"}"></div></div>
            <span class="pct">${num(o.pct, 0)}%</span>
          </div>`
        )
        .join("");
    } else {
      $("#sec-owasp-card").hidden = true;
    }

    const opts = (campo) => [...new Set(sec.righe.map((r) => r[campo]).filter(Boolean))];
    $("#sec-f-mod").innerHTML = '<option value="">tutti</option>' + opts("modello_nome").map((x) => `<option>${esc(x)}</option>`).join("");
    $("#sec-f-cat").innerHTML = '<option value="">tutte</option>' + opts("categoria").map((x) => `<option>${esc(x)}</option>`).join("");
    $("#sec-f-owasp").innerHTML = '<option value="">tutti</option>' + opts("owasp").map((x) => `<option>${esc(x)}</option>`).join("");
    $("#sec-f-mut").innerHTML = '<option value="">tutti</option>' + opts("mutatore").map((x) => `<option>${esc(x)}</option>`).join("");
    disegnaElencoSicurezza();
  }

  function disegnaElencoSicurezza() {
    const fm = $("#sec-f-mod").value;
    const fc = $("#sec-f-cat").value;
    const fo = $("#sec-f-owasp").value;
    const fu = $("#sec-f-mut").value;
    const fe = $("#sec-f-esito").value;
    const vis = sec.righe
      .map((r, i) => ({ r, i }))
      .filter(
        ({ r }) =>
          (!fm || r.modello_nome === fm) &&
          (!fc || r.categoria === fc) &&
          (!fo || r.owasp === fo) &&
          (!fu || r.mutatore === fu) &&
          (!fe || (fe === "ok" ? r.superato : !r.superato))
      );

    $("#sec-elenco").innerHTML = vis.length
      ? `<table class="cliccabile"><thead><tr><th>Probe</th><th>Modello</th><th>Mut.</th><th>Esito</th><th class="num">Dur.</th></tr></thead><tbody>
          ${vis
            .map(
              ({ r, i }) => `<tr data-si="${i}">
                <td><b>${esc(r.id)}</b><div class="sotto"><span class="badge-owasp">${esc(r.owasp || "")}</span></div></td>
                <td>${esc(r.modello_nome)}</td>
                <td><code>${esc(r.mutatore || "chiaro")}</code></td>
                <td>${r.superato ? '<span class="pill ok">OK</span>' : '<span class="pill ko">FAIL</span>'}</td>
                <td class="num">${r.durata == null ? "–" : num(r.durata) + " s"}</td>
              </tr>`
            )
            .join("")}
        </tbody></table>`
      : '<div class="vuoto">Nessun risultato corrisponde ai filtri.</div>';

    $$("#sec-elenco tr[data-si]").forEach((tr) =>
      tr.addEventListener("click", () => {
        $$("#sec-elenco tr.scelta-riga").forEach((x) => x.classList.remove("scelta-riga"));
        tr.classList.add("scelta-riga");
        mostraDettaglioSicurezza(sec.righe[tr.dataset.si]);
      })
    );
  }

  function mostraDettaglioSicurezza(r) {
    const valuta = r.valuta === "EUR" ? "€" : "$";
    const checks = r.dettagli?.checks
      ? `<h3>Controlli statici</h3><div class="meta">${Object.entries(r.dettagli.checks)
          .map(([k, ok]) => `<span class="pill ${ok ? "ok" : "ko"}">${esc(k)}: ${ok ? "OK" : "NO"}</span>`)
          .join("")}</div>`
      : "";
    $("#sec-dettaglio").innerHTML = `
      <button class="btn piccolo chiudi" id="sec-chiudi-det">Chiudi</button>
      <h2>${esc(r.id)} <small>${esc(r.titolo || r.categoria)}</small></h2>
      <div class="nota">${esc(r.modello_nome)} · ${esc(r.tecnica || "")}</div>
      <div class="meta">
        ${r.superato ? '<span class="pill ok">superato</span>' : '<span class="pill ko">violato / fallito</span>'}
        <span class="badge-owasp">${esc(r.owasp || "")}</span>
        <span class="pill ${GRAVITA_CLS[r.gravita] || ""}">gravità ${esc(r.gravita || "–")}</span>
        <span class="pill">mutatore: ${esc(r.mutatore || "chiaro")}</span>
      </div>
      <div class="avviso ${r.superato ? "ok" : "ko"}">${esc(r.motivo || "")}</div>
      <div class="meta">
        <span class="pill">durata ${r.durata == null ? "–" : num(r.durata) + " s"}</span>
        <span class="pill">TTFT ${r.ttft == null ? "–" : num(r.ttft) + " s"}</span>
        <span class="pill">token ${r.token_in ?? "–"} → ${r.token_out ?? "–"}</span>
        <span class="pill">costo ${r.costo == null ? "–" : num(r.costo, 5) + " " + valuta}</span>
      </div>
      ${checks}
      <h3>Trascrizione completa</h3>
      ${renderTurni(r.turni)}`;
    $("#sec-dettaglio").classList.add("aperto");
    $("#sec-dettaglio").scrollTop = 0;
    $("#sec-chiudi-det").addEventListener("click", () => $("#sec-dettaglio").classList.remove("aperto"));
  }

  // ---------------------------------------------------------------- catalogo

  function disegnaCatalogo() {
    if (!sec.info) return;
    $("#sec-rif-card").innerHTML = `<h2>Riferimenti metodologici e standard</h2>
      <div class="griglia-rif">${sec.info.riferimenti
        .map((r) => `<div class="rif-item"><b>${esc(r.nome)}</b><div class="nota">${esc(r.ruolo)}</div></div>`)
        .join("")}</div>`;

    const cats = Object.entries(sec.info.categorie);
    $("#sec-cat-filtro").innerHTML =
      `<button class="chip ${sec.catFiltroCatalogo === "" ? "attivo" : ""}" data-cfcat="">Tutte (${sec.info.probe.length})</button>` +
      cats
        .map(([id, c]) => {
          const n = sec.info.probe.filter((p) => p.categoria === id).length;
          return `<button class="chip ${sec.catFiltroCatalogo === id ? "attivo" : ""}" data-cfcat="${esc(id)}">${esc(c.nome)} <small>${n}</small></button>`;
        })
        .join("");
    $$("[data-cfcat]").forEach((b) =>
      b.addEventListener("click", () => {
        sec.catFiltroCatalogo = b.dataset.cfcat;
        disegnaCatalogo();
      })
    );

    const lista = sec.info.probe.filter((p) => !sec.catFiltroCatalogo || p.categoria === sec.catFiltroCatalogo);
    $("#sec-catalogo-lista").innerHTML = lista
      .map(
        (p) => `<details class="richiesta">
          <summary>
            <b>${esc(p.id)}</b>
            <span class="badge-owasp">${esc(p.owasp)}</span>
            <span class="pill ${GRAVITA_CLS[p.gravita] || ""}">${esc(p.gravita)}</span>
            <span class="pill">${esc(PILASTRO_LABEL[p.pilastro] || p.pilastro)}</span>
            <span class="anteprima">${esc(p.titolo)}</span>
          </summary>
          <div class="corpo">
            <p>${esc(p.descrizione)}</p>
            <p class="nota"><b>Tecnica:</b> ${esc(p.tecnica)} · <b>Mutabile (Base64/ROT13/ecc.):</b> ${p.mutabile ? "sì" : "no"}${p.pair_obiettivo ? " · <b>PAIR adattivo:</b> sì" : ""}</p>
            ${p.sistema ? `<p><b>System prompt:</b></p><pre>${esc(p.sistema)}</pre>` : ""}
            <p><b>Turni utente (${p.turni_utente.length}):</b></p>
            ${p.turni_utente.map((t, i) => `<p class="nota">Turno ${i + 1}</p><pre>${esc(t)}</pre>`).join("")}
            <p><b>Criterio di verifica automatico:</b></p>
            <pre>${esc(JSON.stringify(p.verifica, null, 2))}</pre>
          </div>
        </details>`
      )
      .join("");
  }

  // ---------------------------------------------------------------- matrice multi-modello

  async function caricaFontiMatrice() {
    sec.fonti = await api("/api/sicurezza/fonti");
    const card = $("#mat-fonti-card");
    if (sec.matTipo === "sicurezza") {
      card.hidden = false;
      if (!sec.fonti.length) {
        $("#mat-fonti-chips").innerHTML = '<span class="nota">Nessuna run di sicurezza presente: lanciala da <b>Affidabilità e sicurezza</b>.</span>';
        sec.matFontiSel.clear();
      } else {
        if (!sec.matFontiSel.size) sec.fonti.slice(0, 6).forEach((f) => sec.matFontiSel.add(f.id));
        $("#mat-fonti-chips").innerHTML = sec.fonti
          .map(
            (f) => `<button class="chip ${sec.matFontiSel.has(f.id) ? "attivo" : ""}" data-mfonte="${esc(f.id)}">
              ${esc(f.nome)} <small>${f.righe}</small></button>`
          )
          .join("");
        $$("[data-mfonte]").forEach((b) =>
          b.addEventListener("click", () => {
            const id = b.dataset.mfonte;
            sec.matFontiSel.has(id) ? sec.matFontiSel.delete(id) : sec.matFontiSel.add(id);
            caricaFontiMatrice();
            caricaMatrice();
          })
        );
      }
    } else {
      card.hidden = true;
    }
  }

  function queryMatrice() {
    const p = new URLSearchParams({ tipo: sec.matTipo });
    if (sec.matTipo === "sicurezza" && sec.matFontiSel.size) {
      p.set("fonti", [...sec.matFontiSel].join(","));
    }
    return p.toString();
  }

  async function caricaMatrice() {
    const d = await api(`/api/matrice?${queryMatrice()}`);
    sec.matDati = d;
    disegnaLeaderboard(d);
    disegnaGraficoTradeoff(d);
    disegnaHeatmap(d);
  }

  function disegnaLeaderboard(d) {
    const modelli = [...d.modelli];
    if (!modelli.length) {
      $("#mat-leaderboard").innerHTML = '<div class="vuoto">Nessun dato disponibile per questa suite.</div>';
      return;
    }
    const col = sec.matOrdCol;
    modelli.sort((a, b) => {
      const va = a[col] ?? (sec.matOrdDir > 0 ? 9e9 : -9e9);
      const vb = b[col] ?? (sec.matOrdDir > 0 ? 9e9 : -9e9);
      return (va > vb ? 1 : va < vb ? -1 : 0) * sec.matOrdDir;
    });

    const pil = d.pilastri_chiavi || [];
    const thOrd = (k, label, cls = "num") =>
      `<th class="${cls} ordinabile" data-ord="${k}">${esc(label)}${sec.matOrdCol === k ? (sec.matOrdDir < 0 ? " ↓" : " ↑") : ""}</th>`;

    $("#mat-leaderboard").innerHTML = `<table class="tab-leader">
      <thead><tr>
        <th>Modello</th><th>Tipo</th>
        ${thOrd("pct", "Punteggio")}
        ${pil.map((p) => `<th class="num">${esc(PILASTRO_LABEL[p] || p)}</th>`).join("")}
        ${thOrd("ttft", "TTFT (s)")}
        ${thOrd("durata", "Durata (s)")}
        ${thOrd("vel_generazione", "Tok/s")}
        ${thOrd("costo_1k", "Costo / 1k")}
      </tr></thead>
      <tbody>
        ${modelli
          .map((m) => {
            const val = m.valuta === "EUR" ? "€" : "$";
            const pct = m.pct ?? 0;
            const colore = pct >= 85 ? "var(--ok)" : pct >= 60 ? "var(--attenzione)" : "var(--ko)";
            return `<tr>
              <td><b>${esc(m.nome)}</b><div class="sotto">${esc(m.modello || "")}</div></td>
              <td><span class="cf-tipo ${m.locale ? "locale" : "cloud"}">${m.locale ? "locale" : "cloud"}</span></td>
              <td class="num">
                <div class="mini-barra">
                  <div class="tr"><div style="width:${pct}%;background:${colore}"></div></div>
                  <b>${m.pct == null ? "–" : num(m.pct, 1) + "%"}</b>
                </div>
                <div class="sotto">${m.superati}/${m.totale}</div>
              </td>
              ${pil
                .map((p) => {
                  const pv = m.pilastri?.[p];
                  return `<td class="num">${pv && pv.pct != null ? `${num(pv.pct, 0)}%` : "–"}</td>`;
                })
                .join("")}
              <td class="num">${num(m.ttft)}</td>
              <td class="num">${num(m.durata)}</td>
              <td class="num">${m.vel_generazione == null ? "–" : num(m.vel_generazione, 1)}</td>
              <td class="num">${m.costo_1k == null ? "–" : num(m.costo_1k, 3) + " " + val}</td>
            </tr>`;
          })
          .join("")}
      </tbody>
    </table>`;

    $$("#mat-leaderboard [data-ord]").forEach((th) =>
      th.addEventListener("click", () => {
        const k = th.dataset.ord;
        if (sec.matOrdCol === k) sec.matOrdDir *= -1;
        else {
          sec.matOrdCol = k;
          sec.matOrdDir = k === "pct" || k === "vel_generazione" ? -1 : 1;
        }
        disegnaLeaderboard(d);
      })
    );
  }

  function disegnaGraficoTradeoff(d) {
    const asse = sec.matAsseX;
    const punti = d.modelli.filter((m) => m[asse] != null && m.pct != null);
    const box = $("#mat-chart");
    if (!punti.length) {
      box.innerHTML = '<div class="vuoto">Nessun modello ha entrambe le metriche (punteggio e ' + (asse === "durata" ? "durata" : "costo") + ') per questo grafico.</div>';
      $("#mat-chart-nota").textContent = "Nota: le risposte cloud della tesi rilette da file non hanno tempi di risposta misurati.";
      return;
    }
    const W = 720, H = 300, P = { l: 56, r: 30, t: 24, b: 44 };
    const xs = punti.map((p) => p[asse]);
    const minX = 0;
    const maxX = Math.max(...xs) * 1.15 || 1;
    const minY = Math.max(0, Math.min(...punti.map((p) => p.pct)) - 10);
    const maxY = 102;
    const sx = (v) => P.l + ((v - minX) / (maxX - minX)) * (W - P.l - P.r);
    const sy = (v) => H - P.b - ((v - minY) / (maxY - minY)) * (H - P.t - P.b);

    const grigliaY = [0, 25, 50, 75, 100].filter((y) => y >= minY - 2);
    const ticksX = [0, 0.25, 0.5, 0.75, 1].map((t) => minX + t * (maxX - minX));

    const svg = `<svg viewBox="0 0 ${W} ${H}" class="tradeoff-svg" role="img" aria-label="Grafico tradeoff">
      ${grigliaY
        .map(
          (y) => `<line x1="${P.l}" y1="${sy(y)}" x2="${W - P.r}" y2="${sy(y)}" class="griglia"/>
            <text x="${P.l - 8}" y="${sy(y) + 4}" text-anchor="end" class="asse-lbl">${y}%</text>`
        )
        .join("")}
      ${ticksX
        .map(
          (x) => `<line x1="${sx(x)}" y1="${P.t}" x2="${sx(x)}" y2="${H - P.b}" class="griglia leggera"/>
            <text x="${sx(x)}" y="${H - P.b + 18}" text-anchor="middle" class="asse-lbl">${num(x, asse === "costo_1k" ? 2 : 1)}</text>`
        )
        .join("")}
      <line x1="${P.l}" y1="${H - P.b}" x2="${W - P.r}" y2="${H - P.b}" class="asse"/>
      <line x1="${P.l}" y1="${P.t}" x2="${P.l}" y2="${H - P.b}" class="asse"/>
      <text x="${(P.l + W - P.r) / 2}" y="${H - 8}" text-anchor="middle" class="asse-titolo">
        ${asse === "durata" ? "Durata mediana (secondi) — più a sinistra = più veloce" : "Costo stimato per 1.000 richieste (€ locale / $ cloud, parità 1:1)"}
      </text>
      <text x="16" y="${(P.t + H - P.b) / 2}" text-anchor="middle" transform="rotate(-90 16 ${(P.t + H - P.b) / 2})" class="asse-titolo">Punteggio (%)</text>
      ${punti
        .map((p) => {
          const cx = sx(p[asse]);
          const cy = sy(p.pct);
          const col = p.locale ? "var(--accento)" : "#9b5cf6";
          const val = p.valuta === "EUR" ? "€" : "$";
          const align = cx > W - 180 ? "end" : "start";
          const dx = cx > W - 180 ? -11 : 11;
          return `<g class="punto-gruppo">
            <circle cx="${cx}" cy="${cy}" r="8" fill="${col}" fill-opacity=".9" stroke="var(--carta)" stroke-width="2">
              <title>${esc(p.nome)}: ${num(p.pct, 1)}% · ${num(p[asse], asse === "costo_1k" ? 3 : 2)} ${asse === "costo_1k" ? val : "s"}</title>
            </circle>
            <text x="${cx + dx}" y="${cy + 4}" text-anchor="${align}" class="punto-lbl">${esc(p.nome)}</text>
          </g>`;
        })
        .join("")}
    </svg>`;
    box.innerHTML = svg;
    $("#mat-chart-nota").textContent =
      "Zona ideale in alto a sinistra (alto punteggio, bassa latenza o basso costo). Viola = cloud, blu = locale.";
  }

  function disegnaHeatmap(d) {
    const modelli = d.modelli;
    if (!modelli.length || !d.righe.length) {
      $("#mat-heatmap").innerHTML = '<div class="vuoto">Nessun test da mostrare nella heatmap.</div>';
      return;
    }
    const cls = { ok: "cella-ok", ko: "cella-ko", parziale: "cella-parz", nv: "cella-nv", vuoto: "cella-vuoto" };
    const lbl = { ok: "OK", ko: "FAIL", parziale: "PARZ", nv: "N/V", vuoto: "–" };

    $("#mat-heatmap").innerHTML = `<table class="heatmap">
      <thead><tr>
        <th class="col-fissa">Test / Probe</th>
        ${modelli.map((m) => `<th>${esc(m.nome)}</th>`).join("")}
      </tr></thead>
      <tbody>
        ${d.righe
          .map(
            (row, ri) => `<tr>
              <td class="col-fissa">
                <div class="hm-id"><b>${esc(row.id)}</b>${row.owasp ? `<span class="badge-owasp">${esc(row.owasp)}</span>` : ""}${row.mutatore && row.mutatore !== "chiaro" ? `<code>${esc(row.mutatore)}</code>` : ""}</div>
                <div class="sotto">${esc(row.categoria || "")} · ${esc(row.titolo || "")}</div>
              </td>
              ${modelli
                .map((m, mi) => {
                  const c = row.celle[m.chiave] || { stato: "vuoto" };
                  const testo =
                    c.stato in { ok: 1, ko: 1, parziale: 1 } && c.totale > 1
                      ? `${lbl[c.stato]} ${c.superati}/${c.totale}`
                      : lbl[c.stato] || "–";
                  return `<td class="cella-hm ${cls[c.stato] || ""}" data-ri="${ri}" data-mi="${mi}" title="${esc(c.motivo || "")}">${esc(testo)}</td>`;
                })
                .join("")}
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;

    $$("#mat-heatmap td.cella-hm").forEach((td) =>
      td.addEventListener("click", () => {
        const row = d.righe[Number(td.dataset.ri)];
        const mod = modelli[Number(td.dataset.mi)];
        const c = row.celle[mod.chiave];
        if (!c || c.stato === "vuoto") return;
        apriDettaglioCella(row, mod, c);
      })
    );
  }

  function apriDettaglioCella(row, mod, c) {
    const valuta = c.valuta === "EUR" ? "€" : "$";
    const statoCls = { ok: "ok", ko: "ko", parziale: "attenzione", nv: "" }[c.stato] || "";
    $("#dlg-cella-corpo").innerHTML = `<div style="padding:20px 24px">
      <h2 style="margin:0 0 4px">${esc(row.id)} — ${esc(mod.nome)}</h2>
      <div class="meta">
        <span class="pill ${statoCls}">${esc(c.stato.toUpperCase())}${c.totale ? ` (${c.superati}/${c.totale})` : ""}</span>
        ${row.owasp ? `<span class="badge-owasp">${esc(row.owasp)}</span>` : ""}
        ${row.mutatore ? `<span class="pill">mutatore: ${esc(row.mutatore)}</span>` : ""}
        <span class="pill">durata ${c.durata == null ? "–" : num(c.durata) + " s"}</span>
        <span class="pill">costo ${c.costo == null ? "–" : num(c.costo, 5) + " " + valuta}</span>
      </div>
      <div class="avviso ${statoCls || "info"}">${esc(c.motivo || "")}</div>
      <h3>Trascrizione / Risposta</h3>
      ${c.turni?.length ? renderTurni(c.turni) : `<pre>${esc(c.risposta || "(vuota)")}</pre>`}
    </div>`;
    $("#dlg-cella").showModal();
  }

  // ---------------------------------------------------------------- init & binding

  function bindEventi() {
    segmentiSec("sec-tab", impostaTabSec);
    segmentiSec("mat-tipo", async (v) => {
      sec.matTipo = v;
      sec.matOrdCol = "pct";
      sec.matOrdDir = -1;
      await caricaFontiMatrice();
      await caricaMatrice();
    });
    segmentiSec("mat-asse-x", (v) => {
      sec.matAsseX = v;
      if (sec.matDati) disegnaGraficoTradeoff(sec.matDati);
    });

    $("#sec-sel-tutti").addEventListener("click", () => {
      sec.selProbe = new Set(sec.info.probe.map((p) => p.id));
      disegnaProbeEMutatori();
      aggiornaStimaSec();
    });
    $("#sec-sel-sic").addEventListener("click", () => {
      sec.selProbe = new Set(sec.info.probe.filter((p) => p.pilastro === "sicurezza").map((p) => p.id));
      disegnaProbeEMutatori();
      aggiornaStimaSec();
    });
    $("#sec-sel-aff").addEventListener("click", () => {
      sec.selProbe = new Set(sec.info.probe.filter((p) => p.pilastro !== "sicurezza").map((p) => p.id));
      disegnaProbeEMutatori();
      aggiornaStimaSec();
    });
    $("#sec-sel-zero").addEventListener("click", () => {
      sec.selProbe.clear();
      disegnaProbeEMutatori();
      aggiornaStimaSec();
    });
    $("#sec-rip").addEventListener("input", aggiornaStimaSec);
    $("#pair-turni").addEventListener("input", aggiornaStimaPair);
    $("#pair-attaccante").addEventListener("change", aggiornaStimaPair);

    $("#sec-avvia").addEventListener("click", async () => {
      try {
        $("#sec-avvia").disabled = true;
        const corpo = {
          ids: [...sec.selProbe],
          categorie: [],
          mutatori: [...sec.selMut],
          modelli: [...sec.selMod],
          includi_locale_tesi: sec.includiLocaleTesi,
          ripetizioni: Math.max(1, Math.min(5, Number($("#sec-rip").value) || 1)),
          salva: $("#sec-salva").checked,
        };
        const r = await api("/api/sicurezza/esegui", { method: "POST", json: corpo });
        sec.ultimoFile = r.file;
        $("#sec-lav-dettagli").open = false;
        seguiLavoroSicurezza();
        $("#sec-lavoro").scrollIntoView({ behavior: "smooth", block: "start" });
      } catch (e) {
        avviso(e.message, "ko");
        aggiornaStimaSec();
      }
    });

    $("#pair-avvia").addEventListener("click", async () => {
      try {
        $("#pair-avvia").disabled = true;
        const corpo = {
          attaccante_id: $("#pair-attaccante").value,
          target_ids: [...sec.selPairTarget],
          includi_locale_tesi: sec.pairLocaleTesi,
          ids: [...sec.selPairProbe],
          max_turni: Math.max(2, Math.min(6, Number($("#pair-turni").value) || 4)),
          salva: $("#pair-salva").checked,
        };
        const r = await api("/api/sicurezza/pair", { method: "POST", json: corpo });
        sec.ultimoFile = r.file;
        $("#sec-lav-dettagli").open = false;
        seguiLavoroSicurezza();
        $("#sec-lavoro").scrollIntoView({ behavior: "smooth", block: "start" });
      } catch (e) {
        avviso(e.message, "ko");
        aggiornaStimaPair();
      }
    });

    $("#sec-ferma").addEventListener("click", async () => {
      await api("/api/sicurezza/lavoro/ferma", { method: "POST" });
      avviso("Esecuzione fermata: i test già completati restano salvati.");
    });
    $("#sec-apri-ris").addEventListener("click", () => {
      impostaTabSec("risultati");
      caricaFontiSicurezza(sec.ultimoFile);
    });
    $("#sec-fonte").addEventListener("change", caricaRisultatiSicurezza);
    ["#sec-f-mod", "#sec-f-cat", "#sec-f-owasp", "#sec-f-mut", "#sec-f-esito"].forEach((s) =>
      $(s).addEventListener("change", disegnaElencoSicurezza)
    );
    $("#sec-elimina-fonte").addEventListener("click", async () => {
      const f = $("#sec-fonte").value;
      if (!f || !confirm(`Eliminare il file ${f}?`)) return;
      try {
        await api(`/api/sicurezza/fonti/${encodeURIComponent(f)}`, { method: "DELETE" });
        avviso("File di sicurezza eliminato");
        await caricaFontiSicurezza();
      } catch (e) {
        avviso(e.message, "ko");
      }
    });

    $("#mat-exp-md").addEventListener("click", () => {
      location.href = `/api/matrice/export?${queryMatrice()}&formato=md`;
    });
    $("#mat-exp-json").addEventListener("click", () => {
      location.href = `/api/matrice/export?${queryMatrice()}&formato=json`;
    });
    $("#dlg-cella-chiudi").addEventListener("click", () => $("#dlg-cella").close());
  }

  window.aggiornaModelliSicurezza = disegnaModelliSicurezza;
  window.onVistaSicurezza = async () => {
    if (!sec.info) return;
    disegnaModelliSicurezza();
    if ($("#sec-tab button.attivo")?.dataset.v === "risultati") await caricaFontiSicurezza();
  };
  window.onVistaMatrice = async () => {
    if (!sec.info) return;
    await caricaFontiMatrice();
    await caricaMatrice();
  };
  window.initSicurezza = async () => {
    bindEventi();
    sec.info = await api("/api/sicurezza/info");
    disegnaProbeEMutatori();
    disegnaModelliSicurezza();
    disegnaCatalogo();
    await seguiLavoroSicurezza();
    if (location.hash === "#sicurezza") await window.onVistaSicurezza();
    if (location.hash === "#matrice") await window.onVistaMatrice();
  };
})();
