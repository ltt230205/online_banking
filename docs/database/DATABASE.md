# Database backend Online Banking

Schema hiện tại có **13 bảng nghiệp vụ, 129 cột và 21 khóa ngoại** sau migration `20261127_0005`, khớp PostgreSQL mà BE đang dùng. Không tính bảng kỹ thuật `alembic_version`. Tài liệu gồm: thiết kế tổng quan, quan hệ/ERD, sơ đồ ChartDB và từ điển cột.

## 1 Thiết kế tổng quan

### Các nhóm dữ liệu

| Nhóm | Bảng |
|---|---|
| Đăng nhập và role | roles, users |
| Hồ sơ và KYC | customers, kyc_requests |
| Tài khoản và người nhận | accounts, payees |
| Giao dịch và sổ phát sinh | transactions, transaction_entries |
| Hóa đơn và thanh toán | invoices, payments |
| OTP và truy vết | otp_codes, notifications, audit_logs |

### Phạm vi thu gọn

Migration 20261126_0002 bỏ permissions, role_permissions, refresh_tokens, password_reset_tokens và jobs vì các API hiện tại không dùng những bảng này. Phân quyền tiếp tục kiểm tra role và ownership. Hiện reset mật khẩu/2FA dùng lại `otp_codes`, RQ lưu job trong Redis; refresh token vẫn chưa triển khai. Migration 0003 thêm 2 cột bảo mật user, 0004 thêm notifications.read_at, 0005 thêm 2 blind index và mã hóa CCCD/SĐT; tổng hiện tại 129 cột.

32 cột trên các bảng được giữ lại đã được bỏ, gồm metadata xóa, updated_at, thông tin 2FA/idempotency chưa có luồng xử lý, tài liệu KYC chưa có API upload, trạng thái gửi/đọc notification và metadata kết nối audit chưa được ghi. Tính cả năm bảng bị bỏ, tổng số cột giảm từ 186 xuống 124.

Xóa mềm chỉ đổi is_deleted; actor và thời gian được giữ ở audit_logs. created_at vẫn giữ ở tài nguyên/API cần thời điểm tạo. Các mốc completed_at, paid_at, submitted_at, reviewed_at và last_login_at được giữ theo nghiệp vụ.

### Tính nhất quán tài chính

Tạo transfer/payment lưu PENDING và OTP, chưa trừ hoặc giữ chỗ tiền. Xác nhận khóa giao dịch, OTP và account; payment còn khóa invoice. Use case kiểm tra lại, cập nhật balance, entries, trạng thái, audit và notification trong cùng transaction.

Giữ Decimal/NUMERIC(19,4), version, FOR UPDATE, CHECK số dư không âm, CHECK phép cộng/trừ của entries và partial unique index chỉ cho một payment SUCCESS trên mỗi invoice. Không gộp transactions với transaction_entries vì một chuyển nội bộ tác động hai tài khoản khác nhau.

### Migration và dữ liệu mẫu

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m alembic check
..\..\.venv\Scripts\python.exe -m app.seed
```

Migration giữ các dòng nghiệp vụ và trường API đang trả. Downgrade chỉ khôi phục cấu trúc bảng/cột đã loại; dữ liệu cũ của chúng cần khôi phục từ backup. Migration ban đầu được giữ trong lịch sử; cài mới phải chạy đến head.

Seed tạo 20 khách hàng cùng dữ liệu mẫu, không reset số dư account đã có.

`python -m scripts.seed_data --customers N --months M [--seed S]` (logic ở `scripts/seed_bulk.py`) thêm khách `kh0001…` với lịch sử M tháng: nộp tiền mở tài khoản, lương, chuyển nội bộ giữa các khách bulk, liên ngân hàng mock (khoảng 5% FAILED, không có bút toán), rút tiền, thanh toán hóa đơn (invoice PAID + payment SUCCESS), phí tháng; khoảng 5% khách để KYC PENDING và chưa có tài khoản. Sự kiện được mô phỏng theo thời gian với số dư trong bộ nhớ: entry đầu của mỗi tài khoản bulk có `balance_before = 0`, mọi entry thỏa CHECK `balance_arithmetic`, không âm, và `accounts.balance` bằng entry cuối. Khách đã có được bỏ qua nên chạy lại không nhân đôi; dữ liệu demo customer1..20 không bị thay đổi. Thời điểm sự kiện tính lùi từ lúc chạy, nên cùng `--seed` và cùng ngày cho cùng dữ liệu. `python -m scripts.reconcile_balances` kiểm tra tính liên tục của sổ phát sinh và số dư cuối, trả exit code 1 nếu lệch. Bộ test dùng database riêng và kiểm tra cả migration giữ dữ liệu tài chính.

## 2 Quan hệ và ERD

ERD Mermaid: [diagrams/erd.mmd](../diagrams/erd.mmd). DBML xuất từ PostgreSQL: [diagrams/online_banking.dbml](../diagrams/online_banking.dbml).

### Quyết định quan hệ

- Một `users` giữ một `roles`. Chỉ user CUSTOMER có tối đa một `customers`; Admin/Employee không cần customer record.
- Một customer có nhiều accounts, payees, invoices và KYC requests.
- `transactions` là giao dịch nghiệp vụ cấp cao; `transaction_entries` là sổ cái theo từng account.
- Internal transfer tham chiếu cả `source_account_id` và `destination_account_id`. Interbank để `destination_account_id=NULL` và lưu snapshot số tài khoản, bank code, tên người nhận để lịch sử không phụ thuộc dữ liệu ngoài thay đổi.
- Invoice : Payment là 1:N vì có thể thử thanh toán lại sau thất bại. Partial unique index bảo đảm tối đa một payment `SUCCESS`. Mỗi payment thành công liên kết tối đa một financial transaction.
- OTP luôn liên kết user; tùy purpose có thể liên kết transaction hoặc payment. Constraint không cho đồng thời cả hai target.
- Audit/notification liên kết user bằng `ON DELETE RESTRICT`; system audit cho phép actor null.

### Thiết kế transaction và statement

Không đặt một cặp `balance_before/balance_after` trực tiếp trên `transactions`: với internal transfer có hai account và hai cặp balance khác nhau. Thay vào đó:

- `transactions`: code, loại, trạng thái, source/destination, snapshot đích ngoài, amount, fee, mô tả và lifecycle.
- `transaction_entries`: một dòng DEBIT/CREDIT cho mỗi account bị tác động, chứa amount, `balance_before`, `balance_after` và timestamp.

Cách này tránh nhập nhằng, dựng sao kê chính xác và vẫn giữ `accounts.balance` như số dư hiện hành để đọc/lock nhanh. Nhược điểm là dữ liệu số dư được lặp có chủ đích và mọi cập nhật phải đi qua một transaction DB; constraint kiểm tra phép cộng/trừ giúp giảm sai lệch.

Với internal transfer chuẩn có hai entry: DEBIT nguồn và CREDIT đích. Interbank/payment có entry DEBIT nội bộ; trạng thái đối ứng bên ngoài nằm ở transaction/payment. Fee khi triển khai đầy đủ nên có transaction/entry FEE riêng hoặc được post thành entry rõ ràng, không âm thầm trừ khác với ledger.

### Kiểm tra mô hình

| Câu hỏi | Kết luận |
|---|---|
| User liên kết Customer? | Quan hệ 1–0/1 qua `customers.user_id UNIQUE`. |
| Employee cần Customer? | Không. Role nghiệp vụ và hồ sơ khách hàng độc lập. |
| Customer có nhiều Account? | Có, 1:N. |
| Account có nhiều Transaction? | Có qua source/destination và ledger entries. |
| Internal/Interbank biểu diễn ra sao? | Hai FK nội bộ; hoặc FK đích null + snapshot ngoài. |
| Payment liên kết Transaction? | 0/1 trong lúc pending; 1 khi đã post tài chính, FK unique. |
| Invoice–Payment? | 1:N attempts, tối đa một SUCCESS. |
| OTP liên kết gì? | User bắt buộc, transaction/payment tùy purpose. |
| Audit/Notification liên kết User? | FK RESTRICT; audit system cho phép null. |
| Soft delete? | users, customers, accounts, payees, invoices. |
| Versioning? | customers, accounts, invoices. Audit giữ snapshot thay đổi. |

### Data integrity và xóa

Tiền dùng `NUMERIC(19,4)`, không dùng FLOAT. Unique áp dụng username, email, hai blind index CCCD/SĐT, account/transaction/invoice/payment code. CHECK áp dụng amount/fee/balance/version/status/currency. FK tài chính dùng `RESTRICT`; không cascade xóa transaction, entry hay payment. Quyền runtime kiểm tra role qua `users.role_id → roles.id`; không còn bảng nối quyền chi tiết.

### VARCHAR + CHECK thay PostgreSQL ENUM

Schema chọn `VARCHAR + CHECK`: dễ thêm trạng thái bằng migration, dễ rollback và tránh vòng đời type ENUM riêng của PostgreSQL. Đổi lại giá trị được lặp trong model/migration và cần test đồng bộ. PostgreSQL ENUM phù hợp khi tập giá trị cực kỳ ổn định; các lifecycle của bài tập có khả năng mở rộng nên CHECK hợp lý hơn.

### Versioning và lịch sử

Optimistic locking dùng `version > 0`, update theo `WHERE id=:id AND version=:expected`, đồng thời `version=version+1`. Không tạo history table riêng để tránh over-engineering; audit log lưu before/after JSONB cho thay đổi nhạy cảm. Audit không thay thế ledger và không được dùng để tính số dư.

Soft delete dùng `is_deleted`. Actor và thời gian của thao tác xóa được lưu ở audit; không tạo khóa ngoại `deleted_by` từ mọi bảng về users. Notification lưu sự kiện in-app và read_at; API tính is_read từ read_at. Trạng thái gửi email/retry do RQ giữ trong Redis, không thêm cột trạng thái gửi.

## 3 Sơ đồ ChartDB

### Mở sơ đồ

Mở http://127.0.0.1:8080/diagrams/k98w5ebksbms rồi tải lại trang. Script đồng bộ áp dụng một lần cho đúng sơ đồ này trên origin hiện tại, giữ ID bảng/cột còn dùng, thay schema/bố cục và lưu bản sơ đồ cũ trong localStorage trước khi cập nhật. Các sơ đồ khác không bị thay đổi.

ChartDB lưu sơ đồ trong IndexedDB của trình duyệt, không nằm ở PostgreSQL hoặc volume Docker. Tab đã mở cần F5 để chạy đồng bộ. Nếu dùng localhost thay vì 127.0.0.1 hoặc trình duyệt mới, nhập JSON thủ công.

### Bố cục

Sáu nhóm màu: đăng nhập/role; khách hàng/KYC; tài khoản/người nhận; chuyển tiền/sổ phát sinh; thông báo/audit; hóa đơn/OTP. Bảng mặc định hiển thị tối đa 10 cột để giảm chiều cao, có thể mở rộng từng bảng. Các khóa ngoại được giữ đầy đủ.

![Bản xem trước bố cục](../diagrams/online_banking_compact_layout.png)

Ảnh được dựng từ JSON để xem trước cách bố trí; ChartDB có thể zoom, kéo và mở rộng bảng. Dùng Hiển thị tất cả để đưa sơ đồ vào khung, rồi zoom nhóm cần trình bày.

### File nguồn và nhập thủ công

- [DBML](../diagrams/online_banking.dbml)
- [JSON ChartDB](../diagrams/online_banking.chartdb.json)

Tải JSON tại http://127.0.0.1:8080/schema/online_banking.chartdb.json. Trong ChartDB chọn Hành động → Nhập cơ sở dữ liệu → .json. Có thể nhập vào sơ đồ mới để giữ bản cũ riêng. Xuất bố cục qua Hành động → Xuất thành → JSON.

### Cập nhật

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m scripts.export_database_diagram
# Optional local preview renderer (Playwright/Chromium, not a runtime dependency):
# python -m pip install playwright; python -m playwright install chromium
..\..\.venv\Scripts\python.exe -m scripts.render_database_diagram
docker compose up -d chartdb
```

Exporter chỉ đọc metadata, không xuất dữ liệu khách hàng, password hay chuỗi kết nối; xuất đồng thời DBML/ChartDB JSON/Mermaid. PNG là bản xem trước dựng từ metadata xuất ra, không phải ảnh cửa sổ ChartDB của người dùng. Thư mục diagrams mount read-only vào ChartDB. Script đồng bộ kiểm 13 bảng/129 cột/21 FK và revision 0005, giữ ID cũ và lưu backup trước khi cập nhật đúng sơ đồ; không sửa database ngân hàng từ trình duyệt.

CHECK/partial index được giữ trong notes. Invoice có nhiều payment attempt nhưng chỉ một SUCCESS. DBML/ChartDB phục vụ trình bày; thay đổi database phải qua Alembic.

## 4 Từ điển cột

### Quy ước

id là khóa chính; version chống cập nhật dựa trên snapshot cũ. is_deleted đánh dấu xóa mềm, actor/thời gian ở audit. Tiền dùng NUMERIC(19,4).

### roles

Vai trò ADMIN / EMPLOYEE / CUSTOMER.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `SMALLINT` | Không | PK |
| `name` | `VARCHAR(30)` | Không | UNIQUE |

CHECK: `name::text = ANY (ARRAY['ADMIN'::character varying, 'EMPLOYEE'::character varying, 'CUSTOMER'::character varying]::text[])`.

### users

Tài khoản đăng nhập; password_hash là mật khẩu đã băm.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `role_id` | `SMALLINT` | Không | FK → roles.id |
| `username` | `VARCHAR(50)` | Không | UNIQUE |
| `email` | `VARCHAR(255)` | Không | UNIQUE |
| `password_hash` | `VARCHAR(255)` | Không |  |
| `status` | `VARCHAR(20)` | Không |  |
| `last_login_at` | `TIMESTAMPTZ` | Có |  |
| `is_deleted` | `BOOLEAN` | Không |  |
| `created_at` | `TIMESTAMPTZ` | Không |  |
| `two_factor_enabled` | `BOOLEAN` | Không | DEFAULT false. Bật OTP `LOGIN_2FA` khi đăng nhập (migration `20261127_0003`) |
| `password_changed_at` | `TIMESTAMPTZ` | Có | Lần đặt lại/đổi mật khẩu gần nhất; JWT có `iat` trước mốc này bị từ chối (`TOKEN_REVOKED`) |

CHECK: `status::text = ANY (ARRAY['PENDING'::character varying, 'ACTIVE'::character varying, 'LOCKED'::character varying, 'DISABLED'::character varying]::text[])`.

### customers

Hồ sơ khách hàng; mỗi user có tối đa một hồ sơ.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | UNIQUE, FK → users.id |
| `customer_code` | `VARCHAR(30)` | Không | UNIQUE |
| `full_name` | `VARCHAR(150)` | Không |  |
| `date_of_birth` | `DATE` | Không |  |
| `identity_number` | `TEXT` | Không | Ciphertext Fernet; API che CCCD |
| `identity_number_hash` | `CHAR(64)` | Không | UNIQUE; HMAC-SHA256 theo tên trường |
| `phone` | `TEXT` | Không | Ciphertext Fernet |
| `phone_hash` | `CHAR(64)` | Không | UNIQUE; HMAC-SHA256 theo tên trường |
| `address` | `TEXT` | Có |  |
| `kyc_status` | `VARCHAR(20)` | Không |  |
| `kyc_verified_at` | `TIMESTAMPTZ` | Có |  |
| `version` | `INTEGER` | Không |  |
| `is_deleted` | `BOOLEAN` | Không |  |

CHECK: `version > 0`; `kyc_status::text = ANY (ARRAY['NOT_SUBMITTED'::character varying, 'PENDING'::character varying, 'VERIFIED'::character varying, 'REJECTED'::character varying]::text[])`.

### kyc_requests

Lịch sử yêu cầu KYC và nhân viên xét duyệt.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `customer_id` | `BIGINT` | Không | FK → customers.id |
| `status` | `VARCHAR(20)` | Không |  |
| `submitted_at` | `TIMESTAMPTZ` | Không |  |
| `reviewed_by` | `BIGINT` | Có | FK → users.id |
| `reviewed_at` | `TIMESTAMPTZ` | Có |  |
| `rejection_reason` | `TEXT` | Có |  |

CHECK: `status::text = ANY (ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying]::text[])`.

### accounts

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
| `created_at` | `TIMESTAMPTZ` | Không |  |

CHECK: `char_length(currency::text) = 3`; `balance >= 0::numeric`; `version > 0`; `status::text = ANY (ARRAY['ACTIVE'::character varying, 'LOCKED'::character varying, 'CLOSED'::character varying]::text[])`; `account_type::text = ANY (ARRAY['CHECKING'::character varying, 'SAVINGS'::character varying]::text[])`.

### payees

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
| `created_at` | `TIMESTAMPTZ` | Không |  |

CHECK: `is_internal = false OR linked_account_id IS NOT NULL`.

### transactions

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
| `created_at` | `TIMESTAMPTZ` | Không |  |
| `completed_at` | `TIMESTAMPTZ` | Có |  |

CHECK: `char_length(currency::text) = 3`; `source_account_id IS NULL OR destination_account_id IS NULL OR source_account_id <> destination_account_id`; `fee >= 0::numeric`; `amount > 0::numeric`; `status::text = ANY (ARRAY['PENDING'::character varying, 'OTP_REQUIRED'::character varying, 'PROCESSING'::character varying, 'SUCCESS'::character varying, 'FAILED'::character varying, 'CANCELLED'::character varying]::text[])`; `transaction_type::text = ANY (ARRAY['DEPOSIT'::character varying, 'WITHDRAWAL'::character varying, 'INTERNAL_TRANSFER'::character varying, 'INTERBANK_TRANSFER'::character varying, 'BILL_PAYMENT'::character varying, 'FEE'::character varying, 'REVERSAL'::character varying]::text[])`.

### transaction_entries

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
| `created_at` | `TIMESTAMPTZ` | Không |  |

CHECK: `entry_type::text = 'DEBIT'::text AND balance_after = (balance_before - amount) OR entry_type::text = 'CREDIT'::text AND balance_after = (balance_before + amount)`; `balance_before >= 0::numeric AND balance_after >= 0::numeric`; `amount > 0::numeric`; `entry_type::text = ANY (ARRAY['DEBIT'::character varying, 'CREDIT'::character varying]::text[])`.

### invoices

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
| `paid_at` | `TIMESTAMPTZ` | Có |  |
| `version` | `INTEGER` | Không |  |
| `is_deleted` | `BOOLEAN` | Không |  |

CHECK: `char_length(currency::text) = 3`; `amount > 0::numeric`; `version > 0`; `service_type::text = ANY (ARRAY['ELECTRICITY'::character varying, 'WATER'::character varying, 'INTERNET'::character varying, 'PHONE'::character varying]::text[])`; `status::text = ANY (ARRAY['UNPAID'::character varying, 'PENDING'::character varying, 'PAID'::character varying, 'OVERDUE'::character varying, 'CANCELLED'::character varying]::text[])`.

### payments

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
| `created_at` | `TIMESTAMPTZ` | Không |  |
| `completed_at` | `TIMESTAMPTZ` | Có |  |

CHECK: `fee >= 0::numeric`; `amount > 0::numeric`; `status::text = ANY (ARRAY['PENDING'::character varying, 'OTP_REQUIRED'::character varying, 'PROCESSING'::character varying, 'SUCCESS'::character varying, 'FAILED'::character varying, 'CANCELLED'::character varying]::text[])`.

Partial unique index invoice_id chỉ áp dụng khi status = SUCCESS.

### otp_codes

OTP chỉ lưu hash; transaction_id và payment_id không được đồng thời có giá trị.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | FK → users.id |
| `purpose` | `VARCHAR(30)` | Không |  |
| `code_hash` | `VARCHAR(255)` | Không | Mới: v2$ + HMAC bằng OTP_HASH_KEY; legacy không prefix chỉ dùng đến hết hạn |
| `transaction_id` | `BIGINT` | Có | FK → transactions.id |
| `payment_id` | `BIGINT` | Có | FK → payments.id |
| `failed_attempts` | `SMALLINT` | Không |  |
| `max_attempts` | `SMALLINT` | Không |  |
| `expires_at` | `TIMESTAMPTZ` | Không |  |
| `consumed_at` | `TIMESTAMPTZ` | Có |  |
| `created_at` | `TIMESTAMPTZ` | Không |  |

CHECK: `max_attempts > 0`; `num_nonnulls(transaction_id, payment_id) <= 1`; `failed_attempts >= 0 AND failed_attempts <= max_attempts`; `expires_at > created_at`; `purpose::text = ANY (ARRAY['LOGIN_2FA'::character varying, 'TRANSFER'::character varying, 'BILL_PAYMENT'::character varying, 'PASSWORD_RESET'::character varying]::text[])`.

Partial index `ix_otp_codes_active_password_reset (code_hash) WHERE purpose='PASSWORD_RESET' AND consumed_at IS NULL`: tra token đặt lại mật khẩu theo HMAC. Token reset là chuỗi ngẫu nhiên 43 ký tự (`secrets.token_urlsafe(32)`), hạn 15 phút, dùng một lần; mã đăng nhập 2FA là OTP 6 số purpose `LOGIN_2FA`. Không có bảng token riêng.

### notifications

Thông báo của người dùng.

| Cột | Kiểu PostgreSQL | NULL | Ràng buộc |
|---|---|---|---|
| `id` | `BIGINT` | Không | PK |
| `user_id` | `BIGINT` | Không | FK → users.id |
| `event_type` | `VARCHAR(50)` | Không |  |
| `title` | `VARCHAR(200)` | Không |  |
| `content` | `TEXT` | Không |  |
| `created_at` | `TIMESTAMPTZ` | Không |  |
| `read_at` | `TIMESTAMPTZ` | Có | NULL = chưa đọc; API trả thêm `is_read = read_at IS NOT NULL` (migration `20261127_0004`). Partial index `ix_notifications_user_unread (user_id, created_at) WHERE read_at IS NULL` |

### audit_logs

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
| `created_at` | `TIMESTAMPTZ` | Không |  |

## 5 Mã hóa và migration 0005

Hai cột TEXT lưu ciphertext Fernet; không đặt UNIQUE trên ciphertext ngẫu nhiên. HMAC-SHA256 có phân biệt tên trường giữ tính duy nhất và tra cứu CCCD chính xác; không tìm một phần CCCD/SĐT. Repository giải mã thành row bất biến, không trả blind index ra API. Seed lớn dùng cùng helper. Upgrade chuyển hồ sơ cũ theo lô 500; downgrade về 0004 giải mã bằng đúng khóa, khôi phục UNIQUE trên bản rõ và thu hồi OTP v2 chưa dùng. Xem [khóa/backup/HTTPS](../deployment/DEPLOYMENT.md).
