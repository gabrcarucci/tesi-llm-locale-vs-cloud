# Intelligenza Artificiale generativa in locale e in cloud

Codice e dati della parte sperimentale della tesi triennale in Ingegneria Informatica (L-8) *Intelligenza Artificiale generativa in locale e in cloud – Analisi comparativa di architetture, costi e prestazioni dei Large Language Models*, Universitas Mercatorum, A.A. 2025/2026.

Candidato: Gabriele Carucci – Relatore: Prof. Mauro Bellone

Il programma manda lo stesso insieme di richieste a due modelli e confronta tempi, costi e correttezza delle risposte:

- **locale**: Qwen3.6-35B-A3B (versione quantizzata NVFP4 di NVIDIA), servito con vLLM su una NVIDIA DGX Spark;
- **cloud**: Claude Opus 5.5 di Anthropic.

Ogni richiesta viene fatta in due modi. Nella modalità *diretta* si manda la domanda e si prende la risposta così com'è. Nella modalità *pipeline* il modello deve restituire un oggetto JSON con uno schema preciso: il programma lo controlla e, se non va bene, glielo rimanda indietro con l'elenco degli errori (al massimo due correzioni). È lo stesso principio del Capitolo 5 della tesi: il modello è un componente, e quello che il codice può controllare lo controlla il codice.

Corrispondenza con la tesi: richieste in Appendice A, programma in Appendice B, risultati nei paragrafi 6.7–6.9.


## Avvio rapido

Serve Python 3.10 o successivo.

**Linux (Ubuntu/Debian)**: il comando è `python3` e serve il pacchetto `venv`:

```bash
sudo apt install -y python3-full python3-venv    # una volta sola
git clone https://github.com/gabrcarucci/tesi-llm-locale-vs-cloud.git
cd tesi-llm-locale-vs-cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

**macOS** (Python da [python.org](https://www.python.org/downloads/) oppure `brew install python`):

```bash
git clone https://github.com/gabrcarucci/tesi-llm-locale-vs-cloud.git
cd tesi-llm-locale-vs-cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

**Windows** (PowerShell):

```powershell
git clone https://github.com/gabrcarucci/tesi-llm-locale-vs-cloud.git
cd tesi-llm-locale-vs-cloud
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Dopo `activate`, dentro l'ambiente virtuale, `python` funziona su tutti i sistemi. Le volte successive basta rientrare nella cartella e rifare `source .venv/bin/activate`.

`python main.py` senza argomenti apre un menu:

```
  1. Controlla l'ambiente
  2. Rigenera le tabelle della tesi (non serve server ne' chiave)
  3. Demo veloce (4 richieste, 1 ripetizione)
  4. Esecuzione completa, serie 1
  5. Esecuzione completa, serie 2
```

Le stesse cose si fanno da riga di comando, spiegate più sotto, oppure dal browser: `python server.py` e poi http://127.0.0.1:8080 (vedi [Interfaccia web](#interfaccia-web)).


## Interfaccia web

Oltre alla riga di comando c'è una pagina web per consultare i risultati e lanciare i test dal browser. Backend e pagina partono insieme: `server.py` è un'applicazione FastAPI che espone le API e serve anche i file della cartella `web/` (HTML, CSS e JavaScript senza librerie esterne). Non c'è un frontend da compilare né un secondo server da avviare.

### Avvio passo per passo

1. **Installare le dipendenze** (una volta sola, dalla cartella del repository):

   ```bash
   # Linux e macOS
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   ```powershell
   # Windows (PowerShell)
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   `requirements.txt` comprende anche `fastapi` e `uvicorn`, necessari per la pagina.

2. **(Facoltativo) Avviare il modello locale.** Serve solo per eseguire le configurazioni locali: tabelle, risultati e parte cloud funzionano anche senza. Sulla macchina con la GPU:

   ```bash
   vllm serve nvidia/Qwen3.6-35B-A3B-NVFP4 --port 8000 --max-model-len 32768
   ```

   Se vLLM gira su un'altra macchina (per esempio la DGX Spark in rete), basta conoscerne l'indirizzo, del tipo `http://192.168.1.20:8000`.

3. **(Facoltativo) Impostare la chiave Anthropic**, solo se si vogliono interrogare davvero le API invece di rileggere le risposte salvate. Va impostata nello stesso terminale, prima di avviare il server:

   ```bash
   export ANTHROPIC_API_KEY=...           # Linux e macOS
   $env:ANTHROPIC_API_KEY="..."           # Windows (PowerShell)
   ```

4. **Avviare il server:**

   ```bash
   python server.py
   ```

   Nel terminale compare `Apri http://127.0.0.1:8080 nel browser`. Il server resta attivo finché non si preme `Ctrl+C`.

5. **Aprire la pagina** all'indirizzo **http://127.0.0.1:8080**. Per prima cosa conviene guardare la sezione *Ambiente*: dice se le librerie ci sono, se il server vLLM risponde (si può provare un indirizzo diverso) e se la chiave è impostata.

6. **Lanciare un test:** sezione *Esegui test* → pulsante *Demo* → scrivere l'indirizzo del server vLLM nel campo *Server locale* (vuoto = `http://localhost:8000`) → *Avvia*. L'avanzamento compare sotto il modulo; alla fine il pulsante *Apri i risultati di questa esecuzione* porta alla sezione *Risultati* con il file appena creato.

### Opzioni del server

```bash
python server.py --porta 9000             # altra porta (predefinita 8080)
python server.py --host 0.0.0.0           # raggiungibile da altri computer della rete
```

La porta predefinita non è la 8000 perché di solito è occupata da vLLM. Con `--host 0.0.0.0` la pagina si apre dagli altri computer con `http://<IP di questa macchina>:8080`; chiunque la raggiunga però può lanciare esecuzioni, quindi va usato solo su una rete fidata.

### Problemi frequenti

- **`ModuleNotFoundError: No module named 'fastapi'`**: l'ambiente virtuale non è attivo oppure manca `pip install -r requirements.txt`.
- **`address already in use`**: la porta 8080 è occupata, si avvia con `--porta` e un altro numero.
- **Le configurazioni locali vengono saltate**: il server vLLM non risponde all'indirizzo indicato. Il log dell'esecuzione lo dice nella prima riga; si controlla l'indirizzo nella sezione *Ambiente*.
- **Nella pagina compaiono tempi "–" per il cloud**: è normale in modalità replay, perché le risposte cloud sono state raccolte prima e non hanno tempi misurati.

### Cosa contiene la pagina

Cinque sezioni:

- **Tabelle**: le tabelle del Capitolo 6 per le due serie, con un pulsante per rigenerarle dai risultati salvati (come `python main.py tabelle`).
- **Risultati**: si sceglie un file (i risultati della tesi oppure un'esecuzione fatta dopo), si vede il riepilogo per configurazione e l'elenco delle esecuzioni, filtrabile per configurazione, categoria ed esito. Cliccando una riga si vedono la richiesta, la risposta attesa, la risposta del modello, l'oggetto JSON letto dal programma e l'esito delle verifiche; per la pipeline anche i singoli tentativi.
- **Richieste**: il testo completo delle richieste delle due serie, con risposte attese e criteri.
- **Esegui test**: si scelgono serie, configurazioni, richieste e ripetizioni e si lancia l'esecuzione. Il pulsante *Demo* seleziona le quattro richieste della demo. L'avanzamento compare in tempo reale e alla fine si aprono i risultati con un clic. Si può indicare l'indirizzo del server vLLM e, se serve, usare le API vere di Anthropic.
- **Ambiente**: lo stesso controllo di `python main.py controlla`.

Le esecuzioni lanciate dalla pagina passano da `main.py` con le stesse regole della riga di comando: scrivono in `esecuzioni/web_serie<N>_<data>.jsonl`, saltano le configurazioni locali se il server non risponde e non toccano i risultati della tesi. Ne può girare una alla volta.


## Cosa serve per cosa

Non serve nessuna chiave API per riprodurre i risultati della tesi. Le risposte di Claude Opus 5.5 sono state raccolte una volta tramite Claude Code, senza usare le API (paragrafo 6.2), e salvate in `risposte_cloud.json` e `risposte_cloud_difficili.json`: il programma le rilegge (modalità *replay*) e le controlla con le stesse verifiche usate per il modello locale.

| Operazione | Server locale (vLLM) | Chiave Anthropic |
|---|---|---|
| `tabelle` – rigenerare le tabelle della tesi | no | no |
| `demo` / `esegui`, parte cloud in replay | no (*) | no |
| `demo` / `esegui`, parte locale | sì | no |
| `demo` / `esegui` con `--cloud-api` | – | sì |

(*) Se il server locale è raggiungibile viene usato anche per contare i token delle risposte cloud, e quindi per stimarne il costo. Senza server le verifiche funzionano lo stesso, ma token e costo del cloud restano vuoti.

Se il server locale non risponde, `demo` ed `esegui` lo dicono e saltano le configurazioni locali invece di bloccarsi.


## I comandi

### `python main.py controlla`

Dice se ci sono le librerie, se il server locale risponde (e con quali modelli) e se la variabile `ANTHROPIC_API_KEY` è impostata. Con `--server` si prova un indirizzo diverso da quello del file di configurazione.

### `python main.py tabelle`

Rilegge i risultati salvati (`risultati.jsonl` e `risultati_difficili.jsonl`), riesegue i test automatici sul codice scritto dai modelli e riscrive `tabelle.md` (prima serie, Tabelle 6.4–6.7) e `tabelle_difficili.md` (seconda serie). Le tabelle che escono sono identiche a quelle della tesi: è il modo più veloce per controllare che i numeri del Capitolo 6 vengano davvero da questi dati.

### `python main.py demo`

Una prova breve: quattro richieste della prima serie (una di conoscenza, una di ragionamento, una di classificazione, una di estrazione), una ripetizione, tutte le configurazioni disponibili. Senza server locale l'uscita è questa:

```
Server locale non raggiungibile (http://localhost:8000/v1): salto le configurazioni locali.

Cloud diretto    CON-1  #1 OK - chiamate=1
Cloud diretto    RGN-1  #1 OK - chiamate=1
Cloud diretto    CLA-1  #1 OK - chiamate=1
Cloud diretto    EST-1  #1 OK - chiamate=1
Cloud pipeline   CLA-1  #1 OK - chiamate=1
Cloud pipeline   EST-1  #1 OK - chiamate=1

Configurazione                      corrette  durata (s)  token/s      costo
Cloud diretto                            4/4           -        -          -
Cloud pipeline                           2/2           -        -          -
```

Con il server raggiungibile compaiono anche le righe Locale diretto e Locale pipeline, con durata, velocità e costo misurati sul momento. La demo scrive in `esecuzioni/demo.jsonl` e ogni volta riparte da zero.

Opzioni:

- `--server http://IP:8000` indirizzo del server vLLM, se non è `localhost:8000`;
- `--id EST-2` sceglie le richieste al posto delle quattro predefinite (si può ripetere);
- `--cloud-api` interroga davvero le API di Anthropic invece di rileggere le risposte salvate.

### `python main.py esegui`

Esecuzione completa di una serie, con le stesse ripetizioni della tesi: tre per il modello locale, una per il cloud e una per il locale con ragionamento attivo.

```bash
python main.py esegui --serie 1
python main.py esegui --serie 2 --server http://192.168.1.20:8000
python main.py esegui --serie 2 --solo "Locale diretto con ragionamento" --id CON-5 --ripetizioni 1
```

Opzioni, oltre a quelle della demo:

- `--serie 1|2` quale serie (predefinita la 1);
- `--solo "Nome configurazione"` solo quella configurazione (si può ripetere);
- `--ripetizioni N` quante ripetizioni per richiesta;
- `--output file.jsonl` dove scrivere. Se il file esiste già, le esecuzioni presenti vengono saltate: così un'esecuzione interrotta si riprende da dove si era fermata.

Senza `--output` ogni esecuzione crea un file nuovo in `esecuzioni/` con data e ora nel nome. I file con i risultati della tesi non vengono mai toccati.

Per la prima serie la durata dipende quasi tutta dal modello locale: 24 richieste per 3 ripetizioni più la pipeline, nell'ordine di qualche minuto sulla DGX Spark. La seconda serie con ragionamento attivo è più lenta, perché ogni risposta richiede decine di secondi.


## Le due serie di richieste

**Prima serie** (`richieste.json`, 24 richieste): quattro per ciascuna delle categorie conoscenza, ragionamento, classificazione, estrazione di dati, riassunto e codice. Sono compiti del tipo che si incontra in un'applicazione aziendale. Configurazioni: Locale diretto, Locale pipeline, Cloud diretto, Cloud pipeline.

**Seconda serie** (`richieste_difficili.json`, 20 richieste): stesse categorie tranne il riassunto, ma più difficili, per esempio fatti poco noti, calcoli su date e importi dentro un'estrazione, codice con più casi limite. Alle quattro configurazioni si aggiungono Locale diretto con ragionamento e Locale pipeline con ragionamento, cioè lo stesso modello con la fase di ragionamento attiva.

Tutti i nomi di persone e aziende nelle richieste sono di fantasia.

La pipeline si applica solo a classificazione ed estrazione, le due categorie in cui l'uscita ha una forma fissa che si può validare.


## Come vengono valutate le risposte

- **Conoscenza e ragionamento**: al modello si chiede di chiudere con «Risposta: …»; il programma prende quell'ultima riga e la confronta con la risposta attesa (per i numeri confronta il valore, per i testi ignora maiuscole, spazi e punteggiatura).
- **Classificazione**: la risposta è giusta se contiene una e una sola delle etichette ammesse ed è quella attesa. Il formato è "valido" solo se la risposta è esattamente l'etichetta, senza altro testo.
- **Estrazione**: ogni campo dell'oggetto JSON viene confrontato con il valore atteso (date, importi, interi, booleani, testi). Si registrano sia la risposta corretta per intero sia la quota di campi giusti. Il formato è valido solo se la risposta è un JSON pulito che rispetta lo schema, senza blocchi di codice o testo intorno.
- **Codice**: il codice prodotto viene estratto ed eseguito su casi di prova (Python) oppure su un piccolo database SQLite di prova (SQL). Lo fa `analizza_risultati.py`, non lo script di esecuzione.
- **Riassunti e codice** hanno anche un punteggio da 1 a 5, assegnato alla cieca da due modelli usati come giudici: il modello locale (`giudice_llm.py`) e Claude Opus 5.5. Il foglio `valutazione_cieca.csv` ha le risposte in ordine casuale e senza indicare da quale configurazione vengono; la corrispondenza sta in `chiave_valutazione.json`. I punteggi sono in `valutazioni.csv`. Il limite di questa scelta è discusso nel paragrafo 6.9.


## Tempi e costi

Per il modello locale si misurano in streaming: tempo al primo frammento di testo (TTFT), durata totale e velocità di generazione in token al secondo.

Il **costo locale** non dipende dai token ma dal tempo: la macchina costa circa 133 € al mese tra ammortamento ed energia (Tabella 4.1 della tesi), cioè 0,1822 € l'ora su 730 ore. Il costo di una richiesta è la sua durata per questa tariffa, cioè il costo con la macchina usata a pieno.

Il **costo cloud** si calcola dai token con i prezzi di listino di Claude Opus 5.5: 4 $ per milione di token in ingresso e 20 $ per milione in uscita. Nel replay i token sono stimati con il tokenizer del modello locale, perché le risposte non vengono dalle API.

Per lo stesso motivo il replay non ha tempi di risposta del cloud: nelle tabelle compaiono come "n.d.". La latenza del cloud è discussa nel paragrafo 4.4.


## File di configurazione

`config.json` (prima serie) e `config_difficili.json` (seconda) hanno due parti.

`servizi` descrive come raggiungere ogni modello:

- tipo `openai`: il server locale con API compatibile OpenAI. Campi: `base_url`, `modello`, `thinking` (ragionamento attivo o no), `temperatura`, `max_token`, `costo_orario_eur`;
- tipo `anthropic`: le API di Anthropic (richiede `ANTHROPIC_API_KEY`). Campi: `modello`, `effort`, `max_token`, prezzi;
- tipo `replay`: rilegge le risposte da `file`; `stima_token_url` è il server usato per contare i token.

`configurazioni` dice quali combinazioni servizio + modalità eseguire e con quale nome compaiono nei risultati. Poi ci sono `ripetizioni`, `max_correzioni` (tentativi di correzione della pipeline) e `file_risultati`.

L'indirizzo del server locale è `http://localhost:8000`. Per cambiarlo si può modificare il file oppure, più semplice, usare `--server` da `main.py`.

Per avviare il modello locale con vLLM serve una GPU NVIDIA con abbastanza memoria. Nella tesi: vLLM 0.34.0, contesto massimo di 32.768 token (Tabella del paragrafo 6.2). Il comando è del tipo:

```bash
vllm serve nvidia/Qwen3.6-35B-A3B-NVFP4 --port 8000 --max-model-len 32768
```

Altri parametri (memoria della GPU, parallelismo) dipendono dalla macchina.


## Formato dei risultati

Ogni riga dei file `.jsonl` è un'esecuzione. I campi principali:

| Campo | Significato |
|---|---|
| `configurazione`, `modalita`, `id`, `categoria`, `ripetizione` | cosa è stato eseguito |
| `ttft`, `durata` | secondi al primo frammento e totali (vuoti nel replay) |
| `token_in`, `token_out`, `token_stimati` | token consumati; `token_stimati` vale true nel replay |
| `vel_generazione`, `vel_complessiva` | token al secondo, dopo il primo frammento e complessivi |
| `chiamate` | quante chiamate al modello (più di una se la pipeline ha chiesto correzioni) |
| `costo` | costo stimato della richiesta (€ locale, $ cloud) |
| `corretta`, `formato_valido`, `campi_corretti`, `campi_errati` | esito delle verifiche, dove previste |
| `testo`, `testi` | risposta finale e tutte le risposte della pipeline |


## Contenuto del repository

| File | Cosa contiene |
|---|---|
| `main.py` | punto di avvio: menu e comandi descritti sopra |
| `server.py`, `web/` | interfaccia web (FastAPI e una pagina HTML senza dipendenze esterne) |
| `esegui_benchmark.py` | invio delle richieste, misure, pipeline di validazione, verifica delle risposte |
| `analizza_risultati.py` | test del codice, foglio per la valutazione alla cieca, tabelle della prima serie |
| `analizza_difficili.py` | tabelle e dettaglio degli errori della seconda serie |
| `giudice_llm.py` | valutazione alla cieca con il modello locale come giudice |
| `richieste.json`, `richieste_difficili.json` | le richieste con le risposte attese |
| `config.json`, `config_difficili.json` | servizi e configurazioni delle due serie |
| `risposte_cloud.json`, `risposte_cloud_difficili.json` | risposte di Claude Opus 5.5 usate nel replay |
| `risultati.jsonl`, `risultati_difficili.jsonl` | risultati usati nella tesi |
| `tabelle.md`, `tabelle_difficili.md` | tabelle generate dai risultati |
| `valutazione_cieca.csv`, `chiave_valutazione.json`, `valutazioni.csv` | valutazione alla cieca di riassunti e codice |
| `log_locale.txt` | registro dell'esecuzione locale della prima serie |

Gli script si possono lanciare anche singolarmente, come nella tesi (`python esegui_benchmark.py --help`). Attenzione però: lanciati così scrivono nei file dei risultati della tesi. `main.py` invece usa sempre la cartella `esecuzioni/`.

`giudice_llm.py` non è nel menu perché aggiunge punteggi a `valutazioni.csv` e quindi cambierebbe i dati della tesi. Serve solo se si vuole aggiungere un altro valutatore.


## Note

I test sul codice eseguono il codice scritto dai modelli. Gira in un processo separato con un limite di 10 secondi, ma non in una sandbox: se si cambiano le richieste o i modelli conviene lanciarlo in un ambiente isolato.

La sperimentazione è volutamente piccola (poche decine di richieste, un solo modello per parte) e i suoi limiti sono elencati nel paragrafo 6.9. Il programma è pensato per essere riusato: basta aggiungere richieste nei file JSON o cambiare modelli nei file di configurazione.
