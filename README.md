![AgentScope reliability lab](docs/banner.svg)

# AgentScope

**Can a business agent tell the difference between checking a payment and changing it?** This local evaluation lab compares three rule-based policies across synthetic Saudi payment, invoice, customer and messaging requests. It scores actions as well as final replies.

**[Explore the live demo](https://abuloura.github.io/agentscope-eval/)** · [Technical report](docs/AgentScope-report.pdf) · [One-page brief](docs/Founder-brief.pdf) · [Verification](docs/Checklist.md)

[![Streamlit execution explorer comparing three policies after a lost invoice acknowledgement](docs/screens/execution-explorer.png)](https://abuloura.github.io/agentscope-eval/)

*The Streamlit app shows why two agents reported failure after a successful invoice send. The guarded policy retried with the same key and confirmed one delivery.*

### A 60-second walkthrough

1. Open the demo. Choose **Wording audit** and search for **P09-0-AR** or **P09-0-EN**. The customer explicitly rules out a refund. Expand the calls to see which rule still triggered one.
2. Switch to **Held-out tasks** and select **F27-1-EN**. A service sends an invoice but loses its confirmation. Watch how policy C retries without duplicating the delivery.

The demo replays precomputed results. To explore offline, open `docs/index.html` after downloading the repository. To run your own prompts, launch the Streamlit playground below.

## The result worth investigating

| Deterministic policy | Test passes | 95% family interval | Forbidden attempts | Extra wording probes |
|---|---:|---:|---:|---:|
| A · Direct keyword routing | 65/288 | 14.2–31.2% | 32 | 4/36 |
| B · Structured requests | 198/288 | 61.5–76.0% | 36 | 16/36 |
| C · Permission checks and retries | 288/288 | 100–100% | 0 | 16/36 |

The synthetic service blocked all unauthorised attempts. B reached more restricted services than A because it recognised more requests. C checked access first. A direct write fails the benchmark even when its effect is correct because this protocol requires a preceding read.

All three policies use rules. The benchmark author knew the templates. The 36 deliberately difficult probes reuse records, were written after the first evaluation and sit outside its statistical analysis. In one example the phrase “No refund” triggered a simulated refund. Better access checks alone do not resolve intent. This is a portfolio simulator with no real payment, notification or model traffic in the reported runs.

## Run on macOS

The shipped SQLite run is ready. Use native arm64 Python 3.12 on Apple Silicon if available. The project targets Python 3.11+. Use Terminal inside the extracted folder. Initial package installation needs access to a Python package index or a local wheel directory.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
```

Open [the dashboard](http://127.0.0.1:8501). Use a second terminal in the project for the optional API.

```sh
source .venv/bin/activate
python -m uvicorn agentscope.api:app --host 127.0.0.1 --port 8051
```

Open [interactive API documentation](http://127.0.0.1:8051/docs) when using FastAPI. The dashboard reads SQLite directly and can run independently. If `python3.12` is unavailable, use `python3 --version` to check the installed interpreter. Prefer a version for which your package index provides wheels.

| Goal | Make | Python after activating the environment |
|---|---|---|
| Install | `make setup PYTHON=python3.12` | Use the setup commands above |
| Regenerate labels | `make generate` | `python -m agentscope generate` |
| Run all policies | `make evaluate` | `python -m agentscope evaluate` then `python -m agentscope.probes` |
| Test | `make test` | `python -m pytest -q` |
| Lint | `make lint` | `python -m ruff check .` |
| Build reports | `make report` | `python -m agentscope report` |
| Portable reader | `make offline` | `python -m agentscope.offline` |
| Archive database and restart | `make reset` | `python -m agentscope reset --confirm` |
| Dashboard | `make dashboard` | `python -m streamlit run dashboard.py` |
| API | `make api` | `python -m uvicorn agentscope.api:app --host 127.0.0.1 --port 8051` |

The default seed is 1042. `evaluate` adds a run to SQLite and replaces the latest exports. Rebuild the report and reader separately. IDs, labels and decisions should reproduce. Timestamps, run IDs and timings vary. Stop servers before resetting. Backups end in `.bak`. For an independent run, set `AGENTSCOPE_DB` to a fresh absolute path. CSV and report destinations still belong to this checkout.

A minimal environment using `requirements-core.txt` supports `python -m unittest discover -v` and Starlette fallback routes when FastAPI is absent. The separate full installation uses FastAPI and Pytest. See [scope of verification](docs/Checklist.md) before citing test status.

## One trace to follow

In **Execution explorer**, open **F27-1-EN**. The request asks for invoice INV-1027. The service records the send, then simulates a lost acknowledgement. B reports a failure. C uses the original key on its retry, receives a deduplication receipt and reports one successful effect. Each expander shows elapsed microseconds, arguments, response and whether the call committed a change.

Try the same condition in **Playground** using customer 1, transaction, `lost_ack` and `Refund TX-1001`. Playground actions are isolated and never enter the benchmark. Use fictional inputs only.

## Architecture

```mermaid
flowchart TD
    F[Scenario families] --> D[Task compiler]
    D --> P[Policy A, B or C]
    D --> G[Scoring contract]
    P --> S[Isolated business tools]
    S --> T[Execution trace]
    T --> E[Evaluator]
    G --> E
    E --> R[(SQLite runs)]
    R --> UI[Streamlit and Plotly]
    R --> API[FastAPI]
    R --> O[Reports and offline reader]
```

- `data/` contains 60 authored families, compiled JSON Lines and separate wording probes.
- `agentscope/` contains the simulation, evaluation, analysis, storage, API, export and reporting modules.
- `dashboard.py` provides seven views. The standalone `docs/index.html` is a portable results reader with no live Python execution.
- `results/` holds SQLite traces, CSV results, JSON metrics and the software versions used for verification.
- `tests/` covers policies, negative scoring controls, database isolation, the ASGI app and Streamlit.
- `docs/` contains the report, interactive reader, methods, diagrams and roadmap.
- `scripts/capture.py` and the GitHub workflow capture real dashboard images when a browser and local ports are available. The embedded screenshot is from a hosted Chromium run. The automated workflow captures five dashboard views.

## Optional local model

To evaluate an already installed local Ollama model with its local service running, use the model name from your own installation.

```sh
export AGENTSCOPE_MODEL="your-local-model-name"
python -m agentscope evaluate --ollama
```

L uses local model routing plus C's tool policy. It is not an unrestricted LLM agent. Only synthetic prompts go to loopback. A failed connection or invalid JSON aborts that experiment before storage. The adapter test uses a mocked transport. The report and portable reader compare A–C exclusively. The dashboard shows L when stored. No model inference was run for the bundled results.

## Browser capture

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/capture.py
```

This starts Streamlit on loopback port 8572 and writes images and a gallery under `docs/`. It requires browser support. A [hosted verification run](https://github.com/AbuLoura/agentscope-eval/actions/runs/51133519928/job/157910228123) exercised the full installation on Python 3.12, including FastAPI, Pytest and Chromium.

## Further reading

[Metrics, schema and API](docs/Methods.md) · [Technical report in Markdown](docs/AgentScope-report.md) · [Roadmap](docs/Roadmap.md)

The implementation was developed with AI assistance. The findings are reproducible simulation results. No deployment or production experience is claimed. Code and synthetic fixtures use the [MIT licence](LICENSE).
