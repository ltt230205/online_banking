# Hướng dẫn API — Online Banking

Tài liệu mô tả **các endpoint đang được triển khai trong mã nguồn** ([`app/main.py`](../../src/backend/app/main.py), [`app/api/routes/`](../../src/backend/app/api/routes)): mỗi API dùng để làm gì, ai được gọi, dữ liệu cần gửi, kết quả nhận được và kịch bản sử dụng theo nghiệp vụ. Phạm vi gồm 45 endpoint nghiệp vụ dưới `/api/v1` (kể cả `/auth/token` ẩn khỏi OpenAPI) và ba endpoint hệ thống (`/`, `/health`, `/dashboard`), tổng cộng 48. Kiểm thử tự động toàn bộ API: [collection Postman](../postman/README.md).

## Quy ước chung

- URL mặc định khi chạy Docker: `http://localhost:8000`; nếu đổi cổng thì thay phần host tương ứng. Swagger UI: `/docs`; đặc tả OpenAPI: `/openapi.json`.
- Trừ những API ghi rõ **Công khai**, client cần đăng nhập rồi gửi header `Authorization: Bearer <access_token>`. Role: `CUSTOMER` (khách hàng), `EMPLOYEE` (nhân viên), `ADMIN` (quản trị viên).
- Body request/response dùng JSON, trừ `POST /api/v1/auth/token` dùng form `application/x-www-form-urlencoded`. ID nghiệp vụ là **số nguyên**, job_id là UUID; số tiền Decimal được trả thành chuỗi JSON để giữ chính xác (client cũng có thể gửi chuỗi thập phân); ngày dùng `YYYY-MM-DD`, thời điểm dùng ISO 8601.
- Các danh sách `/transactions`, `/invoices`, `/admin/customers`, `/admin/users`, `/admin/accounts` dùng `page` (mặc định 1), `page_size` (mặc định 20, tối đa 100) và trả `{items, page, page_size, total}`; `total` đếm mọi dòng khớp bộ lọc. Cùng hỗ trợ `q` (tìm không phân biệt hoa thường, tối đa 100 ký tự; `%` và `_` được hiểu theo nghĩa đen) và `sort=field` hoặc `sort=-field` (giảm dần) với danh sách cột cho phép ghi trong Swagger; cột ngoài danh sách trả `422 INVALID_QUERY`.
- Xuất file bằng tham số `format=` trên endpoint có sẵn: `/transactions` và `/admin/customers` nhận `csv|xlsx` (giữ bộ lọc/sắp xếp, bỏ phân trang, tối đa 10.000 dòng, quá thì `422 EXPORT_TOO_LARGE`); `/admin/reports/transactions` nhận `pdf|csv|xlsx`. CSV là UTF-8 có BOM để Excel đọc đúng tiếng Việt.
- `POST` tạo bản ghi thường trả `201`, `DELETE /payees/{payee_id}` trả `204` không có body; những GET/PUT/POST còn lại thường trả `200`.
- Đăng ký chỉ tạo hồ sơ `KYC=PENDING`, **không tự tạo tài khoản ngân hàng hoặc hóa đơn**. Muốn thử chuyển khoản/thanh toán cần dữ liệu seed hoặc dữ liệu được tạo sẵn trong DB; xem [README](../../README.md#seed-data).

## Danh mục 48 endpoint

### Hệ thống và xác thực (11)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 1 | `GET /` | Công khai | Giới thiệu ứng dụng, trả `message`, đường dẫn `docs` và `openapi`. |
| 2 | `GET /health` | Công khai | Kiểm tra kết nối DB; trả `status: ok`, `database: connected`, hoặc lỗi `503`. |
| 3 | `POST /api/v1/auth/register` | Công khai | Đăng ký khách hàng. Body: `username`, `password`, `email`, `phone`, `full_name`, `date_of_birth`, `identity_number`, `address?`. Trả `user_id`, `customer_id`, `username`, `kyc_status`. |
| 4 | `POST /api/v1/auth/login` | Công khai, 10 lần/phút/IP | Đăng nhập bằng JSON `{username, password}`; trả `access_token`, `token_type: bearer`. Nếu user đã bật 2FA: `access_token: null`, `two_factor_required: true`, `challenge_id` và OTP được gửi qua kênh `OTP_CHANNEL` (development có thêm `development_otp`); gọi tiếp #41. |
| 5 | `POST /api/v1/auth/token` | Công khai | Đăng nhập bằng form `username`, `password` cho nút **Authorize** của Swagger; user bật 2FA nhận 401 TWO_FACTOR_REQUIRED và phải dùng login JSON + login/2fa. Endpoint này có trong code nhưng **ẩn khỏi OpenAPI/Swagger**. |
| 31 | `GET /api/v1/auth/me` | Đã đăng nhập | Trả `id`, `username`, `email`, `status`, `role_name` từ database hiện tại; không trả hash mật khẩu. Số 31 giữ nguyên thứ tự đánh số các API đã có trong tài liệu. |
| 37 | `POST /api/v1/auth/forgot-password` | Công khai, 3 lần/phút/IP | Body `{email}`. **Luôn trả 200 cùng một thông điệp** dù email có tồn tại hay không. Nếu là tài khoản ACTIVE: thu hồi token reset cũ, tạo token mới (lưu HMAC trong `otp_codes`, purpose `PASSWORD_RESET`, 15 phút, dùng một lần) và gửi qua email. |
| 38 | `POST /api/v1/auth/reset-password` | Công khai, 5 lần/phút/IP | Body `{token, new_password}` (chính sách mật khẩu như đăng ký). Token sai/đã dùng `400 INVALID_RESET_TOKEN`, hết hạn `400 RESET_TOKEN_EXPIRED`. Thành công: đặt `password_changed_at`, **JWT có iat trước password_changed_at bị từ chối** (`401 TOKEN_REVOKED`, độ phân giải 1 giây; JWT cùng giây vẫn có thể hợp lệ), gửi email thông báo. |
| 39 | `POST /api/v1/auth/change-password` | Đã đăng nhập, 5 lần/phút/IP | Body `{current_password, new_password}`. Sai mật khẩu hiện tại `401`, trùng mật khẩu cũ `422 PASSWORD_UNCHANGED`. Trả **token mới**; JWT cũ hơn password_changed_at bị thu hồi (độ phân giải 1 giây). |
| 40 | `PUT /api/v1/auth/2fa` | Đã đăng nhập | Body `{enabled, password}`; trả `{two_factor_enabled}`. Gửi email thông báo. |
| 41 | `POST /api/v1/auth/login/2fa` | Công khai, 10 lần/phút/IP | Body `{challenge_id, otp}` lấy từ response đăng nhập; đúng OTP thì trả `access_token`. Mã dùng một lần, tối đa 5 lần sai. |

Mật khẩu đăng ký dài 8–128 ký tự, có chữ hoa, chữ thường và chữ số. `username` dài 3–50 ký tự (chữ, số, `_`, `.`, `-`). Email phải hợp lệ. Tài khoản đăng ký cần được `ADMIN` hoặc `EMPLOYEE` duyệt KYC trước khi giao dịch.

### Khách hàng, tài khoản và sao kê (5)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 6 | `GET /api/v1/customers/me` | Đã đăng nhập; cần hồ sơ khách hàng | Xem hồ sơ của mình: mã khách hàng, họ tên, liên hệ, trạng thái/thời điểm KYC, `version`; số giấy tờ được che một phần. Người dùng không có hồ sơ khách hàng nhận `404`. |
| 7 | `GET /api/v1/accounts` | `CUSTOMER` | Liệt kê tài khoản **của mình**; mỗi phần tử có `id`, số tài khoản, loại, số dư, tiền tệ, trạng thái, ngày tạo. |
| 8 | `GET /api/v1/accounts/{account_id}` | Đã đăng nhập | Xem một tài khoản. `CUSTOMER` chỉ xem tài khoản của mình; `ADMIN`/`EMPLOYEE` có thể xem tài khoản khác. |
| 9 | `GET /api/v1/accounts/{account_id}/balance` | Đã đăng nhập | Lấy `account_number`, `balance`, `currency`; áp dụng cùng kiểm tra quyền như API #8. |
| 10 | `GET /api/v1/accounts/{account_id}/statement` | Đã đăng nhập | Sao kê theo `from_date`, `to_date` (ISO 8601, mặc định 30 ngày gần nhất). Trả số dư đầu/cuối kỳ và các dòng `date`, `transaction_code`, `description`, `debit`, `credit`, `balance`. `from_date` phải trước `to_date`. |

### Người thụ hưởng và hóa đơn (5)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 11 | `GET /api/v1/payees` | `CUSTOMER` | Liệt kê người thụ hưởng của mình, gồm tên gợi nhớ, tên/số tài khoản, mã ngân hàng và cờ `is_internal`. |
| 12 | `POST /api/v1/payees` | `CUSTOMER` | Thêm người thụ hưởng. Body: `name`, `bank_name`, `account_number`, `nickname?`; trả bản ghi đã tạo. `bank_name` được lưu thành mã ngân hàng viết hoa. |
| 13 | `DELETE /api/v1/payees/{payee_id}` | `CUSTOMER` | Xóa mềm người thụ hưởng của mình; trả `204`, không có body. |
| 14 | `GET /api/v1/invoices` | `CUSTOMER` | Hóa đơn của mình (phân trang), lọc `status`, tìm `q` theo mã hóa đơn/nhà cung cấp/mã tham chiếu/kỳ, sắp xếp `due_date` (mặc định), `amount`, `status`, `billing_period`, `invoice_code`, `provider_code`. |
| 15 | `GET /api/v1/invoices/{invoice_id}` | `CUSTOMER` | Xem chi tiết một hóa đơn của mình. |

### Chuyển khoản và thanh toán (4)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 16 | `POST /api/v1/transfers` | `CUSTOMER`, KYC `VERIFIED` | Tạo yêu cầu chuyển khoản. Body: `source_account_id`, `destination_account_number`, `bank_code`, `amount > 0`, `description?`. Trả `transaction_id`, `status: PENDING`, `message`, `development_otp?`; **chưa trừ tiền**. |
| 17 | `POST /api/v1/transfers/{transaction_id}/verify-otp` | `CUSTOMER`, chủ tài khoản nguồn | Body `{ "otp": "123456" }`; OTP đúng thì thực hiện chuyển khoản, cập nhật số dư/ledger và trả chi tiết giao dịch. |
| 18 | `POST /api/v1/payments` | `CUSTOMER`, KYC `VERIFIED` | Khởi tạo thanh toán hóa đơn. Body: `invoice_id`, `account_id`; trả `payment_id`, `status: PENDING`, `message`, `development_otp?`; **chưa trừ tiền**. |
| 19 | `POST /api/v1/payments/{payment_id}/verify-otp` | `CUSTOMER`, chủ hóa đơn/tài khoản | Body `{ "otp": "123456" }`; OTP đúng thì trừ tiền, đánh dấu hóa đơn `PAID`, trả `payment_id`, `transaction_id`, `status`, `amount`. |

`bank_code` là `OUR_BANK` hoặc `LOCAL` thì chuyển nội bộ giữa hai tài khoản trong hệ thống; mã khác đi qua **cổng liên ngân hàng mock**, không phải ngân hàng thật. Chỉ được dùng tài khoản nguồn đang `ACTIVE`, thuộc chính khách hàng và đủ số dư; hóa đơn phải `UNPAID`. OTP gồm 6 chữ số, hiệu lực 5 phút và tối đa 5 lần nhập sai. `development_otp` chỉ có giá trị trong môi trường `APP_ENV=development` để demo; không nên dựa vào trường này ở production. Hai bước tạo và xác thực là hai request riêng; phần cập nhật số dư và trạng thái trong bước xác thực được xử lý theo transaction của service.

### Lịch sử giao dịch và báo cáo khách hàng (4)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 20 | `GET /api/v1/transactions` | Đã đăng nhập | Danh sách giao dịch có phân trang và lọc `type`, `status`, `from_date`, `to_date`; `q` (mã, nội dung, tài khoản/tên người nhận), `sort` (mặc định `-created_at`), `format=csv\|xlsx`; trả `{items, page, page_size, total}`. `CUSTOMER` chỉ thấy giao dịch của mình, `ADMIN`/`EMPLOYEE` thấy toàn bộ. |
| 21 | `GET /api/v1/reports/me/summary` | `CUSTOMER` | Tổng hợp `total_balance`, `total_income`, `total_expense`, `transaction_count` của khách hàng. |
| 22 | `GET /api/v1/reports/me/expenses-by-category` | `CUSTOMER` | Tổng chi theo loại giao dịch; mỗi dòng `{category, amount}`. |
| 23 | `GET /api/v1/reports/me/monthly-expenses` | `CUSTOMER` | Tổng chi theo tháng; mỗi dòng `{month, amount}`, tháng dạng `YYYY-MM`. |

`transaction_count` trong báo cáo cá nhân đếm các dòng ledger thuộc tài khoản của khách hàng; một lần chuyển khoản có thể tạo dòng ghi nợ và ghi có ở hai tài khoản khác nhau. Dữ liệu báo cáo không nhất thiết trùng `total` của danh sách giao dịch.

### Quản trị và KYC (9)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 24 | `GET /api/v1/admin/customers` | `ADMIN`, `EMPLOYEE` | Hồ sơ khách hàng (phân trang), lọc `kyc_status`, tìm `q` theo mã/họ tên/địa chỉ, `sort`, `format=csv\|xlsx`. **CCCD và số điện thoại đã che** (cả trong file xuất và response duyệt KYC). |
| 25 | `PUT /api/v1/admin/customers/{customer_id}/kyc` | `ADMIN`, `EMPLOYEE` | Duyệt/từ chối KYC. Body `status: VERIFIED \| REJECTED`, `rejection_reason?` (bắt buộc khi từ chối); trả hồ sơ sau cập nhật. |
| 26 | `GET /api/v1/admin/users` | `ADMIN` | User (phân trang), tìm `q` theo username/email, `sort`; trả `id`, `username`, `email`, `status`, `created_at`. |
| 27 | `GET /api/v1/admin/accounts` | `ADMIN`, `EMPLOYEE` | Mọi tài khoản (phân trang), tìm `q` theo số tài khoản/tên/mã khách, `sort` (vd. `-balance`). |
| 35 | `POST /api/v1/admin/invoices` | `ADMIN`, `EMPLOYEE` | Tạo một hóa đơn `UNPAID`. Body: `customer_code`, `invoice_code?` (tự sinh nếu bỏ trống), `provider_code`, `service_type` (`ELECTRICITY`/`WATER`/`INTERNET`/`PHONE`), `customer_reference`, `billing_period?` (`YYYY-MM`), `amount > 0`, `due_date`. Trùng mã `409 INVOICE_CODE_EXISTS`; khách không tồn tại `404`. Ghi audit `INVOICE_CREATED`. |
| 36 | `POST /api/v1/admin/invoices/import` | `ADMIN`, `EMPLOYEE` | multipart `file` (CSV UTF-8 hoặc XLSX, tối đa 2 MB / 5.000 dòng), `dry_run=true` để chỉ kiểm tra. Kiểm tra từng dòng như API tạo một hóa đơn, thêm: khách tồn tại, mã không trùng DB, không trùng trong file, `invoice_code` bắt buộc. Lưu các dòng hợp lệ, trả `rows[]` với `row` (số dòng trong file), `status` `CREATED`/`VALID`/`ERROR`, `errors`. Ghi audit `INVOICE_IMPORTED` hoặc `INVOICE_IMPORT_DRY_RUN`. File mẫu: [invoice_import_sample.csv](../templates/invoice_import_sample.csv). |
| 28 | `POST /api/v1/admin/employees` | `ADMIN` | Tạo nhân viên với `username`, `password`, `email`; trả thông tin user mới, không trả mật khẩu. |
| 29 | `GET /api/v1/admin/reports/transactions` | `ADMIN` | Báo cáo toàn hệ thống: `total_transactions`, `successful_transactions`, `failed_transactions`, `total_transfer_amount`. |
| 30 | `GET /api/v1/admin/audit-logs` | `ADMIN` | Danh sách audit log có phân trang: ai thực hiện (`user_id`), hành động, loại/ID tài nguyên, thời điểm. |

Từ Đợt 3, các danh sách quản trị trả object phân trang có `total` giống `GET /transactions` (trước đó là mảng trơn). `GET /admin/audit-logs` và `GET /payees` vẫn trả mảng.

### Danh mục (1)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 32 | `GET /api/v1/catalogs` | Đã đăng nhập | Dữ liệu tham chiếu cho bộ lọc và validate: `banks` (mã nội bộ `OUR_BANK`/`LOCAL`, mã liên ngân hàng mock), `invoice_providers` (nhà cung cấp + loại dịch vụ đang có hóa đơn), `service_types`, `invoice_statuses`, `transaction_types`, `transaction_statuses`, `account_types`, `kyc_statuses`. Cache Redis 1 giờ. |

### Tài liệu tải về (2 endpoint mới + 1 tham số)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 33 | `GET /api/v1/accounts/{account_id}/statement/export` | `CUSTOMER` chủ tài khoản | Tham số `from_date`, `to_date` (như `/statement`) và `format=pdf` (mặc định) `\|html\|csv\|xlsx`. Dùng lại số liệu của `/statement`: tên ngân hàng, chủ tài khoản, CCCD đã che, số tài khoản, kỳ, số dư đầu kỳ, bảng giao dịch (ngày, mã, nội dung, ghi nợ, ghi có, số dư), tổng, số dư cuối kỳ, thời điểm xuất. PDF dùng font DejaVu Sans (tiếng Việt); CSV có BOM UTF-8; HTML từ template Jinja2 autoescape. Nhân viên nhận 403. |
| 34 | `GET /api/v1/payments/{payment_id}/receipt` | `CUSTOMER` chủ payment | Biên lai PDF: mã thanh toán, mã giao dịch, thời điểm, tài khoản trích nợ, hóa đơn, số tiền, phí. Payment chưa SUCCESS trả `409 PAYMENT_NOT_COMPLETED`. |
| 29 | `GET /api/v1/admin/reports/transactions?format=pdf\|xlsx\|csv` | `ADMIN` | Không có `format` (hoặc `json`) trả JSON như cũ. File gồm tổng quan, thống kê theo loại + trạng thái và 12 tháng gần nhất. |

### Dashboard (2)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 47 | `GET /dashboard` | Công khai | HTML đăng nhập/dashboard; không chứa dữ liệu cá nhân trước xác thực. Token trong bộ nhớ; hỗ trợ 2FA và tải sao kê. |
| 48 | `GET /api/v1/reports/staff/dashboard` | ADMIN, EMPLOYEE | `{summary, breakdown, monthly, pending_kyc_count}`. Breakdown có loại/trạng thái/số lượng/tổng tiền; monthly có tháng/số lượng/tổng tiền thành công trong 12 tháng gần nhất; không trả hồ sơ cá nhân. |

### Thông báo và job nền (5)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 42 | `GET /api/v1/notifications/me` | Đã đăng nhập | Thông báo của chính mình, mới nhất trước; `page`, `page_size`, `unread_only`. Trả `{items, page, page_size, total, unread_count}`; mỗi item có `read_at` và `is_read`. |
| 43 | `POST /api/v1/notifications/{notification_id}/read` | Chủ thông báo | Đánh dấu đã đọc (giữ thời điểm đọc lần đầu); id của người khác trả `404 NOTIFICATION_NOT_FOUND`. |
| 44 | `POST /api/v1/notifications/read-all` | Đã đăng nhập | Đánh dấu mọi thông báo chưa đọc; trả `{marked_read, unread_count: 0}`. |
| 45 | `POST /api/v1/jobs` | Theo loại job | Body `{kind, format, filters}`: `transactions_export` (mọi role, csv/xlsx, CUSTOMER chỉ thấy giao dịch của mình), `customers_export` (ADMIN/EMPLOYEE, csv/xlsx, CCCD che), `admin_report` (ADMIN, pdf/csv/xlsx). Tối đa 100.000 dòng. Trả `202` với `job_id`, `status: queued`; không có worker trả `503 QUEUE_UNAVAILABLE`. |
| 46 | `GET /api/v1/jobs/{job_id}` | Người tạo hoặc ADMIN | Trạng thái (`queued`, `started`, `finished`, `failed`, ...), `rows`, `filename`, `download_url`. `?download=true` trả file khi `finished`, chưa xong `409 JOB_NOT_READY`. Job của người khác hoặc đã hết hạn (1 giờ) trả `404`. |

## Ví dụ luồng sử dụng

1. `POST /auth/register` → nhân viên/quản trị viên `PUT /admin/customers/{id}/kyc` với `VERIFIED` → `POST /auth/login` lấy token.
2. Với tài khoản đã có trong DB: `GET /accounts` để lấy `account_id`, `GET /accounts/{id}/balance` để kiểm tra số dư.
3. Chuyển khoản: `POST /transfers` → lấy `transaction_id` và OTP theo kênh cấu hình → `POST /transfers/{transaction_id}/verify-otp` → xem `GET /transactions` hoặc sao kê.
4. Thanh toán: `GET /invoices` → chọn hóa đơn `UNPAID` → `POST /payments` → `POST /payments/{payment_id}/verify-otp` → kiểm tra hóa đơn, số dư và báo cáo.

Ở các bước trên, thêm tiền tố `/api/v1` vào tất cả đường dẫn nghiệp vụ. Ví dụ đăng nhập bằng JSON:

```http
POST /api/v1/auth/login HTTP/1.1
Content-Type: application/json

{"username":"customer1","password":"<mật khẩu demo trong README>"}
```

Sau đăng nhập, gửi `Authorization: Bearer <access_token>` ở các request cần quyền. Credential seed local và cách khởi động nằm trong [README](../../README.md).

## Lỗi thường gặp

Lỗi do ứng dụng trả về theo dạng:

```json
{"success": false, "error": {"code": "INSUFFICIENT_BALANCE", "message": "Account balance is insufficient"}}
```

Thông thường: `401` thiếu/token sai hoặc hết hạn; `403` sai role, truy cập tài nguyên không được phép hoặc KYC chưa được duyệt; `404` không tìm thấy hồ sơ/tài nguyên; `409` xung đột nghiệp vụ như hóa đơn đã trả, số dư không đủ hay version thay đổi; `422` dữ liệu không hợp lệ (có thêm `error.details` đối với lỗi kiểm tra request); `429` vượt rate limit (`RATE_LIMITED`, xem header `Retry-After`; đăng nhập 10 lần/phút/IP, mỗi `verify-otp` 10 lần/phút/IP); `503` DB không khả dụng tại `/health`. Mã lỗi cụ thể phụ thuộc điều kiện bị vi phạm.

## Gọi API trong Swagger và PowerShell

Để gọi API có bảo vệ trong Swagger, nhấn **Authorize**, nhập username/password của vai trò cần dùng. Swagger gọi `POST /api/v1/auth/token` ở phía sau. Nếu gọi bằng HTTP client khác, gửi `Authorization: Bearer <access_token>` nhận được từ `/auth/login` hoặc `/auth/token`. **Không đoán ID**: lấy `account_id` từ `GET /api/v1/accounts`, vì ID database có thể khác giữa các lần cài đặt.

`POST /api/v1/auth/login` nhận JSON:

```json
{"username":"admin","password":"Admin@123"}
```

`POST /api/v1/auth/token` nhận `application/x-www-form-urlencoded`, **không phải JSON**. Nút Authorize của Swagger gọi endpoint này. Để gọi trực tiếp trong PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://localhost:8000/api/v1/auth/token' -ContentType 'application/x-www-form-urlencoded' -Body @{ username = 'customer1'; password = 'Customer@123' }
```

## Kịch bản sử dụng theo nghiệp vụ

### Kịch bản A — Khách hàng mới đăng ký và được duyệt KYC

1. Gọi `POST /api/v1/auth/register` với thông tin khách hàng duy nhất. Response `201` chứa `customer_id`, `kyc_status: PENDING`.
2. ADMIN/EMPLOYEE đăng nhập, gọi `GET /api/v1/admin/customers?kyc_status=PENDING`, tìm `customer_id` vừa tạo.
3. Gọi `PUT /api/v1/admin/customers/{customer_id}/kyc` với `{"status":"VERIFIED"}`. Nếu từ chối, gửi `{"status":"REJECTED","rejection_reason":"..."}`.
4. Khách hàng đăng nhập và gọi `GET /api/v1/customers/me` để xem kết quả.

**Điều kiện quan trọng:** đăng ký và duyệt KYC **không tự mở tài khoản ngân hàng**. Repo hiện không có endpoint công khai để tạo account; muốn thử chuyển khoản/thanh toán, sử dụng khách hàng có account từ dữ liệu seed. KYC phải là `VERIFIED` để tạo giao dịch.

### Kịch bản B — Khách hàng chuyển 100.000 VND cho tài khoản nội bộ

1. Đăng nhập bằng `POST /api/v1/auth/login`, lấy token CUSTOMER.
2. Gọi `GET /api/v1/accounts`, chọn tài khoản `ACTIVE`; gọi `/accounts/{id}/balance` để ghi số dư trước giao dịch.
3. Tùy chọn gọi `POST /api/v1/payees` để lưu người nhận; API chuyển khoản hiện **không nhận `payee_id`**, nên vẫn phải gửi `destination_account_number` và `bank_code`.
4. Gọi `POST /api/v1/transfers` với `bank_code: "OUR_BANK"` (hoặc `"LOCAL"`) và số tài khoản đích có thật. Lưu `transaction_id` và OTP nhận được ở môi trường development.
5. Gọi `POST /api/v1/transfers/{transaction_id}/verify-otp` với OTP của chính giao dịch đó. Chỉ sau bước này giao dịch thành công và số dư đổi.
6. Kiểm tra `GET /api/v1/transactions?type=INTERNAL_TRANSFER&status=SUCCESS`, `/accounts/{id}/balance` và `/accounts/{id}/statement`.

Chuyển liên ngân hàng dùng `bank_code` khác `OUR_BANK`/`LOCAL`; phần cổng ngân hàng ngoài trong repo hiện là **mô phỏng trả thành công**, không thực hiện giao dịch với ngân hàng thật.

### Kịch bản C — Thanh toán hóa đơn

1. Gọi `GET /api/v1/invoices`; chọn hóa đơn của mình có `status: UNPAID`. Gọi `GET /api/v1/invoices/{invoice_id}` để xác nhận số tiền.
2. Gọi `GET /api/v1/accounts` để lấy `account_id` của tài khoản `ACTIVE` đủ số dư.
3. Gọi `POST /api/v1/payments` với `invoice_id` và `account_id`; lưu `payment_id` cùng OTP **mới**. OTP chuyển khoản không dùng được cho thanh toán.
4. Gọi `POST /api/v1/payments/{payment_id}/verify-otp`. Kiểm tra hóa đơn chuyển `PAID`, số dư giảm, giao dịch xuất hiện trong lịch sử/sao kê.
5. Gọi ba API `/reports/me/...` để xem tổng quan, chi theo loại giao dịch và theo tháng.

Nếu không còn hóa đơn UNPAID, ADMIN/EMPLOYEE tạo qua POST /api/v1/admin/invoices hoặc nhập CSV/XLSX qua /admin/invoices/import. Không gửi lại OTP cho payment đã hoàn tất.

### Kịch bản D — Quản trị và kiểm tra sau giao dịch

ADMIN đăng nhập → xem `admin/users`, `admin/customers`, `admin/accounts` → có thể tạo EMPLOYEE bằng `admin/employees` → sau khi khách hàng giao dịch, xem `admin/reports/transactions` và `admin/audit-logs`. EMPLOYEE được xem danh sách khách hàng/tài khoản và xét duyệt KYC, nhưng không có quyền tạo nhân viên hay xem báo cáo/audit của ADMIN.

## Request mẫu để thực hành

Các giá trị trong ngoặc nhọn `{{...}}` là biến Postman hoặc giá trị lấy từ response trước đó. Không dùng lại username/email/identity đã đăng ký.

```http
POST {{base_url}}/api/v1/auth/register
Content-Type: application/json

{"username":"demo_new_01","password":"Demo@1234","email":"demo_new_01@example.com","phone":"0901234567","full_name":"Nguyen Van Demo","date_of_birth":"2000-01-01","identity_number":"012345678901","address":"Ha Noi"}
```

```http
POST {{base_url}}/api/v1/auth/login
Content-Type: application/json

{"username":"customer1","password":"<mat_khau_seed_trong_cau_hinh>"}
```

```http
POST {{base_url}}/api/v1/payees
Authorization: Bearer {{customer_token}}
Content-Type: application/json

{"name":"Nguyen Van B","bank_name":"OUR_BANK","account_number":"1000000002","nickname":"Nguoi nhan demo"}
```

```http
POST {{base_url}}/api/v1/transfers
Authorization: Bearer {{customer_token}}
Content-Type: application/json

{"source_account_id":{{source_account_id}},"destination_account_number":"1000000002","bank_code":"OUR_BANK","amount":"100000.00","description":"Chuyen khoan demo"}
```

```http
POST {{base_url}}/api/v1/transfers/{{transaction_id}}/verify-otp
Authorization: Bearer {{customer_token}}
Content-Type: application/json

{"otp":"{{transfer_otp}}"}
```

```http
POST {{base_url}}/api/v1/payments
Authorization: Bearer {{customer_token}}
Content-Type: application/json

{"invoice_id":{{invoice_id}},"account_id":{{source_account_id}}}
```

```http
POST {{base_url}}/api/v1/payments/{{payment_id}}/verify-otp
Authorization: Bearer {{customer_token}}
Content-Type: application/json

{"otp":"{{payment_otp}}"}
```

Response của hai API khởi tạo có `status: PENDING` và ID tương ứng (`transaction_id` hoặc `payment_id`). `development_otp` chỉ được trả khi `APP_ENV=development`; OTP có hiệu lực **5 phút**, tối đa **5 lần nhập sai**. Không lưu OTP/token vào tài liệu hoặc commit lên Git.

## Lưu ý khi kiểm thử

- `401` thường là thiếu/sai/hết hạn token; `403` là sai vai trò hoặc khách hàng chưa được KYC khi tạo giao dịch; `404` có thể là ID không tồn tại/không thuộc người gọi; `409` có thể do dữ liệu trùng, số dư thiếu, hóa đơn đã trả hoặc giao dịch đã hoàn tất; `422` thường là body/tham số không hợp lệ.
- Chỉ giao dịch `SUCCESS` có bút toán trong sao kê và báo cáo thu/chi. Khởi tạo `PENDING` không thay đổi số dư.
- `/reports/me/summary.transaction_count` đếm **bút toán giao dịch** trên tài khoản khách hàng, nên không nhất thiết bằng số giao dịch trong `/transactions`.
- `DELETE /payees/{id}` là xóa mềm: bản ghi vẫn có trong database để phục vụ lịch sử, nhưng không còn trong danh sách người thụ hưởng.
- Thứ tự kiểm thử đầy đủ các endpoint, ca âm và đối chiếu số dư trước/sau có trong [collection Postman](../postman/README.md).

## Đối chiếu kết quả sau kịch bản B và C

Gọi lại những API đã dùng (không làm tăng số endpoint khác nhau):

1. `GET /api/v1/accounts/{source_account_id}/balance`: số dư nguồn giảm 100.000 VND cộng với tiền hóa đơn; phí chuyển khoản hiện là 0.
2. Đăng nhập `customer2`, gọi `GET /api/v1/accounts`: tìm tài khoản `1000000002`, rồi gọi `/balance`; số dư tài khoản đích tăng 100.000 VND.
3. Đăng nhập lại `customer1`, gọi `GET /api/v1/invoices/{invoice_id}`: trạng thái phải là `PAID`.
4. Gọi lại `GET /api/v1/payees`: người thụ hưởng đã xóa không còn trong danh sách.

Nếu cần chạy lại kịch bản từ đầu, dùng username/email/identity/phone mới, nhân viên mới và số tài khoản người thụ hưởng mới. Không gọi seed lại để “đặt lại” giao dịch: seed idempotent không hoàn tác các khoản chuyển hoặc thanh toán đã thực hiện.

## Bảo vệ dữ liệu khi lưu

Fernet không đổi contract: CCCD che; staff và file khách hàng che cả SĐT. Không trả blind index/ciphertext/key qua API. OTP/token reset mới dùng HMAC OTP_HASH_KEY, prefix v2$; legacy chỉ dùng trong TTL hiện có, không gia hạn. Xem [DEPLOYMENT.md](../deployment/DEPLOYMENT.md).
