"""
modules/export.py — Modulo F: Esportazione su CSV e Google Sheets

Salva i lead processati in formato CSV e/o Google Sheets.
"""

import os
import csv
import json
from datetime import datetime
from pathlib import Path
from src.config import (
    CSV_OUTPUT_DIR,
    CSV_FILENAME_PREFIX,
    GOOGLE_SHEETS_ENABLED,
    GOOGLE_SHEETS_CREDENTIALS_FILE,
    GOOGLE_SHEETS_SPREADSHEET_ID,
    GOOGLE_SHEETS_WORKSHEET_NAME,
)
from src.logger import get_logger

logger = get_logger(__name__)

# ─── Colonne Google Sheets / CSV (ordine e nomi header) ──────────────────────
COLUMNS = [
    ("name",              "Nome Attività"),
    ("keyword",           "Categoria Ricercata"),
    ("city",              "Città"),
    ("address",           "Indirizzo"),
    ("phone",             "Telefono"),
    ("website",           "Sito Web"),
    ("email",             "Email"),
    ("rating",            "Rating"),
    ("reviews_count",     "N. Recensioni"),
    ("lead_score",        "Score"),
    ("lead_priority",     "Priorità"),
    ("score_breakdown",   "Dettaglio Score"),
    ("maps_url",          "Google Maps URL"),
    ("place_id",          "Place ID"),
    ("opening_hours",     "Orari"),
    ("business_status",   "Stato Attività"),
    ("site_notes",        "Note Sito"),
    ("suggested_message", "Messaggio Suggerito"),
    ("stato_contatto",    "Stato Contatto"),       # Da compilare manualmente
    ("data_primo_contatto", "Data Primo Contatto"), # Da compilare manualmente
    ("data_follow_up",    "Data Follow-Up"),        # Da compilare manualmente
    ("note_manuali",      "Note"),                  # Da compilare manualmente
    ("acquisition_date",  "Data Acquisizione"),
]

# Stato contatto default
DEFAULT_STATUS = "Da contattare"


def _prepare_row(place: dict, keyword: str = "", city: str = "") -> dict:
    """Prepara un dizionario con i valori nelle giuste colonne."""
    row = {}
    for field_key, _ in COLUMNS:
        if field_key == "keyword":
            row[field_key] = keyword or place.get("keyword", "")
        elif field_key == "city":
            row[field_key] = city or place.get("city", "")
        elif field_key == "stato_contatto":
            row[field_key] = DEFAULT_STATUS
        elif field_key in ("data_primo_contatto", "data_follow_up", "note_manuali"):
            row[field_key] = ""
        elif field_key == "acquisition_date":
            row[field_key] = datetime.now().strftime("%Y-%m-%d %H:%M")
        elif field_key == "reviews_count":
            # Normalizza il campo recensioni (due possibili nomi dal Places API)
            row[field_key] = place.get("reviews_count") or place.get("user_ratings_total") or 0
        else:
            value = place.get(field_key, "")
            # Converti liste in stringa leggibile
            if isinstance(value, list):
                value = ", ".join(str(v) for v in value)
            row[field_key] = value if value is not None else ""
    return row


# ─── Export CSV ───────────────────────────────────────────────────────────────

def export_to_csv(
    places: list[dict],
    keyword: str = "",
    city: str = "",
    filename: str = "",
) -> str:
    """
    Esporta i lead in un file CSV.

    Args:
        places:   Lista di dizionari lead
        keyword:  Keyword della ricerca (per metadati)
        city:     Città della ricerca
        filename: Nome file opzionale (se vuoto, generato automaticamente)

    Returns:
        Path assoluto del file CSV creato.
    """
    # Crea cartella output se non esiste
    output_dir = Path(CSV_OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_keyword = keyword.replace(" ", "_").lower() if keyword else "query"
        safe_city = city.replace(" ", "_").lower() if city else "citta"
        filename = f"{CSV_FILENAME_PREFIX}_{safe_keyword}_{safe_city}_{timestamp}.csv"

    filepath = output_dir / filename
    headers = [col[1] for col in COLUMNS]  # Usa i nomi italiani come header

    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()

        for place in places:
            row = _prepare_row(place, keyword, city)
            # Mappa da chiavi interne agli header italiani
            italian_row = {}
            for field_key, header_name in COLUMNS:
                italian_row[header_name] = row.get(field_key, "")
            writer.writerow(italian_row)

    logger.info(f"CSV salvato: {filepath} ({len(places)} lead)")
    return str(filepath.absolute())


# ─── Export Google Sheets ─────────────────────────────────────────────────────

def export_to_sheets(
    places: list[dict],
    keyword: str = "",
    city: str = "",
    check_duplicates: bool = True,
) -> dict:
    """
    Esporta i lead su Google Sheets, con deduplicazione opzionale.

    Args:
        places:            Lista di dizionari lead
        keyword:           Keyword della ricerca
        city:              Città della ricerca
        check_duplicates:  Se True, non aggiunge righe con Place ID già presenti

    Returns:
        Dizionario con statistiche di export.
    """
    if not GOOGLE_SHEETS_ENABLED:
        logger.warning("Google Sheets non abilitato (GOOGLE_SHEETS_ENABLED=false)")
        return {"status": "disabled", "added": 0, "skipped": 0}

    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        logger.error(
            "Librerie Google Sheets non installate. "
            "Esegui: pip install gspread google-auth"
        )
        return {"status": "error", "message": "Librerie mancanti"}

    try:
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(
            GOOGLE_SHEETS_CREDENTIALS_FILE,
            scopes=scopes,
        )
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(GOOGLE_SHEETS_SPREADSHEET_ID)

    except FileNotFoundError:
        logger.error(f"File credenziali non trovato: {GOOGLE_SHEETS_CREDENTIALS_FILE}")
        return {"status": "error", "message": "credentials.json non trovato"}
    except Exception as e:
        logger.error(f"Errore connessione Google Sheets: {e}")
        return {"status": "error", "message": str(e)}

    # Apre o crea il foglio di lavoro
    try:
        worksheet = spreadsheet.worksheet(GOOGLE_SHEETS_WORKSHEET_NAME)
        logger.info(f"Foglio trovato: {GOOGLE_SHEETS_WORKSHEET_NAME}")
    except gspread.WorksheetNotFound:
        logger.info(f"Creazione foglio: {GOOGLE_SHEETS_WORKSHEET_NAME}")
        worksheet = spreadsheet.add_worksheet(
            title=GOOGLE_SHEETS_WORKSHEET_NAME,
            rows=1000,
            cols=len(COLUMNS),
        )
        # Intestazioni
        headers = [col[1] for col in COLUMNS]
        worksheet.append_row(headers)

    # Recupera Place ID già presenti (per deduplicazione)
    existing_place_ids = set()
    if check_duplicates:
        try:
            all_values = worksheet.get_all_values()
            if len(all_values) > 1:
                # Trova l'indice della colonna Place ID
                header_row = all_values[0]
                place_id_col_name = next(
                    (h for _, h in COLUMNS if _ == "place_id"), "Place ID"
                )
                try:
                    pid_index = header_row.index(place_id_col_name)
                    existing_place_ids = {row[pid_index] for row in all_values[1:] if len(row) > pid_index}
                    logger.info(f"Trovati {len(existing_place_ids)} lead già presenti nel foglio")
                except ValueError:
                    pass  # Colonna non trovata, skip dedup
        except Exception as e:
            logger.warning(f"Impossibile controllare duplicati: {e}")

    # Aggiunge le nuove righe
    added = 0
    skipped = 0
    rows_to_add = []

    for place in places:
        place_id = place.get("place_id", "")
        if check_duplicates and place_id and place_id in existing_place_ids:
            skipped += 1
            logger.debug(f"  Duplicato saltato: {place.get('name')}")
            continue

        row = _prepare_row(place, keyword, city)
        row_values = [str(row.get(field_key, "")) for field_key, _ in COLUMNS]
        rows_to_add.append(row_values)
        added += 1

    # Batch append (più efficiente)
    if rows_to_add:
        try:
            worksheet.append_rows(rows_to_add, value_input_option="USER_ENTERED")
            logger.info(
                f"Google Sheets aggiornato: +{added} lead aggiunti, {skipped} duplicati saltati"
            )
        except Exception as e:
            logger.error(f"Errore scrittura su Google Sheets: {e}")
            return {"status": "error", "message": str(e)}

    return {
        "status": "ok",
        "added": added,
        "skipped": skipped,
        "spreadsheet_id": GOOGLE_SHEETS_SPREADSHEET_ID,
        "worksheet": GOOGLE_SHEETS_WORKSHEET_NAME,
    }


def export_to_json(
    places: list[dict],
    filename: str = "",
) -> str:
    """
    Esporta i lead in formato JSON (utile per debug o integrazione n8n).

    Returns:
        Path assoluto del file JSON.
    """
    output_dir = Path(CSV_OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"leads_{timestamp}.json"

    filepath = output_dir / filename

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(places, f, ensure_ascii=False, indent=2, default=str)

    logger.info(f"JSON salvato: {filepath}")
    return str(filepath.absolute())
