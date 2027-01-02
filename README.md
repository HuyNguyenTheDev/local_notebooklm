<div align="center">

<img src="frontend/public/citemate.png" alt="CiteMate logo" width="110">

# CiteMate

**English** · [Tiếng Việt](README.vi.md)

**Chat with your own documents, and see where every answer comes from.**

A self-hosted document Q&A app inspired by NotebookLM. Upload PDF, TXT or Markdown files, ask questions in your own language,<br>and check each statement against the passage it was taken from.

[![CI](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-3.0.0-007ec6)](#project-status)
[![GitHub stars](https://img.shields.io/github/stars/HuyNguyenTheDev/local_notebooklm?style=social)](https://github.com/HuyNguyenTheDev/local_notebooklm/stargazers)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-DC244C?logo=qdrant&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

[Features](#features) · [Quick start](#quick-start) · [Architecture](#architecture) · [Configuration](#configuration) · [API](#api) · [Development](#development) · [Troubleshooting](#troubleshooting)

</div>

![An answer with its steps, and the passage behind one of its sources](docs/images/features/11-answer-with-sources.png)

<p align="center"><sub>The steps of the AI, an answer with numbered sources, and the passage behind number 2. Sample documents.</sub></p>

## Features

<table>
<tr>
<td width="50%" valign="top">

### Answers you can check

Statements from your documents end with a small number. Point at it to read the passage, with its file name and page.

</td>
<td width="50%" valign="top">

### An agent, not a fixed pipeline

The AI decides whether to answer at once, search for a detail, or read a whole document. You can follow each step while it works.

</td>
</tr>
<tr>
<td valign="top">

### Follow-up questions

The assistant remembers the passages it found last, even after a restart, so a follow-up needs no new search.

</td>
<td valign="top">

### Search with a measured quality

Qdrant searches by meaning and by exact words at once. Its first five results contain [98% of the right pages](docs/phases/phase-3-qdrant-search.md#kết-quả-đo) for 65 test questions.

</td>
</tr>
<tr>
<td valign="top">

### Uploads that do not get lost

Files go straight from the browser to Cloudflare R2. A separate worker processes them, continues after a restart and retries temporary errors.

</td>
<td valign="top">

### Costs under control

See the tokens and the real cost of every run, set a spending limit per user, and trace each step in [Langfuse](https://langfuse.com).

</td>
</tr>
</table>

<details>
<summary><b>All features</b></summary>

**Documents**

- `.pdf`, `.txt` and `.md`, several at a time, up to 50 MB and 1,000 PDF pages per file. Use **Add Source**, or drop the files on the Knowledge Base panel.
- View the content, view the chunks with their headings and PDF page numbers, rename, delete, and retry failed files.
- Files that cannot be read show the reason, such as a password or no text.

**Chat**

- Chat sessions are saved per workspace, with the steps and the sources of each answer.
- Choose which documents a question is about, or search all of them. With none selected, the AI answers from general knowledge.
- A new chat starts with questions to choose from, and every answer suggests up to three more.
- Ask for a detail, or for a summary of a whole document. Very long documents are read in part, and the answer says how far.
- Turn off Hybrid to search only by meaning, without exact words.
- Turn all documents of a workspace, or only the ones you choose, into a mind map in the Study tab, in English or Vietnamese. Open its branches, click an idea to read its sources or ask the AI about it, and save the map as a PNG image.
- Create a multiple-choice quiz in the same tab: 5, 10 or 20 questions, easy, medium or hard. Each answer is checked at once, with an explanation and the original passage. At the end, repeat only the questions you got wrong. Your answers are saved, so you can go on later.
- Or ask for a mind map or a quiz in the chat. A card below the answer shows the progress and opens the result.

**Accounts and costs**

- Each user sees only their own workspaces.
- Usage page: tokens, real cost, speed and success rate per task and model, with CSV export.
- Optional spending limit per user for any 24 hours (`DAILY_BUDGET_USD`).
- Optional traces in Langfuse: every step of an answer with its time, tokens and cost.

**Interface**

- English and Vietnamese, light and dark.

</details>

<details>
<summary><b>More screenshots</b></summary>

<br>

| Usage and cost (sample data) | Workspaces |
| --- | --- |
| ![Usage page](docs/images/features/12-usage.png) | ![Home page](docs/images/features/01-home-workspace.png) |
| **Create a workspace** | **Workspace created** |
| ![Before creating a workspace](docs/images/features/02-before-create-workspace.png) | ![After creating a workspace](docs/images/features/03-after-create-workspace.png) |
| **Add sources** | **Sources** |
| ![Add a source](docs/images/features/05-add-new-source.png) | ![List of sources](docs/images/features/06-view-new-source.png) |
| **Parsed text** | **Chunks** |
| ![Parsed text of a document](docs/images/features/07-view-content-source.png) | ![Chunks of a document](docs/images/features/08-view-chunks-source.png) |

</details>

## Quick start

You need [Docker](https://docs.docker.com/get-started/get-docker/), an [OpenRouter](https://openrouter.ai/settings/keys) API key and a private [Cloudflare R2](https://developers.cloudflare.com/r2/) bucket.

**1. Get the code**

```bash
git clone https://github.com/HuyNguyenTheDev/local_notebooklm.git
cd local_notebooklm
cp .env.example .env
```

**2. Fill in `.env`:** `OPENROUTER_API_KEY` and the `R2_` values. Then [allow uploads to the bucket](#cloudflare-r2).

**3. Start everything**

```bash
docker compose up --build
```

**4. Open <http://localhost:3000>**, create an account and a workspace, and click **Add Source**. When a file shows `Indexed`, ask a question about it.

> [!IMPORTANT]
> Use `localhost`, not `127.0.0.1`. Browsers treat them as different sites, so the login cookies would not be sent.

The API describes itself at <http://localhost:8000/docs>.

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>Next.js"] -- "questions" --> A["FastAPI"]
    B -- "uploads files" --> R2[("Cloudflare R2<br/>original files")]
    A --> G["Chat agent<br/>LangGraph"]
    G -- "searches" --> Q[("Qdrant<br/>search index")]
    G -- "reads and remembers" --> P[("PostgreSQL<br/>all other data")]
    G --> O["OpenRouter<br/>AI models"]
    G -. "optional traces" .-> L["Langfuse"]
    A -- "adds jobs" --> RD[("Redis")]
    RD --> W["Worker"]
    W -- "downloads" --> R2
    W --> P
    W --> Q
    W -- "embeddings" --> O
```

How the agent answers a question:

```mermaid
flowchart LR
    S([question]) --> R["recall<br/>passages found before"]
    R --> M["call the model"]
    M -- "needs documents" --> T["search, list or read"]
    T -- "passages" --> M
    M -- "done" --> E([answer with sources])
```

<details>
<summary><b>How an uploaded file is processed</b></summary>

1. The browser asks the API for permission to upload, and gets a link that is valid for 5 minutes.
2. The browser sends the file to R2 with that link, then reports that the upload is complete.
3. The API adds a job to Redis.
4. The worker downloads the file, extracts the text, splits it and creates embeddings. It saves the text in PostgreSQL and the vectors in Qdrant.

PostgreSQL records the state of every document; Redis only tells the worker that there is something to do. If a job or the worker is lost, a clean-up job that runs every minute finds the document and adds it to the queue again.

</details>

<details>
<summary><b>Tech stack</b></summary>

| Layer | Libraries and tools |
| --- | --- |
| Frontend | Next.js `15.5.31`, React `19.1.10`, TypeScript `5.8.2`, Tailwind CSS `3.4.17` |
| Backend API | FastAPI `0.116.1`, Uvicorn `0.35.0`, Pydantic `2.11.7` |
| Database | PostgreSQL 17, SQLAlchemy (async), `asyncpg`, Alembic |
| Login | Argon2id password hashes (`pwdlib`), JWT access tokens (`PyJWT`), rotating refresh tokens in HttpOnly cookies |
| File storage | Cloudflare R2, through `boto3` |
| Background jobs | Redis, `taskiq` (worker and scheduler) |
| Document parsing | `pypdf`, TXT/Markdown parser, optional external PDF parser API |
| Chunking | Own code that follows the sections of a document |
| Chat agent | LangGraph, with its Postgres checkpointer as memory |
| Search | Qdrant: vector search, BM25, and both merged with reciprocal rank fusion |
| AI models | [OpenRouter](https://openrouter.ai) for chat and embeddings |
| Tracing | [Langfuse](https://langfuse.com), optional |

</details>

<details>
<summary><b>Repository structure</b></summary>

```txt
local_notebooklm/
├── backend/
│   ├── main.py                  # FastAPI entry point
│   ├── core/                    # Settings, database connection, password and token helpers
│   ├── modules/                 # One folder per feature: router, schemas, models, queries
│   │   ├── auth/                # Accounts and login
│   │   ├── workspaces/          # Also the permission check for everything inside
│   │   ├── documents/           # Upload, and the jobs that process the files
│   │   ├── chat/
│   │   ├── study/               # Mind maps and quizzes: the job that creates them, and their endpoints
│   │   └── usage/               # Tokens and cost of every AI run, and the spending limit
│   ├── ai/
│   │   ├── agents/              # Chat agent: decides when to search the documents
│   │   ├── workflows/           # Fixed steps that turn documents into a mind map or a quiz
│   │   ├── prompts/             # Instructions for the models
│   │   └── rag/                 # Parsing, chunking, retrieval, citations
│   ├── infra/                   # OpenRouter, Qdrant, agent memory, traces, file storage, job queue
│   ├── migrations/              # Alembic database migrations
│   ├── models.py                # Imports every table, for the worker and the migrations
│   ├── worker.py                # Worker and scheduler entry point
│   ├── cli.py                   # Maintenance commands
│   └── Dockerfile
├── frontend/
│   ├── app/                     # Next.js App Router pages
│   ├── components/              # UI components
│   ├── lib/                     # API client and UI helpers
│   ├── public/                  # Images that the frontend serves
│   ├── Dockerfile
│   └── package.json
├── tests/                       # Backend tests (pytest)
├── evals/                       # Quality checks that call the real AI models
├── docs/
│   ├── IMPROVEMENT_GUIDE.md     # Roadmap (Vietnamese)
│   ├── phases/                  # How each finished phase works (Vietnamese)
│   └── images/features/         # README screenshots
├── README.vi.md                 # This document in Vietnamese
├── CLAUDE.md                    # Rules for keeping the documents up to date
├── compose.yaml                 # Containers for the whole stack
├── compose.override.yaml        # Live reload for local development
├── pyproject.toml, uv.lock      # Python dependencies and tool settings
└── .env.example                 # Template for .env
```

</details>

## Configuration

All settings are in the root `.env`, and [.env.example](.env.example) explains each one. Run `docker compose up -d` after a change.

| Variable | Needed for |
| --- | --- |
| `POSTGRES_PASSWORD`, `JWT_SECRET` | Starting the API. The values in `.env.example` are for local development only |
| `OPENROUTER_API_KEY` | Processing files and chat |
| `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | Uploading files |
| `CHAT_MODEL`, `EMBED_MODEL` | Choosing other models |
| `DAILY_BUDGET_USD` | Limiting what each user may spend on AI in any 24 hours. Without it there is no limit |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Sending a trace of every question, mind map and quiz to Langfuse: names of steps, numbers and IDs, but no texts |
| `LANGFUSE_SEND_CONTENT` | Adding questions, answers and passages to the traces |

> [!WARNING]
> With `LANGFUSE_SEND_CONTENT=true`, texts stay in Langfuse even after you delete them here. Tell the users of your app before you turn it on.

Never commit `.env`, `.env.local`, API keys, database passwords, or `JWT_SECRET`.

### Cloudflare R2

Create an API token with "Object Read & Write" permission for this one bucket. The browser uploads directly to the bucket, so add this CORS policy in the bucket settings:

```json
[
  {
    "AllowedOrigins": ["http://localhost:3000"],
    "AllowedMethods": ["PUT"],
    "AllowedHeaders": ["Content-Type"]
  }
]
```

### Data

Docker Compose starts PostgreSQL and Qdrant, applies the migrations and creates the search index before the API starts, so there is nothing to set up by hand. Data is kept in the `pg_data` and `qdrant_data` volumes; `docker compose down -v` deletes them.

Qdrant holds only the search index, which can be rebuilt from PostgreSQL at any time. Do this after changing `EMBED_MODEL`; searches keep working meanwhile:

```bash
docker compose exec worker python -m backend.cli reindex
```

## API

Every endpoint except the health check, register, login, refresh and logout requires a login. A workspace that belongs to another user returns 404.

<details>
<summary><b>All endpoints</b></summary>

<br>

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Health check |
| `/auth/register` | POST | Create an account and log in |
| `/auth/login` | POST | Log in |
| `/auth/refresh` | POST | Renew an expired login |
| `/auth/logout` | POST | Log out |
| `/auth/me` | GET | Current user |
| `/usage?days=30` | GET | Tokens and cost of the current user: totals, per day, per model |
| `/usage/runs?days=30&limit=10` | GET | The latest AI runs |
| `/workspaces?q=...` | GET | List or search my workspaces |
| `/workspaces` | POST | Create workspace |
| `/workspaces/{workspace_id}` | GET, PATCH, DELETE | Read, rename or delete workspace |

These paths start with `/workspaces/{workspace_id}`:

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/documents` | GET | List documents |
| `/documents` | POST | Register a file and get a link to upload it |
| `/documents/{document_id}/complete` | POST | Report that the upload is complete, which starts processing |
| `/documents/{document_id}` | GET, PATCH, DELETE | Read parsed text, rename, delete |
| `/documents/{document_id}/chunks` | GET | List generated chunks |
| `/documents/{document_id}/retry` | POST | Process a failed file again |
| `/chat` | POST | Ask a question; the answer is streamed as server-sent events. HTTP 429 if the spending limit is reached |
| `/chat/sessions` | GET | List chat sessions |
| `/chat/sessions/{session_id}` | PATCH, DELETE | Rename or delete chat session |
| `/chat/sessions/{session_id}/messages` | GET | Read chat messages, with the steps and the sources of each answer |
| `/artifacts` | POST | Create a mind map or a quiz in the background: `{"kind": "mindmap", "input": {"language": "en"}}`. It uses all documents, unless `input` has a list of `document_ids`. For a `quiz`, `input` can also have `question_count` (5, 10 or 20) and `difficulty` (`easy`, `medium` or `hard`). HTTP 429 if the spending limit is reached |
| `/artifacts` | GET | List mind maps and quizzes with their status and progress |
| `/artifacts/{artifact_id}` | GET, DELETE | Read a mind map with its sources or a quiz without its answers, or delete it |
| `/artifacts/{artifact_id}/retry` | POST | Try a failed one again |
| `/artifacts/{artifact_id}/attempts` | POST | Begin a quiz: `{"questions": null}` for all questions, or a list of their numbers, starting at 0 |
| `/artifacts/{artifact_id}/attempts/latest` | GET | Get the last attempt, to go on with it |
| `/artifacts/{artifact_id}/attempts/{attempt_id}/answers` | POST | Answer one question: `{"question": 0, "choice": 2}`. Returns the right answer, the explanation and the source. The first choice counts |

</details>

## Development

With `docker compose up`, saved changes in `backend/` and `frontend/` apply automatically. Run `docker compose up -d` after adding a migration, and add `--build` after changing dependencies or frontend config files. To run the production build instead, use `docker compose -f compose.yaml up --build`.

<details>
<summary><b>Run the code outside Docker</b></summary>

<br>

This needs Node.js 20 LTS or newer, npm, and [uv](https://docs.astral.sh/uv/), which installs Python 3.12 if needed. PostgreSQL, Qdrant, Redis, the worker and the scheduler still run in Docker.

Start the backend from the repository root:

```bash
docker compose up -d --build worker scheduler   # also starts the databases and prepares them
uv sync
uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Create `frontend/.env.local`:

```env
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

For a production build of the frontend, run `npm run build`, then `npm start`.

</details>

<details>
<summary><b>Change the database</b></summary>

<br>

After changing a model in `backend/modules/*/models.py`, create a migration, read the generated file, then apply it:

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

</details>

### Tests

```bash
uv run ruff check backend tests evals
uv run pytest              # needs Docker: integration tests start their own PostgreSQL and Qdrant
uv run pytest tests/unit   # no Docker needed
```

### Quality checks

These call the real AI models, so they cost money. All of them except `routing` and `injection` need Docker.

| Command | Measures | Cost |
| --- | --- | --- |
| `uv run python -m evals.routing` | Whether the model searches, reads a whole document or answers at once when it should | A little |
| `uv run python -m evals.retrieval` | How often the search finds the right pages | Far less than a cent |
| `uv run python -m evals.citations` | Whether the answers cite the right pages | A few cents |
| `uv run python -m evals.injection` | Whether the model obeys commands hidden in a document. Read the answers it prints: reporting such a command is fine, following it is not | About a cent |
| `uv run python -m evals.memory` | Whether the assistant uses what it remembers, and searches for what it does not | About six cents |

## Troubleshooting

| Problem | What to do |
| --- | --- |
| The API does not start | Run `docker compose logs migrate postgres qdrant`. "password authentication failed" means that `POSTGRES_PASSWORD` changed after the database volume was created |
| Back at the login page after logging in | Open `http://localhost:3000`, not `127.0.0.1`. Over plain HTTP, `COOKIE_SECURE` must be `false` |
| A port is already in use | Change `API_PORT`, `POSTGRES_PORT`, `REDIS_PORT` or `QDRANT_PORT` in `.env`. After changing `API_PORT`, run `docker compose up --build` |
| Chat fails | Run `docker compose logs api`. HTTP 401: the OpenRouter key is wrong or deleted. 402: the account needs credits. 404: `CHAT_MODEL` does not exist |
| The browser cannot upload a file | Check the [CORS policy](#cloudflare-r2) of the bucket. If file storage is not available, check the `R2_` values and run `docker compose logs api` |
| A file stays on `pending` | Check that the worker runs with `docker compose ps`, then run `docker compose logs worker` |
| Files end as `failed`, or document search is not working | Check the logs of `worker` and `api`, and `EMBED_MODEL`. The model must return 1024-dimensional vectors, the size of the search index |
| A PDF has no text | Use a PDF with a text layer, or set `PDF_PARSE_API_URL` to a parser with OCR |

## Project status

Version `3.0.0`. The project is developed in phases, while learning. The [roadmap](docs/IMPROVEMENT_GUIDE.md) and a [description of each finished phase](docs/phases/) are in Vietnamese. Next, the quality of the mind maps and quizzes will be measured.

> [!CAUTION]
> The app is made for local development and learning. Before production, generate a `JWT_SECRET`, serve over HTTPS with `COOKIE_SECURE=true`, and add request rate limits (especially on login), email verification, password reset, monitoring, backup jobs and secret rotation.
