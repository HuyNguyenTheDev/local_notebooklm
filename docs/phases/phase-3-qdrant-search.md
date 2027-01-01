# Giai đoạn 3: Tìm kiếm bằng Qdrant và đo chất lượng

Trước đây Postgres vừa lưu dữ liệu vừa tìm kiếm, và không có số liệu nào cho biết tìm có đúng không. Giờ Qdrant lo toàn bộ việc tìm kiếm, Postgres chỉ giữ dữ liệu quan hệ, và có bộ câu hỏi mẫu để chấm điểm. Hoàn thành ngày 31/12/2026.

## Cách hoạt động

**Qdrant** là database chuyên tìm theo vector. **Vector** (embedding) là dãy số thể hiện ý nghĩa của một đoạn chữ: hai đoạn gần nghĩa thì hai dãy số gần nhau.

### Dữ liệu nào nằm ở đâu

| | Postgres | Qdrant |
|---|---|---|
| ID của chunk | có | có, cùng ID |
| `workspace_id`, `document_id` | có | có, để lọc và xóa |
| Nội dung, số trang, thứ tự, số token, tên model | có | không |
| Vector ý nghĩa và vector BM25 | không | có |

Postgres là bản gốc. Mất Qdrant thì dựng lại được từ chữ trong Postgres.

### Khi hỏi

```txt
câu hỏi ─► embedding ─► tìm theo ý nghĩa ─► 10 chunk ─┐
                                                      ├─► RRF ─► 5 ID ─► Postgres lấy chữ ─► AI
từ khóa ──────────────► tìm theo từ (BM25) ► 10 chunk ─┘
```

- **Tìm theo ý nghĩa** hiểu cách nói khác nhau và hỏi tiếng Việt trên tài liệu tiếng Anh, nhưng hay bỏ sót mã và tên riêng.
- **BM25** tìm đúng từ, từ càng hiếm càng nhiều điểm. Nó tìm tốt `ERR-4012` nhưng không hiểu từ đồng nghĩa.
- **RRF** (reciprocal rank fusion) trộn hai danh sách theo thứ hạng, vì điểm của hai cách không so với nhau được.
- Cách tìm mặc định là Hybrid, tức dùng cả hai. Embedding hỏng thì Hybrid vẫn chạy bằng BM25.
- Postgres kiểm tra lại `workspace_id` khi lấy chữ. Chunk đã xóa hoặc của workspace khác không bao giờ được trả về, dù Qdrant nói gì.

### Chọn tài liệu để tìm

Mỗi tài liệu đã xử lý xong có một ô tick trong "Kho tri thức". Mặc định tất cả đều được tick.

| Đang tick | Web gửi `document_ids` | Tìm trong |
|---|---|---|
| Tất cả | không gửi | cả workspace |
| Một vài tài liệu | danh sách ID | chỉ những tài liệu đó |
| Không tài liệu nào | danh sách rỗng | không tìm, AI trả lời bằng kiến thức chung |

- **Pre-filter:** Qdrant lọc trong lúc tìm, ở cả hai cách tìm. Nếu tìm xong mới lọc (post-filter), tài liệu không được tick có thể chiếm hết chỗ và không còn kết quả nào.
- AI chỉ chọn từ để tìm, không đổi được danh sách. Điều kiện `workspace_id` luôn có, nên gửi ID của người khác cũng không ra gì.
- Khi không tick gì, AI không có công cụ tìm và dùng một prompt riêng (`GENERAL_PROMPT`): không được đoán nội dung tài liệu, và thêm một câu ngắn ở cuối để nhắc rằng chưa có tài liệu nào được chọn. Workspace chưa có tài liệu cũng chạy theo cách này.
- Giao diện nhớ những tài liệu bị **bỏ tick**, nên tài liệu mới upload tự được tick. Tải lại trang thì trở về tick tất cả.

### Cấu hình Qdrant

- **HNSW** là mạng nối mỗi vector với các vector gần nó, nên không phải so với toàn bộ. `m=0, payload_m=16` xây một mạng riêng cho từng workspace.
- Dưới khoảng 10 MB vector (chừng 2.500 chunk), Qdrant so trực tiếp từng vector, vì đủ nhanh và chính xác tuyệt đối.
- Độ gần tính bằng cosine. Chunk dưới 0,3 bị bỏ.
- BM25 do Qdrant tự tính từ chữ. Độ hiếm của từ được tính trong từng workspace.

### Khi xử lý một file

Worker ghi vào cả hai nơi, theo thứ tự này:

1. Trong một transaction Postgres: khóa document, ghi chunk, đổi sang `done`, nhưng chưa commit.
2. Xóa vector cũ của document trong Qdrant, rồi ghi vector mới.
3. Commit.

Qdrant lỗi ở bước 2 thì Postgres hủy hết, và file được thử lại như mọi lỗi tạm thời. Vì document đang bị khóa, không worker nào khác xen vào được.

### Khi xóa

Xóa trong Postgres có hiệu lực ngay. Vector và file trên R2 được job `documents.clean_up` xóa sau, trong khoảng một phút, dựa trên bảng `deletions`.

### Dựng lại index

```bash
docker compose exec worker python -m backend.cli reindex
```

Lệnh tạo một collection mới, ghi mọi chunk vào đó, rồi chuyển **alias** `chunks` sang. Alias là tên gọi trỏ tới collection thật, nên việc tìm kiếm không bị gián đoạn. Nếu lệnh lỗi giữa chừng, index cũ vẫn giữ nguyên.

Service `migrate` chạy lệnh này với `--if-missing` mỗi lần khởi động. Nhờ vậy lần nâng cấp đầu tiên, hoặc khi mất volume của Qdrant, index tự được dựng lại.

## Kết quả đo

**Recall@5** là tỉ lệ trang chứa câu trả lời nằm trong 5 kết quả đầu. **MRR** bằng 1 nếu kết quả đúng luôn đứng đầu, 0,5 nếu luôn đứng thứ hai. p95 là thời gian mà 95% lượt tìm nhanh hơn.

50 câu hỏi có đáp án, 77 chunk, embedding `BAAI/bge-m3`:

| Phiên bản | Recall@5 | MRR | p95 |
|---|---|---|---|
| Cũ: pgvector | 0,94 | 0,855 | 59 ms |
| Cũ: BM25 bằng SQL | 0,91 | 0,842 | 17 ms |
| Cũ: hybrid | 0,99 | 0,851 | 65 ms |
| Qdrant: vector | 0,94 | 0,855 | 21 ms |
| Qdrant: BM25 | 0,91 | 0,853 | 15 ms |
| **Qdrant: hybrid (đang dùng)** | **0,99** | **0,886** | **33 ms** |
| Hybrid + `cohere/rerank-5-fast` | 1,00 | 0,937 | thêm khoảng 1,8 giây |
| Hybrid + `cohere/rerank-5-pro` | 1,00 | 0,964 | thêm khoảng 1,9 giây |

Thời gian không gồm bước tạo embedding cho câu hỏi. Số của bản cũ có cả bước lấy chữ từ Postgres, số của Qdrant thì không, nên chỉ so sánh gần đúng.

Đọc bảng này thế nào:

- Đổi sang Qdrant **không làm Recall@5 tăng**. Lợi ích nằm ở thứ hạng nhỉnh hơn một chút, tách riêng việc tìm kiếm, và sẵn sàng cho dữ liệu lớn.
- Cải thiện rõ nhất cho người dùng là đổi mặc định từ Vector (0,94) sang Hybrid (0,99).
- Một câu hỏi tương ứng 0,02 điểm, nên chênh lệch dưới mức đó không có ý nghĩa.

Chạy lại sau khi sửa cách chia chunk, model embedding hoặc cách tìm:

```bash
uv run python -m evals.retrieval
```

## Đọc code ở đâu

1. `backend/ai/rag/retrieval.py`: một lượt tìm từ đầu tới cuối.
2. `backend/infra/qdrant.py`: mọi thứ nói chuyện với Qdrant.
3. `backend/modules/documents/ingest.py` (hàm `ingest_document`): ghi vào hai nơi.
4. `backend/modules/documents/tasks.py` (hàm `finish_deletions`): dọn sau khi xóa.
5. `backend/modules/documents/reindex.py` và `backend/cli.py`: dựng lại index.
6. `frontend/app/workspace/[workspaceId]/page.tsx` (biến `deselectedIds`) và `frontend/components/KnowledgeList.tsx`: các ô tick.
7. `evals/retrieval.py`, `evals/golden.jsonl`, `evals/corpus/`: phần chấm điểm.

## Vì sao làm như vậy

- **Không lưu chữ trong Qdrant.** Có hai bản chữ thì sớm muộn cũng lệch nhau. Đổi lại, mỗi lần tìm thêm một câu truy vấn theo khóa chính.
- **Để Qdrant tính BM25** thay vì thêm thư viện `fastembed`. Image nhẹ hơn và không phải tải model lúc chạy.
- **Không dùng rerank.** Rerank là dùng thêm một model để xếp lại kết quả. AI đọc cả 5 chunk nên thứ tự ít quan trọng, không đáng để chờ gần 2 giây mỗi lần tìm.
- **Lấy 10 ứng viên mỗi bên.** Lấy 20 hoặc 30 làm hybrid kém đi hoặc không tốt hơn: các chunk đứng thấp ở cả hai danh sách lại vượt lên trên chunk đứng đầu một danh sách.
- **Sửa migration 0001.** Bình thường không nên sửa migration đã chạy. Ở đây cần bỏ `CREATE EXTENSION vector` để máy mới dùng được Postgres thường. Migration 0005 đưa database cũ và mới về cùng một cấu trúc.

## Lỗi đã gặp

- **Bỏ dấu tiếng Việt làm BM25 kém đi** (Recall@5 từ 0,91 xuống 0,87). "thế" và "tổ" thành "the" và "to", trùng với những từ có ở khắp tài liệu tiếng Anh. Người gõ không dấu vẫn tìm được, vì agent viết lại câu hỏi có dấu trước khi tìm.
- **Kế hoạch ban đầu cho kết quả kém hơn bản cũ.** Nhờ đo trước khi đổi mà phát hiện được. Nếu chỉ thử vài câu bằng tay thì khó thấy.

## Đã kiểm tra

- Nâng cấp thật: diễn tập trên bản sao của database, rồi mới chạy trên database thật; index được dựng lại đủ, tin nhắn và tài liệu còn nguyên.
- Trên trình duyệt Edge với R2, OpenRouter và Qdrant thật: upload 3 tài liệu, hỏi tiếng Việt trên tài liệu tiếng Anh, hỏi mã lỗi. Xóa tài liệu và workspace thì vector cũng mất.
- Cũng trên Edge: hỏi cùng một câu khi tick tất cả và khi bỏ tick một tài liệu, upload thêm lúc đang lọc, bỏ tick hết rồi hỏi kiến thức chung và hỏi về tài liệu, tải lại trang.
- Test tự động với Qdrant thật, embedding giả: Qdrant hỏng lúc ghi, lúc tìm và lúc xóa; không lẫn workspace; tài liệu không được tick khớp câu hỏi hơn hẳn; mất index rồi dựng lại; tài liệu xong đúng lúc đang dựng lại; dựng lại thất bại.

## Giới hạn hiện tại

- Bộ câu hỏi nhỏ và khá dễ: hybrid cũ đã đạt 0,99, nên khó thấy thêm cải thiện. Khi có tài liệu thật khó hơn, nên thêm câu hỏi vào `golden.jsonl`.
- 10 câu không có đáp án trong `golden.jsonl` chưa được dùng. Chúng dành cho việc chấm câu trả lời ở Giai đoạn 6.
- Chưa đo với hàng chục nghìn chunk, là lúc HNSW thật sự được dùng. Nếu khi đó lọc theo tài liệu bị tìm sót, thử bật ACORN, tùy chọn của Qdrant cho việc tìm có bộ lọc.
- Lịch sử chat không bị lọc: AI vẫn nhớ điều đã nói ở câu trước, dù tài liệu đó vừa bị bỏ tick. Mở chat mới để tách hẳn.
- Đổi `EMBED_MODEL` mà quên chạy `reindex` thì kết quả tìm sai và không có cảnh báo.
- Nếu index không còn mà OpenRouter đang lỗi, `migrate` thất bại và API không khởi động cho tới khi chạy lại được.
- Không quay lại bản trước Giai đoạn 3 bằng `alembic downgrade` được, phải khôi phục từ bản sao lưu.
