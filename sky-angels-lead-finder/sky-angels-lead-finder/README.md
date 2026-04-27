# Sky Angels Lead Finder 🔍

Sistema automatizzato per trovare e analizzare attività locali con schede Google Business Profile poco ottimizzate, sviluppato per l'agenzia **Sky Angels** di Carmagnola.

---

## Cosa fa

1. **Cerca** attività locali tramite Google Places API (es. "idraulici a Carmagnola")
2. **Recupera** i dettagli completi di ogni attività (telefono, sito, rating, recensioni, orari)
3. **Analizza** il sito web (se presente): HTTPS, meta tag, CTA, email di contatto
4. **Calcola** un lead score basato su segnali di ottimizzabilità
5. **Classifica** i lead in Alta / Media / Bassa priorità
6. **Genera** messaggi personalizzati WhatsApp/email in italiano (tramite AI o template)
7. **Esporta** tutto su CSV e/o Google Sheets
8. **Si integra** con n8n via API REST

---

## Requisiti

- Python 3.11+
- Google Places API key (obbligatoria)
- OpenAI API key **oppure** Anthropic API key (opzionale, per messaggi AI)
- Credenziali Google Service Account (opzionale, per Google Sheets)

---

## Installazione rapida

```bash
# 1. Clona il repository
git clone https://github.com/tuoaccount/sky-angels-lead-finder.git
cd sky-angels-lead-finder

# 2. Installa dipendenze
pip install -r requirements.txt

# 3. Crea il file .env
cp .env.example .env

# 4. Modifica .env con le tue API key
nano .env  # oppure apri con il tuo editor

# 5. Verifica configurazione
python -m src.main --validate
```

---

## Configurazione API

### Google Places API (obbligatoria)

1. Vai su [Google Cloud Console](https://console.cloud.google.com/)
2. Crea un nuovo progetto (o usa uno esistente)
3. Abilita **Places API** (cerca "Places API" nella libreria API)
4. Vai su **Credenziali** → **Crea credenziale** → **Chiave API**
5. Copia la chiave nel file `.env` come `GOOGLE_PLACES_API_KEY`

> **Costi indicativi:**
> - Text Search: ~$0.032 per richiesta
> - Place Details: ~$0.017 per richiesta
> - 20 attività complete = circa $1.00
> - Google offre $200/mese gratuiti = ~100 sessioni di 20 attività

### OpenAI (opzionale, per messaggi AI)

1. Vai su [platform.openai.com](https://platform.openai.com/)
2. Crea una API key
3. Aggiungila in `.env` come `OPENAI_API_KEY`
4. Imposta `AI_PROVIDER=openai`

> **Costo:** circa $0.002 per messaggio con `gpt-4o-mini`

### Anthropic Claude (alternativa a OpenAI)

1. Vai su [console.anthropic.com](https://console.anthropic.com/)
2. Crea una API key
3. Aggiungila in `.env` come `ANTHROPIC_API_KEY`
4. Imposta `AI_PROVIDER=anthropic`

### Senza AI (template locale, gratis)

Imposta `AI_PROVIDER=none` nel `.env`. I messaggi vengono generati con template predefiniti, senza costi.

---

## Configurazione Google Sheets (opzionale)

1. Vai su [Google Cloud Console](https://console.cloud.google.com/)
2. Crea un **Service Account**:
   - IAM e amministrazione → Account di servizio → Crea account
   - Scarica il file JSON delle credenziali
   - Rinominalo `credentials.json` e mettilo nella cartella del progetto
3. Crea un Google Sheets e copia l'ID dall'URL:
   - `https://docs.google.com/spreadsheets/d/`**`1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms`**`/edit`
4. Condividi il foglio con l'email del Service Account (quella nel file JSON)
5. Configura `.env`:
   ```
   GOOGLE_SHEETS_ENABLED=true
   GOOGLE_SHEETS_CREDENTIALS_FILE=credentials.json
   GOOGLE_SHEETS_SPREADSHEET_ID=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
   ```

---

## Utilizzo

### Singola ricerca

```bash
# Cerca idraulici a Carmagnola
python -m src.main --keyword idraulico --city Carmagnola

# Con raggio personalizzato e più risultati
python -m src.main --keyword dentista --city Torino --radius 20 --max-results 30

# Solo CSV (senza Google Sheets)
python -m src.main --keyword ristorante --city Carmagnola --no-sheets

# Senza messaggi AI (più veloce, zero costi AI)
python -m src.main --keyword serramenti --city Carmagnola --skip-messages

# Senza analisi siti web (molto più veloce)
python -m src.main --keyword parrucchiere --city Carmagnola --skip-enrichment
```

### Batch (multiple query)

```bash
# Usa il file di esempio
python -m src.main --batch examples/batch_queries.json

# Batch personalizzato
python -m src.main --batch mie_query.json --no-sheets
```

**Formato file batch JSON:**
```json
[
  {"keyword": "idraulico", "city": "Carmagnola", "radius_km": 15, "max_results": 20},
  {"keyword": "elettricista", "city": "Carmagnola"},
  {"keyword": "dentista", "city": "Moncalieri", "radius_km": 10}
]
```

### Opzioni CLI complete

```
--keyword, -k     Categoria (es. idraulico)            [obbligatorio]
--city, -c        Città (es. Carmagnola)                [obbligatorio]
--radius, -r      Raggio in km                          [default: 15]
--max-results, -n Numero max risultati                  [default: 20]
--batch, -b       File JSON con lista query             [alternativo a --keyword]
--no-csv          Non salvare CSV
--no-sheets       Non esportare su Google Sheets
--json            Salva anche output JSON (debug)
--skip-enrichment Non analizzare siti web
--skip-messages   Non generare messaggi AI
--validate        Verifica configurazione .env
```

---

## Struttura del progetto

```
sky-angels-lead-finder/
├── src/
│   ├── modules/
│   │   ├── search.py        # Modulo A: Ricerca Google Places
│   │   ├── details.py       # Modulo B: Dettagli attività
│   │   ├── enrichment.py    # Modulo C: Analisi siti web
│   │   ├── scoring.py       # Modulo D: Lead scoring
│   │   ├── messages.py      # Modulo E: Generazione messaggi
│   │   └── export.py        # Modulo F: Export CSV/Sheets
│   ├── main.py              # Orchestratore principale + CLI
│   ├── api.py               # Server FastAPI per n8n
│   ├── config.py            # Configurazione centralizzata
│   └── logger.py            # Logger standard
├── n8n/
│   └── workflow.json        # Workflow n8n importabile
├── examples/
│   ├── batch_queries.json   # Query di esempio per batch
│   └── sample_output.json   # Output di esempio
├── output/                  # CSV generati (creata automaticamente)
├── .env.example             # Template configurazione
├── requirements.txt
├── Makefile
└── README.md
```

---

## Integrazione con n8n

### Setup

1. **Avvia il server API:**
   ```bash
   python -m src.api
   # oppure
   make serve
   ```
   Il server sarà disponibile su `http://localhost:8000`

2. **Importa il workflow:**
   - Apri n8n
   - Menu → **Import from file**
   - Seleziona `n8n/workflow.json`

3. **Configura le credenziali n8n** (se usi Telegram):
   - Aggiungi le credenziali Telegram Bot nel vault n8n
   - Inserisci `TELEGRAM_CHAT_ID` nelle variabili d'ambiente n8n

### Endpoints API

| Metodo | Endpoint | Descrizione |
|--------|----------|-------------|
| GET | `/health` | Stato del server |
| POST | `/search` | Singola ricerca |
| POST | `/batch` | Ricerca multipla |
| GET | `/list-exports` | Lista file CSV |
| GET | `/download/{filename}` | Scarica CSV |

### Chiamata da n8n (HTTP Request node)

**Singola ricerca:**
```json
POST http://localhost:8000/search
Content-Type: application/json

{
  "keyword": "idraulico",
  "city": "Carmagnola",
  "radius_km": 15,
  "max_results": 20,
  "export_csv": true,
  "export_sheets": true,
  "skip_messages": false
}
```

**Batch:**
```json
POST http://localhost:8000/batch
Content-Type: application/json

{
  "queries": [
    {"keyword": "idraulico", "city": "Carmagnola"},
    {"keyword": "dentista", "city": "Carmagnola"}
  ],
  "export_csv": true,
  "export_sheets": true
}
```

### Protezione API (opzionale)

Aggiungi nel `.env`:
```
API_SECRET_KEY=la-tua-chiave-segreta
```

Poi in n8n, aggiungi l'header:
```
X-Api-Key: la-tua-chiave-segreta
```

---

## Lead Score — Come funziona

| Segnale | Punti |
|---------|-------|
| Nessun sito web | +4 |
| Categoria ad alto valore (dentista, idraulico, ecc.) | +2 |
| Meno di 5 recensioni | +3 |
| Meno di 10 recensioni | +2 |
| Rating sotto 3.0 | +3 |
| Rating tra 3.0 e 4.0 | +2 |
| Nessun rating | +2 |
| Sito senza HTTPS | +1 |
| Meta description mancante | +1 |
| Nessuna CTA visibile | +1 |
| Contenuto sito scarso | +2 |
| Nessun telefono | +1 |
| Attività temporaneamente chiusa | -2 |

**Classificazione:**
- **Alta priorità:** score ≥ 8
- **Media priorità:** score 4–7
- **Bassa priorità:** score < 4

---

## Colonne Google Sheets / CSV

| Colonna | Descrizione |
|---------|-------------|
| Nome Attività | Nome dell'attività su Google |
| Categoria Ricercata | Keyword della ricerca (es. idraulico) |
| Città | Città della ricerca |
| Indirizzo | Indirizzo completo |
| Telefono | Numero di telefono |
| Sito Web | URL sito web |
| Email | Email trovata sul sito |
| Rating | Valutazione Google (1-5) |
| N. Recensioni | Numero totale recensioni |
| Score | Punteggio lead (più alto = migliore) |
| Priorità | Alta / Media / Bassa |
| Dettaglio Score | Descrizione dei punti assegnati |
| Google Maps URL | Link diretto alla scheda |
| Place ID | ID univoco Google Places |
| Orari | Orari di apertura |
| Stato Attività | OPERATIONAL / CLOSED_TEMPORARILY |
| Note Sito | Valutazione qualità sito |
| Messaggio Suggerito | Messaggio WhatsApp/email pronto |
| Stato Contatto | *Da compilare manualmente* |
| Data Primo Contatto | *Da compilare manualmente* |
| Data Follow-Up | *Da compilare manualmente* |
| Note | *Da compilare manualmente* |
| Data Acquisizione | Data/ora della ricerca |

---

## Deduplicazione

Il sistema evita automaticamente di salvare lead già presenti:

- **In modalità batch:** i Place ID vengono condivisi tra tutte le query della sessione
- **Su Google Sheets:** controlla il foglio prima di inserire e salta i Place ID già presenti
- **Su CSV:** ogni run genera un file separato (i duplicati tra file vanno gestiti manualmente)

---

## Esempi di messaggi generati

**Attività senza sito (artigiano):**
```
Ciao,

Sono Riccardo Argentero di Sky Angels, un'agenzia di marketing di Carmagnola.

Ti scrivo perché ho notato che non hai un sito web e hai solo 4 recensioni 
su Google con un rating di 3.8/5.

Ti offro una consulenza gratuita di 10-15 minuti per capire come puoi fare 
più clienti grazie a Google, senza impegno.

Ti va di fare due chiacchiere?

Riccardo Argentero — Sky Angels
📞 +39 011 000 0000
```

**Azienda strutturata (SRL):**
```
Buongiorno,

Sono Riccardo Argentero di Sky Angels, agenzia di marketing digitale 
di Carmagnola.

Analizzando le attività della zona, ho analizzato la vostra presenza 
online e il sito presenta alcune lacune: assenza HTTPS, meta description 
mancante e nessuna call-to-action visibile.

Offriamo una consulenza gratuita di 10-15 minuti per vedere insieme 
come migliorare la vostra visibilità su Google.

Siete disponibili per una breve chiamata questa settimana?

Cordiali saluti,
Riccardo Argentero
Sky Angels
```

---

## Risoluzione problemi

**"GOOGLE_PLACES_API_KEY mancante"**
→ Copia `.env.example` in `.env` e compila la chiave Google Places.

**"REQUEST_DENIED" dalla Google Places API**
→ Verifica che la chiave sia abilitata per "Places API" nella console Google Cloud.

**"Timeout caricamento sito"**
→ Normale per siti lenti. Il sistema lo segnala e continua.

**"File credenziali non trovato: credentials.json"**
→ Scarica il file JSON del Service Account e mettilo nella cartella root.

**Nessun risultato dalla ricerca**
→ Prova con una query più generica o riduci il raggio. Verifica che l'API key sia attiva.

---

## Costi stimati per uso reale

| Scenario | Costo stimato |
|----------|---------------|
| 1 query (20 attività) con dettagli | ~$1.00 |
| Batch 6 query (100 attività) | ~$5.00 |
| + Messaggi AI (gpt-4o-mini, 80 messaggi) | +$0.16 |
| Budget mensile Google ($200 gratuiti) | ~200 sessioni da 20 attività |

---

## Contribuire

Questo progetto è sviluppato per uso interno di Sky Angels.  
Per modifiche o miglioramenti, apri una issue o una pull request.

---

## Licenza

MIT — Uso libero per la propria agenzia.

---

*Sviluppato per Sky Angels — Agenzia di marketing locale, Carmagnola (TO)*
