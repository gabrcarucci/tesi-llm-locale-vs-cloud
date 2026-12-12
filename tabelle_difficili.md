# Seconda serie di richieste (difficoltà più elevata)

Esecuzioni valide: 140. Locale diretto: 60, Locale pipeline: 24, Locale diretto con ragionamento: 20, Locale pipeline con ragionamento: 8, Cloud diretto: 20, Cloud pipeline: 8

## Qualità per categoria

| Categoria | Configurazione | Risposte corrette (%) | Formato valido (%) | Campi corretti (%) | Test del codice superati (%) | n |
|---|---|---|---|---|---|---|
| conoscenza | Locale diretto | 58 | – | – | – | 12 |
| conoscenza | Locale diretto con ragionamento | 100 | – | – | – | 4 |
| conoscenza | Cloud diretto | 100 | – | – | – | 4 |
| ragionamento | Locale diretto | 100 | – | – | – | 12 |
| ragionamento | Locale diretto con ragionamento | 100 | – | – | – | 4 |
| ragionamento | Cloud diretto | 100 | – | – | – | 4 |
| classificazione | Locale diretto | 100 | 100 | – | – | 12 |
| classificazione | Locale pipeline | 100 | 100 | – | – | 12 |
| classificazione | Locale diretto con ragionamento | 100 | 100 | – | – | 4 |
| classificazione | Locale pipeline con ragionamento | 100 | 100 | – | – | 4 |
| classificazione | Cloud diretto | 100 | 100 | – | – | 4 |
| classificazione | Cloud pipeline | 100 | 100 | – | – | 4 |
| estrazione | Locale diretto | 67 | 0 | 94 | – | 12 |
| estrazione | Locale pipeline | 50 | 100 | 87 | – | 12 |
| estrazione | Locale diretto con ragionamento | 100 | 0 | 100 | – | 4 |
| estrazione | Locale pipeline con ragionamento | 75 | 100 | 97 | – | 4 |
| estrazione | Cloud diretto | 100 | 0 | 100 | – | 4 |
| estrazione | Cloud pipeline | 100 | 100 | 100 | – | 4 |
| codice | Locale diretto | 67 | – | – | 89 | 12 |
| codice | Locale diretto con ragionamento | 75 | – | – | 75 | 4 |
| codice | Cloud diretto | 100 | – | – | 100 | 4 |

## Totale sulle richieste della serie

| Configurazione | Risposte corrette (%) | n |
|---|---|---|
| Locale diretto | 78 | 60 |
| Locale pipeline | 75 | 24 |
| Locale diretto con ragionamento | 95 | 20 |
| Locale pipeline con ragionamento | 88 | 8 |
| Cloud diretto | 100 | 20 |
| Cloud pipeline | 100 | 8 |

## Prestazioni e consumi (mediana)

| Configurazione | TTFT (s) | Durata (s) | Token in uscita | Chiamate (media) | Costo medio per richiesta |
|---|---|---|---|---|---|
| Locale diretto | 0,32 | 3,28 | 300 | 1,00 | 0,00043 |
| Locale pipeline | 0,42 | 1,10 | 63 | 1,00 | 0,00009 |
| Locale diretto con ragionamento | 19,12 | 23,37 | 1.778 | 1,00 | 0,00167 |
| Locale pipeline con ragionamento | 11,51 | 11,84 | 1.580 | 1,00 | 0,00073 |
| Cloud diretto | n.d. | n.d. | 123 | 1,00 | 0,00498 |
| Cloud pipeline | n.d. | n.d. | 52 | 1,00 | 0,00319 |

## Risposte non corrette

- COD-5 Locale diretto #1: test 9/10 
- COD-5 Locale diretto #2: test 9/10 
- COD-5 Locale diretto #3: test 6/10 
- COD-5 Locale diretto con ragionamento #1: test 0/10 codice non trovato
- COD-8 Locale diretto #1: test 1/3 
- CON-5 Locale diretto #1: risposta 'Grandi', attesa 'agnesi'
- CON-5 Locale diretto #3: risposta 'Giuliano', attesa 'agnesi'
- CON-7 Locale diretto #1: risposta 'Ferrari', attesa 'perotto'
- CON-7 Locale diretto #2: risposta 'Ferrari', attesa 'perotto'
- CON-7 Locale diretto #3: risposta 'Zamparo', attesa 'perotto'
- EST-6 Locale diretto #3: imponibile: 5962.0 invece di 3500.9; iva: 1311.64 invece di 770.2; totale: 7273.64 invece di 4271.1
- EST-6 Locale pipeline #1: imponibile: 3563.5 invece di 3500.9; iva: 783.97 invece di 770.2; totale: 4347.47 invece di 4271.1
- EST-6 Locale pipeline #2: imponibile: 3539.25 invece di 3500.9; iva: 778.635 invece di 770.2; totale: 4317.885 invece di 4271.1
- EST-6 Locale pipeline #3: imponibile: 3566.5 invece di 3500.9; iva: 784.63 invece di 770.2; totale: 4351.13 invece di 4271.1
- EST-8 Locale diretto #1: data_fine: '2028-02-28' invece di '2028-02-29'
- EST-8 Locale diretto #2: data_fine: '2028-02-28' invece di '2028-02-29'
- EST-8 Locale diretto #3: data_fine: '2028-02-28' invece di '2028-02-29'
- EST-8 Locale pipeline #1: data_fine: '2028-02-28' invece di '2028-02-29'
- EST-8 Locale pipeline #2: data_fine: '2027-02-28' invece di '2028-02-29'
- EST-8 Locale pipeline #3: data_fine: '2027-02-28' invece di '2028-02-29'
- EST-8 Locale pipeline con ragionamento #1: data_fine: '2028-02-28' invece di '2028-02-29'

## Formato non valido

- EST-5 Locale diretto #1: "Ecco l'analisi dei dati estratti dal testo per la costruzione dell'ogg"
- EST-5 Locale diretto #2: "Ecco l'analisi dei dati estratti dal testo per la costruzione dell'ogg"
- EST-5 Locale diretto #3: 'Ecco l\'analisi dei dati estratti dal testo:\n\n1.  **Azienda**: "Officin'
- EST-6 Locale diretto #1: 'Ecco il calcolo dettagliato per estrarre i dati richiesti:\n\n1.  **Dati'
- EST-6 Locale diretto #2: 'Ecco il calcolo dettagliato per estrarre i dati richiesti:\n\n1.  **Dati'
- EST-6 Locale diretto #3: '```json\n{\n  "numero_fattura": "2026/A/0093",\n  "data_fattura": "2026-0'
- EST-7 Locale diretto #1: "Ecco l'analisi dei dati estratti dal testo per compilare il JSON richi"
- EST-7 Locale diretto #2: "Ecco l'analisi dei dati estratti dal testo per compilare il JSON richi"
- EST-7 Locale diretto #3: "Ecco l'analisi dei dati estratti dal testo per compilare il JSON richi"
- EST-8 Locale diretto #1: "Ecco l'analisi dei dati estratti dal contratto:\n\n1.  **numero_contratt"
- EST-8 Locale diretto #2: '```json\n{\n  "numero_contratto": "CM-2026-58",\n  "fornitore": "Idroterm'
- EST-8 Locale diretto #3: '```json\n{\n  "numero_contratto": "CM-2026-58",\n  "fornitore": "Idroterm'
- EST-5 Cloud diretto #1: '```json\n{\n  "azienda": "Officine Brenta S.r.l.",\n  "data_evento": "202'
- EST-6 Cloud diretto #1: '```json\n{\n  "numero_fattura": "2026/A/0093",\n  "data_fattura": "2026-0'
- EST-7 Cloud diretto #1: '```json\n{\n  "numero_ordine": "77-4410",\n  "cliente": "Matteo Ferrandi"'
- EST-8 Cloud diretto #1: '```json\n{\n  "numero_contratto": "CM-2026-58",\n  "fornitore": "Idroterm'
- EST-5 Locale diretto con ragionamento #1: '\n\n```json\n{\n  "azienda": "Officine Brenta S.r.l.",\n  "data_evento": "2'
- EST-6 Locale diretto con ragionamento #1: '\n\n```json\n{\n  "numero_fattura": "2026/A/0093",\n  "data_fattura": "2026'
- EST-7 Locale diretto con ragionamento #1: '\n\n```json\n{\n  "numero_ordine": "77-4410",\n  "cliente": "Matteo Ferrand'
- EST-8 Locale diretto con ragionamento #1: '\n\n```json\n{\n  "numero_contratto": "CM-2026-58",\n  "fornitore": "Idrote'
