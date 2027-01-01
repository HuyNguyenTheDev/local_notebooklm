# Quy định khi làm việc trong repo này

Repo được phát triển theo từng giai đoạn, vừa làm vừa học. Tài liệu phải khớp với code đang có, không phải với kế hoạch ban đầu.

## Mỗi thông tin chỉ nằm ở một chỗ

| File | Nội dung | Ngôn ngữ |
|---|---|---|
| `docs/IMPROVEMENT_GUIDE.md` | Kế hoạch: việc **sẽ làm**, tiêu chí "Xong khi" | Tiếng Việt |
| `docs/phases/phase-N-<tên>.md` | Kết quả: việc **đã làm** và cách nó hoạt động | Tiếng Việt |
| `README.md` | Cách cài, chạy và dùng bản hiện tại | Tiếng Anh |
| `README.vi.md` | Bản dịch của `README.md` | Tiếng Việt |

Code, comment và commit viết bằng tiếng Anh.

## Khi xong một giai đoạn

Giai đoạn chỉ được coi là xong khi đã làm đủ các bước sau, trong cùng pull request với code:

1. Chạy các lệnh ở mục "Kiểm tra", rồi thử thật trên Docker những gì người dùng nhìn thấy.
2. Tạo `docs/phases/phase-N-<tên>.md` theo mẫu bên dưới.
3. Cập nhật `docs/IMPROVEMENT_GUIDE.md`:
   - Đánh dấu mục "Xong khi". Chỉ đánh dấu những gì đã kiểm tra.
   - Thay phần thiết kế chi tiết của giai đoạn đó bằng link tới tài liệu mới.
   - Sửa bảng "Hiện trạng cần sửa", "Trạng thái kiểm chứng" và những giai đoạn sau bị ảnh hưởng.
4. Cập nhật `README.md` nếu có thay đổi về tính năng, endpoint, biến môi trường, container hoặc cách chạy. Cập nhật cả `.env.example` nếu có biến mới.

Sửa `README.md` thì sửa luôn `README.vi.md` trong cùng commit. Hai bản phải có cùng nội dung và cùng thứ tự mục.

## Khi sửa code của giai đoạn đã xong

Sửa luôn tài liệu của giai đoạn đó trong cùng commit nếu cách hoạt động thay đổi. Viết lại cho đúng hiện tại, không ghi thêm nhật ký kiểu "trước đây..., sau đó...". Lịch sử đã có trong git.

Nếu chỉ đổi tên biến, sửa giao diện nhỏ hoặc sửa lỗi không làm đổi cách hoạt động thì không cần.

## Mẫu tài liệu giai đoạn

Viết cho người đang học: câu ngắn, giải thích từ kỹ thuật ở lần đầu xuất hiện. Bỏ mục nào không có gì để viết.

```md
# Giai đoạn N: <tên>

<Một hai câu: trước đây thiếu gì, giờ có gì. Ngày hoàn thành.>

## Cách hoạt động      <- luồng chính, có sơ đồ nếu giúp dễ hiểu
## Đọc code ở đâu      <- file chính và vai trò, theo thứ tự nên đọc
## Vì sao làm như vậy  <- lựa chọn quan trọng và phương án đã bỏ
## Lỗi đã gặp          <- lỗi đáng nhớ và cách tránh
## Đã kiểm tra         <- cái gì thử thật, cái gì chỉ có test
## Giới hạn hiện tại   <- điều chưa làm hoặc chưa thử
```

Không đưa khóa, mật khẩu hoặc dữ liệu thật của người dùng vào tài liệu, vì repo công khai.

## Kiểm tra

Kiểm tra vừa đủ với thay đổi, đừng để người dùng chờ lâu:

- **Sửa nhỏ:** chỉ chạy Ruff và file test liên quan.
- **Trước khi commit:** chạy toàn bộ test một lần.
- **Xong một giai đoạn:** thêm một lượt thử thật trên trình duyệt cho luồng chính.

```bash
uv run ruff check backend tests evals
uv run pytest                                                       # cần Docker
docker compose exec -T web npx tsc --noEmit --incremental false     # cần app đang chạy
docker compose -f compose.yaml build                                # bản production
```

Hai lệnh sau gọi model thật và tốn một ít tiền, nên chỉ chạy khi cần:

- `uv run python -m evals.routing`: khi sửa prompt, model hoặc phần quyết định khi nào tìm tài liệu.
- `uv run python -m evals.retrieval`: khi sửa cách chia chunk, model embedding hoặc cách tìm. Ghi kết quả mới vào `docs/phases/phase-3-qdrant-search.md`.
