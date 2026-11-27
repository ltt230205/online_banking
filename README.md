# Banking Management System — FastAPI Backend

Backend ngân hàng phục vụ bài tập lớn **Phát triển phần mềm hướng dịch vụ**, xây dựng bằng FastAPI và PostgreSQL. Hệ thống cung cấp JWT authentication, RBAC, KYC, tài khoản, chuyển khoản nội bộ/liên ngân hàng mock, OTP, hóa đơn, thanh toán, sao kê, báo cáo và audit log. Sử dụng Swagger tại `/docs` để khám phá và thử API.

## Công nghệ

- Python 3.12, FastAPI, Pydantic v2
- SQLAlchemy 2.x (`AsyncSession` + SQL thuần), PostgreSQL 17, Alembic
- Data Access Layer kiểu micro-ORM: SQL tham số hóa + immutable dataclass; xem [kiến trúc và DAL](docs/architecture/ARCHITECTURE.md#data-access-layer-kiểu-micro-orm)
- PyJWT, OAuth2PasswordBearer, Argon2 password hashing
- pytest và FastAPI TestClient
- Docker Compose

Database hiện tại có **13 bảng nghiệp vụ, 129 cột và 21 khóa ngoại** (migration head `20261127_0005`), khớp với các API đang triển khai. Migration `20261126_0002` bỏ năm bảng mở rộng chưa dùng; `20261127_0003` thêm 2FA/thu hồi token cho `users`, `20261127_0004` thêm trạng thái đã đọc cho `notifications`; `20261127_0005` mã hóa CCCD/SĐT và thêm hai blind index UNIQUE. Xem [tài liệu database](docs/database/DATABASE.md).

## Kiến trúc

```text
Client → Route (api) → Use case (application) → Port (domain) ← Repository/adapter (infrastructure) → PostgreSQL
```

Route nhận request, kiểm tra dữ liệu và quyền rồi gọi một use case. Use case điều phối nghiệp vụ và quyết định thời điểm commit, chỉ biết giao diện trong `app/domain/ports`. `app/di` ghép use case với triển khai cụ thể. `domain` không import lớp nào khác; `application` chỉ import `domain` và chính nó.

```text
.
├── src/backend/
│   ├── app/
│   │   ├── main.py                 # tạo FastAPI, đăng ký middleware và router
│   │   ├── api/                    # routes, dependencies, middleware, errors
│   │   ├── core/                   # config, logging
│   │   ├── application/            # use case theo nghiệp vụ (auth, accounts, transfers, ...)
│   │   │   ├── common/             # logic nhiều use case dùng chung
│   │   │   └── schemas/            # Pydantic request/response
│   │   ├── domain/                 # models, policies, ports, errors
│   │   ├── infrastructure/
│   │   │   ├── persistence/        # database, base, models, repositories, sql
│   │   │   ├── security/           # mật khẩu, JWT, OTP, mã hóa
│   │   │   ├── messaging/          # SMTP, SMS mô phỏng
│   │   │   └── gateway/            # liên ngân hàng giả lập
│   │   ├── di/                     # wiring.py, background_export.py
│   │   ├── worker/tasks.py         # hàm RQ
│   │   ├── static/
│   │   └── templates/
│   ├── migrations/                 # Alembic
│   ├── scripts/                    # seed, đối soát, khóa local, Postman, sơ đồ DB
│   ├── tests/
│   └── Dockerfile, alembic.ini, pytest.ini, requirements.txt
├── docs/                           # xem docs/README.md
├── scripts/                        # script hạ tầng cho Docker Compose
├── docker-compose.yml
└── .env.example
```

Các đường dẫn `app/`, `tests/`, `scripts.*` trong tài liệu được tính từ `src/backend/`. Lệnh Python chạy trong `src/backend/`; `.venv` và `.env` nằm ở thư mục gốc repo.

Tài liệu chi tiết:

- [Kịch bản demo 5–10 phút](docs/flows/DEMO_SCRIPT.md) — thao tác, URL và lời thoại
- [SRS](docs/business-analysis/SRS.md) — yêu cầu và phạm vi
- [Use Cases](docs/business-analysis/USE_CASES.md)
- [Business Flows](docs/flows/FLOWS.md) — luồng nghiệp vụ, kèm sơ đồ Mermaid trong `docs/diagrams/`
- [Architecture](docs/architecture/ARCHITECTURE.md) — các lớp, transaction tài chính và Data Access Layer
- [Database](docs/database/DATABASE.md) — thiết kế, ERD, sơ đồ ChartDB (http://127.0.0.1:8080) và từ điển cột
- [Hướng dẫn API](docs/api/API_GUIDE.md) — danh mục 48 endpoint, kịch bản sử dụng và request mẫu
- [Triển khai và CI/CD](docs/deployment/DEPLOYMENT.md) — biến môi trường, Docker, HTTPS qua reverse proxy, GitHub Actions
- [Collection Postman và báo cáo kiểm thử API](docs/postman/README.md) — 109 request, bao phủ 48 endpoint và kiểm tra số dư thực tế
- [Hướng dẫn bảo vệ backend và luồng xử lý tiền](docs/architecture/BACKEND_DEFENSE.md) — giải thích code, demo Swagger và câu hỏi phản biện

## Chạy bằng Docker

Các bước cấu hình dưới đây dành cho cài mới. Nếu `.env` đã có, giữ nguyên file và khóa của DB đang dùng; chỉ chạy lệnh tạo khóa để bổ sung giá trị còn thiếu.

```powershell
py -3.12 -m venv .venv
Copy-Item .env.example .env
cd src/backend
..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\..\.venv\Scripts\python.exe -m scripts.generate_local_keys
docker compose up --build -d
docker compose ps
```

Sau khi backend healthy:

- API: <http://localhost:8000>
- Dashboard: <http://localhost:8000/dashboard> (CUSTOMER: ví dụ `kh0001/Customer@123`; ADMIN/EMPLOYEE dùng tài khoản demo tương ứng)
- Swagger: <http://localhost:8000/docs>
- OpenAPI: <http://localhost:8000/openapi.json>
- Health: <http://localhost:8000/health>
- PostgreSQL từ máy host: `127.0.0.1:5433`
- Mailpit (hộp thư nhận OTP/thông báo): <http://127.0.0.1:8025>
- Worker RQ (`docker compose up -d worker`): gửi email qua hàng đợi và chạy job xuất file lớn; không có worker thì email gửi trực tiếp

Container backend tự chạy `alembic upgrade head` trước khi khởi động Uvicorn.

Dockerfile đóng gói backend Python. Nếu database chưa có dữ liệu mẫu, chạy `docker compose exec backend python -m app.seed`.

## Cài đặt và chạy local

```powershell
py -3.12 -m venv .venv
Copy-Item .env.example .env
cd src/backend
..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\..\.venv\Scripts\python.exe -m scripts.generate_local_keys
docker compose up -d db
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m app.seed
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Không chạy đồng thời backend Docker và Uvicorn local trên cùng port 8000.

## Migration

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m alembic current
..\..\.venv\Scripts\python.exe -m alembic check
```

Không dùng `Base.metadata.create_all()` cho production schema.

## Seed data

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m app.seed
```

Seed idempotent tạo 20 customer/accounts/payees/invoices/notifications cùng giao dịch ledger mẫu.

Dữ liệu lớn (khách `kh0001`…, cùng mật khẩu customer, tài khoản `20000000xx`), chạy lại không nhân đôi:

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m scripts.seed_data --customers 100 --months 12   # ~23.000 bản ghi, ~7.800 giao dịch
..\..\.venv\Scripts\python.exe -m scripts.reconcile_balances                      # đối soát số dư với sổ phát sinh
```

Credential mặc định local:

| Role | Username | Password |
|---|---|---|
| ADMIN | `admin` | `Admin@123` |
| EMPLOYEE | `employee` | `Employee@123` |
| CUSTOMER | `customer1`…`customer20` | `Customer@123` |

Cả 20 customer có KYC VERIFIED. `customer1` và `customer2` lần lượt sở hữu account `1000000001` (20.000.000 VND) và `1000000002` (10.000.000 VND). Các credential này chỉ dành cho local demo.

## Authentication và Authorization

Login JSON:

```http
POST /api/v1/auth/login
Content-Type: application/json

{"username":"customer1","password":"Customer@123"}
```

JWT chứa `user_id`, `username`, `role`, `iat`, `exp`. Swagger Authorize dùng OAuth2 password endpoint ẩn `/api/v1/auth/token`. Password dùng Argon2; OTP dùng HMAC-SHA256 và database chỉ lưu hash.

RBAC:

- ADMIN: quản lý user/employee, customer, audit và báo cáo hệ thống.
- EMPLOYEE: xem customer và duyệt/từ chối KYC.
- CUSTOMER: chỉ truy cập tài nguyên thuộc chính mình và chỉ giao dịch khi KYC VERIFIED.

## API chính

| Nhóm | Endpoint |
|---|---|
| Auth | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me` |
| Customer/KYC | `GET /api/v1/customers/me`, `GET /api/v1/admin/customers`, `PUT /api/v1/admin/customers/{id}/kyc` |
| Account | `GET /api/v1/accounts`, `GET /api/v1/accounts/{id}`, `/balance`, `/statement` |
| Transfer | `POST /api/v1/transfers`, `POST /api/v1/transfers/{id}/verify-otp` |
| Transaction | `GET /api/v1/transactions` |
| Payee | `POST/GET /api/v1/payees`, `DELETE /api/v1/payees/{id}` |
| Invoice | `GET /api/v1/invoices`, `GET /api/v1/invoices/{id}` |
| Payment | `POST /api/v1/payments`, `POST /api/v1/payments/{id}/verify-otp` |
| Reports | `/api/v1/reports/me/summary`, `/expenses-by-category`, `/monthly-expenses` |
| Admin | `/api/v1/admin/users`, `/employees`, `/reports/transactions`, `/audit-logs` |

Danh sách transaction hỗ trợ `page`, `page_size`, `type`, `status`, `from_date`, `to_date`.

## Flow chuyển khoản

```text
POST /api/v1/transfers
  → validate customer + KYC
  → validate source/destination + balance
  → create PENDING transaction
  → generate OTP (6 số, 5 phút, tối đa 5 lần sai)
  → POST /api/v1/transfers/{id}/verify-otp
  → verify/consume OTP
  → BEGIN
  → SELECT accounts FOR UPDATE theo thứ tự ID
  → recheck status + balance
  → debit source / credit destination
  → insert ledger entries
  → transaction SUCCESS + audit + notification
  → COMMIT
```

Với `bank_code=OUR_BANK` hoặc `LOCAL`, tiền được chuyển giữa hai account trong PostgreSQL. Bank code khác dùng mock `InterbankGateway` và debit account nguồn nếu mock chấp nhận.

Trong `APP_ENV=development`, response bước tạo transfer/payment có `development_otp` để demo Swagger. Production không trả trường OTP này.

## Flow thanh toán hóa đơn

```text
POST /api/v1/payments
  → validate customer/KYC/invoice/account/balance
  → create payment + transaction PENDING
  → generate OTP
  → POST /api/v1/payments/{id}/verify-otp
  → lock account + invoice
  → recheck
  → debit + ledger entry
  → invoice PAID, payment/transaction SUCCESS
  → audit + notification + COMMIT
```

## Error response

```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_BALANCE",
    "message": "Account balance is insufficient"
  }
}
```

Các lỗi domain gồm `ACCOUNT_NOT_FOUND`, `ACCOUNT_LOCKED`, `INSUFFICIENT_BALANCE`, `KYC_NOT_VERIFIED`, `INVALID_OTP`, `OTP_EXPIRED`, `TRANSACTION_ALREADY_COMPLETED`, `INVOICE_ALREADY_PAID` và `PERMISSION_DENIED`.

## Test

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m pytest tests/unit                     # unit, không cần database
..\..\.venv\Scripts\python.exe -m pytest                                # unit + integration
..\..\.venv\Scripts\python.exe -m pytest --cov --cov-fail-under=40      # kèm coverage cho app/
```

- `tests/unit/` (marker `unit`): service chạy với repository giả, không cần database hay mạng.
- `tests/integration/` (marker `integration`): tự tạo database riêng `online_banking_test*`, chạy Alembic và reset/seed trước từng case, gọi API qua TestClient; database demo không bị thay đổi. SMTP được thay bằng sender giả.

CI trên GitHub Actions chạy cùng các lệnh này và build Docker image; xem [triển khai và CI/CD](docs/deployment/DEPLOYMENT.md).

## Dừng hệ thống

```powershell
docker compose down
```

Volume PostgreSQL vẫn được giữ. `docker compose down -v` sẽ xóa toàn bộ dữ liệu local và chỉ nên dùng khi chủ động reset database.

## Dashboard và bảo vệ dữ liệu

`/dashboard` là HTML tĩnh do FastAPI phục vụ, không React/Node/build. CUSTOMER xem báo cáo cá nhân, tài khoản, lịch sử và tải sao kê; ADMIN/EMPLOYEE xem biểu đồ tổng hợp và số khách chờ KYC. Token chỉ trong bộ nhớ trang; hỗ trợ OTP 2FA, tải lại trang cần đăng nhập lại. Chart.js 4.5.1 dùng CDN cố định và SRI, nếu CDN lỗi vẫn hiện số liệu. Đăng xuất dashboard xóa phiên trên trang, không thu hồi JWT phía server.

CCCD/SĐT trong PostgreSQL được mã hóa Fernet; hai blind index HMAC giữ UNIQUE. `DATA_ENCRYPTION_KEY`, `DATA_HASH_KEY`, `OTP_HASH_KEY` là khóa riêng, bắt buộc từ môi trường. Lệnh tạo khóa chỉ bổ sung giá trị thiếu, không thay khóa đã có. Giữ bản sao khóa trước migration; không ghi khóa thật vào Git. Xem [quản lý khóa, downgrade và HTTPS](docs/deployment/DEPLOYMENT.md#mã-hóa-khi-lưu-và-quản-lý-khóa).
