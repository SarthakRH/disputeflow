# DisputeFlow

**An operations console for reviewing payment disputes, tracing evidence, and deciding when a case needs a human.**

DisputeFlow imports versioned case files, checks the evidence supplied with each case, recommends a next action, and drafts a rebuttal. Reviewers can inspect the source and decision record, approve or reject a case, and record an outcome. Filing is an internal simulation.

[Quick start](#quick-start) · [Screen gallery](#screen-gallery) · [Workflow](#workflow) · [API](#api) · [Development](#development)

![Animated walkthrough showing a synthetic dispute moving through analysis, human approval, and simulated filing](docs/media/dispute-walkthrough.gif)

The walkthrough uses the included synthetic cases, a local fixture-backed GitHub client, and scripted model responses. The dashboard, API, workflow events, and review actions are live in the local preview.

## Screen gallery

| Operations dashboard | Human review | Evidence and strategy |
| --- | --- | --- |
| [![Dashboard with the repository source and case counts](docs/media/dashboard.png)](docs/media/dashboard.png) | [![Decision checkpoint with the timeline and approval controls](docs/media/human-review.png)](docs/media/human-review.png) | [![Supplied evidence and strategy decision support](docs/media/evidence.png)](docs/media/evidence.png) |
| See import activity and navigate the case queue. | Inspect the case and choose approve, re-analyze, or reject. | Check source records, evidence gaps, and model inputs. |

## Workflow

```mermaid
flowchart LR
    A["GitHub case + hashed artifacts"] --> B["Intake"]
    B --> C["Evidence assembly"]
    C --> D["Strategy"]
    D -->|Review required| E{"Human decision"}
    D -->|Continue| F["Response draft"]
    E -->|Approve| F
    E -->|Re-analyze| C
    E -->|Reject| R["Accept case"]
    F --> G["Filing validation"]
    G -->|Package approved| H["Simulated filing"]
    G -->|Needs review| K{"Filing review"}
    K -->|Approve override| H
    K -->|Reject| R
    H --> I["Record outcome"]
    I --> J["Feedback"]
```

1. **Import** a batch or fetch one unprocessed case. The importer checks artifact paths and SHA-256 hashes, then records the repository path, commit SHA, and blob SHA with the snapshot.
2. **Analyze** the supplied record. Intake classifies the dispute, evidence assembly scores artifacts and identifies gaps, and strategy suggests contesting, accepting, or escalating.
3. **Review** cases that meet the policy for approval, such as high-risk or incomplete records. LangGraph checkpoints allow the workflow to pause and resume after the operator acts. Filing validation can also return a case for review.
4. **Draft and validate** an evidence-based response. A successful filing simulation creates a `DF-SIM-…` reference and puts the case in the awaiting-outcome queue.
5. **Record** won, lost, or withdrawn and generate case-level feedback. Real outcomes can be evaluated for a later model retrain.

The dashboard polls stored workflow events, and the backend also exposes a WebSocket stream. The trace endpoint exposes an audit chain and source provenance. The bootstrap XGBoost model uses 2,000 heuristic-labeled synthetic examples. Its holdout metrics describe performance on those labels and should be interpreted as simulator metrics.

## Quick start

Use Python 3.11 and Node.js 20 or newer. These commands use PowerShell and assume a fresh checkout.

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

In `.env`, set these values for local case creation and manual review. Keep the local SQLite URL from the template.

```dotenv
APP_ENV=development
DISPUTE_SOURCE=local
ALLOW_HEURISTIC_MODEL=true
AUTO_APPROVE_HUMAN_REVIEW=false
```

For the full analysis and filing workflow, choose `LLM_PROVIDER=openrouter`, `openai`, or `groq` and supply the matching server-side key. Credential-free development supports opening the dashboard and creating local cases.

Start the backend from the repository root.

```powershell
.\.venv\Scripts\python.exe -m backend.main
```

Start the frontend in a second terminal.

```powershell
Set-Location frontend
npm install
npm start
```

Open [the dashboard](http://localhost:3000), choose **New case**, enter synthetic transaction details, and select **Create & Start Pipeline**. The local Vite proxy adds the API key from `.env` to requests forwarded to port 8000.

### Import the included corpus from GitHub

The 20 demo JSON inputs in `disputes/input/` reference versioned files in `disputes/artifacts/`. To use the import controls, set these values in `.env` and restart the API.

```dotenv
DISPUTE_SOURCE=github
GITHUB_OWNER=SarthakRH
GITHUB_REPO=disputeflow
GITHUB_REF=main
GITHUB_INPUT_PATH=disputes/input
GITHUB_REPO_URL=https://github.com/SarthakRH/disputeflow
GITHUB_TOKEN=
```

For this private repository, set `GITHUB_TOKEN` to a token with **Contents: Read** on the repository. Use **Sync GitHub cases** to populate the queue or **Fetch & analyze one** to import and start the next eligible case.

For push-driven ingestion, configure a GitHub webhook for `POST /webhooks/github` with content type `application/json`, push events, and the same secret as `GITHUB_WEBHOOK_SECRET`. The handler validates `X-Hub-Signature-256`, filters for relevant case and artifact paths, and deduplicates deliveries.

## API

Authenticated HTTP endpoints accept `X-API-Key`, or configured Supabase bearer authentication. Use the same-origin proxy when operating through the dashboard. The webhook uses its own signature check.

| Endpoint | Purpose |
| --- | --- |
| `GET /health/live`, `GET /health/ready` | Liveness and readiness |
| `GET /github/status`, `GET /model/status` | Source configuration, sync status, and model provenance |
| `POST /github/sync`, `POST /github/fetch-one-and-start` | Import many cases or import and start one |
| `GET /disputes`, `GET /disputes/{id}` | List cases or load a case and its source |
| `POST /disputes`, `POST /disputes/{id}/start` | Create a case in local mode or start a pipeline |
| `POST /disputes/{id}/decide`, `POST /disputes/{id}/outcome` | Resolve a review gate or record a case outcome |
| `GET /disputes/{id}/trace`, `GET /disputes/{id}/events` | Read agent traces, audit history, and persisted progress |
| `WS /ws/{id}` | Stream authenticated progress with replay |
| `POST /webhooks/github` | Handle signed GitHub push deliveries |

## Development

| Area | Stack and entry points |
| --- | --- |
| Dashboard | React, TypeScript, Vite · `frontend/src/` |
| API | FastAPI, Pydantic, SQLAlchemy · `backend/api/` |
| Workflow | LangGraph routing, checkpoints, and agent stages · `backend/workflows/`, `backend/agents/` |
| Storage | SQLite for local use, PostgreSQL for deployment · `backend/db/`, `alembic/` |
| Integrations | GitHub Contents API, optional Supabase authentication and LLM provider · `backend/services/` |
| Modeling | XGBoost, synthetic data and evaluation scripts · `backend/models/`, `scripts/` |

From the repository root, validate the included corpus and run backend tests.

```powershell
.\.venv\Scripts\python.exe scripts/validate_github_cases.py
.\.venv\Scripts\python.exe -m pytest -q
```

Build and test the frontend after installing its dependencies.

```powershell
Set-Location frontend
npm test
npm run build
```

To train the synthetic bootstrap model and evaluate it against the simulator labels, run the following from the repository root.

```powershell
.\.venv\Scripts\python.exe scripts/generate_training_data.py
.\.venv\Scripts\python.exe scripts/retrain_model.py
.\.venv\Scripts\python.exe scripts/evaluate_model.py
```

For deployment configuration and outcome provenance, see the [Vercel deployment guide](docs/VERCEL_PRODUCTION.md), [real outcome data guide](docs/REAL_OUTCOME_DATA_SOURCES.md), and [project reference](DISPUTEFLOW_PROJECT_REFERENCE.md). The repository also includes a Docker Compose setup for the frontend, API, and PostgreSQL.

## Attribution

Original DisputeFlow project by Sneha Gawali. The commit history in this copy preserves the original release attribution. [Upstream project](https://github.com/snehagawali19/disputeflow-platform)
