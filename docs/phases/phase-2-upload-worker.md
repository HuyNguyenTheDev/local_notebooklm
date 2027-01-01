# Giai đoạn 2: Upload R2, worker và theo dõi token

Trước đây API tự xử lý file trong RAM: khởi động lại là mất việc đang làm, và file gốc bị xóa sau khi xử lý. Giờ file gốc nằm trên Cloudflare R2, còn một chương trình riêng gọi là **worker** xử lý file ở phía sau. Giai đoạn này cũng thêm trang `/usage` để xem số token và chi phí AI. Hoàn thành ngày 31/12/2026.

## Cách hoạt động

API nhận việc, Postgres ghi sổ, worker làm việc. Redis chỉ là cái chuông báo cho worker, còn scheduler là đồng hồ hẹn giờ cho các việc định kỳ. Có thể chạy nhiều worker, nhưng chỉ chạy một scheduler, nếu không việc định kỳ bị gửi gấp đôi.

### Upload một file

```txt
1. Web  → API : POST /workspaces/{id}/documents  {filename, size_bytes}
2. API        : kiểm tra quyền, dung lượng, đuôi file; tạo document "uploading"
3. API  → Web : link upload đã ký (presigned URL), hết hạn sau 5 phút
4. Web  → R2  : PUT file, không đi qua API
5. Web  → API : POST .../documents/{id}/complete
6. API        : hỏi R2 xem file đã tới chưa; đổi sang "pending"; gửi job
7. Worker     : tải file và xử lý; kết thúc bằng "done" hoặc "failed"
```

- **Presigned URL** giống tấm vé dùng cho đúng một file. Trình duyệt không bao giờ thấy khóa R2.
- Dung lượng và loại file được ký cùng link, nên không thể xin link cho file 1 MB rồi gửi lên file 1 GB.
- Đường dẫn trên R2 do server tạo từ ID: `workspaces/{workspace_id}/documents/{document_id}/original`. Tên file của user không nằm trong đường dẫn.
- `boto3` là thư viện đồng bộ. Tạo link không gọi mạng nên dùng thẳng được, các lệnh khác phải bọc bằng `asyncio.to_thread`.
- Đuôi file do client khai không đáng tin. Worker kiểm tra lại bằng nội dung, ví dụ PDF phải có `%PDF-` ở đầu.

### Trạng thái của file

```txt
uploading ──► pending ──► processing ──► done
                 ▲            │
                 └── lỗi tạm ─┴────────► failed
```

- **`next_check_at`**: tới giờ này mà trạng thái chưa đổi thì document bị coi là kẹt.
- **`claim`**: đổi `pending → processing` bằng một câu `UPDATE`. Hai worker cùng nhận một job thì chỉ một worker thắng.
- **Heartbeat**: khi đang xử lý, cứ 30 giây worker lùi `next_check_at` ra 2 phút sau. Worker chết thì không ai lùi nữa, nên document sớm được tìm thấy. File lớn xử lý lâu vẫn không bị nhầm là kẹt.
- **`attempts`**: số lần đã thử. Worker chỉ được ghi kết quả nếu số này chưa đổi, nên một worker bị treo rồi tỉnh lại không ghi đè lên kết quả của worker mới.

Khi còn file `pending` hoặc `processing`, giao diện hỏi lại API mỗi 2 giây.

### Worker xử lý file

Idempotent nghĩa là chạy một lần hay nhiều lần đều ra cùng kết quả. Các bước trong `backend/modules/documents/ingest.py`:

1. `claim` document. Không thắng thì thoát.
2. Tải file từ R2 vào thư mục tạm.
3. Đọc chữ **từng trang**, rồi chia chunk và giữ `page_start`, `page_end`.
4. Tạo embedding theo lô.
5. Trong một transaction: xóa chunk cũ, ghi chunk mới, đổi sang `done`, rồi ghi vector vào Qdrant trước khi commit ([Giai đoạn 3](phase-3-qdrant-search.md#khi-xử-lý-một-file)). ID chunk cố định là `uuid5(document_id, chunk_index)`, nên tin nhắn cũ vẫn trỏ đúng nguồn.

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Tạm thời | Mất mạng, HTTP 429, 5xx | Thử lại sau 1, 2, 4 phút; tối đa 4 lần |
| Vĩnh viễn | PDF hỏng, có mật khẩu, không có chữ, quá dài | `failed` kèm `error_code`, không thử lại |

`error_code` để frontend hiện thông báo dễ hiểu. Chi tiết lỗi chỉ ghi trong log.

Mỗi file có ba giới hạn:

| Giới hạn | Chặn ở đâu | Đổi ở đâu |
|---|---|---|
| 50 MB | Trình duyệt và API, trước khi file được gửi đi | `MAX_UPLOAD_MB` trong `.env` |
| 1.000 trang PDF | Worker, đếm trang trước khi đọc nội dung | `MAX_PDF_PAGES` trong `.env` |
| 5 triệu ký tự, cho cả TXT và MD | Worker, trước khi tạo embedding | `MAX_TEXT_LENGTH` trong `backend/ai/rag/parsing.py` |

Khi đổi hai số đầu, đổi cả trong `frontend/lib/documents.ts` để giao diện hiện đúng. Kiểm tra ở trình duyệt chỉ để báo sớm; API và worker mới là chốt chặn thật, vì ai cũng có thể gọi thẳng API.

Cần giới hạn độ dài vì mọi embedding nằm trong RAM cho tới khi lưu: file chữ 50 MB có thể làm worker hết bộ nhớ. Ở mức tối đa hiện tại, worker cần khoảng 360 MB.

### Dọn dẹp định kỳ

Job `documents.clean_up` chạy mỗi phút:

- Document quá `next_check_at`: gửi lại job. Gửi thừa cũng không sao, vì job đã idempotent.
- `uploading` quá 1 giờ: user bỏ dở, xóa bản ghi và file nếu có.
- Xóa file trên R2 và vector trong Qdrant của những document và workspace đã bị xóa.

Việc này dùng bảng `deletions`: xóa document và ghi "cần dọn document này" nằm trong cùng một transaction. R2 hoặc Qdrant có lỗi đúng lúc đó thì lần dọn sau vẫn còn việc để làm. Kiểu này gọi là **outbox pattern**. Dòng ghi được giữ 10 phút, vì link upload còn hạn thì file vẫn có thể tới sau khi document đã bị xóa.

### Theo dõi token và chi phí

OpenRouter trả về số token và **giá thật** sau mỗi lần gọi model, nên app chỉ ghi lại, không tự ước tính giá.

1. `start_recording()` mở một danh sách trống khi bắt đầu trả lời câu hỏi hoặc xử lý tài liệu.
2. Mỗi lần gọi model, `backend/infra/llm.py` và `embeddings.py` tự thêm số liệu vào danh sách đó.
3. Khi xong, tổng được ghi vào bảng `usage_events`, kể cả khi lượt chạy bị lỗi, vì tiền đã tiêu.

Danh sách nằm trong một `ContextVar`: biến mà mỗi request hoặc job có một bản riêng. Nhờ vậy không phải truyền nó qua từng hàm, và số liệu của hai người dùng không bị lẫn.

Một câu hỏi tạo một dòng `chat`, thêm một dòng `search` nếu có tìm bằng vector. Một tài liệu tạo một dòng `ingest` cho mỗi lần xử lý. Xóa workspace, tài liệu hay đoạn chat không làm mất các dòng này; chúng chỉ mất tên. Mỗi người chỉ thấy số liệu của mình.

## Đọc code ở đâu

1. `backend/modules/documents/router.py`: các endpoint. `frontend/lib/api.ts` (hàm `uploadFile`) là phía trình duyệt.
2. `backend/modules/documents/tasks.py`: các việc của worker và lịch dọn dẹp.
3. `backend/modules/documents/ingest.py`: các bước xử lý một file.
4. `backend/modules/documents/repository.py`: cách đổi trạng thái và các mốc thời gian.
5. `backend/infra/storage.py` và `backend/infra/queue.py`: kết nối R2 và Redis.
6. `backend/worker.py`: điểm khởi động của worker và scheduler.
7. `backend/infra/usage.py`, `backend/modules/usage/` và `frontend/app/usage/page.tsx`: theo dõi token.

## Vì sao làm như vậy

Có hai cách để không mất job:

| Cách | Ưu điểm | Nhược điểm |
|---|---|---|
| Để hàng đợi tự giao lại job (`RedisStreamBroker`) | Có sẵn trong thư viện | Trạng thái nằm ở hai nơi là Redis và Postgres; mất Redis là mất job |
| Ghi trạng thái trong Postgres, định kỳ tìm document bị kẹt | Một nguồn sự thật duy nhất, mất cả Redis cũng không sao | Phải tự viết phần tìm document bị kẹt |

Repo dùng cách thứ hai. Với cách này có thể bỏ cả Redis, để worker tự hỏi Postgres vài giây một lần. Repo giữ Redis vì worker nhận việc ngay, và các giai đoạn sau cũng cần chạy việc ngầm.

Embedding gửi 4 lô cùng lúc. File chữ 1 MB giảm từ khoảng 230 giây xuống 83 giây.

## Lỗi đã gặp

- **Đặt `socket_timeout=None` cho broker.** Thư viện Redis mới tự ngắt sau vài giây im lặng, làm worker rảnh rỗi bị chết rồi khởi động lại liên tục.
- **Worker phải tự nạp mọi bảng** (`backend/models.py`). Worker không chạy qua `main.py`, nên thiếu bảng `workspaces` thì không lưu được chunk. Test chạy chung với API không phát hiện được lỗi này.
- **PDF mã hóa AES cần thư viện `cryptography`** (`pypdf[crypto]`). Thiếu nó thì cả PDF chỉ cấm in, vốn mở được không cần mật khẩu, cũng bị báo hỏng.
- **Postgres không lưu được nửa ký tự Unicode**, thứ mà pypdf đôi khi trả về. Phải bỏ chúng đi, nếu không file bị coi là lỗi tạm thời và thử lại vô ích.

## Đã kiểm tra

Thử thật trên Docker, với R2 và OpenRouter thật:

- Upload TXT và PDF bằng trình duyệt Edge, rồi hỏi đáp trên tài liệu qua API.
- PDF 48 MB, PDF mã hóa nhưng mở không cần mật khẩu: xử lý được.
- PDF hỏng, PDF có mật khẩu, file quá dài, file hơn 50 MB: báo đúng lý do và không ảnh hưởng file khác.
- Số trang trong "View chunks" và nút thử lại.
- Tắt worker giữa chừng: file 1 MB được giao lại sau khoảng 2,5 phút, đủ 2.100 chunk, không trùng.
- Xóa workspace thì file trên R2 cũng mất.
- Trang `/usage` hiện đúng token và giá của một câu hỏi thật và một tài liệu thật; xuất được CSV.

Chỉ kiểm tra bằng test tự động, với R2 giả: tự thử lại khi lỗi tạm thời, dừng sau 4 lần, mất job trong Redis, và upload bỏ dở.

## Giới hạn hiện tại

- Tài liệu dài nhất được phép (5 triệu ký tự) ước tính mất khoảng 5 phút, chưa đo với embedding thật.
- Worker chết thì file phải xử lý lại từ đầu, không tiếp tục từ chỗ dở.
- Tài liệu upload trước giai đoạn này chỉ còn phần chữ, không có file gốc và số trang.
- Token chỉ được ghi từ khi có trang `/usage`. Lượt chạy bị ngắt giữa chừng (đóng trình duyệt, worker chết) không được ghi, nên hóa đơn OpenRouter có thể cao hơn một chút.
- Chưa có hạn mức chi tiêu (Giai đoạn 4).
- Số trang hiện ở "View chunks" và ở danh sách nguồn dưới câu trả lời. Câu trả lời chưa gắn nguồn cho từng ý (Giai đoạn 4).
