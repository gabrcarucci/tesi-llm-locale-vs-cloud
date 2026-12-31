"""Analizza i risultati del benchmark e produce le tabelle del Capitolo 6.

Passi:
  1. esegue i test automatici sul codice prodotto (categoria «codice»);
  2. prepara il foglio per la valutazione alla cieca di riassunti e codice
     (valutazione_cieca.csv, con ordine casuale e configurazione nascosta;
     la corrispondenza e' in chiave_valutazione.json);
  3. se esiste valutazioni.csv (colonne: codice, valutatore, punteggio) ne calcola
     le medie per configurazione;
  4. scrive tabelle.md con le Tabelle 6.4-6.7 e alcuni dati di dettaglio.

Uso:  python -m benchmark.analizza_risultati
"""
from __future__ import annotations

import csv
import json
import random
import re
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from servizi.percorsi import CONFIG, DATI, RISULTATI
ORDINE = ["Locale diretto", "Locale pipeline", "Cloud diretto", "Cloud pipeline"]
CATEGORIE = ["conoscenza", "ragionamento", "classificazione", "estrazione", "riassunto", "codice"]


# --------------------------------------------------------------------------- utilita'
def mediana(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def p95(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = 0.95 * (len(xs) - 1)  # interpolazione lineare
    i = int(k)
    return xs[i] if i + 1 >= len(xs) else xs[i] + (xs[i + 1] - xs[i]) * (k - i)


def media(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def f(x, dec=2, suff=""):
    if x is None:
        return "n.d."
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".") + suff


def pct(x):
    return "–" if x is None else f(100 * x, 0)


# --------------------------------------------------------------------------- test del codice
def blocchi_codice(testo):
    return re.findall(r"```[a-zA-Z0-9_+-]*\s*\n(.*?)```", testo, re.S)


def codice_python(testo, funzione):
    blocchi = [b for b in blocchi_codice(testo) if f"def {funzione}" in b]
    return blocchi[-1] if blocchi else None


ESECUTORE = r"""
import json, sys
spec = json.load(open(sys.argv[1], encoding="utf-8"))
ns = {}
exec(open(sys.argv[2], encoding="utf-8").read(), ns)
fn = ns[spec["funzione"]]
def norm(x):
    if isinstance(x, (list, tuple)):
        return [norm(y) for y in x]
    if isinstance(x, float) and x.is_integer():
        return x
    return x
esiti = []
for args, atteso in spec["casi"]:
    try:
        if not isinstance(args, list):  # funzione con un solo argomento non lista (es. una stringa)
            args = [args]
        args = [[tuple(t) for t in a] if spec["funzione"] == "fondi_intervalli" else a for a in args]
        r = fn(*args)
        esiti.append(norm(r) == norm(atteso))
    except Exception:
        esiti.append(False)
print(json.dumps(esiti))
"""


def test_python(testo, test):
    sorgente = codice_python(testo, test["funzione"])
    if sorgente is None:
        return 0, len(test["casi"]), "codice non trovato"
    # si eliminano eventuali esempi d'uso a livello di modulo che stampano o chiedono input
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "spec.json").write_text(json.dumps(test), "utf-8")
        (p / "codice.py").write_text(sorgente, "utf-8")
        (p / "esegui.py").write_text(ESECUTORE, "utf-8")
        try:
            out = subprocess.run([sys.executable, "-I", str(p / "esegui.py"), str(p / "spec.json"),
                                  str(p / "codice.py")], capture_output=True, text=True, timeout=10, cwd=d)
            esiti = json.loads(out.stdout.strip().splitlines()[-1])
        except Exception as exc:
            return 0, len(test["casi"]), f"errore di esecuzione: {exc!r}"[:200]
    return sum(esiti), len(esiti), ""


# Dati di prova per COD-3: il risultato atteso si ottiene con un'interrogazione di riferimento.
DATI_SQL = """
CREATE TABLE clienti (id INTEGER PRIMARY KEY, nome TEXT, citta TEXT);
CREATE TABLE ordini (id INTEGER PRIMARY KEY, cliente_id INTEGER, data TEXT, importo REAL);
INSERT INTO clienti VALUES (1,'Rossi','Milano'),(2,'Bianchi','Roma'),(3,'Verdi','Milano'),
  (4,'Neri','Torino'),(5,'Gialli','Napoli'),(6,'Blu','Roma');
INSERT INTO ordini VALUES
  (1,1,'2025-01-10',600),(2,3,'2025-03-02',700),(3,1,'2024-12-31',5000),(4,2,'2025-06-15',400),
  (5,6,'2025-07-01',300),(6,2,'2026-01-03',2000),(7,4,'2025-02-20',1200),(8,4,'2025-11-30',50),
  (9,5,'2025-05-05',999),(10,5,'2025-05-06',1),(11,3,'2025-12-31',100),(12,6,'2025-08-08',350);
"""
SQL_RIFERIMENTO = """
SELECT c.citta, COUNT(o.id) AS numero_ordini, SUM(o.importo) AS totale
FROM clienti c JOIN ordini o ON o.cliente_id = c.id
WHERE o.data BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY c.citta HAVING SUM(o.importo) > 1000 ORDER BY totale DESC
"""


def test_sql(testo):
    blocchi = [b for b in blocchi_codice(testo) if re.search(r"\bselect\b", b, re.I)]
    if not blocchi:
        return 0, 3, "interrogazione non trovata"
    db = sqlite3.connect(":memory:")
    db.executescript(DATI_SQL)
    atteso = db.execute(SQL_RIFERIMENTO).fetchall()
    try:
        cur = db.execute(blocchi[-1].strip().rstrip(";"))
        righe = cur.fetchall()
        colonne = [c[0].lower() for c in cur.description]
    except Exception as exc:
        return 0, 3, f"errore SQL: {exc}"[:200]
    norm = lambda rs: [tuple(round(float(x), 2) if isinstance(x, (int, float)) else x for x in r) for r in rs]
    esiti = [colonne == ["citta", "numero_ordini", "totale"],          # nomi delle colonne
             sorted(norm(righe)) == sorted(norm(atteso)),               # contenuto
             norm(righe) == norm(atteso)]                               # ordinamento
    return sum(esiti), 3, ""


def test_codice(v, testo):
    t = v["test"]
    return test_sql(testo) if t["tipo"] == "sql" else test_python(testo, t)


# --------------------------------------------------------------------------- main
def main():
    richieste = {v["id"]: v for v in json.loads((DATI / "richieste.json").read_text("utf-8"))["richieste"]}
    cfg = json.loads((CONFIG / "config.json").read_text("utf-8"))
    righe = [json.loads(r) for r in (RISULTATI / cfg["file_risultati"]).read_text("utf-8").splitlines() if r.strip()]
    righe = [r for r in righe if r["esito"] == "ok"]
    per_conf = defaultdict(list)
    for r in righe:
        per_conf[r["configurazione"]].append(r)
    confs = [c for c in ORDINE if c in per_conf]

    # 1. test del codice
    for r in righe:
        if r["categoria"] == "codice":
            ok, tot, nota = test_codice(richieste[r["id"]], r["testo"])
            r["test_superati"], r["test_totali"], r["test_nota"] = ok, tot, nota

    # 2. foglio per la valutazione alla cieca
    aperte = [r for r in righe if r["categoria"] in ("riassunto", "codice")]
    rnd = random.Random(2026)
    rnd.shuffle(aperte)
    chiave, foglio = {}, []
    for i, r in enumerate(aperte, 1):
        cod = f"R{i:03d}"
        chiave[cod] = {"configurazione": r["configurazione"], "id": r["id"], "ripetizione": r["ripetizione"]}
        v = richieste[r["id"]]
        foglio.append({
            "codice": cod, "categoria": r["categoria"], "richiesta": r["id"],
            "compito": v.get("compito") or v.get("richiesta"),
            "testo_originale": v.get("testo", ""),
            "criteri": v.get("criteri", "Correttezza funzionale e aderenza alla richiesta"),
            "test_automatici": (f"{r['test_superati']}/{r['test_totali']} superati" + (f" ({r['test_nota']})" if r['test_nota'] else ""))
            if r["categoria"] == "codice" else "",
            "risposta": r["testo"], "punteggio": "",
        })
    foglio.sort(key=lambda x: x["codice"])
    with (RISULTATI / "valutazione_cieca.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(foglio[0].keys()) if foglio else ["codice"])
        w.writeheader()
        w.writerows(foglio)
    (RISULTATI / "chiave_valutazione.json").write_text(json.dumps(chiave, ensure_ascii=False, indent=1), "utf-8")

    # 3. punteggi della valutazione (media tra valutatori per ciascuna risposta)
    punteggi, valutatori = {}, set()
    pv = RISULTATI / "valutazioni.csv"
    if pv.exists():
        acc = defaultdict(list)
        with pv.open(encoding="utf-8") as fh:
            for x in csv.DictReader(fh):
                if x.get("punteggio"):
                    acc[x["codice"]].append(float(x["punteggio"]))
                    valutatori.add(x.get("valutatore", ""))
        punteggi = {c: statistics.mean(v) for c, v in acc.items()}
    per_valutatore = defaultdict(lambda: defaultdict(list))
    if pv.exists():
        with pv.open(encoding="utf-8") as fh:
            for x in csv.DictReader(fh):
                if x.get("punteggio") and x["codice"] in chiave:
                    k = chiave[x["codice"]]
                    cat = richieste[k["id"]]["categoria"]
                    per_valutatore[(x.get("valutatore", ""), cat)][k["configurazione"]].append(float(x["punteggio"]))

    # 4. tabelle
    out = ["# Tabelle del Capitolo 6", "",
           f"Esecuzioni valide: {len(righe)}. "
           + ", ".join(f"{c}: {len(per_conf[c])}" for c in confs), ""]

    out += ["## Tabella 6.4 – Prestazioni per configurazione (mediana delle esecuzioni)", "",
            "| Configurazione | TTFT (s) | Durata (s) | Durata p95 (s) | Token/s generazione | Token/s complessivi | Chiamate (media) |",
            "|---|---|---|---|---|---|---|"]
    for c in confs:
        rs = per_conf[c]
        out.append(f"| {c} | {f(mediana([r['ttft'] for r in rs]))} | {f(mediana([r['durata'] for r in rs]))} | "
                   f"{f(p95([r['durata'] for r in rs]))} | {f(mediana([r['vel_generazione'] for r in rs]), 1)} | "
                   f"{f(mediana([r['vel_complessiva'] for r in rs]), 1)} | {f(media([r['chiamate'] for r in rs]))} |")

    out += ["", "### Dettaglio: durata mediana (s) e token in uscita mediani per categoria", "",
            "| Configurazione | " + " | ".join(CATEGORIE) + " |", "|---|" + "---|" * len(CATEGORIE)]
    for c in confs:
        cel = []
        for cat in CATEGORIE:
            rs = [r for r in per_conf[c] if r["categoria"] == cat]
            cel.append("–" if not rs else f"{f(mediana([r['durata'] for r in rs]))} s / {f(mediana([r['token_out'] for r in rs]), 0)} tok")
        out.append(f"| {c} | " + " | ".join(cel) + " |")

    out += ["", "### Dettaglio: TTFT", ""]
    for c in confs:
        t = [r["ttft"] for r in per_conf[c] if r["ttft"] is not None]
        if t:
            out.append(f"- {c}: mediana {f(mediana(t))} s, p95 {f(p95(t))} s, min {f(min(t))} s, max {f(max(t))} s")

    out += ["", "## Tabella 6.5 – Qualità nelle categorie a valutazione automatica", "",
            "| Categoria | Configurazione | Risposte corrette (%) | Formato valido (%) | Campi corretti (%) | n |",
            "|---|---|---|---|---|---|"]
    for cat in ["conoscenza", "ragionamento", "classificazione", "estrazione"]:
        for c in confs:
            rs = [r for r in per_conf[c] if r["categoria"] == cat]
            if not rs:
                continue
            fv = media([float(r["formato_valido"]) for r in rs]) if "formato_valido" in rs[0] else None
            cc = media([r["campi_corretti"] for r in rs]) if cat == "estrazione" else None
            out.append(f"| {cat.capitalize()} | {c} | {pct(media([float(r['corretta']) for r in rs]))} | {pct(fv)} | {pct(cc)} | {len(rs)} |")

    out += ["", "### Dettaglio errori (categorie automatiche)", ""]
    for c in confs:
        for r in per_conf[c]:
            if r["categoria"] in ("conoscenza", "ragionamento", "classificazione", "estrazione"):
                difetti = []
                if not r.get("corretta"):
                    difetti.append("errata" + (f" (campi: {', '.join(r['campi_errati'])})" if r.get("campi_errati") else "")
                                   + (f" (estratta: {r['risposta_estratta']!r})" if "risposta_estratta" in r else ""))
                if r.get("formato_valido") is False:
                    difetti.append("formato non valido")
                if difetti:
                    out.append(f"- {c} {r['id']} #{r['ripetizione']}: {'; '.join(difetti)}")

    out += ["", "### Pipeline: tentativi necessari", ""]
    for c in confs:
        if "pipeline" in c:
            n = defaultdict(int)
            for r in per_conf[c]:
                n[r["chiamate"]] += 1
            out.append(f"- {c}: " + ", ".join(f"{k} chiamat{'a' if k == 1 else 'e'}: {v}" for k, v in sorted(n.items())))

    out += ["", "## Test automatici sul codice", "",
            "| Configurazione | " + " | ".join(f"COD-{i}" for i in range(1, 5)) + " | Test superati (%) |", "|---|---|---|---|---|---|"]
    for c in confs:
        rs = [r for r in per_conf[c] if r["categoria"] == "codice"]
        if not rs:
            continue
        cel = []
        for i in range(1, 5):
            x = [r for r in rs if r["id"] == f"COD-{i}"]
            cel.append(", ".join(f"{r['test_superati']}/{r['test_totali']}" for r in x) or "–")
        tot = sum(r["test_superati"] for r in rs) / sum(r["test_totali"] for r in rs)
        out.append(f"| {c} | " + " | ".join(cel) + f" | {pct(tot)} |")
        for r in rs:
            if r["test_nota"]:
                out.append(f"  - {r['id']} #{r['ripetizione']}: {r['test_nota']}")

    out += ["", "## Tabella 6.6 – Punteggi medi della valutazione (scala 1-5)", ""]
    if punteggi:
        out += [f"Valutatori: {', '.join(sorted(valutatori))}; per ogni risposta si usa la media dei valutatori.", "",
                "| Categoria | " + " | ".join(c for c in confs if "diretto" in c) + " |", "|---|---|---|"]
        for cat in ("riassunto", "codice"):
            cel = []
            for c in confs:
                if "diretto" not in c:
                    continue
                xs = [punteggi[k] for k, d in chiave.items() if k in punteggi and d["configurazione"] == c
                      and richieste[d["id"]]["categoria"] == cat]
                cel.append(f(media(xs), 1))
            out.append(f"| {cat.capitalize()} | " + " | ".join(cel) + " |")
        out += ["", "### Dettaglio per valutatore", ""]
        for (val, cat), d in sorted(per_valutatore.items()):
            out.append(f"- {val}, {cat}: " + ", ".join(f"{c} {f(media(x), 2)}" for c, x in d.items()))
        out += ["", "### Dettaglio per richiesta (media)", ""]
        for rid in sorted({d["id"] for d in chiave.values()}):
            parti = []
            for c in confs:
                xs = [punteggi[k] for k, d in chiave.items() if k in punteggi and d["id"] == rid and d["configurazione"] == c]
                if xs:
                    parti.append(f"{c} {f(media(xs), 2)}")
            out.append(f"- {rid}: " + ", ".join(parti))
    else:
        out.append("(nessun file valutazioni.csv: compilare valutazione_cieca.csv)")

    out += ["", "## Tabella 6.7 – Consumo di token e costo per richiesta", "",
            "| Configurazione | Token in ingresso (media) | Token in uscita (media) | Costo medio per richiesta | Costo per 1.000 richieste |",
            "|---|---|---|---|---|"]
    costi = {}
    for c in confs:
        rs = per_conf[c]
        cm = media([r["costo"] for r in rs])
        costi[c] = cm
        val = "€" if c.startswith("Locale") else "$"
        out.append(f"| {c} | {f(media([r['token_in'] for r in rs]), 0)} | {f(media([r['token_out'] for r in rs]), 0)} | "
                   f"{f(cm, 5)} {val} | {f(cm * 1000 if cm else None, 2)} {val} |")
    out.append("")
    out.append("Nota: le configurazioni cloud sono confrontate solo sulle richieste effettivamente eseguite; "
               "le configurazioni pipeline comprendono solo classificazione ed estrazione.")

    # confronto a parita' di richieste (stesse categorie) e volume di pareggio
    out += ["", "## Elementi per il volume di pareggio", ""]
    loc = per_conf.get("Locale diretto", [])
    if loc:
        tin = sum(r["token_in"] for r in loc)
        tout = sum(r["token_out"] for r in loc)
        dur = sum(r["durata"] for r in loc)
        gen = mediana([r["vel_generazione"] for r in loc])
        out.append(f"- Locale diretto: rapporto token ingresso/uscita = {f(tin / tout)}; "
                   f"token in uscita per secondo di elaborazione (sequenziale) = {f(tout / dur, 1)}; "
                   f"velocità di generazione mediana = {f(gen, 1)} token/s")
        out.append(f"- Capacità mensile (730 h, una richiesta alla volta): {f(tout / dur * 730 * 3600 / 1e6, 1)} milioni di token in uscita; "
                   f"{f(730 * 3600 / (dur / len(loc)), 0)} richieste")
        out.append(f"- Token totali (ingresso+uscita) per secondo di elaborazione: {f((tin + tout) / dur, 1)}")
    for c in ("Cloud diretto", "Cloud pipeline"):
        rs = per_conf.get(c, [])
        if rs:
            tin = sum(r["token_in"] for r in rs)
            tout = sum(r["token_out"] for r in rs)
            p = (tin * 4 + tout * 20) / (tin + tout)
            out.append(f"- {c}: rapporto ingresso/uscita = {f(tin / tout)}; prezzo medio ponderato = {f(p)} $ per milione di token; "
                       f"V* = 133 / p = {f(133 / p, 1)} milioni di token/mese; "
                       f"richieste di pareggio = {f(133 / costi[c], 0)} al mese")
    for c in ("Locale diretto", "Locale pipeline"):
        if c in costi and costi[c]:
            out.append(f"- {c}: costo per richiesta a pieno utilizzo = {f(costi[c], 6)} €")

    (RISULTATI / "tabelle.md").write_text("\n".join(out) + "\n", "utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
