# Giới thiệu toàn bộ API — Online Banking

Tài liệu này mô tả **các endpoint đang được triển khai trong mã nguồn**: mỗi API dùng để làm gì, ai được gọi, dữ liệu cần gửi và kết quả nhận được. Phạm vi gồm 29 endpoint nghiệp vụ dưới `/api/v1` (trong đó `/auth/token` bị ẩn khỏi OpenAPI) và 2 endpoint hệ thống, tổng cộng 31. Để thực hành từng bước, xem [kịch bản sử dụng API](API_USAGE_GUIDE.md), [kịch bản kiểm thử](API_TEST_SCENARIO.md) và [collection Postman](../postman/README.md).

## Quy ước chung

- URL mặc định khi chạy Docker: `http://localhost:8000`; nếu đổi cổng thì thay phần host tương ứng. Swagger UI: `/docs`; đặc tả OpenAPI: `/openapi.json`.
- Trừ những API ghi rõ **Công khai**, client cần đăng nhập rồi gửi header `Authorization: Bearer <access_token>`. Role: `CUSTOMER` (khách hàng), `EMPLOYEE` (nhân viên), `ADMIN` (quản trị viên).
- Body request/response dùng JSON, trừ `POST /api/v1/auth/token` dùng form `application/x-www-form-urlencoded`. ID trong API là **số nguyên**, số tiền là JSON number (kiểu `Decimal` trong Python); ngày dùng `YYYY-MM-DD`, thời điểm dùng ISO 8601.
- Các danh sách có phân trang dùng `page` (mặc định 1) và `page_size` (mặc định 20, tối đa 100), trừ những endpoint trả toàn bộ dữ liệu của chính khách hàng.
- `POST` tạo bản ghi thường trả `201`, `DELETE /payees/{payee_id}` trả `204` không có body; những GET/PUT/POST còn lại thường trả `200`.
- Đăng ký chỉ tạo hồ sơ `KYC=PENDING`, **không tự tạo tài khoản ngân hàng hoặc hóa đơn**. Muốn thử chuyển khoản/thanh toán cần dữ liệu seed hoặc dữ liệu được tạo sẵn trong DB; xem [README](../README.md#seed-data).

## Danh mục 31 endpoint

### Hệ thống và xác thực (6)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 1 | `GET /` | Công khai | Giới thiệu ứng dụng, trả `message`, đường dẫn `docs` và `openapi`. |
| 2 | `GET /health` | Công khai | Kiểm tra kết nối DB; trả `status: ok`, `database: connected`, hoặc lỗi `503`. |
| 3 | `POST /api/v1/auth/register` | Công khai | Đăng ký khách hàng. Body: `username`, `password`, `email`, `phone`, `full_name`, `date_of_birth`, `identity_number`, `address?`. Trả `user_id`, `customer_id`, `username`, `kyc_status`. |
| 4 | `POST /api/v1/auth/login` | Công khai | Đăng nhập bằng JSON `{username, password}`; trả `access_token`, `token_type: bearer`. |
| 5 | `POST /api/v1/auth/token` | Công khai | Đăng nhập bằng form `username`, `password` cho nút **Authorize** của Swagger; kết quả giống `/auth/login`. Endpoint này có trong code nhưng **ẩn khỏi OpenAPI/Swagger**. |
| 31 | `GET /api/v1/auth/me` | Đã đăng nhập | Trả `id`, `username`, `email`, `status`, `role_name` từ database hiện tại; không trả hash mật khẩu. Số 31 giữ nguyên thứ tự đánh số các API đã có trong tài liệu. |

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
| 14 | `GET /api/v1/invoices` | `CUSTOMER` | Liệt kê hóa đơn của mình, gồm nhà cung cấp, loại dịch vụ, kỳ, số tiền, hạn thanh toán và trạng thái. |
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
| 20 | `GET /api/v1/transactions` | Đã đăng nhập | Danh sách giao dịch có phân trang và lọc `type`, `status`, `from_date`, `to_date`; trả `{items, page, page_size, total}`. `CUSTOMER` chỉ thấy giao dịch của mình, `ADMIN`/`EMPLOYEE` thấy toàn bộ. |
| 21 | `GET /api/v1/reports/me/summary` | `CUSTOMER` | Tổng hợp `total_balance`, `total_income`, `total_expense`, `transaction_count` của khách hàng. |
| 22 | `GET /api/v1/reports/me/expenses-by-category` | `CUSTOMER` | Tổng chi theo loại giao dịch; mỗi dòng `{category, amount}`. |
| 23 | `GET /api/v1/reports/me/monthly-expenses` | `CUSTOMER` | Tổng chi theo tháng; mỗi dòng `{month, amount}`, tháng dạng `YYYY-MM`. |

`transaction_count` trong báo cáo cá nhân đếm các dòng ledger thuộc tài khoản của khách hàng; một lần chuyển khoản có thể tạo dòng ghi nợ và ghi có ở hai tài khoản khác nhau. Dữ liệu báo cáo không nhất thiết trùng `total` của danh sách giao dịch.

### Quản trị và KYC (7)

| # | Method và đường dẫn | Quyền | Ý nghĩa và dữ liệu chính |
|---:|---|---|---|
| 24 | `GET /api/v1/admin/customers` | `ADMIN`, `EMPLOYEE` | Danh sách hồ sơ khách hàng; hỗ trợ `page`, `page_size`, `kyc_status?`. Trả mảng `CustomerResponse`. |
| 25 | `PUT /api/v1/admin/customers/{customer_id}/kyc` | `ADMIN`, `EMPLOYEE` | Duyệt/từ chối KYC. Body `status: VERIFIED | REJECTED`, `rejection_reason?` (bắt buộc khi từ chối); trả hồ sơ sau cập nhật. |
| 26 | `GET /api/v1/admin/users` | `ADMIN` | Danh sách user có phân trang; trả `id`, `username`, `email`, `status`, `created_at`. |
| 27 | `GET /api/v1/admin/accounts` | `ADMIN`, `EMPLOYEE` | Danh sách mọi tài khoản, có phân trang. |
| 28 | `POST /api/v1/admin/employees` | `ADMIN` | Tạo nhân viên với `username`, `password`, `email`; trả thông tin user mới, không trả mật khẩu. |
| 29 | `GET /api/v1/admin/reports/transactions` | `ADMIN` | Báo cáo toàn hệ thống: `total_transactions`, `successful_transactions`, `failed_transactions`, `total_transfer_amount`. |
| 30 | `GET /api/v1/admin/audit-logs` | `ADMIN` | Danh sách audit log có phân trang: ai thực hiện (`user_id`), hành động, loại/ID tài nguyên, thời điểm. |

Các API trả mảng ở nhóm quản trị dùng `page` và `page_size` nhưng **không kèm `total`**; khác với `GET /transactions`.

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

Sau đăng nhập, gửi `Authorization: Bearer <access_token>` ở các request cần quyền. Credential seed local và cách khởi động nằm trong [README](../README.md).

## Lỗi thường gặp

Lỗi do ứng dụng trả về theo dạng:

```json
{"success": false, "error": {"code": "INSUFFICIENT_BALANCE", "message": "Account balance is insufficient"}}
```

Thông thường: `401` thiếu/token sai hoặc hết hạn; `403` sai role, truy cập tài nguyên không được phép hoặc KYC chưa được duyệt; `404` không tìm thấy hồ sơ/tài nguyên; `409` xung đột nghiệp vụ như hóa đơn đã trả, số dư không đủ hay version thay đổi; `422` dữ liệu không hợp lệ (có thêm `error.details` đối với lỗi kiểm tra request); `503` DB không khả dụng tại `/health`. Mã lỗi cụ thể phụ thuộc điều kiện bị vi phạm.
