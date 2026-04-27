# ════════════════════════════════════════════════════════════
# Sky Angels Lead Finder — Makefile
# ════════════════════════════════════════════════════════════

.PHONY: install setup validate run-example run-batch serve test help

help:
	@echo ""
	@echo "  Sky Angels Lead Finder"
	@echo ""
	@echo "  make install       Installa le dipendenze Python"
	@echo "  make setup         Crea .env da .env.example"
	@echo "  make validate      Verifica la configurazione"
	@echo "  make run-example   Esegui ricerca di esempio (idraulico Carmagnola)"
	@echo "  make run-batch     Esegui batch da examples/batch_queries.json"
	@echo "  make serve         Avvia il server API (per n8n)"
	@echo "  make clean         Rimuovi file output temporanei"
	@echo ""

install:
	pip install -r requirements.txt

setup:
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "✅ File .env creato. Modifica le API key prima di continuare."; \
	else \
		echo "⚠️  .env esiste già. Non sovrascritto."; \
	fi

validate:
	python -m src.main --validate

run-example:
	python -m src.main --keyword idraulico --city Carmagnola --no-sheets --skip-messages

run-batch:
	python -m src.main --batch examples/batch_queries.json --no-sheets

serve:
	uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload

clean:
	rm -rf output/*.csv output/*.json

mkdir-output:
	mkdir -p output
