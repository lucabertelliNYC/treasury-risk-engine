PYTHON ?= python3
export PYTHONPATH := src

.PHONY: install download init-db pipeline metrics report test dashboard all clean-results
install:
	$(PYTHON) -m pip install -e '.[dev]'
download:
	$(PYTHON) scripts/download_data.py
init-db:
	$(PYTHON) -m treasury_risk.cli init-db
pipeline:
	$(PYTHON) -m treasury_risk.cli run
metrics: pipeline
report:
	$(PYTHON) scripts/generate_report.py
test:
	$(PYTHON) -m pytest
dashboard:
	$(PYTHON) -m streamlit run dashboard/app.py
all: init-db pipeline test report
clean-results:
	$(PYTHON) -m treasury_risk.cli clean-results

