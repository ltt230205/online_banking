# Yêu cầu backend Online Banking

Hệ thống phục vụ bài tập phát triển phần mềm hướng dịch vụ, cung cấp HTTP API/Swagger bằng FastAPI và PostgreSQL.

## Vai trò

CUSTOMER thao tác trên dữ liệu của mình, chuyển tiền/thanh toán khi KYC VERIFIED. EMPLOYEE tra cứu khách hàng/tài khoản/giao dịch và review KYC. ADMIN có thêm danh sách user, tạo employee, báo cáo toàn hệ thống và audit.

## Chức năng hiện tại

Đăng ký, đăng nhập, JWT và thông tin phiên; hồ sơ và KYC thủ công; account/balance/statement; chuyển nội bộ và liên ngân hàng mock; OTP; hóa đơn/thanh toán; thêm/xem/xóa mềm payee; lịch sử/lọc/phân trang; báo cáo; quản trị và audit. Notification lưu sự kiện nội bộ, chưa có API đọc hoặc đánh dấu đã đọc.

Đăng ký tạo user ACTIVE, customer và KYC request PENDING, chưa tự mở account. Duyệt KYC không mở hoặc kích hoạt account. Demo tài chính dùng account seed.

## Dữ liệu và nhất quán

Schema gọn gồm 13 bảng, 124 cột, 21 khóa ngoại sau migration 20261126_0002. Tiền dùng Decimal/NUMERIC(19,4). Service kiểm tra ownership, trạng thái và số dư; khi xác nhận phải khóa và kiểm tra lại. Balance, entries và kết quả commit cùng nhau. Một invoice có nhiều payment attempt nhưng chỉ một SUCCESS.

OTP sáu số, hạn năm phút, tối đa năm lần sai; database lưu HMAC. development_otp chỉ được trả trong development. OTP gửi qua email SMTP (Mailpit local) hoặc SMS mô phỏng theo `OTP_CHANNEL`; email báo chuyển khoản/thanh toán thành công và kết quả KYC. Không log mã OTP.

## Ngoài phạm vi

Ngân hàng/SMS thật (email thật chỉ cần đổi cấu hình SMTP), upload giấy tờ KYC, mở/khóa/đóng account, tạo invoice qua API, refresh/reset token, 2FA đăng nhập, revoke/logout, idempotency bước tạo, job nền và export file backend. Các bảng dự phòng không dùng đã được loại khỏi schema.

## Kiểm thử

Unit test cho service (repository giả, không cần database) và integration test trên database riêng, bao gồm xác thực, quyền, account, transfer, payment, OTP, cạnh tranh dữ liệu, migration và audit xóa mềm. Test chưa thay thế kiểm thử tải hay kiểm toán cho vận hành ngân hàng thực tế.

Xem [API](API_GUIDE.md), [use cases](USE_CASES.md), [luồng](FLOWS.md), [database](DATABASE.md).
