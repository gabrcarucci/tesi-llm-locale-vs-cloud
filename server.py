"""Interfaccia web del banco di prova.

    pip install -r requirements.txt
    python server.py                 poi aprire http://127.0.0.1:8080

Permette di consultare richieste, risultati e tabelle della tesi e di lanciare
nuove esecuzioni. Le esecuzioni passano da main.py (stesso codice della riga di
comando) e scrivono in esecuzioni/, senza toccare i dati della tesi.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import importlib.util
import json
import os
import re
import statistics
import subprocess
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import main as avvio

QUI = Path(__file__).resolve().parent
ESECUZIONI = QUI / "esecuzioni"

FONTI_TESI = {
    "tesi-1": ("Tesi – prima serie", QUI / "risultati.jsonl"),
    "tesi-2": ("Tesi – seconda serie", QUI / "risultati_difficili.jsonl"),
}

app = FastAPI(title="LLM in locale e in cloud")


def leggi_json(nome):
    return json.loads((QUI / nome).read_text("utf-8"))


def leggi_jsonl(percorso: Path):
    if not percorso.exists():
        return []
    return [json.loads(r) for r in percorso.read_text("utf-8").splitlines() if r.strip()]


def richieste_per_id():
    out = {}
    for serie, s in avvio.SERIE.items():
        for v in leggi_json(s["richieste"])["richieste"]:
            out[v["id"]] = {**v, "serie": serie}
    return out


# ---------------------------------------------------------------- consultazione

@app.get("/api/info")
def info():
    serie = {}
    for n, s in avvio.SERIE.items():
        cfg = leggi_json(s["config"])
        serie[n] = {
            "richieste": leggi_json(s["richieste"])["richieste"],
            "configurazioni": [c["nome"] for c in cfg["configurazioni"]],
            "indirizzo_locale": avvio.indirizzo_locale(cfg),
        }
    return {"serie": serie, "richieste_demo": avvio.RICHIESTE_DEMO}


@app.get("/api/stato")
def stato(server: str | None = None):
    if server and not re.match(r"^https?://[\w.\-:\[\]]+/?$", server):
        raise HTTPException(400, "indirizzo non valido")
    url = avvio.indirizzo_locale(avvio.carica_config("1", server))
    ok, dettaglio = avvio.server_raggiungibile(url)
    return {
        "python": sys.version.split()[0],
        "librerie": {lib: importlib.util.find_spec(lib) is not None for lib in ("openai", "anthropic")},
        "server": {"url": url, "raggiungibile": ok, "modelli": dettaglio if ok else [],
                   "errore": None if ok else dettaglio},
        "chiave_anthropic": bool(os.environ.get("ANTHROPIC_API_KEY")),
    }


def file_di(fonte: str) -> Path:
    if fonte in FONTI_TESI:
        return FONTI_TESI[fonte][1]
    if not re.fullmatch(r"[\w\-]+\.jsonl", fonte):
        raise HTTPException(400, "fonte non valida")
    p = ESECUZIONI / fonte
    if not p.exists():
        raise HTTPException(404, "file non trovato")
    return p


@app.get("/api/fonti")
def fonti():
    out = [{"id": k, "nome": nome, "righe": len(leggi_jsonl(p))} for k, (nome, p) in FONTI_TESI.items()]
    if ESECUZIONI.exists():
        for p in sorted(ESECUZIONI.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True):
            quando = dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m %H:%M")
            out.append({"id": p.name, "nome": f"{p.name} ({quando})", "righe": len(leggi_jsonl(p))})
    return out


def riepilogo(righe):
    def med(xs):
        xs = [x for x in xs if x is not None]
        return statistics.median(xs) if xs else None

    per_conf = {}
    for r in righe:
        per_conf.setdefault(r["configurazione"], []).append(r)
    out = []
    for conf, rs in per_conf.items():
        valutate = [r for r in rs if "corretta" in r]
        out.append({
            "configurazione": conf, "esecuzioni": len(rs),
            "valutate": len(valutate), "corrette": sum(1 for r in valutate if r["corretta"]),
            "ttft": med([r.get("ttft") for r in rs]), "durata": med([r.get("durata") for r in rs]),
            "token_out": med([r.get("token_out") for r in rs]),
            "vel_generazione": med([r.get("vel_generazione") for r in rs]),
            "costo": med([r.get("costo") for r in rs]),
            "valuta": "EUR" if rs[0]["servizio"].startswith("locale") else "USD",
        })
    return out


@app.get("/api/risultati")
def risultati(fonte: str):
    righe = leggi_jsonl(file_di(fonte))
    return {"riepilogo": riepilogo(righe), "righe": righe}


@app.get("/api/richiesta/{rid}")
def richiesta(rid: str):
    v = richieste_per_id().get(rid)
    if not v:
        raise HTTPException(404, "richiesta non trovata")
    return v


def md_in_html(testo: str) -> str:
    """Quanto basta per le tabelle generate dagli script: titoli, tabelle, elenchi, paragrafi."""
    out, tabella, elenco = [], [], False

    def chiudi_tabella():
        if tabella:
            righe = [r for r in tabella if not re.fullmatch(r"\|[\s\-|:]+\|", r)]
            celle = [[html.escape(c.strip()) for c in r.strip("|").split("|")] for r in righe]
            corpo = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in celle[1:])
            out.append("<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in celle[0])
                       + f"</tr></thead><tbody>{corpo}</tbody></table>")
            tabella.clear()

    for riga in testo.splitlines():
        if riga.startswith("|"):
            tabella.append(riga)
            continue
        chiudi_tabella()
        if elenco and not riga.lstrip().startswith("- "):
            out.append("</ul>")
            elenco = False
        if not riga.strip():
            continue
        m = re.match(r"(#+)\s+(.*)", riga)
        if m:
            livello = min(len(m.group(1)) + 1, 4)
            out.append(f"<h{livello}>{html.escape(m.group(2))}</h{livello}>")
        elif riga.lstrip().startswith("- "):
            if not elenco:
                out.append("<ul>")
                elenco = True
            out.append(f"<li>{html.escape(riga.lstrip()[2:])}</li>")
        else:
            out.append(f"<p>{html.escape(riga)}</p>")
    chiudi_tabella()
    if elenco:
        out.append("</ul>")
    return "\n".join(out)


@app.get("/api/tabelle")
def tabelle(serie: str):
    if serie not in avvio.SERIE:
        raise HTTPException(400, "serie non valida")
    p = QUI / avvio.SERIE[serie]["tabelle"]
    return {"html": md_in_html(p.read_text("utf-8")) if p.exists() else "<p>Tabelle non ancora generate.</p>"}


@app.post("/api/tabelle")
def rigenera_tabelle():
    esito = subprocess.run([sys.executable, str(QUI / "main.py"), "tabelle"], cwd=QUI,
                           capture_output=True, text=True)
    if esito.returncode != 0:
        raise HTTPException(500, esito.stderr[-2000:])
    return {"ok": True}


# ---------------------------------------------------------------- esecuzioni

class Richiesta(BaseModel):
    serie: str = "1"
    ids: list[str] = []
    configurazioni: list[str] = []
    ripetizioni: int | None = None
    server: str | None = None
    cloud_api: bool = False


lavoro = {"stato": "fermo", "log": [], "file": None, "processo": None}
blocco = threading.Lock()


def segui(proc):
    for riga in proc.stdout:
        lavoro["log"].append(riga.rstrip())
    proc.wait()
    lavoro["stato"] = "completato" if proc.returncode == 0 else ("interrotto" if proc.returncode < 0 else "errore")
    lavoro["processo"] = None


@app.post("/api/esegui")
def esegui(r: Richiesta):
    if r.serie not in avvio.SERIE:
        raise HTTPException(400, "serie non valida")
    cfg = leggi_json(avvio.SERIE[r.serie]["config"])
    ids_validi = {v["id"] for v in leggi_json(avvio.SERIE[r.serie]["richieste"])["richieste"]}
    conf_valide = {c["nome"] for c in cfg["configurazioni"]}
    if set(r.ids) - ids_validi or set(r.configurazioni) - conf_valide:
        raise HTTPException(400, "richieste o configurazioni non presenti nella serie")
    if r.ripetizioni is not None and not 1 <= r.ripetizioni <= 10:
        raise HTTPException(400, "ripetizioni tra 1 e 10")
    if r.server and not re.match(r"^https?://[\w.\-:\[\]]+/?$", r.server):
        raise HTTPException(400, "indirizzo del server non valido")

    with blocco:
        if lavoro["stato"] == "in corso":
            raise HTTPException(409, "c'è già un'esecuzione in corso")
        ESECUZIONI.mkdir(exist_ok=True)
        nome = f"web_serie{r.serie}_{dt.datetime.now():%Y%m%d_%H%M%S}.jsonl"
        cmd = [sys.executable, "-u", str(QUI / "main.py"), "esegui", "--serie", r.serie,
               "--output", str(ESECUZIONI / nome)]
        for i in r.ids:
            cmd += ["--id", i]
        for c in r.configurazioni:
            cmd += ["--solo", c]
        if r.ripetizioni:
            cmd += ["--ripetizioni", str(r.ripetizioni)]
        if r.server:
            cmd += ["--server", r.server]
        if r.cloud_api:
            cmd.append("--cloud-api")
        proc = subprocess.Popen(cmd, cwd=QUI, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        lavoro.update(stato="in corso", log=[], file=nome, processo=proc)
        threading.Thread(target=segui, args=(proc,), daemon=True).start()
    return {"file": nome}


@app.get("/api/lavoro")
def stato_lavoro():
    return {"stato": lavoro["stato"], "log": lavoro["log"][-300:], "file": lavoro["file"]}


@app.post("/api/lavoro/ferma")
def ferma():
    proc = lavoro["processo"]
    if proc:
        proc.terminate()
    return {"ok": True}


# ---------------------------------------------------------------- pagina

app.mount("/static", StaticFiles(directory=QUI / "web"), name="static")


@app.get("/")
def pagina():
    return FileResponse(QUI / "web" / "index.html")


if __name__ == "__main__":
    import uvicorn
    ap = argparse.ArgumentParser(description="Interfaccia web del banco di prova")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--porta", type=int, default=8080)
    a = ap.parse_args()
    print(f"Apri http://{a.host}:{a.porta} nel browser (Ctrl+C per fermare)")
    uvicorn.run(app, host=a.host, port=a.porta, log_level="warning")
