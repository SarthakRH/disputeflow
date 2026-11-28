# DisputeFlow: Project Reference

**Project state:** implementation/demo platform for payment-dispute decision support  
**Primary stack:** FastAPI, LangGraph, SQLAlchemy, XGBoost, React/TypeScript, PostgreSQL/SQLite, Docker  
**Default operating currency:** INR, while the data model supports a defined set of ISO currencies  
**Important truth-in-advertising statement:** DisputeFlow currently analyses supplied case facts and creates an **internal simulated filing record**. It does not file a dispute with Razorpay, Stripe, Visa, Mastercard, an issuer, or an acquiring bank. Its bootstrap model is trained on synthetic, heuristic labels—not issuer decisions—and is decision support rather than an outcome prediction service.

## 1. Executive summary

DisputeFlow was designed as an operations console for the difficult middle part of dispute management: turning an incoming payment dispute and its available evidence into a consistent, reviewable recommendation and rebuttal package. It is built around a conservative principle: the system may organise, score, and draft from evidence that is actually present, but must never make up a delivery, authentication, refund, customer-contact, or transaction fact.

The product takes a structured dispute record, classifies it, evaluates the supplied evidence against the reason code, produces a probability-like prioritisation signal and recommended action, pauses for a human when the risk or factual gaps warrant it, drafts a response, validates the package, and records a simulated filing. After a human records a final observed outcome, the system stores a training-ready row and extracts lessons. This creates the shape of a future closed-loop dispute-operations system without overstating the present level of integration or model maturity.

## 2. Intended users and problem addressed

### Intended users

- Payment-operations and risk teams handling chargebacks or payment disputes.
- Merchant-support teams who need a single view of transaction facts, evidence gaps, and recommended next actions.
- Risk/ML teams evaluating which evidence patterns correlate with favourable outcomes.
- Compliance, quality-assurance, and management users who need traceability for every automated recommendation and human override.

### The operating problem

Payment disputes are often handled through fragmented exports, support tools, payment-provider dashboards, courier records, invoices, and email threads. That produces several recurring issues:

- Evidence is inconsistent, incomplete, and difficult to assess quickly.
- Teams may treat weak signals, such as a shipping address, as proof of delivery.
- Analysts can spend time drafting cases with little chance of success while missing high-value or time-sensitive cases.
- Decisions may not have a durable explanation, audit record, or feedback loop.

DisputeFlow addresses those process problems through structured inputs, evidence-specific rules, a human-in-the-loop workflow, and auditable state transitions.

## 3. What the project is—and what it deliberately is not

| Area | Implemented behaviour | Explicit boundary |
|---|---|---|
| Workflow | Intake → evidence → strategy → review when needed → response → filing simulation → outcome | No autonomous end-to-end filing to a payment network |
| AI | LLM-based structured classification, strategy, rebuttal, and lessons | No unconstrained LLM output; no invented facts |
| Evidence | Evaluates supplied typed artifacts and structured transaction facts | No OCR, document retrieval, Stripe/Razorpay lookup, Gmail search, or courier lookup in the current app |
| Prediction | XGBoost/heuristic estimate based on supplied evidence pattern | Not validated against issuer/network outcomes in bootstrap mode |
| Source of truth | Versioned GitHub JSON manifest or local development input | The configured GitHub repository is not itself a live payment-system connector |
| Filing | `DF-SIM-...` internal confirmation reference | Not a processor, acquirer, Visa, Mastercard, or issuer confirmation |
| Learning | Stores real observed outcomes and can retrain after a minimum-row threshold | No continuous online learning; no fabricated outcomes; demo outcomes are excluded |

## 4. Product capabilities

### 4.1 Case intake and normalisation

Each case has a durable case ID and workflow session ID. The API validates:

- Dispute amount (greater than zero and capped at 50,000,000), currency, reason code, and dispute phase.
- Merchant and customer identifiers, payment method, transaction amount, billing/shipping address, IP address, and device fingerprint.
- Authentication signals: AVS match, CVV verification, and 3-D Secure authentication.
- Up to 20 typed supplied artifacts, each with a constrained type, title, and content.
- Optional idempotency key for safe creation/retry behaviour.

Supported payment methods are card, UPI, netbanking, and wallet. Supported dispute reasons include fraudulent, unauthorized, product not received, product unacceptable, duplicate, subscription cancelled, credit not processed, and general. The model also recognises inquiry, retrieval, chargeback, pre-arbitration, and arbitration phases.

Transaction facts and evidence are intentionally separate. For example, an address in the transaction record is not converted into delivery proof.

### 4.2 Evidence intelligence

Artifacts are represented as typed `EvidenceItem` records, including delivery proof, signed delivery, customer communication, refund policy, transaction receipt, service documentation, IP log, device fingerprint, AVS/CVV verification, 3DS authentication, usage log, terms of service, and other.

The evidence stage:

1. Preserves the supplied evidence inventory and provenance.
2. Assigns relevance scores.
3. Identifies factual gaps required by the dispute reason.
4. Applies deterministic quality checks before any strategy can rely on an item.
5. Sends the case to human review if evidence processing itself fails or the evidence origin needs confirmation.

The most important guardrails are intentionally strict:

- A shipping address alone is never delivery proof.
- A product-not-received case needs confirmed delivery plus meaningful tracking/carrier/date/signature detail to be treated as supported.
- A false or absent 3DS signal is not positive authentication.
- Missing refunds, tracking, customer communication, or authentication are recorded as gaps, not silently inferred.

### 4.3 Intake and risk classification

The intake agent uses a structured LLM response to classify the reason, phase, urgency, risk, and summary. If the model/provider is unavailable, the system records a conservative local classification and a bounded diagnostic rather than failing open or inventing analysis.

### 4.4 Strategy and prioritisation

The strategy stage combines:

- An XGBoost probability model when a valid model artifact is available.
- A deterministic heuristic fallback only where explicitly permitted (development/demo conditions).
- A structured LLM recommendation that is then constrained by deterministic policy.

The feature vector contains dispute amount; evidence count; average and maximum relevance; credible delivery; positive authentication; customer communication; transaction receipt; reason-code indicators; payment-method indicators; AVS; CVV; 3DS; and numeric risk level.

The output contains recommended action (`contest`, `accept`, or `escalate_to_human`), win probability, confidence, reasoning, key arguments, evidence strength, estimated effort, escalation risk, and a human-readable list of model inputs.

Probability is not allowed to override facts. The strategy policy forces human escalation for incomplete or low-confidence cases, missing reason-critical evidence, high/critical risk, pre-arbitration/arbitration, and cases over the review threshold. A product-not-received case with no credible delivery proof cannot remain an automated `contest` recommendation simply because another score looks favourable.

### 4.5 Human review and override

Human review is a first-class workflow state, not a UI afterthought. LangGraph pauses using an interrupt; the persisted case records the requested time, review origin, stage, estimated probability, risk level, open/closed state, and final decision.

Supported decisions are approve, reject, and modify/re-analyse. Approval resumes the same workflow:

- Evidence-origin review continues into strategy.
- Strategy-origin review continues into response drafting.
- Filing-origin approval can create a clearly labelled human override of a **simulated** filing validation.

There is no silent automatic approval unless the explicit configuration enables it. Rejected cases transition to an accepted/closed treatment rather than proceeding to filing.

### 4.6 Response drafting

The response agent receives only the case facts, evidence, and chosen strategy. It drafts a rebuttal and evidence summary, records the compiled evidence IDs and word count, and validates the result before it is displayed or advanced.

The drafting prompt and validation reject:

- Internal model probability/confidence or synthetic-training language in merchant-facing text.
- Invented tracking numbers, signatures, communications, authentication, delivery claims, or refund claims.
- Overstated language such as “proves” when the supplied evidence does not support it.

An unsafe draft is withheld and routed to review; a legacy unsafe draft can remain in the raw audit record but is not shown as a filing-safe normal response.

### 4.7 Filing simulation and outcome feedback

The filing agent validates that the response and reason-specific evidence requirements are met. Passing packages receive an internal `DF-SIM-...` reference and move to `awaiting_outcome`. The reference must never be interpreted as an external confirmation.

After filing simulation, a human can record `won`, `lost`, or `withdrawn`, with a reason/feedback note. The feedback agent derives lessons. Outside demo mode, final observed outcomes are persisted as training rows and may trigger a retrain only after the configured minimum number of real rows (default 50). This is deliberately batch-oriented and controlled.

## 5. End-to-end workflow

```text
Case source / local development input
        ↓
Validated case record
        ↓
Intake classification
        ↓
Evidence assembly + deterministic gap checks
        ↓
XGBoost/heuristic score + LLM strategy + policy guard
        ↓
Human review when required ── reject → accepted/closed
        ↓ approve / resume
Response drafting + safety validation
        ↓
Filing-package validation
        ↓
Internal simulated filing (DF-SIM-...)
        ↓
Awaiting observed outcome
        ↓
Won / lost / withdrawn → lessons + training-outcome storage → controlled retraining
```

The workflow state is persisted with a session/thread identifier so an approval resumes the existing case rather than recreating work. Progress events are stored with monotonically increasing sequence numbers and replayed to reconnecting clients.

## 6. Architecture and implementation

### 6.1 Backend

The backend is a FastAPI service organised into API routes, Pydantic models, agents, a LangGraph state graph, persistence repositories, utilities, and services.

| Component | Responsibility |
|---|---|
| `backend/api/routes.py` | HTTP endpoints, GitHub webhook handling, events and WebSocket interfaces |
| `backend/models/dispute.py` | Strict domain models for cases, transactions, evidence, strategy, responses, source metadata, and filings |
| `backend/workflows/graph.py` | StateGraph topology, routing, review interrupt, simulated-filing override, and outcome state |
| `backend/services/workflow.py` | Durable start/resume orchestration, state persistence, progress broadcasts, idempotent decisions, and outcome handling |
| `backend/agents/*` | Intake, evidence assembly, strategy, response drafting, filing, and feedback responsibilities |
| `backend/models/ml_predictor.py` | Feature extraction, model loading, prediction, metrics manifest, and training |
| `backend/services/github_*` | Read-only GitHub client, safe normalisation, sync, and version provenance |
| `backend/services/learning.py` | Real-outcome persistence and controlled retraining |
| `backend/utils/audit.py` | Hash-chained, HMAC-signed audit entries |
| `backend/utils/redact.py` | Sensitive-value redaction/bounded diagnostics |

### 6.2 Data persistence

SQLAlchemy supports SQLite for local development/tests and PostgreSQL for production. The principal tables are:

- `cases`: full serialised case payload, user-visible status, pipeline status, version, error, and timestamps.
- `progress_events`: durable event stream, uniquely ordered by session and sequence.
- `audit_entries`: agent/action data plus previous hash, entry hash, and HMAC signature; tampering is detectable.
- `github_imports`: source identity, import key, path, commit/blob SHA, session link, and rejection reason.
- `github_sync_state`: latest commit and import/rejection counters.
- `github_webhook_deliveries`: idempotency record for webhook deliveries.
- `training_outcomes`: unique case ID, extracted features, binary final outcome, and timestamp.

Case saving increments a version, enabling optimistic-concurrency protection where expected versions are used.

### 6.3 LLM integration

The shared LLM layer supports OpenRouter, OpenAI, and Groq, with OpenRouter configured as the default. It uses JSON mode, embeds the expected Pydantic schema, rejects markdown/trailing/duplicate output, retries failures, and validates the returned object. Errors are stored as short bounded diagnostics rather than expansive provider responses or secret-bearing logs.

In development, missing credentials may allow conservative fallback behaviour where configuration permits it. Production is intended to require valid credentials and a trained model artifact.

### 6.4 Machine learning implementation

The model is XGBoost wrapped in calibration (`CalibratedClassifierCV`). Training:

1. Validates finite feature values and binary labels.
2. Requires both classes and at least 15 rows in each class for tuning/calibration/evaluation.
3. Splits data into 60% tuning train, 20% tuning validation, and 20% untouched holdout.
4. Tunes selected XGBoost hyperparameters with Hyperopt/TPE.
5. Trains a calibrated final model and writes an artifact plus JSON manifest/checksum.
6. Reports ROC-AUC, PR-AUC, Brier score, classification report, parameters, dataset kind, and a prominent metrics caveat.

The initial 2,000-row training corpus is generated from hand-written synthetic heuristics. Its metrics measure agreement with its own simulator labels, not issuer accuracy. The UI exposes this distinction and does not present synthetic metrics as a business claim.

### 6.5 Frontend

The React/TypeScript dashboard is an operations workspace, styled as a dark “Midnight Signal” intelligence console. It includes:

- System status, GitHub synchronization, and fetch-one-and-start controls.
- Searchable case queue with amount, reason, status, source, and pipeline state.
- Case header with financial exposure and risk classification.
- Source provenance panel: repository, commit SHA, blob SHA, source path, and artifact count.
- Truth bar stating that filing is simulated, evidence is limited to supplied facts, and explaining model-data status.
- Stage timeline, processing status, evidence inventory, gaps, relevance scores, strategy, model input explanation, agent telemetry, filing record, diagnostics, and outcome controls.
- Human-approval controls and a raw JSON case record disclosure for audit/debugging.

The dashboard polls durable HTTP events every three seconds so it can work across serverless instances. The backend also offers an authenticated WebSocket route with snapshot replay and in-process fan-out for a single backend replica.

## 7. Data source and provenance design

### GitHub manifest import

Production input is designed as a versioned JSON case manifest in a GitHub repository, under `disputes/input/`, with artifacts under `disputes/artifacts/<dispute_id>/`. Each manifest identifies artifacts by repository path and SHA-256. The importer constrains artifact paths to the approved artifact directory, verifies bytes/hashes (including safe LF/CRLF handling), never executes repository code, and records commit/blob provenance.

Sync is idempotent and reports imported, updated, unchanged, and rejected cases. `fetch-one-and-start` selects the next valid unprocessed case, imports only that case and its referenced artifacts, and starts the normal pipeline. Cases already active, awaiting review/outcome, or complete are skipped.

### Webhook ingestion

`POST /webhooks/github` validates GitHub's `X-Hub-Signature-256` HMAC, accepts push events only, ignores unrelated paths, and de-duplicates `X-GitHub-Delivery`. If no webhook secret is configured, it safely skips rather than accepting an unverified request. Manual authenticated sync remains available.

### Current data caveat

The repository contains 20 versioned synthetic demo disputes and JSON artifacts. They are useful for workflow, validation, and UI demonstration—not live card-network or payment-provider records. A separately fetched GitHub reference describes an automation that could collect from Stripe, PostHog, Resend, Gmail, invoices, terms, and pricing, but this project does not run those remote connectors or execute downloaded source code. That separation avoids a supply-chain/remote-code-execution risk and prevents the system from implying it has data it does not have.

## 8. API surface

All routes other than root, liveness/readiness health checks, and the signed GitHub webhook require `X-API-Key` or, when configured, a verified Supabase bearer token.

| Route | Purpose |
|---|---|
| `GET /` | Service information |
| `GET /health/live` | Liveness check |
| `GET /health/ready` | Readiness check, including strategy-model availability |
| `POST /disputes` | Create local/test case; disabled when production source is GitHub |
| `GET /disputes` | List cases |
| `GET /disputes/{session_id}` | Detailed case |
| `POST /disputes/{session_id}/start` | Start workflow |
| `POST /disputes/{session_id}/decide` | Submit human decision and resume as appropriate |
| `POST /disputes/{session_id}/outcome` | Record final observed outcome once |
| `GET /disputes/{session_id}/trace` | Agent trace and audit chain |
| `GET /disputes/{session_id}/events?after=N` | Durable event replay/polling |
| `WS /ws/{session_id}` | Authenticated live event stream with snapshot replay |
| `GET /github/status` | Source configuration and sync information |
| `POST /github/sync` | Idempotent GitHub import/update |
| `POST /github/fetch-one-and-start` | Import and process one eligible case |
| `GET /model/status` | Transparent model/data/metric status |
| `POST /webhooks/github` | Signed push-event ingestion |

## 9. Security, safety, and reliability measures

- Production refuses default/weak API and application secrets; keys are compared in constant time.
- Per-principal in-memory request limiting defaults to 120 requests/minute; request size is bounded.
- Supabase JWT verification is supported alongside API-key authentication.
- The GitHub PAT remains server-side and is never placed in client code, URLs, or logs.
- The production frontend proxy injects the API key server-side for same-origin API/WebSocket use; it is not compiled into browser JavaScript.
- Docker Compose exposes the frontend, while the backend is internal to the Compose network.
- Production requires PostgreSQL and rejects heuristic-model fallback unless explicitly operating in demo mode.
- Evidence rules and response validation prevent unsupported claims from entering a normal filing flow.
- Audit entries use hash chaining and HMAC signing; the test suite checks that tampering is detectable.
- Event persistence allows snapshot replay; an in-process broadcaster is explicitly scoped to one backend replica.
- Downloaded/reference GitHub code is not executed dynamically.

## 10. Deployment and operations

### Local development

The project expects Python 3.11, Node 20+, an LLM provider key for live LLM calls, and SQLite by default. The workflow can be exercised with the demo corpus after generating synthetic training data and retraining the simulator artifact. Tests cover API, model, routing, audit, GitHub source, learning, health, websocket, deployment, outcome collection, and Supabase-auth behaviour.

### Container deployment

Docker Compose starts PostgreSQL 16, the FastAPI backend, and an Nginx-served frontend. The backend image embeds a bootstrap XGBoost artifact. Production configuration expects a non-default API key/secret, PostgreSQL database URL, valid provider credentials, `DISPUTE_SOURCE=github`, and a trained model with heuristic fallback disabled.

### Vercel configuration

The repository also includes a Vercel backend configuration and a frontend API proxy. The frontend checks that API calls return JSON and presents a clear error if a deployment route serves HTML instead. Because serverless environments do not reliably preserve in-memory WebSocket fan-out, the frontend’s durable event polling is the portability mechanism.

## 11. Verification coverage

The repository includes automated tests for:

- Validation, currency/amount rules, and transparent model status.
- Full pipeline progress, low-value/outcome flow, and human-review resume.
- Policy routing that prevents contesting without credible delivery evidence.
- Evidence failures and the absence of default human approval.
- Response/filing routing and explicit demo model gateway behaviour.
- Audit-chain integrity and tamper detection.
- GitHub sync idempotency, changed input updates, missing/bad artifacts, checksum verification, authentication failures, CRLF/LF handling, fetch-one rules, webhook signatures, and duplicate delivery handling.
- Synthetic-metric labelling, typed artifacts, and prohibition on treating an address or label as delivery proof.
- ML feature schema and fallback estimation.
- Recorded-outcome validation, pagination, non-destructive failed collection, duplicate provider IDs, and invalid training data.
- Liveness/readiness, WebSocket unknown sessions, deployment configuration, and Supabase authentication.

## 12. Relevance to Razorpay

### Why the problem is relevant

For a company such as Razorpay, dispute operations span merchants, payment instruments, issuing/acquiring-bank workflows, risk controls, merchant support, and regulatory obligations. A system that makes evidence quality visible, distinguishes facts from inference, prioritises review, and preserves provenance can reduce operational friction and improve consistency across a high-volume dispute queue.

DisputeFlow’s strongest relevance is as a design pattern for a merchant-facing or internal disputes workbench:

- **Faster triage:** evidence-based score and reason-aware gaps can route straightforward cases and surface those that need an analyst.
- **Merchant guidance:** show precisely what is missing—such as reliable delivery confirmation, consent for a subscription, or a refund trail—rather than a generic “insufficient evidence” result.
- **Risk discipline:** never conflate payment-authentication signals, shipping addresses, and proof of fulfilment.
- **Operational governance:** human decisions, source versions, model inputs, and audit trails make interventions reviewable.
- **India-aware breadth:** the domain model already includes cards, UPI, netbanking, wallets, INR, and common payment-dispute categories, although the present rules are still a prototype rather than an official-network rules engine.
- **Learning loop:** observed outcomes can form a governed training corpus for segment-specific prioritisation after sufficient quality-controlled data exists.

### Concrete Razorpay integration target architecture

To turn this prototype into a Razorpay-relevant production capability, replace the GitHub demo manifest with approved internal connector/adaptor services:

```text
Razorpay dispute/payment/settlement data
        + merchant order, invoice, refund, support and fulfilment systems
        ↓
Normalisation + evidence ledger + permissioned document store
        ↓
DisputeFlow policy/workflow service
        ↓
Merchant/operations review console
        ↓
Approved provider/bank/network submission adaptor
        ↓
Outcome ingestion, quality checks, monitoring and governed retraining
```

The adapter layer should map provider-specific fields into the project’s canonical `DisputeCase`, `TransactionData`, and `EvidenceItem` models. It should preserve source IDs, timestamps, original payload hashes, processor reason codes, deadlines, currency, payment rail, and submission/response references. Submission must be an explicit integration with provider-authorised credentials and idempotency/retry controls; it must not reuse the current `DF-SIM` pathway as if it were live.

### What must be added before production use at Razorpay scale

1. **Authoritative data connectors:** secure, least-privilege connections to the relevant Razorpay internal systems and approved external bank/network interfaces; no GitHub manifest as the primary production source.
2. **Rules ownership:** configurable, versioned reason-code and evidence requirements that are approved by operations/legal/network specialists. Rules must account for payment-rail differences and changing scheme/bank requirements.
3. **Evidence acquisition and retention:** document ingestion/OCR where authorised, object storage, retention/deletion policy, legal hold, encryption, malware scanning, and field-level access controls.
4. **Identity, tenancy, and access:** merchant isolation, role-based access control, SSO, approval authority levels, customer-data minimisation, and audit export.
5. **Real filing integration:** controlled submission, acknowledgement reconciliation, status polling/webhooks, deadlines, retries, idempotency, and a clear separation between draft, approved package, submitted state, and processor-confirmed state.
6. **Model governance:** outcomes with reliable labels, bias/segment analysis, calibration monitoring, data drift checks, model versioning, champion/challenger evaluation, explainability, approval policy, and rollback. Synthetic bootstrap metrics must never govern production decisions.
7. **Scale/reliability:** a durable shared event bus, multi-replica-safe workflow checkpointing, background job queue, dead-letter handling, observability, incident procedures, backups, and disaster recovery.
8. **Compliance and privacy review:** data residency, PCI DSS scope assessment, applicable RBI/payment-system obligations, contractual scheme rules, consent/notice obligations, and security review. The exact requirements must be confirmed by Razorpay’s legal, compliance, and security owners; they should not be inferred from this prototype.

### Recommended positioning

The accurate position is: **an evidence-first, human-governed dispute decision-support prototype for evaluating and preparing payment-dispute cases.** It can inform a Razorpay disputes-operations product, but it is not yet a production dispute-filing platform, official card-scheme rules engine, or validated win-rate predictor.

## 13. Known limitations and non-goals

- No live Razorpay, Stripe, Visa, Mastercard, bank, courier, email, CRM, or document-system integration.
- No real submission, acknowledgement, reversal, or settlement reconciliation.
- No OCR, retrieval-augmented document search, or automatic evidence collection.
- No multi-tenant authorisation model beyond API-key/Supabase authentication support.
- No multi-replica WebSocket fan-out; use durable events/polling or a shared pub/sub system at scale.
- No claim that XGBoost scores predict real issuer outcomes until trained, evaluated, monitored, and approved on suitable real data.
- The demo JSON corpus and expected demo outcomes are not production truth and must not be fed into real-outcome training.
- Human approval is central; it is not a bypass to make unsupported evidence claims acceptable.

## 14. Practical next steps

1. Decide whether the near-term goal is a demo, merchant evidence-readiness product, internal operations tool, or live filing system.
2. Define the canonical case schema with Razorpay operations/risk stakeholders and map each upstream system to it.
3. Convert the deterministic evidence rules into owned, versioned policy packs with test fixtures per payment rail and reason code.
4. Build a secure evidence ledger and connector framework before enabling any automatic retrieval.
5. Replace synthetic labels with governed real historical outcomes; establish a holdout and monitoring plan before using scores for prioritisation.
6. Introduce an approved submission adapter only after legal/compliance/security and provider-interface requirements are resolved.
7. Move workflow checkpoints, progress events, rate limits, and notifications to shared production-grade infrastructure before horizontal scaling.

## 15. Key repository locations

| Location | Content |
|---|---|
| `README.md` | Quick start, API overview, source-of-truth and security caveats |
| `DISPUTEFLOW_IMPLEMENTATION_REPORT.md` | Implementation-state report and detailed delivery notes |
| `backend/agents/` | Individual workflow agents and LLM configuration |
| `backend/workflows/graph.py` | State graph and review routing |
| `backend/services/workflow.py` | Durable orchestration/resume/event handling |
| `backend/services/github_source.py` | GitHub intake/sync logic |
| `backend/models/dispute.py` | Canonical domain schema |
| `backend/models/ml_predictor.py` | Feature extraction, prediction and model training |
| `backend/utils/evidence_quality.py` | Deterministic evidence-quality rules |
| `backend/utils/audit.py` | Audit-chain implementation |
| `frontend/src/App.tsx` | Operations console UI |
| `backend/tests/` | Automated behavioural and safety coverage |
| `disputes/input/` and `disputes/artifacts/` | Versioned synthetic demo cases and supplied evidence |
| `docs/REAL_OUTCOME_DATA_SOURCES.md` | Guidance for obtaining/handling future real outcome data |
| `docs/VERCEL_PRODUCTION.md` | Vercel production deployment notes |

---

This document describes the repository as implemented, including its operational boundaries. Any future external payment integration, compliance claim, network-rule mapping, or production accuracy claim should be separately designed, reviewed, tested, and approved.
