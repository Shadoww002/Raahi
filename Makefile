.PHONY: setup seed clean validate test dev

PYTHON ?= python
CITY ?= jaipur

setup:
	$(PYTHON) -m pip install -r backend/requirements.txt

seed:
	$(PYTHON) scripts/seed_overpass.py --city $(CITY)

clean:
	$(PYTHON) scripts/clean_places.py --city $(CITY)

validate:
	$(PYTHON) scripts/validate_places.py --city $(CITY)

test:
	$(PYTHON) -m pytest

dev:
	@echo "Milestone 0 has data pipeline only. FastAPI/Next.js dev servers start in Milestone 1."
