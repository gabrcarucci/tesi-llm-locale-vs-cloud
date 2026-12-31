"""Esegue il benchmark della tesi (Capitolo 6, Appendice B).

Invia le richieste di richieste.json alle configurazioni descritte in config.json,
misura tempi e consumi, verifica le risposte e registra ogni esecuzione in un file
JSONL. L'esecuzione puo' essere interrotta e ripresa: le combinazioni gia' presenti
nel file dei risultati vengono saltate.

Uso:  python -m benchmark.esegui_benchmark [--solo "Locale diretto"] [--ripetizioni N]
      python -m benchmark.esegui_benchmark --config config_difficili.json --richieste richieste_difficili.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from servizi import ambiente  # carica .env (indirizzi e chiavi API)
from servizi.percorsi import CONFIG, DATI, RISULTATI


SISTEMA_PIPELINE = (
    "Sei un componente di un sistema software. Ricevi un compito e un testo e "
    "restituisci esclusivamente un oggetto JSON conforme allo schema indicato: "
    "nessun testo prima o dopo l'oggetto, nessun commento, nessun blocco di codice. "
    "Rispetta esattamente i nomi dei campi, i tipi e i valori ammessi."
)

MESI = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6,
        "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}


# --------------------------------------------------------------------------- risposte
@dataclass
class Risposta:
    testo: str = ""
    esito: str = "ok"            # ok | errore | mancante
    errore: str | None = None
    ttft: float | None = None    # secondi al primo frammento visibile
    durata: float | None = None  # secondi totali
    durata_generazione: float | None = None  # secondi dopo il primo frammento
    token_in: int | None = None
    token_out: int | None = None
    token_stimati: bool = False


def somma(risposte: list[Risposta]) -> Risposta:
    """Aggrega le chiamate di una pipeline in un'unica misura."""
    def tot(attr):
        valori = [getattr(r, attr) for r in risposte]
        return None if any(v is None for v in valori) else sum(valori)
    return Risposta(
        testo=risposte[-1].testo, esito=risposte[-1].esito, errore=risposte[-1].errore,
        ttft=risposte[0].ttft, durata=tot("durata"), durata_generazione=tot("durata_generazione"),
        token_in=tot("token_in"), token_out=tot("token_out"),
        token_stimati=any(r.token_stimati for r in risposte))


# --------------------------------------------------------------------------- servizi
def chiave_di(cfg, predefinita=None):
    """Chiave API: variabile d'ambiente indicata nel servizio, poi valore nel servizio."""
    return os.environ.get(cfg.get("api_key_env") or "") or cfg.get("api_key") or predefinita


def _crea_con_ripiego(crea, params):
    """Chiama l'API e, se il fornitore rifiuta un parametro opzionale, riprova senza.

    Serve per i modelli aggiunti dall'interfaccia web: alcuni fornitori non accettano
    temperature, stream_options o max_tokens (al posto del quale chiedono
    max_completion_tokens). Le configurazioni della tesi non arrivano mai qui con errori.
    """
    for _ in range(4):
        try:
            return crea(**params)
        except Exception as exc:
            msg = str(exc).lower()
            if getattr(exc, "status_code", None) != 400:
                raise
            if "max_tokens" in params and "max_completion_tokens" in msg:
                params["max_completion_tokens"] = params.pop("max_tokens")
            elif "temperature" in params and "temperature" in msg:
                params.pop("temperature")
            elif "stream_options" in params and "stream_options" in msg:
                params.pop("stream_options")
            else:
                raise
    return crea(**params)


class ServizioOpenAI:
    """Modello con interfaccia compatibile OpenAI: vLLM locale della tesi, ma anche
    Ollama, LM Studio, OpenAI, Gemini, OpenRouter e altri fornitori compatibili."""

    def __init__(self, cfg):
        from openai import OpenAI
        self.cfg = cfg
        self.client = OpenAI(base_url=cfg["base_url"], api_key=chiave_di(cfg, "EMPTY"),
                             timeout=cfg.get("timeout", 90), max_retries=0)

    def genera(self, sistema, messaggi, schema=None) -> Risposta:
        msgs = ([{"role": "system", "content": sistema}] if sistema else []) + messaggi
        params = dict(model=self.cfg["modello"], messages=msgs, stream=True,
                      stream_options={"include_usage": True})
        if self.cfg.get("temperatura", 0) is not None:
            params["temperature"] = self.cfg.get("temperatura", 0)
        params[self.cfg.get("param_max_token", "max_tokens")] = self.cfg.get("max_token", 2048)
        if "thinking" in self.cfg:  # modelli Qwen serviti da vLLM: ragionamento attivo o no
            params["extra_body"] = {"chat_template_kwargs": {"enable_thinking": bool(self.cfg["thinking"])}}
        t0 = time.perf_counter()
        t_primo, parti, usage = None, [], None
        stream = _crea_con_ripiego(self.client.chat.completions.create, params)
        for ev in stream:
            if ev.usage:
                usage = ev.usage
            if ev.choices and ev.choices[0].delta and ev.choices[0].delta.content:
                if t_primo is None:
                    t_primo = time.perf_counter()
                parti.append(ev.choices[0].delta.content)
        t1 = time.perf_counter()
        return Risposta(testo="".join(parti), ttft=(t_primo or t1) - t0, durata=t1 - t0,
                        durata_generazione=t1 - (t_primo or t1),
                        token_in=usage.prompt_tokens if usage else None,
                        token_out=usage.completion_tokens if usage else None)


class ServizioAnthropic:
    """Servizio cloud tramite la libreria ufficiale del fornitore (richiede ANTHROPIC_API_KEY)."""

    def __init__(self, cfg):
        import anthropic
        self.cfg = cfg
        self.client = anthropic.Anthropic(api_key=chiave_di(cfg), timeout=cfg.get("timeout", 600))

    def genera(self, sistema, messaggi, schema=None) -> Risposta:
        kwargs = dict(model=self.cfg["modello"], max_tokens=self.cfg.get("max_token", 16000),
                      messages=messaggi)
        if self.cfg.get("effort"):
            kwargs["output_config"] = {"effort": self.cfg["effort"]}
        if self.cfg.get("temperatura") is not None:
            kwargs["temperature"] = self.cfg["temperatura"]
        if sistema:
            kwargs["system"] = sistema
        t0 = time.perf_counter()
        t_primo, parti = None, []
        with self.client.messages.stream(**kwargs) as stream:
            for testo in stream.text_stream:
                if testo and t_primo is None:
                    t_primo = time.perf_counter()
                parti.append(testo)
            finale = stream.get_final_message()
        t1 = time.perf_counter()
        if finale.stop_reason == "refusal":
            return Risposta(esito="errore", errore="refusal")
        return Risposta(testo="".join(parti), ttft=(t_primo or t1) - t0, durata=t1 - t0,
                        durata_generazione=t1 - (t_primo or t1),
                        token_in=finale.usage.input_tokens, token_out=finale.usage.output_tokens)


class ServizioReplay:
    """Risposte gia' ottenute dal modello cloud fuori dalle API (file JSON).

    Non misura tempi; i token sono stimati con il tokenizer del modello locale.
    Chiave del file: "<ID>|<modalita>|<tentativo>" (tentativo da 1).
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.risposte = json.loads((DATI / cfg["file"]).read_text(encoding="utf-8"))
        self.chiave = None

    def _conta(self, testo):
        url = self.cfg.get("stima_token_url")
        if not url:
            return None
        import urllib.request
        req = urllib.request.Request(url + "/tokenize", data=json.dumps({"prompt": testo}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["count"]

    def genera(self, sistema, messaggi, schema=None) -> Risposta:
        tentativo = sum(1 for m in messaggi if m["role"] == "assistant") + 1
        k = f"{self.chiave}|{tentativo}"
        if k not in self.risposte:
            return Risposta(esito="mancante", errore=f"risposta {k} assente")
        testo = self.risposte[k]
        ingresso = (sistema or "") + "\n".join(m["content"] for m in messaggi)
        return Risposta(testo=testo, token_in=self._conta(ingresso), token_out=self._conta(testo),
                        token_stimati=True)


def crea_servizio(cfg):
    return {"openai": ServizioOpenAI, "anthropic": ServizioAnthropic, "replay": ServizioReplay}[cfg["tipo"]](cfg)


# --------------------------------------------------------------------------- richieste
def _blocco_testo(v):
    return f'{v["compito"]}\n\nTesto:\n"""\n{v["testo"]}\n"""'


def _descr_campo(nome, c):
    extra = ""
    if c["tipo"] == "enum":
        extra = " (uno tra: " + ", ".join(c["valori"]) + ")"
    elif c["tipo"] == "boolean":
        extra = " (true oppure false)"
    return f"- {nome}: {c['descrizione']}{extra}"


def richiesta_diretta(v) -> str:
    cat = v["categoria"]
    if cat in ("conoscenza", "ragionamento"):
        return (v["richiesta"] + "\n\nRispondi in modo conciso e indica la risposta finale "
                "nell'ultima riga, nel formato «Risposta: <valore>».")
    if cat == "classificazione":
        return (_blocco_testo(v) + "\n\nRispondi con una sola delle seguenti etichette: "
                + ", ".join(v["etichette"]) + ".")
    if cat == "estrazione":
        campi = "\n".join(_descr_campo(n, c) for n, c in v["campi"].items())
        return _blocco_testo(v) + "\n\nRestituisci un oggetto JSON con i seguenti campi:\n" + campi
    if cat == "riassunto":
        return _blocco_testo(v)
    if cat == "codice":
        return v["richiesta"] + "\n\nRiporta il codice completo in un unico blocco di codice."
    raise ValueError(cat)


def schema_di(v) -> dict:
    if v["categoria"] == "classificazione":
        return {"type": "object", "additionalProperties": False, "required": ["etichetta"],
                "properties": {"etichetta": {"type": "string", "enum": v["etichette"]}}}
    props = {}
    for nome, c in v["campi"].items():
        t = c["tipo"]
        if t == "date":
            p = {"type": "string", "format": "date"}
        elif t == "enum":
            p = {"type": "string", "enum": c["valori"]}
        else:
            p = {"type": t}
        p["description"] = c["descrizione"]
        props[nome] = p
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def richiesta_pipeline(v) -> str:
    return (_blocco_testo(v) + "\n\nRestituisci esclusivamente un oggetto JSON conforme al seguente "
            "schema JSON:\n" + json.dumps(schema_di(v), ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------- controlli
def estrai_json(testo: str):
    """Estrae un oggetto JSON dal testo, tollerando blocchi di codice e testo di contorno."""
    t = testo.strip()
    try:
        o = json.loads(t)
        return o if isinstance(o, dict) else None
    except Exception:
        pass
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", t, re.S)
    candidati = [m.group(1)] if m else []
    i, j = t.find("{"), t.rfind("}")
    if i != -1 and j > i:
        candidati.append(t[i:j + 1])
    for c in candidati:
        try:
            o = json.loads(c)
            if isinstance(o, dict):
                return o
        except Exception:
            continue
    return None


def _a_numero(x):
    if isinstance(x, bool):
        return x
    if isinstance(x, (int, float)):
        return x
    if isinstance(x, str):
        s = re.sub(r"[^\d,.\-]", "", x)
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", s) or "," in s and "." not in s:
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
        try:
            return float(s)
        except ValueError:
            return x
    return x


def _a_data(x):
    if not isinstance(x, str):
        return x
    s = x.strip().lower()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", s)
    if m:
        return f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{1,2})(?:°|º)?\s+([a-z]+)\s+(\d{4})", s)
    if m and m.group(2) in MESI:
        return f"{int(m.group(3)):04d}-{MESI[m.group(2)]:02d}-{int(m.group(1)):02d}"
    return x


def uniforma(ogg: dict, schema: dict) -> dict:
    """Correzioni deterministiche di formato (date, importi, interi, booleani, enumerazioni)."""
    out = dict(ogg)
    for nome, p in schema["properties"].items():
        if nome not in out:
            continue
        x = out[nome]
        if p.get("format") == "date":
            out[nome] = _a_data(x)
        elif p["type"] == "number":
            out[nome] = _a_numero(x)
        elif p["type"] == "integer":
            n = _a_numero(x)
            out[nome] = int(n) if isinstance(n, float) and n.is_integer() else n
        elif p["type"] == "boolean" and isinstance(x, str):
            out[nome] = {"true": True, "si": True, "sì": True, "false": False, "no": False}.get(x.strip().lower(), x)
        elif "enum" in p and isinstance(x, str):
            out[nome] = x.strip().lower()
        elif p["type"] == "string" and isinstance(x, str):
            out[nome] = x.strip()
    return out


def valida(ogg: dict, schema: dict) -> list[str]:
    errori = []
    for nome in schema["required"]:
        if nome not in ogg:
            errori.append(f"manca il campo '{nome}'")
    for nome in ogg:
        if nome not in schema["properties"]:
            errori.append(f"il campo '{nome}' non è previsto")
    for nome, p in schema["properties"].items():
        if nome not in ogg:
            continue
        x, t = ogg[nome], p["type"]
        ok = {"string": isinstance(x, str),
              "number": isinstance(x, (int, float)) and not isinstance(x, bool),
              "integer": isinstance(x, int) and not isinstance(x, bool),
              "boolean": isinstance(x, bool)}[t]
        if not ok:
            errori.append(f"il campo '{nome}' deve essere di tipo {t}")
            continue
        if "enum" in p and x not in p["enum"]:
            errori.append(f"il campo '{nome}' deve valere uno tra: {', '.join(p['enum'])}")
        if p.get("format") == "date":
            try:
                dt.date.fromisoformat(x)
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)
            except Exception:
                errori.append(f"il campo '{nome}' deve essere una data nel formato AAAA-MM-GG")
    return errori


# --------------------------------------------------------------------------- verifica
def _norm(s) -> str:
    s = unicodedata.normalize("NFKC", str(s)).casefold()
    return re.sub(r"[^0-9a-zà-ù()₂_]", "", s)


def _numeri(s):
    return [float(n.replace(".", "").replace(",", ".")) if re.search(r",\d", n) else float(n.replace(",", ""))
            for n in re.findall(r"-?\d+(?:[.,]\d+)*", s)]


def risposta_finale(testo):
    m = re.findall(r"risposta(?:\s+finale)?\s*\**\s*[:：]\s*\**\s*(.+)", testo, re.I)
    righe = [r for r in testo.strip().splitlines() if r.strip()]
    return (m[-1] if m else (righe[-1] if righe else "")).strip()


def confronta_campo(val, atteso, c) -> bool:
    t = c["tipo"]
    if t in ("number",):
        return isinstance(val, (int, float)) and not isinstance(val, bool) and abs(val - atteso) < 0.01
    if t == "integer":
        return isinstance(val, (int, float)) and not isinstance(val, bool) and val == atteso
    if t == "boolean":
        return val is atteso
    if not isinstance(val, str):
        return False
    if t == "date":
        return val.strip() == atteso
    if t == "enum":
        return val.strip().casefold() == atteso
    if re.fullmatch(r"\d+", atteso):  # es. telefono: confronto sulle sole cifre
        return re.sub(r"\D", "", val) == atteso
    return _norm(val) == _norm(atteso)


def verifica(v, modalita, testo, finale=None) -> dict:
    """Restituisce correttezza, validita' del formato e quota di campi corretti."""
    cat = v["categoria"]
    if cat in ("conoscenza", "ragionamento"):
        cand = risposta_finale(testo)
        att = v["attesa"]
        if re.fullmatch(r"\d+", att[0]):
            nums = _numeri(cand)
            corretta = bool(nums) and abs(nums[0] - float(att[0])) < 1e-9
        else:
            corretta = any(_norm(a) in _norm(cand) for a in att)
        return {"corretta": corretta, "risposta_estratta": cand}
    if cat == "classificazione":
        if modalita == "pipeline":
            et = (finale or {}).get("etichetta")
            return {"corretta": et == v["attesa"], "formato_valido": finale is not None}
        trovate = {e for e in v["etichette"] if re.search(rf"(?<![\w]){re.escape(e)}(?![\w])", testo, re.I)}
        return {"corretta": trovate == {v["attesa"]},
                "formato_valido": testo.strip().casefold() in v["etichette"]}
    if cat == "estrazione":
        schema = schema_di(v)
        if modalita == "pipeline":
            ogg, valido = finale, finale is not None
            if ogg is None:
                ultimo = estrai_json(testo)
                ogg = uniforma(ultimo, schema) if ultimo else None
        else:
            try:
                rigido = json.loads(testo.strip())
                valido = isinstance(rigido, dict) and not valida(rigido, schema)
            except Exception:
                valido = False
            ogg = estrai_json(testo)
        esiti = {n: (ogg is not None and n in ogg and confronta_campo(ogg[n], v["attesa"][n], c))
                 for n, c in v["campi"].items()}
        quota = sum(esiti.values()) / len(esiti)
        return {"corretta": quota == 1.0, "formato_valido": valido, "campi_corretti": quota,
                "campi_errati": [n for n, ok in esiti.items() if not ok], "oggetto": ogg}
    return {}  # riassunto e codice: valutazione separata (analizza_risultati.py)


# --------------------------------------------------------------------------- esecuzione
def esegui_diretta(servizio, v):
    r = servizio.genera(None, [{"role": "user", "content": richiesta_diretta(v)}])
    return r, 1, None, [r.testo]


def esegui_pipeline(servizio, v, max_correzioni=2):
    schema = schema_di(v)
    messaggi = [{"role": "user", "content": richiesta_pipeline(v)}]
    risposte, finale = [], None
    for _ in range(1 + max_correzioni):
        r = servizio.genera(SISTEMA_PIPELINE, messaggi, schema=schema)
        risposte.append(r)
        if r.esito != "ok":
            break
        ogg = estrai_json(r.testo)
        if ogg is None:
            errori = ["la risposta non è un oggetto JSON valido"]
        else:
            ogg = uniforma(ogg, schema)
            errori = valida(ogg, schema)
        if not errori:
            finale = ogg
            break
        messaggi += [
            {"role": "assistant", "content": r.testo},
            {"role": "user", "content": "L'oggetto restituito non è valido: " + "; ".join(errori)
             + ". Restituisci di nuovo l'oggetto JSON completo e corretto."},
        ]
    return somma(risposte), len(risposte), finale, [x.testo for x in risposte]


def costo(cfg, r: Risposta):
    if "costo_orario_eur" in cfg:
        return None if r.durata is None else r.durata * cfg["costo_orario_eur"] / 3600
    if r.token_in is None or r.token_out is None or cfg.get("prezzo_ingresso") is None \
            or cfg.get("prezzo_uscita") is None:
        return None
    return (r.token_in * cfg["prezzo_ingresso"] + r.token_out * cfg["prezzo_uscita"]) / 1e6


def trova(cartella, nome):
    """Il file nella cartella indicata, oppure il percorso cosi' com'e' stato scritto."""
    p = cartella / nome
    return p if p.exists() else Path(nome)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json", help="file in config/ (o un percorso)")
    ap.add_argument("--solo", action="append", help="esegui solo queste configurazioni")
    ap.add_argument("--ripetizioni", type=int)
    ap.add_argument("--id", action="append", help="esegui solo queste richieste")
    ap.add_argument("--richieste", default="richieste.json", help="file in dati/ (o un percorso)")
    a = ap.parse_args()

    cfg = ambiente.applica_server(json.loads(trova(CONFIG, a.config).read_text(encoding="utf-8")))
    richieste = json.loads(trova(DATI, a.richieste).read_text(encoding="utf-8"))["richieste"]
    esegui(cfg, richieste, RISULTATI / cfg["file_risultati"], a.solo, a.id, a.ripetizioni)


def esegui(cfg, richieste, file_ris, solo=None, ids=None, ripetizioni=None):
    """Ciclo principale, separato da main() per poterlo richiamare da main.py."""
    file_ris = Path(file_ris)
    fatti = set()
    if file_ris.exists():
        for riga in file_ris.read_text(encoding="utf-8").splitlines():
            e = json.loads(riga)
            if e["esito"] == "ok":
                fatti.add((e["configurazione"], e["id"], e["ripetizione"]))

    def da_fare(conf):
        scfg = cfg["servizi"][conf["servizio"]]
        rip = ripetizioni or scfg.get("ripetizioni", cfg["ripetizioni"])
        return [(v, k) for v in richieste if not ids or v["id"] in ids
                if conf["modalita"] != "pipeline" or v["categoria"] in ("classificazione", "estrazione")
                for k in range(1, rip + 1) if (conf["nome"], v["id"], k) not in fatti]

    scelte = [c for c in cfg["configurazioni"] if not solo or c["nome"] in solo]
    print(f"Esecuzioni previste: {sum(len(da_fare(c)) for c in scelte)}", flush=True)
    for conf in scelte:
        scfg = cfg["servizi"][conf["servizio"]]
        servizio = crea_servizio(scfg)
        for v, k in da_fare(conf):
            if isinstance(servizio, ServizioReplay):
                servizio.chiave = f"{v['id']}|{conf['modalita']}"
            bloccante = None
            for tentativo in range(3):  # errori tecnici: ripetuti, non conteggiati
                try:
                    if conf["modalita"] == "pipeline":
                        r, n, finale, testi = esegui_pipeline(servizio, v, cfg["max_correzioni"])
                    else:
                        r, n, finale, testi = esegui_diretta(servizio, v)
                    break
                except Exception as exc:  # rete, limiti di utilizzo, ecc.
                    if getattr(exc, "status_code", None) in (400, 401, 403, 404):
                        bloccante = exc  # chiave errata, modello inesistente: inutile riprovare
                        break
                    print(f"  errore tecnico ({exc!r}), nuovo tentativo", file=sys.stderr)
                    time.sleep(5)
            else:
                continue
            if bloccante is not None:
                print(f"  {conf['nome']}: errore {bloccante.status_code} ({bloccante}), "
                      "configurazione interrotta", file=sys.stderr, flush=True)
                break
            if r.esito != "ok":
                print(f"  {conf['nome']} {v['id']}#{k}: {r.esito} {r.errore}", file=sys.stderr)
                continue
            ver = verifica(v, conf["modalita"], r.testo, finale)
            vel_gen = (r.token_out / r.durata_generazione
                       if r.token_out and r.durata_generazione and r.token_out >= 50 else None)
            vel_tot = r.token_out / r.durata if r.token_out and r.durata else None
            rec = {
                "configurazione": conf["nome"], "servizio": conf["servizio"], "modello": scfg["modello"],
                "modalita": conf["modalita"], "id": v["id"], "categoria": v["categoria"], "ripetizione": k,
                "istante": dt.datetime.now().isoformat(timespec="seconds"), "esito": r.esito,
                "ttft": r.ttft, "durata": r.durata, "token_in": r.token_in, "token_out": r.token_out,
                "token_stimati": r.token_stimati, "vel_generazione": vel_gen, "vel_complessiva": vel_tot,
                "chiamate": n, "costo": costo(scfg, r), "testo": r.testo, "testi": testi, **ver,
            }
            with file_ris.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            stato = "" if "corretta" not in ver else ("OK " if ver["corretta"] else "NO ")
            tt = f"{r.durata:.2f}s" if r.durata is not None else "-"
            print(f"{conf['nome']:16} {v['id']:6} #{k} {stato}{tt} chiamate={n}", flush=True)


if __name__ == "__main__":
    main()
