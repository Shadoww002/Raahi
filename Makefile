.PHONY: setup seed clean validate validate-all test dev start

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

validate-all:
	$(PYTHON) scripts/manage.py validate --city all

test:
	$(PYTHON) -m pytest
	cd frontend && npx tsc --noEmit && npm test

dev:
	$(PYTHON) scripts/manage.py dev

start:
	$(PYTHON) scripts/manage.py start
