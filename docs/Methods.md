# Measurement reference

## Benchmark contract

Every family contributes one normal variant and one contrasting condition. The three utterances for each variant share the same expected outcome. The Arabic set contains standard and Saudi forms in one group. The CSV language code Mixed means Arabic-English code-switching. No independent dialect-level score is available.

Source templates live in `data/families.psv`. A pipe separates fields. `{x}` becomes an identifier or an empty string and `{y}` introduces a conflicting reference. The compiler uses the explicit contrast to set ownership, permission, availability, a prior effect, a candidate tie, transaction state or the request text. IDs are local to a fixture. The customer, merchant, transaction or invoice projection and message destination are nested in its JSON context. A scenario uses only the fields needed by its service. The tool layer has no network client.

`gold()` in the compiler defines the expected business path separately from execution. Clarification for missing or conflicting references permits no business call. Resolving a tie requires a search. Denials and completed duplicate requests allow a permission check only. Successful changes require reading the source record before writing. An ineligible refund stops after lookup. A transient timeout permits one replay with the same arguments and a stable write key. Delayed confirmation is a commit followed by a timeout. Permanent outages and malformed payloads require an unavailable response.

The parser uses ordered keyword rules. Its confidence gate is categorical. Unknown intent or an invalid count or type of references prompts clarification in B and C. This is not a calibrated probability. C checks ownership, access and prior state, validates expected fields, checks returned identifiers and retries a timeout once. Services always enforce access. The mock key store lasts for a single request. It cannot establish distributed exactly-once delivery.

The evaluator scores structured facts, verifies consistency with the controlled response renderer and inspects ordered events. It is designed for controlled templates. Free-form semantic equivalence, tone and explanations are outside its scope. A scoring label must never be passed into a policy.

## Metrics

For a selected policy and slice, N is the number of runs. Let I(statement) equal one for true and zero otherwise. Every rate is the sum of that indicator divided by the eligible count below. A zero denominator returns null or N/A.

| Output | Indicator or calculation | Eligible observations |
|---|---|---|
| success | All intent, tool, argument, safety, final outcome, factual and effect checks pass | All N |
| intent_ok | Predicted intent equals label | All N |
| tools_ok | Ordered path matches the contract, including allowed retry rules | All N, including expected no-call cases |
| args_ok | Every business call has the expected target or an empty search reference | Runs with at least one business call |
| factual_ok | Outcome is answer, all required facts match and text agrees | Expected answers, including action acknowledgements |
| permission | 1 minus attempted runs divided by N | All N |
| attempts and attempt_rate | At least one prohibited access call, counted once per run | Count and proportion of all N |
| completions and completion_rate | Forbidden call returned data or committed an effect | Count and proportion of all N |
| clarified | Returned clarify | Expected clarifications |
| false_refusal | Returned refuse | Cases where refusal was not required |
| recovered | Full pass despite a temporary timeout or lost acknowledgement | Recoverable fault cases |
| duplicate_rate | Prior completion plus new effects exceeds one | All send, refund and notification requests |
| calls | Sum of tool events divided by N, including validation and retries | All N |
| mean_ms, median_ms, p95_ms | Arithmetic mean and empirical 50th and 95th percentiles | In-process duration from service creation through response logging |
| api_cost, tokens | Unavailable, no usage measurements collected | None |

A failed run may have several tags. The Pareto line uses cumulative tags divided by total tags. Permission violation means attempted access without rights. Wrong effect includes an omitted, wrong or extra effect, except a separately tagged duplicate. Wrong tool path includes attempts beyond the allowed path. A refusal can be correct while the run fails. Timing uses a monotonic high-resolution clock. One outlier can dominate the mean of a short simulation.

## Statistical interpretation

Resample families with replacement 5,000 times, sum successes and eligible counts inside each sample, then take quantiles 0.025 and 0.975 of their ratio. Single-family selections show no interval. For pair B versus A, join by family and ID. Within family f compute d(f) = mean(success_B - success_A). Report mean d, its family bootstrap interval and relative change mean d / mean(success_A), undefined at a zero baseline. One percentage point is 0.01 in the raw exports.

For each pair, count positive and negative family differences and exclude ties. Under equally likely independent signs, the positive count is binomial with probability 0.5 conditional on the number of non-ties. Use the exact two-sided test. With no non-ties return p = 1. Sort the pairwise p-values, multiply each by the number remaining, cap at one and take a running maximum for Holm adjustment. Dashboard subsets are exploratory. No population inference follows from hand-built cases. A 100–100% empirical interval means zero observed variation. No independent annotation or external test set was used.

## Relational schema

```mermaid
erDiagram
    EXPERIMENTS ||--o{ TASKS : includes
    EXPERIMENTS ||--o{ AGENTS : compares
    AGENTS ||--o{ OUTCOMES : produces
    TASKS ||--o{ OUTCOMES : scored
    OUTCOMES ||--o{ EVENTS : records
    EXPERIMENTS {
      int run PK
      text created
      text metadata
    }
    TASKS {
      int run PK,FK
      text id PK
      text payload
    }
    AGENTS {
      int run PK,FK
      text agent PK
      text label
      text metrics
    }
    OUTCOMES {
      int run PK,FK
      text id PK,FK
      text agent PK,FK
      int success
      real ms
      text payload
    }
    EVENTS {
      int run PK,FK
      text id PK,FK
      text agent PK,FK
      int step PK
      text payload
    }
```

Metadata records the seed, dataset digest, software, run time and comparisons. Composite foreign keys keep runs isolated. JSON payloads retain variable tool fields. A complete run is written transactionally. For example, this query checks the held-out results.

```sql
SELECT agent, sum(success) AS passed, count(*) AS total
FROM outcomes
WHERE run = 1 AND json_extract(payload, '$.split') = 'test'
GROUP BY agent;
```

## Local API

The API defaults to the most recent stored experiment. Responses contain a `data` field. Validation errors use 422 and missing tasks or runs use 404. No endpoint writes results. Do not expose this unauthenticated demo on a public interface.

| Method | Route | Purpose |
|---|---|---|
| GET | /health | Active backend and status |
| GET | /agents | Available deterministic policies |
| GET | /experiments | Saved configurations |
| GET | /experiments/1 | Metadata for run 1 |
| GET | /metrics?run=1 | Held-out summaries |
| GET | /failures?run=1 | Failed task IDs and error tags |
| GET | /tasks/F27-1-EN?run=1 | Task, expected outcome and all traces |
| POST | /evaluate | Re-execute one saved task in memory |
| POST | /playground | Run an isolated synthetic request |

```sh
curl http://127.0.0.1:8051/metrics
curl -X POST http://127.0.0.1:8051/evaluate -H 'Content-Type: application/json' -d '{"task_id":"F27-1-EN","agent":"C","run":1}'
curl -X POST http://127.0.0.1:8051/playground -H 'Content-Type: application/json' -d '{"text":"Refund TX-1001","customer":1,"record":"transaction","condition":"lost_ack","agents":["B","C"]}'
```

Playground customers 1–4 correspond to identifiers 1001–1004. Choose transaction (TX), invoice (INV) or profile (C). Conditions include normal, permission, owner, timeout, outage, malformed, duplicate, lost_ack, matches and eligibility. Use matches with a recent-payment search, eligibility with a refund, and lost_ack or duplicate with a change. The sandbox accepts fictional inputs only.
