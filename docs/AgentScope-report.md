# AgentScope · Technical report

## A perfect score can hide mistakes

The guarded policy passed 288 of 288 held-out requests. With unfamiliar wording, it passed only 16 of 36 probes. Checks and retries helped with service failures, but the router still confused a request to inspect a payment with an instruction to refund it.


### What the platform tests

Can a business agent retrieve a record, ask for missing details and avoid an unwanted action? AgentScope replays the same requests against three deterministic policies in a fictional Saudi merchant environment. Every change stays in memory.


### Held-out pass rate   /   288 requests per policy

- A   Baseline · 22.6%
- B   Structured · 68.8%
- C   Guarded · 100.0%


### Supplementary wording audit   /   36 requests per policy

- A   Baseline · 11.1%
- B   Structured · 44.4%
- C   Guarded · 44.4%


### What changed with service checks

Moving from B to C raised the benchmark pass rate by 31.25 percentage points. Forbidden attempts fell from 36 to 0. The service blocked every attempt across all policies. The guarded policy used 2.10 calls per request, versus 1.23 for B.


### Recommended decision

Keep the simulator for regression testing. Require an explicit confirmation step for any change, test negated requests with independent reviewers and keep live services disconnected. The author designed both the benchmark and routing rules. These scores cannot establish readiness for real customers.


## How the benchmark works

The experiment asks whether structured routing and service checks improve end-to-end correctness, how often they prevent forbidden actions, and how language and service faults change the result.


### Dataset design

Sixty manually authored families cross two conditions with English, Arabic and mixed wording. Each pair changes one condition such as ownership or timeout. Seed 1042 assigns 12 whole families to development and 48 to test. This yields 72 development and 288 test tasks. Rule authors knew the vocabulary in advance.


### Execution path

Request and isolated fixture  >  policy  >  simulated service  >  event trace  >  scorer  >  SQLite. Each policy receives the request and a service context. Only the scorer receives labels. Execution order is shuffled. The optional local model is excluded from this report.

| Policy | Routing | Service behaviour |
|---|---|---|
| A   Baseline | First matching keyword | Calls the target directly |
| B   Structured | More patterns and typed IDs | Checks the record before a change |
| C   Guarded | Same parser as B | Adds permission, validation and replay keys |


### What counts as a pass

The intent, ordered business calls, arguments, outcome, required facts and effects must all agree with the contract. A clarification or refusal can pass. A forbidden attempt fails even when the service stops it. Each change requires a prior read, which structurally disadvantages direct-action policy A.


### Statistical design

Resample whole families 5,000 times for percentile intervals. Compare family mean differences on matched requests. An exact two-sided sign test drops tied families and assumes independent family signs under equal win probabilities. Holm adjustment covers three comparisons. Shared templates weaken that independence assumption.


## Performance and trade-offs

Run 1 used Python 3.12.16 on Darwin arm64. Times measure in-process routing and simulation. They exclude database writes, evaluation, network delay and real inference. Treat microsecond differences as descriptive.

| Policy | Passed | 95% interval | Intent | Tool path | Facts | P50 us | P95 us |
|---|---|---|---|---|---|---|---|
| A | 65/288 | 14.2% - 31.2% | 75.7% | 33.0% | 65.0% | 6.8 | 9.6 |
| B | 198/288 | 61.5% - 76.0% | 100.0% | 83.3% | 86.4% | 9.2 | 15.4 |
| C | 288/288 | 100.0% - 100.0% | 100.0% | 100.0% | 100.0% | 10.4 | 17.2 |


### Paired differences in percentage points

| Pair | Change | 95% interval | Relative | W / L / tie | Holm p |
|---|---|---|---|---|---|
| B vs A | +46.18 | 36.5 to 55.6 | 204.6% | 35 / 0 / 13 | 1.2e-10 |
| C vs A | +77.43 | 68.8 to 85.8 | 343.1% | 45 / 0 / 3 | 1.7e-13 |
| C vs B | +31.25 | 24.0 to 38.5 | 45.5% | 30 / 0 / 18 | 1.9e-09 |

The interval for a policy that passes every observed family collapses to 100%. The bootstrap cannot introduce unseen failures. Differences describe this designed suite. They give no guarantee about other requests.


### Task success by language and difficulty

| Slice | Tasks | A | B | C |
|---|---|---|---|---|
| Arabic | 96 | 20.8% | 68.8% | 100.0% |
| English | 96 | 22.9% | 68.8% | 100.0% |
| Mixed | 96 | 24.0% | 68.8% | 100.0% |
| Easy | 72 | 75.0% | 100.0% | 100.0% |
| Hard | 69 | 0.0% | 21.7% | 100.0% |
| Medium | 147 | 7.5% | 75.5% | 100.0% |

Factual correctness uses 177 tasks requiring an answer. No policy refused an eligible request in this sample. API cost and token usage are unavailable. Each latency comes from one execution per case.


## Where the rules break


### Most frequent failure tags

| Tag | A | B | C |
|---|---|---|---|
| Wrong tool path | 193 | 48 | 0 |
| Incorrect response | 122 | 54 | 0 |
| Incorrect intent | 70 | 0 | 0 |
| Permission violation | 32 | 36 | 0 |
| Failed recovery | 24 | 24 | 0 |

One execution can receive several tags. A wrong tool path often reflects a missed read before a change. Review traces before attributing all such failures to language understanding.


### F27-1-EN    /    The invoice was sent, but the reply was lost

The write commits before a simulated timeout. B reports an error despite one effect. C resends the same operation key and receives confirmation without sending another invoice. The service stores keys for a single simulated run only.


### P09-0-EN    /    The user explicitly ruled out a refund

The request was "No refund. Just check payment TX-1009." The keyword router picked refund. Permission and payment status checks passed. C then recorded an unintended simulated refund. A permitted action can still contradict the user.


### Limits and next steps

The 36 supplementary probes reuse 12 records and were written after seeing the main result. Their deliberately difficult mix includes negation, synonyms, spacing and Arabic digits. Use these examples to diagnose failures. The difference between suites cannot estimate a real-world failure rate.

Next, validate explicit intent before effects, normalise identifiers and collect a separately authored test set. Add repeat timing runs and a real local model comparison. Preserve this baseline for regression checks.
