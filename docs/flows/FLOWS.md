# Luồng nghiệp vụ backend hiện tại

Mô tả implementation trên schema 13 bảng. Sơ đồ reset mật khẩu, 2FA và job RQ phản ánh code đã triển khai.

## Đăng ký và KYC

Register validate, hash mật khẩu, mã hóa CCCD/SĐT và tạo blind index UNIQUE, tạo user ACTIVE, customer/KYC request PENDING, audit và commit. Review cập nhật customer theo version, đóng request PENDING mới nhất, lưu reviewer/thời gian/lý do, audit/notification và commit. Chưa có bước tự mở account.

## Đăng nhập

Kiểm tra ACTIVE/password. Thành công lưu last_login_at và audit rồi tạo access JWT; thất bại ghi audit và trả lỗi chung. Dependency xác minh JWT và đọc user/role hiện tại. User bật 2FA nhận `two_factor_required` + `challenge_id`, OTP `LOGIN_2FA` gửi qua email/SMS; `POST /auth/login/2fa` đổi OTP lấy JWT. Quên mật khẩu luôn trả 200; token reset (HMAC trong `otp_codes`, 15 phút, một lần) gửi qua email; đặt lại/đổi mật khẩu ghi `password_changed_at` để JWT cũ bị từ chối. Chưa có refresh token.

## Chuyển tiền

Request tạo kiểm tra KYC, ownership, trạng thái, số dư sơ bộ và đích; ghi PENDING, OTP và audit rồi commit. Chưa trừ/giữ tiền.

Request xác nhận khóa transaction và OTP, verify, khóa accounts theo ID tăng dần, kiểm tra lại, trừ/cộng và ghi entries. SUCCESS, audit và notification được commit cùng số dư. Lỗi rollback phần xác nhận; PENDING đã commit vẫn tồn tại.

Gateway liên ngân hàng là mock luôn thành công. Tích hợp thật cần trạng thái trung gian và đối soát; rollback PostgreSQL không thu hồi tác động bên ngoài.

## Thanh toán

Client gửi invoice_id/account_id; backend lấy amount từ invoice. Tạo transaction/payment PENDING và OTP. Xác nhận khóa payment, OTP, account, invoice rồi kiểm tra lại. Balance, entry, SUCCESS, PAID, audit và notification commit cùng nhau. Row lock và partial unique index ngăn hai payment cùng SUCCESS.

## OTP

Mã sáu số, hạn năm phút, tối đa năm lần sai. Sai tăng failed_attempts và commit trước khi trả lỗi. Đúng consume trong transaction xác nhận, nên consume cũng rollback nếu bước tài chính sau đó lỗi. Mã gắn user, purpose và đúng transaction/payment.

## Truy vết

Audit và notification nội bộ được ghi trong transaction nghiệp vụ. Xóa mềm chỉ đổi is_deleted; actor/thời gian ở audit. Email gửi qua SMTP (Mailpit local), đưa vào hàng đợi RQ khi có worker; SMS là mô phỏng. Người dùng đọc thông báo qua `GET /notifications/me`. Chưa có worker dọn giao dịch PENDING quá hạn.

## Sơ đồ

| Luồng | Flowchart | Sequence |
|---|---|---|
| Đăng ký và KYC | [register-kyc-flow.mmd](../diagrams/register-kyc-flow.mmd), [kyc-flow.mmd](../diagrams/kyc-flow.mmd) | |
| Đăng nhập | [login-flow.mmd](../diagrams/login-flow.mmd) | |
| Chuyển nội bộ | [transfer-flow.mmd](../diagrams/transfer-flow.mmd) | [transfer-sequence.mmd](../diagrams/transfer-sequence.mmd) |
| Chuyển liên ngân hàng mock | [interbank-flow.mmd](../diagrams/interbank-flow.mmd) | [interbank-sequence.mmd](../diagrams/interbank-sequence.mmd) |
| Thanh toán hóa đơn | [payment-flow.mmd](../diagrams/payment-flow.mmd) | [payment-sequence.mmd](../diagrams/payment-sequence.mmd) |
| Đặt lại mật khẩu | [reset-password-flow.mmd](../diagrams/reset-password-flow.mmd) | |
| Job nền RQ | [background-job-flow.mmd](../diagrams/background-job-flow.mmd) | |

## Dashboard

Trang /dashboard gọi API đã xác thực. CUSTOMER đọc báo cáo/account/history, staff đọc thống kê theo role. Tổng do repository tính; JavaScript chỉ hiển thị. Logout/reload xóa token trong bộ nhớ trang, không phải API thu hồi JWT.
