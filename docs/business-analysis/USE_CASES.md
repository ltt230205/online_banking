# Use cases backend hiện tại

Các use case dưới đây tương ứng API đã triển khai, kiểm tra role và ownership trên schema 13 bảng.

| Use case | Actor | Luồng |
|---|---|---|
| Đăng ký | Công khai | Validate, kiểm tra trùng, hash, tạo user/customer/KYC request, audit và commit |
| Đăng nhập và xem phiên | Mọi user | ACTIVE/password, audit, JWT; auth/me đọc role hiện tại |
| Xem hồ sơ | User có customer | Đọc hồ sơ của mình, che số định danh |
| Review KYC | ADMIN, EMPLOYEE | VERIFIED hoặc REJECTED; reject cần lý do, version, lưu review và audit/notification |
| Account/balance/statement | CUSTOMER sở hữu hoặc staff | Kiểm tra quyền, đọc số dư và entries SUCCESS theo thời gian |
| Chuyển nội bộ | CUSTOMER đã KYC | PENDING/OTP, khóa, kiểm tra lại, trừ/cộng, entries, SUCCESS và commit |
| Chuyển liên ngân hàng | CUSTOMER đã KYC | OTP và gateway mock; chỉ trừ tài khoản nội bộ |
| Hóa đơn/thanh toán | CUSTOMER sở hữu | Lấy amount từ invoice, OTP, khóa account/invoice, trừ và cập nhật PAID/SUCCESS |
| Người thụ hưởng | CUSTOMER | Thêm/xem danh sách riêng; xóa mềm, actor/thời gian ở audit |
| Lịch sử | User đã đăng nhập | CUSTOMER giới hạn theo account mình; staff xem rộng; lọc và phân trang |
| Báo cáo | CUSTOMER hoặc ADMIN theo endpoint | Tổng hợp số dư và các giao dịch SUCCESS |
| Dashboard | CUSTOMER, ADMIN, EMPLOYEE | Tổng quan, biểu đồ, số dư/lịch sử và tải sao kê theo vai trò; staff xem KYC chờ |
| Mật khẩu và 2FA | Mọi user | Token reset một lần, thu hồi JWT cũ theo thời điểm; bật/tắt và xác thực OTP đăng nhập |
| Thông báo và job | User có quyền | Hộp thư riêng, đánh dấu đã đọc, tạo/theo dõi/tải file job trong Redis |
| Quản trị | ADMIN | Danh sách user, tạo employee, báo cáo và audit |

Register/review KYC chưa mở account. Code KYC chưa chặn mọi lần xét duyệt lại theo trạng thái; version chỉ phát hiện snapshot cũ. Gửi lại OTP, hủy PENDING và refresh token chưa có API. Đã có: quên/đặt lại/đổi mật khẩu, 2FA đăng nhập, hộp thông báo, job xuất file nền (Đợt 4).

Sơ đồ: [use-case.mmd](../diagrams/use-case.mmd). Xem [hướng dẫn API](../api/API_GUIDE.md) và [collection Postman](../postman/README.md).
