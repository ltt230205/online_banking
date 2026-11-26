# Thiết kế database backend gọn

Schema hiện tại có **13 bảng nghiệp vụ, 124 cột và 21 khóa ngoại**, khớp PostgreSQL mà BE đang dùng. Không tính bảng kỹ thuật alembic_version.

## Các nhóm dữ liệu

| Nhóm | Bảng |
|---|---|
| Đăng nhập và role | roles, users |
| Hồ sơ và KYC | customers, kyc_requests |
| Tài khoản và người nhận | accounts, payees |
| Giao dịch và sổ phát sinh | transactions, transaction_entries |
| Hóa đơn và thanh toán | invoices, payments |
| OTP và truy vết | otp_codes, notifications, audit_logs |

## Phạm vi thu gọn

Migration 20261126_0002 bỏ permissions, role_permissions, refresh_tokens, password_reset_tokens và jobs vì các API hiện tại không dùng những bảng này. Phân quyền tiếp tục kiểm tra role và ownership. Refresh/reset token, 2FA đăng nhập và worker nền chưa triển khai.

32 cột trên các bảng được giữ lại đã được bỏ, gồm metadata xóa, updated_at, thông tin 2FA/idempotency chưa có luồng xử lý, tài liệu KYC chưa có API upload, trạng thái gửi/đọc notification và metadata kết nối audit chưa được ghi. Tính cả năm bảng bị bỏ, tổng số cột giảm từ 186 xuống 124.

Xóa mềm chỉ đổi is_deleted; actor và thời gian được giữ ở audit_logs. created_at vẫn giữ ở tài nguyên/API cần thời điểm tạo. Các mốc completed_at, paid_at, submitted_at, reviewed_at và last_login_at được giữ theo nghiệp vụ.

## Tính nhất quán tài chính

Tạo transfer/payment lưu PENDING và OTP, chưa trừ hoặc giữ chỗ tiền. Xác nhận khóa giao dịch, OTP và account; payment còn khóa invoice. Service kiểm tra lại, cập nhật balance, entries, trạng thái, audit và notification trong cùng transaction.

Giữ Decimal/NUMERIC(19,4), version, FOR UPDATE, CHECK số dư không âm, CHECK phép cộng/trừ của entries và partial unique index chỉ cho một payment SUCCESS trên mỗi invoice. Không gộp transactions với transaction_entries vì một chuyển nội bộ tác động hai tài khoản khác nhau.

## Migration và dữ liệu mẫu

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m app.seed
```

Migration giữ các dòng nghiệp vụ và trường API đang trả. Downgrade chỉ khôi phục cấu trúc bảng/cột đã loại; dữ liệu cũ của chúng cần khôi phục từ backup. Migration ban đầu được giữ trong lịch sử; cài mới phải chạy đến head.

Seed tạo 20 khách hàng cùng dữ liệu mẫu, không reset số dư account đã có. Bộ test dùng database riêng và kiểm tra cả migration giữ dữ liệu tài chính.

Tham khảo [từ điển cột](DATABASE_DICTIONARY.md), [ERD](ERD.md), [ChartDB](DATABASE_DIAGRAM.md), [DBML](diagrams/online_banking.dbml).
