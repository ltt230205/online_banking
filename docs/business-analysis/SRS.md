# Yêu cầu backend Online Banking

Hệ thống phục vụ bài tập phát triển phần mềm hướng dịch vụ, cung cấp HTTP API/Swagger và dashboard HTML tĩnh bằng FastAPI và PostgreSQL; có 48 endpoint (kể cả auth/token ẩn và ba route hệ thống).

## Vai trò

CUSTOMER thao tác trên dữ liệu của mình, chuyển tiền/thanh toán khi KYC VERIFIED. EMPLOYEE tra cứu khách hàng/tài khoản/giao dịch và review KYC. ADMIN có thêm danh sách user, tạo employee, báo cáo toàn hệ thống và audit.

## Chức năng hiện tại

Đăng ký, đăng nhập, JWT và thông tin phiên; hồ sơ và KYC thủ công; account/balance/statement; chuyển nội bộ và liên ngân hàng mock; OTP; hóa đơn/thanh toán; thêm/xem/xóa mềm payee; lịch sử/lọc/phân trang; báo cáo; quản trị và audit. Thông báo in-app có API đọc, lọc chưa đọc, đánh dấu đã đọc. Quên/đặt lại/đổi mật khẩu, 2FA đăng nhập tùy chọn; JWT cũ bị thu hồi khi đổi mật khẩu. Email (OTP, kết quả) đi qua hàng đợi RQ khi có worker; job xuất file lớn chạy nền.

Đăng ký tạo user ACTIVE, customer và KYC request PENDING, chưa tự mở account. Duyệt KYC không mở hoặc kích hoạt account. Demo tài chính dùng account seed.

## Dữ liệu và nhất quán

Schema gồm 13 bảng, 129 cột, 21 khóa ngoại (migration head 20261127_0005). Tiền dùng Decimal/NUMERIC(19,4). Use case kiểm tra ownership, trạng thái và số dư; khi xác nhận phải khóa và kiểm tra lại. Balance, entries và kết quả commit cùng nhau. Một invoice có nhiều payment attempt nhưng chỉ một SUCCESS.

OTP sáu số, hạn năm phút, tối đa năm lần sai; database lưu HMAC. development_otp chỉ được trả trong development. OTP gửi qua email SMTP (Mailpit local) hoặc SMS mô phỏng theo `OTP_CHANNEL`; email báo chuyển khoản/thanh toán thành công và kết quả KYC. Không log mã OTP.

## Ngoài phạm vi

Ngân hàng/SMS thật (email thật chỉ cần đổi cấu hình SMTP), upload giấy tờ KYC, mở/khóa/đóng account, refresh token, logout từng phiên, idempotency bước tạo. Các bảng dự phòng không dùng đã được loại khỏi schema.

## Kiểm thử

Unit test cho service (repository giả, không cần database) và integration test trên database riêng, bao gồm xác thực, quyền, account, transfer, payment, OTP, cạnh tranh dữ liệu, migration và audit xóa mềm. Test chưa thay thế kiểm thử tải hay kiểm toán cho vận hành ngân hàng thực tế.

Xem [API](../api/API_GUIDE.md), [use cases](USE_CASES.md), [luồng](../flows/FLOWS.md), [database](../database/DATABASE.md).

## Dashboard và dữ liệu nhạy cảm

CUSTOMER xem tổng quan, chi tiêu theo loại/tháng, tài khoản, số dư, 10 giao dịch gần đây và xuất sao kê. ADMIN/EMPLOYEE xem thống kê giao dịch và khách chờ KYC. Dashboard hỗ trợ 2FA, token chỉ trong bộ nhớ trang, không frontend build; Chart.js CDN, vẫn có số liệu khi CDN lỗi. Backend tính tổng, JavaScript chỉ hiển thị.

CCCD/SĐT mã hóa Fernet khi lưu; HMAC-SHA256 có khóa riêng làm blind index UNIQUE. OTP_HASH_KEY tách JWT secret, tương thích OTP cũ trong hạn vốn có. Không dịch vụ trả phí, không secret trong Git; triển khai qua HTTPS reverse proxy.
