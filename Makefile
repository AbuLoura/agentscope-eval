PYTHON ?= python3
RUN = .venv/bin/python
.PHONY: setup generate evaluate test lint report dashboard api reset offline screenshots
setup:
	$(PYTHON) -m venv .venv
	$(RUN) -m pip install -r requirements.txt
generate:
	$(RUN) -m agentscope generate
evaluate:
	$(RUN) -m agentscope evaluate
	$(RUN) -m agentscope.probes
test:
	$(RUN) -m pytest -q
lint:
	$(RUN) -m ruff check .
report:
	$(RUN) -m agentscope report
offline:
	$(RUN) -m agentscope.offline
dashboard:
	$(RUN) -m streamlit run dashboard.py
api:
	$(RUN) -m uvicorn agentscope.api:app --host 127.0.0.1 --port 8051
reset:
	$(RUN) -m agentscope reset --confirm
screenshots:
	$(RUN) scripts/capture.py
