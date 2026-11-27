# Kiến trúc backend Online Banking

Ứng dụng là modular monolith FastAPI phân lớp: Route → Use case → Repository → SQLAlchemy AsyncSession → PostgreSQL. Schema hiện tại có 13 bảng, 129 cột và 21 khóa ngoại (head `20261127_0005`).

## Trách nhiệm các lớp

| Lớp | Nội dung | Được import |
|---|---|---|
| `app/domain` | `models` (dataclass bất biến), `policies` (quy tắc thuần), `ports` (giao diện), `errors.py` | chỉ `domain` |
| `app/application` | Thư mục theo nghiệp vụ (mỗi file một use case), `common` (dùng chung), `schemas` (Pydantic) | `domain`, `application` |
| `app/api` | `routes`, `dependencies`, `middleware`, `errors.py` | `domain`, `application`, `core`, `di` |
| `app/core` | Cấu hình và logging | không import lớp khác |
| `app/infrastructure` | CSDL (`persistence`), bảo mật, cache, hàng đợi, gửi tin, cổng liên ngân hàng, xuất/đọc file | `domain`, `core` |
| `app/di` | `wiring.py` ghép use case với triển khai; `background_export.py` cho worker | mọi lớp |

Route xử lý HTTP, schema, xác thực/role và response, rồi gọi use case. Use case kiểm tra ownership, KYC, số dư và trạng thái, điều phối repository dùng cùng session rồi commit. Repository chứa SQL tham số hóa, row lock, lọc và phân trang; không commit. Repository trả dataclass trong `app/domain/models`. SQLAlchemy model chỉ mô tả schema, cung cấp metadata cho Alembic và được dùng trong một phần test.

## Xác thực

Password dùng Argon2; JWT có chữ ký và thời hạn. Dependency đọc lại user ACTIVE và role hiện tại từ database, và từ chối JWT có `iat` trước `users.password_changed_at` (`TOKEN_REVOKED`), nên đặt lại/đổi mật khẩu đăng xuất mọi phiên cũ. Các use case trong `app/application/auth/` lo quên/đặt lại/đổi mật khẩu và 2FA tùy chọn: token đặt lại và mã 2FA nằm trong `otp_codes` (purpose `PASSWORD_RESET`, `LOGIN_2FA`), chỉ lưu HMAC. Role ADMIN, EMPLOYEE, CUSTOMER nằm ở roles; require_roles kiểm tra vai trò, use case kiểm tra ownership. Không có bảng quyền chi tiết trong schema gọn.

## Transaction tài chính

Tạo yêu cầu ghi PENDING/OTP, chưa trừ tiền. Xác nhận khóa giao dịch, OTP và accounts; payment còn khóa invoice. Account khóa theo ID tăng dần. Sau kiểm tra lại, balance, entries, trạng thái, audit và notification được commit cùng nhau. Dependency rollback khi lỗi. Cột version phát hiện snapshot cũ.

OTP sai commit failed_attempts trước khi trả lỗi. OTP đúng consume trong transaction tài chính. PENDING đã commit ở request tạo vẫn tồn tại nếu request xác nhận rollback.

## Module và tích hợp

Auth, Customer/KYC, Account, Transfer, Invoice/Payment, Payee, Transaction, OTP, Report, Notification, Audit và System. KYC giữ lịch sử review trong kyc_requests. Notification chỉ lưu sự kiện nội bộ; audit giữ actor, thời gian và snapshot.

InterbankGateway luôn trả thành công từ mock. OTP và thông báo kết quả gửi qua giao diện `MessageSender`, triển khai tại (`app/infrastructure/messaging/senders.py`): `SmtpEmailSender` (mặc định Mailpit local, đổi biến môi trường để dùng Gmail App Password) và `MockSmsSender` (log đã che số, ghi notification `OTP_SMS_MOCK` không chứa mã). Kênh OTP chọn bằng `OTP_CHANNEL`. Việc gửi chạy sau commit; gửi lỗi chỉ ghi log và audit `NOTIFICATION_DELIVERY_FAILED`, không làm hỏng giao dịch. Reset mật khẩu/2FA tái sử dụng `otp_codes`; RQ chạy email và job xuất file, không tạo bảng job. Refresh token và idempotency tạo yêu cầu chưa triển khai.

## Triển khai

Compose chạy PostgreSQL 17, Redis 8, Mailpit, backend và ChartDB. Backend chạy Alembic trước Uvicorn. ChartDB phục vụ sơ đồ, không xử lý tiền. .env chứa cấu hình local; PostgreSQL và Redis dùng volume.

Redis **không bắt buộc cho luồng tiền**: `app/infrastructure/cache.py` cache báo cáo (60 s khách, 30 s admin) và danh mục `GET /catalogs` (1 giờ), xóa cache báo cáo sau commit giao dịch SUCCESS; `app/infrastructure/http/rate_limit.py` (slowapi) giới hạn đăng nhập và xác nhận OTP theo IP. Redis lỗi thì cache bị bỏ qua 30 s và rate limit dùng bộ đếm trong bộ nhớ. `SecurityHeadersMiddleware` thêm `nosniff`, `X-Frame-Options`, `Referrer-Policy`, CSP cho HTML và `Cache-Control: no-store` cho `/api/`; `CORSMiddleware` chỉ cho origin trong `CORS_ORIGINS`.

## Tài liệu tải về

Các use case xuất file (`export_statement.py`, `export_receipt.py`, `export_transaction_report.py`) lấy số liệu từ dịch vụ dùng chung (`LapSaoKe`, `ThongKeGiaoDich`, repository báo cáo) rồi giao cho `app/infrastructure/exporters.py` render: HTML bằng Jinja2 (`app/templates/statement.html`, autoescape, CSS ở `/static/statement.css` để CSP `default-src 'self'` không cần inline style), PDF bằng ReportLab với font DejaVu Sans đóng gói trong `app/static/fonts/` (giấy phép Bitstream Vera, xem `DejaVu-LICENSE.txt`), CSV UTF-8 có BOM và XLSX bằng openpyxl. Không tính lại số dư khi xuất. Thời gian hiển thị theo giờ Việt Nam (UTC+7).

## Hàng đợi và job nền

Redis + RQ (`app/infrastructure/queue.py`, `app/worker/tasks.py`, service `worker` trong compose chạy `rq worker --with-scheduler`). `GuiThongBao` đưa email (OTP và thông báo) vào hàng đợi **chỉ khi Redis trả lời và có ít nhất một worker đăng ký còn key heartbeat**; nếu không thì gửi trực tiếp như trước, nên Redis/worker chết không chặn luồng tiền. Tên worker có thể còn trong registry sau khi chết; chỉ đếm tên đăng ký bằng `Worker.count` không đủ. Job email retry 3 lần (10/30/60 s), lần cuối thất bại ghi audit `NOTIFICATION_DELIVERY_FAILED`; job email bị xóa khỏi Redis khi thành công vì nội dung có thể chứa OTP. `POST /jobs` xếp job xuất file lớn (tối đa 100.000 dòng, dùng lại code xuất của Đợt 3); trạng thái và file kết quả do RQ lưu trong Redis với TTL `JOB_RESULT_TTL_SECONDS` (mặc định 1 giờ), không có bảng `jobs`. Chỉ người tạo hoặc ADMIN đọc được job. Không có worker thì `POST /jobs` trả 503.

Worker dùng `exec` để nhận SIGTERM và hủy đăng ký khi dừng bình thường. Khi worker rảnh bị kill đột ngột, RQ 3.0 đặt TTL key heartbeat bằng `--worker-ttl 60` cộng 60 giây, nên API có thể tiếp tục xếp email cho tới khi TTL còn lại hết hạn. Kiểm chứng Docker local ngày 27/11/2026: trước kill API nhận worker còn hoạt động, TTL còn 99 giây; sau 100,2 giây API trả không có worker dù registry vẫn còn một tên, key heartbeat đã mất. Đây là phép đo khi worker rảnh, không phải cam kết phát hiện ngay mọi kiểu lỗi worker. Email xếp trong khoảng chờ vẫn nằm trong Redis và được gửi khi worker chạy lại; OTP có thể đã hết hạn lúc đó.

## Logging và truy vết request

Log ghi ra stdout dạng JSON một dòng (`app/core/logging.py`): `time` (UTC), `level`, `logger`, `message`, `request_id`, `user_id` và các trường bổ sung. `RequestContextMiddleware` (`app/infrastructure/http/middleware.py`) nhận `X-Request-ID` hợp lệ từ client hoặc sinh mới, trả lại trong response header và ghi một dòng access log gồm `method`, `path` (không có query string), `status`, `duration_ms`. `user_id` được gắn khi `get_current_user` xác thực xong. Mức log chỉnh bằng `LOG_LEVEL`.

Quy tắc: không truyền mật khẩu, token, OTP, CCCD hay số điện thoại đầy đủ vào logger. Lớp bảo vệ thứ hai che các khóa nhạy cảm trong `extra`, chuỗi `Bearer`/JWT, `password=`/`otp=` và dãy từ 9 chữ số trở lên (chỉ giữ 4 số cuối). Engine SQLAlchemy bật `hide_parameters=True` để lỗi SQL không lộ giá trị bind.

## Data Access Layer kiểu micro-ORM

### Mã hóa hồ sơ

`app/infrastructure/security/encryption.py` dùng Fernet cho CCCD/SĐT và HMAC-SHA256 có phân biệt tên trường cho hai blind index UNIQUE. `CustomerRepository` mã hóa khi ghi, giải mã khi dựng immutable `CustomerRow`; hash không được đưa vào row/API. Use case và các exporter vẫn dùng cùng dữ liệu nghiệp vụ; route che CCCD và use case che CCCD/SĐT cho staff. Seed nhỏ/lớn dùng cùng crypto helper. Các khóa độc lập đọc từ môi trường, không có fallback bản rõ. Chi tiết migration/rollback và HTTPS xem [DEPLOYMENT.md](../deployment/DEPLOYMENT.md).

Ứng dụng vẫn dùng SQLAlchemy để tạo `AsyncEngine`/`AsyncSession` và thực thi câu SQL, nhưng **không dùng ORM model để CRUD**. Alembic và các SQLAlchemy Declarative model trong `app/infrastructure/persistence/models` được giữ để mô tả/kiểm tra schema hiện hữu; runtime API không trả ORM object từ repository.

### Luồng phụ thuộc

`Route → Use case → Repository → app/infrastructure/persistence/sql.py → PostgreSQL`

- `app/api/dependencies/auth.py` cấp một `AsyncSession` cho request và rollback khi có lỗi.
- `app/application/` kiểm tra nghiệp vụ, phối hợp nhiều repository và quyết định thời điểm `commit`.
- `app/infrastructure/persistence/repositories/` chứa SQL thuần (`SELECT`, `INSERT`, `UPDATE`) cùng tham số bind `:name`; kết quả được ánh xạ sang các `@dataclass(frozen=True)` trong `app/domain/models`. Repository không commit.
- `app/infrastructure/persistence/sql.py` tập trung `query`, `query_one`, `scalar`, `execute`, `where` và `update_versioned`, và đổi lỗi ràng buộc thành `LoiTrungDuLieu`.

Ví dụ trong `AccountRepository`, `SELECT a.* ... WHERE a.id=:id` nhận `id` qua mapping tham số; không ghép giá trị do người dùng nhập vào chuỗi SQL. Các phần SQL động như cột filter và bảng/cột update chỉ lấy từ whitelist cố định trong code.

### Transaction và khóa

Chuyển khoản và thanh toán tạo đối tượng `PENDING`, sau đó OTP được xác thực trong request riêng. Khi thực thi, use case khóa các dòng liên quan bằng `FOR UPDATE`, kiểm tra lại số dư/trạng thái, cập nhật `accounts.balance` và `version` bằng `UPDATE ... WHERE version=:expected_version`, ghi ledger, cập nhật giao dịch/hóa đơn rồi mới `commit`. Nếu một bước lỗi, dependency rollback toàn bộ transaction đang mở. Hai request cạnh tranh không được trừ tiền hai lần.

Schema hiện tại (head `20261127_0005`) có **13 bảng, 129 cột và 21 khóa ngoại**. Optimistic locking dùng `version`; helper tăng version khi cập nhật. Soft delete chỉ đổi `is_deleted`; actor và thời gian được lưu trong `audit_logs`, tránh lặp `deleted_at`/`deleted_by` trên nhiều bảng. Các cột `updated_at` đã được bỏ; thời điểm nghiệp vụ dùng `created_at`, `completed_at`, `paid_at`, `reviewed_at` hoặc audit tương ứng.

### Kiểm thử

Test chạy trên một database test tách biệt và seed lại trước từng case. Có thể chọn tên database test mới để không chạm database test đang có:

```powershell
$env:TEST_POSTGRES_DB='online_banking_test_micro_local'
cd src/backend
python -m pytest -q
```

`tests/integration/test_api_contract.py` đi qua tất cả endpoint nghiệp vụ, kiểm tra hai chuyển khoản cạnh tranh cùng số dư, hai payment cạnh tranh cùng hóa đơn, whitelist filter và version conflict. `alembic check` xác nhận không có thay đổi schema.

`tests/integration/test_schema_migration.py` kiểm tra chuyển đổi từ schema cũ vẫn giữ nguyên account, transaction, entry, invoice và payment; đồng thời kiểm tra audit giữ actor/thời gian khi xóa mềm payee. `tests/unit/` kiểm tra quy tắc của chuyển tiền, thanh toán, OTP, duyệt KYC, đăng ký/đăng nhập với repository giả. Số test và coverage mới nhất ghi trong [PROGRESS.md](../verification/PROGRESS.md).

Chi tiết: [database](../database/DATABASE.md), [luồng nghiệp vụ](../flows/FLOWS.md), [hướng dẫn bảo vệ](BACKEND_DEFENSE.md). Sơ đồ: [architecture.mmd](../diagrams/architecture.mmd).

## Dashboard

`GET /dashboard` trả HTML tĩnh; `/static/dashboard.js` gọi API cùng origin và giữ token trong closure, không lưu trình duyệt/cookie. CUSTOMER dùng lại báo cáo/account/transaction/statement. `GET /api/v1/reports/staff/dashboard` chỉ ADMIN/EMPLOYEE, trả tổng hợp do ReportRepository tính theo loại/trạng thái/tháng và số KYC chờ; API admin cũ vẫn chỉ ADMIN. Chart.js 4.5.1 CDN có SRI; CSP riêng và DOM dùng textContent. Xem [demo](../flows/DEMO_SCRIPT.md).
