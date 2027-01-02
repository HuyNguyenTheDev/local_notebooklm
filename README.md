<div align="center">

<img src="frontend/public/citemate.png" alt="CiteMate logo" width="120">

# CiteMate

**Ask to understand. Understand to remember.**

A study companion for your own documents, inspired by NotebookLM.<br>Ask questions, check every answer at its source, then review with mind maps and quizzes.

[![CI](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-3.0.0-4a3fc7)](#project-status)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

[Features](#features) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Configuration](#configuration) · [Development](#development) · [Troubleshooting](#troubleshooting)

**English** · [Tiếng Việt](README.vi.md)

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-en-dark.webp">
  <img src="docs/images/chat-en.webp" alt="An answer with numbered sources, and the passage behind one of them">
</picture>

## Features

- **Answers you can check.** Statements from your documents end with a small number. Point at it to read the passage, with its file name and page.
- **Mind maps.** Turn your documents into a tree of ideas. Each idea opens its sources.
- **Quizzes.** 5, 10 or 20 questions, easy to hard, checked at once with an explanation and the original passage.
- **Tommy, your assistant.** It decides whether to answer, search, read a whole document or create something, and shows each step.
- **A memory.** Tommy remembers the passages it found last, so follow-up questions need no new search.
- **Costs under control.** See the tokens and the real cost of every run, and set a spending limit per user.

| Mind map | Quiz |
| :---: | :---: |
| ![A mind map, with the source of one idea](docs/images/mindmap-en.webp) | ![A quiz question with its explanation and source](docs/images/quiz-en.webp) |
| **Workspaces** | **Usage and cost** |
| ![The home page with four workspaces](docs/images/home-en.webp) | ![Tokens and cost per day, task and model](docs/images/usage-en.webp) |

<p align="center"><sub>All pictures show sample data.</sub></p>

<details>
<summary><b>More details and limits</b></summary>

<br>

**Documents**

- PDF, TXT and Markdown files, several at a time, up to 50 MB and 1,000 PDF pages per file. Use **Add Source**, or drop the files on the Knowledge Base panel.
- View the text and its passages with headings and page numbers, rename, delete, and retry failed files. A file that cannot be read shows the reason, such as a password or no text.

**Chat**

- Choose which documents a question is about, or search all of them. With none selected, Tommy answers from general knowledge.
- Ask for a detail, or for a summary of a whole document. Very long documents are read in part, and the answer says how far.
- Search works by meaning and by exact words at once. The first five results contain [98% of the right pages](docs/phases/phase-3-qdrant-search.md#kết-quả-đo) for 65 test questions. Turn off **Hybrid** to search by meaning only.
- Every answer suggests up to three next questions. Sessions are saved with their steps and sources.

**Mind maps and quizzes**

- Create them in the Study tab, or ask Tommy in the chat. Use all documents or only some, in English or Vietnamese.
- Save a mind map as a PNG image, or ask Tommy about one of its ideas.
- Your quiz answers are saved, so you can go on later. At the end, repeat only the questions you got wrong.

**Accounts and costs**

- Each user sees only their own workspaces.
- The usage page shows tokens, cost, speed and success rate per task and model, with CSV export.
- Optional traces in [Langfuse](https://langfuse.com) show every step with its time, tokens and cost.

**Interface:** English and Vietnamese, light and dark.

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

## How it works

![The browser talks to FastAPI, where the LangGraph agent uses PostgreSQL, Qdrant and OpenRouter. Files go to Cloudflare R2, and a worker processes them in the background](docs/images/architecture.webp)

- **Answering a question, in purple.** The agent runs inside the API. It reads and searches your documents, asks the AI model, and streams the answer back.
- **Working in the background, in orange.** Files go straight to Cloudflare R2. A separate worker processes them and creates mind maps and quizzes, so the app stays responsive.

Everything inside the dashed frame runs on your own computer. The AI models, the file storage and the optional traces are cloud services.

<details>
<summary><b>How Tommy answers a question</b></summary>

<br>

```mermaid
flowchart LR
    S([question]) --> R["recall<br/>passages found before"]
    R --> M["call the model"]
    M -- "needs documents" --> T["search, list or read"]
    T -- "passages" --> M
    M -- "done" --> E([answer with sources])
```

</details>

<details>
<summary><b>How an uploaded file is processed</b></summary>

<br>

1. The browser asks the API for permission to upload, and gets a link that is valid for 5 minutes.
2. The browser sends the file to R2 with that link, then reports that the upload is complete.
3. The API adds a job to Redis.
4. The worker downloads the file, extracts the text, splits it and creates embeddings. It saves the text in PostgreSQL and the vectors in Qdrant.

PostgreSQL records the state of every document; Redis only tells the worker that there is something to do. If a job or the worker is lost, a clean-up job that runs every minute finds the document and adds it to the queue again.

</details>

<details>
<summary><b>Tech stack</b></summary>

<br>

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

<br>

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
│   └── images/                  # README screenshots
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

<details>
<summary><b>Data and the search index</b></summary>

<br>

Docker Compose starts PostgreSQL and Qdrant, applies the migrations and creates the search index before the API starts, so there is nothing to set up by hand. Data is kept in the `pg_data` and `qdrant_data` volumes; `docker compose down -v` deletes them.

Qdrant holds only the search index, which can be rebuilt from PostgreSQL at any time. Do this after changing `EMBED_MODEL`; searches keep working meanwhile:

```bash
docker compose exec worker python -m backend.cli reindex
```

</details>

## API

Interactive documentation is at <http://localhost:8000/docs> while the app runs. Every endpoint except the health check, register, login, refresh and logout requires a login. A workspace that belongs to another user returns 404.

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

<details>
<summary><b>Quality checks with the real AI models</b></summary>

<br>

These call the real AI models, so they cost money. All of them except `routing` and `injection` need Docker.

| Command | Measures | Cost |
| --- | --- | --- |
| `uv run python -m evals.routing` | Whether the model searches, reads a whole document or answers at once when it should | A little |
| `uv run python -m evals.retrieval` | How often the search finds the right pages | Far less than a cent |
| `uv run python -m evals.citations` | Whether the answers cite the right pages | A few cents |
| `uv run python -m evals.injection` | Whether the model obeys commands hidden in a document. Read the answers it prints: reporting such a command is fine, following it is not | About a cent |
| `uv run python -m evals.memory` | Whether the assistant uses what it remembers, and searches for what it does not | About six cents |

</details>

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

Version `3.0.0`. The project is developed in phases, while learning. The [roadmap](docs/IMPROVEMENT_GUIDE.md) and the phase documents are in Vietnamese.

| Phase | Result | Status |
| --- | --- | --- |
| 0 | Docker, tests and CI | Done |
| 1 | Accounts and permissions | Done |
| 2 | [Uploads and the background worker](docs/phases/phase-2-upload-worker.md) | Done |
| 3 | [Search with a measured quality](docs/phases/phase-3-qdrant-search.md) | Done |
| 4 | [Chat agent with sources](docs/phases/phase-4-chat-agent.md) | Done |
| 5 | Mind maps and quizzes | Works; quality not measured yet |
| 6 | Production | Planned |

> [!CAUTION]
> The app is made for local development and learning. Before production, generate a `JWT_SECRET`, serve over HTTPS with `COOKIE_SECURE=true`, and add request rate limits (especially on login), email verification, password reset, monitoring, backup jobs and secret rotation.
