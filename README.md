# Local NotebookLM

Local NotebookLM is a self-hosted document Q&A app inspired by NotebookLM. It lets you create workspaces, upload PDF/TXT/MD sources, index document chunks into PostgreSQL + pgvector, and chat with your own knowledge base through a RAG pipeline.

![Home workspace](docs/images/features/01-home-workspace.png)

## Highlights

- Workspace-based knowledge management.
- Multi-file upload for `.pdf`, `.txt`, and `.md`.
- Background ingest pipeline with parse status: `pending`, `processing`, `done`, `failed`.
- Document actions: view content, view chunks, rename, delete, and rechunk failed files.
- Persistent chat sessions and chat history per workspace.
- RAG search modes: vector similarity, BM25 lexical search, and hybrid search.
- PostgreSQL with `pgvector`, versioned with Alembic migrations.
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
| Database | PostgreSQL 17, `pgvector`, SQLAlchemy (async), `asyncpg`, Alembic |
| Document parsing | `pypdf`, TXT/Markdown parser, optional external PDF parser API |
| Chunking | `langchain-text-splitters` |
| Retrieval | pgvector cosine similarity, BM25 lexical search, hybrid search |
| External services | LLM API endpoint, embedding API endpoint, optional OpenRouter embedding settings |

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
  - /upload: receive files and start ingest
  - /documents: workspaces, files, content, chunks
  - /chat: sessions, messages, RAG answers
  |
  v
PostgreSQL + pgvector
  - workspaces, documents, chunks
  - chat_sessions, messages
  |
  v
External AI Services
  - embedding API
  - LLM API
```

## Repository Structure

```txt
local_notebooklm/
├── backend/
│   ├── main.py                  # FastAPI entry point
│   ├── core/                    # Settings and database connection
│   ├── modules/                 # One folder per feature: router, schemas, models, queries
│   │   ├── workspaces/
│   │   ├── documents/           # Upload and background ingest
│   │   └── chat/
│   ├── ai/rag/                  # Parsing, chunking, retrieval
│   ├── infra/                   # Clients for the embedding and LLM APIs
│   ├── migrations/              # Alembic database migrations
│   ├── data/uploads/.gitkeep    # Local temporary upload folder
│   └── Dockerfile
├── frontend/
│   ├── app/                     # Next.js App Router pages
│   ├── components/              # UI components
│   ├── lib/                     # API client and UI helpers
│   ├── public/                  # Runtime static assets
│   ├── Dockerfile
│   └── package.json
├── tests/                       # Backend tests (pytest)
├── docs/
│   └── images/features/         # README demo screenshots
├── compose.yaml                 # Containers for the whole stack
├── compose.override.yaml        # Live reload for local development
├── pyproject.toml, uv.lock      # Python dependencies and tool settings
├── .env.example                 # Backend/root environment template
├── .gitignore
└── README.md
```

## Requirements

With Docker, you only need Docker and the AI endpoints. To run the code outside Docker, you also need:

- Node.js 20 LTS or newer.
- [uv](https://docs.astral.sh/uv/), which installs Python 3.12 if needed.
- npm.
- Running LLM API and embedding API endpoints.

## Environment Variables

Create a root `.env` from `.env.example`.

The file explains each value. The API does not start without `POSTGRES_PASSWORD`; `EMBEDDING_API_URL` and `LLM_API_URL` are needed to upload and chat.

For the frontend, create `frontend/.env.local`:

```env
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:8000
```

Never commit `.env`, `.env.local`, API keys, or database passwords.

## Database

Docker Compose starts PostgreSQL and applies the migrations before the API starts, so there is nothing to set up by hand. Data is kept in the `pg_data` volume; `docker compose down -v` deletes it.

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

If your LLM API runs on your own machine, set `LLM_API_URL=http://host.docker.internal:8001`, because `127.0.0.1` inside a container is the container itself.

### Option B: Run the code outside Docker

PostgreSQL still runs in Docker. Install [uv](https://docs.astral.sh/uv/), then start the backend from the repository root:

```bash
docker compose up -d --wait postgres
uv sync
uv run alembic upgrade head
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
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/redoc
```

## Main API

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Health check |
| `/upload` | POST | Upload one or more files and start background ingest |
| `/documents/workspaces` | GET | List workspaces |
| `/documents/workspaces` | POST | Create workspace |
| `/documents/workspaces/search` | GET | Search workspaces |
| `/documents/workspace/{workspace_id}` | DELETE | Delete workspace |
| `/documents?workspace_id=...` | GET | List workspace documents |
| `/documents/{file_id}` | GET | Read parsed document content |
| `/documents/{file_id}/chunks` | GET | List generated chunks |
| `/documents/{file_id}/rechunk` | POST | Retry chunking/embedding |
| `/documents/{file_id}` | PATCH | Rename document |
| `/documents/{file_id}` | DELETE | Delete document |
| `/chat/sessions` | GET | List chat sessions |
| `/chat/sessions` | POST | Create chat session |
| `/chat/sessions/{session_id}/messages` | GET | Read chat messages |
| `/chat/sessions/{session_id}` | PATCH | Rename chat session |
| `/chat/sessions/{session_id}` | DELETE | Delete chat session |
| `/chat` | POST | Ask a RAG question |

## Usage Flow

1. Create a workspace from the home page.
2. Open the workspace and click `Add Source`.
3. Upload PDF/TXT/MD files.
4. Wait for the source status to become `Indexed`.
5. Inspect content or chunks from the Sources view if needed.
6. Ask questions in Chat.
7. Use Hybrid mode when you want vector search plus lexical matching.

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
uv run ruff check backend tests
uv run pytest              # needs Docker: integration tests start their own PostgreSQL
uv run pytest tests/unit   # no Docker needed
```

Production frontend build:

```bash
cd frontend
npm run build
npm start
```

## Git Hygiene

The repo is configured to ignore local secrets, virtual environments, build outputs, logs, and uploaded runtime files. Demo screenshots belong in:

```txt
docs/images/features/
```

Runtime app images that the frontend serves directly belong in:

```txt
frontend/public/
```

## Troubleshooting

If the API does not start, run `docker compose logs migrate postgres`. A "password authentication failed" error means `POSTGRES_PASSWORD` changed after the database volume was created.

If a port is already in use, change `API_PORT` or `POSTGRES_PORT` in `.env`. After changing `API_PORT`, rebuild with `docker compose up --build`.

If chat fails, verify that `LLM_API_URL` is reachable and that the external LLM server is running.

If retrieval fails, verify `EMBEDDING_API_URL` and `EMBED_MODEL`. The model must return 1024-dimensional vectors, which is the size of the database column.

If PDF parsing returns empty text, use PDFs with a text layer or configure `PDF_PARSE_API_URL` for OCR/parser fallback.

## Project Status

Version: `3.0.0`

This project is currently designed for local development and educational RAG experiments. For production, add authentication, stricter CORS, request rate limits, observability, backup jobs, and secret rotation procedures.