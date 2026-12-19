"""Punto di avvio del banco di prova della tesi.

    python main.py                 menu
    python main.py controlla       controlla Python, librerie, server locale e chiave API
    python main.py tabelle         rigenera le tabelle delle due serie dai risultati salvati
    python main.py demo            prova breve su poche richieste
    python main.py esegui          esecuzione completa (serie 1 o 2)

Le esecuzioni lanciate da qui scrivono sempre nella cartella esecuzioni/ e non
toccano risultati.jsonl e risultati_difficili.jsonl, cioe' i dati della tesi.
Dettagli e opzioni nel README.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import statistics
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

QUI = Path(__file__).resolve().parent
CARTELLA_ESECUZIONI = QUI / "esecuzioni"

SERIE = {
    "1": {"config": "config.json", "richieste": "richieste.json", "analisi": "analizza_risultati.py",
          "tabelle": "tabelle.md"},
    "2": {"config": "config_difficili.json", "richieste": "richieste_difficili.json",
          "analisi": "analizza_difficili.py", "tabelle": "tabelle_difficili.md"},
}

# una richiesta per ciascuna categoria a verifica automatica
RICHIESTE_DEMO = ["CON-1", "RGN-1", "CLA-1", "EST-1"]


def carica_config(serie, server=None, cloud_api=False):
    cfg = json.loads((QUI / SERIE[serie]["config"]).read_text("utf-8"))
    for s in cfg["servizi"].values():
        if server:
            if "base_url" in s:
                s["base_url"] = server.rstrip("/") + "/v1"
            if "stima_token_url" in s:
                s["stima_token_url"] = server.rstrip("/")
    if cloud_api:
        for c in cfg["configurazioni"]:
            if c["servizio"] == "cloud_replay":
                c["servizio"] = "cloud"
    return cfg


def indirizzo_locale(cfg):
    for s in cfg["servizi"].values():
        if s["tipo"] == "openai":
            return s["base_url"]
    return None


def server_raggiungibile(base_url):
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/models", timeout=3) as r:
            modelli = [m["id"] for m in json.load(r).get("data", [])]
        return True, modelli
    except Exception as exc:
        return False, str(exc)


def prepara(cfg, cloud_api):
    """Toglie le configurazioni che non possono partire e lo dice, invece di fallire a meta'."""
    url = indirizzo_locale(cfg)
    ok, info = server_raggiungibile(url) if url else (False, "nessun server locale nel file")
    if not ok:
        print(f"Server locale non raggiungibile ({url}): salto le configurazioni locali.")
        print("  Per usarlo: avvia vLLM oppure indica l'indirizzo con --server http://IP:8000\n")
        tipi_locali = {n for n, s in cfg["servizi"].items() if s["tipo"] == "openai"}
        cfg["configurazioni"] = [c for c in cfg["configurazioni"] if c["servizio"] not in tipi_locali]
        # senza server i token delle risposte cloud non si possono stimare
        for s in cfg["servizi"].values():
            s.pop("stima_token_url", None)
    if cloud_api and not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Con --cloud-api serve la variabile ANTHROPIC_API_KEY.")
    if not cfg["configurazioni"]:
        sys.exit("Nessuna configurazione eseguibile.")
    return cfg


def riepilogo(file_ris):
    righe = [json.loads(r) for r in Path(file_ris).read_text("utf-8").splitlines() if r.strip()]
    if not righe:
        print("Nessuna esecuzione registrata.")
        return
    per_conf = defaultdict(list)
    for r in righe:
        per_conf[r["configurazione"]].append(r)

    def med(xs):
        xs = [x for x in xs if x is not None]
        return statistics.median(xs) if xs else None

    def num(x, fmt):
        return "-" if x is None else format(x, fmt).replace(".", ",")

    print(f"\n{'Configurazione':34} {'corrette':>9} {'durata (s)':>11} {'token/s':>8} {'costo':>10}")
    for conf, rs in per_conf.items():
        valutate = [r for r in rs if "corretta" in r]
        giuste = sum(1 for r in valutate if r["corretta"])
        print(f"{conf:34} {f'{giuste}/{len(valutate)}':>9} {num(med([r['durata'] for r in rs]), '.2f'):>11} "
              f"{num(med([r['vel_complessiva'] for r in rs]), '.1f'):>8} "
              f"{num(med([r['costo'] for r in rs]), '.5f'):>10}")
    print("\nValori mediani; costo per richiesta in euro per il locale, in dollari per il cloud.")
    print("Le risposte cloud in replay non hanno tempi, perche' sono state raccolte prima.")
    print(f"Dettaglio completo (testo delle risposte compreso) in {Path(file_ris).relative_to(QUI)}")


# ---------------------------------------------------------------- comandi

def cmd_controlla(a):
    print(f"Python {sys.version.split()[0]}", "(ok)" if sys.version_info >= (3, 10) else "(serve 3.10 o successivo)")
    for lib in ("openai", "anthropic"):
        presente = importlib.util.find_spec(lib) is not None
        print(f"Libreria {lib}: {'installata' if presente else 'mancante, esegui: pip install -r requirements.txt'}")
    url = indirizzo_locale(carica_config("1", a.server))
    ok, info = server_raggiungibile(url)
    if ok:
        print(f"Server locale {url}: raggiungibile, modelli: {', '.join(info)}")
    else:
        print(f"Server locale {url}: non raggiungibile")
    print("ANTHROPIC_API_KEY:", "impostata" if os.environ.get("ANTHROPIC_API_KEY")
          else "non impostata (serve solo con --cloud-api)")
    print("\nSenza server e senza chiave funzionano comunque 'tabelle' e la parte cloud in replay.")


def cmd_tabelle(a):
    for serie in ("1", "2"):
        s = SERIE[serie]
        print(f"Serie {serie}: {s['analisi']} ...", flush=True)
        esito = subprocess.run([sys.executable, str(QUI / s["analisi"])], cwd=QUI, stdout=subprocess.DEVNULL)
        if esito.returncode != 0:
            sys.exit(f"{s['analisi']} terminato con errore")
        print(f"  scritto {s['tabelle']}")


def lancia(serie, cfg, file_ris, solo=None, ids=None, ripetizioni=None):
    from esegui_benchmark import esegui
    richieste = json.loads((QUI / SERIE[serie]["richieste"]).read_text("utf-8"))["richieste"]
    if ids:
        sconosciute = set(ids) - {v["id"] for v in richieste}
        if sconosciute:
            sys.exit(f"Richieste non presenti nella serie {serie}: {', '.join(sorted(sconosciute))}")
    CARTELLA_ESECUZIONI.mkdir(exist_ok=True)
    print(f"Risultati in {file_ris.relative_to(QUI)}\n", flush=True)
    esegui(cfg, richieste, file_ris, solo, ids, ripetizioni)
    riepilogo(file_ris)


def cmd_demo(a):
    cfg = prepara(carica_config("1", a.server, a.cloud_api), a.cloud_api)
    file_ris = CARTELLA_ESECUZIONI / "demo.jsonl"
    if file_ris.exists():
        file_ris.unlink()  # la demo riparte sempre da zero
    lancia("1", cfg, file_ris, ids=a.id or RICHIESTE_DEMO, ripetizioni=1)


def cmd_esegui(a):
    cfg = prepara(carica_config(a.serie, a.server, a.cloud_api), a.cloud_api)
    if a.output:
        file_ris = Path(a.output).resolve()
    else:
        file_ris = CARTELLA_ESECUZIONI / f"serie{a.serie}_{dt.datetime.now():%Y%m%d_%H%M}.jsonl"
    lancia(a.serie, cfg, file_ris, a.solo, a.id, a.ripetizioni)


def menu():
    print(__doc__.split("\n\n")[0], "\n")
    voci = [("Controlla l'ambiente", ["controlla"]),
            ("Rigenera le tabelle della tesi (non serve server ne' chiave)", ["tabelle"]),
            ("Demo veloce (4 richieste, 1 ripetizione)", ["demo"]),
            ("Esecuzione completa, serie 1", ["esegui", "--serie", "1"]),
            ("Esecuzione completa, serie 2", ["esegui", "--serie", "2"])]
    for i, (testo, _) in enumerate(voci, 1):
        print(f"  {i}. {testo}")
    scelta = input("\nScelta (invio per uscire): ").strip()
    if not scelta:
        return None
    if not scelta.isdigit() or not 1 <= int(scelta) <= len(voci):
        sys.exit("Scelta non valida")
    argomenti = voci[int(scelta) - 1][1]
    if argomenti[0] in ("demo", "esegui"):
        server = input("Indirizzo del server locale (invio = quello del file di config): ").strip()
        if server:
            argomenti += ["--server", server]
    return argomenti


def main():
    ap = argparse.ArgumentParser(description="Banco di prova della tesi: LLM in locale e in cloud")
    sub = ap.add_subparsers(dest="comando")

    p = sub.add_parser("controlla", help="controlla Python, librerie, server locale e chiave API")
    p.add_argument("--server", help="indirizzo del server vLLM, es. http://192.168.1.20:8000")
    p.set_defaults(fn=cmd_controlla)

    p = sub.add_parser("tabelle", help="rigenera tabelle.md e tabelle_difficili.md")
    p.set_defaults(fn=cmd_tabelle)

    for nome, fn, aiuto in (("demo", cmd_demo, "prova breve su poche richieste"),
                            ("esegui", cmd_esegui, "esecuzione completa di una serie")):
        p = sub.add_parser(nome, help=aiuto)
        p.add_argument("--server", help="indirizzo del server vLLM, es. http://192.168.1.20:8000")
        p.add_argument("--cloud-api", action="store_true",
                       help="interroga davvero le API di Anthropic invece di rileggere le risposte salvate")
        p.add_argument("--id", action="append", help="solo questa richiesta (ripetibile)")
        p.set_defaults(fn=fn)
        if nome == "esegui":
            p.add_argument("--serie", choices=["1", "2"], default="1")
            p.add_argument("--solo", action="append", help="solo questa configurazione (ripetibile)")
            p.add_argument("--ripetizioni", type=int)
            p.add_argument("--output", help="file dei risultati; se esiste, riprende da dove si era fermato")

    argomenti = sys.argv[1:] or menu()
    if argomenti is None:
        return
    a = ap.parse_args(argomenti)
    if not a.comando:
        ap.print_help()
        return
    a.fn(a)


if __name__ == "__main__":
    main()
