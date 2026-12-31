"""Indirizzi e chiavi API letti dal file .env, escluso da git.

Il file .env sta nella cartella del programma e contiene righe NOME=valore
(modello in .env.example). Al caricamento i valori diventano variabili
d'ambiente; una variabile gia' esportata nel terminale ha la precedenza.
L'interfaccia web scrive in questo stesso file quando si salva una chiave o
l'indirizzo di un server.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from servizi.percorsi import RADICE

FILE = RADICE / ".env"
ESEMPIO = RADICE / ".env.example"

RIGA = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")

# valori presenti nell'ambiente prima di leggere .env (esportati nel terminale)
_ORIGINALI = dict(os.environ)


def _valore(grezzo: str) -> str:
    if len(grezzo) >= 2 and grezzo[0] == grezzo[-1] and grezzo[0] in "\"'":
        return grezzo[1:-1]
    return grezzo.split(" #", 1)[0].rstrip()  # commento in fondo alla riga


def leggi_file() -> dict[str, str]:
    """Valori non vuoti del file .env."""
    if not FILE.exists():
        return {}
    valori = {}
    for riga in FILE.read_text("utf-8").splitlines():
        m = RIGA.match(riga)
        if m and not riga.lstrip().startswith("#"):
            v = _valore(m.group(2))
            if v:
                valori[m.group(1)] = v
    return valori


def carica():
    """Copia i valori di .env nelle variabili d'ambiente, senza toccare quelle gia' impostate."""
    for nome, v in leggi_file().items():
        if nome not in _ORIGINALI:
            os.environ[nome] = v


def scrivi(aggiornamenti: dict[str, str | None]):
    """Imposta (o svuota, con None) alcune voci di .env lasciando il resto del file com'e'."""
    if FILE.exists():
        righe = FILE.read_text("utf-8").splitlines()
    elif ESEMPIO.exists():
        righe = ESEMPIO.read_text("utf-8").splitlines()
    else:
        righe = []
    restanti = dict(aggiornamenti)
    for i, riga in enumerate(righe):
        m = RIGA.match(riga)
        if m and not riga.lstrip().startswith("#") and m.group(1) in restanti:
            nome = m.group(1)
            righe[i] = f"{nome}={restanti.pop(nome) or ''}"
    for nome, v in restanti.items():
        if v:
            righe.append(f"{nome}={v}")
    tmp = FILE.with_name(".env.tmp")
    tmp.write_text("\n".join(righe) + "\n", "utf-8")
    os.chmod(tmp, 0o600)  # contiene chiavi API: leggibile solo dall'utente
    tmp.replace(FILE)
    for nome, v in aggiornamenti.items():  # il processo in corso vede subito i nuovi valori
        if v:
            os.environ[nome] = v
        elif nome in _ORIGINALI:
            os.environ[nome] = _ORIGINALI[nome]
        else:
            os.environ.pop(nome, None)


def radice(url: str) -> str:
    """http://host:8000/v1 -> http://host:8000"""
    url = url.rstrip("/")
    return url[:-3] if url.endswith("/v1") else url


def server_locale() -> str | None:
    """Indirizzo del server locale della tesi indicato in .env (LLM_LOCALE_URL)."""
    return os.environ.get("LLM_LOCALE_URL", "").strip() or None


def applica_server(cfg: dict, server: str | None = None) -> dict:
    """Mette nella configurazione l'indirizzo del server locale.

    Vale l'indirizzo passato (opzione --server), altrimenti quello di .env;
    se mancano entrambi resta quello del file di configurazione (localhost).
    Riguarda solo i servizi locali della tesi, non i modelli aggiunti dall'interfaccia.
    """
    server = server or server_locale()
    if not server:
        return cfg
    for s in cfg["servizi"].values():
        if "base_url" in s and not s.get("api_key_env"):
            s["base_url"] = radice(server) + "/v1"
        if "stima_token_url" in s:
            s["stima_token_url"] = radice(server)
    return cfg


carica()
