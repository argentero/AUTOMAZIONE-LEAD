"""
config.py — Centralizza tutta la configurazione dal file .env
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── Google Places API ────────────────────────────────────────────────────────
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")
GOOGLE_PLACES_BASE_URL = "https://maps.googleapis.com/maps/api/place"

# ─── AI Provider ─────────────────────────────────────────────────────────────
AI_PROVIDER = os.getenv("AI_PROVIDER", "openai")  # "openai" | "anthropic" | "none"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# ─── Google Sheets ────────────────────────────────────────────────────────────
GOOGLE_SHEETS_ENABLED = os.getenv("GOOGLE_SHEETS_ENABLED", "false").lower() == "true"
GOOGLE_SHEETS_CREDENTIALS_FILE = os.getenv("GOOGLE_SHEETS_CREDENTIALS_FILE", "credentials.json")
GOOGLE_SHEETS_SPREADSHEET_ID = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID", "")
GOOGLE_SHEETS_WORKSHEET_NAME = os.getenv("GOOGLE_SHEETS_WORKSHEET_NAME", "Lead")

# ─── Export ───────────────────────────────────────────────────────────────────
CSV_OUTPUT_DIR = os.getenv("CSV_OUTPUT_DIR", "output")
CSV_FILENAME_PREFIX = os.getenv("CSV_FILENAME_PREFIX", "leads")

# ─── Rate Limiting ────────────────────────────────────────────────────────────
RATE_LIMIT_DELAY_SECONDS = float(os.getenv("RATE_LIMIT_DELAY_SECONDS", "0.5"))
MAX_RESULTS_PER_QUERY = int(os.getenv("MAX_RESULTS_PER_QUERY", "20"))

# ─── Agente / Agenzia ────────────────────────────────────────────────────────
AGENT_NAME = os.getenv("AGENT_NAME", "Riccardo Argentero")
AGENCY_NAME = os.getenv("AGENCY_NAME", "Sky Angels")
AGENCY_CITY = os.getenv("AGENCY_CITY", "Carmagnola")
AGENCY_PHONE = os.getenv("AGENCY_PHONE", "")

# ─── Logging ─────────────────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ─── Categorie ad alto valore (scoring bonus) ────────────────────────────────
HIGH_VALUE_CATEGORIES = [
    "dentista", "dentist", "studio dentistico",
    "avvocato", "avvocati", "studio legale",
    "commercialista", "studio commercialista",
    "idraulico", "plumber",
    "elettricista", "electrician",
    "carrozzeria", "auto repair",
    "ristorante", "restaurant",
    "hotel", "b&b", "bed and breakfast",
    "estetista", "centro estetico",
    "parrucchiere", "hairdresser",
    "fisioterapista", "physiotherapist",
    "medico", "clinica",
    "agenzia immobiliare", "real estate",
]

def validate_config():
    """Verifica che le configurazioni obbligatorie siano presenti."""
    errors = []
    if not GOOGLE_PLACES_API_KEY:
        errors.append("GOOGLE_PLACES_API_KEY mancante nel file .env")
    if AI_PROVIDER == "openai" and not OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY mancante (richiesto se AI_PROVIDER=openai)")
    if AI_PROVIDER == "anthropic" and not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY mancante (richiesto se AI_PROVIDER=anthropic)")
    if GOOGLE_SHEETS_ENABLED and not GOOGLE_SHEETS_SPREADSHEET_ID:
        errors.append("GOOGLE_SHEETS_SPREADSHEET_ID mancante")
    return errors
