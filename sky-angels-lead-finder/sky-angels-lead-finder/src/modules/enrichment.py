"""
modules/enrichment.py — Modulo C: Analisi del sito web dell'attività

Per ogni attività con un sito web:
- Tenta di estrarre email di contatto
- Valuta la qualità del sito (scoring indicativo)
- Segnali: HTTPS, meta tag, CTA, velocità risposta
"""

import re
import time
import httpx
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from src.logger import get_logger

logger = get_logger(__name__)

# Pattern per trovare email nel testo HTML
EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
    re.IGNORECASE,
)

# Email generiche da escludere
GENERIC_EMAIL_DOMAINS = {
    "example.com", "test.com", "email.com",
    "gmail.com",  # Spesso sono personali, non aziendali (le teniamo ma le segnialiamo)
    "sentry.io", "w3.org", "schema.org",
}

# Tag comuni per CTA
CTA_KEYWORDS = [
    "contattaci", "contattati", "chiamaci", "prenota",
    "richiedi", "preventivo", "appuntamento", "scopri",
    "acquista", "ordina", "iscriviti", "registrati",
    "whatsapp", "contact us", "book now", "get started",
]

TIMEOUT_SECONDS = 10


def analyze_website(url: str) -> dict:
    """
    Analizza il sito web di un'attività per estrarre email e valutare la qualità.

    Args:
        url: URL del sito web da analizzare

    Returns:
        Dizionario con email trovate e segnali di qualità del sito.
    """
    result = {
        "email": "",
        "emails_found": [],
        "site_has_https": False,
        "site_has_meta_description": False,
        "site_has_meta_title": False,
        "site_has_cta": False,
        "site_response_ok": False,
        "site_quality_issues": [],
        "site_quality_score": 0,  # 0 = ottimo, più alto = più problemi
        "site_notes": "",
    }

    if not url:
        return result

    # Normalizza URL
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    parsed = urlparse(url)
    result["site_has_https"] = parsed.scheme == "https"

    if not result["site_has_https"]:
        result["site_quality_issues"].append("Sito senza HTTPS")
        result["site_quality_score"] += 1

    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; SkyAngelsBot/1.0; "
                "+https://skyangels.it/bot)"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
        }

        response = httpx.get(
            url,
            headers=headers,
            timeout=TIMEOUT_SECONDS,
            follow_redirects=True,
        )

        if response.status_code >= 400:
            logger.warning(f"  → Sito risponde con errore {response.status_code}: {url}")
            result["site_quality_issues"].append(f"HTTP {response.status_code}")
            result["site_quality_score"] += 2
            return result

        result["site_response_ok"] = True
        html = response.text

    except httpx.TimeoutException:
        logger.warning(f"  → Timeout per: {url}")
        result["site_quality_issues"].append("Timeout caricamento")
        result["site_quality_score"] += 2
        return result
    except Exception as e:
        logger.warning(f"  → Errore accesso sito {url}: {type(e).__name__}")
        result["site_quality_issues"].append(f"Errore accesso: {type(e).__name__}")
        result["site_quality_score"] += 2
        return result

    # ── Parsing HTML ──────────────────────────────────────────────────────────
    soup = BeautifulSoup(html, "html.parser")

    # Titolo pagina
    title_tag = soup.find("title")
    result["site_has_meta_title"] = bool(title_tag and title_tag.text.strip())
    if not result["site_has_meta_title"]:
        result["site_quality_issues"].append("Title mancante")
        result["site_quality_score"] += 1

    # Meta description
    meta_desc = soup.find("meta", attrs={"name": re.compile(r"description", re.I)})
    result["site_has_meta_description"] = bool(
        meta_desc and meta_desc.get("content", "").strip()
    )
    if not result["site_has_meta_description"]:
        result["site_quality_issues"].append("Meta description mancante")
        result["site_quality_score"] += 1

    # Cerca CTA nel testo e negli attributi
    full_text_lower = html.lower()
    result["site_has_cta"] = any(kw in full_text_lower for kw in CTA_KEYWORDS)
    if not result["site_has_cta"]:
        result["site_quality_issues"].append("Nessuna CTA visibile")
        result["site_quality_score"] += 1

    # Sito molto leggero (poco contenuto = sito basilare)
    text_content = soup.get_text(separator=" ", strip=True)
    if len(text_content) < 300:
        result["site_quality_issues"].append("Contenuto molto scarso")
        result["site_quality_score"] += 2

    # ── Estrazione email ──────────────────────────────────────────────────────
    emails = set(EMAIL_PATTERN.findall(html))

    # Filtra email da domini di sistema/librerie
    system_domains = {
        "w3.org", "schema.org", "sentry.io", "googleapis.com",
        "cloudflare.com", "jquery.com", "example.com",
    }
    clean_emails = [
        e for e in emails
        if not any(e.lower().endswith(d) for d in system_domains)
        and "@" in e
        and len(e) > 6
    ]

    # Ordina: preferisce email non-gmail come email principale
    clean_emails.sort(key=lambda e: (1 if "gmail" in e else 0, e))

    result["emails_found"] = clean_emails
    result["email"] = clean_emails[0] if clean_emails else ""

    # ── Note sintetiche ───────────────────────────────────────────────────────
    if result["site_quality_score"] == 0:
        result["site_notes"] = "Sito ben strutturato"
    elif result["site_quality_score"] <= 2:
        result["site_notes"] = "Sito con piccole lacune"
    else:
        result["site_notes"] = "Sito migliorabile significativamente"

    logger.debug(
        f"  → Analisi sito: score={result['site_quality_score']}, "
        f"email={result['email']}, problemi={result['site_quality_issues']}"
    )

    return result


def enrich_batch(places: list[dict], delay: float = 1.0) -> list[dict]:
    """
    Arricchisce una lista di attività con i dati dei loro siti web.

    Args:
        places: Lista di dizionari attività (devono avere campo 'website')
        delay:  Delay tra una richiesta e l'altra (secondi)

    Returns:
        Lista aggiornata con dati di enrichment aggiunti.
    """
    enriched = []
    total_with_site = sum(1 for p in places if p.get("website"))
    logger.info(f"Enrichment siti: {total_with_site}/{len(places)} attività hanno un sito")

    for place in places:
        website = place.get("website", "")
        if website:
            logger.info(f"  Analizzando: {place.get('name', 'N/A')} → {website}")
            site_data = analyze_website(website)
            time.sleep(delay)
        else:
            # Nessun sito: non c'è nulla da analizzare
            site_data = {
                "email": "",
                "emails_found": [],
                "site_has_https": False,
                "site_has_meta_description": False,
                "site_has_meta_title": False,
                "site_has_cta": False,
                "site_response_ok": False,
                "site_quality_issues": ["Nessun sito web"],
                "site_quality_score": 0,
                "site_notes": "Nessun sito web",
            }

        enriched.append({**place, **site_data})

    return enriched
