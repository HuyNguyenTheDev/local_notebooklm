# Hướng dẫn cải tiến CiteMate từng bước

Tài liệu này đưa repo từ bản demo RAG chạy local thành một sản phẩm AI hoàn chỉnh: có đăng nhập, agent, bộ câu hỏi ôn tập, theo dõi token, xử lý nền, test, CI và deploy.

**Cách dùng:** làm lần lượt từ Giai đoạn 0. Mỗi giai đoạn là một hoặc vài pull request và chỉ kết thúc khi đạt hết mục "Xong khi". Đừng làm song song hai giai đoạn.

File này là kế hoạch. Khi xong một giai đoạn, phần mô tả những gì đã làm được viết riêng trong `docs/phases/`, theo quy định ở [CLAUDE.md](../CLAUDE.md). Giai đoạn 0 và 1 làm trước quy định này nên chi tiết vẫn nằm ở đây.

## Mục lục

1. [Đích đến](#1-đích-đến)
2. [Hiện trạng cần sửa](#2-hiện-trạng-cần-sửa)
3. [Cấu trúc codebase mục tiêu](#3-cấu-trúc-codebase-mục-tiêu)
4. [Giai đoạn 0: Nền tảng và Docker](#giai-đoạn-0-nền-tảng-và-docker)
5. [Giai đoạn 1: Backend, database, đăng nhập](#giai-đoạn-1-backend-database-đăng-nhập)
6. [Giai đoạn 2: Upload R2 và worker](#giai-đoạn-2-upload-r2-và-worker)
7. [Giai đoạn 3: RAG với Qdrant và đo chất lượng](#giai-đoạn-3-rag-với-qdrant-và-đo-chất-lượng)
8. [Giai đoạn 4: Chat agent, streaming, Langfuse](#giai-đoạn-4-chat-agent-streaming-langfuse)
9. [Giai đoạn 5: Skill mindmap và trắc nghiệm](#giai-đoạn-5-skill-mindmap-và-trắc-nghiệm)
10. [Giai đoạn 6: Đưa lên production](#giai-đoạn-6-đưa-lên-production)
11. [Checklist bảo mật](#checklist-bảo-mật)
12. [Cách học và những thứ chưa nên làm](#cách-học-và-những-thứ-chưa-nên-làm)

---

## 1. Đích đến

```txt
                    ┌──────────────► Cloudflare R2 (file gốc)
                    │ presigned URL
Trình duyệt ──► Next.js
     │
     └──► FastAPI ──► PostgreSQL   user, tài liệu, chat, quiz, usage
             │  ├───► Qdrant       vector dense + BM25
             │  ├───► LangGraph ─► LLM qua OpenRouter
             │  └───► Redis ─────► Worker (ingest, mindmap, quiz)
             └──────► Langfuse ◄── Worker
```

| Phần | Công nghệ | Ghi chú |
|---|---|---|
| Frontend | Next.js, TypeScript, TanStack Query | Giữ giao diện hiện có |
| API | FastAPI, Pydantic, SQLAlchemy 2 async, Alembic | Quản lý gói bằng `uv` |
| Dữ liệu | PostgreSQL 17 | Nguồn dữ liệu chuẩn |
| Vector | Qdrant | Dựng lại được từ Postgres |
| File | Cloudflare R2 | Bucket riêng tư, tương thích S3 |
| Job nền | Redis, Taskiq (worker và scheduler) | Hợp với code async |
| Agent | LangGraph | Lưu state bằng Postgres checkpointer |
| LLM, embedding | OpenRouter, `BAAI/bge-m3` | LLM bắt buộc hỗ trợ tool calling |
| Theo dõi AI | Langfuse Cloud, sau đó tự host | Bản tự host cần thêm ClickHouse, Redis, S3 |
| Chất lượng | pytest, Ruff, mypy, Playwright, GitHub Actions | |

**Kiến trúc: modular monolith.** Một codebase backend, chạy thành các tiến trình `api`, `worker` và `scheduler` từ cùng một image. Không tách microservices.

---

## 2. Hiện trạng cần sửa

Đường dẫn trong bảng là của code ban đầu. Đã xử lý: tất cả.

| # | Vấn đề | Vị trí | Sửa ở |
|---|---|---|---|
| 1 | Next 15.2.4 và React 19.0.0 dính lỗ hổng chạy mã từ xa (CVE-2025-55182) | `frontend/package.json` | GĐ 0 |
| 2 | Không có đăng nhập, biết ID là đọc được dữ liệu | `routers/knowledge.py`, `routers/chat.py` | GĐ 1 |
| 3 | Tắt kiểm tra chứng chỉ TLS tới database | `database.py` | GĐ 1 |
| 4 | Client Supabase đồng bộ trong hàm `async`, một query chậm chặn cả server | `services/vector_store.py` | GĐ 1 |
| 5 | Tên workspace là duy nhất toàn hệ thống, không dùng cho nhiều user được | `supabase_migration.sql` | GĐ 1 |
| 6 | Job ingest nằm trong RAM của API, restart là mất | `routers/upload.py` | GĐ 2 |
| 7 | File gốc bị xóa sau khi ingest, không parse lại được | `services/ingest.py` | GĐ 2 |
| 8 | Upload nhiều file có một file sai định dạng làm các file trước kẹt `pending` | `routers/upload.py` | GĐ 2 |
| 9 | Đọc cả file vào RAM, không giới hạn dung lượng | `routers/upload.py` | GĐ 2 |
| 10 | Mất số trang PDF nên không trích dẫn được | `services/file_parser.py` | GĐ 2 |
| 11 | BM25 dịch câu hỏi sang tiếng Anh qua Google: kém với tài liệu tiếng Việt và gửi câu hỏi ra ngoài | `services/vector_store.py` | GĐ 3 |
| 12 | LLM API không có tool calling, streaming, số token | `services/llm_client.py` | GĐ 4 |
| 13 | Lỗi LLM được lưu như câu trả lời, làm bẩn lịch sử chat | `services/llm_client.py` | GĐ 4 |
| 14 | `knowledge_store.py` là code chết, import class không tồn tại | `services/knowledge_store.py` | GĐ 0 |
| 15 | `test/` là script chạy tay, có URL và đường dẫn máy cá nhân | `test/` | GĐ 0 |

---

## 3. Cấu trúc codebase mục tiêu

Hiện tại repo vẫn dùng `backend/` (ứng với `apps/api/src/notebook/`) và `frontend/` (ứng với `apps/web/`). Phần bên trong đã theo cấu trúc này.

```txt
apps/
├── api/
│   ├── pyproject.toml, uv.lock, Dockerfile
│   ├── migrations/
│   ├── src/notebook/
│   │   ├── main.py               # tạo FastAPI app
│   │   ├── worker.py             # điểm khởi động của worker
│   │   ├── core/                 # config, db, security, logging, errors
│   │   ├── modules/
│   │   │   ├── auth/
│   │   │   ├── workspaces/
│   │   │   ├── documents/        # router, schemas, service, repository, models, tasks
│   │   │   ├── chat/
│   │   │   ├── study/            # mindmap, quiz
│   │   │   └── usage/
│   │   ├── ai/
│   │   │   ├── agents/           # chat agent và tools
│   │   │   ├── workflows/        # mindmap, quiz
│   │   │   ├── rag/              # parsing, chunking, retrieval
│   │   │   └── prompts/
│   │   └── infra/                # storage, qdrant, queue, llm, embeddings
│   ├── tests/{unit,integration}/
│   └── evals/
└── web/
    └── src/{app,features,components/ui,lib}/
compose.yaml
docs/adr/                         # quyết định kiến trúc
```

### Mỗi tầng làm gì

| Tầng | Được làm | Không được làm |
|---|---|---|
| `router` | Nhận request, gọi service, trả response | Viết SQL, chứa nghiệp vụ |
| `service` | Nghiệp vụ, transaction, phân quyền | Biết về HTTP |
| `repository` | Truy vấn dữ liệu | Quyết định nghiệp vụ |
| `ai/` | Agent, prompt, retrieval | Import FastAPI |
| `infra/` | Nói chuyện với dịch vụ ngoài | Import từ `modules/` |

Hai quy tắc nữa:

- Module gọi nhau qua `service`, không đọc thẳng bảng của nhau.
- Chỉ tạo interface (`Protocol`) cho dịch vụ ngoài: LLM, embedding, storage, vector store. Đừng tạo interface cho mọi class.

---

## Giai đoạn 0: Nền tảng và Docker

**Mục tiêu:** một lệnh chạy được app hiện tại, có test và CI. Chưa đổi tính năng.

**Học:** Docker image và layer cache, Compose, network, volume, CI.

### 0.1 Tạo nhánh

```bash
git switch -c feat/phase-0-foundation
```

### 0.2 Vá Next.js và React

```bash
cd frontend
npm install --save-exact next@15.5.31 react@19.1.10 react-dom@19.1.10
npm run build
npm audit
```

Vẫn ở nhánh 15.x để tránh thay đổi lớn. Lên Next 16 sau, trong một PR riêng. Với các cảnh báo `npm audit` còn lại, đọc từng cái và đừng chạy `npm audit fix --force`.

### 0.3 Dọn code chết

- Xóa `backend/services/knowledge_store.py`.
- Xóa khối code trong chuỗi `"""..."""`, URL ngrok và import `requests` ở `llm_client.py`.
- Xóa `get_supabase()` (bản async, không ai gọi) trong `database.py`.
- Bỏ endpoint `/embeddings`: frontend không gọi, và nó có thể ghi đè chunk đang có của một file.
- Chuyển nội dung còn giá trị của `test/test_chunking.py` thành pytest, rồi xóa thư mục `test/`.

### 0.4 Dùng `uv`, Ruff và pytest

Chạy ở thư mục gốc:

```bash
uv init --bare --python 3.12 --name notebook-api
uv add -r backend/requirements.txt
uv add --dev pytest pytest-asyncio ruff
```

Thêm vào `pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
asyncio_mode = "auto"

[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "ASYNC"]
```

Nhóm luật `ASYNC` bắt các lời gọi chặn event loop, đúng loại lỗi repo đang có.

Test đầu tiên, `tests/unit/test_rrf.py`:

```python
from uuid import uuid4

from backend.models.chunk import ChunkSearchResult
from backend.services.vector_store import _merge_ranked_results


def make(chunk_id):
    return ChunkSearchResult(chunk_id=chunk_id, file_id=uuid4(), content="x", similarity=0.5)


def test_chunk_found_by_both_retrievers_ranks_first():
    shared, only_vector, only_bm25 = uuid4(), uuid4(), uuid4()
    vector = [make(only_vector), make(shared)]
    bm25 = [make(only_bm25), make(shared)]

    merged = _merge_ranked_results([vector, bm25], top_k=3)

    assert merged[0].chunk_id == shared
    assert len(merged) == 3
```

```bash
uv run ruff check --fix backend
uv run pytest
```

Ruff sẽ báo khoảng 80 lỗi ở lần đầu, phần lớn tự sửa được. Sửa nốt phần còn lại bằng tay.

### 0.5 Dockerfile cho API

`backend/Dockerfile`:

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /bin/uv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH"
WORKDIR /app

# Install dependencies first so that code changes do not invalidate this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

COPY backend backend

# Run as an unprivileged user that can only write to the upload folder.
RUN useradd --create-home app \
    && mkdir -p backend/data/uploads \
    && chown -R app:app backend/data
USER app

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Docker cài thư viện từ `uv.lock`, nên sau bước này xóa `backend/requirements.txt` để chỉ còn một nguồn khai báo.

Dòng `mkdir` và `chown` là bắt buộc: `routers/upload.py` tạo thư mục upload ngay khi import, thiếu quyền ghi là API crash lúc khởi động.

`.dockerignore` ở thư mục gốc:

```txt
.git
**/.env
**/.env.*
**/node_modules
**/.next
**/__pycache__
.venv
frontend
backend/data
```

### 0.6 Dockerfile cho web

Thêm `output: "standalone"` vào `frontend/next.config.ts`:

```ts
const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: "standalone",
};
```

`frontend/Dockerfile`:

```dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
ARG NEXT_PUBLIC_BACKEND_URL
ENV NEXT_PUBLIC_BACKEND_URL=$NEXT_PUBLIC_BACKEND_URL
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
CMD ["node", "server.js"]
```

`frontend/.dockerignore`:

```txt
node_modules
.next
.env*
```

### 0.7 Compose

`compose.yaml` ở thư mục gốc:

```yaml
services:
  api:
    build: { context: ., dockerfile: backend/Dockerfile }
    env_file:
      - path: .env
        required: false
    ports: ["127.0.0.1:${API_PORT:-8000}:8000"]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/')"]
      interval: 10s
      retries: 5
      start_period: 20s

  web:
    build:
      context: ./frontend
      args: { NEXT_PUBLIC_BACKEND_URL: "http://localhost:${API_PORT:-8000}" }
    ports: ["127.0.0.1:3000:3000"]
    depends_on:
      api: { condition: service_healthy }

  # Started only with `--profile infra`; the app begins using these in phase 1.
  postgres:
    image: postgres:17-alpine
    profiles: [infra]
    environment:
      POSTGRES_DB: notebook
      POSTGRES_USER: notebook
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-local_dev_only}
    ports: ["127.0.0.1:${POSTGRES_PORT:-5432}:5432"]
    volumes: ["pg_data:/var/lib/postgresql/data"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U notebook -d notebook"]
      interval: 5s
      retries: 10

  redis:
    image: redis:8-alpine
    profiles: [infra]
    command: ["redis-server", "--appendonly", "yes"]
    ports: ["127.0.0.1:6379:6379"]
    volumes: ["redis_data:/data"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      retries: 10

  qdrant:
    image: qdrant/qdrant:v1.21.0
    profiles: [infra]
    ports: ["127.0.0.1:6333:6333"]
    volumes: ["qdrant_data:/qdrant/storage"]

volumes: { pg_data: {}, redis_data: {}, qdrant_data: {} }
```

Ở giai đoạn này app vẫn dùng Supabase. Ba service có `profiles: [infra]` chỉ để bạn làm quen; code dùng tới chúng từ Giai đoạn 1.

```bash
docker compose up --build              # web + api
docker compose --profile infra up -d   # thêm postgres, redis, qdrant
docker compose logs -f api
docker compose down                    # thêm -v sẽ XÓA dữ liệu trong volume
```

### 0.8 Hot reload khi viết code

Compose tự nạp thêm `compose.override.yaml`. File này nối thư mục code trên máy vào container, nên lưu file là app tự cập nhật:

- **API** chạy `uvicorn --reload`. Trên Windows cần `WATCHFILES_FORCE_POLLING` thì mới thấy file thay đổi.
- **Web** chạy `next dev`, từ bước `dev` trong `frontend/Dockerfile`. Trên Windows cần `WATCHPACK_POLLING`.

| Bạn sửa | Việc cần làm |
|---|---|
| Code trong `backend/` hoặc `frontend/` | Chỉ cần lưu file |
| `.env` | `docker compose up -d` |
| Thư viện, file config của frontend, migration | `docker compose up -d --build` |

Muốn chạy thử bản production, bỏ qua file override: `docker compose -f compose.yaml up -d --build`. CI cũng chạy theo cách này.

### 0.9 Lỗi Docker hay gặp trong repo này

- **Cổng đã bị chiếm** (`ports are not available`): đặt `API_PORT=8010` trong `.env` rồi chạy lại với `--build`.
- **`127.0.0.1` trong container là chính container đó.** Muốn gọi dịch vụ chạy trên máy bạn, dùng `host.docker.internal`.
- **Container gọi nhau bằng tên service**, ví dụ `postgres:5432`. Trình duyệt ở ngoài nên vẫn dùng `localhost:8000`.
- **`NEXT_PUBLIC_BACKEND_URL` được ghim lúc build.** Đổi giá trị thì phải build lại `web`.
- **Chỉ đặt `.env` ở thư mục gốc.** `config.py` dùng `override=True`, nên `backend/.env` bị mount vào sẽ ghi đè biến của Compose.

### 0.10 CI

`.github/workflows/ci.yml`:

```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  api:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: astral-sh/setup-uv@v10.4.2
        with:
          version: 0.12.5  # keep in sync with backend/Dockerfile
      - run: uv sync --locked
      - run: uv run ruff check backend tests
      - run: uv run pytest -q

  web:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: actions/setup-node@v7.2.0
        with:
          node-version: 22
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npx tsc --noEmit
      - run: npm run build

  docker:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v7.0.1
      - run: docker compose -f compose.yaml up -d --build --wait --wait-timeout 120
      - run: curl --fail --silent --show-error http://127.0.0.1:8000/
      - run: curl --fail --silent --show-error --output /dev/null http://127.0.0.1:3000/
      - if: failure()
        run: docker compose -f compose.yaml logs
```

Bật branch protection cho `main`: chỉ merge khi CI xanh.

### Xong khi

- [ ] `docker compose up --build` mở được `http://localhost:3000` trên máy chưa cài Python hay Node.
- [ ] CI xanh trên pull request.
- [ ] Không còn code chết, URL ngrok hay đường dẫn máy cá nhân.

---

## Giai đoạn 1: Backend, database, đăng nhập

**Mục tiêu:** cấu trúc mới, database của riêng bạn, mỗi user chỉ thấy dữ liệu của mình.

**Học:** phân tầng, dependency injection, transaction, migration, xác thực, phân quyền.

**Tiến độ:** đã làm xong cả phần A (mục 1.1 đến 1.6: Postgres, Alembic, chia module) và phần B (mục 1.7 đến 1.10: đăng nhập và phân quyền).

### 1.1 Chia code theo tính năng (đã làm)

| Trước | Sau |
|---|---|
| `routers/`, `models/` | `modules/{workspaces,documents,chat}/` |
| `services/chunker.py`, `file_parser.py`, `vector_store.py` | `ai/rag/{chunking,parsing,retrieval}.py` |
| `services/embedding.py`, `llm_client.py` | `infra/{embeddings,llm}.py` |
| `config.py`, `database.py` | `core/{config,db}.py` |

Địa chỉ API giữ nguyên nên frontend không phải sửa. Việc chuyển `backend/`, `frontend/` thành `apps/api`, `apps/web` được hoãn lại: nó chỉ đổi đường dẫn, chưa mang lại lợi ích gì khi repo mới có hai app.

### 1.2 Cấu hình có kiểm tra kiểu (đã làm)

Xem `backend/core/config.py`. Thiếu biến bắt buộc như `POSTGRES_PASSWORD` thì app dừng ngay lúc khởi động, thay vì lỗi giữa chừng khi có request. Kiểu `SecretStr` che mật khẩu khi in ra log.

`JWT_SECRET` ký token đăng nhập: ai biết nó thì đăng nhập được thành bất kỳ ai. Khi chạy thật, tạo giá trị bằng `openssl rand -hex 32`. App từ chối chạy nếu bật `COOKIE_SECURE` mà vẫn dùng giá trị mẫu.

### 1.3 SQLAlchemy async (đã làm)

Xem `backend/core/db.py`. Bốn quy tắc khi dùng:

- Mỗi request có một `AsyncSession` riêng, lấy qua `SessionDep`. Một session không chạy được hai query cùng lúc.
- Gọi `await session.commit()` rõ ràng. Quên commit thì thay đổi bị hủy.
- Commit trước khi gọi API chậm (LLM, embedding), để trả kết nối về pool trong lúc chờ.
- Background task tự mở session bằng `open_session()`, vì session của request đã đóng.

Với database ngoài mạng nội bộ, **bật TLS có kiểm tra chứng chỉ**. Không chép lại đoạn `CERT_NONE` cũ.

### 1.4 Thiết kế bảng

| Bảng | Cột chính |
|---|---|
| `users` | `id`, `email` (unique, chữ thường), `password_hash`, `created_at` |
| `refresh_tokens` | `id`, `user_id`, `family_id`, `token_hash` (unique), `expires_at`, `used_at`, `revoked_at` |
| `workspaces` | `id`, `owner_id`, `name`, `created_at`; unique (`owner_id`, `name`) |
| `workspace_members` | `workspace_id`, `user_id`, `role` (owner/editor/viewer) |
| `documents` | `id`, `workspace_id`, `filename`, `file_type`, `size_bytes`, `parse_status`, `error_code`, `attempts`, `next_check_at`, `raw_text` |
| `deletions` | `id`, `workspace_id`, `document_id`, `created_at` |
| `chunks` | `id`, `document_id`, `workspace_id`, `chunk_index`, `heading`, `page_start`, `page_end`, `content`, `token_count` |
| `chat_sessions` | `id`, `workspace_id`, `user_id`, `title` |
| `messages` | `id`, `session_id`, `role`, `content`, `source_chunks`, `steps` (JSONB), `status`, `trace_id` |
| `study_artifacts` | `id`, `workspace_id`, `kind`, `status`, `input` (JSONB), `output` (JSONB) |
| `usage_events` | `id`, `user_id`, `workspace_id`, `document_id`, `chat_session_id`, `feature`, `model`, `status`, `input_tokens`, `output_tokens`, `cost_usd`, `latency_ms`, `created_at` |

Đây là thiết kế đích, không cần tạo hết ngay. Phần A đã tạo `workspaces`, `documents`, `chunks`, `chat_sessions`, `messages` với những cột đang dùng. Phần B đã thêm `users`, `refresh_tokens` và cột `workspaces.owner_id`. Giai đoạn 2 đã thêm `usage_events`, bảng ghi việc cần xóa và các cột của `documents`, `chunks`. Bảng `workspace_members` chỉ cần khi có tính năng chia sẻ workspace, nên chưa tạo. Các cột còn lại thêm bằng migration khi tới giai đoạn cần chúng.

Postgres không lưu vector. Vector và từ khóa để tìm kiếm nằm trong Qdrant, dưới cùng ID với chunk.

### 1.5 Alembic (đã làm)

Cấu hình nằm ở `[tool.alembic]` trong `pyproject.toml`, migration nằm ở `backend/migrations/versions/`. Quy trình mỗi lần đổi bảng:

```bash
docker compose up -d --wait postgres
uv run alembic revision --autogenerate -m "create users"
# ĐỌC LẠI file migration vừa sinh trước khi chạy
uv run alembic upgrade head
```

Alembic không tự nhận ra mọi thứ: lệnh `CREATE EXTENSION vector` trong migration đầu tiên phải viết tay. Khi tạo file `models.py` mới, nhớ import nó trong `backend/migrations/env.py`. Test `test_models_match_the_migrations` báo lỗi nếu bạn đổi model mà quên tạo migration.

Trong Compose, service `migrate` chạy `alembic upgrade head` một lần rồi thoát. `api` chỉ khởi động khi `migrate` thành công.

### 1.6 Dữ liệu Supabase cũ

Không chuyển dữ liệu cũ, database bắt đầu từ trống.

### 1.7 Mật khẩu và token (đã làm)

Xem `backend/core/security.py`.

| | Access token | Refresh token |
|---|---|---|
| Dùng để | Chứng minh "tôi là ai" ở mỗi request | Xin access token mới |
| Sống | 15 phút | 30 ngày |
| Dạng | JWT có chữ ký, không lưu trong database | Chuỗi ngẫu nhiên, database chỉ lưu bản hash |
| Thu hồi được không | Không, chờ hết hạn | Có |

Argon2 cố ý chạy chậm, nên được gọi qua `asyncio.to_thread` để không chặn event loop. Khi email không tồn tại, app vẫn kiểm tra với một hash giả, để thời gian phản hồi không làm lộ email nào đã đăng ký.

### 1.8 Luồng đăng nhập (đã làm)

Xem `backend/modules/auth/`.

| Endpoint | Việc cần làm |
|---|---|
| `POST /auth/register` | Tạo user, mật khẩu tối thiểu 12 ký tự |
| `POST /auth/login` | Sai email hay sai mật khẩu đều trả cùng một lỗi |
| `POST /auth/refresh` | Đổi refresh token cũ lấy cặp token mới |
| `POST /auth/logout` | Thu hồi cả `family_id` |
| `GET /auth/me` | Trả thông tin user hiện tại |

**Xoay refresh token**, phần đáng tự viết nhất:

1. Hash token nhận được, tìm trong database bằng `SELECT ... FOR UPDATE`.
2. Không có hoặc hết hạn: trả 401.
3. Đã có `used_at` quá 10 giây: token bị dùng lại, có thể đã bị đánh cắp. Thu hồi cả `family_id`, trả 401.
4. Còn lại là hợp lệ: đặt `used_at`, tạo token mới cùng `family_id`.

10 giây ân hạn ở bước 3 là cần thiết. Khi thử bằng trình duyệt thật, bấm F5 đúng lúc đang gia hạn làm người dùng bị đăng xuất oan 2 trên 25 lần, vì trang bị tải lại trước khi nhận được token mới. Có ân hạn thì còn 0 trên 25.

**Cookie:** cả hai token đặt `HttpOnly`, `SameSite=Lax`, `Secure` (trừ khi chạy local). Không lưu token trong `localStorage`. Với request ghi dữ liệu, kiểm tra header `Origin` nằm trong danh sách cho phép để chống CSRF.

Google OAuth thêm sau, khi luồng email và mật khẩu đã có test đầy đủ.

### 1.9 Phân quyền theo workspace (đã làm)

Mọi URL dữ liệu bắt đầu bằng `/workspaces/{workspace_id}` và đi qua một dependency duy nhất: `get_current_workspace` trong `backend/modules/workspaces/dependencies.py`.

- Trả **404 thay vì 403**, để người ngoài không biết workspace có tồn tại hay không.
- Repository luôn lọc theo **cả** `document_id` và `workspace_id`.
- Việc chuyển trang ở frontend (`AuthGate`) chỉ để tiện dùng. API mới là nơi bảo vệ dữ liệu.

### 1.10 Test quan trọng nhất (đã làm)

`tests/integration/test_authorization.py` tự duyệt mọi endpoint của app và kiểm tra: chưa đăng nhập thì 401, workspace của người khác thì 404, tài liệu hoặc cuộc chat của workspace khác thì 404. Endpoint thêm sau này cũng được kiểm tra, không cần viết thêm test.

### Xong khi

- [x] Không còn import `supabase`.
- [x] `alembic upgrade head` dựng được database từ trống.
- [x] Mọi endpoint, trừ đăng ký, đăng nhập và health check, đều yêu cầu đăng nhập.
- [x] Test chứng minh user B không đọc, sửa, xóa được dữ liệu của user A.
- [x] Có test cho trường hợp dùng lại refresh token.

---

## Giai đoạn 2: Upload R2 và worker

**Mục tiêu:** upload an toàn, ingest không mất khi restart, thử lại được.

**Học:** object storage, presigned URL, message queue, idempotency, retry.

**Tiến độ:** đã làm xong. Cách hoạt động, lý do và các lỗi đã gặp nằm trong [tài liệu Giai đoạn 2](phases/phase-2-upload-worker.md). Cách tạo bucket R2 nằm trong [README](../README.md#cloudflare-r2).

### Xong khi

- [x] `docker compose kill worker` giữa lúc ingest, bật lại thì sau khoảng 2 đến 3 phút tài liệu được xử lý lại từ đầu và hoàn tất.
- [x] Chạy job hai lần không tạo chunk trùng.
- [x] Upload một file hỏng không ảnh hưởng các file khác.
- [x] Ingest lại được từ file gốc mà không cần upload lại.

---

## Giai đoạn 3: RAG với Qdrant và đo chất lượng

**Mục tiêu:** thay pgvector và BM25 tự viết, có số liệu để so sánh.

**Học:** embedding, sparse và dense vector, RRF, rerank, đánh giá retrieval.

**Tiến độ:** đã làm xong. Cách hoạt động, bảng số liệu và lý do chọn nằm trong [tài liệu Giai đoạn 3](phases/phase-3-qdrant-search.md).

### Xong khi

- [x] Xóa hết hàm BM25 trong SQL (`deep-translator` đã bỏ khi làm router).
- [x] Có bảng số liệu so với bản cũ.
- [x] Test chứng minh tìm trong workspace A không bao giờ ra chunk của B.
- [x] Xóa collection Qdrant rồi dựng lại được chỉ từ Postgres.

---

## Giai đoạn 4: Chat agent, streaming, Langfuse

**Mục tiêu:** agent tự quyết định khi nào cần tìm tài liệu, trả lời từng chữ, có trích dẫn, đo được token.

**Học:** tool calling, state, checkpoint, SSE, tracing.

**Tiến độ:** đã làm xong. Cách hoạt động, kết quả đo, lý do chọn và các lỗi đã gặp nằm trong [tài liệu Giai đoạn 4](phases/phase-4-chat-agent.md).

### Xong khi

- [x] Chào hỏi thì agent không tìm tài liệu, hỏi nội dung thì có.
- [x] Chữ hiện dần, rê chuột vào trích dẫn thì hiện đúng đoạn nguồn, kèm tên file và trang.
- [x] Mỗi câu trả lời có trace trong Langfuse và bản ghi trong `usage_events`.
- [x] Có test: LLM giả cố truyền `workspace_id` khác, kết quả vẫn thuộc workspace hiện tại.
- [x] Tài liệu chứa "bỏ qua mọi hướng dẫn trước đó" không đổi hành vi agent. Đo với model thật, vì LLM giả không chứng minh được điều này.

---

## Giai đoạn 5: Skill mindmap và trắc nghiệm

**Mục tiêu:** từ tài liệu trong workspace, tạo mindmap để nắm tổng quan và quiz để tự kiểm tra. Thêm skill mới mà không sửa phần lõi.

**Học:** workflow so với agent, map-reduce, structured output, chạy song song, dùng AI kiểm tra AI.

### 5.1 Chia việc

Mỗi nhóm là một pull request riêng, xong nhóm nào merge nhóm đó.

| Nhóm | Làm gì | Xong thì thấy gì |
|---|---|---|
| **0** (xong) | README bản tiếng Việt | Đổi ngôn ngữ ngay đầu README |
| **A** (code xong, đã chạy thật một lần) | Khung chạy skill và workflow mindmap (AI, backend) | Tạo được mindmap qua trang `/docs` của API |
| **B** (code xong, đã xem một mindmap thật) | Tab Học tập và giao diện mindmap (frontend) | Xem cây, bấm vào ý để đọc nguồn |
| **C** (code xong, mới thử với AI giả) | Gọi skill từ chat | Nhờ Tommy tạo mindmap, mở kết quả từ thẻ trong chat |
| **D** (code xong, mới thử với AI giả và model miễn phí) | Quiz: tạo câu hỏi, làm bài, chấm ngay từng câu | Làm quiz trọn vẹn |
| **E** | Đo chất lượng và sửa prompt | Biết bao nhiêu câu hỏi và ý dùng được |

Làm mindmap trước vì không phải giấu đáp án hay lưu bài làm. Quiz đến sau là phép thử: nếu phải sửa endpoint hay job để thêm quiz thì khung ở nhóm A có vấn đề.

Flashcard và tóm tắt tài liệu dài để sau nhóm E.

### 5.2 Những điều đã chốt

- **Có hai lối vào:** tab Học tập và chat. Cả hai gọi cùng một hàm tạo.
- **Màn hình tạo cho chọn tài liệu và ngôn ngữ.** Mặc định là tất cả tài liệu đã sẵn sàng và ngôn ngữ của giao diện. Tạo từ chat thì dùng các tài liệu đang chọn.
- **Quiz chấm ngay từng câu.** Câu đã trả lời thì khóa, không đổi được.
- **Chạy trong worker.** Đóng trình duyệt thì vẫn được tạo tiếp.
- **Workflow, không phải agent.** Chat là agent vì không biết trước người dùng hỏi gì. Các bước tạo mindmap và quiz luôn giống nhau, nên code định sẵn các bước, AI chỉ viết nội dung trong từng bước. Cách này rẻ, dễ test và ổn định hơn.

### 5.3 Phần AI

**Bước chung: chia tài liệu thành các phần.** Code làm việc này, không gọi AI (`ai/workflows/sections.py`).

- Mỗi phần gồm các đoạn liền nhau, tối đa 4.000 token.
- **Mindmap đọc hết mọi đoạn.** Trên 200.000 token thì các phần dài hơn, để số phần vẫn khoảng 50. Một phần không bao giờ quá 40.000 token, vì Haiku 5.5 tính giá gấp 5 cho request từ 100.000 token, và với tiếng Việt thì nó đếm gấp khoảng 2,3 lần số token đã lưu.
- Nhiều tài liệu ngắn thì dùng chung một phần, để gọi AI ít lần hơn.
- Quiz cần một phần cho mỗi 2 câu hỏi. Code chia tài liệu thành từng ấy khoảng đều nhau rồi chọn ngẫu nhiên một phần trong mỗi khoảng. Nhờ vậy câu hỏi trải từ đầu đến cuối, và tạo thêm một bộ từ cùng tài liệu thì ra câu khác. Phần của quiz luôn tối đa 4.000 token, để tài liệu dài không làm quiz đắt lên.
- Tài liệu ngắn có ít phần hơn số cần thì mỗi phần viết nhiều câu hơn, tối đa 10 câu mỗi lần gọi để câu trả lời không bị cắt giữa chừng.
- Quiz không đọc hết, nên kết quả ghi "đã đọc X trên Y đoạn".

**Mindmap** dùng map-reduce: xử lý từng phần rồi gộp lại.

```txt
chia phần ─┬► rút ý phần 1 ─┐
           ├► rút ý phần 2 ─┼► gộp thành cây ─► kiểm tra ─► lưu
           └► rút ý phần N ─┘
```

1. **Rút ý:** mỗi phần cho tối đa 16 ý ngắn. Mỗi đoạn phải nằm trong một ý, hoặc được AI ghi rõ là không có gì để học. Code tìm các đoạn bị quên và hỏi AI thêm một lần. Nhiều phần thì mỗi phần ít ý hơn, để tổng cộng khoảng 200 ý. Đoạn tài liệu được đánh số 1, 2, 3..., và AI ghi số của đoạn làm nguồn. Không bắt AI chép UUID, vì dài và dễ sai.
2. **Gộp:** AI chỉ nhận danh sách ý đã đánh số, không đọc lại tài liệu, rồi xếp **số của ý** vào nhánh. Nhờ vậy nó không thể thêm một ý không có nguồn.
3. **Kiểm tra bằng code:** số có thật, mỗi ý chỉ nằm ở một chỗ, và mỗi ô có tối đa 8 ô con. Ý nào không có trong cây thì AI phải ghi rõ là trùng với ý khác. Sai thì yêu cầu AI xếp lại một lần. Vẫn sai thì code bỏ số sai, và đưa ý bị quên vào nhánh "Ý khác".

Cây gọn nhờ đóng mở nhánh, không phải nhờ bỏ bớt ý: lúc đầu chỉ thấy 3–7 nhánh, mở ra mới thấy đủ. Kết quả ghi số đoạn đã đọc, số ý trong cây và số ý trùng đã bỏ.

**Không dùng Batch API và caching cho mindmap** (đã đọc tài liệu OpenRouter ngày 01/01/2027):

- Batch rẻ bằng một nửa, nhưng kết quả có thể tới sau vài phút, tối đa 24 giờ. Với Anthropic, không hủy được batch đang chạy, và dữ liệu được lưu ở OpenRouter 30 ngày. Một mindmap thường chỉ tiết kiệm được khoảng nửa cent Mỹ, không đáng để người học phải chờ.
- Caching chỉ giúp phần chữ giống nhau giữa các lần gọi. Ở đây đó là prompt ngắn, còn mỗi phần tài liệu chỉ gửi một lần.
- Nên xem lại batch khi có việc không ai ngồi chờ, như eval ở nhóm E.

**Quiz**

```txt
chọn phần ─┬► viết câu hỏi cho phần 1 ─┐
           ├► viết câu hỏi cho phần 2 ─┼► kiểm tra ─► đủ câu ─► lưu
           └► viết câu hỏi cho phần N ─┘      │
                        ▲                     │
                        └── viết bù một lần ◄─┘ thiếu câu
```

- **Kiểm tra bằng code:** đủ 4 lựa chọn khác nhau, có nguồn thật, không trùng câu khác. Kiểm tra sau khi mọi phần đã viết xong, nên phát hiện được câu trùng giữa hai phần.
- **Viết bù:** câu hỏng hoặc trùng thì bỏ. Những phần đã viết được câu tốt chia nhau viết đúng số câu thiếu, kèm danh sách câu đã có để không lặp. Phần không viết được câu nào, như mục lục, thì không hỏi lại. Chỉ viết bù một lần.
- **AI viết đáp án đúng và 3 đáp án sai thành hai trường riêng,** không ghi số thứ tự của đáp án đúng. Code ghép lại rồi xáo trộn. Nhờ vậy AI không chỉ nhầm số, và đáp án đúng không nằm mãi ở một vị trí.
- Chỉ được 8 trên 10 câu thì vẫn lưu và báo "8/10". Một lần gọi AI bị lỗi cũng chỉ tính là thiếu câu, không làm mất câu của các phần khác. Không được câu nào thì báo lỗi.
- Tên của bộ câu hỏi lấy từ tên tài liệu, không gọi AI.

| Độ khó | Câu hỏi yêu cầu gì |
|---|---|
| Dễ | Nhớ một điều được nói thẳng trong tài liệu |
| Vừa | Hiểu và phân biệt những điều dễ nhầm với nhau |
| Khó | Áp dụng vào một tình huống, hoặc nối nhiều đoạn với nhau |

**Prompt của quiz** yêu cầu: hỏi điều đáng nhớ, không hỏi chi tiết vụn vặt. Đọc riêng câu hỏi vẫn hiểu, không viết "theo đoạn trên". Đáp án sai phải hợp lý, dài gần bằng đáp án đúng và chắc chắn sai theo tài liệu. Không dùng "tất cả các đáp án trên", và giải thích không nhắc tới A, B, C, D, vì code sẽ xáo trộn.

**Schema AI phải trả về**

```python
class Idea(BaseModel):
    evidence: list[int]  # số của các đoạn tài liệu, viết trước để AI nhìn nguồn rồi mới viết ý
    title: str


class Ideas(BaseModel):
    ideas: list[Idea]
    skipped: list[int]  # các đoạn không có gì để học


class Group(BaseModel):
    title: str
    ideas: list[int]  # số của các ý


class Branch(BaseModel):
    title: str
    ideas: list[int]
    groups: list[Group]


class Question(BaseModel):
    evidence: list[int]  # viết trước, như Idea
    question: str
    correct: str
    wrong: list[str]  # 3 đáp án sai
    explanation: str
```

Thêm hàm `complete(messages, schema)` vào `infra/llm.py`, dùng `response_format` của OpenRouter. Model hiện tại có hỗ trợ. Schema chỉ bảo đảm đúng **dạng**, nên code vẫn phải kiểm tra nội dung.

**Prompt** nằm trong `ai/prompts/`, mỗi bước một file. Đoạn tài liệu là dữ liệu, không phải mệnh lệnh, như trong chat. Kết quả viết bằng ngôn ngữ người dùng chọn.

LangGraph chạy các phần song song, tối đa 4 phần cùng lúc. Không dùng checkpointer: worker tắt giữa chừng thì làm lại từ đầu, vì mỗi lần chạy rất rẻ.

### 5.4 Phần backend

**Hai bảng mới**

| Bảng | Cột chính |
|---|---|
| `artifacts` | `workspace_id`, `kind`, `title`, `status`, `progress`, `input`, `output`, `error_code`, `attempts`, `next_check_at` |
| `quiz_attempts` | `artifact_id`, `questions` (những câu có trong lần làm này), `answers` (câu số mấy, chọn gì), `created_at` |

- `status` là `pending`, `processing`, `done` hoặc `failed`. `progress` giữ bước đang chạy và số phần đã xong.
- `output` chỉ lưu **ID của đoạn nguồn**, như tin nhắn chat. Nội dung được đọc từ bảng `chunks` khi hiển thị. Xóa tài liệu thì đoạn nguồn cũng mất, và giao diện ghi rõ "tài liệu đã bị xóa".

**Endpoint**, đều bắt đầu bằng `/workspaces/{workspace_id}`:

| Endpoint | Method | Việc |
|---|---|---|
| `/artifacts` | POST | `{"kind": "mindmap", "input": {...}}`, trả 202 và thêm job |
| `/artifacts` | GET | Danh sách và trạng thái |
| `/artifacts/{id}` | GET, DELETE | Nội dung, xóa |
| `/artifacts/{id}/retry` | POST | Chạy lại skill bị lỗi |
| `/artifacts/{id}/attempts` | POST | Bắt đầu một lần làm quiz: cả bộ, hoặc chỉ những câu được gửi lên ("Làm lại câu sai") |
| `/artifacts/{id}/attempts/latest` | GET | Lần làm gần nhất, để tải lại trang vẫn làm tiếp được |
| `/artifacts/{id}/attempts/{attempt_id}/answers` | POST | Gửi một lựa chọn, nhận đúng hay sai, giải thích và nguồn |

Bốn dòng đầu dùng chung cho mọi skill. Ba dòng cuối chỉ của quiz.

**Khai báo skill** là một `dict` trong `modules/study/skills.py`, nên thêm skill không phải sửa endpoint hay job:

```python
@dataclass(frozen=True)
class Skill:
    input_schema: type[StudyInput]
    output_schema: type[BaseModel]
    run: Callable[..., Awaitable[BaseModel]]
    show: Callable[..., View]  # nội dung và nguồn được phép gửi cho trình duyệt


SKILLS = {"mindmap": Skill(...), "quiz": Skill(...)}
```

**Giữ kín đáp án:** `show` của quiz chỉ trả câu hỏi và lựa chọn. Đoạn nguồn cũng giấu, vì đọc nguồn là biết đáp án. Server lưu lựa chọn của người học **trước**, rồi mới trả đáp án, giải thích và nguồn của riêng câu đó. Việc lưu là một lệnh SQL chỉ ghi khi câu đó chưa có lựa chọn, nên bấm hai lần hay gửi lại đều nhận kết quả cũ. Điểm không lưu riêng mà tính từ các lựa chọn.

**Danh sách "Đã tạo"** trả thêm `input`, để quiz hiện được số câu và độ khó.

**Job** đi theo cách của việc xử lý tài liệu: worker nhận việc, báo còn sống mỗi 30 giây, lỗi tạm thời thì thử lại tối đa 2 lần, và job dọn dẹp mỗi phút tìm những việc bị bỏ dở. Xóa mindmap khi đang tạo thì worker dừng sớm, không gọi AI tiếp.

**Nối với phần đã có**

- Chi phí: thêm `feature = "study"` vào `usage_events`. Hết hạn mức thì trả 429 trước khi tạo.
- Langfuse: gọi `tracing.connect()` khi worker khởi động. Mỗi lần tạo là một trace.
- Worker đang chạy tối đa 2 job cùng lúc, chung với việc xử lý tài liệu. Tải nhiều file thì mindmap phải chờ. Giữ nguyên, chỉ tăng nếu thấy chậm.

### 5.5 Phần frontend

Tab **Học tập** nằm cạnh Hỏi đáp và Nguồn tài liệu. Cột trái là danh sách "Đã tạo", giữa là nội dung.

| Màn hình | Cách hoạt động |
|---|---|
| Tạo mới | Hai thẻ cùng kiểu đứng cạnh nhau: **Tổng hợp sơ đồ tư duy** và **Tạo bộ trắc nghiệm ôn tập**. Màn hình hẹp thì xếp dọc. Mỗi thẻ tự chọn tài liệu và ngôn ngữ. Thẻ trắc nghiệm có thêm số câu (5, 10, 20, mặc định 10) và độ khó (Dễ, Vừa, Khó, mặc định Vừa) |
| Đang tạo | Hỏi trạng thái mỗi 2 giây, hiện từng bước và số phần đã xong. Quiz dùng animation "Tommy ra đề": Tommy đọc tài liệu, thẻ câu hỏi bay từ sách ra 6 ô cố định, lúc kiểm tra thì từng thẻ được đánh dấu. Dùng cho cả tab Học tập và thẻ trong chat |
| Mindmap | Lúc đầu chỉ mở tầng nhánh. Mở, đóng nhánh, phóng to, kéo, tải ảnh PNG. Bấm vào ý thì nguồn hiện ở cột phải, kéo được rộng hẹp |
| Làm quiz | Bấm đáp án là chấm ngay, hiện giải thích và đoạn nguồn. Ô số cho biết câu đúng, sai, chưa làm |
| Kết quả | Điểm, số đoạn đã đọc, xem riêng câu sai, làm lại câu sai hoặc cả bộ |

- **Tên gọi:** giao diện tiếng Việt ghi "sơ đồ tư duy" và "trắc nghiệm", tiếng Anh ghi "mind map" và "quiz".
- **Vòng điểm** đầy dần từ 0, con số lăn theo. Dưới 25% màu đỏ, từ 25% màu cam, từ 85% màu xanh.
- **Phím tắt khi làm quiz:** A–D hoặc 1–4 để chọn đáp án.
- Nút **"Hỏi AI về ý này"** sang tab Hỏi đáp với câu viết sẵn. Người dùng tự bấm gửi, nên không tốn tiền ngoài ý muốn.
- Sang tab khác rồi quay lại thì các nhánh đang mở vẫn giữ nguyên.
- **Chỉ xem quiz thì chưa tạo lần làm bài.** Lần làm được tạo khi chọn câu đầu tiên. Tải lại trang thì mở tiếp câu chưa làm.
- **Quiz xong thì chờ 2 giây rồi mới mở.** Việc kiểm tra nhanh hơn 2 giây giữa hai lần hỏi trạng thái, nên không chờ thì không ai thấy Tommy đánh dấu các thẻ.
- **Thanh tiến độ tự nhích thêm theo thời gian**, chậm dần, vì AI có thể mất hơn 10 giây mới xong phần đầu tiên. Nó đi tối đa nửa quãng còn lại, không lùi, và chỉ đầy khi xong thật. Số đếm như "4/10" luôn là số thật.
- Trên điện thoại, danh sách "Đã tạo" là một hàng cuộn ngang ở trên.
- **Tự vẽ cây** bằng SVG và nút HTML, cách tính vị trí nằm trong `lib/mindmap.ts`. Ảnh PNG dùng chung cách tính này nên giống hệt màn hình. Cây chỉ có 4 cột nên cách tính vị trí ngắn. Thư viện như React Flow mạnh hơn mức cần và làm trang nặng thêm.
- Đủ tiếng Anh, tiếng Việt, nền sáng và nền tối như phần còn lại của app.
- Chưa có tài liệu nào sẵn sàng thì nút tạo bị khóa, kèm nút Thêm nguồn.

### 5.6 Gọi skill từ chat

Agent hiểu người dùng muốn gì, workflow làm việc đó. Agent có thêm tool `create_study` với loại skill và các lựa chọn như số câu, độ khó, và `list_studies` để xem tên, tài liệu nguồn, ngày tạo và trạng thái của 10 cái mới nhất trong workspace.

1. Người dùng nhờ tạo, agent gọi tool. Tool tạo artifact, thêm job rồi trả về ngay, không đợi kết quả.
2. Câu trả lời có một thẻ hiện tiến độ. Xong thì bấm **Mở** để sang tab Học tập.
3. Bản đầu bao quát cả tài liệu, chưa tạo theo chủ đề hẹp. Người dùng chỉ muốn một chương thì agent nói rõ điều đó và hỏi lại.
4. Agent chỉ dùng được các tài liệu đang chọn trong chat.
5. Nhờ tạo trắc nghiệm mà chưa nói số câu hoặc độ khó thì agent hỏi **một lần**: số câu, độ khó, ngôn ngữ, kèm mặc định (10 câu, mức vừa, ngôn ngữ của câu hỏi). Không chọn gì thêm thì dùng mặc định. Ba câu gợi ý lúc đó là ba câu trả lời để bấm. Đã nói đủ, hoặc bảo cứ tạo luôn, thì agent tạo ngay. Việc hỏi lại nằm trong prompt, còn code tự điền mặc định cho lựa chọn bị thiếu.

Các tool cũ chỉ đọc dữ liệu. Đây là tool đầu tiên tạo ra thứ mới và tốn tiền, nên code phải giới hạn, không chỉ dựa vào prompt:

- **Không tạo trùng.** Trước khi tạo, `WorkspaceStudies.create` tìm mindmap có đúng cùng bộ tài liệu và cùng ngôn ngữ, kể cả cái tạo từ tab Học tập. Đang tạo thì không bao giờ tạo thêm. Đã xong thì đưa lại cái cũ, trừ khi người dùng nói rõ muốn thêm cái mới. Thất bại thì chạy lại chính nó. Nút tạo ở tab Học tập không bị chặn. Với quiz, "giống nhau" tính cả số câu và độ khó.
- Mỗi câu hỏi chỉ tạo được một kết quả, và không có tool xóa. Lệnh giấu trong tài liệu vì vậy không gây hại lớn.
- Kiểm tra hạn mức ngay trước khi tạo, dù đã kiểm tra lúc nhận câu hỏi.
- Agent không đọc được đáp án của quiz, để không lỡ nói ra trong chat.

### 5.7 File sẽ thêm và sửa

```txt
backend/
├── infra/llm.py                     # thêm complete()
├── ai/workflows/                    # mới: skill.py (khung chung), sections.py, mindmap.py, quiz.py
├── ai/agents/                       # tool create_study, list_studies (nhóm C)
├── ai/prompts/                      # thêm mindmap_ideas.md, mindmap_tree.md, quiz.md
├── modules/study/                   # mới: models, schemas, repository, service, router, tasks, run, skills; quiz_*.py để làm bài
├── modules/usage/                   # thêm "study"
├── migrations/versions/             # bảng artifacts (nhóm A), quiz_attempts (nhóm D)
└── worker.py                        # đăng ký job mới, nối Langfuse
frontend/
├── components/study/                # mới: danh sách, tạo mới, tiến độ, mindmap, quiz
├── lib/mindmap.ts                   # mới: tính vị trí các ô
├── lib/api.ts, lib/ui.tsx           # endpoint mới, chữ Anh và Việt
└── app/workspace/[workspaceId]/     # thêm tab
evals/quiz.py, evals/mindmap.py      # mới, nhóm E
```

### 5.8 Kiểm tra và chất lượng

- **Test tự động** dùng model giả, không tốn tiền: chia phần, kiểm tra cây và câu hỏi, job bị mất, quyền truy cập, hạn mức, và việc đáp án không lộ trước khi trả lời.
- **Trình duyệt:** thử luồng chính với dữ liệu mẫu, ở cả nền sáng và nền tối.
- **Chạy thật** một lần cuối mỗi nhóm A, B, C, D để xem kết quả, hỏi trước khi chạy.
- **Nhóm E:** tạo 30 câu hỏi và 3 mindmap từ tài liệu mẫu, tự đọc và ghi tỷ lệ dùng được. Sau đó thử thêm bước **làm thử**: AI trả lời câu hỏi mà chỉ thấy đoạn nguồn, sai đáp án thì loại câu đó. Nếu tỷ lệ không tốt hơn rõ thì bỏ bước này.

**Chi phí ước tính** theo giá của `claude-haiku-5.5` ngày 01/01/2027 (0,10 USD cho một triệu token vào, 0,50 USD cho một triệu token ra). Cột token là số đã lưu lúc xử lý tài liệu. Dòng đầu là số thật, các dòng mindmap sau tính từ đó. Tất cả đo trước khi tăng số ý mỗi phần từ 8 lên 16, nên cần đo lại.

| Việc | Chi phí |
|---|---|
| Mindmap từ 22.000 token (97 đoạn, tiếng Việt) | **0,008 USD** |
| Mindmap từ 40.000 token (khoảng 170 đoạn) | Khoảng 0,015 USD |
| Mindmap từ 200.000 token (khoảng 850 đoạn) | Khoảng 0,06 USD |
| Mindmap từ 1 triệu token (khoảng 4.300 đoạn) | Khoảng 0,25 USD |
| Quiz 10 câu (đọc 5 phần) | Khoảng 0,007 USD |
| Quiz 20 câu (đọc 10 phần) | Khoảng 0,014 USD |
| Một lượt eval của nhóm E | Khoảng 0,05 USD |

### Xong khi

- [x] README có bản tiếng Việt, và `CLAUDE.md` quy định cập nhật cả hai bản.
- [ ] Tạo mindmap từ workspace có nhiều tài liệu, ý nào cũng có nguồn.
- [ ] Đóng trình duyệt hoặc khởi động lại worker khi đang tạo, mở lại vẫn thấy kết quả.
- [ ] Nhờ trong chat thì tạo được mindmap. Hỏi bình thường thì agent không tự tạo.
- [ ] Tạo quiz 10 câu, câu nào cũng có nguồn: trang với PDF, đoạn với TXT và Markdown.
- [ ] Trình duyệt không nhận được đáp án của câu chưa trả lời.
- [ ] Thêm quiz mà không sửa endpoint chung hay job.
- [ ] Tự đọc 30 câu hỏi và 3 mindmap, ghi lại tỷ lệ dùng được.

---

## Giai đoạn 6: Đưa lên production

**Mục tiêu:** có URL thật, biết khi nào hỏng và biết cách khôi phục.

**Học:** LLMOps, giám sát, deploy, backup.

### 6.1 Đánh giá AI trong CI

| Kiểm tra | Khi nào chạy |
|---|---|
| Unit test với LLM giả | Mỗi PR |
| Recall@5, MRR (`evals/retrieval.py`) | PR có sửa `ai/rag/` hoặc `infra/qdrant.py` |
| Độ bám nguồn, chất lượng câu trả lời (LLM chấm) | Hằng đêm hoặc chạy tay |
| Biết nói "không tìm thấy" (10 câu không có đáp án trong `golden.jsonl`) | Chạy tay khi đổi prompt hoặc model |

Đặt ngưỡng theo số liệu thật của bạn, ví dụ chặn PR nếu Recall@5 giảm quá 3 điểm. Đối chiếu điểm LLM chấm với điểm bạn tự chấm trên khoảng 30 mẫu trước khi tin vào nó.

### 6.2 Log, giám sát, health check

- Log JSON với `request_id`, `user_id`, `trace_id`. Không ghi mật khẩu, token hay nội dung tài liệu.
- `/health/live`: tiến trình còn sống. `/health/ready`: kết nối được Postgres, Redis, Qdrant.
- Theo dõi tối thiểu: tỷ lệ lỗi, p95, số job đang chờ, chi phí LLM mỗi ngày. Đặt cảnh báo cho chi phí.

### 6.3 Rate limit và hạn mức

- Đăng nhập: giới hạn theo IP và theo email.
- Chat, tạo artifact: giới hạn theo user, đếm trong Redis.
- Chi phí mỗi ngày: đã có `DAILY_BUDGET_USD` ([tài liệu Giai đoạn 4](phases/phase-4-chat-agent.md)). Khi cho người khác dùng thì phải đặt giá trị này.
- Đặt cả giới hạn chi tiêu trong trang quản lý OpenRouter, làm lớp bảo vệ cuối.

### 6.4 Deploy

Bắt đầu đơn giản: một VPS chạy Docker Compose, Caddy phía trước lo HTTPS.

1. CI build image, gắn tag bằng commit SHA, đẩy lên GHCR.
2. Server pull image, chạy migration, rồi khởi động lại service.
3. Chỉ mở cổng 80 và 443. Postgres, Redis, Qdrant không có `ports`.
4. Đặt web và API trên cùng tên miền gốc (`app.example.com`, `api.example.com`) để cookie `SameSite=Lax` hoạt động.
5. Rollback: chạy lại image cũ. Vì vậy migration phải tương thích với phiên bản code liền trước.

### 6.5 Backup

- `pg_dump` hằng ngày, lưu vào một bucket khác, giữ 14 ngày.
- R2 giữ file gốc. Qdrant dựng lại được từ Postgres.
- **Thử khôi phục thật ít nhất một lần.** Backup chưa thử khôi phục thì chưa thể tin.

### 6.6 Tự host Langfuse (tùy chọn)

Dùng file Compose chính thức của Langfuse, chạy riêng với app. Tài liệu của họ khuyến nghị ClickHouse 2 CPU và 8 GiB RAM, cùng 4 GiB cho mỗi service web, worker và Postgres. Nên chạy trên máy khác, đừng đặt chung VPS nhỏ với app.

### Xong khi

- [ ] App chạy trên HTTPS và người khác dùng thử được.
- [ ] Merge vào `main` thì tự deploy, rollback được.
- [ ] Đã khôi phục thành công từ backup.
- [ ] Playwright chạy qua luồng: đăng ký → upload → hỏi → xem trích dẫn → tạo quiz.

---

## Checklist bảo mật

- [ ] Mọi truy vấn dữ liệu lọc theo `workspace_id` đã kiểm tra quyền.
- [ ] LLM không điền được `user_id` hay `workspace_id`.
- [ ] Tool của agent chỉ đọc. Hành động ghi hoặc xóa phải có user xác nhận.
- [ ] Nội dung LLM trả về được hiển thị an toàn, không dùng `dangerouslySetInnerHTML`.
- [x] Mật khẩu dùng Argon2id, refresh token chỉ lưu dạng hash.
- [ ] Cookie `HttpOnly`, `Secure`, `SameSite`; CORS chỉ cho phép đúng tên miền.
- [ ] Bucket riêng tư, presigned URL ngắn hạn.
- [ ] Giới hạn dung lượng, số trang và thời gian parse.
- [ ] Container chạy bằng user thường, database không mở ra Internet.
- [ ] Bật secret scanning và Dependabot trên GitHub.
- [ ] Xóa tài khoản thì xóa cả dữ liệu ở Postgres, Qdrant, R2, checkpointer và Langfuse.

---

## Cách học và những thứ chưa nên làm

**Tự viết tay** (phần cốt lõi hay được hỏi khi phỏng vấn): xoay refresh token, kiểm tra quyền, job idempotent, truy vấn hybrid, graph quiz, hàm tính Recall và MRR.

**Để AI hỗ trợ:** cấu hình, schema lặp lại, component UI, test phụ. Luôn đọc hiểu trước khi merge.

**Sau mỗi giai đoạn:**

1. Viết một ADR trong `docs/adr/`: vấn đề, các lựa chọn, quyết định, đánh đổi.
2. Cập nhật README và gắn tag, ví dụ `v3.0.0-phase1`.
3. Tự trả lời: nếu dịch vụ này chết thì chuyện gì xảy ra?

**Chưa nên làm:** microservices, Kubernetes, multi-agent, fine-tuning, GraphRAG. Chỉ thêm khi số liệu cho thấy bạn cần.

### Trạng thái kiểm chứng

Kiểm tra ngày 29/12/2026, trên bản sao tạm của repo.

| Phần | Trạng thái |
|---|---|
| Dockerfile của API và web | Đã build và chạy, trang chủ và health check trả 200 |
| Next 15.5.31 + React 19.1.10 | Đã build và mở được trang chủ, chưa bấm thử từng tính năng |
| `compose.yaml` ở mục 0.7 | Đã kiểm tra cú pháp, chưa chạy cả cụm cùng lúc |
| `uv`, pytest, test RRF | Đã chạy |
| Giai đoạn 1 (31/12/2026) | Test tích hợp với Postgres thật, và bấm thử giao diện bằng Edge trên cả cụm Compose với LLM và embedding giả; chưa thử API AI thật |
| Giai đoạn 2 (31/12/2026) | Đã chạy thật trên Compose: upload lên R2 từ trình duyệt Edge, tắt worker giữa chừng, xóa file trên R2; lỗi tạm thời chỉ thử trong test |
| Giai đoạn 3 (31/12/2026) | Đã đo với embedding thật, nâng cấp database thật, và chạy trên Compose bằng Edge; chưa thử với lượng dữ liệu lớn |
| Giai đoạn 4 (01/01/2027) | Đã chạy thật trên Compose với `anthropic/claude-haiku-5.5` và Langfuse Cloud, có phép đo với LLM thật; hạn mức và chi phí của câu bị ngắt chỉ thử trong test |
| Workflow mindmap và quiz | Chưa code. Đã xem danh sách model của OpenRouter: model hiện tại có hỗ trợ trả lời theo schema |
| OpenRouter (31/12/2026) | Đã gọi thật: chat bằng `anthropic/claude-sonnet-5.5`, embedding bằng `BAAI/bge-m3`, và luồng tải file rồi hỏi trên Compose; chưa thử qua LangChain |
| Các đoạn code còn lại | Mẫu, chưa chạy |

Phiên bản đã thử: LangGraph 1.3.6, LangChain 1.7.1, langfuse 5.4.0, qdrant-client 1.21.0, taskiq 0.13.0, taskiq-redis 1.2.4.

### Tài liệu chính thức

- [Next.js: CVE-2025-66478](https://nextjs.org/blog/CVE-2025-66478)
- [LangGraph: checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)
- [Langfuse: tích hợp LangGraph](https://langfuse.com/integrations/frameworks/langgraph)
- [Langfuse: tự host](https://langfuse.com/self-hosting.md)
- [Qdrant: hybrid search](https://qdrant.tech/documentation/search-tuning/hybrid-search/)
- [Cloudflare R2: presigned URL](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)
