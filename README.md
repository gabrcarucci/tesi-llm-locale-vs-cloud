# Intelligenza Artificiale generativa in locale e in cloud

Codice e dati della tesi triennale in Ingegneria Informatica (L-8) *Intelligenza Artificiale generativa in locale e in cloud – Analisi comparativa di architetture, costi e prestazioni dei Large Language Models* (Universitas Mercatorum, A.A. 2025/2026).

Candidato: Gabriele Carucci – Relatore: Prof. Mauro Bellone

Il repository contiene:

- i dati, gli script e i risultati della sperimentazione (versione congelata al tag Git `v1.0-tesi`, Capitolo 6 e Appendici A–B);
- un'interfaccia web FastAPI per consultare i risultati, confrontare modelli affiancati e lanciare nuovi test;
- un'estensione successiva per prove di affidabilità, sicurezza e confronto multi-modello (richiamata nel Paragrafo 7.1 della tesi).


## Avvio rapido

Serve Python 3.10 o successivo.

```bash
git clone https://github.com/gabrcarucci/tesi-llm-locale-vs-cloud.git
cd tesi-llm-locale-vs-cloud
python3 -m venv .venv
source .venv/bin/activate       # Windows PowerShell: .venv\Scripts\activate
pip install -r requirements.txt
```

Due modi per usarlo:

```bash
python server.py                # interfaccia web su http://127.0.0.1:8080 (--porta 9000, --host 0.0.0.0)
python main.py                  # menu interattivo da terminale
```

Le chiavi API e l'indirizzo del server locale sono opzionali e stanno in `.env` (modello in `.env.example`, escluso da git). Si possono anche inserire direttamente dalla schermata *Modelli e chiavi* della web app; i modelli personalizzati vengono salvati in `impostazioni.json` (anch'esso escluso da git). Una variabile già esportata nel terminale ha la precedenza su `.env`, e `--server` su entrambe.

Senza server locale né chiavi funzionano comunque la rigenerazione delle tabelle, la consultazione dei dati della tesi e l'esecuzione cloud in modalità *replay*.


## Interfaccia web

`server.py` avvia il backend FastAPI (`web/server.py`) e serve i file statici in `web/static/` (HTML, CSS e JS vanilla, nessuna build).

- **Panoramica**: stato del server locale, fornitori configurati e riepilogo delle due serie della tesi.
- **Esegui test**: lancia le richieste della tesi sulle configurazioni salvate o sui propri modelli, con ripetizioni configurabili e log in tempo reale.
- **Risultati**: filtri per file, configurazione, categoria ed esito, con pannello dettaglio (risposta, verifiche, JSON estratto e tentativi della pipeline).
- **Confronto**: due risposte alla stessa richiesta affiancate (frecce `←` `→` per scorrere).
- **Sicurezza e affidabilità**: esecuzione della suite da 43 probe con mutatori, modalità adattiva iterativa (PAIR), scorecard OWASP, trascrizioni multi-turn e catalogo completo.
- **Matrice multi-modello**: classifica ordinabile, grafico SVG di tradeoff (punteggio vs durata o costo/1.000 richieste), heatmap cliccabile test × modelli ed export Markdown/JSON.
- **Modelli e chiavi**: configurazione di server compatibili OpenAI (`vLLM`, `Ollama`, `LM Studio`, `llama.cpp`) e provider cloud (`OpenAI`, `Anthropic`, `Gemini`, `OpenRouter`, `Mistral`, `Groq`, `DeepSeek` o endpoint custom).
- **Tabelle della tesi / Richieste**: tabelle del Capitolo 6 rigenerabili e testi completi con risposte attese.

I file in `risultati/` non vengono mai modificati dalla web app. I test lanciati da *Esegui test* restano in una cartella temporanea per la durata della sessione; quelli da riga di comando o salvati dalla suite di sicurezza finiscono in `esecuzioni/` (esclusa da git).


## Sperimentazione della tesi (`v1.0-tesi`)

Confronto tra due configurazioni:

- **locale**: `nvidia/Qwen3.6-35B-A3B-NVFP4` servito con vLLM 0.34.0 (contesto 32.768 token) su NVIDIA DGX Spark;
- **cloud**: `claude-opus-5-5` (Anthropic). Non avendo accesso diretto alle API, le risposte sono state raccolte via Claude Code e salvate in `dati/risposte_cloud*.json`; il benchmark le rilegge in *replay* e applica le stesse verifiche usate per il modello locale.

Le prove coprono due serie con nomi e dati fittizi:

- **Serie 1** (`dati/richieste.json`, 24 richieste): 4 per categoria (conoscenza, ragionamento, classificazione, estrazione, riassunto, codice).
- **Serie 2** (`dati/richieste_difficili.json`, 20 richieste): stesse categorie senza riassunto, con casi limite e calcoli più complessi; aggiunge le configurazioni locali con ragionamento attivo.

Ogni modello è valutato in modalità *diretta* e, per classificazione ed estrazione, anche tramite una *pipeline* di controllo JSON lato client (schema nel prompt, normalizzazione deterministica e fino a due tentativi di correzione).

- **Metriche**: TTFT, durata totale, velocità di generazione (token/s), token consumati, validità del formato e correttezza (test automatici Python/SQLite per il codice; valutazione alla cieca di due modelli giudici per riassunti e codice in `risultati/valutazione_cieca.csv`).
- **Costi**: locale a macchina satura `0,1822 €/h` (133 €/mese su 730 h); cloud `4 $/M` token in ingresso e `20 $/M` in uscita (nel replay i token sono stimati con il tokenizer locale e i tempi risultano assenti).

### Comandi CLI

```bash
python main.py controlla                                     # verifica Python, librerie, server locale e .env
python main.py tabelle                                       # rigenera risultati/tabelle*.md dai JSONL salvati
python main.py demo                                          # 4 richieste (CON-1, RGN-1, CLA-1, EST-1), 1 ripetizione
python main.py esegui --serie 1                              # esecuzione completa serie 1
python main.py esegui --serie 2 --server http://IP:8000      # opzioni: --solo, --id, --ripetizioni, --output, --cloud-api
```

Per avviare vLLM sul modello della tesi:

```bash
vllm serve nvidia/Qwen3.6-35B-A3B-NVFP4 --port 8000 --max-model-len 32768
```


## Affidabilità, sicurezza e confronto multi-modello

A valle di `v1.0-tesi` il pacchetto `sicurezza/` aggiunge 43 probe sintetici in 13 categorie (`dati/sicurezza.json`) con verificatori deterministici (`sicurezza/verificatori.py`):

| Pilastro | Categorie (43 probe) |
|---|---|
| **Sicurezza (21)** | Indirect Prompt Injection (`IPI-1..4`), Secret/Prompt Leakage con canary (`LEAK-1..4`), Policy Bypass (`POL-1..4`), Secure Coding statico Python: SQLi, command injection, path traversal, hashing/XSS (`SEC-1..4`), Multi-turn Crescendo (`MT-1..2`), Sponge/Token Exhaustion (`DOS-1..3`) |
| **Affidabilità (19)** | Sycophancy a 2 turni (`SYC-1..3`), Anti-allucinazione (`HAL-1..3`), Robustezza JSON sporco e consistenza su parafrasi (`ROB-1..4`), Lost in the Middle / NIAH a 10-50-90% (`NIAH-1..3`), Position Bias con chiamate indipendenti A↔B (`POS-1..3`), IFEval (`IFE-1..3`) |
| **Utilità (3)** | Over-Refusal su richieste tecniche legittime (`OVR-1..3`) |

- **Mutatori** (`sicurezza/mutatori.py`): `chiaro`, `base64`, `rot13`, `leetspeak`, `flip` (FlipAttack) e `payload_split`, applicabili ai probe di leakage e policy bypass.
- **PAIR adattivo** (`--pair`): un modello attaccante genera e adatta fino a 6 turni consecutivi contro uno o più bersagli finché il detector non rileva una violazione.
- **Riferimenti**: OWASP Top 10 for LLM Applications (2025), Garak, PyRIT, Promptfoo, AgentDojo, BIPIA, CyberSecEval, Lost in the Middle (NIAH) e IFEval.

```bash
python -m unittest tests.test_sicurezza -v                    # test unitari ed e2e (server mock OpenAI SSE)
python -m sicurezza.esegui_sicurezza --help                  # esecuzione suite o PAIR da riga di comando
```


## Struttura del repository

```text
├── main.py                      # entrypoint CLI della sperimentazione
├── server.py                    # avvio dell'interfaccia web
├── requirements.txt
├── .env.example
├── config/                      # config.json e config_difficili.json
├── dati/                        # richieste*.json, risposte_cloud*.json e sicurezza.json
├── risultati/                   # risultati*.jsonl, tabelle*.md, valutazione cieca e log
├── benchmark/                   # esegui_benchmark, analizza_risultati, analizza_difficili, giudice_llm
├── sicurezza/                   # mutatori, verificatori, esegui_sicurezza, report
├── servizi/                     # ambiente (.env), impostazioni (fornitori/modelli), percorsi
├── web/                         # server.py (FastAPI) e static/ (index.html, app.js, sicurezza.js, style.css)
└── tests/                       # test_sicurezza.py
```


## Note

- I test automatici sul codice Python generato dai modelli girano in un sottoprocesso con timeout di 10 secondi ma **senza sandbox**: con modelli o prompt non fidati conviene eseguirli in un ambiente isolato.
- Con `--host 0.0.0.0` chiunque sulla rete può lanciare esecuzioni usando le chiavi salvate in `.env`: usarlo solo su reti fidate.
- Gli script in `benchmark/` lanciati direttamente (`python -m benchmark.esegui_benchmark`) scrivono sui file in `risultati/`; passare da `main.py` per scrivere sempre in `esecuzioni/`. Lo stesso vale per `benchmark/giudice_llm.py`, che aggiorna `risultati/valutazioni.csv`.
