# Kiến trúc backend Online Banking

Ứng dụng là modular monolith FastAPI: Router → Service → Repository → SQLAlchemy AsyncSession → PostgreSQL. Schema hiện tại có 13 bảng, 124 cột và 21 khóa ngoại.

## Trách nhiệm các lớp

Router xử lý HTTP, schema Pydantic, xác thực/role và response. Service kiểm tra ownership, KYC, số dư và trạng thái, điều phối repository dùng cùng session rồi commit. Repository gọi function/procedure bằng tham số bind; SQL, row lock, lọc và phân trang nằm trong các routine của PostgreSQL (`alembic/sql/`). Các danh sách quản trị đơn giản có thể đọc trực tiếp repository.

Runtime trả dataclass bất biến từ repositories/rows.py. SQLAlchemy model mô tả schema, cung cấp metadata cho Alembic và được dùng trong một phần test.

## Xác thực

Password dùng Argon2; JWT có chữ ký và thời hạn. Dependency đọc lại user ACTIVE và role hiện tại từ database. Role ADMIN, EMPLOYEE, CUSTOMER nằm ở roles; require_roles kiểm tra vai trò, service kiểm tra ownership. Không có bảng quyền chi tiết trong schema gọn.

## Transaction tài chính

Tạo yêu cầu ghi PENDING/OTP, chưa trừ tiền. Xác nhận khóa giao dịch, OTP và accounts; payment còn khóa invoice. Account khóa theo ID tăng dần. Sau kiểm tra lại, balance, entries, trạng thái, audit và notification được commit cùng nhau. Dependency rollback khi lỗi. Cột version phát hiện snapshot cũ.

OTP sai commit failed_attempts trước khi trả lỗi. OTP đúng consume trong transaction tài chính. PENDING đã commit ở request tạo vẫn tồn tại nếu request xác nhận rollback.

## Module và tích hợp

Auth, Customer/KYC, Account, Transfer, Invoice/Payment, Payee, Transaction, OTP, Report, Notification, Audit và System. KYC giữ lịch sử review trong kyc_requests. Notification chỉ lưu sự kiện nội bộ; audit giữ actor, thời gian và snapshot.

InterbankGateway luôn trả thành công từ mock. Email/SMS chưa tích hợp nhà cung cấp thật. Refresh/reset token, idempotency tạo yêu cầu và worker nền chưa triển khai; không giữ bảng dự phòng cho chúng.

## Triển khai

Compose chạy PostgreSQL 17, backend và ChartDB. Backend chạy Alembic trước Uvicorn. ChartDB phục vụ sơ đồ, không xử lý tiền. .env chứa cấu hình local; PostgreSQL dùng volume. Runtime hiện không có Redis/Celery.

Chi tiết: [database](DATABASE_DESIGN.md), [DAL](DATA_ACCESS_LAYER.md), [hướng dẫn bảo vệ](BAO_VE_BACKEND.md).
