<div align="center">

<img src="frontend/public/citemate.png" alt="CiteMate logo" width="120">

# CiteMate

**Hỏi để hiểu, hiểu để nhớ.**

Người bạn đồng hành học tập cùng tài liệu của chính bạn, lấy cảm hứng từ NotebookLM.<br>Đặt câu hỏi, đối chiếu từng câu trả lời với nguồn, rồi ôn lại bằng sơ đồ tư duy và trắc nghiệm.

[![CI](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HuyNguyenTheDev/local_notebooklm/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-3.0.0-4a3fc7)](#trạng-thái-dự-án)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

[Tính năng](#tính-năng) · [Bắt đầu nhanh](#bắt-đầu-nhanh) · [Cách hoạt động](#cách-hoạt-động) · [Cấu hình](#cấu-hình) · [Phát triển](#phát-triển) · [Xử lý lỗi](#xử-lý-lỗi)

[English](README.md) · **Tiếng Việt**

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-vi-dark.webp">
  <img src="docs/images/chat-vi.webp" alt="Câu trả lời có đánh số nguồn, và đoạn tài liệu của một nguồn">
</picture>

## Tính năng

- **Câu trả lời kiểm tra được.** Mỗi ý lấy từ tài liệu có một số nhỏ ở cuối câu. Rê chuột vào số đó để đọc đoạn gốc, kèm tên file và số trang.
- **Sơ đồ tư duy.** Biến tài liệu thành một cây ý. Bấm vào ý nào cũng xem được nguồn của ý đó.
- **Trắc nghiệm.** 5, 10 hoặc 20 câu, từ dễ đến khó, chấm ngay từng câu kèm giải thích và đoạn gốc.
- **Trợ lý Tommy.** Tự quyết định trả lời ngay, tìm kiếm, đọc cả tài liệu hay tạo nội dung, và cho bạn xem từng bước.
- **Có trí nhớ.** Tommy nhớ các đoạn vừa tìm được, nên câu hỏi tiếp theo không phải tìm lại từ đầu.
- **Kiểm soát chi phí.** Xem số token và chi phí thật của mỗi lần chạy, và đặt hạn mức cho từng người dùng.

| Sơ đồ tư duy | Trắc nghiệm |
| :---: | :---: |
| ![Sơ đồ tư duy, với nguồn của một ý](docs/images/mindmap-vi.webp) | ![Một câu trắc nghiệm kèm giải thích và nguồn](docs/images/quiz-vi.webp) |
| **Không gian học tập** | **Mức dùng và chi phí** |
| ![Trang chủ với bốn không gian học tập](docs/images/home-vi.webp) | ![Token và chi phí theo ngày, công việc và model](docs/images/usage-vi.webp) |

<p align="center"><sub>Mọi ảnh đều dùng dữ liệu mẫu.</sub></p>

<details>
<summary><b>Chi tiết và giới hạn</b></summary>

<br>

**Tài liệu**

- Nhận file PDF, TXT và Markdown, nhiều file cùng lúc, mỗi file tối đa 50 MB và 1.000 trang PDF. Bấm **Thêm nguồn**, hoặc kéo thả file vào khung Kho tri thức.
- Xem nội dung và từng đoạn kèm tên mục và số trang, đổi tên, xóa và thử lại file bị lỗi. File không đọc được sẽ hiện lý do, ví dụ có mật khẩu hoặc không có chữ.

**Hỏi đáp**

- Chọn tài liệu cho câu hỏi, hoặc tìm trong tất cả. Không chọn tài liệu nào thì Tommy trả lời bằng kiến thức chung.
- Hỏi một chi tiết, hoặc yêu cầu tóm tắt cả tài liệu. Tài liệu rất dài chỉ được đọc một phần, và câu trả lời nói rõ đã đọc đến đâu.
- Tìm cùng lúc theo nghĩa và theo từ chính xác. Năm kết quả đầu chứa [98% số trang đúng](docs/phases/phase-3-qdrant-search.md#kết-quả-đo) của 65 câu hỏi thử. Tắt **Hybrid** để chỉ tìm theo nghĩa.
- Mỗi câu trả lời gợi ý tối đa ba câu hỏi tiếp theo. Phiên chat được lưu kèm các bước và nguồn.

**Sơ đồ tư duy và trắc nghiệm**

- Tạo trong tab Học tập, hoặc nhờ Tommy ngay trong chat. Dùng mọi tài liệu hoặc chỉ vài tài liệu, bằng tiếng Việt hoặc tiếng Anh.
- Lưu sơ đồ tư duy thành ảnh PNG, hoặc hỏi Tommy về một ý trong đó.
- Câu trả lời trắc nghiệm được lưu nên có thể làm tiếp sau. Cuối bài, bạn làm lại riêng những câu sai.

**Tài khoản và chi phí**

- Mỗi người dùng chỉ thấy không gian học tập của mình.
- Trang chi phí hiện số token, chi phí, tốc độ và tỷ lệ thành công theo từng việc và từng model, xuất được CSV.
- Tùy chọn gửi trace lên [Langfuse](https://langfuse.com) để xem từng bước kèm thời gian, số token và chi phí.

**Giao diện:** tiếng Anh và tiếng Việt, nền sáng và nền tối.

</details>

## Bắt đầu nhanh

Bạn cần [Docker](https://docs.docker.com/get-started/get-docker/), một API key của [OpenRouter](https://openrouter.ai/settings/keys) và một bucket [Cloudflare R2](https://developers.cloudflare.com/r2/) riêng tư.

**1. Tải code**

```bash
git clone https://github.com/HuyNguyenTheDev/local_notebooklm.git
cd local_notebooklm
cp .env.example .env
```

**2. Điền `.env`:** `OPENROUTER_API_KEY` và các biến `R2_`. Sau đó [cho phép tải file lên bucket](#cloudflare-r2).

**3. Chạy toàn bộ**

```bash
docker compose up --build
```

**4. Mở <http://localhost:3000>**, tạo tài khoản và một không gian học tập (workspace), rồi bấm **Thêm nguồn** (Add Source). Khi file hiện `Sẵn sàng` (Indexed), bạn có thể hỏi về nó.

> [!IMPORTANT]
> Dùng `localhost`, không dùng `127.0.0.1`. Trình duyệt coi đó là hai trang khác nhau nên sẽ không gửi cookie đăng nhập.

## Cách hoạt động

![Trình duyệt gọi FastAPI, nơi agent LangGraph dùng PostgreSQL, Qdrant và OpenRouter. File đi lên Cloudflare R2, rồi worker xử lý ở chế độ nền](docs/images/architecture.webp)

- **Trả lời câu hỏi, đường màu tím.** Agent chạy bên trong API. Nó đọc và tìm trong tài liệu của bạn, hỏi model AI, rồi gửi dần câu trả lời về.
- **Xử lý ở chế độ nền, đường màu cam.** File đi thẳng lên Cloudflare R2. Một worker riêng xử lý file, tạo sơ đồ tư duy và trắc nghiệm, nên app không bị chậm.

Mọi thứ trong khung nét đứt chạy trên máy của bạn. Model AI, nơi lưu file và trace tùy chọn là các dịch vụ trên mạng.

<details>
<summary><b>Tommy trả lời một câu hỏi thế nào</b></summary>

<br>

```mermaid
flowchart LR
    S([câu hỏi]) --> R["nhớ lại<br/>các đoạn đã tìm"]
    R --> M["gọi model"]
    M -- "cần tài liệu" --> T["tìm, liệt kê hoặc đọc"]
    T -- "các đoạn" --> M
    M -- "xong" --> E([câu trả lời có nguồn])
```

</details>

<details>
<summary><b>File tải lên được xử lý thế nào</b></summary>

<br>

1. Trình duyệt xin API quyền tải file, và nhận một link có hạn 5 phút.
2. Trình duyệt gửi file lên R2 bằng link đó, rồi báo là đã tải xong.
3. API thêm một job vào Redis.
4. Worker tải file về, trích xuất chữ, chia thành đoạn và tạo embedding. Chữ được lưu trong PostgreSQL, vector được lưu trong Qdrant.

PostgreSQL giữ trạng thái của mọi tài liệu, còn Redis chỉ báo cho worker biết có việc. Nếu mất job hoặc worker bị tắt, một job dọn dẹp chạy mỗi phút sẽ tìm lại tài liệu đó và đưa vào hàng đợi.

</details>

<details>
<summary><b>Công nghệ</b></summary>

<br>

| Phần | Thư viện và công cụ |
| --- | --- |
| Frontend | Next.js `15.5.31`, React `19.1.10`, TypeScript `5.8.2`, Tailwind CSS `3.4.17` |
| API backend | FastAPI `0.116.1`, Uvicorn `0.35.0`, Pydantic `2.11.7` |
| Cơ sở dữ liệu | PostgreSQL 17, SQLAlchemy (bất đồng bộ), `asyncpg`, Alembic |
| Đăng nhập | Mật khẩu băm bằng Argon2id (`pwdlib`), access token JWT (`PyJWT`), refresh token xoay vòng trong cookie HttpOnly |
| Lưu file | Cloudflare R2, qua `boto3` |
| Job chạy nền | Redis, `taskiq` (worker và scheduler) |
| Đọc tài liệu | `pypdf`, bộ đọc TXT/Markdown, tùy chọn API đọc PDF bên ngoài |
| Chia đoạn | Code riêng, chia theo các mục của tài liệu |
| Agent chat | LangGraph, dùng checkpointer Postgres làm trí nhớ |
| Tìm kiếm | Qdrant: tìm theo vector, BM25, và gộp cả hai bằng reciprocal rank fusion |
| Model AI | [OpenRouter](https://openrouter.ai) cho chat và embedding |
| Theo dõi | [Langfuse](https://langfuse.com), tùy chọn |

</details>

<details>
<summary><b>Cấu trúc repo</b></summary>

<br>

```txt
local_notebooklm/
├── backend/
│   ├── main.py                  # Điểm khởi động của FastAPI
│   ├── core/                    # Cài đặt, kết nối cơ sở dữ liệu, mật khẩu và token
│   ├── modules/                 # Mỗi tính năng một thư mục: router, schema, model, truy vấn
│   │   ├── auth/                # Tài khoản và đăng nhập
│   │   ├── workspaces/          # Kèm kiểm tra quyền cho mọi thứ bên trong
│   │   ├── documents/           # Tải file lên, và các job xử lý file
│   │   ├── chat/
│   │   ├── study/               # Sơ đồ tư duy và trắc nghiệm: job tạo ra chúng, và các endpoint
│   │   └── usage/               # Token và chi phí của mỗi lần chạy AI, và hạn mức
│   ├── ai/
│   │   ├── agents/              # Agent chat: quyết định khi nào tìm trong tài liệu
│   │   ├── workflows/           # Các bước cố định để tạo sơ đồ tư duy hoặc trắc nghiệm từ tài liệu
│   │   ├── prompts/             # Chỉ dẫn cho model
│   │   └── rag/                 # Đọc file, chia đoạn, tìm kiếm, trích dẫn
│   ├── infra/                   # OpenRouter, Qdrant, trí nhớ của agent, trace, lưu file, hàng đợi
│   ├── migrations/              # Migration của Alembic
│   ├── models.py                # Import mọi bảng, cho worker và migration
│   ├── worker.py                # Điểm khởi động của worker và scheduler
│   ├── cli.py                   # Lệnh bảo trì
│   └── Dockerfile
├── frontend/
│   ├── app/                     # Các trang (Next.js App Router)
│   ├── components/              # Component giao diện
│   ├── lib/                     # Hàm gọi API và hàm phụ cho giao diện
│   ├── public/                  # Ảnh của frontend
│   ├── Dockerfile
│   └── package.json
├── tests/                       # Test của backend (pytest)
├── evals/                       # Đo chất lượng, gọi model AI thật
├── docs/
│   ├── IMPROVEMENT_GUIDE.md     # Lộ trình
│   ├── phases/                  # Cách hoạt động của từng giai đoạn đã xong
│   └── images/                  # Ảnh trong README
├── README.vi.md                 # Tài liệu này
├── CLAUDE.md                    # Quy định giữ tài liệu luôn đúng
├── compose.yaml                 # Container của toàn bộ hệ thống
├── compose.override.yaml        # Tự tải lại code khi phát triển
├── pyproject.toml, uv.lock      # Thư viện Python và cài đặt công cụ
└── .env.example                 # Mẫu cho .env
```

</details>

## Cấu hình

Mọi cài đặt nằm trong `.env` ở thư mục gốc, và [.env.example](.env.example) giải thích từng biến. Sửa xong thì chạy `docker compose up -d`.

| Biến | Dùng để |
| --- | --- |
| `POSTGRES_PASSWORD`, `JWT_SECRET` | Khởi động API. Giá trị trong `.env.example` chỉ dành cho máy cá nhân |
| `OPENROUTER_API_KEY` | Xử lý file và chat |
| `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | Tải file lên |
| `CHAT_MODEL`, `EMBED_MODEL` | Chọn model khác |
| `DAILY_BUDGET_USD` | Giới hạn số tiền AI mỗi người dùng được tiêu trong 24 giờ bất kỳ. Để trống thì không giới hạn |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Gửi trace của mỗi câu hỏi, sơ đồ tư duy và bộ trắc nghiệm lên Langfuse: tên bước, con số và ID, không có nội dung |
| `LANGFUSE_SEND_CONTENT` | Thêm câu hỏi, câu trả lời và đoạn tài liệu vào trace |

> [!WARNING]
> Khi `LANGFUSE_SEND_CONTENT=true`, nội dung vẫn nằm trên Langfuse kể cả sau khi bạn xóa ở đây. Hãy báo cho người dùng app trước khi bật.

Không bao giờ commit `.env`, `.env.local`, API key, mật khẩu cơ sở dữ liệu hoặc `JWT_SECRET`.

### Cloudflare R2

Tạo API token có quyền "Object Read & Write" chỉ cho bucket này. Trình duyệt tải file thẳng lên bucket, nên hãy thêm CORS policy sau trong phần cài đặt của bucket:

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
<summary><b>Dữ liệu và chỉ mục tìm kiếm</b></summary>

<br>

Docker Compose chạy PostgreSQL và Qdrant, áp dụng migration và tạo chỉ mục tìm kiếm trước khi API khởi động, nên bạn không phải cài gì bằng tay. Dữ liệu nằm trong hai volume `pg_data` và `qdrant_data`; lệnh `docker compose down -v` sẽ xóa chúng.

Qdrant chỉ giữ chỉ mục tìm kiếm, và chỉ mục này dựng lại được từ PostgreSQL bất cứ lúc nào. Hãy làm vậy sau khi đổi `EMBED_MODEL`; trong lúc đó vẫn tìm kiếm được:

```bash
docker compose exec worker python -m backend.cli reindex
```

</details>

## API

Khi app đang chạy, tài liệu thử trực tiếp nằm ở <http://localhost:8000/docs>. Mọi endpoint đều cần đăng nhập, trừ kiểm tra hoạt động, đăng ký, đăng nhập, gia hạn và đăng xuất. Workspace của người khác trả về 404.

<details>
<summary><b>Tất cả endpoint</b></summary>

<br>

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Kiểm tra API còn chạy |
| `/auth/register` | POST | Tạo tài khoản và đăng nhập |
| `/auth/login` | POST | Đăng nhập |
| `/auth/refresh` | POST | Gia hạn đăng nhập |
| `/auth/logout` | POST | Đăng xuất |
| `/auth/me` | GET | Người dùng hiện tại |
| `/usage?days=30` | GET | Token và chi phí của người dùng hiện tại: tổng, theo ngày, theo model |
| `/usage/runs?days=30&limit=10` | GET | Các lần chạy AI gần nhất |
| `/workspaces?q=...` | GET | Liệt kê hoặc tìm workspace của tôi |
| `/workspaces` | POST | Tạo workspace |
| `/workspaces/{workspace_id}` | GET, PATCH, DELETE | Xem, đổi tên hoặc xóa workspace |

Các đường dẫn sau bắt đầu bằng `/workspaces/{workspace_id}`:

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/documents` | GET | Liệt kê tài liệu |
| `/documents` | POST | Đăng ký file và nhận link để tải lên |
| `/documents/{document_id}/complete` | POST | Báo đã tải xong, bắt đầu xử lý |
| `/documents/{document_id}` | GET, PATCH, DELETE | Xem nội dung đã trích xuất, đổi tên, xóa |
| `/documents/{document_id}/chunks` | GET | Liệt kê các đoạn |
| `/documents/{document_id}/retry` | POST | Xử lý lại file bị lỗi |
| `/chat` | POST | Đặt câu hỏi; câu trả lời được gửi dần bằng server-sent events. Trả về HTTP 429 nếu đã hết hạn mức |
| `/chat/sessions` | GET | Liệt kê phiên chat |
| `/chat/sessions/{session_id}` | PATCH, DELETE | Đổi tên hoặc xóa phiên chat |
| `/chat/sessions/{session_id}/messages` | GET | Xem tin nhắn, kèm các bước và nguồn của mỗi câu trả lời |
| `/artifacts` | POST | Tạo sơ đồ tư duy hoặc trắc nghiệm chạy nền: `{"kind": "mindmap", "input": {"language": "vi"}}`. Dùng mọi tài liệu, trừ khi `input` có danh sách `document_ids`. Với `quiz`, `input` có thêm `question_count` (5, 10 hoặc 20) và `difficulty` (`easy`, `medium` hoặc `hard`). Trả về HTTP 429 nếu đã hết hạn mức |
| `/artifacts` | GET | Liệt kê sơ đồ tư duy và bộ trắc nghiệm, kèm trạng thái và tiến độ |
| `/artifacts/{artifact_id}` | GET, DELETE | Xem sơ đồ tư duy kèm nguồn hoặc bộ trắc nghiệm không kèm đáp án, hoặc xóa |
| `/artifacts/{artifact_id}/retry` | POST | Thử lại mục bị lỗi |
| `/artifacts/{artifact_id}/attempts` | POST | Bắt đầu làm trắc nghiệm: `{"questions": null}` là mọi câu, hoặc gửi danh sách số thứ tự, tính từ 0 |
| `/artifacts/{artifact_id}/attempts/latest` | GET | Lấy lần làm gần nhất, để làm tiếp |
| `/artifacts/{artifact_id}/attempts/{attempt_id}/answers` | POST | Trả lời một câu: `{"question": 0, "choice": 2}`. Trả về đáp án đúng, giải thích và nguồn. Lựa chọn đầu tiên được tính |

</details>

## Phát triển

Khi chạy `docker compose up`, thay đổi trong `backend/` và `frontend/` được áp dụng ngay khi lưu. Chạy `docker compose up -d` sau khi thêm migration, và thêm `--build` sau khi đổi thư viện hoặc file cấu hình của frontend. Để chạy bản production, dùng `docker compose -f compose.yaml up --build`.

<details>
<summary><b>Chạy code ngoài Docker</b></summary>

<br>

Cách này cần Node.js 20 LTS trở lên, npm và [uv](https://docs.astral.sh/uv/) (tự cài Python 3.12 nếu thiếu). PostgreSQL, Qdrant, Redis, worker và scheduler vẫn chạy trong Docker.

Chạy backend từ thư mục gốc của repo:

```bash
docker compose up -d --build worker scheduler   # chạy luôn các cơ sở dữ liệu và chuẩn bị sẵn
uv sync
uv run uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Tạo `frontend/.env.local`:

```env
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

Chạy frontend:

```bash
cd frontend
npm install
npm run dev
```

Để build frontend bản production, chạy `npm run build` rồi `npm start`.

</details>

<details>
<summary><b>Thay đổi cơ sở dữ liệu</b></summary>

<br>

Sau khi sửa model trong `backend/modules/*/models.py`, hãy tạo migration, đọc lại file vừa tạo, rồi áp dụng:

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

</details>

### Test

```bash
uv run ruff check backend tests evals
uv run pytest              # cần Docker: integration test tự chạy PostgreSQL và Qdrant riêng
uv run pytest tests/unit   # không cần Docker
```

<details>
<summary><b>Đo chất lượng bằng model AI thật</b></summary>

<br>

Các lệnh này gọi model AI thật nên tốn tiền. Trừ `routing` và `injection`, tất cả đều cần Docker.

| Lệnh | Đo điều gì | Chi phí |
| --- | --- | --- |
| `uv run python -m evals.routing` | Model có tìm, đọc cả tài liệu hay trả lời ngay đúng lúc không | Rất ít |
| `uv run python -m evals.retrieval` | Tìm kiếm ra đúng trang với tỷ lệ bao nhiêu | Ít hơn 1 cent nhiều |
| `uv run python -m evals.citations` | Câu trả lời có dẫn đúng trang không | Vài cent |
| `uv run python -m evals.injection` | Model có làm theo lệnh giấu trong tài liệu không. Hãy đọc các câu trả lời được in ra: nhắc tới lệnh đó thì được, làm theo thì không | Khoảng 1 cent |
| `uv run python -m evals.memory` | Trợ lý có dùng những gì đã nhớ, và tìm những gì chưa nhớ không | Khoảng 6 cent |

</details>

## Xử lý lỗi

| Vấn đề | Cách xử lý |
| --- | --- |
| API không khởi động | Chạy `docker compose logs migrate postgres qdrant`. Dòng "password authentication failed" nghĩa là `POSTGRES_PASSWORD` đã bị đổi sau khi volume của cơ sở dữ liệu được tạo |
| Đăng nhập xong lại về trang đăng nhập | Mở `http://localhost:3000`, không mở `127.0.0.1`. Với HTTP thường, `COOKIE_SECURE` phải là `false` |
| Cổng đã bị chiếm | Đổi `API_PORT`, `POSTGRES_PORT`, `REDIS_PORT` hoặc `QDRANT_PORT` trong `.env`. Sau khi đổi `API_PORT`, chạy `docker compose up --build` |
| Chat bị lỗi | Chạy `docker compose logs api`. HTTP 401: key OpenRouter sai hoặc đã bị xóa. 402: tài khoản cần nạp thêm tiền. 404: `CHAT_MODEL` không tồn tại |
| Trình duyệt không tải được file lên | Kiểm tra [CORS policy](#cloudflare-r2) của bucket. Nếu không kết nối được nơi lưu file, kiểm tra các biến `R2_` và chạy `docker compose logs api` |
| File đứng mãi ở `pending` | Dùng `docker compose ps` để xem worker có chạy không, rồi chạy `docker compose logs worker` |
| File bị `failed`, hoặc không tìm kiếm được trong tài liệu | Xem log của `worker` và `api`, và kiểm tra `EMBED_MODEL`. Model phải trả về vector 1024 chiều, đúng kích thước của chỉ mục |
| PDF không có chữ | Dùng PDF có lớp chữ, hoặc đặt `PDF_PARSE_API_URL` trỏ tới dịch vụ đọc PDF có OCR |

## Trạng thái dự án

Phiên bản `3.0.0`. Dự án được phát triển theo từng giai đoạn, vừa làm vừa học. Kế hoạch đầy đủ nằm trong [lộ trình](docs/IMPROVEMENT_GUIDE.md).

| Giai đoạn | Kết quả | Trạng thái |
| --- | --- | --- |
| 0 | Docker, test và CI | Xong |
| 1 | Tài khoản và phân quyền | Xong |
| 2 | [Tải file và worker chạy nền](docs/phases/phase-2-upload-worker.md) | Xong |
| 3 | [Tìm kiếm có số đo chất lượng](docs/phases/phase-3-qdrant-search.md) | Xong |
| 4 | [Agent chat có nguồn](docs/phases/phase-4-chat-agent.md) | Xong |
| 5 | Sơ đồ tư duy và trắc nghiệm | Đã chạy, chưa đo chất lượng |
| 6 | Production | Chưa bắt đầu |

> [!CAUTION]
> App dành cho việc phát triển trên máy cá nhân và học tập. Trước khi đưa lên production, hãy tạo `JWT_SECRET` mới, chạy qua HTTPS với `COOKIE_SECURE=true`, và thêm giới hạn số request (nhất là khi đăng nhập), xác minh email, đặt lại mật khẩu, giám sát, sao lưu và đổi khóa định kỳ.
