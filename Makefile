PYTHON ?= python3
PYTHONPATH ?= src

.PHONY: install lint run test

install:
	$(PYTHON) -m pip install -e .

lint:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m compileall -q src tests

run:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m company_risk_workbench

test:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m unittest discover -s tests
