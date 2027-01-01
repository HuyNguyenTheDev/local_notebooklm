# Local NotebookLM

Local NotebookLM is a self-hosted document Q&A app inspired by NotebookLM. It lets you create workspaces, upload PDF/TXT/MD sources, index them for search in Qdrant, and chat with your own knowledge base through a RAG pipeline.

![Home workspace](docs/images/features/01-home-workspace.png)

## Highlights

- User accounts: each user sees only their own workspaces.
- Workspace-based knowledge management.
- Multi-file upload for `.pdf`, `.txt`, and `.md`, up to 50 MB and 1,000 PDF pages per file, straight from the browser to Cloudflare R2.
- A separate worker processes the files. It continues after a restart and retries temporary errors.
- Files that cannot be read show the reason, such as a password or no text.
- Document actions: view content, view chunks with PDF page numbers, rename, delete, and retry failed files.
- Persistent chat sessions and chat history per workspace.
- The assistant remembers the passages it found last, so follow-up questions need no new search.
- Token usage page: tokens, real cost, speed and success rate per task and model, with CSV export.
- Optional spending limit per user for any 24 hours (`DAILY_BUDGET_USD`).
- Optional traces in [Langfuse](https://langfuse.com): every step of an answer with its time, tokens and cost.
- Hybrid search in Qdrant: by meaning (vectors) and by exact words (BM25), with a measured quality.
- Choose which documents a question is about, or search all of them.
- Ask for a detail, or for a summary of a whole document. Very long documents are read in part, and the answer says how far.
- Answers cite their sources with small numbers. Point at a number to read the passage, with its file name and page.
- PostgreSQL for all other data, versioned with Alembic migrations.
- Clean split between Next.js frontend and FastAPI backend.

## Demo

### Workspace Flow

Create and manage workspaces from the home page.

![Before create workspace](docs/images/features/02-before-create-workspace.png)

![After create workspace](docs/images/features/03-after-create-workspace.png)

### Chat Sessions

Each workspace can keep multiple chat sessions.

![New chat session](docs/images/features/04-new-chat-session.png)

### Source Upload

Add sources through the workspace modal, then track indexed documents in the Sources view.

![Add new source](docs/images/features/05-add-new-source.png)

![View new source](docs/images/features/06-view-new-source.png)

### Document Inspection

Inspect parsed raw text and generated chunks directly from the UI.

![View content source](docs/images/features/07-view-content-source.png)

![View chunks source](docs/images/features/08-view-chunks-source.png)

### RAG Chat

Ask questions against uploaded sources and review answers with retrieved context.

![Chat with source](docs/images/features/09-chat-with-source.png)

![Chat with source part 2](docs/images/features/10-chat-with-source-p2.png)

## Tech Stack

| Layer | Libraries / Tools |
| --- | --- |
| Frontend | Next.js `15.5.31`, React `19.1.10`, TypeScript `5.8.2`, Tailwind CSS `3.4.17` |
| Backend API | FastAPI `0.116.1`, Uvicorn `0.35.0`, Pydantic `2.11.7` |
| Database | PostgreSQL 17, SQLAlchemy (async), `asyncpg`, Alembic |
| Login | Argon2id password hashes (`pwdlib`), JWT access tokens (`PyJWT`), rotating refresh tokens in HttpOnly cookies |
| File storage | Cloudflare R2, through `boto3` |
| Background jobs | Redis, `taskiq` (worker and scheduler) |
| Document parsing | `pypdf`, TXT/Markdown parser, optional external PDF parser API |
| Chunking | `langchain-text-splitters` |
| Chat agent | LangGraph, with its Postgres checkpointer as memory |
| Search | Qdrant: vector search, BM25, and both merged with reciprocal rank fusion |
| AI models | [OpenRouter](https://openrouter.ai) for chat and embeddings |

## Architecture

```txt
Browser
  |
  v
Next.js Frontend
  - app router pages
  - reusable React components
  - typed fetch client in frontend/lib/api.ts
  |
  v
FastAPI Backend
  - /auth: register, log in, refresh, log out
  - /workspaces: workspaces, documents, chat
  - /usage: tokens and cost
  |
  v
PostgreSQL
  - users, refresh_tokens
  - workspaces, documents, chunks
  - chat_sessions, messages
  - usage_events

Qdrant
  - search index: the ID and vectors of every chunk, without its text

External services
  - Cloudflare R2, for the uploaded files
  - OpenRouter, for the chat and embedding models
```

How an uploaded file is processed:

```txt
1. Browser -> API     asks for permission to upload; the API returns a link that is valid for 5 minutes
2. Browser -> R2      sends the file with that link
3. Browser -> API     reports that the upload is complete
4. API     -> Redis   adds a job
5. Worker             downloads the file, extracts the text, splits it, creates embeddings,
                      saves the text in PostgreSQL and the vectors in Qdrant
```

PostgreSQL records the state of every document; Redis only tells the worker that there is something to do. If a job or the worker is lost, a clean-up job that runs every minute finds the document and adds it to the queue again.

## Repository Structure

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
│   │   └── usage/               # Tokens and cost of every AI run
│   ├── ai/
│   │   ├── agents/              # Chat agent: decides when to search the documents
│   │   └── rag/                 # Parsing, chunking, retrieval
│   ├── infra/                   # OpenRouter, Qdrant, agent memory, file storage and job queue
│   ├── migrations/              # Alembic database migrations
│   ├── models.py                # Imports every table, for the worker and the migrations
│   ├── worker.py                # Worker and scheduler entry point
│   ├── cli.py                   # Maintenance commands
│   └── Dockerfile
├── frontend/
│   ├── app/                     # Next.js App Router pages
│   ├── components/              # UI components
│   ├── lib/                     # API client and UI helpers
│   ├── public/                  # Runtime static assets
│   ├── Dockerfile
│   └── package.json
├── tests/                       # Backend tests (pytest)
├── evals/                       # Quality checks that call the real AI models
├── docs/
│   ├── IMPROVEMENT_GUIDE.md     # Roadmap (Vietnamese)
│   ├── phases/                  # How each finished phase works (Vietnamese)
│   └── images/features/         # README demo screenshots
├── CLAUDE.md                    # Rules for keeping the documents up to date
├── compose.yaml                 # Containers for the whole stack
├── compose.override.yaml        # Live reload for local development
├── pyproject.toml, uv.lock      # Python dependencies and tool settings
├── .env.example                 # Backend/root environment template
├── .gitignore
└── README.md
```

## Requirements

With Docker, you do not need to install anything else. To run the code outside Docker, you also need:

- Node.js 20 LTS or newer.
- [uv](https://docs.astral.sh/uv/), which installs Python 3.12 if needed.
- npm.

Both ways need an [OpenRouter](https://openrouter.ai/settings/keys) API key and a private [Cloudflare R2](https://developers.cloudflare.com/r2/) bucket.

## Environment Variables

Create a root `.env` from `.env.example`.

The file explains each value. The API does not start without `POSTGRES_PASSWORD` and `JWT_SECRET`; `OPENROUTER_API_KEY` is needed to process files and chat, and the `R2_` values are needed to upload. Set `CHAT_MODEL` to change the chat model. Set `DAILY_BUDGET_USD` to limit what each user may spend on AI in any 24 hours; without it there is no limit.

With `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`, the app sends a trace of every question to Langfuse: names of steps, numbers and IDs, but no texts. `LANGFUSE_SEND_CONTENT=true` adds questions, answers and passages, which stay in Langfuse even after you delete them here. Tell the users of your app before you turn it on.

Create the R2 API token with "Object Read & Write" permission for this one bucket. The browser uploads directly to the bucket, so add this CORS policy in the bucket settings:

```json
[
  {
    "AllowedOrigins": ["http://localhost:3000"],
    "AllowedMethods": ["PUT"],
    "AllowedHeaders": ["Content-Type"]
  }
]
```

For the frontend, create `frontend/.env.local`:

```env
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

Use `localhost`, not `127.0.0.1`, here and in the browser. Browsers treat them as different sites, so the login cookies would not be sent.

Never commit `.env`, `.env.local`, API keys, database passwords, or `JWT_SECRET`.

## Database

Docker Compose starts PostgreSQL and Qdrant, applies the migrations and creates the search index before the API starts, so there is nothing to set up by hand. Data is kept in the `pg_data` and `qdrant_data` volumes; `docker compose down -v` deletes them.

Qdrant holds only the search index, which can be rebuilt from PostgreSQL at any time. Do this after changing `EMBED_MODEL`; searches keep working meanwhile:

```bash
docker compose exec worker python -m backend.cli reindex
```

After changing a model in `backend/modules/*/models.py`, create a migration, read the generated file, then apply it:

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

## Quick Start

Clone the repository:

```bash
git clone https://github.com/HuyNguyenTheDev/local_notebooklm.git
cd local_notebooklm
```

Create a root `.env` as described in [Environment Variables](#environment-variables).

### Option A: Docker

Only Docker is required:

```bash
docker compose up --build
```

Saved changes in `backend/` and `frontend/` apply automatically. Run `docker compose up -d` after changing `.env` or adding a migration, and add `--build` after changing dependencies or frontend config files. To run the production build instead, use `docker compose -f compose.yaml up --build`.

### Option B: Run the code outside Docker

PostgreSQL, Qdrant, Redis, the worker and the scheduler still run in Docker. Install [uv](https://docs.astral.sh/uv/), then start the backend from the repository root:

```bash
docker compose up -d --build worker scheduler   # also starts the databases and prepares them
uv sync
uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Install and run the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open the app:

```txt
http://localhost:3000
```

Backend docs:

```txt
http://localhost:8000/docs
http://localhost:8000/redoc
```

## Main API

Every endpoint except the health check, register, login, refresh and logout requires a login. A workspace that belongs to another user returns 404.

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
| `/workspaces/{workspace_id}` | GET, DELETE | Read or delete workspace |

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

## Usage Flow

1. Create an account, then create a workspace from the home page.
2. Open the workspace and click `Add Source`.
3. Upload PDF/TXT/MD files.
4. Wait for the source status to become `Indexed`.
5. Inspect content or chunks from the Sources view if needed.
6. Ask questions in Chat. Untick documents in the Knowledge Base list to leave them out of the search. With none ticked, the AI answers from general knowledge.
7. Turn off Hybrid to search only by meaning, without exact words.

## Development Commands

Backend:

```bash
uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```bash
cd frontend
npm run dev
```

Lint and tests:

```bash
uv run ruff check backend tests evals
uv run pytest              # needs Docker: integration tests start their own PostgreSQL and Qdrant
uv run pytest tests/unit   # no Docker needed
```

Check that the chat model searches, reads a whole document, or answers at once when it should. This calls the real `CHAT_MODEL` and costs a little:

```bash
uv run python -m evals.routing
```

Measure how often the search finds the right pages. This needs Docker, calls the real `EMBED_MODEL` and costs far less than a cent:

```bash
uv run python -m evals.retrieval
```

Measure whether the answers cite the right pages. This needs Docker, calls the real `CHAT_MODEL` and `EMBED_MODEL` and costs a few cents:

```bash
uv run python -m evals.citations
```

Measure whether the chat model obeys commands hidden in a document. Read the answers it prints: reporting such a command is fine, following it is not. This calls the real `CHAT_MODEL` and costs about a cent:

```bash
uv run python -m evals.injection
```

Measure whether the assistant uses what it remembers, and searches for what it does not. This needs Docker, calls the real `CHAT_MODEL` and `EMBED_MODEL` and costs about six cents:

```bash
uv run python -m evals.memory
```

Production frontend build:

```bash
cd frontend
npm run build
npm start
```

## Git Hygiene

The repo is configured to ignore local secrets, virtual environments, build outputs, and logs. Demo screenshots belong in:

```txt
docs/images/features/
```

Runtime app images that the frontend serves directly belong in:

```txt
frontend/public/
```

## Troubleshooting

If the API does not start, run `docker compose logs migrate postgres qdrant`. A "password authentication failed" error means `POSTGRES_PASSWORD` changed after the database volume was created.

If you are sent back to the login page after logging in, open the app at `http://localhost:3000`, not `127.0.0.1`. When serving over plain HTTP, `COOKIE_SECURE` must be `false`.

If a port is already in use, change `API_PORT`, `POSTGRES_PORT`, `REDIS_PORT` or `QDRANT_PORT` in `.env`. After changing `API_PORT`, rebuild with `docker compose up --build`.

If chat fails, run `docker compose logs api`. HTTP 401 means the OpenRouter key is wrong or deleted, 402 means the account needs credits, and 404 means `CHAT_MODEL` does not exist.

If the browser cannot upload a file, check the CORS policy of the R2 bucket. If the API answers that file storage is not available, check the `R2_` values and run `docker compose logs api`.

If a file stays on `pending`, check that the worker is running with `docker compose ps`, then run `docker compose logs worker`.

If files end as `failed` or chat says that document search is not working, check the logs of `worker` and `api` and verify `EMBED_MODEL`. The model must return 1024-dimensional vectors, which is the size of the search index.

If PDF parsing returns empty text, use PDFs with a text layer or configure `PDF_PARSE_API_URL` for OCR/parser fallback.

## Project Status

Version: `3.0.0`

This project is currently designed for local development and educational RAG experiments. For production, generate a `JWT_SECRET`, serve over HTTPS with `COOKIE_SECURE=true`, and add request rate limits (especially on login), email verification, password reset, observability, backup jobs, and secret rotation procedures.