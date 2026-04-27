"""
main.py — Orchestratore principale del sistema

Coordina tutti i moduli: Search → Details → Enrichment → Scoring → Messages → Export
Può essere eseguito da CLI o chiamato come libreria da api.py.
"""

import json
import sys
import argparse
from pathlib import Path
from datetime import datetime

from src.config import validate_config
from src.logger import get_logger
from src.modules.search import search_places, deduplicate_places
from src.modules.details import batch_get_details
from src.modules.enrichment import enrich_batch
from src.modules.scoring import score_batch
from src.modules.messages import generate_messages_batch
from src.modules.export import export_to_csv, export_to_sheets, export_to_json

logger = get_logger(__name__)


def run_pipeline(
    keyword: str,
    city: str,
    radius_km: int = 15,
    max_results: int = 20,
    export_csv: bool = True,
    export_sheets: bool = True,
    export_json_file: bool = False,
    existing_place_ids: set = None,
    skip_enrichment: bool = False,
    skip_messages: bool = False,
) -> dict:
    """
    Esegue l'intero pipeline per una singola query.

    Args:
        keyword:           Categoria da cercare (es. "idraulico")
        city:              Città (es. "Carmagnola")
        radius_km:         Raggio in km
        max_results:       Numero max di attività da recuperare
        export_csv:        Se True, esporta in CSV
        export_sheets:     Se True, esporta su Google Sheets
        export_json_file:  Se True, salva anche JSON di debug
        existing_place_ids: Set di Place ID già processati (deduplicazione cross-query)
        skip_enrichment:   Se True, salta l'analisi dei siti (più veloce, meno dati)
        skip_messages:     Se True, non genera messaggi AI (risparmia costi)

    Returns:
        Dizionario con risultati e statistiche.
    """
    start_time = datetime.now()
    existing_place_ids = existing_place_ids or set()

    logger.info("=" * 60)
    logger.info(f"PIPELINE AVVIATO: '{keyword}' a {city} (raggio {radius_km} km)")
    logger.info("=" * 60)

    # ── Step 1: Ricerca ───────────────────────────────────────────────────────
    logger.info("STEP 1/5 — Ricerca attività...")
    raw_places = search_places(
        keyword=keyword,
        city=city,
        radius_km=radius_km,
        max_results=max_results,
    )

    if not raw_places:
        logger.warning("Nessuna attività trovata. Pipeline terminato.")
        return {
            "status": "no_results",
            "keyword": keyword,
            "city": city,
            "leads": [],
            "stats": {"found": 0, "processed": 0},
        }

    # Deduplicazione
    filtered_places, dup_count = deduplicate_places(raw_places, existing_place_ids)
    if not filtered_places:
        logger.info("Tutte le attività trovate sono già state processate.")
        return {
            "status": "all_duplicates",
            "keyword": keyword,
            "city": city,
            "leads": [],
            "stats": {"found": len(raw_places), "duplicates": dup_count, "processed": 0},
        }

    # ── Step 2: Dettagli ──────────────────────────────────────────────────────
    logger.info(f"STEP 2/5 — Recupero dettagli per {len(filtered_places)} attività...")
    detailed_places = batch_get_details(filtered_places)

    # Aggiunge metadati query
    for place in detailed_places:
        place["keyword"] = keyword
        place["city"] = city

    # ── Step 3: Enrichment siti web ───────────────────────────────────────────
    if not skip_enrichment:
        logger.info("STEP 3/5 — Analisi siti web...")
        enriched_places = enrich_batch(detailed_places)
    else:
        logger.info("STEP 3/5 — Analisi siti saltata (skip_enrichment=True)")
        enriched_places = detailed_places

    # ── Step 4: Scoring ───────────────────────────────────────────────────────
    logger.info("STEP 4/5 — Calcolo lead score...")
    scored_places = score_batch(enriched_places)

    # ── Step 5: Messaggi ─────────────────────────────────────────────────────
    if not skip_messages:
        logger.info("STEP 5/5 — Generazione messaggi personalizzati...")
        final_places = generate_messages_batch(scored_places)
    else:
        logger.info("STEP 5/5 — Generazione messaggi saltata (skip_messages=True)")
        final_places = [{**p, "suggested_message": ""} for p in scored_places]

    # ── Export ────────────────────────────────────────────────────────────────
    export_results = {}

    if export_csv:
        csv_path = export_to_csv(final_places, keyword=keyword, city=city)
        export_results["csv"] = csv_path

    if export_sheets:
        sheets_result = export_to_sheets(final_places, keyword=keyword, city=city)
        export_results["sheets"] = sheets_result

    if export_json_file:
        json_path = export_to_json(final_places)
        export_results["json"] = json_path

    # ── Statistiche finali ────────────────────────────────────────────────────
    duration = (datetime.now() - start_time).seconds
    stats = {
        "found": len(raw_places),
        "duplicates_removed": dup_count,
        "processed": len(final_places),
        "high_priority": sum(1 for p in final_places if p.get("lead_priority") == "Alta"),
        "medium_priority": sum(1 for p in final_places if p.get("lead_priority") == "Media"),
        "low_priority": sum(1 for p in final_places if p.get("lead_priority") == "Bassa"),
        "with_website": sum(1 for p in final_places if p.get("website")),
        "with_email": sum(1 for p in final_places if p.get("email")),
        "duration_seconds": duration,
    }

    logger.info("=" * 60)
    logger.info(f"PIPELINE COMPLETATO in {duration}s")
    logger.info(
        f"Risultati: Alta={stats['high_priority']} | "
        f"Media={stats['medium_priority']} | "
        f"Bassa={stats['low_priority']}"
    )
    logger.info("=" * 60)

    return {
        "status": "ok",
        "keyword": keyword,
        "city": city,
        "leads": final_places,
        "stats": stats,
        "exports": export_results,
    }


def run_batch(
    queries: list[dict],
    export_csv: bool = True,
    export_sheets: bool = True,
    **kwargs,
) -> list[dict]:
    """
    Esegue il pipeline per multiple query (batch mode).

    Args:
        queries: Lista di dict con chiavi: keyword, city, radius_km (opzionale), max_results (opzionale)
        export_csv:    Se True, esporta ogni query in un file CSV separato
        export_sheets: Se True, aggiunge tutti i risultati allo stesso foglio Google Sheets

    Returns:
        Lista di risultati per ogni query.
    """
    all_place_ids = set()  # Per deduplicazione cross-query
    results = []

    logger.info(f"BATCH MODE: {len(queries)} query da processare")

    for i, query in enumerate(queries, 1):
        keyword = query.get("keyword", "")
        city = query.get("city", "")
        radius_km = query.get("radius_km", 15)
        max_results = query.get("max_results", 20)

        if not keyword or not city:
            logger.warning(f"Query {i} incompleta (manca keyword o city): {query}")
            continue

        logger.info(f"\n[Query {i}/{len(queries)}] {keyword} — {city}")

        result = run_pipeline(
            keyword=keyword,
            city=city,
            radius_km=radius_km,
            max_results=max_results,
            export_csv=export_csv,
            export_sheets=export_sheets,
            existing_place_ids=all_place_ids,
            **kwargs,
        )

        # Aggiorna il set dei Place ID già processati
        for lead in result.get("leads", []):
            pid = lead.get("place_id")
            if pid:
                all_place_ids.add(pid)

        results.append(result)

    # Riepilogo batch
    total_leads = sum(len(r.get("leads", [])) for r in results)
    total_high = sum(r.get("stats", {}).get("high_priority", 0) for r in results)
    logger.info(f"\nBATCH COMPLETATO: {total_leads} lead totali, {total_high} ad alta priorità")

    return results


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    """Entry point CLI."""
    parser = argparse.ArgumentParser(
        description="Sky Angels Lead Finder — Cerca e analizza attività locali",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Esempi:
  # Singola query
  python -m src.main --keyword idraulico --city Carmagnola

  # Singola query senza messaggi AI
  python -m src.main --keyword dentista --city Torino --skip-messages

  # Batch da file JSON
  python -m src.main --batch examples/batch_queries.json

  # Solo CSV, senza Google Sheets
  python -m src.main --keyword serramenti --city Carmagnola --no-sheets
        """,
    )

    parser.add_argument("--keyword", "-k", help="Categoria da cercare (es. idraulico)")
    parser.add_argument("--city", "-c", help="Città (es. Carmagnola)")
    parser.add_argument("--radius", "-r", type=int, default=15, help="Raggio in km (default: 15)")
    parser.add_argument("--max-results", "-n", type=int, default=20, help="Max risultati (default: 20)")
    parser.add_argument("--batch", "-b", help="File JSON con lista query (batch mode)")
    parser.add_argument("--no-csv", action="store_true", help="Non esportare CSV")
    parser.add_argument("--no-sheets", action="store_true", help="Non esportare su Google Sheets")
    parser.add_argument("--json", action="store_true", help="Salva anche output JSON")
    parser.add_argument("--skip-enrichment", action="store_true", help="Salta analisi siti web")
    parser.add_argument("--skip-messages", action="store_true", help="Non generare messaggi AI")
    parser.add_argument("--validate", action="store_true", help="Verifica configurazione .env")

    args = parser.parse_args()

    # Verifica configurazione
    if args.validate:
        errors = validate_config()
        if errors:
            print("❌ Errori di configurazione:")
            for e in errors:
                print(f"  - {e}")
            sys.exit(1)
        else:
            print("✅ Configurazione OK")
            sys.exit(0)

    config_errors = validate_config()
    if config_errors:
        for err in config_errors:
            logger.error(f"Config error: {err}")
        sys.exit(1)

    # Batch mode
    if args.batch:
        batch_file = Path(args.batch)
        if not batch_file.exists():
            logger.error(f"File batch non trovato: {args.batch}")
            sys.exit(1)

        with open(batch_file, "r", encoding="utf-8") as f:
            queries = json.load(f)

        results = run_batch(
            queries=queries,
            export_csv=not args.no_csv,
            export_sheets=not args.no_sheets,
            export_json_file=args.json,
            skip_enrichment=args.skip_enrichment,
            skip_messages=args.skip_messages,
        )

        print(f"\n✅ Batch completato: {len(results)} query processate")

    # Single query mode
    elif args.keyword and args.city:
        result = run_pipeline(
            keyword=args.keyword,
            city=args.city,
            radius_km=args.radius,
            max_results=args.max_results,
            export_csv=not args.no_csv,
            export_sheets=not args.no_sheets,
            export_json_file=args.json,
            skip_enrichment=args.skip_enrichment,
            skip_messages=args.skip_messages,
        )

        stats = result.get("stats", {})
        print(f"\n✅ Pipeline completato:")
        print(f"   Lead trovati:    {stats.get('processed', 0)}")
        print(f"   Alta priorità:   {stats.get('high_priority', 0)}")
        print(f"   Media priorità:  {stats.get('medium_priority', 0)}")
        print(f"   Bassa priorità:  {stats.get('low_priority', 0)}")

        if result.get("exports", {}).get("csv"):
            print(f"   CSV salvato:     {result['exports']['csv']}")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
