# Từ điển database backend gọn

Schema hiện tại: **13 bảng, 124 cột, 21 khóa ngoại**. Không tính alembic_version.

## Quy ước

id là khóa chính; version chống cập nhật dựa trên snapshot cũ. is_deleted đánh dấu xóa mềm, actor/thời gian ở audit. Tiền dùng NUMERIC(19,4).

## roles

Vai trò ADMIN / EMPLOYEE / CUSTOMER.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `SMALLINT` | Không | PK |
| `name` | `VARCHAR(30)` | Không | UNIQUE |

CHECK: `name::text = ANY (ARRAY['ADMIN'::character varying, 'EMPLOYEE'::character varying, 'CUSTOMER'::character varying]::text[])`.

## users

Tài khoản đăng nhập; password_hash là mật khẩu đã băm.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `role_id` | `SMALLINT` | Không | FK → roles.id |
| `username` | `VARCHAR(50)` | Không | UNIQUE |
| `email` | `VARCHAR(255)` | Không | UNIQUE |
| `password_hash` | `VARCHAR(255)` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `last_login_at` | `TIMESTAMP` | Có |  |
| `is_deleted` | `BOOLEAN` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |

CHECK: `status::text = ANY (ARRAY['PENDING'::character varying, 'ACTIVE'::character varying, 'LOCKED'::character varying, 'DISABLED'::character varying]::text[])`.

## customers

Hồ sơ khách hàng; mỗi user có tối đa một hồ sơ.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | UNIQUE, FK → users.id |
| `customer_code` | `VARCHAR(30)` | Không | UNIQUE |
| `full_name` | `VARCHAR(150)` | Không |  |
| `date_of_birth` | `DATE` | Không |  |
| `identity_number` | `VARCHAR(30)` | Không | UNIQUE |
| `phone` | `VARCHAR(20)` | Không | UNIQUE |
| `address` | `TEXT` | Có |  |
| `kyc_status` | `VARCHAR(20)` | Không |  |
| `kyc_verified_at` | `TIMESTAMP` | Có |  |
| `version` | `INTEGER` | Không |  |
| `is_deleted` | `BOOLEAN` | Không |  |

CHECK: `version > 0`; `kyc_status::text = ANY (ARRAY['NOT_SUBMITTED'::character varying, 'PENDING'::character varying, 'VERIFIED'::character varying, 'REJECTED'::character varying]::text[])`.

## kyc_requests

Lịch sử yêu cầu KYC và nhân viên xét duyệt.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `customer_id` | `BIGINT` | Không | FK → customers.id |
| `status` | `VARCHAR(20)` | Không |  |
| `submitted_at` | `TIMESTAMP` | Không |  |
| `reviewed_by` | `BIGINT` | Có | FK → users.id |
| `reviewed_at` | `TIMESTAMP` | Có |  |
| `rejection_reason` | `TEXT` | Có |  |

CHECK: `status::text = ANY (ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying]::text[])`.

## accounts

Tài khoản ngân hàng; balance là số dư hiện tại.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `customer_id` | `BIGINT` | Không | FK → customers.id |
| `account_number` | `VARCHAR(34)` | Không | UNIQUE |
| `account_type` | `VARCHAR(20)` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `currency` | `VARCHAR(3)` | Không |  |
| `balance` | `NUMERIC(19, 4)` | Không |  |
| `version` | `INTEGER` | Không |  |
| `is_deleted` | `BOOLEAN` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |

CHECK: `char_length(currency::text) = 3`; `balance >= 0::numeric`; `version > 0`; `status::text = ANY (ARRAY['ACTIVE'::character varying, 'LOCKED'::character varying, 'CLOSED'::character varying]::text[])`; `account_type::text = ANY (ARRAY['CHECKING'::character varying, 'SAVINGS'::character varying]::text[])`.

## payees

Danh bạ người thụ hưởng; linked_account_id chỉ liên kết tài khoản nội bộ.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `customer_id` | `BIGINT` | Không | FK → customers.id |
| `nickname` | `VARCHAR(100)` | Không |  |
| `account_number` | `VARCHAR(34)` | Không |  |
| `account_name` | `VARCHAR(150)` | Không |  |
| `bank_code` | `VARCHAR(20)` | Không |  |
| `is_internal` | `BOOLEAN` | Không |  |
| `linked_account_id` | `BIGINT` | Có | FK → accounts.id |
| `is_deleted` | `BOOLEAN` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |

CHECK: `is_internal = false OR linked_account_id IS NOT NULL`.

## transactions

Giao dịch nghiệp vụ; source/destination có thể NULL tùy loại giao dịch.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `transaction_code` | `VARCHAR(40)` | Không | UNIQUE |
| `transaction_type` | `VARCHAR(30)` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `source_account_id` | `BIGINT` | Có | FK → accounts.id |
| `destination_account_id` | `BIGINT` | Có | FK → accounts.id |
| `destination_account_number` | `VARCHAR(34)` | Có |  |
| `destination_bank_code` | `VARCHAR(20)` | Có |  |
| `destination_account_name` | `VARCHAR(150)` | Có |  |
| `amount` | `NUMERIC(19, 4)` | Không |  |
| `fee` | `NUMERIC(19, 4)` | Không |  |
| `currency` | `VARCHAR(3)` | Không |  |
| `description` | `VARCHAR(500)` | Có |  |
| `failure_reason` | `VARCHAR(500)` | Có |  |
| `initiated_by` | `BIGINT` | Có | FK → users.id |
| `created_at` | `TIMESTAMP` | Không |  |
| `completed_at` | `TIMESTAMP` | Có |  |

CHECK: `char_length(currency::text) = 3`; `source_account_id IS NULL OR destination_account_id IS NULL OR source_account_id <> destination_account_id`; `fee >= 0::numeric`; `amount > 0::numeric`; `status::text = ANY (ARRAY['PENDING'::character varying, 'OTP_REQUIRED'::character varying, 'PROCESSING'::character varying, 'SUCCESS'::character varying, 'FAILED'::character varying, 'CANCELLED'::character varying]::text[])`; `transaction_type::text = ANY (ARRAY['DEPOSIT'::character varying, 'WITHDRAWAL'::character varying, 'INTERNAL_TRANSFER'::character varying, 'INTERBANK_TRANSFER'::character varying, 'BILL_PAYMENT'::character varying, 'FEE'::character varying, 'REVERSAL'::character varying]::text[])`.

## transaction_entries

Sổ giao dịch DEBIT/CREDIT với số dư trước và sau của từng account.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `transaction_id` | `BIGINT` | Không | FK → transactions.id |
| `account_id` | `BIGINT` | Không | FK → accounts.id |
| `entry_type` | `VARCHAR(10)` | Không |  |
| `amount` | `NUMERIC(19, 4)` | Không |  |
| `balance_before` | `NUMERIC(19, 4)` | Không |  |
| `balance_after` | `NUMERIC(19, 4)` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |

CHECK: `entry_type::text = 'DEBIT'::text AND balance_after = (balance_before - amount) OR entry_type::text = 'CREDIT'::text AND balance_after = (balance_before + amount)`; `balance_before >= 0::numeric AND balance_after >= 0::numeric`; `amount > 0::numeric`; `entry_type::text = ANY (ARRAY['DEBIT'::character varying, 'CREDIT'::character varying]::text[])`.

## invoices

Hóa đơn cần thanh toán của khách hàng.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `customer_id` | `BIGINT` | Không | FK → customers.id |
| `invoice_code` | `VARCHAR(50)` | Không | UNIQUE |
| `provider_code` | `VARCHAR(30)` | Không |  |
| `service_type` | `VARCHAR(20)` | Không |  |
| `customer_reference` | `VARCHAR(50)` | Không |  |
| `billing_period` | `VARCHAR(20)` | Có |  |
| `amount` | `NUMERIC(19, 4)` | Không |  |
| `currency` | `VARCHAR(3)` | Không |  |
| `due_date` | `DATE` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `paid_at` | `TIMESTAMP` | Có |  |
| `version` | `INTEGER` | Không |  |
| `is_deleted` | `BOOLEAN` | Không |  |

CHECK: `char_length(currency::text) = 3`; `amount > 0::numeric`; `version > 0`; `service_type::text = ANY (ARRAY['ELECTRICITY'::character varying, 'WATER'::character varying, 'INTERNET'::character varying, 'PHONE'::character varying]::text[])`; `status::text = ANY (ARRAY['UNPAID'::character varying, 'PENDING'::character varying, 'PAID'::character varying, 'OVERDUE'::character varying, 'CANCELLED'::character varying]::text[])`.

## payments

Mỗi invoice có nhiều lần thử; tối đa một payment SUCCESS nhờ partial unique index.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `payment_code` | `VARCHAR(40)` | Không | UNIQUE |
| `invoice_id` | `BIGINT` | Không | FK → invoices.id |
| `account_id` | `BIGINT` | Không | FK → accounts.id |
| `transaction_id` | `BIGINT` | Có | UNIQUE, FK → transactions.id |
| `amount` | `NUMERIC(19, 4)` | Không |  |
| `fee` | `NUMERIC(19, 4)` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |
| `completed_at` | `TIMESTAMP` | Có |  |

CHECK: `fee >= 0::numeric`; `amount > 0::numeric`; `status::text = ANY (ARRAY['PENDING'::character varying, 'OTP_REQUIRED'::character varying, 'PROCESSING'::character varying, 'SUCCESS'::character varying, 'FAILED'::character varying, 'CANCELLED'::character varying]::text[])`.

Partial unique index invoice_id chỉ áp dụng khi status = SUCCESS.

## otp_codes

OTP chỉ lưu hash; transaction_id và payment_id không được đồng thời có giá trị.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | FK → users.id |
| `purpose` | `VARCHAR(30)` | Không |  |
| `code_hash` | `VARCHAR(255)` | Không |  |
| `transaction_id` | `BIGINT` | Có | FK → transactions.id |
| `payment_id` | `BIGINT` | Có | FK → payments.id |
| `failed_attempts` | `SMALLINT` | Không |  |
| `max_attempts` | `SMALLINT` | Không |  |
| `expires_at` | `TIMESTAMP` | Không |  |
| `consumed_at` | `TIMESTAMP` | Có |  |
| `created_at` | `TIMESTAMP` | Không |  |

CHECK: `max_attempts > 0`; `num_nonnulls(transaction_id, payment_id) <= 1`; `failed_attempts >= 0 AND failed_attempts <= max_attempts`; `expires_at > created_at`; `purpose::text = ANY (ARRAY['LOGIN_2FA'::character varying, 'TRANSFER'::character varying, 'BILL_PAYMENT'::character varying, 'PASSWORD_RESET'::character varying]::text[])`.

## notifications

Thông báo của người dùng.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | FK → users.id |
| `event_type` | `VARCHAR(50)` | Không |  |
| `title` | `VARCHAR(200)` | Không |  |
| `content` | `TEXT` | Không |  |
| `created_at` | `TIMESTAMP` | Không |  |

## audit_logs

Nhật ký thao tác; user_id có thể NULL cho sự kiện hệ thống.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Có | FK → users.id |
| `action` | `VARCHAR(60)` | Không |  |
| `resource_type` | `VARCHAR(60)` | Không |  |
| `resource_id` | `VARCHAR(100)` | Có |  |
| `before_data` | `JSONB` | Có |  |
| `after_data` | `JSONB` | Có |  |
| `created_at` | `TIMESTAMP` | Không |  |
