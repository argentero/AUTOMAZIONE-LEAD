"""
modules/search.py — Modulo A: Ricerca attività tramite Google Places API

Riceve keyword + città + raggio e restituisce lista di Place ID.
"""

import time
import httpx
from typing import Optional
from src.config import (
    GOOGLE_PLACES_API_KEY,
    GOOGLE_PLACES_BASE_URL,
    RATE_LIMIT_DELAY_SECONDS,
    MAX_RESULTS_PER_QUERY,
)
from src.logger import get_logger

logger = get_logger(__name__)


def search_places(
    keyword: str,
    city: str,
    radius_km: int = 15,
    max_results: int = MAX_RESULTS_PER_QUERY,
    language: str = "it",
) -> list[dict]:
    """
    Esegue una ricerca su Google Places API (Text Search).

    Args:
        keyword:     Tipo di attività, es. "idraulico"
        city:        Città, es. "Carmagnola"
        radius_km:   Raggio in km (usato per biasare i risultati)
        max_results: Numero massimo di risultati da restituire
        language:    Lingua dei risultati (default: italiano)

    Returns:
        Lista di dict con place_id e nome base.
    """
    if not GOOGLE_PLACES_API_KEY:
        raise ValueError("GOOGLE_PLACES_API_KEY non configurata.")

    query = f"{keyword} {city}"
    logger.info(f"Avvio ricerca: '{query}' | raggio: {radius_km} km | max: {max_results}")

    results = []
    next_page_token = None
    pages_fetched = 0
    max_pages = 3  # Google Places restituisce max 60 risultati (3 pagine × 20)

    while len(results) < max_results and pages_fetched < max_pages:
        params = {
            "query": query,
            "language": language,
            "key": GOOGLE_PLACES_API_KEY,
        }

        # Aggiunge token pagina successiva se disponibile
        if next_page_token:
            params["pagetoken"] = next_page_token
            # Google richiede un breve delay prima di usare il pagetoken
            time.sleep(2)

        try:
            response = httpx.get(
                f"{GOOGLE_PLACES_BASE_URL}/textsearch/json",
                params=params,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()

        except httpx.HTTPError as e:
            logger.error(f"Errore HTTP durante la ricerca: {e}")
            break
        except Exception as e:
            logger.error(f"Errore imprevisto durante la ricerca: {e}")
            break

        status = data.get("status")
        if status == "ZERO_RESULTS":
            logger.warning(f"Nessun risultato per: '{query}'")
            break
        elif status not in ("OK", "ZERO_RESULTS"):
            logger.error(f"Google Places API error: {status} — {data.get('error_message', '')}")
            break

        page_results = data.get("results", [])
        logger.info(f"Pagina {pages_fetched + 1}: trovati {len(page_results)} risultati")

        for place in page_results:
            if len(results) >= max_results:
                break
            results.append({
                "place_id": place.get("place_id"),
                "name": place.get("name"),
                "address": place.get("formatted_address", ""),
                "rating": place.get("rating"),
                "user_ratings_total": place.get("user_ratings_total", 0),
                "types": place.get("types", []),
                # Lat/lng per riferimento geografico
                "lat": place.get("geometry", {}).get("location", {}).get("lat"),
                "lng": place.get("geometry", {}).get("location", {}).get("lng"),
            })

        next_page_token = data.get("next_page_token")
        pages_fetched += 1

        if not next_page_token:
            break

        # Rate limiting: rispetta i limiti API
        time.sleep(RATE_LIMIT_DELAY_SECONDS)

    logger.info(f"Ricerca completata: {len(results)} attività trovate per '{query}'")
    return results


def deduplicate_places(
    new_places: list[dict],
    existing_ids: set[str],
) -> tuple[list[dict], int]:
    """
    Filtra i Place ID già presenti per evitare duplicati.

    Args:
        new_places:   Lista di nuovi risultati dalla ricerca
        existing_ids: Set di place_id già processati/salvati

    Returns:
        Tupla (lista filtrata, numero duplicati rimossi)
    """
    filtered = [p for p in new_places if p["place_id"] not in existing_ids]
    duplicates = len(new_places) - len(filtered)
    if duplicates > 0:
        logger.info(f"Rimossi {duplicates} duplicati dalla lista")
    return filtered, duplicates
