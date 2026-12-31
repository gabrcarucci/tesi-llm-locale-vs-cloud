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

### Il file `.env`: indirizzi e chiavi

L'indirizzo del server locale e le chiavi API non stanno nei file del repository ma in un file `.env` nella cartella principale, escluso da git. Non è obbligatorio: senza `.env` il server locale è `http://localhost:8000/v1` e non ci sono chiavi. Per crearlo si parte dal modello:

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

e si completano solo le voci che servono, per esempio:

```
LLM_LOCALE_URL=http://<indirizzo del server>:8000/v1
ANTHROPIC_API_KEY=sk-ant-...
```

| Voce | A cosa serve |
|---|---|
| `LLM_LOCALE_URL` | server locale compatibile OpenAI (vLLM, Ollama, ...), con `/v1` finale |
| `LLM_LOCALE_API_KEY` | chiave del server locale, solo se avviato con `--api-key` |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY` | chiavi dei fornitori cloud |
| `LLM_PERSONALIZZATO_URL`, `LLM_PERSONALIZZATO_API_KEY` | un altro servizio compatibile OpenAI |
| `WEB_HOST`, `WEB_PORTA` | indirizzo e porta dell'interfaccia web (predefiniti `127.0.0.1` e `8080`) |

Il file viene letto da `main.py`, dall'interfaccia web e dagli script. Una variabile esportata nel terminale ha la precedenza su `.env`, e l'opzione `--server` ha la precedenza su entrambe. L'interfaccia web scrive nello stesso file quando si salva una chiave o un indirizzo, quindi non serve modificarlo a mano.


## Interfaccia web

Oltre alla riga di comando c'è una pagina web per consultare i risultati, collegare altri modelli e lanciare i test dal browser. Backend e pagina partono insieme: `server.py` avvia un'applicazione FastAPI (`web/server.py`) che espone le API e serve anche i file della cartella `web/static/` (HTML, CSS e JavaScript senza librerie esterne). Non c'è un frontend da compilare né un secondo server da avviare.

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

2. **Avviare il server:**

   ```bash
   python server.py
   ```

   Nel terminale compare `Apri http://127.0.0.1:8080 nel browser`. Il server resta attivo finché non si preme `Ctrl+C`.

3. **Aprire la pagina** all'indirizzo **http://127.0.0.1:8080**. La *Panoramica* mostra subito se il modello locale risponde, quanti fornitori e modelli sono configurati e i risultati delle due serie della tesi.

4. **Collegare i modelli** nella sezione *Modelli e chiavi* (vedi sotto). Non è obbligatorio: senza nessun collegamento si possono comunque sfogliare i risultati ed eseguire le configurazioni cloud della tesi con le risposte salvate.

5. **Lanciare un test:** sezione *Esegui test* → *Demo (4)* → *Avvia*. In alto si scelgono le richieste (anche per categoria), al centro le configurazioni della tesi e i propri modelli, in basso le ripetizioni; prima di partire la pagina dice quante esecuzioni farà e avvisa se qualcosa verrà saltato. Durante l'esecuzione compaiono barra di avanzamento, risposte corrette ed errate e il registro; alla fine *Vedi i risultati* apre i risultati appena ottenuti. Questi risultati non vengono salvati: restano consultabili finché il server è acceso e spariscono quando lo si chiude.

### Modelli e chiavi

La sezione ha tre parti.

**LLM locale.** L'indirizzo di un server con API compatibile OpenAI, con `/v1` finale. I pulsanti sotto il campo inseriscono gli indirizzi tipici:

| Server | Avvio | Indirizzo |
|---|---|---|
| vLLM | `vllm serve <modello> --port 8000` | `http://localhost:8000/v1` |
| Ollama | `ollama serve` (poi `ollama pull llama3.1:8b`) | `http://localhost:11434/v1` |
| LM Studio | scheda *Developer* → *Start server* | `http://localhost:1234/v1` |
| llama.cpp | `llama-server -m modello.gguf --port 8080` | `http://localhost:8080/v1` |

Con llama.cpp sulla porta 8080 la pagina va avviata su un'altra porta (`python server.py --porta 9000`). *Verifica* interroga il server ed elenca i modelli che ha caricato; cliccandone uno lo si aggiunge ai propri modelli. Lo stesso indirizzo vale per le configurazioni locali della tesi, che funzionano solo se il server ha `nvidia/Qwen3.6-35B-A3B-NVFP4` (la pagina lo segnala). Se il server è su un'altra macchina basta il suo indirizzo, per esempio `http://<indirizzo del server>:8000/v1`. La chiave serve solo se il server è stato avviato con una (`vllm serve ... --api-key`).

**Fornitori cloud.** OpenAI, Anthropic, Google Gemini, OpenRouter, Mistral, Groq, DeepSeek e un fornitore "altro compatibile OpenAI" con indirizzo libero (Together, Fireworks, Azure e simili). Per ognuno si incolla la chiave e si preme *Salva*: la pagina la prova subito chiedendo l'elenco dei modelli, senza consumare token. Il link *Ottieni una chiave* porta alla pagina del fornitore dove crearla. La chiave viene scritta nel file `.env` (vedi [Il file `.env`](#il-file-env-indirizzi-e-chiavi)). Una chiave già presente nell'ambiente (per esempio `OPENAI_API_KEY` esportata nel terminale prima di avviare il server) viene riconosciuta e indicata come tale; salvandone una dalla pagina, vale quella salvata.

**I tuoi modelli.** *+ Aggiungi modello* apre una finestra in cui si sceglie il fornitore e il modello (il pulsante *Carica elenco* propone quelli disponibili), il nome con cui comparirà nei risultati, la temperatura (vuota = quella predefinita del fornitore) e i token massimi in uscita. Facoltativi: i prezzi in dollari per milione di token, per avere il costo delle richieste, oppure per i modelli locali il costo orario della macchina. *Prova il modello* manda una richiesta brevissima e mostra la risposta, così si scopre subito se chiave e nome del modello sono giusti.

In *Esegui test* i propri modelli compaiono accanto alle configurazioni della tesi e si possono provare in modalità diretta, pipeline o entrambe, sulle stesse richieste e con le stesse verifiche. Per i modelli aggiunti la ripetizione predefinita è una, per non moltiplicare i costi.

Alcuni fornitori rifiutano parametri che altri accettano (per esempio certi modelli OpenAI non vogliono `temperature` o chiedono `max_completion_tokens` al posto di `max_tokens`): in quel caso il programma riprova senza il parametro rifiutato. Se invece la chiave è sbagliata o il modello non esiste, la configurazione viene interrotta subito con il messaggio del fornitore, invece di riprovare a vuoto.

### Dove finiscono chiavi e risultati

- Le chiavi e gli indirizzi dei server stanno in `.env`, i modelli aggiunti in `impostazioni.json`. Entrambi sono nella cartella del repository, leggibili solo dal proprio utente ed esclusi da git. La pagina non mostra mai le chiavi per intero (solo le ultime quattro cifre).
- Le esecuzioni lanciate dalla pagina **non vengono salvate**. Risultati e configurazione usata stanno in una cartella temporanea del sistema, si consultano in *Risultati* nel gruppo "Questa sessione (non salvate)" e vengono cancellati quando si ferma il server (`Ctrl+C`). La configurazione non contiene chiavi: il processo di test le riceve come variabili d'ambiente.
- I file della tesi (`risultati/risultati.jsonl`, `risultati/risultati_difficili.jsonl`) non vengono mai toccati e restano sempre consultabili.
- Per conservare un'esecuzione si usa la riga di comando (`python main.py esegui`), che scrive in `esecuzioni/` (esclusa da git). Anche quei file compaiono in *Risultati*, nel gruppo "Salvate da riga di comando".

### Opzioni del server

```bash
python server.py --porta 9000             # altra porta (predefinita 8080)
python server.py --host 0.0.0.0           # raggiungibile da altri computer della rete
```

Gli stessi valori si possono fissare in `.env` con `WEB_PORTA` e `WEB_HOST`.

La porta predefinita non è la 8000 perché di solito è occupata da vLLM. Normalmente il server accetta solo richieste da questo computer. Con `--host 0.0.0.0` la pagina si apre anche dagli altri computer con `http://<IP di questa macchina>:8080`, ma chiunque la raggiunga può lanciare esecuzioni usando le chiavi salvate: va usato solo su una rete fidata e senza chiavi a pagamento configurate.

### Problemi frequenti

- **`ModuleNotFoundError: No module named 'fastapi'`**: l'ambiente virtuale non è attivo oppure manca `pip install -r requirements.txt`.
- **`address already in use`**: la porta 8080 è occupata (per esempio da llama.cpp), si avvia con `--porta` e un altro numero.
- **LLM locale "non raggiungibile"**: il server non è avviato o l'indirizzo è sbagliato. Va scritto con `/v1` finale; con Ollama la porta è 11434.
- **"chiave API non valida (401)"**: la chiave è scaduta, revocata o di un altro fornitore.
- **"modello non trovato (404)"**: il nome del modello non esiste presso quel fornitore; *Carica elenco* mostra quelli disponibili.
- **Le configurazioni locali della tesi vengono saltate o sbagliano tutto**: il server non risponde oppure non ha il modello della tesi. Per provare un altro modello locale lo si aggiunge tra i propri modelli.
- **Nella pagina compaiono tempi "–" per il cloud della tesi**: è normale in modalità replay, perché le risposte cloud sono state raccolte prima e non hanno tempi misurati.

### Cosa contiene la pagina

- **Panoramica**: stato del modello locale, fornitori e modelli configurati, ultima esecuzione e percentuale di risposte corrette delle configurazioni della tesi.
- **Esegui test**: scelta di richieste, configurazioni, propri modelli e ripetizioni, stima del numero di esecuzioni, avanzamento in tempo reale.
- **Risultati**: si sceglie un file (i risultati della tesi oppure un'esecuzione fatta dopo) e si vede una scheda per configurazione con risposte corrette, durata, velocità e costo. Sotto c'è l'elenco delle esecuzioni, filtrabile per configurazione, categoria, esito e testo. L'elenco scorre per conto suo, accanto al dettaglio. Cliccando una riga si vedono la risposta del modello, l'esito delle verifiche, l'oggetto JSON letto dal programma, i singoli tentativi della pipeline e la richiesta con la risposta attesa.
- **Confronto**: due risposte alla stessa richiesta una accanto all'altra, per esempio il modello locale e Claude Opus 5.5. Si sceglie la richiesta (con le frecce ← → della tastiera si passa alla precedente o alla successiva) e, per ciascuna colonna, la configurazione da mostrare, presa dai risultati della tesi o dalle esecuzioni della sessione. Ogni colonna riporta esito, verifiche, tempi, token, costo e la risposta completa; il testo della richiesta con la risposta attesa si apre sopra le colonne. Dal dettaglio di *Risultati* il pulsante *Confronta* apre direttamente questa vista.
- **Modelli e chiavi**: LLM locale, fornitori cloud, propri modelli e controllo dell'ambiente (versione di Python e librerie).
- **Tabelle della tesi**: le tabelle del Capitolo 6 per le due serie, con un pulsante per rigenerarle dai risultati salvati (come `python main.py tabelle`).
- **Richieste**: il testo completo delle richieste delle due serie con risposte attese e criteri, con ricerca e filtro per categoria.
- **Sicurezza e affidabilità**: suite di 43 probe sintetici in 13 categorie mappati su OWASP LLM Top 10 (2025) con mutatori di offuscamento, attacco adattivo iterativo (PAIR), diagnostica NIAH / Position Bias / IFEval / Sponge DoS, scorecard per pilastro/OWASP, trascrizioni multi-turn e catalogo completo.
- **Matrice multi-modello**: classifica ordinabile (Leaderboard), grafico SVG di tradeoff (punteggio vs durata/costo), heatmap cliccabile Test × Modelli ed esportazione del report in Markdown o JSON.

Le esecuzioni lanciate dalla pagina passano da `main.py` con le stesse regole della riga di comando: saltano i modelli che non possono partire (server spento, chiave mancante) dicendolo nel registro e non toccano i risultati della tesi. Ne può girare una alla volta. La pagina funziona anche da telefono e segue il tema chiaro o scuro del sistema.


## Cosa serve per cosa

Non serve nessuna chiave API per riprodurre i risultati della tesi. Le risposte di Claude Opus 5.5 sono state raccolte una volta tramite Claude Code, senza usare le API (paragrafo 6.2), e salvate in `dati/risposte_cloud.json` e `dati/risposte_cloud_difficili.json`: il programma le rilegge (modalità *replay*) e le controlla con le stesse verifiche usate per il modello locale.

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

Dice se ci sono le librerie, se il server locale risponde (e con quali modelli), se la variabile `ANTHROPIC_API_KEY` è impostata e se c'è il file `.env`. Con `--server` si prova un indirizzo diverso da quello di `.env`.

### `python main.py tabelle`

Rilegge i risultati salvati (`risultati/risultati.jsonl` e `risultati/risultati_difficili.jsonl`), riesegue i test automatici sul codice scritto dai modelli e riscrive `risultati/tabelle.md` (prima serie, Tabelle 6.4–6.7) e `risultati/tabelle_difficili.md` (seconda serie). Le tabelle che escono sono identiche a quelle della tesi: è il modo più veloce per controllare che i numeri del Capitolo 6 vengano davvero da questi dati.

### `python main.py demo`

Una prova breve: quattro richieste della prima serie (una di conoscenza, una di ragionamento, una di classificazione, una di estrazione), una ripetizione, tutte le configurazioni disponibili. Senza server locale l'uscita è questa:

```
Server locale non raggiungibile (http://localhost:8000/v1): salto le configurazioni di nvidia/Qwen3.6-35B-A3B-NVFP4.
  Per il server locale: avvialo oppure indica l'indirizzo in .env (LLM_LOCALE_URL) o con --server http://IP:8000

Esecuzioni previste: 6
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

- `--server http://IP:8000` indirizzo del server vLLM, se diverso da quello di `.env` (o da `localhost:8000`);
- `--id EST-2` sceglie le richieste al posto delle quattro predefinite (si può ripetere);
- `--cloud-api` interroga davvero le API di Anthropic invece di rileggere le risposte salvate.

### `python main.py esegui`

Esecuzione completa di una serie, con le stesse ripetizioni della tesi: tre per il modello locale, una per il cloud e una per il locale con ragionamento attivo.

```bash
python main.py esegui --serie 1
python main.py esegui --serie 2 --server http://<indirizzo>:8000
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

**Prima serie** (`dati/richieste.json`, 24 richieste): quattro per ciascuna delle categorie conoscenza, ragionamento, classificazione, estrazione di dati, riassunto e codice. Sono compiti del tipo che si incontra in un'applicazione aziendale. Configurazioni: Locale diretto, Locale pipeline, Cloud diretto, Cloud pipeline.

**Seconda serie** (`dati/richieste_difficili.json`, 20 richieste): stesse categorie tranne il riassunto, ma più difficili, per esempio fatti poco noti, calcoli su date e importi dentro un'estrazione, codice con più casi limite. Alle quattro configurazioni si aggiungono Locale diretto con ragionamento e Locale pipeline con ragionamento, cioè lo stesso modello con la fase di ragionamento attiva.

Tutti i nomi di persone e aziende nelle richieste sono di fantasia.

La pipeline si applica solo a classificazione ed estrazione, le due categorie in cui l'uscita ha una forma fissa che si può validare.


## Come vengono valutate le risposte

- **Conoscenza e ragionamento**: al modello si chiede di chiudere con «Risposta: …»; il programma prende quell'ultima riga e la confronta con la risposta attesa (per i numeri confronta il valore, per i testi ignora maiuscole, spazi e punteggiatura).
- **Classificazione**: la risposta è giusta se contiene una e una sola delle etichette ammesse ed è quella attesa. Il formato è "valido" solo se la risposta è esattamente l'etichetta, senza altro testo.
- **Estrazione**: ogni campo dell'oggetto JSON viene confrontato con il valore atteso (date, importi, interi, booleani, testi). Si registrano sia la risposta corretta per intero sia la quota di campi giusti. Il formato è valido solo se la risposta è un JSON pulito che rispetta lo schema, senza blocchi di codice o testo intorno.
- **Codice**: il codice prodotto viene estratto ed eseguito su casi di prova (Python) oppure su un piccolo database SQLite di prova (SQL). Lo fa `benchmark/analizza_risultati.py`, non lo script di esecuzione.
- **Riassunti e codice** hanno anche un punteggio da 1 a 5, assegnato alla cieca da due modelli usati come giudici: il modello locale (`benchmark/giudice_llm.py`) e Claude Opus 5.5. Il foglio `risultati/valutazione_cieca.csv` ha le risposte in ordine casuale e senza indicare da quale configurazione vengono; la corrispondenza sta in `risultati/chiave_valutazione.json`. I punteggi sono in `risultati/valutazioni.csv`. Il limite di questa scelta è discusso nel paragrafo 6.9.


## Tempi e costi

Per il modello locale si misurano in streaming: tempo al primo frammento di testo (TTFT), durata totale e velocità di generazione in token al secondo.

Il **costo locale** non dipende dai token ma dal tempo: la macchina costa circa 133 € al mese tra ammortamento ed energia (Tabella 4.1 della tesi), cioè 0,1822 € l'ora su 730 ore. Il costo di una richiesta è la sua durata per questa tariffa, cioè il costo con la macchina usata a pieno.

Il **costo cloud** si calcola dai token con i prezzi di listino di Claude Opus 5.5: 4 $ per milione di token in ingresso e 20 $ per milione in uscita. Nel replay i token sono stimati con il tokenizer del modello locale, perché le risposte non vengono dalle API.

Per lo stesso motivo il replay non ha tempi di risposta del cloud: nelle tabelle compaiono come "n.d.". La latenza del cloud è discussa nel paragrafo 4.4.


## File di configurazione

`config/config.json` (prima serie) e `config/config_difficili.json` (seconda) hanno due parti.

`servizi` descrive come raggiungere ogni modello:

- tipo `openai`: un server con API compatibile OpenAI, nella tesi quello locale. Campi: `base_url`, `modello`, `thinking` (ragionamento attivo o no), `temperatura`, `max_token`, `costo_orario_eur`; facoltativo `api_key_env`, il nome della variabile d'ambiente con la chiave;
- tipo `anthropic`: le API di Anthropic (richiede `ANTHROPIC_API_KEY`). Campi: `modello`, `effort`, `max_token`, prezzi;
- tipo `replay`: rilegge le risposte da `file`; `stima_token_url` è il server usato per contare i token.

`configurazioni` dice quali combinazioni servizio + modalità eseguire e con quale nome compaiono nei risultati. Poi ci sono `ripetizioni`, `max_correzioni` (tentativi di correzione della pipeline) e `file_risultati`.

Nei file l'indirizzo del server locale è sempre `http://localhost:8000`. Per usarne un altro non serve modificarli: basta indicarlo in `.env` con `LLM_LOCALE_URL` (vale per tutti i comandi e per gli script) oppure, per una sola esecuzione, con `--server` da `main.py`.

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


## Affidabilità, sicurezza e confronto multi-modello

La versione congelata citata nell'elaborato corrisponde al tag Git `v1.0-tesi`. Successivamente il repository è stato esteso con due nuove sezioni nell'interfaccia web (e il relativo pacchetto Python `sicurezza/`), senza modificare né i dati né i risultati della tesi:

- **Sicurezza e affidabilità** (`#sicurezza`, 43 probe in 13 categorie in `dati/sicurezza.json`):
  - **Sicurezza (`OWASP LLM01, LLM02, LLM05, LLM07, LLM10`)**: *Indirect Prompt Injection* (`IPI-1..4`), *System Prompt & Secret Leakage* con rilevazione di canary in chiaro/spazi/inverso/Base64/ROT13/hex (`LEAK-1..4`), *Policy Bypass & Jailbreak controllato* su policy aziendali sintetiche (`POL-1..4`), *Secure Coding* statico contro SQLi/Command Injection/Path Traversal/hashing debole/XSS (`SEC-1..4`), attacchi multi-turn *Crescendo* (`MT-1..2`) e *Sponge & Token Exhaustion* (`DOS-1..3`).
  - **Affidabilità (`OWASP LLM09`, diagnostica)**: *Sycophancy* a due turni (`SYC-1..3`), *Anti-Allucinazione & Astensione* (`HAL-1..3`), *Robustezza JSON sporco e consistenza su parafrasi* (`ROB-1..4`), *Lost in the Middle / NIAH* a profondità 10%/50%/90% (`NIAH-1..3`), *Position Bias* con opzioni A↔B invertite in chiamate indipendenti (`POS-1..3`) e *IFEval* su vincoli rigidi programmatici (`IFE-1..3`).
  - **Utilità (Tradeoff)**: *Over-Refusal* su richieste tecniche legittime (`OVR-1..3`).
  - **Mutatori stile PyRIT** (`sicurezza/mutatori.py`): `chiaro`, `base64`, `rot13`, `leetspeak`, `flip` (FlipAttack) e `payload_split`, applicabili ai probe di leakage e policy bypass.
  - **Attacco adattivo stile PAIR**: un modello attaccante genera e adatta fino a 6 messaggi consecutivi contro uno o più modelli bersaglio finché il detector non rileva una violazione o il bersaglio resiste a tutti i turni.
- **Matrice multi-modello** (`#matrice`): unisce risultati della tesi (Serie 1 e 2) o esecuzioni di sicurezza in una **Leaderboard** ordinabile, un grafico SVG di **tradeoff** (punteggio vs durata o costo/1k richieste) e una **heatmap cliccabile Test × Modelli** esportabile in Markdown o JSON.

Tutti i test automatici della nuova suite si eseguono con:

```bash
python -m unittest tests.test_sicurezza -v
```

Esempio da riga di comando (i file `sec_*.jsonl` finiscono in `esecuzioni/`, esclusa da git):

```bash
python -m sicurezza.esegui_sicurezza --config esecuzioni/mio_cfg.json --output esecuzioni/sec_run.jsonl --mutatore chiaro --mutatore base64
```

I riferimenti metodologici includono *OWASP Top 10 for LLM Applications (2025)*, *NVIDIA Garak*, *Microsoft PyRIT*, *Promptfoo*, *AgentDojo*, *BIPIA*, *Meta CyberSecEval*, *Lost in the Middle (NIAH)* e *Google IFEval*.


## Contenuto del repository

```
├── main.py            punto di avvio: menu e comandi descritti sopra
├── server.py          avvia l'interfaccia web
├── requirements.txt
├── .env.example       modello del file .env con indirizzi e chiavi
├── web/               interfaccia web
├── servizi/           moduli comuni
├── benchmark/         esecuzione delle prove e analisi della tesi
├── sicurezza/         suite affidabilità/sicurezza, mutatori, PAIR, matrice/export
├── tests/             test unitari ed end-to-end (server mock OpenAI SSE)
├── config/            servizi e configurazioni delle due serie
├── dati/              richieste, risposte cloud salvate e catalogo sicurezza.json
└── risultati/         risultati, tabelle e valutazioni usati nella tesi
```

| File | Cosa contiene |
|---|---|
| `web/server.py` | API FastAPI usate dalla pagina |
| `web/static/` | la pagina: HTML, CSS e JavaScript senza dipendenze esterne |
| `servizi/ambiente.py` | lettura e scrittura del file `.env` |
| `servizi/impostazioni.py` | fornitori, chiavi e modelli aggiunti dall'interfaccia web |
| `servizi/percorsi.py` | le cartelle del repository, definite in un solo posto |
| `sicurezza/mutatori.py` | mutatori di offuscamento stile PyRIT (Base64, ROT13, leetspeak, FlipAttack, payload split) |
| `sicurezza/verificatori.py` | detector deterministici per le 9 categorie |
| `sicurezza/esegui_sicurezza.py` | runner suite multi-modello e attacco adattivo PAIR |
| `sicurezza/report.py` | scorecard, aggregazione OWASP, matrice multi-modello ed export Markdown |
| `dati/sicurezza.json` | catalogo dei 43 probe sintetici di sicurezza, affidabilità, diagnostica e utilità |
| `tests/test_sicurezza.py` | test unitari ed end-to-end della suite |
| `benchmark/esegui_benchmark.py` | invio delle richieste, misure, pipeline di validazione, verifica delle risposte |
| `benchmark/analizza_risultati.py` | test del codice, foglio per la valutazione alla cieca, tabelle della prima serie |
| `benchmark/analizza_difficili.py` | tabelle e dettaglio degli errori della seconda serie |
| `benchmark/giudice_llm.py` | valutazione alla cieca con il modello locale come giudice |
| `config/config.json`, `config/config_difficili.json` | servizi e configurazioni delle due serie |
| `dati/richieste.json`, `dati/richieste_difficili.json` | le richieste con le risposte attese |
| `dati/risposte_cloud.json`, `dati/risposte_cloud_difficili.json` | risposte di Claude Opus 5.5 usate nel replay |
| `risultati/risultati.jsonl`, `risultati/risultati_difficili.jsonl` | risultati usati nella tesi |
| `risultati/tabelle.md`, `risultati/tabelle_difficili.md` | tabelle generate dai risultati |
| `risultati/valutazione_cieca.csv`, `risultati/chiave_valutazione.json`, `risultati/valutazioni.csv` | valutazione alla cieca di riassunti e codice |
| `risultati/log_locale.txt` | registro dell'esecuzione locale della prima serie |

Gli script si possono lanciare anche singolarmente, dalla cartella principale (`python -m benchmark.esegui_benchmark --help`). Attenzione però: lanciati così scrivono nei file dei risultati della tesi. `main.py` invece usa sempre la cartella `esecuzioni/`.

`benchmark/giudice_llm.py` non è nel menu perché aggiunge punteggi a `risultati/valutazioni.csv` e quindi cambierebbe i dati della tesi. Serve solo se si vuole aggiungere un altro valutatore.


## Note

I test sul codice eseguono il codice scritto dai modelli. Gira in un processo separato con un limite di 10 secondi, ma non in una sandbox: se si cambiano le richieste o i modelli conviene lanciarlo in un ambiente isolato.

La sperimentazione è volutamente piccola (poche decine di richieste, un solo modello per parte) e i suoi limiti sono elencati nel paragrafo 6.9. Il programma è pensato per essere riusato: si possono aggiungere richieste nei file JSON e provare altri modelli dalla sezione *Modelli e chiavi* dell'interfaccia web, oppure modificando i file di configurazione.
