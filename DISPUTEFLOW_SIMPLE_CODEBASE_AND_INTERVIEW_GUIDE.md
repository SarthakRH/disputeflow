# DisputeFlow: Simple Project, Codebase, and Interview Guide

**Guide based on the repository as inspected on 2 October 2026.** This explains the implemented prototype. A feature described as a future goal should not be presented as already deployed or validated.

## 1. The project in one minute

DisputeFlow is a **payment-dispute decision-support prototype**. A payment dispute happens when a customer challenges a transaction. A merchant or operations team then has to decide whether to accept the dispute or contest it with evidence, often under a deadline.

DisputeFlow takes a structured case and the evidence supplied with it. It classifies the case, checks which evidence is actually useful, highlights missing proof, estimates a prioritisation score, suggests an action, requests human review where needed, drafts a response, and creates an **internal simulated filing record**. Later, a person can record the observed outcome and the system can store that outcome for future model training.

The key idea is **evidence before automation**: a shipping address is not proof of delivery; a missing authentication result is not proof of authentication; an AI-generated sentence is not evidence.

### The honest 30-second interview description

> I built DisputeFlow as an evidence-first workbench for payment-dispute operations. It imports structured cases, validates the supplied artifacts, runs a staged analysis using deterministic checks, an LLM, and a model or demo heuristic, then pauses for human approval when the case needs judgment. It drafts a rebuttal from supplied facts and records an internal simulated filing. The UI exposes the evidence, gaps, decision trail, and outcome. It is a prototype: it does not submit to a bank or payment network, and its synthetic-data model is not a proven win-rate predictor.

## 2. Why it is useful

An analyst may need to look across payment records, invoices, shipping updates, refund records, and customer messages. DisputeFlow puts those inputs into one case view and makes three things explicit:

1. **What is known?** Supplied transaction facts and evidence artifacts.
2. **What is missing?** Reason-specific gaps, such as reliable delivery or authentication proof.
3. **What happens next?** Accept, contest, or escalate for human review, with a visible reason and trace.

Potential value is faster triage, more consistent evidence checks, easier review, and a record of decisions. The repository demonstrates the workflow; it does **not** establish measured time savings, customer demand, or improved real-world dispute outcomes.

## 3. Important terms and boundaries

| Term | Plain meaning in this project |
|---|---|
| Case | One dispute plus its transaction, evidence, analysis, and status. |
| `case_id` | Business-facing identifier for that case. |
| `session_id` | Identifier used by the API, stored events, and workflow thread. |
| Evidence artifact | A supplied JSON document or fact, such as an invoice or delivery confirmation. Its type and content matter. |
| Reason code | Why the customer disputes the payment, such as fraud or product not received. |
| Strategy | Proposed action, score, reasoning, and arguments. |
| Human review | A pause where a person approves, rejects, or asks for re-analysis. |
| `DF-SIM-...` | Internal simulated filing reference. It is **not** confirmation from Stripe, Razorpay, Visa, a bank, or a network. |
| Outcome | A subsequently recorded won, lost, or withdrawn result. Demo results are not real training evidence. |

The project has no live payment-provider filing, automatic external evidence collection, OCR, production-grade network rules engine, or validated real-world win prediction. The checked-in 20 cases and their artifacts are synthetic demonstration data.

## 4. The full flow, first as a story

Imagine a customer says a product never arrived. The input contains the transaction, dispute amount, reason, and any invoice, tracking, or delivery records.

1. **Import/create:** The backend validates the JSON. In the usual GitHub-source configuration it reads a versioned manifest and referenced artifacts. Local API creation is available when configured for local input or tests.
2. **Save:** The case is stored under a `session_id` before analysis. Starting a workflow is a separate action. A GitHub “fetch one and start” request combines import and start for one eligible case.
3. **Intake:** An LLM tries to classify reason, phase, risk, urgency, and summary. A conservative local fallback is used on provider failure.
4. **Evidence assembly:** Supplied artifacts are scored and checked. The system records missing reason-specific evidence. For “product not received,” an address alone cannot satisfy delivery proof.
5. **Strategy:** A model score, or an explicitly allowed demo/development heuristic, contributes to prioritisation. An LLM proposes a strategy. Deterministic policy then checks for blockers and can force human escalation even if the score is high.
6. **Human review:** When required, the workflow pauses. A person can approve, reject, or request re-analysis. Demo mode deliberately requests review.
7. **Response:** The LLM drafts a rebuttal from the case and supplied evidence. Code checks for unsupported delivery claims and leaked internal scores. A failed draft goes to review.
8. **Filing validation:** The filing agent checks required evidence and draft presence. If approved it creates `DF-SIM-...` and marks the case `awaiting_outcome`. It does not call a processor. A rejected package returns to review; a human override is also marked as simulated.
9. **Outcome/feedback:** A person can record won, lost, or withdrawn after simulated filing. The feedback agent extracts lessons. Outside demo mode, eligible observed outcomes can be stored for later batch retraining.

```text
GitHub manifest or local case
    -> validation and database record
    -> intake -> evidence -> strategy
    -> optional human pause and decision
    -> response draft -> filing checks
    -> simulated filing -> awaiting outcome
    -> human-recorded outcome -> lessons / eligible training row
```

**Important distinction:** `/github/sync` imports and validates cases; it does not automatically analyze every imported case. `/github/fetch-one-and-start` chooses one eligible case and starts its pipeline.

## 5. How the code is arranged

The shortest mental model is: **React UI -> FastAPI routes -> service/workflow -> agents and rules -> database -> UI events**.

### Backend entry points and API

| File | What to understand |
|---|---|
| `backend/main.py` | Application entry point. |
| `backend/api/routes.py` | FastAPI app, health checks, create/list/detail/start/decision/outcome routes, event and WebSocket routes, GitHub sync and webhook routes. Start reading here to follow a user action. |
| `backend/api/schemas.py` | Validates incoming API bodies: new case, supplied artifacts, human decision, and outcome. |
| `backend/api/dependencies.py` | API authentication and request limiting; WebSocket authentication. |
| `backend/core/config.py` | Environment settings, provider selection, database URL, demo/model switches, GitHub source, and production configuration checks. |

**Main API calls:** `GET /disputes`, `GET /disputes/{session_id}`, `POST /disputes/{session_id}/start`, `POST /disputes/{session_id}/decide`, `POST /disputes/{session_id}/outcome`, `GET /disputes/{session_id}/events`, `POST /github/sync`, `POST /github/fetch-one-and-start`, and `GET /model/status`. `POST /disputes` is only allowed in the configured local-input mode or tests. Most routes need an API key or configured verified bearer token; basic health/root and the signed webhook have different rules.

### The case data and database

| File | Responsibility |
|---|---|
| `backend/models/dispute.py` | Canonical Python/Pydantic objects: transaction, evidence, source, strategy, response, filing, case, statuses and reason codes. |
| `backend/models/agent_outputs.py` | Schemas for structured LLM outputs. They constrain what each agent can return. |
| `backend/db/models.py` | SQLAlchemy tables: cases, progress events, audit entries, GitHub import/sync/webhook records, training outcomes. |
| `backend/db/session.py` | Async database engine and sessions. Local development can use SQLite; production configuration expects PostgreSQL. |
| `backend/repositories/disputes.py` | Reads and writes cases, handles versions, and stores/replays ordered progress events. |
| `alembic/versions/` | Database migration history. |

The case payload is stored as JSON in the `cases` table. A separate `pipeline_status` tracks processing. Events are stored with sequence numbers so a reconnecting UI can ask for events after the last one it saw. Audit entries are separate from ordinary progress events.

### The workflow brain

| File | Responsibility |
|---|---|
| `backend/workflows/state.py` | Shape of the data passed between workflow stages. |
| `backend/workflows/graph.py` | LangGraph nodes and routing: intake, evidence, strategy, review, response, filing, outcome waiting, and accepted/closed path. |
| `backend/services/workflow.py` | Starts cases, saves each stage, emits progress, accepts decisions, resumes work, and records outcomes. |
| `backend/agents/case_io.py` | Converts case objects to/from graph state and creates trace entries. |

**What LangGraph adds:** named stages, conditional routes, and a review interrupt. The service wraps the graph because API/database/event handling also matters. The graph uses an in-memory `MemorySaver` checkpoint by default. The database persists cases and events, and `WorkflowService` has a fallback resume path when a graph snapshot is unavailable. Do not claim a fully durable cross-replica LangGraph checkpoint system; that would need shared checkpoint storage and stronger production execution design.

### Each agent, in plain language

| File | Job |
|---|---|
| `backend/agents/intake_agent.py` | Summarises and classifies the incoming case; handles LLM failure conservatively. |
| `backend/agents/evidence_assembly_agent.py` | Scores supplied evidence and lists gaps. |
| `backend/agents/strategy_agent.py` | Gets a model/heuristic score, asks an LLM for an action, then applies rule-based escalation gates. |
| `backend/agents/response_drafting_agent.py` | Drafts a rebuttal and checks that it does not expose internal scores or assert unsupported delivery. |
| `backend/agents/filing_agent.py` | Checks package requirements and creates only a simulated filing record. |
| `backend/agents/feedback_loop_agent.py` | Extracts lessons after an observed outcome. |
| `backend/agents/llm_config.py` | Shared provider setup and structured-output validation for OpenRouter, OpenAI, or Groq. |
| `backend/agents/evidence_factory.py` | Converts supplied facts/artifacts into typed evidence items. |

These “agents” are specialised program stages, not independent employees. The LLM handles interpretation and writing; Python policy decides whether missing evidence or risk requires review. A score or model sentence cannot create a missing fact.

### Evidence, prediction, and learning

| File | Responsibility |
|---|---|
| `backend/utils/evidence_quality.py` | Deterministic checks such as credible delivery proof and positive authentication. |
| `backend/models/ml_predictor.py` | Extracts features, loads model artifact, calculates score/fallback, reports model status, and trains/evaluates a model. |
| `backend/services/learning.py` | Saves eligible observed outcomes and controls export/retraining threshold. |
| `backend/utils/audit.py` | Creates and verifies hash-chained, HMAC-signed audit records. |
| `backend/utils/redact.py` | Reduces sensitive details in diagnostics. |

The initial XGBoost training data are synthetic, generated from hand-written rules. Metrics on those labels mainly show how well the model learned the simulator, **not** how often merchants win real disputes. The fallback heuristic is a demonstration/development mechanism. The real-outcome path requires a sufficient number of suitable rows before retraining and excludes demo-mode outcomes.

### GitHub input path

| File | Responsibility |
|---|---|
| `backend/services/github_client.py` | Reads selected files/commits from GitHub via HTTP. |
| `backend/services/github_normalize.py` | Validates manifest shape, maps fields to the case model, restricts artifact paths, and checks SHA-256 hashes. |
| `backend/services/github_source.py` | Syncs/imports cases, tracks source identity/version, avoids duplicate work, and selects one eligible case. |
| `disputes/input/` | 20 versioned synthetic case manifests in this repository. |
| `disputes/artifacts/` | Referenced synthetic JSON evidence. |

The configured source repository and ref come from environment settings; the checked-in sample files show the expected format. Importing JSON does not execute downloaded source code. The backend records source path, commit, blob hash, and artifact metadata so analysts can inspect provenance. A GitHub push webhook verifies its signature and de-duplicates deliveries before triggering applicable sync behavior.

### Frontend

| File | Responsibility |
|---|---|
| `frontend/src/App.tsx` | Main operations dashboard: case queue, filters, source/model status, case detail, evidence, strategy, review controls, outcome controls, and raw record. |
| `frontend/src/types/api.ts` | TypeScript shapes for API responses and events. |
| `frontend/src/utils/api.ts` | HTTP calls to the backend. |
| `frontend/src/hooks/usePipelineSocket.ts` | Despite its name, the current hook polls stored HTTP events about every three seconds. |
| `frontend/src/App.css` | Visual design. |
| `frontend/api/[...path].ts` | Same-origin API proxy for the Vercel frontend. |

The backend also exposes a WebSocket endpoint, but the current frontend event hook uses HTTP polling. This matters in serverless deployments because stored event replay works across separate instances; an in-process WebSocket broadcaster does not by itself fan out across replicas.

### Scripts, configuration, and tests

| Location | Purpose |
|---|---|
| `scripts/generate_demo_disputes.py`, `scripts/generate_training_data.py` | Build demonstration cases and synthetic model data. |
| `scripts/retrain_model.py`, `scripts/evaluate_model.py` | Model training and evaluation utilities. |
| `scripts/import_real_outcomes.py`, `scripts/collect_stripe_outcomes.py` | Separate utilities for governed outcome collection/import; they do not make the main app a live Stripe filing integration. |
| `scripts/check_database.py`, `scripts/check_vercel_release.py`, `scripts/validate_github_cases.py` | Operational checks and input validation. |
| `backend/tests/`, `frontend/src/*.test.ts*` | API, routing, safety, GitHub, model, auth, UI/API behavior tests. Their presence is not proof that this guide's checkout was just tested. |
| `Dockerfile`, `docker-compose.yml`, `frontend/Dockerfile`, `frontend/nginx.conf` | Container setup. |
| `vercel-backend.json`, `frontend/vercel.json`, `requirements-vercel.txt` | Vercel-oriented deployment configuration. |
| `.env.example` | Example configuration; use your own private values. |

## 6. Follow one click through the code

For “Fetch one and start” in the dashboard:

1. `App.tsx` calls `api.githubFetchOneAndStart()` from `utils/api.ts`.
2. `routes.py` handles `POST /github/fetch-one-and-start` and checks whether analysis is available.
3. `GitHubDisputeSource.fetch_one()` finds an eligible manifest, reads its referenced artifacts through `GitHubClient`, and normalises them with `github_normalize.py`.
4. `DisputeRepository` stores the case; `WorkflowService.start()` marks it running and begins the graph.
5. Each graph node calls its matching agent. The service saves updated case JSON and ordered events after stages.
6. The frontend polls `/disputes/{session_id}/events?after=N`, refreshes the case, and shows current evidence, recommendation, and review state.
7. If review is requested, the analyst's decision calls `/disputes/{session_id}/decide`; `WorkflowService` resumes from the checkpoint or its fallback path.

This path is useful to explain in an interview because it connects UI, API, source validation, workflow, storage, and human control in one example.

## 7. Design choices and tradeoffs to explain

- **Structured case model:** Keeps transaction facts, evidence, strategy, and filing separate. This prevents a simple address field from being mistaken for a delivery document.
- **Hybrid AI and rules:** LLMs can summarise and draft, but deterministic gates enforce key evidence requirements. This reduces unsupported claims, though the rules still need domain-owner validation for real payment rails.
- **Human review:** Risk, missing evidence, later dispute phases, low confidence, high amount, or demo configuration can trigger a pause. Review decisions are visible and recorded.
- **Versioned GitHub source:** Easy to demonstrate and audit inputs by commit/hash. It is not a substitute for authorised payment, merchant, or document-system connectors.
- **Stored progress events:** The UI can reconnect and replay progress. The WebSocket fan-out and LangGraph checkpoint are still process-local by default.
- **Synthetic model:** Useful for exercising the pipeline and feature plumbing. It cannot support an accuracy or ROI claim against real issuer decisions.
- **Simulated filing:** Lets the team test workflow state and UI without making a payment-network submission. The name and reference must remain clearly labelled.

## 8. Interview questions and straightforward answers

**What problem did you solve?**  
Payment-dispute teams must gather scattered evidence and decide what to do. The prototype centralises a case, checks evidence quality, suggests a next step, and records human decisions.

**Why use multiple agents?**  
The tasks have different inputs and checks: intake classifies, evidence analysis finds gaps, strategy recommends, drafting writes, filing validation checks package readiness, and feedback extracts lessons. Splitting them makes each stage easier to inspect and test. The agents still run inside one controlled workflow.

**What happens if the LLM is wrong or unavailable?**  
Structured schemas reject malformed output. Deterministic checks can override unsafe recommendations. Some stages use conservative fallback; drafting and filing can fail closed or route to review. The system does not treat an LLM statement as new evidence.

**How is the model score calculated, and can you trust it?**  
The code extracts numeric and Boolean features from amount, evidence, authentication, reason, payment method, and risk, then uses a model artifact or allowed fallback. The bootstrap training labels are synthetic. I would present the score as a demo prioritisation signal, not a validated probability of winning.

**What if an analyst rejects a case?**  
The review route moves it to an accepted/closed treatment instead of proceeding to a simulated filing. A modify decision re-runs evidence and strategy.

**Does it submit disputes to Razorpay or Stripe?**  
No. Filing validation creates an internal `DF-SIM` reference. A real system would need an approved provider adapter, credentials, submission idempotency, acknowledgements, reconciliation, and rules review.

**Where is state kept?**  
The database stores case payloads, statuses, events, audit entries, source imports, and eligible training outcomes. The LangGraph checkpoint uses in-memory storage by default; the service has a fallback resume implementation if the checkpoint is gone.

**How is GitHub input made safer?**  
The importer validates schema and allowed paths, checks artifact hashes, records commit provenance, and does not execute repository code. The webhook verifies a signature when configured.

**How do users see live progress?**  
The backend stores sequenced events. The current React hook polls for events after the last sequence roughly every three seconds. A WebSocket API exists, but the frontend currently relies on polling.

**How is auditing handled?**  
Each stage saves case state and progress. Separate audit entries link each entry hash to the previous hash and include an HMAC signature, making later tampering detectable when the chain is verified.

**What are the biggest production gaps?**  
Real authorised data connectors and filing, validated outcome labels/model governance, payment-rail-specific approved rules, multi-tenant access control, durable shared checkpoints/background jobs, and operational monitoring. These are future engineering work, not features already proven by the demo.

**What would you improve first?**  
I would pick one narrow real workflow: approved ingestion of a single payment provider's dispute and evidence metadata, human-reviewed package creation, and measured analyst outcomes. I would keep real submission disabled until end-to-end validation and rules ownership are in place.

## 9. A study order that makes the code easy to learn

1. Read sections 1–4 of this guide and explain the flow aloud without code.
2. Open one JSON file in `disputes/input/` and follow its referenced files in `disputes/artifacts/`.
3. Read `backend/models/dispute.py` to see what a case contains.
4. Read the key routes in `backend/api/routes.py`, then `backend/services/workflow.py`.
5. Draw the branches in `backend/workflows/graph.py`; inspect one agent at a time.
6. Read `backend/utils/evidence_quality.py` and `backend/agents/strategy_agent.py` to understand the guardrails.
7. Follow `frontend/src/App.tsx` -> `utils/api.ts` -> polling hook for the user-facing path.
8. Use `backend/tests/test_pipeline.py`, `test_routing.py`, `test_github_source.py`, and `test_audit.py` as examples of expected behavior. Run tests when you want to claim a current passing result.

For deeper deployment and implementation notes, see `README.md`, `DISPUTEFLOW_PROJECT_REFERENCE.md`, `DISPUTEFLOW_IMPLEMENTATION_REPORT.md`, and `docs/`. This guide is the interview-friendly map; the code remains the source of truth when implementation changes.
