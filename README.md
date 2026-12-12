# Intelligenza Artificiale generativa in locale e in cloud

Codice e dati della parte sperimentale (Capitolo 6 e Appendice B) della tesi di laurea triennale in Ingegneria Informatica (L-8) *Intelligenza Artificiale generativa in locale e in cloud – Analisi comparativa di architetture, costi e prestazioni dei Large Language Models*, Universitas Mercatorum, A.A. 2025/2026.

- Candidato: Gabriele Carucci
- Relatore: Prof. Mauro Bellone

Lo stesso insieme di richieste viene inviato a un modello locale (Qwen3.6-35B-A3B, versione NVIDIA quantizzata NVFP4, servito con vLLM su NVIDIA DGX Spark) e a un servizio cloud (Claude Opus 5.5). Ogni richiesta viene eseguita in due modalità: interrogazione diretta e pipeline con validazione dell'uscita e correzione. Per ogni esecuzione si registrano tempi, token, costo stimato ed esito delle verifiche.

## Contenuto

| File | Descrizione |
|---|---|
| `esegui_benchmark.py` | Invia le richieste alle configurazioni, misura tempi e consumi, verifica le risposte e salva ogni esecuzione in JSONL. Può essere interrotto e ripreso |
| `analizza_risultati.py` | Statistiche della prima serie, test automatici sul codice prodotto, foglio per la valutazione alla cieca, tabelle del Capitolo 6 |
| `giudice_llm.py` | Valutazione alla cieca di riassunti e codice con il modello locale come giudice |
| `analizza_difficili.py` | Statistiche della seconda serie e dettaglio delle risposte errate |

**Prima serie (24 richieste):** `richieste.json`, `config.json`, `risultati.jsonl`, `risposte_cloud.json`, `valutazione_cieca.csv`, `chiave_valutazione.json`, `valutazioni.csv`, `tabelle.md`, `log_locale.txt`

**Seconda serie (richieste più difficili):** `richieste_difficili.json`, `config_difficili.json`, `risultati_difficili.jsonl`, `risposte_cloud_difficili.json`, `tabelle_difficili.md`

I file dei risultati sono quelli usati per le tabelle della tesi.

## Come rieseguire i test

Serve Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Il modello locale deve essere raggiungibile tramite un server con API compatibile OpenAI (nella tesi vLLM). L'indirizzo si imposta in `base_url` e `stima_token_url` dei file di configurazione; di default è `http://localhost:8000`.

Per il servizio cloud via API serve la variabile `ANTHROPIC_API_KEY`. Nella tesi le risposte cloud sono state raccolte a parte e vengono rilette da file (configurazione `cloud_replay`): così le verifiche sono le stesse, ma i tempi di risposta del cloud non vengono misurati e i token sono stimati con il tokenizer del modello locale.

```bash
# prima serie
python esegui_benchmark.py
python analizza_risultati.py
python giudice_llm.py

# seconda serie
python esegui_benchmark.py --config config_difficili.json --richieste richieste_difficili.json
python analizza_difficili.py

# solo alcune configurazioni o richieste
python esegui_benchmark.py --solo "Locale diretto" --id CON-1 --ripetizioni 1
```

Le esecuzioni già presenti nel file dei risultati vengono saltate: per ripartire da zero, rinominare o spostare `risultati.jsonl` / `risultati_difficili.jsonl`.

## Nota sulla sicurezza

`analizza_risultati.py` e `analizza_difficili.py` eseguono il codice Python generato dai modelli per verificarlo con i test automatici. Il codice gira in un processo separato, ma non in una sandbox: conviene lanciarli in un ambiente isolato.
