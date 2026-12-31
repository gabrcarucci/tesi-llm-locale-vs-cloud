"""Interfaccia web del banco di prova.

    pip install -r requirements.txt
    python server.py                 poi aprire http://127.0.0.1:8080

Permette di consultare richieste, risultati e tabelle della tesi, di configurare
chiavi API e modelli (LLM locale, OpenAI, Anthropic, Gemini, OpenRouter, ...)
e di lanciare nuove esecuzioni. Le esecuzioni passano da main.py (stesso codice
della riga di comando) e non vengono salvate: i risultati stanno in una cartella
temporanea, consultabile dalla pagina finche' il server resta acceso e cancellata
alla chiusura. I dati della tesi non vengono mai toccati.
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import datetime as dt
import html
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import main as avvio
from servizi import ambiente  # carica .env (indirizzi e chiavi API)
from servizi import impostazioni as imp
from servizi.percorsi import CONFIG, DATI, ESECUZIONI, RADICE, RISULTATI, STATICI


# Le esecuzioni lanciate dalla pagina non vengono salvate: finiscono qui e
# spariscono quando il server si ferma.
PROVVISORIE = Path(tempfile.mkdtemp(prefix="banco_web_"))
atexit.register(shutil.rmtree, PROVVISORIE, True)

FONTI_TESI = {
    "tesi-1": ("Tesi – prima serie", RISULTATI / "risultati.jsonl"),
    "tesi-2": ("Tesi – seconda serie", RISULTATI / "risultati_difficili.jsonl"),
}



@contextlib.asynccontextmanager
async def ciclo_di_vita(_app):
    yield
    # alla chiusura (Ctrl+C o kill) si ferma l'esecuzione in corso e i risultati
    # non salvati vengono cancellati
    if lavoro["processo"]:
        lavoro["processo"].terminate()
    shutil.rmtree(PROVVISORIE, ignore_errors=True)


app = FastAPI(title="LLM in locale e in cloud", lifespan=ciclo_di_vita)

# Con il server in ascolto solo su questa macchina si accettano soltanto richieste
# indirizzate a localhost (contro il DNS rebinding). Le richieste che modificano
# qualcosa devono avere l'intestazione X-Banco, che una pagina di un altro sito
# non puo' aggiungere senza un permesso CORS che qui non viene concesso.
HOST_CONSENTITI: set[str] | None = {"127.0.0.1", "localhost", "::1"}


@app.middleware("http")
async def protezione(request: Request, call_next):
    host = (request.headers.get("host") or "").strip()
    host = host[1:host.find("]")] if host.startswith("[") else host.split(":")[0]
    if HOST_CONSENTITI is not None and host not in HOST_CONSENTITI:
        return JSONResponse({"detail": "host non consentito"}, status_code=403)
    if request.method not in ("GET", "HEAD") and request.headers.get("x-banco") != "1":
        return JSONResponse({"detail": "richiesta non consentita"}, status_code=403)
    risposta = await call_next(request)
    if request.url.path.startswith("/static/"):
        risposta.headers["Cache-Control"] = "no-cache"  # dopo un aggiornamento la pagina si ricarica giusta
    return risposta


def leggi_json(percorso: Path):
    return json.loads(percorso.read_text("utf-8"))


def leggi_jsonl(percorso: Path):
    if not percorso.exists():
        return []
    return [json.loads(r) for r in percorso.read_text("utf-8").splitlines() if r.strip()]


def richieste_per_id():
    out = {}
    for serie, s in avvio.SERIE.items():
        for v in leggi_json(DATI / s["richieste"])["richieste"]:
            out[v["id"]] = {**v, "serie": serie}
    return out


def nomi_tesi() -> set[str]:
    return {c["nome"] for s in avvio.SERIE.values() for c in leggi_json(CONFIG / s["config"])["configurazioni"]}


def errore(exc: Exception) -> str:
    """Messaggio leggibile dalle eccezioni delle librerie dei fornitori."""
    msg = getattr(exc, "message", None) or str(exc) or exc.__class__.__name__
    codice = getattr(exc, "status_code", None)
    if codice == 401:
        return "chiave API non valida o scaduta (401)"
    if codice == 403:
        return "accesso negato dal fornitore (403): " + msg[:200]
    if codice == 404:
        return "risorsa o modello non trovato (404): " + msg[:200]
    if "Connection" in exc.__class__.__name__ or "connect" in msg.lower():
        return "impossibile collegarsi al server: controlla l'indirizzo e che sia avviato"
    if "Timeout" in exc.__class__.__name__:
        return "il server non ha risposto in tempo"
    return msg[:300]


# ---------------------------------------------------------------- consultazione

@app.get("/api/info")
def info():
    serie = {}
    for n, s in avvio.SERIE.items():
        cfg = leggi_json(CONFIG / s["config"])
        confs = []
        for c in cfg["configurazioni"]:
            sv = cfg["servizi"][c["servizio"]]
            confs.append({
                "nome": c["nome"], "modalita": c["modalita"], "servizio": c["servizio"],
                "modello": sv["modello"], "locale": sv["tipo"] == "openai", "replay": sv["tipo"] == "replay",
                "ripetizioni": sv.get("ripetizioni", cfg["ripetizioni"]),
            })
        serie[n] = {"richieste": leggi_json(DATI / s["richieste"])["richieste"], "configurazioni": confs,
                    "ripetizioni": cfg["ripetizioni"]}
    return {"serie": serie, "richieste_demo": avvio.RICHIESTE_DEMO}


@app.get("/api/stato")
def stato():
    url = imp.base_url("locale") or "http://localhost:8000/v1"
    ok, dettaglio = avvio.server_raggiungibile(url, imp.chiave("locale")[0])
    modello_tesi = leggi_json(CONFIG / "config.json")["servizi"]["locale"]["modello"]
    return {
        "python": sys.version.split()[0],
        "librerie": {lib: importlib.util.find_spec(lib) is not None for lib in ("openai", "anthropic")},
        "server": {"url": url, "raggiungibile": ok, "modelli": dettaglio if ok else [],
                   "errore": None if ok else dettaglio,
                   "modello_tesi": modello_tesi, "ha_modello_tesi": ok and modello_tesi in dettaglio},
    }


def file_di(fonte: str) -> Path:
    if fonte in FONTI_TESI:
        return FONTI_TESI[fonte][1]
    if not re.fullmatch(r"[\w\-]+\.jsonl", fonte):
        raise HTTPException(400, "fonte non valida")
    for cartella in (PROVVISORIE, ESECUZIONI):
        p = cartella / fonte
        if p.exists():
            return p
    raise HTTPException(404, "file non trovato")


def etichetta(p: Path) -> str:
    m = re.fullmatch(r"web_serie(\d)_(\d{8})_(\d{6})", p.stem)
    if m:
        d = dt.datetime.strptime(m.group(2) + m.group(3), "%Y%m%d%H%M%S")
        return f"Esecuzione del {d:%d/%m %H:%M} – serie {m.group(1)}"
    return p.name


def elenco_fonti() -> list[tuple[dict, Path]]:
    """Tutti i file di risultati: tesi, esecuzioni di questa sessione, esecuzioni salvate."""
    out = [({"id": k, "nome": nome, "tesi": True, "provvisoria": False}, p) for k, (nome, p) in FONTI_TESI.items()]
    for cartella, provvisoria in ((PROVVISORIE, True), (ESECUZIONI, False)):
        if cartella.exists():
            for p in sorted(cartella.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True):
                out.append(({"id": p.name, "nome": etichetta(p), "tesi": False, "provvisoria": provvisoria}, p))
    return out


@app.get("/api/fonti")
def fonti():
    return [{**f, "righe": len(leggi_jsonl(p))} for f, p in elenco_fonti()]


@app.get("/api/confronto/{rid}")
def confronto(rid: str):
    """Tutte le risposte a una richiesta, raggruppate per file e configurazione."""
    v = richieste_per_id().get(rid)
    if not v:
        raise HTTPException(404, "richiesta non trovata")
    gruppi = []
    for f, p in elenco_fonti():
        per_conf: dict[str, list] = {}
        for r in leggi_jsonl(p):
            if r.get("id") == rid:
                per_conf.setdefault(r["configurazione"], []).append(r)
        for conf, righe in per_conf.items():
            righe.sort(key=lambda r: r.get("ripetizione", 0))
            gruppi.append({
                "chiave": f"{f['id']}|{conf}", "fonte": f["id"], "fonte_nome": f["nome"],
                "tesi": f["tesi"], "provvisoria": f["provvisoria"], "configurazione": conf,
                "modello": righe[0].get("modello"), "modalita": righe[0].get("modalita"),
                "locale": str(righe[0].get("servizio", "")).startswith("locale"), "risposte": righe,
            })
    return {"richiesta": v, "gruppi": gruppi}


@app.delete("/api/fonti/{fonte}")
def elimina_fonte(fonte: str):
    if fonte in FONTI_TESI:
        raise HTTPException(400, "i risultati della tesi non si possono eliminare")
    p = file_di(fonte)
    if lavoro["stato"] == "in corso" and lavoro["file"] == p.name:
        raise HTTPException(409, "esecuzione ancora in corso")
    p.unlink()
    p.with_suffix(".config.json").unlink(missing_ok=True)
    return {"ok": True}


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
            "configurazione": conf, "modello": rs[0].get("modello"), "modalita": rs[0].get("modalita"),
            "esecuzioni": len(rs), "valutate": len(valutate),
            "corrette": sum(1 for r in valutate if r["corretta"]),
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
            out.append('<div class="tabella"><table><thead><tr>' + "".join(f"<th>{c}</th>" for c in celle[0])
                       + f"</tr></thead><tbody>{corpo}</tbody></table></div>")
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
    p = RISULTATI / avvio.SERIE[serie]["tabelle"]
    return {"html": md_in_html(p.read_text("utf-8")) if p.exists() else "<p>Tabelle non ancora generate.</p>"}


@app.post("/api/tabelle")
def rigenera_tabelle():
    esito = subprocess.run([sys.executable, str(RADICE / "main.py"), "tabelle"], cwd=RADICE,
                           capture_output=True, text=True)
    if esito.returncode != 0:
        raise HTTPException(500, esito.stderr[-2000:])
    return {"ok": True}


# ---------------------------------------------------------------- fornitori e chiavi

class Fornitore(BaseModel):
    api_key: str | None = None
    base_url: str | None = None
    rimuovi_chiave: bool = False


@app.get("/api/fornitori")
def fornitori():
    return imp.stato_fornitori()


@app.put("/api/fornitori/{fid}")
def aggiorna_fornitore(fid: str, f: Fornitore):
    try:
        imp.aggiorna_fornitore(fid, f.api_key, f.base_url, f.rimuovi_chiave)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return next(x for x in imp.stato_fornitori() if x["id"] == fid)


@app.get("/api/fornitori/{fid}/modelli")
def modelli_fornitore(fid: str):
    if fid not in imp.FORNITORI:
        raise HTTPException(404, "fornitore sconosciuto")
    if not imp.pronto(fid):
        raise HTTPException(400, "configura prima la chiave o l'indirizzo")
    try:
        return {"modelli": imp.elenca_modelli_fornitore(fid)}
    except Exception as exc:
        raise HTTPException(502, errore(exc))


@app.post("/api/connessioni/test")
def test_connessioni():
    """Prova tutti i fornitori configurati (locale compreso) e misura il tempo di risposta."""
    from concurrent.futures import ThreadPoolExecutor

    def prova(f):
        fid = f["id"]
        if not f["pronto"]:
            return {"id": fid, "nome": f["nome"], "locale": f["locale"], "stato": "non_configurato"}
        t0 = time.perf_counter()
        try:
            n = len(imp.elenca_modelli_fornitore(fid))
            return {"id": fid, "nome": f["nome"], "locale": f["locale"], "stato": "ok", "modelli": n,
                    "url": f["base_url"], "durata": round(time.perf_counter() - t0, 2)}
        except Exception as exc:
            return {"id": fid, "nome": f["nome"], "locale": f["locale"], "stato": "errore",
                    "url": f["base_url"], "errore": errore(exc), "durata": round(time.perf_counter() - t0, 2)}

    elenco = imp.stato_fornitori()
    with ThreadPoolExecutor(max_workers=8) as ex:
        return {"risultati": list(ex.map(prova, elenco))}


# ---------------------------------------------------------------- modelli dell'utente

class Modello(BaseModel):
    nome: str
    fornitore: str
    modello: str
    temperatura: float | None = 0
    max_token: int | None = 2048
    thinking: bool | None = None
    prezzo_ingresso: float | None = None
    prezzo_uscita: float | None = None
    costo_orario_eur: float | None = None


def con_fornitore(m):
    f = imp.FORNITORI[m["fornitore"]]
    return {**m, "nome_fornitore": f["nome"], "locale": f.get("locale", False), "pronto": imp.pronto(m["fornitore"])}


@app.get("/api/modelli")
def modelli():
    return [con_fornitore(m) for m in imp.leggi()["modelli"]]


@app.post("/api/modelli")
def crea_modello(m: Modello):
    try:
        return con_fornitore(imp.salva_modello(m.model_dump(), nomi_tesi()))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.put("/api/modelli/{mid}")
def modifica_modello(mid: str, m: Modello):
    try:
        return con_fornitore(imp.salva_modello(m.model_dump(), nomi_tesi(), mid))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except KeyError:
        raise HTTPException(404, "modello non trovato")


@app.delete("/api/modelli/{mid}")
def elimina_modello(mid: str):
    try:
        imp.elimina_modello(mid)
    except KeyError:
        raise HTTPException(404, "modello non trovato")
    return {"ok": True}


@app.post("/api/modelli/prova")
def prova_modello(m: Modello):
    """Una richiesta brevissima per verificare chiave, indirizzo e nome del modello."""
    from benchmark.esegui_benchmark import crea_servizio
    try:
        dati = imp.valida_modello(m.model_dump(), set(), [])
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if not imp.pronto(dati["fornitore"]):
        raise HTTPException(400, "configura prima la chiave o l'indirizzo del fornitore")
    s = imp.servizio_di({**dati, "id": "prova"}, con_chiave=True)
    s["timeout"] = 60
    try:
        r = crea_servizio(s).genera(None, [{"role": "user", "content":
                                            "Rispondi soltanto con la parola: pronto"}])
    except Exception as exc:
        raise HTTPException(502, errore(exc))
    return {"testo": r.testo.strip()[:500], "durata": r.durata, "ttft": r.ttft,
            "token_in": r.token_in, "token_out": r.token_out}


# ---------------------------------------------------------------- esecuzioni

class Richiesta(BaseModel):
    serie: str = "1"
    ids: list[str] = []
    configurazioni: list[str] = []      # configurazioni della tesi
    modelli: list[str] = []             # id dei modelli aggiunti dall'utente
    modalita: list[str] = ["diretta"]   # per i modelli dell'utente
    ripetizioni: int | None = None
    cloud_api: bool = False


lavoro = {"stato": "fermo", "log": [], "file": None, "processo": None, "inizio": None, "fine": None}
blocco = threading.Lock()


def segui(proc):
    for riga in proc.stdout:
        lavoro["log"].append(riga.rstrip())
    proc.wait()
    lavoro["stato"] = "completato" if proc.returncode == 0 else ("interrotto" if proc.returncode < 0 else "errore")
    lavoro["processo"] = None
    lavoro["fine"] = time.time()


def componi_config(r: Richiesta) -> dict:
    """Configurazione dell'esecuzione: quelle della tesi scelte piu' i modelli dell'utente.

    Il file non contiene chiavi: i servizi indicano solo il nome della variabile
    d'ambiente, che il processo di test riceve da ambiente_con_chiavi().
    """
    cfg = avvio.carica_config(r.serie, imp.base_url("locale") or None, r.cloud_api)
    cfg["configurazioni"] = [c for c in cfg["configurazioni"] if c["nome"] in r.configurazioni]
    for s in cfg["servizi"].values():
        if s["tipo"] == "openai":  # server locale della tesi, con l'eventuale chiave del server
            s.update(locale=True, api_key_env=imp.FORNITORI["locale"]["env"])
    dati = imp.leggi()
    per_id = {m["id"]: m for m in dati["modelli"]}
    for mid in r.modelli:
        m = per_id[mid]
        nome = imp.nome_servizio(m)
        cfg["servizi"][nome] = {**imp.servizio_di(m, dati=dati), "ripetizioni": 1}
        for mod in r.modalita:
            suffisso = "diretto" if mod == "diretta" else "pipeline"
            cfg["configurazioni"].append({"nome": f"{m['nome']} {suffisso}", "servizio": nome, "modalita": mod})
    return cfg


@app.post("/api/esegui")
def esegui(r: Richiesta):
    if r.serie not in avvio.SERIE:
        raise HTTPException(400, "serie non valida")
    cfg_tesi = leggi_json(CONFIG / avvio.SERIE[r.serie]["config"])
    ids_validi = {v["id"] for v in leggi_json(DATI / avvio.SERIE[r.serie]["richieste"])["richieste"]}
    conf_valide = {c["nome"] for c in cfg_tesi["configurazioni"]}
    modelli_validi = {m["id"] for m in imp.leggi()["modelli"]}
    if set(r.ids) - ids_validi or set(r.configurazioni) - conf_valide:
        raise HTTPException(400, "richieste o configurazioni non presenti nella serie")
    if set(r.modelli) - modelli_validi:
        raise HTTPException(400, "modello non trovato: ricarica la pagina")
    if not set(r.modalita) <= {"diretta", "pipeline"} or (r.modelli and not r.modalita):
        raise HTTPException(400, "scegli almeno una modalità per i tuoi modelli")
    if not r.configurazioni and not r.modelli:
        raise HTTPException(400, "scegli almeno una configurazione o un modello")
    if r.ripetizioni is not None and not 1 <= r.ripetizioni <= 10:
        raise HTTPException(400, "ripetizioni tra 1 e 10")
    if r.cloud_api and not imp.chiave("anthropic")[0]:
        raise HTTPException(400, "per le API vere di Anthropic serve la chiave: aggiungila in Modelli e chiavi")

    with blocco:
        if lavoro["stato"] == "in corso":
            raise HTTPException(409, "c'è già un'esecuzione in corso")
        base = f"web_serie{r.serie}_{dt.datetime.now():%Y%m%d_%H%M%S}"
        file_cfg = PROVVISORIE / f"{base}.config.json"
        file_cfg.write_text(json.dumps(componi_config(r), ensure_ascii=False, indent=2), "utf-8")
        cmd = [sys.executable, "-u", str(RADICE / "main.py"), "esegui", "--serie", r.serie,
               "--config", str(file_cfg), "--output", str(PROVVISORIE / f"{base}.jsonl")]
        for i in r.ids:
            cmd += ["--id", i]
        if r.ripetizioni:
            cmd += ["--ripetizioni", str(r.ripetizioni)]
        proc = subprocess.Popen(cmd, cwd=RADICE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=imp.ambiente_con_chiavi())
        lavoro.update(stato="in corso", log=[], file=f"{base}.jsonl", processo=proc,
                      inizio=time.time(), fine=None)
        threading.Thread(target=segui, args=(proc,), daemon=True).start()
    return {"file": lavoro["file"]}


@app.get("/api/lavoro")
def stato_lavoro():
    log = lavoro["log"]
    totale = next((int(m.group(1)) for x in log if (m := re.match(r"Esecuzioni previste: (\d+)", x))), None)
    fatte = sum(1 for x in log if re.search(r" #\d+ .*chiamate=\d+$", x) or re.match(r"  \S.*#\d+: ", x))
    fine = lavoro["fine"] or time.time()
    return {"stato": lavoro["stato"], "log": log[-400:], "file": lavoro["file"], "totale": totale,
            "fatte": fatte, "corrette": sum(1 for x in log if re.search(r" #\d+ OK ", x)),
            "errate": sum(1 for x in log if re.search(r" #\d+ NO ", x)),
            "secondi": round(fine - lavoro["inizio"]) if lavoro["inizio"] else None}


@app.post("/api/lavoro/ferma")
def ferma():
    proc = lavoro["processo"]
    if proc:
        proc.terminate()
    return {"ok": True}


# ---------------------------------------------------------------- pagina

app.mount("/static", StaticFiles(directory=STATICI), name="static")


@app.get("/")
def pagina():
    return FileResponse(STATICI / "index.html", headers={"Cache-Control": "no-cache"})


def avvia():
    global HOST_CONSENTITI
    import uvicorn
    ap = argparse.ArgumentParser(description="Interfaccia web del banco di prova")
    ap.add_argument("--host", default=os.environ.get("WEB_HOST") or "127.0.0.1")
    ap.add_argument("--porta", type=int, default=int(os.environ.get("WEB_PORTA") or 8080))
    a = ap.parse_args()
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        HOST_CONSENTITI = None
        print("Attenzione: la pagina è raggiungibile da altri computer della rete, che potranno "
              "usare le chiavi API salvate e avviare esecuzioni.")
    print(f"Apri http://{'127.0.0.1' if a.host in ('0.0.0.0', '::') else a.host}:{a.porta} "
          "nel browser (Ctrl+C per fermare)")
    uvicorn.run(app, host=a.host, port=a.porta, log_level="warning")
