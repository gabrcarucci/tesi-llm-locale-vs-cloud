# Tabelle del Capitolo 6

Esecuzioni valide: 128. Locale diretto: 72, Locale pipeline: 24, Cloud diretto: 24, Cloud pipeline: 8

## Tabella 6.4 – Prestazioni per configurazione (mediana delle esecuzioni)

| Configurazione | TTFT (s) | Durata (s) | Durata p95 (s) | Token/s generazione | Token/s complessivi | Chiamate (media) |
|---|---|---|---|---|---|---|
| Locale diretto | 0,34 | 1,54 | 3,70 | 100,7 | 57,9 | 1,00 |
| Locale pipeline | 0,36 | 1,39 | 9,07 | 104,4 | 36,3 | 1,00 |
| Cloud diretto | n.d. | n.d. | n.d. | n.d. | n.d. | 1,00 |
| Cloud pipeline | n.d. | n.d. | n.d. | n.d. | n.d. | 1,00 |

### Dettaglio: durata mediana (s) e token in uscita mediani per categoria

| Configurazione | conoscenza | ragionamento | classificazione | estrazione | riassunto | codice |
|---|---|---|---|---|---|---|
| Locale diretto | 1,32 s / 42 tok | 1,96 s / 160 tok | 0,35 s / 3 tok | 1,82 s / 116 tok | 1,41 s / 84 tok | 2,08 s / 156 tok |
| Locale pipeline | – | – | 0,57 s / 15 tok | 1,64 s / 110 tok | – | – |
| Cloud diretto | n.d. s / 38 tok | n.d. s / 62 tok | n.d. s / 2 tok | n.d. s / 118 tok | n.d. s / 142 tok | n.d. s / 270 tok |
| Cloud pipeline | – | – | n.d. s / 9 tok | n.d. s / 94 tok | – | – |

### Dettaglio: TTFT

- Locale diretto: mediana 0,34 s, p95 1,46 s, min 0,22 s, max 41,78 s
- Locale pipeline: mediana 0,36 s, p95 1,51 s, min 0,26 s, max 1,68 s

## Tabella 6.5 – Qualità nelle categorie a valutazione automatica

| Categoria | Configurazione | Risposte corrette (%) | Formato valido (%) | Campi corretti (%) | n |
|---|---|---|---|---|---|
| Conoscenza | Locale diretto | 100 | – | – | 12 |
| Conoscenza | Cloud diretto | 100 | – | – | 4 |
| Ragionamento | Locale diretto | 100 | – | – | 12 |
| Ragionamento | Cloud diretto | 100 | – | – | 4 |
| Classificazione | Locale diretto | 100 | 100 | – | 12 |
| Classificazione | Locale pipeline | 100 | 100 | – | 12 |
| Classificazione | Cloud diretto | 100 | 100 | – | 4 |
| Classificazione | Cloud pipeline | 100 | 100 | – | 4 |
| Estrazione | Locale diretto | 100 | 0 | 100 | 12 |
| Estrazione | Locale pipeline | 100 | 100 | 100 | 12 |
| Estrazione | Cloud diretto | 100 | 0 | 100 | 4 |
| Estrazione | Cloud pipeline | 100 | 100 | 100 | 4 |

### Dettaglio errori (categorie automatiche)

- Locale diretto EST-1 #1: formato non valido
- Locale diretto EST-1 #2: formato non valido
- Locale diretto EST-1 #3: formato non valido
- Locale diretto EST-2 #1: formato non valido
- Locale diretto EST-2 #2: formato non valido
- Locale diretto EST-2 #3: formato non valido
- Locale diretto EST-3 #1: formato non valido
- Locale diretto EST-3 #2: formato non valido
- Locale diretto EST-3 #3: formato non valido
- Locale diretto EST-4 #1: formato non valido
- Locale diretto EST-4 #2: formato non valido
- Locale diretto EST-4 #3: formato non valido
- Cloud diretto EST-1 #1: formato non valido
- Cloud diretto EST-2 #1: formato non valido
- Cloud diretto EST-3 #1: formato non valido
- Cloud diretto EST-4 #1: formato non valido

### Pipeline: tentativi necessari

- Locale pipeline: 1 chiamata: 24
- Cloud pipeline: 1 chiamata: 8

## Test automatici sul codice

| Configurazione | COD-1 | COD-2 | COD-3 | COD-4 | Test superati (%) |
|---|---|---|---|---|---|
| Locale diretto | 7/7, 7/7, 7/7 | 6/6, 6/6, 6/6 | 3/3, 3/3, 3/3 | 4/4, 4/4, 4/4 | 100 |
| Cloud diretto | 7/7 | 6/6 | 3/3 | 4/4 | 100 |

## Tabella 6.6 – Punteggi medi della valutazione (scala 1-5)

Valutatori: Claude Opus 5.5, Qwen3.6-35B-A3B (locale); per ogni risposta si usa la media dei valutatori.

| Categoria | Locale diretto | Cloud diretto |
|---|---|---|
| Riassunto | 4,5 | 5,0 |
| Codice | 5,0 | 5,0 |

### Dettaglio per valutatore

- Claude Opus 5.5, codice: Cloud diretto 5,00, Locale diretto 5,00
- Claude Opus 5.5, riassunto: Locale diretto 4,00, Cloud diretto 5,00
- Qwen3.6-35B-A3B (locale), codice: Cloud diretto 5,00, Locale diretto 5,00
- Qwen3.6-35B-A3B (locale), riassunto: Locale diretto 5,00, Cloud diretto 5,00

### Dettaglio per richiesta (media)

- COD-1: Locale diretto 5,00, Cloud diretto 5,00
- COD-2: Locale diretto 5,00, Cloud diretto 5,00
- COD-3: Locale diretto 5,00, Cloud diretto 5,00
- COD-4: Locale diretto 5,00, Cloud diretto 5,00
- RIA-1: Locale diretto 4,50, Cloud diretto 5,00
- RIA-2: Locale diretto 4,67, Cloud diretto 5,00
- RIA-3: Locale diretto 4,50, Cloud diretto 5,00
- RIA-4: Locale diretto 4,33, Cloud diretto 5,00

## Tabella 6.7 – Consumo di token e costo per richiesta

| Configurazione | Token in ingresso (media) | Token in uscita (media) | Costo medio per richiesta | Costo per 1.000 richieste |
|---|---|---|---|---|
| Locale diretto | 169 | 98 | 0,00012 € | 0,12 € |
| Locale pipeline | 464 | 62 | 0,00010 € | 0,10 € |
| Cloud diretto | 157 | 109 | 0,00281 $ | 2,81 $ |
| Cloud pipeline | 447 | 52 | 0,00282 $ | 2,82 $ |

Nota: le configurazioni cloud sono confrontate solo sulle richieste effettivamente eseguite; le configurazioni pipeline comprendono solo classificazione ed estrazione.

## Elementi per il volume di pareggio

- Locale diretto: rapporto token ingresso/uscita = 1,72; token in uscita per secondo di elaborazione (sequenziale) = 40,9; velocità di generazione mediana = 100,7 token/s
- Capacità mensile (730 h, una richiesta alla volta): 107,4 milioni di token in uscita; 1.095.009 richieste
- Token totali (ingresso+uscita) per secondo di elaborazione: 111,4
- Cloud diretto: rapporto ingresso/uscita = 1,44; prezzo medio ponderato = 10,55 $ per milione di token; V* = 133 / p = 12,6 milioni di token/mese; richieste di pareggio = 47.365 al mese
- Cloud pipeline: rapporto ingresso/uscita = 8,67; prezzo medio ponderato = 5,65 $ per milione di token; V* = 133 / p = 23,5 milioni di token/mese; richieste di pareggio = 47.213 al mese
- Locale diretto: costo per richiesta a pieno utilizzo = 0,000121 €
- Locale pipeline: costo per richiesta a pieno utilizzo = 0,000103 €
