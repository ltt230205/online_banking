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
| 3 | 6 | Template sao kê và PDF | Xong | (commit Phần 6) | ReportLab + DejaVu Sans; 2 endpoint mới + `format=` cho báo cáo admin |
| 3 | 7 | Nhập/xuất Excel/CSV, tìm kiếm, sắp xếp | Đang làm | | |
| 4 | 8 | Đặt lại/đổi mật khẩu, 2FA | Chưa làm | | |
| 4 | 9 | Thông báo in-app và hàng đợi | Chưa làm | | |
| 5 | 10 | Mã hóa dữ liệu khi lưu | Chưa làm | | |
| 5 | 11 | Dashboard tài chính | Chưa làm | | |
| 5 | 12 | Tài liệu, Postman, kịch bản demo | Chưa làm | | |

## Số liệu mới nhất

Đo ngày 27/11/2026, cuối Đợt 2 (sau commit Phần 5).

| Chỉ số | Giá trị | Cách đo |
|---|---|---|
| pytest | 94/94 đạt: 47 unit + 47 integration (18 test cũ đạt đủ) | `TEST_POSTGRES_DB=online_banking_test_claude`, Redis local đang chạy |
| Coverage `app/` | 89,5% (toàn bộ), 40,1% (chỉ unit) | `pytest --cov`, ngưỡng CI 40% áp cho lượt toàn bộ |
| Postman/Newman | 71/71 request, 32/32 endpoint, 143/143 assertion | Lượt 27/11/2026 20:1x (`postman/results/latest.md`), backend local `--reload`, rate limit bật trên Redis |
| Bảng | 13 (không tính `alembic_version`) | Không đổi |
| Cột | 124 | Không đổi |
| Khóa ngoại | 21 | Không đổi |
| Endpoint | 32 | 31 trong OpenAPI + `/auth/token` ẩn; mới: `GET /api/v1/catalogs` |
| Migration head | `20261126_0002` | Không đổi |
| Dữ liệu demo | 23.566 bản ghi (13 bảng), 7.830 giao dịch | Sau seed bulk 100 × 12 |

## Bảng, cột, endpoint mới và lý do

| Loại | Tên | Phần | Lý do | Trạng thái |
|---|---|---|---|---|
| Endpoint | `GET /api/v1/catalogs` | 5 | Yêu cầu cache "danh mục" nhưng repo chưa có endpoint danh mục. Trả mã ngân hàng, nhà cung cấp/loại hóa đơn, loại/trạng thái giao dịch; Phần 7 (validate import) và Phần 11 (bộ lọc dashboard) dùng lại. Được duyệt 27/11/2026 | Đã tạo |
| Endpoint | `GET /api/v1/accounts/{id}/statement/export` | 6 | Đề Phần 6 chỉ định; tách khỏi `/statement` vì chỉ CUSTOMER chủ tài khoản được xuất, còn `/statement` cho cả nhân viên xem. `format=html\|pdf\|csv\|xlsx`. Duyệt 27/11/2026 | Đã tạo |
| Endpoint | `GET /api/v1/payments/{id}/receipt` | 6 | Đề Phần 6 chỉ định (biên lai PDF). Duyệt 27/11/2026 | Đã tạo |
| Tham số | `format=json\|pdf\|csv\|xlsx` trên `GET /admin/reports/transactions` | 6, 7 | Xuất báo cáo admin bằng endpoint có sẵn, không tạo endpoint mới | Đã tạo |
| Endpoint | `POST /api/v1/admin/invoices`, `POST /api/v1/admin/invoices/import` | 7 | Đề Phần 7 chỉ định; ADMIN + EMPLOYEE; import lưu dòng hợp lệ, có `dry_run`. Duyệt 27/11/2026 | Kế hoạch |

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
