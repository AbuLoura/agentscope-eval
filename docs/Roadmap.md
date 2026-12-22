# From simulator to a supervised evaluation service

## Next experiments

| Stage | Change | Decision evidence |
|---|---|---|
| 1 · Intent | Add an explicit confirmation state for sensitive changes. Separate read and write permissions. | Evaluate unintended effects, clarification burden and completion time on new cases. |
| 2 · Language | Ask independent Arabic and English speakers to write unseen, synthetic requests. Include negation, numeral styles, omissions and corrections. | Compare reviewer agreement, then adjudicate discrepancies before freezing a fresh test set. |
| 3 · Models | Connect a local Ollama router. Pin the model version, prompt, sampling parameters and service contract. | Repeat runs and compare variance, malformed outputs, latency and refusals with the frozen rules. |
| 4 · Reliability | Persist operation keys and receipts transactionally. Simulate simultaneous requests, process restarts and delayed responses. | Demonstrate a single durable effect for repeated operation IDs across restarts. |
| 5 · Integration | Use a provider sandbox or recorded synthetic contract fixtures in an isolated test environment. | Check parity with expected schemas, error classes, consent checks and retry semantics. |
| 6 · Governance | Establish review ownership, trace retention, data minimisation and explicit conditions for releasing changes. | Require human review of high-impact failures and maintain a rollback plan. |

## Possible infrastructure design

Keep the evaluator separate from the agent runtime. The runtime emits a versioned trace containing only the request category, synthetic identifiers, validated calls, service outcomes and final result. A replay worker evaluates each trace against a pinned contract. A relational store links evaluations to policy and benchmark revisions. A read-only dashboard compares candidate versions on the same cases.

Start with read-only provider sandboxes. Preserve service-side access controls, require explicit confirmation before state changes and avoid storing customer text or real credentials in a portfolio repository. Use a dedicated permission service, durable receipts and an operational review process before considering a real integration. None of those production components are included here.

## Reporting discipline

Keep original and post-hoc results separate. Label model-backed and rule-based runs explicitly. For genuine model tests, collect provider usage metadata only when available. Report operational cost only when backed by actual billing measurements. Set acceptance criteria before evaluating a new release and retain examples where the candidate performs worse.
