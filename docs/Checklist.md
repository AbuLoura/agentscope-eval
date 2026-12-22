# Verification record

## Hosted verification on GitHub

The [Python 3.12 job](https://github.com/AbuLoura/agentscope-eval/actions/runs/51133519928/job/157910228123) passed on Linux. It installed the full dependency set, ran Ruff, asserted the FastAPI backend, passed all 38 tests plus seven subtests, rebuilt the evaluation and reports, and used Chromium to capture five pages of the running Streamlit app. The API tests send ASGI requests in-process. No independent network deployment of the API was performed.

The public [interactive reader](https://abuloura.github.io/agentscope-eval/) was separately checked in a browser. The held-out Arabic filter returned 96 tasks. Its exported CSV contained 288 Arabic execution rows, one per policy per task. The wording audit located the Arabic negation case P09-0-AR, and both PDF links opened.

[View an unedited Streamlit capture](screens/execution-explorer.png). Screenshots show a new run on the Linux runner. Their timings differ from the original local experiment.

## Completed in the local macOS arm64 environment

- [x] Compiled 360 labelled synthetic requests from 60 authored families with seed 1042.
- [x] Reserved 48 entire families, giving 288 test and 72 development tasks.
- [x] Stored one primary experiment with 1,080 deterministic executions, including 864 held-out executions. Reproduction runs use separate databases.
- [x] Evaluated 36 supplementary wording probes per policy, giving 108 additional executions in the standalone audit. They are excluded from the main metrics.
- [x] Ran 38 tests with the standard Python unittest runner. The same test classes are discoverable by Pytest.
- [x] Ran all seven Streamlit pages through AppTest. Exercised language and service filters, download controls, CSV round-trip, playground execution and trace reads.
- [x] Exercised all nine API routes in-process through ASGI with Starlette and Pydantic, including validation and missing-task cases. This checks the fallback router and shared handlers.
- [x] Built the portable HTML reader. Checked its JavaScript data loading, trace selection, filters, empty search and CSV path using Node with a lightweight document stub. This does not test browser layout or an OS download.
- [x] Generated the PDF and Markdown report plus a one-page founder brief. Rendered the four report pages for visual review.
- [x] Installed core dependencies in a fresh Python 3.12 virtual environment from available local packages. The Python package checker reported no broken dependencies.
- [x] Extracted the archive into a fresh directory. All 38 tests passed again. Re-executed both suites, regenerated the reports and HTML, and matched all 1,080 stored outcome rows after excluding elapsed time. SQLite integrity and foreign-key checks passed. The original run contains 4,776 trace events.

## Limitations of the original local build

- [ ] During the original offline build, the full requirements installation, FastAPI-specific routing and OpenAPI schema, Pytest invocation, Ruff and hosted GitHub Actions were not verified. The isolated environment had no package index connectivity and lacked those packages.
- [ ] Both server launches were attempted. Uvicorn reached application startup. The environment denied local port binding for both services. Browser navigation, visual dashboard inspection and genuine browser screenshots are unverified. The hosted verification above subsequently exercised the browser flow.
- [ ] No real language model ran. The optional adapter test uses a mocked response. Cost and token figures are unavailable.

## Reproduction

Start from the archive, install the requirements and run the commands in the README. The original fixture hash and versions appear in the SQLite run metadata and summary JSON. Elapsed times may differ. The development and test metrics should be compared independently. No data or code was sent to an external payment service or published to GitHub.
