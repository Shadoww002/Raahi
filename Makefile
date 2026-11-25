.PHONY: setup seed clean validate test dev

PYTHON ?= python
CITY ?= jaipur

setup:
	$(PYTHON) -m pip install -r backend/requirements.txt
	cd frontend && npm install

seed:
	$(PYTHON) scripts/seed_overpass.py --city $(CITY)

clean:
	$(PYTHON) scripts/clean_places.py --city $(CITY)

validate:
	$(PYTHON) scripts/validate_places.py --city $(CITY)

test:
	$(PYTHON) -m pytest
	cd frontend && npm test

dev:
	$(PYTHON) scripts/manage.py dev
