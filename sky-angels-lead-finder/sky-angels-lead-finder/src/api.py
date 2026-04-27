"""
api.py — Server FastAPI per integrazione con n8n

Espone endpoints HTTP che n8n può chiamare tramite HTTP Request node.
Tutti gli endpoint restituiscono JSON.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Optional
import os
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.config import validate_config, GOOGLE_SHEETS_ENABLED
from src.main import run_pipeline, run_batch
from src.logger import get_logger

logger = get_logger(__name__)

app = FastAPI(
    title="Sky Angels Lead Finder API",
    description="API per trovare e analizzare attività locali su Google Maps",
    version="1.0.0",
)

# Thread pool per operazioni I/O intensive (chiamate API esterne)
executor = ThreadPoolExecutor(max_workers=2)

# ─── API Key semplice (opzionale, per proteggere l'endpoint da accessi esterni) ─
API_KEY = os.getenv("API_SECRET_KEY", "")


def _check_api_key(x_api_key: Optional[str] = None):
    """Verifica l'API key se configurata."""
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API key non valida")


# ─── Modelli Pydantic ─────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    keyword: str = Field(..., description="Categoria da cercare", example="idraulico")
    city: str = Field(..., description="Città", example="Carmagnola")
    radius_km: int = Field(15, description="Raggio in km", ge=1, le=50)
    max_results: int = Field(20, description="Numero massimo di risultati", ge=1, le=60)
    export_csv: bool = Field(True, description="Esporta in CSV")
    export_sheets: bool = Field(True, description="Esporta su Google Sheets")
    skip_enrichment: bool = Field(False, description="Salta analisi siti web")
    skip_messages: bool = Field(False, description="Non generare messaggi AI")


class BatchRequest(BaseModel):
    queries: list[dict] = Field(
        ...,
        description="Lista query",
        example=[
            {"keyword": "idraulico", "city": "Carmagnola"},
            {"keyword": "elettricista", "city": "Carmagnola"},
        ],
    )
    export_csv: bool = True
    export_sheets: bool = True
    skip_enrichment: bool = False
    skip_messages: bool = False


# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
def health_check():
    """Verifica che il server sia attivo."""
    errors = validate_config()
    return {
        "status": "ok" if not errors else "config_warning",
        "config_errors": errors,
        "google_sheets_enabled": GOOGLE_SHEETS_ENABLED,
    }


@app.post("/search")
async def search_leads(
    request: SearchRequest,
    x_api_key: Optional[str] = Header(None),
):
    """
    Esegue il pipeline completo per una singola query.

    Chiamato da n8n tramite HTTP Request node.
    """
    _check_api_key(x_api_key)

    logger.info(
        f"API /search — keyword='{request.keyword}' city='{request.city}'"
    )

    # Esegue in thread separato per non bloccare l'event loop
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        executor,
        lambda: run_pipeline(
            keyword=request.keyword,
            city=request.city,
            radius_km=request.radius_km,
            max_results=request.max_results,
            export_csv=request.export_csv,
            export_sheets=request.export_sheets,
            skip_enrichment=request.skip_enrichment,
            skip_messages=request.skip_messages,
        ),
    )

    return result


@app.post("/batch")
async def batch_search(
    request: BatchRequest,
    x_api_key: Optional[str] = Header(None),
):
    """
    Esegue il pipeline per multiple query in modalità batch.
    """
    _check_api_key(x_api_key)

    if len(request.queries) > 20:
        raise HTTPException(
            status_code=400,
            detail="Massimo 20 query per chiamata batch",
        )

    logger.info(f"API /batch — {len(request.queries)} query")

    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(
        executor,
        lambda: run_batch(
            queries=request.queries,
            export_csv=request.export_csv,
            export_sheets=request.export_sheets,
            skip_enrichment=request.skip_enrichment,
            skip_messages=request.skip_messages,
        ),
    )

    # Riepilogo aggregato
    total_leads = sum(len(r.get("leads", [])) for r in results)
    total_high = sum(r.get("stats", {}).get("high_priority", 0) for r in results)

    return {
        "status": "ok",
        "queries_processed": len(results),
        "total_leads": total_leads,
        "total_high_priority": total_high,
        "results": results,
    }


@app.get("/download/{filename}")
async def download_csv(
    filename: str,
    x_api_key: Optional[str] = Header(None),
):
    """
    Scarica un file CSV dalla cartella output.
    Sicuro: controlla che il filename non contenga path traversal.
    """
    _check_api_key(x_api_key)

    # Sicurezza: solo nomi file semplici, niente path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Nome file non valido")

    output_dir = Path(os.getenv("CSV_OUTPUT_DIR", "output"))
    filepath = output_dir / filename

    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File non trovato")

    return FileResponse(
        path=str(filepath),
        media_type="text/csv",
        filename=filename,
    )


@app.get("/list-exports")
async def list_exports(x_api_key: Optional[str] = Header(None)):
    """Lista i file CSV disponibili nella cartella output."""
    _check_api_key(x_api_key)

    output_dir = Path(os.getenv("CSV_OUTPUT_DIR", "output"))
    if not output_dir.exists():
        return {"files": []}

    files = [
        {
            "name": f.name,
            "size_kb": round(f.stat().st_size / 1024, 1),
            "created": f.stat().st_mtime,
        }
        for f in sorted(output_dir.glob("*.csv"), key=lambda x: x.stat().st_mtime, reverse=True)
    ]

    return {"files": files, "count": len(files)}


# ─── Run diretto ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.api:app",
        host="0.0.0.0",
        port=int(os.getenv("API_PORT", "8000")),
        reload=True,
    )
