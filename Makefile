PYTHON ?= python3
PYTHONPATH ?= src

.PHONY: format-check install lint ruff run test typecheck

install:
	$(PYTHON) -m pip install -e .

lint:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m compileall -q src tests

ruff:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m ruff check src tests

format-check:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m ruff format --check src tests

run:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m company_risk_workbench

test:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m unittest discover -s tests

typecheck:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m mypy --strict src/company_risk_workbench/core
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m mypy src/company_risk_workbench/app.py src/company_risk_workbench/web
