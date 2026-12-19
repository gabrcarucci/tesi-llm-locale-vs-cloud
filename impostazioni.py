"""Fornitori, chiavi API e modelli aggiunti dall'interfaccia web.

Chiavi e indirizzi dei server stanno nel file .env (vedi ambiente.py), i modelli
aggiunti dall'interfaccia in impostazioni.json; entrambi sono esclusi da git.
Le chiavi non vengono mai scritte nei file di configurazione delle esecuzioni:
arrivano al processo di test come variabili d'ambiente.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path

import ambiente

QUI = Path(__file__).resolve().parent
FILE = QUI / "impostazioni.json"

# url_modificabile: l'indirizzo si sceglie dall'interfaccia (server locali o compatibili)
FORNITORI = {
    "locale": {
        "nome": "LLM locale", "tipo": "openai", "locale": True,
        "descrizione": "vLLM, Ollama, LM Studio, llama.cpp o un altro server compatibile OpenAI sulla tua macchina o in rete.",
        "base_url": "http://localhost:8000/v1", "url_modificabile": True, "env_url": "LLM_LOCALE_URL",
        "env": "LLM_LOCALE_API_KEY", "chiave_obbligatoria": False, "link": None,
    },
    "openai": {
        "nome": "OpenAI", "tipo": "openai", "descrizione": "Modelli GPT tramite le API di OpenAI.",
        "base_url": "https://api.openai.com/v1", "env": "OPENAI_API_KEY",
        "param_max_token": "max_completion_tokens", "link": "https://platform.openai.com/api-keys",
    },
    "anthropic": {
        "nome": "Anthropic", "tipo": "anthropic", "descrizione": "Modelli Claude tramite la libreria ufficiale.",
        "env": "ANTHROPIC_API_KEY", "link": "https://console.anthropic.com/settings/keys",
    },
    "gemini": {
        "nome": "Google Gemini", "tipo": "openai",
        "descrizione": "Modelli Gemini tramite l'endpoint compatibile OpenAI di Google AI Studio.",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "env": "GEMINI_API_KEY",
        "link": "https://aistudio.google.com/apikey",
    },
    "openrouter": {
        "nome": "OpenRouter", "tipo": "openai",
        "descrizione": "Un'unica chiave per centinaia di modelli di fornitori diversi.",
        "base_url": "https://openrouter.ai/api/v1", "env": "OPENROUTER_API_KEY",
        "link": "https://openrouter.ai/keys",
    },
    "mistral": {
        "nome": "Mistral AI", "tipo": "openai", "descrizione": "Modelli Mistral tramite La Plateforme.",
        "base_url": "https://api.mistral.ai/v1", "env": "MISTRAL_API_KEY",
        "link": "https://console.mistral.ai/api-keys",
    },
    "groq": {
        "nome": "Groq", "tipo": "openai", "descrizione": "Modelli a pesi aperti su hardware di inferenza dedicato.",
        "base_url": "https://api.groq.com/openai/v1", "env": "GROQ_API_KEY",
        "link": "https://console.groq.com/keys",
    },
    "deepseek": {
        "nome": "DeepSeek", "tipo": "openai", "descrizione": "Modelli DeepSeek tramite le API ufficiali.",
        "base_url": "https://api.deepseek.com/v1", "env": "DEEPSEEK_API_KEY",
        "link": "https://platform.deepseek.com/api_keys",
    },
    "personalizzato": {
        "nome": "Altro compatibile OpenAI", "tipo": "openai",
        "descrizione": "Qualsiasi altro servizio con API compatibile OpenAI (Together, Fireworks, Azure, ...).",
        "base_url": "", "url_modificabile": True, "env_url": "LLM_PERSONALIZZATO_URL",
        "env": "LLM_PERSONALIZZATO_API_KEY",
        "chiave_obbligatoria": False, "link": None,
    },
}

URL_VALIDO = re.compile(r"^https?://[\w.\-:\[\]]+(/[\w.\-~/]*)?$")
NOME_VALIDO = re.compile(r"^[\w .,:()+\-/]{1,40}$")


# ---------------------------------------------------------------- lettura e scrittura

def leggi() -> dict:
    if FILE.exists():
        dati = json.loads(FILE.read_text("utf-8"))
    else:
        dati = {}
    if dati.get("fornitori"):  # versione precedente: chiavi e indirizzi passano in .env
        voci = {}
        for fid, v in dati["fornitori"].items():
            f = FORNITORI.get(fid)
            if f and v.get("api_key"):
                voci[f["env"]] = v["api_key"]
            if f and f.get("env_url") and v.get("base_url"):
                voci[f["env_url"]] = v["base_url"]
        if voci:
            ambiente.scrivi(voci)
        dati.pop("fornitori")
        scrivi(dati)
    dati.pop("fornitori", None)
    dati.setdefault("modelli", [])
    return dati


def scrivi(dati: dict):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=2), "utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(FILE)


# ---------------------------------------------------------------- fornitori

def base_url(fid: str, dati: dict | None = None) -> str:
    f = FORNITORI[fid]
    impostato = os.environ.get(f["env_url"], "").strip() if f.get("env_url") else ""
    return (impostato or f.get("base_url") or "").rstrip("/")


def chiave(fid: str, dati: dict | None = None) -> tuple[str | None, str | None]:
    """Restituisce (chiave, provenienza): provenienza 'file' (.env), 'ambiente' (terminale) o None."""
    nome = FORNITORI[fid]["env"]
    k = os.environ.get(nome)
    if not k:
        return None, None
    return k, "file" if ambiente.leggi_file().get(nome) == k else "ambiente"


def maschera(k: str | None) -> str | None:
    if not k:
        return None
    return "•" * 6 + k[-4:] if len(k) > 8 else "•" * 6


def pronto(fid: str, dati: dict | None = None) -> bool:
    """Il fornitore ha quanto serve per essere usato (indirizzo e, se obbligatoria, chiave)."""
    dati = dati or leggi()
    f = FORNITORI[fid]
    if f["tipo"] == "openai" and not base_url(fid, dati):
        return False
    return bool(chiave(fid, dati)[0]) or not f.get("chiave_obbligatoria", True)


def stato_fornitori() -> list[dict]:
    dati = leggi()
    out = []
    for fid, f in FORNITORI.items():
        k, provenienza = chiave(fid, dati)
        out.append({
            "id": fid, "nome": f["nome"], "descrizione": f["descrizione"], "tipo": f["tipo"],
            "locale": f.get("locale", False), "link": f.get("link"), "env": f["env"],
            "base_url": base_url(fid, dati), "url_modificabile": f.get("url_modificabile", False),
            "chiave_obbligatoria": f.get("chiave_obbligatoria", True),
            "chiave": maschera(k), "provenienza": provenienza, "pronto": pronto(fid, dati),
        })
    return out


def aggiorna_fornitore(fid: str, api_key: str | None, base: str | None, rimuovi_chiave: bool):
    if fid not in FORNITORI:
        raise ValueError("fornitore sconosciuto")
    f = FORNITORI[fid]
    voci = {}
    if rimuovi_chiave:
        voci[f["env"]] = None
    elif api_key is not None:
        api_key = api_key.strip()
        if not api_key or len(api_key) > 500 or re.search(r"\s", api_key):
            raise ValueError("chiave non valida")
        voci[f["env"]] = api_key
    if base is not None:
        if not f.get("url_modificabile"):
            raise ValueError("l'indirizzo di questo fornitore non è modificabile")
        base = base.strip().rstrip("/")
        if base and not URL_VALIDO.match(base):
            raise ValueError("indirizzo non valido: usa http://host:porta/v1")
        voci[f["env_url"]] = base or None
    if voci:
        ambiente.scrivi(voci)


def elenca_modelli_fornitore(fid: str) -> list[str]:
    """Interroga il fornitore e restituisce i modelli disponibili (serve anche da prova della chiave)."""
    dati = leggi()
    f = FORNITORI[fid]
    k = chiave(fid, dati)[0]
    if f["tipo"] == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=k, timeout=15, max_retries=0)
        return sorted(m.id for m in client.models.list(limit=100))
    from openai import OpenAI
    url = base_url(fid, dati)
    if not url:
        raise ValueError("indirizzo del server non impostato")
    client = OpenAI(base_url=url, api_key=k or "EMPTY", timeout=15, max_retries=0)
    ids = [m.id for m in client.models.list()]
    return sorted(i.removeprefix("models/") for i in ids)  # Gemini antepone "models/"


# ---------------------------------------------------------------- modelli dell'utente

def valida_modello(m: dict, nomi_riservati: set[str], altri: list[dict]) -> dict:
    if m.get("fornitore") not in FORNITORI:
        raise ValueError("fornitore sconosciuto")
    nome = (m.get("nome") or "").strip()
    if not NOME_VALIDO.match(nome):
        raise ValueError("nome non valido (massimo 40 caratteri, senza simboli speciali)")
    generati = {nome, nome + " diretto", nome + " pipeline"}  # nomi delle configurazioni create
    if generati & nomi_riservati or any(a["nome"] == nome for a in altri):
        raise ValueError(f"il nome «{nome}» si confonde con un altro modello o con una configurazione della tesi")
    modello = (m.get("modello") or "").strip()
    if not modello or len(modello) > 200 or re.search(r"\s", modello):
        raise ValueError("indica l'identificativo del modello, per esempio gpt-4o-mini o llama3.1:8b")

    def numero(campo, minimo, massimo, intero=False):
        x = m.get(campo)
        if x is None or x == "":
            return None
        try:
            x = int(x) if intero else float(x)
        except (TypeError, ValueError):
            raise ValueError(f"{campo}: valore non numerico")
        if not minimo <= x <= massimo:
            raise ValueError(f"{campo}: valore fuori dall'intervallo {minimo}–{massimo}")
        return x

    return {
        "nome": nome, "fornitore": m["fornitore"], "modello": modello,
        "temperatura": numero("temperatura", 0, 2),
        "max_token": numero("max_token", 16, 200000, intero=True) or 2048,
        "thinking": m.get("thinking") if m.get("thinking") in (True, False) else None,
        "prezzo_ingresso": numero("prezzo_ingresso", 0, 1000),
        "prezzo_uscita": numero("prezzo_uscita", 0, 1000),
        "costo_orario_eur": numero("costo_orario_eur", 0, 1000),
    }


def salva_modello(m: dict, nomi_riservati: set[str], mid: str | None = None) -> dict:
    dati = leggi()
    if mid and not any(x["id"] == mid for x in dati["modelli"]):
        raise KeyError(mid)
    altri = [x for x in dati["modelli"] if x["id"] != mid]
    nuovo = valida_modello(m, nomi_riservati, altri)
    nuovo["id"] = mid or secrets.token_hex(4)
    if mid:  # modifica: stessa posizione nell'elenco
        dati["modelli"] = [nuovo if x["id"] == mid else x for x in dati["modelli"]]
    else:
        dati["modelli"].append(nuovo)
    scrivi(dati)
    return nuovo


def elimina_modello(mid: str):
    dati = leggi()
    prima = len(dati["modelli"])
    dati["modelli"] = [x for x in dati["modelli"] if x["id"] != mid]
    if len(dati["modelli"]) == prima:
        raise KeyError(mid)
    scrivi(dati)


def servizio_di(m: dict, con_chiave: bool = False, dati: dict | None = None) -> dict:
    """Traduce un modello dell'utente in un servizio di esegui_benchmark.py.

    Senza con_chiave il servizio indica solo il nome della variabile d'ambiente,
    cosi' il file di configurazione dell'esecuzione non contiene segreti.
    """
    dati = dati or leggi()
    f = FORNITORI[m["fornitore"]]
    s = {"tipo": f["tipo"], "modello": m["modello"], "max_token": m["max_token"],
         "temperatura": m["temperatura"], "api_key_env": f["env"], "timeout": 300,
         "fornitore": m["fornitore"], "chiave_obbligatoria": f.get("chiave_obbligatoria", True)}
    if f["tipo"] == "openai":
        s["base_url"] = base_url(m["fornitore"], dati)
        if f.get("param_max_token"):
            s["param_max_token"] = f["param_max_token"]
    if f.get("locale"):
        s["locale"] = True
        if m.get("thinking") is not None:
            s["thinking"] = m["thinking"]
        if m.get("costo_orario_eur") is not None:
            s["costo_orario_eur"] = m["costo_orario_eur"]
    for p in ("prezzo_ingresso", "prezzo_uscita"):
        if m.get(p) is not None:
            s[p] = m[p]
    if con_chiave:
        s["api_key"] = chiave(m["fornitore"], dati)[0]
    return s


def nome_servizio(m: dict) -> str:
    # il prefisso "locale" fa mostrare i costi in euro nel riepilogo, come per la tesi
    return ("locale_" if FORNITORI[m["fornitore"]].get("locale") else "api_") + m["id"]


def ambiente_con_chiavi() -> dict:
    """Variabili d'ambiente per il processo di test: comprendono gia' chiavi e indirizzi di .env."""
    return dict(os.environ)
