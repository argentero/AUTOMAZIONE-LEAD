"""
modules/scoring.py — Modulo D: Calcolo del Lead Score e classificazione priorità

Assegna un punteggio a ogni attività in base alla sua "ottimizzabilità".
Più alto è il punteggio, più l'attività è un buon prospect.
"""

from src.config import HIGH_VALUE_CATEGORIES
from src.logger import get_logger

logger = get_logger(__name__)


# ─── Soglie di classificazione ───────────────────────────────────────────────
PRIORITY_HIGH_THRESHOLD = 8    # Score >= 8 → Alta priorità
PRIORITY_MEDIUM_THRESHOLD = 4  # Score 4-7 → Media priorità
                                # Score < 4  → Bassa priorità

# ─── Punteggi per singolo segnale ────────────────────────────────────────────
SCORE_RULES = {
    "no_website": 4,              # Nessun sito web
    "no_phone": 1,                # Numero di telefono assente
    "low_reviews": 2,             # Meno di 10 recensioni
    "very_low_reviews": 3,        # Meno di 5 recensioni
    "low_rating": 2,              # Rating sotto 4.0
    "very_low_rating": 3,         # Rating sotto 3.0
    "no_rating": 2,               # Nessun rating (nessuna recensione)
    "high_value_category": 2,     # Categoria ad alto valore commerciale
    "site_no_https": 1,           # Sito senza HTTPS
    "site_no_meta": 1,            # Sito senza meta description
    "site_no_cta": 1,             # Sito senza CTA visibili
    "site_poor_content": 2,       # Sito con contenuto molto scarso
    "no_email_found": 1,          # Email non trovata (difficile contattarli online)
    "temporarily_closed": -2,     # Attività temporaneamente chiusa (meno priorità)
}


def calculate_score(place: dict) -> dict:
    """
    Calcola il lead score per un'attività.

    Args:
        place: Dizionario con tutti i dati dell'attività (dettagli + enrichment)

    Returns:
        Dizionario con score, priorità e breakdown dei punti.
    """
    score = 0
    breakdown = []

    # ── 1. Sito web ───────────────────────────────────────────────────────────
    has_website = bool(place.get("website", "").strip())

    if not has_website:
        score += SCORE_RULES["no_website"]
        breakdown.append(f"Nessun sito web (+{SCORE_RULES['no_website']})")
    else:
        # Analizza qualità del sito
        site_quality = place.get("site_quality_score", 0)
        site_issues = place.get("site_quality_issues", [])

        if not place.get("site_has_https"):
            score += SCORE_RULES["site_no_https"]
            breakdown.append(f"Sito senza HTTPS (+{SCORE_RULES['site_no_https']})")

        if not place.get("site_has_meta_description"):
            score += SCORE_RULES["site_no_meta"]
            breakdown.append(f"Meta description mancante (+{SCORE_RULES['site_no_meta']})")

        if not place.get("site_has_cta"):
            score += SCORE_RULES["site_no_cta"]
            breakdown.append(f"Nessuna CTA (+{SCORE_RULES['site_no_cta']})")

        if site_quality >= 4:
            score += SCORE_RULES["site_poor_content"]
            breakdown.append(f"Sito con contenuto scarso (+{SCORE_RULES['site_poor_content']})")

    # ── 2. Telefono ───────────────────────────────────────────────────────────
    has_phone = bool(place.get("phone", "").strip())
    if not has_phone:
        score += SCORE_RULES["no_phone"]
        breakdown.append(f"Nessun telefono trovato (+{SCORE_RULES['no_phone']})")

    # ── 3. Recensioni ─────────────────────────────────────────────────────────
    reviews = place.get("reviews_count") or place.get("user_ratings_total") or 0
    rating = place.get("rating")

    if reviews == 0 and rating is None:
        score += SCORE_RULES["no_rating"]
        breakdown.append(f"Nessuna recensione (+{SCORE_RULES['no_rating']})")
    elif reviews < 5:
        score += SCORE_RULES["very_low_reviews"]
        breakdown.append(f"Molto poche recensioni (<5) (+{SCORE_RULES['very_low_reviews']})")
    elif reviews < 10:
        score += SCORE_RULES["low_reviews"]
        breakdown.append(f"Poche recensioni (<10) (+{SCORE_RULES['low_reviews']})")

    # ── 4. Rating ─────────────────────────────────────────────────────────────
    if rating is not None:
        if rating < 3.0:
            score += SCORE_RULES["very_low_rating"]
            breakdown.append(f"Rating molto basso (<3.0) (+{SCORE_RULES['very_low_rating']})")
        elif rating < 4.0:
            score += SCORE_RULES["low_rating"]
            breakdown.append(f"Rating basso (<4.0) (+{SCORE_RULES['low_rating']})")

    # ── 5. Categoria ad alto valore ───────────────────────────────────────────
    types = place.get("types", [])
    name_lower = place.get("name", "").lower()
    all_text = " ".join(types + [name_lower])

    is_high_value = any(cat.lower() in all_text for cat in HIGH_VALUE_CATEGORIES)
    if is_high_value:
        score += SCORE_RULES["high_value_category"]
        breakdown.append(f"Categoria ad alto valore (+{SCORE_RULES['high_value_category']})")

    # ── 6. Attività chiusa temporaneamente ────────────────────────────────────
    if place.get("business_status") == "CLOSED_TEMPORARILY":
        score += SCORE_RULES["temporarily_closed"]
        breakdown.append(f"Attività chiusa temporaneamente ({SCORE_RULES['temporarily_closed']})")

    # ── 7. Email non trovata ─────────────────────────────────────────────────
    if has_website and not place.get("email", ""):
        score += SCORE_RULES["no_email_found"]
        breakdown.append(f"Email non trovata sul sito (+{SCORE_RULES['no_email_found']})")

    # ── Classificazione priorità ──────────────────────────────────────────────
    score = max(0, score)  # Non va mai sotto zero

    if score >= PRIORITY_HIGH_THRESHOLD:
        priority = "Alta"
    elif score >= PRIORITY_MEDIUM_THRESHOLD:
        priority = "Media"
    else:
        priority = "Bassa"

    logger.debug(
        f"  Score: {place.get('name', 'N/A')} → {score} punti | Priorità: {priority}"
    )

    return {
        "lead_score": score,
        "lead_priority": priority,
        "score_breakdown": " | ".join(breakdown) if breakdown else "Nessun segnale di ottimizzazione",
    }


def score_batch(places: list[dict]) -> list[dict]:
    """
    Calcola il lead score per una lista di attività e le ordina per priorità.

    Args:
        places: Lista di dizionari attività

    Returns:
        Lista ordinata per score decrescente con campi score aggiunti.
    """
    scored = []
    for place in places:
        score_data = calculate_score(place)
        scored.append({**place, **score_data})

    # Ordina per score decrescente (migliori lead prima)
    scored.sort(key=lambda x: x.get("lead_score", 0), reverse=True)

    # Stats riepilogo
    high = sum(1 for p in scored if p["lead_priority"] == "Alta")
    medium = sum(1 for p in scored if p["lead_priority"] == "Media")
    low = sum(1 for p in scored if p["lead_priority"] == "Bassa")
    logger.info(
        f"Scoring completato: Alta={high} | Media={medium} | Bassa={low}"
    )

    return scored
