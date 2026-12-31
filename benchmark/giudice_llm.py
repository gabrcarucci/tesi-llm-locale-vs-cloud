"""Valutazione alla cieca di riassunti e codice con un modello usato come giudice.

Legge valutazione_cieca.csv (configurazione di provenienza nascosta) e chiede al
modello locale un punteggio da 1 a 5 per ciascuna risposta, secondo la griglia
GRIGLIA. I punteggi vengono aggiunti a valutazioni.csv (codice, valutatore,
punteggio, motivazione); analizza_risultati.py ne calcola le medie.

Uso:  python -m benchmark.giudice_llm
"""
from __future__ import annotations

import csv
import json
import os
import re

from openai import OpenAI

from servizi import ambiente  # carica .env (LLM_LOCALE_URL)
from servizi.percorsi import CONFIG, RISULTATI


GRIGLIA = """Assegna un punteggio intero da 1 a 5:
5 = risposta pienamente corretta e completa, che rispetta tutti i vincoli della richiesta;
4 = corretta, con imperfezioni minori (ad esempio un dettaglio secondario mancante o una formulazione migliorabile);
3 = utile ma con un'omissione importante oppure la violazione di un vincolo esplicito (lunghezza, numero di punti, destinatario, formato);
2 = errori rilevanti o più vincoli non rispettati;
1 = errata, fuorviante o inutilizzabile.
Per i riassunti valuta fedeltà al testo, completezza delle informazioni essenziali indicate nei criteri e rispetto dei vincoli.
Per il codice valuta correttezza funzionale (considera l'esito dei test automatici) e aderenza alla richiesta, compresa l'eventuale spiegazione richiesta."""


def prompt(r):
    parti = [f"Categoria: {r['categoria']}", f"Richiesta: {r['compito']}"]
    if r["testo_originale"]:
        parti.append(f"Testo originale:\n{r['testo_originale']}")
    parti.append(f"Criteri di valutazione: {r['criteri']}")
    if r["test_automatici"]:
        parti.append(f"Esito dei test automatici: {r['test_automatici']}")
    parti.append(f"Risposta da valutare:\n<<<\n{r['risposta']}\n>>>")
    parti.append('Restituisci solo un oggetto JSON: {"punteggio": <1-5>, "motivazione": "<una frase>"}')
    return "\n\n".join(parti)


def main():
    cfg = ambiente.applica_server(json.loads((CONFIG / "config.json").read_text("utf-8")))["servizi"]["locale"]
    client = OpenAI(base_url=cfg["base_url"], api_key=os.environ.get("LLM_LOCALE_API_KEY") or cfg["api_key"],
                    timeout=120)
    nome = "Qwen3.6-35B-A3B (locale)"
    righe = list(csv.DictReader((RISULTATI / "valutazione_cieca.csv").open(encoding="utf-8")))
    out = RISULTATI / "valutazioni.csv"
    nuovo = not out.exists()
    fatti = set()
    if not nuovo:
        fatti = {(x["codice"], x["valutatore"]) for x in csv.DictReader(out.open(encoding="utf-8"))}
    with out.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["codice", "valutatore", "punteggio", "motivazione"])
        if nuovo:
            w.writeheader()
        for r in righe:
            if (r["codice"], nome) in fatti:
                continue
            res = client.chat.completions.create(
                model=cfg["modello"], temperature=0, max_tokens=300,
                messages=[{"role": "system", "content": "Sei un valutatore rigoroso e imparziale.\n" + GRIGLIA},
                          {"role": "user", "content": prompt(r)}],
                extra_body={"chat_template_kwargs": {"enable_thinking": False}})
            m = re.search(r"\{.*\}", res.choices[0].message.content, re.S)
            g = json.loads(m.group(0))
            w.writerow({"codice": r["codice"], "valutatore": nome, "punteggio": int(g["punteggio"]),
                        "motivazione": g.get("motivazione", "")})
            fh.flush()
            print(r["codice"], g["punteggio"], g.get("motivazione", "")[:100], flush=True)


if __name__ == "__main__":
    main()
