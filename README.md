# ResumeVerify AI

Evidence-aware technical resume analysis using retrieval, tool-using agents, and structured report generation.

ResumeVerify AI accepts a PDF resume and optional public developer profiles, extracts technical claims, collects available supporting evidence, and produces a report that distinguishes observed signals from missing or uncertain evidence.

> **Project status: In active development**

## Product scope

The system is designed for two workflows:

- **Recruiter review:** create a structured technical brief from a candidate’s resume and public engineering profiles.
- **Self-audit:** identify evidence gaps, weakly supported claims, and practical profile improvements.

The current application can:

- Extract text and common sections from PDF resumes using PyMuPDF.
- Extract technical claims and a claimed skill tree with a Groq-hosted language model.
- Build a session-scoped FAISS index over extracted resume text.
- Route work through a conditional LangGraph state graph.
- Inspect public GitHub repositories, file trees, source files, repository structure, and contribution activity.
- Apply Python AST and heuristic checks for complexity, patterns, error handling, and tutorial-like fingerprints.
- Inspect optional LeetCode profile statistics through the public GraphQL API.
- Run asynchronous analysis in the background and stream agent lifecycle events over SSE.
- Cache resume text, reports, and retrieval indexes using disk-backed storage.
- Render recruiter and student-oriented reports with share links, JSON export, and browser print support.

The output is an evidence review, not proof of authorship, identity, employment history, or engineering ability. Public evidence that cannot be found is treated as an evidence gap rather than definitive proof that a claim is false.

## System architecture

```text
Resume PDF + optional public profile handles
                    |
             FastAPI upload API
                    |
       Resume parsing and evidence indexing
                    |
          Conditional agent orchestration
       ┌────────────┼────────────┐
       |            |            |
   GitHub code  GitHub activity  LeetCode
       └────────────┼────────────┘
                    |
        Adversarial review and critic pass
                    |
       Structured report synthesis and validation
                    |
          Cache + SSE + React report UI
```

The backend uses a shared `AgentState` contract. Resume, code, behavior, and problem-solving agents contribute independent findings; LangGraph reducers merge parallel updates; the report agent synthesizes the final result; Pydantic models validate the API response before it is cached and returned.

## Technology stack

| Area | Technologies |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS, TanStack Query, Zustand, Recharts, Framer Motion |
| API | FastAPI, Pydantic, SlowAPI, Server-Sent Events |
| Orchestration | LangGraph-style conditional state graph, asynchronous tool-using agents |
| LLM provider | Groq API; model configuration is defined in `backend/app/agents/base.py` |
| Retrieval | Sentence Transformers `all-MiniLM-L6-v2`, FAISS CPU |
| Evidence adapters | PyMuPDF, GitHub REST API, LeetCode GraphQL API |
| Code analysis | Python `ast` module and repository heuristics |
| Persistence | Diskcache and filesystem-backed per-session indexes |
| Operations | Docker Compose, GitHub Actions, pytest, Ruff, Oxlint |

## Current development status

### Working today

- PDF upload and text extraction.
- Resume-only analysis path.
- Optional GitHub and LeetCode branches.
- Background pipeline execution.
- SSE progress stream for the web client.
- Cached report retrieval and seven-day share tokens.
- React report experience with recruiter and technical views.
- Backend unit tests and frontend production build checks.

### Still under development

- Deeper evidence-to-claim grounding and citation display.
- More reliable structured-output recovery when an LLM response is malformed or incomplete.
- Broader automated test coverage for agent nodes and external-service adapters.
- Production-grade persistence and job execution.
- Authentication, authorization, and tenant isolation for deployed environments.

## Roadmap

The following work is planned in priority order.

### 1. Evidence quality and evaluation

- Attach source URLs, repository paths, commit references, and resume chunk IDs to every material finding.
- Add a claim-level evidence viewer instead of relying primarily on generated explanations.
- Create a versioned evaluation set containing representative resumes, public repositories, and expected evidence labels.
- Track extraction accuracy, evidence retrieval quality, report consistency, and unsupported-claim rates.
- Add regression tests for malformed, contradictory, and low-information resumes.

### 2. Model and agent reliability

- Replace format-sensitive text parsing with provider-supported structured outputs where available.
- Add schema-aware repair and retry strategies for incomplete agent responses.
- Introduce explicit confidence calibration and abstention rules.
- Record model, prompt, tool, and pipeline versions with each report.
- Add trace correlation across agent calls, tool calls, retries, and failures.

### 3. Production architecture

- Move long-running work from FastAPI background tasks to a durable queue and worker service.
- Replace process-local SSE coordination with a shared event bus or durable event store.
- Move cache and session state to managed shared storage for multi-instance deployments.
- Add cancellation, retry, timeout, and idempotency controls for pipeline sessions.
- Add health checks for model provider, GitHub, LeetCode, cache, and embedding services.

### 4. Security and privacy

- Complete Supabase authentication and per-user session authorization.
- Add tenant isolation and access checks for reports, share tokens, cached resume text, and indexes.
- Encrypt sensitive data at rest and define explicit retention/deletion workflows.
- Add request size, content, URL, and profile-handle validation at the API boundary.
- Redact secrets and personal information from logs and streamed events.
- Review the system against prompt injection, malicious repository content, SSRF, and untrusted tool output.

### 5. Product experience

- Add a claim-by-claim evidence timeline and repository path viewer.
- Add report versioning and comparison between analysis runs.
- Add configurable review policies for recruiter and self-audit use cases.
- Add accessible report export formats, including a server-generated PDF when the report schema is stable.
- Improve progress recovery when the browser is refreshed or the SSE connection drops.

## Known limitations

These are current engineering limitations, not product guarantees.

### Evidence limitations

- Results depend on the completeness and visibility of public profiles.
- GitHub and LeetCode APIs can be rate-limited, unavailable, or inconsistent.
- A missing repository, commit, or profile signal does not prove that the claimed work did not happen.
- The current retrieval layer indexes extracted resume text; it is not a persistent candidate knowledge graph.
- Python AST heuristics cover only selected patterns and do not replace code review, testing, security analysis, or provenance investigation.

### Model limitations

- LLM extraction and synthesis can omit details, misinterpret context, or produce unsupported conclusions.
- Confidence values are bounded by the API schema but are not yet statistically calibrated.
- The current ReAct parser depends on text markers such as `Call:` and `Conclusion:`.
- Reports are validated structurally, but semantic correctness still requires evaluation and human review.

### Operational limitations

- The default cache and FAISS indexes are local to the running environment.
- FastAPI background tasks are not durable across process restarts.
- SSE events are best-effort and are not currently persisted for replay.
- Compose enables `MOCK_AUTH=true` for local development and must not be used as a production security configuration.
- The full pipeline requires external model access; health and upload routes can run without a Groq key, but a meaningful analysis cannot.

## Run with Docker Compose

Create a root `.env` file. It is ignored by Git:

```env
GROQ_API_KEY=gsk_...
GITHUB_TOKEN=ghp_...              # optional; improves GitHub API limits
```

Start the application:

```bash
docker compose up --build
```

Open:

- Web application: <http://localhost:5173>
- API documentation: <http://localhost:8000/docs>
- Health endpoint: <http://localhost:8000/api/health>

The Compose configuration sets `MOCK_AUTH=true` for local development. For a deployed environment, set `MOCK_AUTH=false` and configure a valid Supabase JWT secret.

## Run locally without Docker

### Backend

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend defaults to `http://localhost:8000`. Set `VITE_API_URL` in `frontend/.env` to use a different backend URL.

## Configuration

The backend reads environment variables from the project `.env` during local development. Common settings include:

```env
GROQ_API_KEY=gsk_...
GITHUB_TOKEN=ghp_...
MOCK_AUTH=false
SUPABASE_JWT_SECRET=...
CACHE_DIR=./data/cache
FAISS_INDEX_DIR=./data/indices
MAX_REQUESTS_PER_HOUR=100
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Never commit model keys, GitHub tokens, Supabase secrets, uploaded resumes, generated indexes, or cache files.

## API flow

1. `POST /api/upload/resume` validates a PDF, extracts text, and returns a short-lived `resume_id`.
2. `POST /api/verify/start` starts a background session and returns a `session_id`.
3. `GET /api/verify/stream/{session_id}` streams agent lifecycle and tool events.
4. `GET /api/verify/report/{session_id}` returns `202` while processing and the validated report when complete.
5. `GET /api/verify/share/{session_id}` creates a seven-day read-only share token.

GitHub and LeetCode are optional. Only the branches associated with supplied handles are activated, so a resume-only run is supported but has a smaller evidence surface.

## Testing and checks

Run backend tests from the repository root:

```bash
python -m pytest -q
```

Run the frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

Run Python compilation checks:

```bash
python -m compileall -q backend core features
```

`backend/run_e2e_test.py` is a manual smoke test for a running local API. It requires external service configuration and is intentionally not collected as a normal pytest test.

## Repository structure

```text
backend/app/
  api/verify.py          Upload, start, stream, report, and share endpoints
  agents/                Agent wrapper, state graph, and pipeline nodes
  services/              PDF, retrieval, GitHub, LeetCode, and AST services
  models.py              API/report contracts and bounded score schemas
frontend/src/
  pages/                 Upload, live analysis, and report experiences
  store/                 Client-side pipeline state
  utils/api.js           Axios client and normalized API errors
core/ and features/      Earlier Streamlit-oriented analysis modules
app_streamlit.py         Legacy standalone Streamlit surface
```

The supported default product surface is the FastAPI backend with the React frontend. The Streamlit modules remain available for experimentation with the earlier single-process workflow and are not part of the Docker Compose startup path.
