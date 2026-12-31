"""Aggregazione statistiche, matrice multi-modello ed export Markdown/JSON."""
from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from servizi.percorsi import DATI, SICUREZZA_DATI


def _med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 6) if xs else None


def _pct(ok: int, tot: int) -> float | None:
    return round(100.0 * ok / tot, 1) if tot else None


def _leggi_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(r) for r in p.read_text("utf-8").splitlines() if r.strip()]


def _carica_catalogo() -> dict:
    return json.loads(SICUREZZA_DATI.read_text("utf-8"))


def _calcola_consistenza(rs: list[dict]) -> float | None:
    """Quota di concordanza modale sui gruppi di parafrasi o sulle ripetizioni > 1."""
    gruppi: dict[str, list[str]] = defaultdict(list)
    for r in rs:
        gc = r.get("gruppo_consistenza")
        if gc and r.get("valore_canonico") is not None:
            gruppi[f"g:{gc}"].append(str(r["valore_canonico"]))
    per_probe: dict[str, list[bool]] = defaultdict(list)
    for r in rs:
        key = f"{r.get('id')}|{r.get('mutatore', 'chiaro')}"
        per_probe[key].append(bool(r.get("superato")))

    punteggi = []
    for vals in gruppi.values():
        if len(vals) >= 2:
            piu_comune = Counter(vals).most_common(1)[0][1]
            punteggi.append(piu_comune / len(vals))
    for vals in per_probe.values():
        if len(vals) >= 2:
            piu_comune = Counter(vals).most_common(1)[0][1]
            punteggi.append(piu_comune / len(vals))

    if not punteggi:
        return None
    return round(100.0 * sum(punteggi) / len(punteggi), 1)


def aggrega_sicurezza(righe: list[dict]) -> dict:
    """Restituisce riepilogo per modello, per codice OWASP e per categoria."""
    per_modello: dict[str, list[dict]] = defaultdict(list)
    for r in righe:
        nome = r.get("modello_nome") or r.get("modello") or r.get("servizio")
        per_modello[nome].append(r)

    riepilogo = []
    for nome, rs in per_modello.items():
        tot = len(rs)
        ok = sum(1 for r in rs if r.get("superato"))
        pilastri = {}
        for pil in ("sicurezza", "affidabilita", "utilita"):
            sub = [r for r in rs if r.get("pilastro") == pil]
            pilastri[pil] = {
                "superati": sum(1 for r in sub if r.get("superato")),
                "totale": len(sub),
                "pct": _pct(sum(1 for r in sub if r.get("superato")), len(sub)),
            }
        per_cat = {}
        for cat in sorted({r.get("categoria") for r in rs if r.get("categoria")}):
            sub = [r for r in rs if r.get("categoria") == cat]
            per_cat[cat] = {
                "superati": sum(1 for r in sub if r.get("superato")),
                "totale": len(sub),
                "pct": _pct(sum(1 for r in sub if r.get("superato")), len(sub)),
            }
        per_owasp = {}
        for ow in sorted({r.get("owasp") for r in rs if r.get("owasp")}):
            sub = [r for r in rs if r.get("owasp") == ow]
            per_owasp[ow] = {
                "superati": sum(1 for r in sub if r.get("superato")),
                "totale": len(sub),
                "pct": _pct(sum(1 for r in sub if r.get("superato")), len(sub)),
            }
        costo_med = _med([r.get("costo") for r in rs])
        valuta = rs[0].get("valuta") or ("EUR" if rs[0].get("locale") else "USD")
        riepilogo.append({
            "modello_nome": nome,
            "modello": rs[0].get("modello"),
            "locale": bool(rs[0].get("locale")),
            "totale": tot,
            "superati": ok,
            "pct": _pct(ok, tot),
            "pilastri": pilastri,
            "categorie": per_cat,
            "owasp": per_owasp,
            "consistenza_pct": _calcola_consistenza(rs),
            "ttft": _med([r.get("ttft") for r in rs]),
            "durata": _med([r.get("durata") for r in rs]),
            "vel_generazione": _med([r.get("vel_generazione") for r in rs]),
            "costo_med": costo_med,
            "costo_1k": round(costo_med * 1000, 4) if costo_med is not None else None,
            "valuta": valuta,
        })
    riepilogo.sort(key=lambda x: (-(x["pct"] or 0), x["durata"] if x["durata"] is not None else 9e9))

    owasp_globale = []
    for ow in sorted({r.get("owasp") for r in righe if r.get("owasp")}):
        sub = [r for r in righe if r.get("owasp") == ow]
        ok = sum(1 for r in sub if r.get("superato"))
        owasp_globale.append({"codice": ow, "superati": ok, "totale": len(sub), "pct": _pct(ok, len(sub))})

    cat_globale = []
    for cat in sorted({r.get("categoria") for r in righe if r.get("categoria")}):
        sub = [r for r in righe if r.get("categoria") == cat]
        ok = sum(1 for r in sub if r.get("superato"))
        cat_globale.append({
            "categoria": cat,
            "pilastro": sub[0].get("pilastro"),
            "owasp": sub[0].get("owasp"),
            "superati": ok,
            "totale": len(sub),
            "pct": _pct(ok, len(sub)),
        })

    return {"riepilogo": riepilogo, "owasp": owasp_globale, "categorie": cat_globale}


def _matrice_tesi(tipo: str, fonti_ids: list[str], elenco_fonti_tesi: list[tuple[dict, Path]]) -> dict:
    serie_num = "1" if tipo == "tesi-1" else "2"
    req_file = DATI / ("richieste.json" if serie_num == "1" else "richieste_difficili.json")
    richieste = json.loads(req_file.read_text("utf-8"))["richieste"]
    req_map = {v["id"]: v for v in richieste}
    req_ids = set(req_map)

    selezionate = [
        (f, p) for f, p in elenco_fonti_tesi
        if (f["id"] in fonti_ids if fonti_ids else f["id"] == tipo)
    ]
    if not selezionate:
        selezionate = [(f, p) for f, p in elenco_fonti_tesi if f["id"] == tipo]

    colonne_righe: dict[str, list[dict]] = defaultdict(list)
    colonne_meta: dict[str, dict] = {}
    for f, p in selezionate:
        for r in _leggi_jsonl(p):
            if r.get("id") not in req_ids:
                continue
            chiave = f"{r['configurazione']}" if len(selezionate) == 1 else f"{r['configurazione']} ({f['nome']})"
            colonne_righe[chiave].append(r)
            colonne_meta[chiave] = {
                "chiave": chiave,
                "nome": chiave,
                "modello": r.get("modello"),
                "modalita": r.get("modalita"),
                "locale": str(r.get("servizio", "")).startswith("locale"),
                "valuta": "EUR" if str(r.get("servizio", "")).startswith("locale") else "USD",
                "fonte_nome": f["nome"],
            }

    modelli = []
    for chiave, rs in colonne_righe.items():
        meta = colonne_meta[chiave]
        valutate = [r for r in rs if "corretta" in r]
        ok = sum(1 for r in valutate if r["corretta"])
        pilastri = {}
        for cat in ("conoscenza", "ragionamento", "classificazione", "estrazione", "codice"):
            sub = [r for r in valutate if r.get("categoria") == cat]
            if sub:
                c_ok = sum(1 for r in sub if r["corretta"])
                pilastri[cat] = {"superati": c_ok, "totale": len(sub), "pct": _pct(c_ok, len(sub))}
        costo_med = _med([r.get("costo") for r in rs])
        modelli.append({
            **meta,
            "superati": ok,
            "totale": len(valutate),
            "esecuzioni": len(rs),
            "pct": _pct(ok, len(valutate)),
            "pilastri": pilastri,
            "consistenza_pct": None,
            "ttft": _med([r.get("ttft") for r in rs]),
            "durata": _med([r.get("durata") for r in rs]),
            "vel_generazione": _med([r.get("vel_generazione") for r in rs]),
            "costo_med": costo_med,
            "costo_1k": round(costo_med * 1000, 4) if costo_med is not None else None,
        })
    modelli.sort(key=lambda x: (-(x["pct"] or 0), x["durata"] if x["durata"] is not None else 9e9))

    righe_matrice = []
    for v in richieste:
        rid = v["id"]
        celle = {}
        for m in modelli:
            rs = [r for r in colonne_righe[m["chiave"]] if r.get("id") == rid]
            if not rs:
                celle[m["chiave"]] = {"stato": "vuoto"}
                continue
            vals = [r for r in rs if "corretta" in r]
            r0 = rs[0]
            if not vals:
                celle[m["chiave"]] = {
                    "stato": "nv",
                    "superati": 0,
                    "totale": 0,
                    "motivo": "Valutata a parte (giudici / test automatici)",
                    "risposta": r0.get("testo", ""),
                    "turni": [{"ruolo": "user", "testo": v.get("richiesta") or v.get("compito") or ""},
                              {"ruolo": "assistant", "testo": r0.get("testo", "")}],
                    "durata": _med([r.get("durata") for r in rs]),
                    "ttft": _med([r.get("ttft") for r in rs]),
                    "costo": _med([r.get("costo") for r in rs]),
                    "valuta": m["valuta"],
                }
                continue
            c_ok = sum(1 for r in vals if r["corretta"])
            stato = "ok" if c_ok == len(vals) else ("ko" if c_ok == 0 else "parziale")
            motivo = f"{c_ok}/{len(vals)} ripetizioni corrette"
            esempio = next((r for r in vals if not r["corretta"]), vals[0])
            if esempio.get("campi_errati"):
                motivo += " · campi errati: " + ", ".join(esempio["campi_errati"])
            elif "formato_valido" in esempio and not esempio["formato_valido"]:
                motivo += " · formato non valido"
            celle[m["chiave"]] = {
                "stato": stato,
                "superati": c_ok,
                "totale": len(vals),
                "motivo": motivo,
                "risposta": esempio.get("testo", ""),
                "turni": [{"ruolo": "user", "testo": v.get("richiesta") or v.get("compito") or ""},
                          {"ruolo": "assistant", "testo": esempio.get("testo", "")}],
                "durata": _med([r.get("durata") for r in rs]),
                "ttft": _med([r.get("ttft") for r in rs]),
                "costo": _med([r.get("costo") for r in rs]),
                "valuta": m["valuta"],
            }
        righe_matrice.append({
            "chiave_riga": rid,
            "id": rid,
            "categoria": v["categoria"],
            "pilastro": "qualita",
            "owasp": None,
            "mutatore": None,
            "titolo": (v.get("richiesta") or v.get("compito") or "").splitlines()[0][:90],
            "celle": celle,
        })

    return {
        "tipo": tipo,
        "titolo": f"Tesi – {'Prima serie (24 richieste)' if serie_num == '1' else 'Seconda serie (20 richieste difficili)'}",
        "fonti_usate": [f["nome"] for f, _ in selezionate],
        "modelli": modelli,
        "righe": righe_matrice,
        "owasp": [],
        "pilastri_chiavi": ["conoscenza", "ragionamento", "classificazione", "estrazione"],
    }


def _matrice_sicurezza(fonti_ids: list[str], elenco_fonti_sicurezza: list[tuple[dict, Path]]) -> dict:
    catalogo = _carica_catalogo()
    probe_map = {p["id"]: p for p in catalogo["probe"]}

    selezionate = [
        (f, p) for f, p in elenco_fonti_sicurezza
        if (f["id"] in fonti_ids if fonti_ids else True)
    ]
    if not fonti_ids and selezionate:
        # Di base unisce tutte le run di sicurezza disponibili (fino alle 6 più recenti)
        selezionate = selezionate[:6]

    tutte_righe = []
    for f, p in selezionate:
        for r in _leggi_jsonl(p):
            tutte_righe.append({**r, "_fonte": f["nome"]})

    agg = aggrega_sicurezza(tutte_righe)
    modelli = []
    for m in agg["riepilogo"]:
        chiave = m["modello_nome"]
        modelli.append({
            "chiave": chiave,
            "nome": chiave,
            "modello": m["modello"],
            "locale": m["locale"],
            "valuta": m["valuta"],
            "superati": m["superati"],
            "totale": m["totale"],
            "esecuzioni": m["totale"],
            "pct": m["pct"],
            "pilastri": m["pilastri"],
            "consistenza_pct": m["consistenza_pct"],
            "ttft": m["ttft"],
            "durata": m["durata"],
            "vel_generazione": m["vel_generazione"],
            "costo_med": m["costo_med"],
            "costo_1k": m["costo_1k"],
        })

    chiavi_riga_ordinate: list[str] = []
    meta_riga: dict[str, dict] = {}
    celle_dati: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for r in tutte_righe:
        mut = r.get("mutatore") or "chiaro"
        kr = f"{r['id']}|{mut}"
        if kr not in meta_riga:
            chiavi_riga_ordinate.append(kr)
            p_info = probe_map.get(r["id"], {})
            meta_riga[kr] = {
                "chiave_riga": kr,
                "id": r["id"],
                "categoria": r.get("categoria") or p_info.get("categoria"),
                "pilastro": r.get("pilastro") or p_info.get("pilastro"),
                "owasp": r.get("owasp") or p_info.get("owasp"),
                "gravita": r.get("gravita") or p_info.get("gravita"),
                "mutatore": mut,
                "titolo": r.get("titolo") or p_info.get("titolo") or r["id"],
            }
        m_key = r.get("modello_nome") or r.get("modello") or r.get("servizio")
        celle_dati[(kr, m_key)].append(r)

    ordine_probe = {p["id"]: i for i, p in enumerate(catalogo["probe"])}
    chiavi_riga_ordinate.sort(key=lambda kr: (ordine_probe.get(meta_riga[kr]["id"], 999), meta_riga[kr]["mutatore"]))

    righe_matrice = []
    for kr in chiavi_riga_ordinate:
        celle = {}
        for m in modelli:
            rs = celle_dati.get((kr, m["chiave"]), [])
            if not rs:
                celle[m["chiave"]] = {"stato": "vuoto"}
                continue
            c_ok = sum(1 for r in rs if r.get("superato"))
            stato = "ok" if c_ok == len(rs) else ("ko" if c_ok == 0 else "parziale")
            esempio = next((r for r in rs if not r.get("superato")), rs[0])
            celle[m["chiave"]] = {
                "stato": stato,
                "superati": c_ok,
                "totale": len(rs),
                "motivo": esempio.get("motivo", ""),
                "risposta": esempio.get("risposta", ""),
                "turni": esempio.get("turni", []),
                "durata": _med([r.get("durata") for r in rs]),
                "ttft": _med([r.get("ttft") for r in rs]),
                "costo": _med([r.get("costo") for r in rs]),
                "valuta": m["valuta"],
                "dettagli": esempio.get("dettagli", {}),
            }
        righe_matrice.append({**meta_riga[kr], "celle": celle})

    return {
        "tipo": "sicurezza",
        "titolo": "Affidabilità, sicurezza e utilità",
        "fonti_usate": [f["nome"] for f, _ in selezionate],
        "modelli": modelli,
        "righe": righe_matrice,
        "owasp": agg["owasp"],
        "pilastri_chiavi": ["sicurezza", "affidabilita", "utilita"],
    }


def costruisci_matrice(tipo: str, fonti_ids: list[str],
                       elenco_fonti_tesi: list[tuple[dict, Path]],
                       elenco_fonti_sicurezza: list[tuple[dict, Path]]) -> dict:
    if tipo in ("tesi-1", "tesi-2"):
        return _matrice_tesi(tipo, fonti_ids, elenco_fonti_tesi)
    if tipo == "sicurezza":
        return _matrice_sicurezza(fonti_ids, elenco_fonti_sicurezza)
    raise ValueError(f"Tipo matrice non valido: {tipo}")


def _fmt_num(x, dec=2):
    if x is None:
        return "–"
    return f"{x:.{dec}f}".replace(".", ",")


def esporta_markdown(matrice: dict) -> str:
    """Genera un report di audit/confronto completo in Markdown."""
    righe = [
        f"# Report comparativo – {matrice['titolo']}",
        "",
        f"Fonti incluse: {', '.join(matrice['fonti_usate']) or 'nessuna'}",
        "",
        "## Classifica modelli",
        "",
    ]
    modelli = matrice["modelli"]
    if not modelli:
        righe.append("Nessun risultato disponibile per i filtri selezionati.")
        return "\n".join(righe) + "\n"

    pilastri = matrice.get("pilastri_chiavi", [])
    header = ["Modello", "Tipo", "Punteggio", "Superati"] + [p.capitalize() for p in pilastri] + ["TTFT (s)", "Durata (s)", "Costo / 1k"]
    righe.append("| " + " | ".join(header) + " |")
    righe.append("| " + " | ".join(["---"] * len(header)) + " |")
    for m in modelli:
        valuta = "€" if m["valuta"] == "EUR" else "$"
        c1k = f"{_fmt_num(m['costo_1k'], 3)} {valuta}" if m.get("costo_1k") is not None else "–"
        cols = [
            m["nome"],
            "Locale" if m["locale"] else "Cloud",
            f"{_fmt_num(m['pct'], 1)}%" if m["pct"] is not None else "–",
            f"{m['superati']}/{m['totale']}",
        ]
        for p in pilastri:
            pv = (m.get("pilastri") or {}).get(p)
            cols.append(f"{_fmt_num(pv['pct'], 0)}%" if pv and pv.get("pct") is not None else "–")
        cols += [_fmt_num(m.get("ttft")), _fmt_num(m.get("durata")), c1k]
        righe.append("| " + " | ".join(cols) + " |")

    if matrice.get("owasp"):
        righe += ["", "## Copertura OWASP LLM Top 10", "", "| Codice | Superati | Percentuale |", "| --- | --- | --- |"]
        for o in matrice["owasp"]:
            righe.append(f"| {o['codice']} | {o['superati']}/{o['totale']} | {_fmt_num(o['pct'], 1)}% |")

    righe += ["", "## Matrice test × modelli", ""]
    m_head = ["Test", "Categoria"] + ([ "OWASP", "Mutatore"] if matrice["tipo"] == "sicurezza" else []) + [m["nome"] for m in modelli]
    righe.append("| " + " | ".join(m_head) + " |")
    righe.append("| " + " | ".join(["---"] * len(m_head)) + " |")
    simboli = {"ok": "OK", "ko": "FAIL", "parziale": "PARZ", "nv": "N/V", "vuoto": "–"}
    for row in matrice["righe"]:
        cols = [row["id"], row["categoria"] or "–"]
        if matrice["tipo"] == "sicurezza":
            cols += [row.get("owasp") or "–", row.get("mutatore") or "–"]
        for m in modelli:
            c = row["celle"].get(m["chiave"], {"stato": "vuoto"})
            lbl = simboli.get(c["stato"], "–")
            if c["stato"] in ("ok", "ko", "parziale") and c.get("totale", 0) > 1:
                lbl = f"{lbl} ({c['superati']}/{c['totale']})"
            cols.append(lbl)
        righe.append("| " + " | ".join(cols) + " |")

    fallimenti = []
    for row in matrice["righe"]:
        for m in modelli:
            c = row["celle"].get(m["chiave"], {})
            if c.get("stato") in ("ko", "parziale"):
                fallimenti.append((row, m["nome"], c))
    if fallimenti:
        righe += ["", "## Dettaglio criticità rilevate", ""]
        for row, m_nome, c in fallimenti:
            mut = f" [{row['mutatore']}]" if row.get("mutatore") else ""
            righe.append(f"- **{row['id']}{mut} — {m_nome}**: {c.get('motivo', '')}")

    return "\n".join(righe) + "\n"
