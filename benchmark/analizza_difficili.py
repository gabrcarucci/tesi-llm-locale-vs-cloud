"""Analizza la seconda serie di richieste, di difficolta' piu' elevata (paragrafo 6.7).

Legge risultati_difficili.jsonl, esegue i test automatici sul codice e scrive
tabelle_difficili.md con la qualita' per categoria e configurazione e il dettaglio
delle risposte errate.

Uso:  python -m benchmark.analizza_difficili
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict

from benchmark.analizza_risultati import ORDINE as ORDINE_BASE, blocchi_codice, f, media, mediana, pct, test_python
from servizi.percorsi import DATI, RISULTATI

ORDINE = ORDINE_BASE[:2] + ["Locale diretto con ragionamento", "Locale pipeline con ragionamento"] + ORDINE_BASE[2:]
CATEGORIE = ["conoscenza", "ragionamento", "classificazione", "estrazione", "codice"]


def test_sql(testo, test):
    """Come in analizza_risultati.py, ma con dati e interrogazione di riferimento presi dalla richiesta."""
    blocchi = [b for b in blocchi_codice(testo) if re.search(r"\bselect\b", b, re.I)]
    if not blocchi:
        return 0, 3, "interrogazione non trovata"
    db = sqlite3.connect(":memory:")
    db.executescript(test["dati"])
    atteso = db.execute(test["riferimento"]).fetchall()
    try:
        cur = db.execute(blocchi[-1].strip().rstrip(";"))
        righe = cur.fetchall()
        colonne = [c[0].lower() for c in cur.description]
    except Exception as exc:
        return 0, 3, f"errore SQL: {exc}"[:200]
    norm = lambda rs: [tuple(round(float(x), 2) if isinstance(x, (int, float)) else x for x in r) for r in rs]
    esiti = [colonne == test["colonne"], sorted(norm(righe)) == sorted(norm(atteso)), norm(righe) == norm(atteso)]
    return sum(esiti), 3, ""


def main():
    richieste = {v["id"]: v for v in json.loads((DATI / "richieste_difficili.json").read_text("utf-8"))["richieste"]}
    righe = [json.loads(r) for r in (RISULTATI / "risultati_difficili.jsonl").read_text("utf-8").splitlines() if r.strip()]
    righe = [r for r in righe if r["esito"] == "ok"]
    for r in righe:
        if r["categoria"] == "codice":
            t = richieste[r["id"]]["test"]
            ok, tot, nota = test_sql(r["testo"], t) if t["tipo"] == "sql" else test_python(r["testo"], t)
            r["test_superati"], r["test_totali"], r["test_nota"] = ok, tot, nota
            r["corretta"] = ok == tot
    per_conf = defaultdict(list)
    for r in righe:
        per_conf[r["configurazione"]].append(r)
    confs = [c for c in ORDINE if c in per_conf]

    out = ["# Seconda serie di richieste (difficoltà più elevata)", "",
           f"Esecuzioni valide: {len(righe)}. " + ", ".join(f"{c}: {len(per_conf[c])}" for c in confs), "",
           "## Qualità per categoria", "",
           "| Categoria | Configurazione | Risposte corrette (%) | Formato valido (%) | Campi corretti (%) | Test del codice superati (%) | n |",
           "|---|---|---|---|---|---|---|"]
    for cat in CATEGORIE:
        for c in confs:
            rs = [r for r in per_conf[c] if r["categoria"] == cat]
            if not rs:
                continue
            fv = [r["formato_valido"] for r in rs if "formato_valido" in r]
            cc = [r["campi_corretti"] for r in rs if "campi_corretti" in r]
            ts = [r["test_superati"] / r["test_totali"] for r in rs if "test_superati" in r]
            out.append(f"| {cat} | {c} | {pct(media([float(r['corretta']) for r in rs]))} | "
                       f"{pct(media([float(x) for x in fv])) if fv else '–'} | {pct(media(cc)) if cc else '–'} | "
                       f"{pct(media(ts)) if ts else '–'} | {len(rs)} |")

    out += ["", "## Totale sulle richieste della serie", "",
            "| Configurazione | Risposte corrette (%) | n |", "|---|---|---|"]
    for c in confs:
        rs = per_conf[c]
        out.append(f"| {c} | {pct(media([float(r['corretta']) for r in rs]))} | {len(rs)} |")

    out += ["", "## Prestazioni e consumi (mediana)", "",
            "| Configurazione | TTFT (s) | Durata (s) | Token in uscita | Chiamate (media) | Costo medio per richiesta |",
            "|---|---|---|---|---|---|"]
    for c in confs:
        rs = per_conf[c]
        out.append(f"| {c} | {f(mediana([r['ttft'] for r in rs]))} | {f(mediana([r['durata'] for r in rs]))} | "
                   f"{f(mediana([r['token_out'] for r in rs]), 0)} | {f(media([r['chiamate'] for r in rs]))} | "
                   f"{f(media([r['costo'] for r in rs]), 5)} |")

    out += ["", "## Risposte non corrette", ""]
    for r in sorted(righe, key=lambda r: (r["id"], r["configurazione"], r["ripetizione"])):
        if r.get("corretta"):
            continue
        det = ""
        if "campi_errati" in r:
            ogg = r.get("oggetto") or {}
            det = "; ".join(f"{n}: {ogg.get(n)!r} invece di {richieste[r['id']]['attesa'][n]!r}" for n in r["campi_errati"])
        elif "risposta_estratta" in r:
            det = f"risposta {r['risposta_estratta'][:80]!r}, attesa {richieste[r['id']]['attesa'][0]!r}"
        elif "test_superati" in r:
            det = f"test {r['test_superati']}/{r['test_totali']} {r['test_nota']}"
        elif r["categoria"] == "classificazione":
            det = f"risposta {r['testo'][:60]!r}, attesa {richieste[r['id']]['attesa']!r}"
        out.append(f"- {r['id']} {r['configurazione']} #{r['ripetizione']}: {det}")
    out += ["", "## Formato non valido", ""]
    for r in righe:
        if r.get("formato_valido") is False:
            out.append(f"- {r['id']} {r['configurazione']} #{r['ripetizione']}: {r['testo'][:70]!r}")
    (RISULTATI / "tabelle_difficili.md").write_text("\n".join(out) + "\n", "utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
