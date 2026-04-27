"""
modules/details.py — Modulo B: Recupera dettagli completi di una singola attività

Usa Google Places Details API per ottenere: telefono, sito, orari, ecc.
"""

import time
import httpx
from src.config import (
    GOOGLE_PLACES_API_KEY,
    GOOGLE_PLACES_BASE_URL,
    RATE_LIMIT_DELAY_SECONDS,
)
from src.logger import get_logger

logger = get_logger(__name__)

# Campi da richiedere all'API (ogni campo ha un costo, minimizziamo)
# https://developers.google.com/maps/documentation/places/web-service/place-data-fields
PLACE_FIELDS = ",".join([
    "place_id",
    "name",
    "formatted_address",
    "formatted_phone_number",
    "international_phone_number",
    "website",
    "rating",
    "user_ratings_total",
    "opening_hours",
    "types",
    "url",               # Google Maps URL
    "business_status",
    "price_level",
])


def get_place_details(place_id: str, language: str = "it") -> dict | None:
    """
    Recupera i dettagli completi di un'attività tramite il suo Place ID.

    Args:
        place_id: Google Place ID dell'attività
        language: Lingua della risposta

    Returns:
        Dizionario con tutti i dettagli disponibili, oppure None in caso di errore.
    """
    if not GOOGLE_PLACES_API_KEY:
        raise ValueError("GOOGLE_PLACES_API_KEY non configurata.")

    params = {
        "place_id": place_id,
        "fields": PLACE_FIELDS,
        "language": language,
        "key": GOOGLE_PLACES_API_KEY,
    }

    try:
        response = httpx.get(
            f"{GOOGLE_PLACES_BASE_URL}/details/json",
            params=params,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()

    except httpx.HTTPError as e:
        logger.error(f"Errore HTTP per place_id {place_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Errore imprevisto per place_id {place_id}: {e}")
        return None

    status = data.get("status")
    if status != "OK":
        logger.warning(f"Dettagli non disponibili per {place_id}: {status}")
        return None

    result = data.get("result", {})

    # Estrae orari in formato leggibile
    opening_hours = result.get("opening_hours", {})
    weekday_text = opening_hours.get("weekday_text", [])
    hours_str = " | ".join(weekday_text) if weekday_text else ""

    # Costruisce Maps URL (usa quello restituito dall'API se disponibile)
    maps_url = result.get("url") or f"https://www.google.com/maps/place/?q=place_id:{place_id}"

    # Normalizza tipi (categorie Google)
    raw_types = result.get("types", [])
    # Rimuove tipi generici non informativi
    generic_types = {"establishment", "point_of_interest", "business"}
    meaningful_types = [t for t in raw_types if t not in generic_types]

    details = {
        "place_id": place_id,
        "name": result.get("name", ""),
        "address": result.get("formatted_address", ""),
        "phone": result.get("formatted_phone_number", ""),
        "phone_international": result.get("international_phone_number", ""),
        "website": result.get("website", ""),
        "rating": result.get("rating"),
        "reviews_count": result.get("user_ratings_total", 0),
        "opening_hours": hours_str,
        "types": meaningful_types,
        "types_raw": raw_types,
        "maps_url": maps_url,
        "business_status": result.get("business_status", ""),  # OPERATIONAL, CLOSED_TEMPORARILY, etc.
        "price_level": result.get("price_level"),  # 0-4
    }

    logger.debug(f"Dettagli recuperati per: {details['name']} ({place_id})")

    # Rate limiting
    time.sleep(RATE_LIMIT_DELAY_SECONDS)

    return details


def batch_get_details(
    places: list[dict],
    language: str = "it",
) -> list[dict]:
    """
    Recupera i dettagli per una lista di attività con gestione errori.

    Args:
        places:   Lista di dizionari con almeno 'place_id' e 'name'
        language: Lingua della risposta

    Returns:
        Lista di dizionari con dettagli completi (le attività con errori vengono saltate).
    """
    results = []
    total = len(places)

    for i, place in enumerate(places, 1):
        place_id = place.get("place_id")
        name = place.get("name", "N/A")

        logger.info(f"[{i}/{total}] Recupero dettagli: {name}")

        details = get_place_details(place_id, language)

        if details:
            # Mantiene i dati dalla ricerca iniziale come fallback
            merged = {**place, **details}
            results.append(merged)
        else:
            logger.warning(f"  → Saltato (errore dettagli): {name}")

    logger.info(f"Dettagli recuperati: {len(results)}/{total} attività")
    return results
