# Sổ tay vận hành hệ thống nội bộ

Hệ thống gồm ba máy chủ: `app-01` chạy ứng dụng, `db-01` chạy cơ sở dữ liệu và `mon-01` thu thập số liệu giám sát. Tên miền và địa chỉ trong tài liệu này đều là hư cấu.

Người trực tuần này được ghi trong lịch trực, đổi vào 9 giờ sáng thứ Hai. Người trực phải phản hồi cảnh báo mức nghiêm trọng trong 15 phút và cảnh báo mức thường trong bốn giờ làm việc.

Mọi thay đổi trên máy chủ đều phải có phiếu yêu cầu. Khung giờ bảo trì là từ 1 giờ đến 4 giờ sáng Chủ nhật. Không triển khai bản mới vào thứ Sáu, trừ bản vá bảo mật khẩn cấp.
=== page ===
## Sao lưu và phục hồi

Cơ sở dữ liệu được sao lưu đầy đủ lúc 2 giờ sáng hằng ngày. Bản ghi giao dịch được lưu mỗi 10 phút, nên trong trường hợp xấu nhất chỉ mất tối đa 10 phút dữ liệu. Bản sao hằng ngày giữ 14 ngày, bản sao hằng tháng giữ 12 tháng.

Bản sao được mã hóa rồi gửi sang kho lưu trữ ở một khu vực khác. Khóa giải mã nằm trong két mật khẩu của trưởng nhóm, không lưu trên máy chủ.

Để phục hồi, chạy `restore.sh --date YYYY-MM-DD` trên `db-01`. Quá trình mất khoảng 40 phút với 200 GB. Nhóm thử phục hồi vào thứ Tư đầu tiên của mỗi quý và ghi thời gian vào nhật ký.
=== page ===
## Nhật ký và giám sát

File log của ứng dụng nằm ở `/var/log/app` và được giữ 30 ngày. Log truy cập giữ 90 ngày vì yêu cầu kiểm toán. Log không được chứa mật khẩu, mã thông báo hay số thẻ.

Cảnh báo được gửi khi CPU vượt 85% trong 10 phút, dung lượng đĩa còn dưới 15%, hoặc tỷ lệ lỗi vượt 2% trong năm phút. Trang trạng thái cập nhật mỗi 60 giây.

Muốn tạm tắt một cảnh báo, dùng lệnh `mute <tên> --hours N`, tối đa tám giờ. Cảnh báo bị tắt quá ba lần trong tháng phải được xem lại ở buổi họp nhóm.
=== page ===
## Bảng mã lỗi

ERR-4012: ổ đĩa chứa file tải lên đã đầy. Xóa thư mục tạm `/data/tmp` rồi khởi động lại dịch vụ `uploader`.

ERR-4021: chứng chỉ TLS hết hạn. Chạy `renew-cert` trên `app-01`, sau đó nạp lại cấu hình web.

ERR-5003: hết kết nối tới cơ sở dữ liệu. Kiểm tra các câu truy vấn chạy quá 60 giây và dừng chúng, không tăng giới hạn kết nối khi chưa tìm ra nguyên nhân.

ERR-5030: hàng đợi công việc bị kẹt. Khởi động lại tiến trình `worker-mail`. Công việc chưa xong sẽ tự chạy lại.

ERR-6100: sai lệch giờ giữa các máy chủ quá hai giây. Đồng bộ lại bằng lệnh `chronyc makestep`.
=== page ===
## Quy trình khởi động lại

Máy chủ ứng dụng tự khởi động lại lúc 3 giờ 30 sáng Chủ nhật để cài bản vá hệ điều hành. Máy chủ cơ sở dữ liệu không tự khởi động lại; việc này phải làm bằng tay trong khung bảo trì.

Thứ tự khi khởi động lại toàn bộ hệ thống: `db-01` trước, chờ kiểm tra sức khỏe báo xanh, rồi tới `app-01`, cuối cùng là `mon-01`. Khi tắt thì làm theo thứ tự ngược lại.

Nếu sau năm phút ứng dụng chưa trả lời ở cổng 8443, quay về phiên bản trước bằng lệnh `rollback app`. Ghi lại mọi lần khởi động lại ngoài kế hoạch trong nhật ký sự cố.
=== page ===
## Tài khoản và phân quyền

Mật khẩu dài ít nhất 14 ký tự và không bắt buộc đổi định kỳ, trừ khi có dấu hiệu bị lộ. Tài khoản quản trị bắt buộc dùng khóa bảo mật vật lý. Sau năm lần đăng nhập sai, tài khoản bị khóa 20 phút.

Có ba vai trò: người xem, người vận hành và quản trị viên. Chỉ quản trị viên được tạo tài khoản. Quyền quản trị được cấp tạm thời, tối đa tám giờ mỗi lần, và mọi lệnh đều được ghi lại.

Danh sách quyền được rà soát ba tháng một lần. Tài khoản không đăng nhập trong 60 ngày bị vô hiệu hóa. Mã truy cập API hết hạn sau 180 ngày.
=== page ===
## Xử lý sự cố bảo mật

Khi nghi ngờ bị xâm nhập, ngắt máy khỏi mạng nhưng không tắt nguồn, vì tắt nguồn làm mất bằng chứng trong bộ nhớ. Báo cho trưởng nhóm bảo mật qua điện thoại, không dùng thư điện tử.

Trưởng nhóm bảo mật quyết định mức độ trong vòng một giờ. Sự cố có dữ liệu cá nhân bị lộ phải thông báo cho cơ quan quản lý trong 72 giờ và cho người bị ảnh hưởng sớm nhất có thể.

Sau sự cố, nhóm viết báo cáo không đổ lỗi trong năm ngày làm việc, gồm dòng thời gian, nguyên nhân gốc và việc cần làm. Báo cáo được lưu ở mục Bài học trong kho tài liệu.
=== page ===
## Triển khai phiên bản mới

Mỗi bản mới phải qua kiểm thử tự động và có ít nhất hai người duyệt. Bản mới được đưa tới 5% người dùng trước, theo dõi 30 phút, sau đó mới mở cho tất cả.

Thay đổi cấu trúc cơ sở dữ liệu phải tương thích với phiên bản cũ, để có thể quay lại mà không mất dữ liệu. Cột không còn dùng chỉ được xóa ở phiên bản kế tiếp.

Tính năng rủi ro nằm sau công tắc bật tắt. Công tắc đã bật cho mọi người quá 60 ngày phải được gỡ khỏi mã nguồn. Ghi chú phát hành được gửi tới kênh thông báo trước 17 giờ.
