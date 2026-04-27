"""
modules/messages.py — Modulo E: Generazione messaggi personalizzati

Genera un messaggio WhatsApp/email in italiano per ogni lead.
Supporta: OpenAI, Anthropic Claude, oppure template locale (senza AI).
Il provider è intercambiabile tramite config.
"""

import re
from src.config import (
    AI_PROVIDER,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    ANTHROPIC_API_KEY,
    ANTHROPIC_MODEL,
    AGENT_NAME,
    AGENCY_NAME,
    AGENCY_CITY,
    AGENCY_PHONE,
)
from src.logger import get_logger

logger = get_logger(__name__)


# ─── Sistema prompt condiviso ─────────────────────────────────────────────────
SYSTEM_PROMPT = f"""Sei un assistente di marketing per {AGENCY_NAME}, un'agenzia di marketing digitale
di {AGENCY_CITY}. Il tuo compito è scrivere messaggi di primo contatto (WhatsApp o email)
per attività locali italiane, al fine di proporre una consulenza gratuita di 10-15 minuti
sull'ottimizzazione della loro presenza online.

REGOLE DEL MESSAGGIO:
- Scrivi SEMPRE in italiano
- Tono professionale ma caldo e umano
- Lunghezza: massimo 150 parole
- NON essere aggressivo o pressante
- Cita i problemi SPECIFICI trovati (es. "non abbiamo trovato il tuo sito web")
- Proponi una consulenza gratuita senza impegno
- Termina sempre con una CTA chiara (es. "Ti va di fare due chiacchiere?")
- Il mittente è sempre: {AGENT_NAME} di {AGENCY_NAME}
- NON inventare informazioni che non hai
- Se è una SRL/azienda strutturata: tono più formale
- Se è un artigiano: tono diretto e semplice
- Non usare emoji in eccesso (max 1-2)"""


def _build_user_prompt(place: dict) -> str:
    """Costruisce il prompt utente con i dati specifici dell'attività."""
    name = place.get("name", "l'attività")
    address = place.get("address", "")
    website = place.get("website", "")
    rating = place.get("rating")
    reviews = place.get("reviews_count") or place.get("user_ratings_total") or 0
    phone = place.get("phone", "")
    types = place.get("types", [])
    score_breakdown = place.get("score_breakdown", "")
    priority = place.get("lead_priority", "Media")

    # Deduce se è azienda strutturata (SRL, SPA, ecc.)
    name_upper = name.upper()
    is_company = any(t in name_upper for t in ["SRL", "SPA", "SRLS", "SNC", "SAS", "SAS", "STUDIO"])
    tone_note = "tono formale (è un'azienda strutturata)" if is_company else "tono semplice e diretto (artigiano/attività locale)"

    problems = []
    if not website:
        problems.append("non ha un sito web")
    else:
        site_issues = place.get("site_quality_issues", [])
        if site_issues:
            problems.append(f"il sito ha queste lacune: {', '.join(site_issues)}")
    if reviews < 5:
        problems.append(f"ha solo {reviews} recensioni su Google")
    elif reviews < 15:
        problems.append(f"ha poche recensioni ({reviews})")
    if rating and rating < 4.0:
        problems.append(f"il rating è {rating}/5")
    if not phone:
        problems.append("il numero di telefono non è visibile su Google")

    problems_str = "; ".join(problems) if problems else "la scheda Google non è ottimizzata"

    prompt = f"""Genera un messaggio di primo contatto per questa attività:

Nome attività: {name}
Indirizzo: {address}
Telefono: {phone or "non trovato"}
Sito web: {website or "non ha sito"}
Rating Google: {rating or "non presente"}/5
Numero recensioni: {reviews}
Tipo attività: {', '.join(types[:3]) if types else 'locale'}
Problemi rilevati: {problems_str}
Priorità lead: {priority}
Tono suggerito: {tone_note}

Il messaggio deve menzionare specificamente i problemi trovati e proporre una consulenza gratuita.
Scrivi SOLO il messaggio, senza titolo o spiegazioni."""

    return prompt


# ─── Provider: OpenAI ─────────────────────────────────────────────────────────

def _generate_with_openai(place: dict) -> str:
    """Genera il messaggio usando OpenAI."""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)

        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(place)},
            ],
            max_tokens=300,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()

    except ImportError:
        logger.error("Libreria 'openai' non installata. Esegui: pip install openai")
        return _generate_template(place)
    except Exception as e:
        logger.error(f"Errore OpenAI: {e}")
        return _generate_template(place)


# ─── Provider: Anthropic ─────────────────────────────────────────────────────

def _generate_with_anthropic(place: dict) -> str:
    """Genera il messaggio usando Anthropic Claude."""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        message = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": _build_user_prompt(place)},
            ],
        )
        return message.content[0].text.strip()

    except ImportError:
        logger.error("Libreria 'anthropic' non installata. Esegui: pip install anthropic")
        return _generate_template(place)
    except Exception as e:
        logger.error(f"Errore Anthropic: {e}")
        return _generate_template(place)


# ─── Provider: Template locale (nessuna API AI) ───────────────────────────────

def _generate_template(place: dict) -> str:
    """
    Genera un messaggio usando template locali (senza API AI).
    Utile come fallback o per chi non vuole usare AI.
    """
    name = place.get("name", "l'attività")
    website = place.get("website", "")
    rating = place.get("rating")
    reviews = place.get("reviews_count") or place.get("user_ratings_total") or 0

    name_upper = name.upper()
    is_company = any(t in name_upper for t in ["SRL", "SPA", "SRLS", "SNC"])
    greeting = "Buongiorno," if is_company else "Ciao,"

    # Costruisce la parte centrale del messaggio in base ai problemi
    problem_parts = []

    if not website:
        problem_parts.append(
            "ho notato che la vostra attività non ha un sito web"
            if is_company else
            "ho visto che non hai un sito web"
        )
    else:
        problem_parts.append(
            "ho analizzato la vostra presenza online"
            if is_company else
            "ho dato un'occhiata alla tua presenza online"
        )

    if reviews < 10:
        problem_parts.append(
            f"e che avete poche recensioni su Google ({reviews})"
            if is_company else
            f"e che hai poche recensioni su Google ({reviews})"
        )

    if rating and rating < 4.0:
        problem_parts.append(
            f"con un rating attuale di {rating}/5"
        )

    problem_sentence = ", ".join(problem_parts) + "."

    if is_company:
        msg = (
            f"{greeting}\n\n"
            f"Sono {AGENT_NAME} di {AGENCY_NAME}, agenzia di marketing digitale di {AGENCY_CITY}.\n\n"
            f"Analizzando le attività della zona, {problem_sentence}\n\n"
            f"Offriamo una consulenza gratuita di 10-15 minuti per vedere insieme "
            f"come migliorare la vostra visibilità su Google e portare più clienti.\n\n"
            f"Siete disponibili per una breve chiamata questa settimana?\n\n"
            f"Cordiali saluti,\n{AGENT_NAME}\n{AGENCY_NAME}"
        )
    else:
        msg = (
            f"{greeting}\n\n"
            f"Sono {AGENT_NAME} di {AGENCY_NAME}, un'agenzia di marketing di {AGENCY_CITY}.\n\n"
            f"Ti scrivo perché {problem_sentence}\n\n"
            f"Ti offro una consulenza gratuita di 10-15 minuti per capire "
            f"come puoi fare più clienti grazie a Google, senza impegno.\n\n"
            f"Ti va di fare due chiacchiere?\n\n"
            f"{AGENT_NAME} — {AGENCY_NAME}"
        )

    if AGENCY_PHONE:
        msg += f"\n📞 {AGENCY_PHONE}"

    return msg


# ─── Entry point pubblico ─────────────────────────────────────────────────────

def generate_message(place: dict) -> str:
    """
    Genera il messaggio personalizzato usando il provider configurato.

    Args:
        place: Dizionario con tutti i dati dell'attività

    Returns:
        Stringa con il messaggio generato.
    """
    provider = AI_PROVIDER.lower()

    if provider == "openai" and OPENAI_API_KEY:
        logger.debug(f"  Generazione messaggio OpenAI per: {place.get('name')}")
        return _generate_with_openai(place)

    elif provider == "anthropic" and ANTHROPIC_API_KEY:
        logger.debug(f"  Generazione messaggio Anthropic per: {place.get('name')}")
        return _generate_with_anthropic(place)

    else:
        if provider not in ("none", "template"):
            logger.warning(
                f"Provider AI '{provider}' non configurato correttamente. "
                f"Uso template locale."
            )
        logger.debug(f"  Generazione messaggio template per: {place.get('name')}")
        return _generate_template(place)


def generate_messages_batch(places: list[dict]) -> list[dict]:
    """
    Genera messaggi personalizzati per tutta la lista di lead.

    Args:
        places: Lista di dizionari attività già scorati

    Returns:
        Lista aggiornata con campo 'suggested_message' aggiunto.
    """
    result = []
    total = len(places)

    for i, place in enumerate(places, 1):
        # Genera solo per lead Alta e Media priorità (risparmia costi API)
        priority = place.get("lead_priority", "Bassa")
        if priority in ("Alta", "Media"):
            logger.info(f"  [{i}/{total}] Messaggio per: {place.get('name')}")
            msg = generate_message(place)
        else:
            msg = "Lead a bassa priorità — messaggio non generato automaticamente"

        result.append({**place, "suggested_message": msg})

    return result
