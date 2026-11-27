# Tiến độ bổ sung yêu cầu còn thiếu

Nhánh: `feature/missing-requirements`, tách từ `dev` tại `42fdd8a`. Chưa push.

Trạng thái: Chưa làm / Đang làm / Xong / Xong có hạn chế / Bị chặn.

| Đợt | Phần | Nội dung | Trạng thái | Commit | Ghi chú |
|---|---|---|---|---|---|
| 1 | 0 | Dọn tài liệu và file thừa | Xong | `a3954eb` | Xóa 4 file thừa + drawio; gộp thành `API_GUIDE.md`, `DATABASE.md`; DAL vào `ARCHITECTURE.md`; 0 link chết |
| 1 | 1 | Gửi OTP/thông báo qua email/SMS (adapter) | Xong | `fd9d1bd`, `9ddeb9e` | `development_otp` theo `APP_ENV` đã có sẵn; gửi đồng bộ trong request (sau commit), Phần 9 đưa vào hàng đợi |
| 1 | 2 | Logging có cấu trúc | Xong | `b0c3a5b` | Chỉ dùng stdlib; không thêm thư viện |
| 1 | 3 | Unit test, coverage, CI/CD | Xong có hạn chế | `1077674` | CI chưa chạy thật trên GitHub vì chưa push; đã kiểm tra YAML, `alembic check`, docker build ở local |
| 2 | 4 | Seed ≥ 2.000 bản ghi | Xong | `98704cc` | 100 khách × 12 tháng: 23.200 bản ghi, 7.813 giao dịch; đối soát khớp |
| 2 | 5 | CORS, rate limit, cache, header bảo mật | Xong | `db9bfe8` | Thêm `GET /api/v1/catalogs`; Redis `redis:8.12-alpine` |
| 3 | 6 | Template sao kê và PDF | Xong | `79c5a48` | ReportLab + DejaVu Sans; 2 endpoint mới + `format=` cho báo cáo admin |
| 3 | 7 | Nhập/xuất Excel/CSV, tìm kiếm, sắp xếp | Xong | `44b3605` | 4 danh sách đổi sang object phân trang (phá tương thích, đã duyệt) |
| 4 | 8 | Đặt lại/đổi mật khẩu, 2FA | Xong | `eff9c28` | Migration `20261127_0003`; 5 endpoint; JWT cũ bị thu hồi sau đổi mật khẩu |
| 4 | 9 | Thông báo in-app và hàng đợi | Xong có hạn chế | `003189c`, `8657dd9` | Migration `20261127_0004`; kiểm tra key heartbeat để bỏ qua tên worker chết; đo fallback sau kill worker rảnh: 100,2 s với TTL còn 99 s |
| 5 | 10 | Mã hóa dữ liệu khi lưu | Xong | `229cf9c` | Migration `20261127_0005`; Fernet + 2 blind index; OTP key riêng, tương thích mã cũ còn hạn; pytest 135/135 |
| 5 | 11 | Dashboard tài chính | Xong | `128ba12` | HTML tĩnh, Chart.js CDN có SRI; 2 endpoint đã duyệt; pytest 137/137; Chromium 3 vai trò/2FA/PDF/mobile/XSS/CDN lỗi đạt |
| 5 | 12 | Tài liệu, Postman, kịch bản demo | Xong | `fc07f8b` | Tài liệu/ERD/ChartDB và kịch bản 8–9 phút; pytest cuối đợt 137/137, Newman 109/109 request, 48/48 endpoint, 229/229 assertion |

## Số liệu mới nhất

Đo ngày 27/11/2026, Đợt 5.

| Chỉ số | Giá trị | Cách đo |
|---|---|---|
| pytest | 138/138 đạt: 52 unit + 86 integration (18 test cũ đạt) | Sau chuẩn bị Postman Desktop; 115,58 s, không skip; thêm test multipart CSV không cần file cục bộ |
| Coverage `app/` | 88,37% (toàn bộ) | `pytest --cov=app --cov-fail-under=40`; ngưỡng CI 40% |
| Postman/Newman | 109/109 request, 48/48 endpoint, 229/229 assertion | Cuối Đợt 5 (`postman/results/latest.md`), backend local + worker RQ trong Docker |
| Bảng | 13 (không tính `alembic_version`) | `scripts.export_database_diagram` |
| Cột | 129 (+5 so với baseline, gồm 2 blind index khách hàng) | Migration `20261127_0005`, `alembic check` sạch |
| Khóa ngoại | 21 | như trên |
| Endpoint | 48 | 47 trong OpenAPI + `/auth/token` ẩn; gồm 45 nghiệp vụ và 3 route hệ thống |
| Migration head | `20261127_0005` | DB demo và DB test đã nâng |

## Bảng, cột, endpoint mới và lý do

| Loại | Tên | Phần | Lý do | Trạng thái |
|---|---|---|---|---|
| Endpoint | `GET /api/v1/catalogs` | 5 | Yêu cầu cache "danh mục" nhưng repo chưa có endpoint danh mục. Trả mã ngân hàng, nhà cung cấp/loại hóa đơn, loại/trạng thái giao dịch; Phần 7 (validate import) và Phần 11 (bộ lọc dashboard) dùng lại. Được duyệt 27/11/2026 | Đã tạo |
| Endpoint | `GET /api/v1/accounts/{id}/statement/export` | 6 | Đề Phần 6 chỉ định; tách khỏi `/statement` vì chỉ CUSTOMER chủ tài khoản được xuất, còn `/statement` cho cả nhân viên xem. `format=html\|pdf\|csv\|xlsx`. Duyệt 27/11/2026 | Đã tạo |
| Endpoint | `GET /api/v1/payments/{id}/receipt` | 6 | Đề Phần 6 chỉ định (biên lai PDF). Duyệt 27/11/2026 | Đã tạo |
| Tham số | `format=json\|pdf\|csv\|xlsx` trên `GET /admin/reports/transactions` | 6, 7 | Xuất báo cáo admin bằng endpoint có sẵn, không tạo endpoint mới | Đã tạo |
| Endpoint | `POST /api/v1/admin/invoices`, `POST /api/v1/admin/invoices/import` | 7 | Đề Phần 7 chỉ định; ADMIN + EMPLOYEE; import lưu dòng hợp lệ, có `dry_run`. Duyệt 27/11/2026 | Đã tạo |
| Cột | `users.two_factor_enabled BOOLEAN NOT NULL DEFAULT false` | 8 | Bật/tắt 2FA theo user; không có chỗ khác để lưu. Migration `20261127_0003`. Duyệt 27/11/2026 | Đã tạo |
| Cột | `users.password_changed_at TIMESTAMPTZ NULL` | 8 | Thu hồi JWT phát hành trước lần đặt lại/đổi mật khẩu (`TOKEN_REVOKED`). Duyệt 27/11/2026 (câu hỏi 2) | Đã tạo |
| Index | `ix_otp_codes_active_password_reset` (partial) | 8 | Tra token reset theo HMAC; tái sử dụng `otp_codes`, không tạo bảng token | Đã tạo |
| Endpoint | `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/change-password`, `PUT /auth/2fa`, `POST /auth/login/2fa` | 8 | Đề Phần 8 chỉ định 3 endpoint mật khẩu; 2 endpoint 2FA cho bật/tắt và bước xác nhận OTP đăng nhập. Duyệt 27/11/2026 | Đã tạo |
| Cột | `notifications.read_at TIMESTAMPTZ NULL` (không thêm `is_read`, API tính `is_read = read_at IS NOT NULL`) | 9 | Đề yêu cầu trạng thái đã đọc; 1 cột thay 2 để tránh lệch dữ liệu. Migration `20261127_0004` + partial index `ix_notifications_user_unread`. Duyệt 27/11/2026 | Đã tạo |
| Endpoint | `GET /notifications/me`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `POST /jobs`, `GET /jobs/{id}` | 9 | Đề Phần 9 chỉ định; trạng thái/file job trong Redis (RQ), không có bảng `jobs` | Đã tạo |
| Đổi kiểu 2 cột | `customers.identity_number`, `customers.phone` → TEXT | 10 | Ciphertext Fernet dài hơn VARCHAR cũ; giữ tên cột, chuyển dữ liệu cũ và có downgrade. Duyệt trước migration 0005 | Đã tạo |
| 2 cột UNIQUE NOT NULL | `customers.identity_number_hash`, `customers.phone_hash` CHAR(64) | 10 | HMAC blind index giữ UNIQUE/tra cứu vì Fernet ngẫu nhiên; không thêm bảng. Duyệt trước migration 0005 | Đã tạo |
| Endpoint HTML | `GET /dashboard` | 11 | Giao diện HTML tĩnh theo yêu cầu, do FastAPI phục vụ; đã duyệt | Đã tạo |
| Endpoint | `GET /api/v1/reports/staff/dashboard` | 11 | Tổng hợp theo loại/tháng và KYC chờ cho ADMIN/EMPLOYEE, giữ nguyên quyền báo cáo admin cũ; đã duyệt | Đã tạo |

## Nhật ký

### 27/11/2026, phiên 1

- Xác minh baseline: nhánh `dev` tại `42fdd8a`, working tree sạch trừ file chưa track `docs/SESSION_HANDOFF_CLAUDE_2026-11-27.md` (không commit).
- Schema thực tế khớp 13 bảng / 124 cột / 21 FK, head `20261126_0002`. Endpoint khớp 31. pytest 18/18 đạt.
- Tạo nhánh `feature/missing-requirements` và file này.
- Mục đã có sẵn trong code: `development_otp` chỉ trả khi `APP_ENV=development` (`TransferService.expose_otp`, `PaymentService.expose_otp`). `NotificationService.send_sms/send_email` có bản mock chỉ ghi log nhưng chưa được gọi.
- Phát hiện cần sửa: `OtpService.create` log OTP dạng rõ (`app/services/otp_service.py:26`).
- Đã rà toàn bộ tài liệu cho Phần 0, đang chờ duyệt.
- Được duyệt toàn bộ đề xuất: xóa `.drawio`; SMS mock không lưu mã OTP; chuyển test cũ vào `tests/integration/`; không commit file handoff.
- Phần 0 xong. Xóa: `requirement.txt`, `docs/API_TEST_RESULT_2026-09-26.md`, `scripts/test_all_api_demo.py`, `docs/API_TEST_SCENARIO.md`, `docs/diagrams/online_banking_erd.drawio`. Gộp `API_REFERENCE` + `API_USAGE_GUIDE` (+ phần Swagger/đối chiếu của `API_TEST_SCENARIO`) → `docs/API_GUIDE.md`; `DATABASE_DESIGN` + `ERD` + `DATABASE_DIAGRAM` + `DATABASE_DICTIONARY` → `docs/DATABASE.md`; `DATA_ACCESS_LAYER` → `docs/ARCHITECTURE.md`. Sửa 3 sequence diagram cho đúng từng luồng; đánh dấu `reset-password-flow`, `background-job-flow` chưa triển khai; link 8 sơ đồ luồng từ `FLOWS.md`. Script kiểm link: 12 file `.md`, 0 link chết. pytest 18/18.
- Phần 1 xong. Thêm `app/services/message_sender.py` (`MessageSender`, `SmtpEmailSender` dùng `smtplib` qua `asyncio.to_thread`, `MockSmsSender`), `app/core/masking.py`; `NotificationService.send_otp/send_email` gửi sau commit, lỗi gửi → log + audit `NOTIFICATION_DELIVERY_FAILED`. Gỡ log OTP rõ. Email: OTP transfer/payment, transfer/payment thành công, KYC duyệt/từ chối. Mailpit `axllent/mailpit:v1.34.0` trong compose. Không migration (`notifications.event_type` không có CHECK). pytest 25/25 (18 cũ + 7 mới). Đã gửi thử 1 email thật tới Mailpit local, tiếng Việt hiển thị đúng; không chạm DB demo.
- Hạn chế Phần 1: gửi SMTP chạy trong request (tối đa `SMTP_TIMEOUT_SECONDS`=10s nếu SMTP treo); SMS chỉ mô phỏng; email thành công chỉ gửi người chuyển, không gửi người nhận.
- Phần 2 xong. `app/core/logging.py` (JsonFormatter, LogRecordFactory gắn `request_id`/`user_id`, che khóa nhạy cảm và mẫu Bearer/JWT/`password=`/dãy ≥9 chữ số), `app/core/middleware.py` (ASGI thuần, `X-Request-ID`, access log). Tắt `uvicorn.access`, Dockerfile thêm `--no-access-log`. SQLAlchemy `hide_parameters=True`. `alembic/env.py` dùng `disable_existing_loggers=False` (trước đó Alembic chạy trong pytest tắt logger của app). pytest 30/30 (18 cũ + 7 Phần 1 + 5 Phần 2). Chạy thử uvicorn thật: log JSON đúng định dạng.
- Phát hiện có sẵn từ baseline `dev` (đã kiểm chứng bằng worktree, chưa sửa): chạy `uvicorn app.main:app` trên Windows KHÔNG có `--reload` thì `/health` trả 503 (psycopg async không chạy trên Proactor loop mà uvicorn tạo). Có `--reload` thì chạy được nhưng request đầu mất ~5,1 s; nghi do `POSTGRES_HOST=localhost` thử IPv6 trước, chưa kiểm chứng. Docker (Linux) không bị.
- Phần 3 xong có hạn chế. Chuyển 18 test cũ + test Phần 1/2 vào `tests/integration/` (`git mv`, nội dung không đổi); thêm `tests/unit/` (47 test: TransferService 18, PaymentService 9, OtpService 6, CustomerService.review_kyc 5, AuthService 9) dùng `AsyncMock` và plugin `anyio` có sẵn. `tests/conftest.py` gốc tự gắn marker `unit`/`integration` theo thư mục; `pytest.ini` đăng ký marker + `--strict-markers`. Thêm `pytest-cov==7.1.0`, `.coveragerc` (source `app`, branch). `.github/workflows/ci.yml`: PostgreSQL 17 → `alembic upgrade head` + `alembic check` → unit → toàn bộ pytest `--cov-fail-under=40` → build Docker; push GHCR chỉ khi push vào `main`. Viết `docs/DEPLOYMENT.md`.
- Lưu ý: `pytest -m unit` vẫn nạp `tests/integration/conftest.py` khi collect nên vẫn cần DB; chạy unit không DB bằng `pytest tests/unit`.
- Newman cuối đợt lần 1: 69/69 đạt nhưng 1 phút 15 giây, mỗi request có gửi email ~9,4 s. Nguyên nhân: `smtplib` gọi `socket.getfqdn()` (7,4 s trên máy này) + `localhost` chậm ~2 s. Sửa ở `9ddeb9e` (EHLO cố định, mặc định `127.0.0.1`), gửi 1 email còn 0,03 s. Newman lần 2: 69/69, 138/138, trung bình 120 ms. Hai lượt Newman đã trừ thêm 2 × 425.000 VND trên DB demo, đúng thiết kế của script.
- Còn lại ngoài phạm vi: request đầu tiên sau khi khởi động mất ~5,1 s do `.env` local dùng `POSTGRES_HOST=localhost`; `.env.example` đã đổi sang `127.0.0.1`, `.env` của người dùng chưa được sửa.

### 27/11/2026, Đợt 2

- Được duyệt: khách bulk riêng `kh0001…`; thêm `GET /api/v1/catalogs`; rate limit 10/phút/IP cho login+token và verify-otp, 3/phút cho forgot-password; image `redis:8-alpine`.
- Phần 4 xong. `scripts/seed_bulk.py` (kế hoạch tất định + mô phỏng sổ phát sinh theo thời gian), `scripts/seed_data.py` nhận `--customers/--months/--seed`, `scripts/reconcile_balances.py`. Test bắt được lỗi trùng `transaction_code` khi chạy thêm khách → mã gồm chỉ số khách đầu lô. 3 test mới; pytest 80/80. Đã dump DB demo vào scratchpad trước khi chạy (không commit), rồi seed DB demo 100 × 12: +23.200 bản ghi (users 100, customers 100, kyc_requests 100, accounts 96, payees 192, transactions 7.813, entries 10.026, invoices 2.304, payments 2.077, notifications 196, audit 196), chạy trong ~4 s. Đối soát 116 tài khoản / 10.050 bút toán: khớp; cảnh báo chỉ ở 18 tài khoản demo cũ không có bút toán mở đầu.
- Phần 5 xong. `app/common/cache.py` (Redis asyncio, timeout 200 ms, bỏ qua Redis 30 s khi lỗi, client theo event loop, dựng lại Decimal/date từ type hint), `ReportService` cache 60 s/30 s, xóa cache sau commit SUCCESS ở transfer (cả hai đầu) và payment. `app/core/rate_limit.py` (slowapi, Redis, in-memory fallback, `swallow_errors`), login + `/auth/token` chung 10/phút, mỗi verify-otp 10/phút, handler 429 `RATE_LIMITED` + `Retry-After`. `SecurityHeadersMiddleware` (nosniff, DENY, no-referrer, CSP cho HTML; CSP nới cho `/docs`), `CORSMiddleware` theo `CORS_ORIGINS`, production cấm `*`. Endpoint `GET /api/v1/catalogs` (router/service/repository/schema), cache 1 giờ; test so giá trị với CHECK constraint qua `pg_constraint`. Redis trong compose (healthcheck, volume) và CI. Postman thêm 2 request (70, 71); sửa `postman/run_collection.cjs` đang cố định 69 request. Mục SQLi/XSS/CSRF/CORS/rate limit/cache trong `BAO_VE_BACKEND.md`. 14 test mới; pytest 94/94.
- Kiểm tra trên server thật: đăng nhập thứ 11 trong 1 phút → 429 (bộ đếm trên Redis); dừng Redis → login, `/reports/me/summary`, `/catalogs` vẫn 200 (request đầu 0,2 s do timeout, sau đó ~10 ms), log `Redis unavailable, cache bypassed`.
- Sự cố trong phiên: lượt Newman đầu của Phần 5 trả 404 cho `/catalogs` vì server uvicorn của Phần 3 (reloader + worker) vẫn chạy ngầm và cùng giữ cổng 8000 trên Windows; tôi chỉ dừng được tiến trình cha lúc đó. Đã dừng các tiến trình mồ côi do chính phiên này tạo (gồm một tiến trình từ lần thử cổng 8013), từ nay dừng bằng `taskkill /T`. Tổng cộng Phần 5 chạy Newman 3 lượt trên DB demo (1 lượt lỗi 404 vẫn trừ tiền các bước trước đó), mỗi lượt đạt trừ 425.000 VND.
- Lưu ý: unit-only coverage 40,1%, sát ngưỡng 40%; CI áp ngưỡng cho lượt chạy toàn bộ (89,5%) nên không fail, nhưng `pytest tests/unit --cov-fail-under=40` riêng lẻ sẽ dễ fail khi thêm code.

### 27/11/2026, Đợt 3

- Được duyệt: 4 danh sách (`/admin/customers`, `/admin/users`, `/admin/accounts`, `/invoices`) đổi sang `{items, page, page_size, total}` (sửa dòng đọc response trong 4 file test cũ + Postman); import hóa đơn lưu dòng hợp lệ, có `dry_run`; ADMIN + EMPLOYEE tạo/nhập hóa đơn; che CCCD và số điện thoại trong JSON `/admin/customers` và file xuất ngay từ Đợt 3.
- Phần 6 xong. `app/common/exporters.py` (CSV BOM, XLSX openpyxl, PDF ReportLab, HTML Jinja2 autoescape), `app/services/document_service.py`, `app/templates/statement.html` + `app/static/statement.css` (mount `/static`), font `app/static/fonts/DejaVuSans*.ttf` + `DejaVu-LICENSE.txt` (tải từ release chính thức dejavu-fonts 2.37, sha256 zip `7576310b…0b`). `PaymentRow` thêm `payment_code`; `ReportRepository` thêm thống kê theo loại/trạng thái và 12 tháng. Thư viện: jinja2 3.1.6, reportlab 5.1.2, openpyxl 3.1.5. 6 test mới (100/100 đạt). Đã render PDF sao kê và báo cáo ra ảnh để kiểm tra bằng mắt: tiếng Việt hiển thị đúng. Postman thêm 4 request (72–75).
- Hạn chế: seed bulk sinh giờ 7–22 theo UTC nên hiển thị 14–05 giờ Việt Nam (một số giao dịch lúc 3 giờ sáng); không sửa để khỏi lệch dữ liệu demo đã seed. Xuất HTML cần Bearer token nên mở trực tiếp trên trình duyệt không được; dashboard (Phần 11) sẽ gọi bằng fetch.
- Phần 7 xong. `app/common/db.py` thêm `search_clause` (ILIKE + bind, escape `!`/`%`/`_` bằng ký tự `!`) và `order_clause` (whitelist, `-field`, tie-break theo id), lỗi `INVALID_QUERY` 422. Repository customers/users/accounts/transactions/invoices thêm `q`, `sort`, `total`; schema `Page[T]`. `/admin/customers`, `/admin/users`, `/admin/accounts`, `/invoices` trả `{items, page, page_size, total}`. CCCD + SĐT che trong `/admin/customers` và response duyệt KYC (`mask_customer`). Xuất `format=csv|xlsx` cho `/transactions` và `/admin/customers` (≤ 10.000 dòng, `EXPORT_TOO_LARGE`). `POST /admin/invoices` và `POST /admin/invoices/import` (`AdminInvoiceService`, CSV UTF-8/XLSX, ≤ 2 MB/5.000 dòng, kiểm tra từng dòng, `dry_run`, audit), xóa cache danh mục sau khi tạo/nhập. File mẫu `docs/templates/invoice_import_sample.csv`. Thêm `defusedxml` để openpyxl parse XLSX tải lên an toàn. 10 test mới; sửa dòng đọc response ở `test_api_contract`, `test_payments`, `test_transfers`, `test_notifications` (+ `test_documents`), assertion giữ nguyên. Postman: sửa 5 request theo dạng phân trang, thêm 8 request (76–83); tổng 83.
- Lỗi phát hiện trong lúc làm: `DocumentService.customers` (hàm xuất) trùng tên thuộc tính repository `self.customers` → đổi thành `export_customers`/`export_transactions`. Postman `pm.response.text()` bỏ BOM → test BOM đọc byte thô.
- Newman Đợt 3 chạy 2 lượt trên DB demo (lượt 1 dừng ở request 78 sau khi đã qua các bước tài chính), mỗi lượt trừ 425.000 VND; lượt 2 tạo thêm 1 hóa đơn UNPAID `INV-PM-NEW-*` cho `CUS000020`. Docker image build lại được và render PDF tiếng Việt trong container.
- Hạn chế: coverage chỉ tính unit test giảm còn 32,2% (code mới chủ yếu có integration test); `/admin/audit-logs` và `/payees` vẫn trả mảng (ngoài phạm vi 5 danh sách được yêu cầu); tìm kiếm khách hàng không gồm CCCD/SĐT (Phần 10 sẽ mã hóa hai cột này).

### 27/11/2026, Đợt 4

- Được duyệt: chỉ thêm `notifications.read_at` (không `is_read`); thêm `users.password_changed_at` để thu hồi JWT; 2FA kiểu `two_factor_required` + `challenge_id`, `/auth/token` trả 401 khi user bật 2FA; email OTP cũng qua hàng đợi khi có worker, không có thì gửi trực tiếp. Tách thành 2 migration (`0003` cho Phần 8, `0004` cho Phần 9) để mỗi phần commit riêng.
- Phần 8 xong. Migration `20261127_0003` (2 cột `users` + partial index `otp_codes`), đã chạy trên DB demo, `alembic check` sạch; test hạ về `0002` rồi nâng lại giữ nguyên dữ liệu `users`. `OtpService` thêm `create_challenge`, `create_reset_token` (`secrets.token_urlsafe(32)`, thu hồi token cũ), `verify_challenge`, `consume_reset_token`; `OtpRepository.create` trả id. `AccountSecurityService` (quên/đặt lại/đổi mật khẩu, bật/tắt 2FA, bước 2 đăng nhập). `get_current_user` từ chối JWT có `iat` < `password_changed_at` (`TOKEN_REVOKED`). Rate limit: forgot 3/phút, reset 5/phút, change 5/phút, login/2fa 10/phút. `ForgotPasswordRequest.email` là chuỗi có kiểm tra `@` (không `EmailStr`) vì email seed dùng `.local`. Biến `PASSWORD_RESET_TTL_MINUTES` (mặc định 15).
- Giữ nguyên contract `/auth/me`: lần đầu thêm `two_factor_enabled` vào response làm test cũ `test_current_session_uses_database_role_without_secrets` fail (so khớp chính xác) → bỏ trường đó khỏi `/auth/me`; trạng thái 2FA trả trong `PUT /auth/2fa`.
- Kiểm thử: 5 test integration mới + 1 test migration; pytest 116/116. Postman thêm folder 11 (84–96), đọc email đặt lại mật khẩu thật từ API Mailpit; Newman 96/96 request, 41/41 endpoint, 201/201 assertion (lượt này trừ thêm 425.000 VND trên DB demo). Xuất lại DBML/ChartDB: 13 bảng, 126 cột, 21 FK.
- Hạn chế: thu hồi JWT theo giây (token phát hành trong cùng giây với lần đổi mật khẩu vẫn hợp lệ); quên mật khẩu có chênh lệch thời gian phản hồi giữa email tồn tại/không tồn tại (gửi email) cho tới khi email đi qua hàng đợi ở Phần 9; các con số "124 cột" trong README/SRS/ARCHITECTURE/DATABASE/BAO_VE sẽ cập nhật một lượt ở cuối Phần 9.
- Phần 9 xong có hạn chế. Migration `20261127_0004` (`notifications.read_at` + partial index), chạy trên DB demo, `alembic check` sạch, test hạ về `0003` rồi nâng lại (trạng thái đã đọc mất khi hạ cấp, đã ghi trong test). API `GET /notifications/me`, `POST /notifications/{id}/read`, `POST /notifications/read-all`. RQ 3.0.0: `app/core/queue.py` (kết nối, `worker_available` = Redis trả lời và có worker đăng ký trên queue, backoff 30 s), `app/worker/tasks.py` (`send_email_task` đồng bộ, retry 3 lần 10/30/60 s, lần cuối ghi audit; `run_export_job`). `NotificationService` xếp email vào hàng đợi khi có worker, ngược lại gửi trực tiếp; job email `result_ttl=0`. `JobService` + `POST /jobs`, `GET /jobs/{id}` (`?download=true`), tối đa 100.000 dòng, meta `owner_id`, chỉ chủ hoặc ADMIN; không có worker trả 503. Job chạy bằng engine async riêng `NullPool` trong `asyncio.run`. Compose: service `worker` dùng chung biến môi trường với backend (YAML anchor), `exec rq worker --with-scheduler --worker-ttl 60 default`. `MessageSender` thêm `send_sync`. Test: 7 test integration (inbox, email qua hàng đợi, retry + audit đúng 1 lần, gửi trực tiếp khi Redis chết, vòng đời job, phân quyền job, 503) + 1 test migration; worker trong test là `SimpleWorker` + `TimerDeathPenalty` (Windows không có SIGALRM); queue test dùng tên riêng để worker Docker không lấy job. pytest 124/124.
- Newman: thêm folder 12 (97–104). Lượt đầu 104/104 request nhưng coverage 45/46 vì `postman/run_collection.cjs` chỉ chuẩn hóa id dạng số, không nhận UUID của job → sửa regex; lượt 2 đạt 104/104, 46/46, 218/218. Trong lượt chạy, 26 email được API xếp hàng và worker Docker gửi tới Mailpit (0 email gửi trực tiếp). 2 lượt trừ tổng 850.000 VND trên DB demo.
- Sự cố phát hiện khi thử dừng worker: `sh -c "rq worker ..."` không chuyển SIGTERM nên Docker kill cứng, worker không hủy đăng ký và còn được tính là "sống" tới hết TTL mặc định 420 s → API vẫn xếp email vào hàng đợi không ai xử lý. Sửa khi đó: `exec` + `--worker-ttl 60`. Khẳng định khi đó rằng tự phát hiện worker chết sau ~2 phút chưa được kiểm chứng và chưa đúng với `Worker.count`; bản sửa và phép đo ở phiên tiếp nối bên dưới thay thế khẳng định này. Log của worker là log văn bản của RQ, chưa phải JSON như API.

### 27/11/2026, phiên tiếp nối bằng Codex

- Đọc prompt gốc, `HANDOFF_AGENT.md`, tiến độ và lịch sử Git. Nhánh vẫn là `feature/missing-requirements`, HEAD `003189c`, chưa push. Đợt 5 chưa gửi kế hoạch, chưa được duyệt và chưa triển khai. Hai file bàn giao chưa track được giữ nguyên, không đưa vào commit.
- Có sẵn hai thay đổi chưa commit: `app/core/queue.py` và `tests/integration/test_notifications_jobs.py`. Đã báo tình trạng trước khi sửa tiếp. Hoàn tất bản sửa bằng cách kiểm tra key heartbeat còn tồn tại trong Redis thay vì `Worker.count`, không xóa registry dùng chung.
- Xác minh DB thật: 13 bảng / 127 cột / 21 FK, head `20261127_0004`; OpenAPI có 45 operation + `POST /auth/token` ẩn = 46 endpoint. Không thay đổi schema hay API trong bản sửa này.
- Pytest toàn bộ: **125/125 đạt**, 47 unit + 78 integration, không skip; coverage **88,24%** (ngưỡng 40%). Test hồi quy xác nhận registry rỗng → không có worker; tên còn sót nhưng mất key → không có worker; key heartbeat còn TTL → có worker.
- Kiểm chứng worker Docker thật: trước kill `worker_available=True`, TTL còn 99 s; sau `docker compose kill worker`, `worker_available=False` sau **100,2 s**, registry vẫn còn 1 tên và không còn key heartbeat. Đã khởi động lại worker. Sửa comment compose và mô tả kiến trúc theo phép đo; không khẳng định phát hiện ngay worker chết. Với worker rảnh, mã RQ 3.0 đặt TTL heartbeat = `worker_ttl + 60` (120 s khi cấu hình 60).
- Newman chạy lại một lượt: **104/104 request, 46/46 endpoint, 218/218 assertion**, không lỗi; gồm email reset qua Mailpit, 2FA và job xuất file qua worker Docker. Báo cáo `postman/results/latest.*` đã cập nhật. Lượt chạy tạo hóa đơn riêng và trừ thêm 425.000 VND từ tài khoản demo theo thiết kế collection; không reset số dư. Cảnh báo deprecation Node/Newman không làm thất bại lượt chạy. Không có migration hay biến môi trường mới trong bản sửa này.

## Kế hoạch Đợt 5 — đã duyệt ngày 27/11/2026

Người dùng đã trả lời **“duyệt kế hoạch Đợt 5, làm đi”** trước khi triển khai. Phạm vi schema/API dưới đây được duyệt; không thêm bảng.

| Phần | File dự kiến | Nội dung và kiểm chứng |
|---|---|---|
| 10 | `app/core/` (mã hóa và OTP), `app/config.py`, `app/models/entities.py`, `app/repositories/customer_repository.py`, các repository đọc hồ sơ liên quan, `scripts/seed_data.py`, `scripts/seed_bulk.py`, `alembic/versions/20261127_0005_*.py`, `.env.example`, `compose.yaml`, CI, test | Thêm thư viện mã nguồn mở `cryptography`; Fernet cho CCCD/SĐT, HMAC-SHA256 cho tra cứu/UNIQUE. Khóa riêng `DATA_ENCRYPTION_KEY`, `DATA_HASH_KEY`, `OTP_HASH_KEY` đọc từ môi trường. Mã OTP/token reset mới dùng khóa riêng, mã cũ chỉ được xác minh trong thời hạn vốn có. Kiểm tra dữ liệu cũ/seed lớn, trùng CCCD/SĐT, masking, upgrade/downgrade trên DB test trước khi nâng DB demo. |
| 11 | `app/templates/dashboard.html`, `app/static/dashboard.js`, `app/static/dashboard.css`, `app/main.py`, `app/core/middleware.py`, router/service/repository/schema báo cáo, test | HTML do FastAPI phục vụ, Chart.js CDN cố định phiên bản, không React/Node/build. Dùng lại báo cáo/tài khoản/giao dịch/sao kê hiện có; JWT chỉ trong bộ nhớ; xử lý 2FA và đăng xuất. Báo cáo tổng hợp do backend tính; DOM dùng `textContent`, CSP riêng cho dashboard. ADMIN/EMPLOYEE có biểu đồ giao dịch và số khách chờ KYC. |
| 12 | README, `docs/API_GUIDE.md`, `DATABASE.md`, `ARCHITECTURE.md`, `SRS.md`, `USE_CASES.md`, `FLOWS.md`, `BAO_VE_BACKEND.md`, `DEPLOYMENT.md`, sơ đồ, `docs/DEMO_SCRIPT.md`, script/collection Postman | Sửa thông tin lỗi thời, xuất lại ERD từ DB, phân biệt hash/mã hóa và hướng dẫn HTTPS/khóa; kịch bản demo 5–10 phút. Thêm request/assertion cho endpoint mới, pytest sau từng phần, Newman cuối đợt; mỗi phần commit riêng, không push. |

Thay đổi schema/API đề xuất và lý do (cần duyệt trước migration):

| Loại | Tên | Lý do |
|---|---|---|
| Đổi kiểu cột hiện có | `customers.identity_number`, `customers.phone` → `TEXT` | Ciphertext Fernet dài hơn giới hạn 30/20 ký tự hiện tại; giữ tên cột, chuyển dữ liệu cũ và có downgrade giải mã. |
| Hai cột mới, UNIQUE/NOT NULL | `customers.identity_number_hash`, `customers.phone_hash` (`CHAR(64)`) | Fernet sinh ciphertext ngẫu nhiên nên UNIQUE/tra cứu phải chuyển sang blind index HMAC; giữ quy tắc không trùng CCCD/SĐT. Không thêm bảng. |
| Endpoint HTML | `GET /dashboard` | Đề Phần 11 yêu cầu giao diện duy nhất do FastAPI phục vụ. |
| Endpoint báo cáo tổng hợp | `GET /api/v1/reports/staff/dashboard` (ADMIN/EMPLOYEE) | Trả số liệu theo loại/tháng và số khách chờ KYC từ các repository hiện có. Báo cáo admin hiện chỉ cho ADMIN và JSON chỉ có tổng; endpoint này đáp ứng dashboard nhân viên mà giữ nguyên quyền của API admin hiện có, không gửi toàn bộ giao dịch về JS để tự tính. |

Kết quả triển khai khớp kế hoạch: **13 bảng / 129 cột / 21 FK / 48 endpoint**, head `20261127_0005` (đã đo từ PostgreSQL và OpenAPI, đối chiếu collection).

### 27/11/2026, Đợt 5 — Phần 10

- Hoàn tất Fernet cho CCCD/SĐT, `identity_number_hash`/`phone_hash` UNIQUE NOT NULL bằng HMAC có tên trường; đổi hai cột ciphertext sang TEXT. Lý do và phạm vi đã được người dùng duyệt trước migration. Không thêm bảng hoặc API. Repository giải mã thành `CustomerRow`, các view staff/export vẫn che thông tin; seed nhỏ/lớn ghi ciphertext và blind index.
- Thêm `cryptography==50.0.2`, cấu hình 3 khóa độc lập; lệnh `python -m scripts.generate_local_keys` chỉ điền khóa thiếu vào `.env` bị ignore, không in khóa/không thay khóa có sẵn. Đã tạo khóa local, không commit. Compose backend/worker dùng cùng khóa; CI sinh khóa tạm. Tài liệu phân biệt Fernet/HMAC/Argon2 và HTTPS trong `DEPLOYMENT.md`.
- OTP/token reset mới có prefix `v2$`, HMAC bằng `OTP_HASH_KEY`; legacy không prefix kiểm tra bằng JWT secret cũ với hạn dùng/consumed/attempts giữ nguyên. Downgrade về 0004 thu hồi mã v2 chưa dùng vì app cũ không kiểm tra được; không thể khôi phục plaintext OTP từ hash.
- Migration test với 510 khách bulk + 20 demo: 530 hồ sơ qua nhiều lô, hạ/nâng giữ nguyên bản rõ và toàn bộ năm bảng tài chính. DB demo đã nâng: **138 hồ sơ được mã hóa**, kiểm tra giải mã khớp trước nâng và năm bảng tài chính không đổi; `alembic check` không có operation mới. Worker cũ được dừng trước khi nâng; sẽ build lại cùng backend mới.
- Test thêm 5 unit + 5 integration. Lượt đầy đủ hợp lệ đầu: 134 đạt, 1 lỗi do fixture test expiry vi phạm CHECK `expires_at > created_at`; sửa fixture (lùi cả created_at), chạy lại **135/135 đạt, 52 unit + 83 integration, coverage 88,25%**. Các test cũ vẫn đạt.
- Sự cố kiểm thử: một lượt chạy bị khởi động chồng trên cùng DB test, gây deadlock fixture; đã dừng lượt chồng và chạy lại tuần tự. Không dùng kết quả lượt đó để báo đạt, không ảnh hưởng DB demo. Phần 11 có một số file giao diện chuẩn bị riêng, chưa đưa vào commit Phần 10.

### 27/11/2026, Đợt 5 — Phần 11

- Thêm `GET /dashboard` (HTML tĩnh, JS/CSS riêng, Chart.js 4.5.1 từ jsDelivr có SRI) và `GET /api/v1/reports/staff/dashboard` (ADMIN/EMPLOYEE, tổng/loại/tháng/KYC chờ). Dùng lại ReportRepository/ReportService, tài khoản/giao dịch/báo cáo cá nhân/sao kê; API admin hiện có vẫn giữ quyền ADMIN. Không migration/bảng/cột mới.
- JWT chỉ trong closure JavaScript, không cookie/localStorage/sessionStorage; xử lý 2FA, logout và reload, bỏ qua response của phiên đã thoát. DOM dữ liệu dùng `textContent`; CSP cho dashboard chỉ cho script từ self/jsDelivr, không inline. Các phép tổng hợp tài chính ở backend; JavaScript chỉ định dạng và vẽ biểu đồ.
- Customer có 4 chỉ số, biểu đồ loại/tháng, tài khoản/số dư, 10 giao dịch gần đây và tải sao kê PDF/XLSX/CSV/HTML; staff có chỉ số giao dịch và KYC chờ, biểu đồ loại/trạng thái và theo tháng. Nếu CDN lỗi, vẫn hiện số liệu bằng chữ và cảnh báo.
- Pytest **137/137**, 52 unit + 85 integration, coverage **88,37%**. Hai test mới kiểm HTML/CSP và số liệu/quyền staff, xác nhận EMPLOYEE vẫn không gọi được báo cáo admin cũ. Postman đã thêm 5 request + assertion, collection hiện 109 request phủ 48 endpoint (chạy Newman ở cuối Phần 12).
- Chromium headless thực tế: 3 vai trò, Chart.js CDN thật, tải PDF có chữ ký `%PDF-`, mobile 390 px không tràn trang, storage rỗng, bật/xác nhận/tắt 2FA cho kh0001 (đã trả về tắt), reload yêu cầu đăng nhập lại; không lỗi JavaScript. Test CDN bị chặn vẫn có số liệu, nội dung giao dịch có `<img onerror>` hiện nguyên văn, không tạo node ảnh/thực thi script. Đã xem ảnh desktop/mobile để kiểm tra bố cục. Lượt đầu phát hiện grid biểu đồ tràn mobile, đã sửa `min-width:0` và chạy lại đạt. Sửa lỗi thiếu ngoặc cấu hình chart được phát hiện bởi `node --check` trước QA.
- Docker build backend + worker mới thành công; worker được tạo lại với bộ khóa mới. Playwright/Chromium chỉ cài trong môi trường local phục vụ QA, không thêm vào dependency runtime hoặc dựng frontend Node.

### 27/11/2026, Đợt 5 — Phần 12

- Cập nhật README, API_GUIDE (tên sau gộp API_USAGE_GUIDE), DATABASE (tên sau gộp DATABASE_DICTIONARY), ARCHITECTURE, SRS, USE_CASES, FLOWS, BAO_VE_BACKEND và Postman README. Sửa các khẳng định lỗi thời về reset/2FA/RQ, số endpoint, quyền của OAuth2 khi bật 2FA, biểu diễn Decimal và giới hạn thu hồi JWT theo giây. DEPLOYMENT đã được cập nhật khóa/upgrade/downgrade/HTTPS trong Phần 10.
- Thêm `docs/DEMO_SCRIPT.md`: video 8–9 phút, từng bước có thời gian, URL, thao tác và lời thoại. Bao gồm dashboard, sao kê, chuyển tiền/OTP, hóa đơn, staff/KYC, 2FA, job/thông báo, giải thích mã hóa, bằng chứng test và giới hạn.
- Xuất từ DB thật: DBML + ChartDB JSON + Mermaid ERD cùng exporter, **13 bảng / 129 cột / 21 FK**. Thêm renderer PNG từ metadata (Playwright tùy chọn ở local), đã xem ảnh đầy đủ 13 bảng. PNG là sơ đồ dựng từ metadata, không phải screenshot tab ChartDB của người dùng. Từ điển đủ 129 tên cột, kiểu timezone là TIMESTAMPTZ.
- Cập nhật reset-password-flow/background-job-flow theo `otp_codes` và Redis/RQ, sửa login 2FA, kiến trúc và use case. Chromium tải Mermaid 11.12.2 và parse **14/14 sơ đồ đạt**. Rà **12 tài liệu Markdown, 0 link local chết**; API_GUIDE mô tả đủ **48/48 operation**.
- Phát hiện lỗi cũ ngoài mã hóa: `chartdb-sync.js` còn kiểm 124 cột và revision cũ nên từ chối schema mới. Sửa sang 129 và revision 0005. Kiểm trong IndexedDB thật của Chromium (context riêng): 13/129/21, FK hợp lệ, giữ ID table/field cũ, backup trước thay, chạy lại không đổi và không ảnh hưởng sơ đồ khác. Không thao tác profile/trang ChartDB đang mở của người dùng.
- Newman cuối đợt: **109/109 request, 48/48 endpoint, 229/229 assertion**. Báo cáo mới trong `postman/results/latest.*`. Một lượt Đợt 5 trừ thêm **425.000 VND** từ tài khoản demo và tạo dữ liệu kiểm thử như thiết kế; không reset số dư. Các lượt browser QA chỉ đọc/xuất file, bật/tắt 2FA kh0001 đã trả về tắt.
- Pytest cuối Phần 12: **137/137 đạt**, 52 unit + 85 integration, coverage **88,37%**; chạy riêng `pytest tests/unit` **52/52** không cần DB. Các 18 test baseline vẫn đạt. Docker build backend/worker thành công; container image health và dashboard đều 200. Job customers_export chạy qua worker Docker thật: CSV có thông tin đã che, không có ciphertext hoặc blind index.
- Đối soát DB demo: **116 tài khoản / 10.090 bút toán khớp**, có 20 cảnh báo lịch sử demo (2 tài khoản có opening balance trước ledger, 18 tài khoản không có ledger); không phải lỗi đối soát. Lệnh đầu lỗi encoding stdout CP1252, chạy lại bằng `python -X utf8 -m scripts.reconcile_balances` đạt. Khi cập nhật tài liệu qua pipeline PowerShell đã phát hiện dấu tiếng Việt bị thay bằng `?`; hủy đúng các sửa tài liệu của phiên và áp dụng lại từ script UTF-8, đã kiểm lại nội dung. Không thay file bàn giao chưa track.
- Secret scan các file mới/sửa: không có giá trị 3 khóa local hoặc JWT thật; `git diff --check` đạt. Không commit `.env`, dump DB, token, ảnh có dữ liệu cá nhân hoặc file download QA; các artifact QA này chỉ ở `.venv` bị ignore.

## Bàn giao sau Đợt 5

- Code hoàn thành Phần 0–12; những mục Xong có hạn chế ở các đợt cũ vẫn giữ ghi chú, không tự tuyên bố CI đã chạy trên GitHub.
- Commit theo phần: `229cf9c` (mã hóa), `128ba12` (dashboard), `fc07f8b` (tài liệu Phần 12). Nhánh `feature/missing-requirements`, **không push**.
- Migration: `python -m alembic upgrade head`; hạ mã hóa bằng `python -m alembic downgrade 20261127_0004` với đúng khóa, dừng app/worker và backup trước. Hạ cấp trả CCCD/SĐT về bản rõ và thu hồi OTP v2 chưa dùng. Schema và các cột mới đã được duyệt trước migration.
- Biến mới: `DATA_ENCRYPTION_KEY`, `DATA_HASH_KEY`, `OTP_HASH_KEY`. Lệnh `python -m scripts.generate_local_keys` đã chạy local; chỉ điền khóa thiếu, không in/đổi khóa cũ. Khi cài mới sau pip install, copy mẫu .env một lần rồi chạy lệnh này; khi DB đã mã hóa không tạo lại hoặc chép đè khóa. Khóa thật không nằm trong Git.
- Demo: mở `/dashboard`, dùng kh0001 để thấy biểu đồ 12 tháng, dùng admin/employee để xem báo cáo/KYC chờ; hướng dẫn đầy đủ ở `DEMO_SCRIPT.md`. API export và các luồng reset/2FA/job còn dùng Swagger/Postman theo API_GUIDE, không mở rộng dashboard thành app giao dịch.
- Giới hạn: CI GitHub chưa chạy vì chưa push; liên ngân hàng/SMS là mock; chưa có xoay khóa tự động; Chart.js cần CDN để vẽ (mất CDN vẫn có số liệu); JWT thu hồi theo giây; worker chết có độ trễ heartbeat, log RQ còn văn bản; chưa refresh token, idempotency hoặc tự dọn PENDING. Đây là các giới hạn có ghi rõ, không phải hạng mục Đợt 5 bị bỏ dở.

### 27/11/2026, chuẩn bị Postman Desktop và dọn repo

- Người dùng yêu cầu test trên Postman đang mở và dọn phần thừa. Xác nhận process Postman đang chạy, API health kết nối DB, Redis/Mailpit/worker hoạt động. Phiên này không có `node_repl` mà skill computer-use yêu cầu; tìm tích hợp Postman không có kết quả. Không thao tác hoặc tự nhận đã chạy Postman GUI.
- `scripts.run_postman_tests --prepare-only` tạo thêm `.venv/postman.local.collection.json` cho Desktop: cùng 109 request/assertion, request 83 nhúng CSV mẫu trong multipart raw để không phụ thuộc đường dẫn hoặc quyền đọc file của Postman. Collection public và Newman vẫn giữ cách upload file gốc. Sửa comment cũ nói chưa có API tạo invoice. Hướng dẫn Import trong `postman/README.md` đã cập nhật.
- Test mới gửi đúng body multipart Desktop qua FastAPI: 4 dòng hợp lệ, dry_run, không tạo hóa đơn. Toàn bộ pytest **138/138**, 52 unit + 86 integration, coverage **88,37%**. Smoke bằng Newman engine chỉ đăng nhập admin + import dry_run: **2 request / 4 assertion đạt**, không chạy thêm bộ chuyển tiền/thanh toán. Báo cáo 109/109 và 229/229 trong `postman/results` vẫn là lượt toàn bộ Đợt 5, không thay bằng lượt smoke này.
- Chuẩn bị mới hóa đơn `INV-PM-B1F1BF8BE47A` và environment/collection local để người dùng Run trong Desktop. Chưa trừ tiền khi prepare; Run cả bộ sẽ thực hiện giao dịch tổng giảm nguồn 425.000 VND như README. Không reset số dư hoặc dữ liệu hiện tại.
- Dọn ra ngoài repo **33 mục cũ**: 2 file bàn giao chưa track (nội dung trạng thái cũ đã bị PROGRESS thay thế), bản sao source trước compact, profile Chromium kiểm thử, helper/bundle ChartDB tải tạm, log/PID cũ, ảnh/PDF/QA script và dump DB dự phòng. Chuyển thêm **18 thư mục cache** cùng file coverage và log test cuối; **53 mục** có manifest, kiểm tra tất cả đường dẫn dự phòng tồn tại.
- Bản dự phòng nằm tại `D:\PTPMHDV\online_banking_backups\cleanup-20261127-215959` (ngoài repo), file `manifest.json` lưu đường dẫn gốc/đích để phục hồi. Giữ nguyên source app/test/migration, tài liệu còn đúng, ChartDB, Postman/results, `.env`, các khóa, database, dependency `.venv`, Newman runner và log/PID của server đang chạy. Hai module export lại import nhỏ trong app được giữ theo ràng buộc không xóa code app và tránh phá import tương thích.

### 27/11/2026, refactor phân lớp theo use case

- `app/` chia thành `application`, `domain`, `infrastructure`, `di`; file nghiệp vụ đặt tên tiếng Việt không dấu. Các mục phía trên ghi đường dẫn tại thời điểm đó (`app/services`, `app/repositories`, `app/core`, `app/common`, `app/api`), nay đã được thay. Hai module export lại `app/core/config.py` và `app/core/database.py` đã xóa vì không còn nơi dùng.
- OpenAPI trước và sau giống nhau; không đổi schema (`alembic check` sạch). Pytest 142/142, coverage 89,65%. Build image và chạy thử API + worker với 3 loại job xuất file đều hoàn tất.
- Cần build lại cả `backend` và `worker` cùng lúc: `docker compose up --build -d`.


### 27/11/2026, đổi tên file sang tiếng Anh

- Tên file/module trong `app/` chuyển từ tiếng Việt không dấu sang tiếng Anh; `docs/BAO_VE_BACKEND.md` đổi thành `docs/BACKEND_DEFENSE.md`. Tên class, hàm, biến và API giữ nguyên. Các mục phía trên ghi tên file tại thời điểm đó.
- Cần build lại cả `backend` và `worker` cùng lúc: `docker compose up --build -d`.

## Đổi cây thư mục theo template job_portal (27/11/2026)

- Backend chuyển vào `src/backend/`; `alembic/` thành `migrations/`; `compose.yaml` thành `docker-compose.yml`.
- `app/infrastructure/http` thành `app/api`; `config.py`, `logging.py` vào `app/core`; `infrastructure/db` thành `infrastructure/persistence`, model tách theo nhóm; `application/use_cases/<nghiệp vụ>` thành `application/<nghiệp vụ>`, `services` thành `common`; `di/application.py` gộp vào `main.py`.
- Tài liệu chia thư mục con trong `docs/`; Postman vào `docs/postman/`. Các mục phía trên ghi đường dẫn tại thời điểm đó.
- Không đổi logic hay schema: pytest 142/142, `alembic check` sạch.
