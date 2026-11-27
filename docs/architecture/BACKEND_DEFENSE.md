# Hướng dẫn bảo vệ backend Online Banking

Chuẩn bị cho buổi bảo vệ ngày 27/11/2026, tập trung vào backend và luồng xử lý tiền. Schema hiện có **13 bảng, 129 cột và 21 khóa ngoại** (migration head `20261127_0005`), khớp backend và bản JSON ChartDB. Repo hiện cung cấp API FastAPI và PostgreSQL; thao tác demo qua Swagger tại http://127.0.0.1:8000/docs.

Mục tiêu ôn tập là giải thích được một yêu cầu đi từ HTTP đến database, chỉ đúng đoạn code thực hiện, nêu lý do thiết kế và nhận biết giới hạn của phiên bản hiện tại. Hãy ưu tiên luồng chuyển tiền nội bộ trước các module phụ.

## 1 Bài giới thiệu có thể trình bày trực tiếp

> Đề tài của em là backend quản lý ngân hàng trực tuyến, xây dựng bằng FastAPI và PostgreSQL. Hệ thống có ba vai trò: khách hàng, nhân viên và quản trị viên. Khách hàng có thể xem tài khoản, số dư, lịch sử, chuyển tiền và thanh toán hóa đơn. Nhân viên phụ trách tra cứu và duyệt KYC; quản trị viên có thêm chức năng quản lý người dùng và xem nhật ký hệ thống.
>
> Kiến trúc triển khai là modular monolith, gồm các lớp Router, Service và Repository. Router xử lý HTTP và xác thực đầu vào; Service kiểm tra nghiệp vụ và điều phối transaction; Repository thực thi SQL có tham số. Các module dùng chung một PostgreSQL.
>
> Phần trọng tâm là tính nhất quán khi xử lý tiền. Tạo yêu cầu chuyển khoản chỉ ghi giao dịch chờ và OTP. Khi xác thực OTP, hệ thống khóa giao dịch và các tài khoản, kiểm tra lại số dư, cập nhật số dư, ghi sổ phát sinh, cập nhật trạng thái và commit trong cùng một transaction database. Bộ test có tình huống chuyển tiền và thanh toán đồng thời.
>
> Phiên bản này phục vụ học tập và demo. Chuyển liên ngân hàng và SMS còn mô phỏng; email gửi qua SMTP tới Mailpit chạy local. Đã có reset mật khẩu, 2FA, thông báo in-app và RQ job nền; dùng lại otp_codes và Redis. Refresh token/idempotency chưa có. CCCD/SĐT được mã hóa khi lưu; dashboard là HTML tĩnh.

Điểm cần giữ khi nói: phân biệt chức năng đang chạy với thiết kế mở rộng, và dùng ví dụ chuyển tiền để chứng minh cách tổ chức code.

## 2 Thứ tự trình bày trong khoảng 12 phút

| Thời gian | Nội dung | Mở file hoặc màn hình |
|---|---|---|
| Phút 0 đến 1 | Bài toán và ba vai trò | Swagger và phần giới thiệu trên |
| Phút 1 đến 3 | Kiến trúc và trách nhiệm từng lớp | `app/main.py`, `app/api/routes/transfers.py` |
| Phút 3 đến 7 | Tạo chuyển khoản, OTP, khóa và commit | `create_transfer.py`, `confirm_transfer.py`, `account_repository.py` |
| Phút 7 đến 9 | Demo chuyển tiền và kiểm tra số dư | Swagger |
| Phút 9 đến 10 | Thanh toán hóa đơn và chống trả hai lần | `create_payment.py`, `confirm_payment.py` |
| Phút 10 đến 11 | Kiểm thử cạnh tranh dữ liệu | `tests/integration/test_api_contract.py` |
| Phút 11 đến 12 | Hạn chế và hướng phát triển | Mục 15 của hướng dẫn |

Nếu thời lượng khác, giữ phần chuyển tiền là trọng tâm và rút ngắn phần liệt kê module.

## 3 Bản đồ repo và cách giải thích các file

| Vị trí | Vai trò trong hệ thống | Điều cần giải thích |
|---|---|---|
| [app/main.py](../../src/backend/app/main.py) | Entry point: tạo FastAPI, đăng ký handler lỗi, middleware, 13 router và router hệ thống | `/api/v1` là tiền tố API |
| [app/di/wiring.py](../../src/backend/app/di/wiring.py) | Ghép use case với repository, bảo mật, cache, hàng đợi | Một chỗ lắp ráp; use case không tự tạo phụ thuộc |
| [app/core/config.py](../../src/backend/app/core/config.py) | `Settings` đọc biến môi trường và `.env` | Tách cấu hình database, JWT và môi trường khỏi nghiệp vụ |
| [app/api/dependencies/auth.py](../../src/backend/app/api/dependencies/auth.py) | Cấp session, xác thực token, kiểm tra role | Các route dùng chung dependency thay vì lặp code |
| [app/api/routes](../../src/backend/app/api/routes) | Các nhóm HTTP endpoint | Đầu vào, quyền truy cập, gọi use case, response |
| [app/application/schemas](../../src/backend/app/application/schemas) | Các Pydantic model | Hợp đồng request/response và validation |
| [app/application](../../src/backend/app/application) | Mỗi file một luồng nghiệp vụ | KYC, ownership, số dư, OTP, commit |
| [app/application/common](../../src/backend/app/application/common) | Logic nhiều use case dùng chung | OTP, thông báo, audit, sao kê, xuất file |
| [app/domain](../../src/backend/app/domain) | Model, quy tắc, giao diện phụ thuộc và lỗi nghiệp vụ | Không phụ thuộc FastAPI hay SQLAlchemy |
| [app/infrastructure/persistence/repositories](../../src/backend/app/infrastructure/persistence/repositories) | SQL truy vấn và cập nhật | Bind parameters, lọc, phân trang, row lock |
| [app/infrastructure/persistence/sql.py](../../src/backend/app/infrastructure/persistence/sql.py) | Hàm thực thi SQL dùng chung | Mapping row, whitelist filter, cập nhật theo version |
| [app/infrastructure/persistence/models](../../src/backend/app/infrastructure/persistence/models) | Mô tả 13 bảng nghiệp vụ | Khóa ngoại, CHECK, UNIQUE, index và kiểu dữ liệu |
| [app/infrastructure/persistence/database.py](../../src/backend/app/infrastructure/persistence/database.py) | Engine và session đồng bộ/bất đồng bộ | API dùng AsyncSession; migration, seed và một phần test dùng đồng bộ |
| [app/infrastructure/persistence/base.py](../../src/backend/app/infrastructure/persistence/base.py) | Base và quy tắc tên constraint | Metadata cho schema và Alembic |
| [app/infrastructure/security/encryption.py](../../src/backend/app/infrastructure/security/encryption.py), [scripts/generate_local_keys.py](../../src/backend/scripts/generate_local_keys.py) | Fernet, blind index và tạo khóa local | Secret ngoài Git; phân biệt hash/mã hóa |
| [app/templates/dashboard.html](../../src/backend/app/templates/dashboard.html), [app/static/dashboard.js](../../src/backend/app/static/dashboard.js) | HTML tĩnh, token trong bộ nhớ | API tính số liệu, không frontend build |
| [app/infrastructure/security/credentials.py](../../src/backend/app/infrastructure/security/credentials.py) | Hash mật khẩu, JWT, OTP | Băm, chữ ký, hết hạn, so sánh hash |
| [app/domain/errors.py](../../src/backend/app/domain/errors.py), [app/api/errors.py](../../src/backend/app/api/errors.py) | Lỗi nghiệp vụ và handler HTTP | Mã lỗi ổn định, cấu trúc JSON thống nhất |
| [app/seed.py](../../src/backend/app/seed.py) | Điểm gọi seed | Cho phép chạy `python -m app.seed` |
| [migrations/env.py](../../src/backend/migrations/env.py) | Cấu hình migration | Đọc URL database và metadata |
| [migration schema gọn](../../src/backend/migrations/versions/20261126_0002_compact_backend_schema.py) | Bỏ bảng/cột chưa được API sử dụng | Nâng cấp từ migration ban đầu, giữ dữ liệu tài chính |
| [scripts/seed_data.py](../../src/backend/scripts/seed_data.py) | Dữ liệu demo | Role, người dùng, 20 khách hàng và dữ liệu tài chính mẫu |
| [scripts/build_postman_collection.py](../../src/backend/scripts/build_postman_collection.py), [scripts/run_postman_tests.py](../../src/backend/scripts/run_postman_tests.py) | Sinh collection Postman và chạy Newman | Có thay đổi dữ liệu demo; không phải bộ test cô lập của pytest |
| [scripts/export_database_diagram.py](../../src/backend/scripts/export_database_diagram.py) | Xuất cấu trúc database sang DBML và ChartDB | Công cụ tài liệu, đọc metadata database |
| [tests](../../src/backend/tests) | Kiểm thử tích hợp | Kiểm tra hành vi HTTP và tác động database |
| [Dockerfile](../../src/backend/Dockerfile), [docker-compose.yml](../../docker-compose.yml) | Đóng gói và chạy dịch vụ | Backend Python, PostgreSQL, Redis/RQ worker, Mailpit và ChartDB |
| `.env.example`, `requirements.txt`, `alembic.ini`, `pytest.ini` | Cấu hình mẫu và công cụ | `.env` là cấu hình local, không commit |
| `__init__.py` | Khai báo package và một số import tập trung | Không phải mỗi file đều chứa nghiệp vụ |
| [postman](../postman/README.md) | Collection 109 request và báo cáo Newman | Bằng chứng kiểm thử HTTP thật |
| [docs](..) | [SRS](../business-analysis/SRS.md), [use case](../business-analysis/USE_CASES.md), [luồng](../flows/FLOWS.md), [kiến trúc + DAL](ARCHITECTURE.md), [database](../database/DATABASE.md), [API](../api/API_GUIDE.md), [tiến độ](../verification/PROGRESS.md) | Sơ đồ Mermaid/DBML/ChartDB trong `docs/diagrams`; `reset-password-flow` và `background-job-flow` mô tả reset mật khẩu và RQ đã triển khai |

## 4 Kiến trúc và các khái niệm phải hiểu

```mermaid
flowchart LR
    A[Swagger hoặc API client] --> B[Router]
    B --> C[Service]
    C --> D[Repository]
    D --> E[SQLAlchemy AsyncSession]
    E --> F[(PostgreSQL)]
```

Đây là một backend triển khai chung, được chia module theo nghiệp vụ. Tính hướng dịch vụ thể hiện ở các năng lực như xác thực, chuyển tiền, thanh toán và báo cáo (mỗi luồng là một use case) với trách nhiệm rõ, giao tiếp qua API và lời gọi giữa các lớp. Các module chưa được triển khai thành những tiến trình độc lập.

**FastAPI** ánh xạ URL và HTTP method vào hàm Python. **Uvicorn** chạy ứng dụng ASGI để nhận kết nối HTTP. **Pydantic** phân tích, kiểm tra dữ liệu và tạo schema OpenAPI. **psycopg** là driver kết nối PostgreSQL. **SQLAlchemy** quản lý engine/session, thực thi SQL và mô tả model. **Alembic** quản lý thay đổi schema.

Một **engine** quản lý kết nối/pool. Một **session** là ngữ cảnh thao tác database cho request. Nhiều repository được service tạo với cùng session để các thao tác tài chính cùng thuộc transaction đang mở.

`async def` và `await` cho phép nhường thời gian xử lý khi chờ I/O database. Chúng không tự bảo vệ số dư và không thay thế row lock. Băm mật khẩu là công việc CPU/bộ nhớ; dùng async không khiến thao tác đó tự chuyển sang luồng riêng.

**Model, Row và Schema** là ba vai trò khác nhau. Model mô tả cấu trúc bảng. Row là dữ liệu đã đọc từ SQL. Schema mô tả dữ liệu được nhận/trả qua API. Runtime API dùng SQL tham số hóa và dataclass; model ORM vẫn dùng cho metadata, migration và một phần test.

## 5 Đọc một router và schema bằng lời

Mở [app/api/routes/transfers.py](../../src/backend/app/api/routes/transfers.py), hàm `create_transfer()`:

```python
@router.post("", response_model=PendingActionResponse, status_code=201)
async def create_transfer(
    data: TransferRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PendingActionResponse:
```

Cách giải thích: router có prefix `/transfers`, được main gắn thêm `/api/v1`, nên URL đầy đủ là `POST /api/v1/transfers`. FastAPI dùng `TransferRequest` để phân tích body. Dependency kiểm tra người gọi có role CUSTOMER và cấp session. Route gọi use case rồi trả dữ liệu theo `PendingActionResponse`, với HTTP 201 khi tạo thành công.

`Depends` là cơ chế cung cấp phụ thuộc. Trong cấu hình mặc định của FastAPI, cùng dependency trong một request được tái sử dụng; session dùng cho xác thực và nghiệp vụ đi qua `get_db()`.

Mở [app/application/schemas/transaction.py](../../src/backend/app/application/schemas/transaction.py):

```python
amount: Decimal = Field(gt=0, max_digits=19, decimal_places=4)
otp: str = Field(pattern=r"^\d{6}$")
```

Số tiền phải dương và phù hợp độ chính xác. OTP được biểu diễn bằng chuỗi để giữ số 0 ở đầu. Schema kiểm tra hình dạng dữ liệu; use case mới kiểm tra tài khoản thuộc ai, KYC và số dư.

`response_model` giới hạn các trường trả ra ngoài. `ConfigDict(from_attributes=True)` cho phép Pydantic đọc thuộc tính từ dataclass, không buộc dữ liệu đầu vào phải là dict. Ví dụ `UserRow` có `password_hash`, nhưng `SessionUserResponse` chỉ công khai id, username, email, status và role_name.

## 6 Xác thực và phân quyền

Đọc theo thứ tự [route xác thực](../../src/backend/app/api/routes/auth.py) → [đăng nhập](../../src/backend/app/application/auth/login.py) → [credentials.py](../../src/backend/app/infrastructure/security/credentials.py) → [dependencies.py](../../src/backend/app/api/dependencies/auth.py) → [xác thực token](../../src/backend/app/application/auth/verify_token.py).

Đăng ký kiểm tra trùng username/email/định danh, băm mật khẩu, tạo user role CUSTOMER với trạng thái ACTIVE, tạo customer và KYC request PENDING, ghi audit rồi commit. Unique constraint vẫn là lớp bảo vệ cuối nếu hai request cùng vượt qua bước kiểm tra trùng. Đăng ký chưa mở tài khoản ngân hàng.

Đăng nhập tìm user, kiểm tra ACTIVE và xác minh mật khẩu. Sai thông tin trả lỗi chung `INVALID_CREDENTIALS` và ghi audit thất bại. Thành công cập nhật `last_login_at`, ghi audit, commit rồi phát hành access token.

Mật khẩu được băm bằng Argon2 qua pwdlib. Hash mật khẩu không dùng để giải mã lấy lại mật khẩu gốc; thư viện xác minh mật khẩu nhập vào với hash đã lưu.

JWT chứa `sub`, `user_id`, `username`, `role`, `iat`, `exp`, được ký bằng secret và thuật toán cấu hình. JWT này có chữ ký để phát hiện chỉnh sửa; nội dung payload không được mã hóa. Hạn mặc định là 30 phút, có thể đổi bằng cấu hình.

Với request có bảo vệ, `OAuth2PasswordBearer` lấy Bearer token. `get_current_user()` xác minh JWT, lấy `sub`, đọc user hiện tại từ database và kiểm tra ACTIVE. `UserRepository` JOIN với roles, nên `require_roles()` dùng vai trò hiện tại từ database. Role trong token không phải nguồn quyết định duy nhất.

**Authentication** xác định người gọi là ai. **Authorization** xác định người đó được làm gì. **Ownership** xác định bản ghi có thuộc người gọi không. Có role CUSTOMER vẫn phải kiểm tra source account thuộc customer đó.

`POST /auth/login` nhận JSON. `POST /auth/token` nhận form cho OAuth2 Swagger và ẩn khỏi OpenAPI; user bật 2FA nhận 401 TWO_FACTOR_REQUIRED, phải dùng login JSON và login/2fa. Cả hai dùng chung use case `DangNhap`. `GET /auth/me` trả phiên hiện tại. Chưa có API refresh hoặc logout/revoke từng phiên; đổi/reset mật khẩu thu hồi JWT có iat trước password_changed_at (độ phân giải 1 giây).

## 7 Database và ý nghĩa các bảng

| Bảng | Giải thích ngắn |
|---|---|
| `roles` | Ba vai trò ADMIN, EMPLOYEE, CUSTOMER |
| `users` | Tài khoản đăng nhập, hash mật khẩu và trạng thái |
| `customers` | Hồ sơ khách hàng, trạng thái KYC và version |
| `kyc_requests` | Các yêu cầu KYC cùng thông tin xét duyệt |
| `accounts` | Tài khoản ngân hàng, số dư hiện tại và version |
| `payees` | Người thụ hưởng được khách hàng lưu |
| `transactions` | Giao dịch nghiệp vụ, số tiền, nguồn/đích và trạng thái |
| `transaction_entries` | Tác động DEBIT/CREDIT trên từng tài khoản |
| `invoices` | Hóa đơn và trạng thái thanh toán |
| `payments` | Các lần thử thanh toán một hóa đơn |
| `otp_codes` | Hash OTP, mục đích, đích nghiệp vụ, hạn dùng và số lần sai |
| `notifications` | Thông báo được lưu trong database |
| `audit_logs` | Ai làm gì với tài nguyên nào, thời gian và snapshot |

Các quan hệ nên vẽ được: user gắn một role; user có tối đa một customer; customer có nhiều account, payee và invoice; transaction có nhiều entry; invoice có nhiều payment attempt; mỗi payment gắn tối đa một transaction qua khóa ngoại unique.

`users` là tài khoản đăng nhập, còn `accounts` là tài khoản ngân hàng chứa tiền. `transactions` là giao dịch nghiệp vụ, còn transaction database là cơ chế commit/rollback. `payments` mô tả việc trả hóa đơn, `transaction_entries` mô tả tác động số dư.

Tiền dùng `Decimal` và PostgreSQL `NUMERIC(19,4)`, tránh sai số biểu diễn kiểu float nhị phân. 19 là tổng số chữ số, 4 là số chữ số sau dấu thập phân. Mã API hiện cho phép đến bốn chữ số thập phân; chưa có rule riêng ép VND phải nguyên đồng.

Các constraint tiêu biểu trong [entities.py](../../src/backend/app/infrastructure/persistence/models) và migration:

- `accounts.balance >= 0` bảo vệ số dư không âm.
- `transaction_entries` kiểm tra số dư sau bằng số dư trước cộng/trừ amount đúng theo CREDIT/DEBIT.
- UNIQUE `(transaction_id, account_id, entry_type)` ngăn trùng cùng loại entry trên cùng account của một transaction.
- Partial unique index `uq_payments_successful_invoice` chỉ áp dụng khi payment có status SUCCESS, nên một invoice có thể có nhiều lần thử nhưng tối đa một lần SUCCESS.
- Khóa ngoại giữ liên kết giữa account, customer, transaction và payment. Nhiều liên kết tài chính dùng `ON DELETE RESTRICT`.
- Cột `version` phải dương; version được tăng khi cập nhật các bản ghi có kiểm soát phiên bản.

Index hỗ trợ truy vấn theo account/thời gian/trạng thái; index cũng làm tăng chi phí ghi và dung lượng, nên được chọn theo cách truy vấn.

## 8 Giải thích chuyển tiền nội bộ từ đầu đến cuối

Mở [create_transfer.py](../../src/backend/app/application/transfers/create_transfer.py) và [confirm_transfer.py](../../src/backend/app/application/transfers/confirm_transfer.py). Ba phần cần nắm là kiểm tra KYC (`HoSoKhachHang.lay_da_xac_minh`), tạo yêu cầu và xác nhận.

### Bước tạo yêu cầu

`TaoChuyenTien.thuc_hien()` kiểm tra customer tồn tại và KYC VERIFIED. Source account phải thuộc khách hàng, ACTIVE và đủ tiền cho amount. Nếu bank code là LOCAL hoặc OUR_BANK, backend tìm tài khoản đích, ngăn chuyển cho chính mình, kiểm tra trạng thái và loại tiền của đích.

Use case tạo `transactions` với status PENDING, fee 0; tạo OTP purpose TRANSFER gắn transaction_id; ghi audit TRANSFER_CREATED rồi commit. Response có transaction_id và development_otp khi đang development. **Bước tạo yêu cầu chưa cập nhật balance và chưa giữ chỗ tiền.**

Kết quả có thể diễn giải như sau: hệ thống đã lưu đề nghị chuyển tiền và thông tin để xác thực; tiền chỉ được xử lý ở request xác nhận sau đó.

### Bước xác nhận và chuyển tiền

`XacNhanChuyenTien.thuc_hien()` thực hiện theo thứ tự:

1. Kiểm tra lại customer và KYC.
2. Đọc transaction với `FOR UPDATE`, xác nhận source thuộc người gọi.
3. Từ chối transaction đã SUCCESS, FAILED hoặc CANCELLED.
4. Xác minh OTP gắn đúng user, purpose và transaction_id.
5. Khóa các tài khoản liên quan theo thứ tự ID tăng dần.
6. Đọc snapshot sau khóa, kiểm tra lại trạng thái source, số dư cho amount cộng fee và trạng thái đích.
7. Cập nhật số dư source, ghi entry DEBIT.
8. Cập nhật số dư destination, ghi entry CREDIT.
9. Đánh dấu transaction SUCCESS, ghi audit và notification trong database.
10. Commit toàn bộ phần xác nhận.

```mermaid
sequenceDiagram
    participant C as API client
    participant S as Use case chuyển tiền
    participant D as PostgreSQL
    C->>S: Tạo yêu cầu chuyển tiền
    S->>D: INSERT PENDING, OTP hash, audit
    S->>D: COMMIT
    S-->>C: transaction_id và OTP development
    C->>S: Xác nhận OTP
    S->>D: Khóa transaction và OTP, xác minh
    S->>D: Khóa accounts theo ID, kiểm tra lại
    S->>D: UPDATE balances, INSERT entries
    S->>D: SUCCESS, audit, notification
    S->>D: COMMIT
    S-->>C: Kết quả SUCCESS
```

Ví dụ minh họa, fee bằng 0:

| Tài khoản | Trước chuyển | Biến động | Sau chuyển |
|---|---:|---:|---:|
| A | 20.000.000 | DEBIT 100.000 | 19.900.000 |
| B | 10.000.000 | CREDIT 100.000 | 10.100.000 |

`transactions` có một bản ghi nghiệp vụ thành công; `transaction_entries` có hai dòng thể hiện tác động lên hai tài khoản. Tổng số dư hai tài khoản giữ nguyên trong ví dụ không có phí.

### Transaction database và rollback

Các truy vấn của bước xác nhận dùng chung AsyncSession. SQLAlchemy tự bắt đầu transaction khi session cần làm việc với database; code không cần có một câu `BEGIN` viết tay mới có transaction. Cuối luồng service gọi `await self.session.commit()`.

Nếu đã trừ source nhưng bước cộng destination hoặc ghi entry bị lỗi trước commit, ngoại lệ đi qua `get_db()`, dependency gọi rollback. Các cập nhật đang mở của bước xác nhận được hủy cùng nhau.

Có hai request và hai lần commit riêng: commit tạo PENDING, rồi commit xác nhận. Rollback bước xác nhận không xóa giao dịch PENDING đã commit trước đó. OTP hợp lệ được consume trong transaction đang xác nhận; nếu bước tài chính sau đó rollback thì thay đổi consumed_at cũng rollback.

Lỗi thiếu tiền hoặc OTP hết hạn hiện trả lỗi mà không tự đổi mọi transaction sang FAILED. Một yêu cầu đã tạo có thể tiếp tục nằm ở PENDING. Chỉ nhánh gateway từ chối trong service có code đổi FAILED; mock hiện tại luôn trả success.

## 9 Cạnh tranh dữ liệu và cách giải thích các khóa

Giả sử A có 20 triệu, hai yêu cầu cùng muốn chuyển 15 triệu. Nếu chỉ kiểm tra trước OTP, cả hai có thể cùng thấy 20 triệu và cùng vượt qua. Vì vậy validation ở bước tạo chỉ là sơ bộ.

Khi xác nhận, request thứ nhất lấy khóa account A. Request thứ hai phải chờ. Request thứ nhất chuyển thành công và commit, A còn 5 triệu. Request thứ hai đọc lại account sau khi có khóa, phát hiện không đủ 15 triệu và trả 409. Đây là tình huống được test trực tiếp.

Trong [account_repository.py](../../src/backend/app/infrastructure/persistence/repositories/account_repository.py), `lock_accounts()` dùng:

```sql
SELECT a.*, c.full_name AS customer_name
FROM accounts a JOIN customers c ON c.id = a.customer_id
WHERE a.id = ANY(:ids) AND a.is_deleted = false
ORDER BY a.id FOR UPDATE OF a
```

`ANY(:ids)` chọn tập ID; `ORDER BY` giúp các request khóa account theo thứ tự thống nhất; `FOR UPDATE OF a` khóa các dòng account. Ví dụ A chuyển B và B chuyển A đều lấy khóa theo ID nhỏ trước, giúp giảm nguy cơ deadlock do khóa account ngược thứ tự. Cách này không phải bằng chứng rằng toàn hệ thống không bao giờ có deadlock.

Khóa transaction bảo vệ hai request xác nhận cùng transaction_id. Khóa account bảo vệ nhiều transaction_id khác nhau cùng sử dụng một số dư. Khóa OTP bảo vệ việc kiểm tra/consume cùng mã. Khóa invoice trong thanh toán bảo vệ nhiều payment attempt cùng nhắm một hóa đơn.

Kiểm soát version trong [app/infrastructure/persistence/sql.py](../../src/backend/app/infrastructure/persistence/sql.py) tương đương:

```sql
UPDATE accounts
SET balance = :new_balance,
    version = version + 1
WHERE id = :account_id AND version = :expected_version
RETURNING version;
```

Đây là SQL rút gọn minh họa cùng điều kiện với helper. Nếu không cập nhật được dòng nào, snapshot đã cũ và service trả VERSION_CONFLICT. Row lock điều phối quyền cập nhật trong transaction; version phát hiện dùng dữ liệu cũ. Dataclass frozen không tự thay đổi sau câu UPDATE, nên khi giải thích phải phân biệt snapshot Python với dữ liệu trong PostgreSQL.

Một transaction đã SUCCESS sẽ bị từ chối khi verify lại. Nhưng gọi API tạo transfer hai lần vẫn tạo hai yêu cầu khác nhau. API chưa có idempotency để gộp yêu cầu tạo bị gửi lặp; schema gọn đã bỏ cột idempotency_key dự phòng.

## 10 OTP và các chi tiết hay bị hỏi

Đọc [DichVuOtp](../../src/backend/app/application/common/otp.py), [OtpRepository](../../src/backend/app/infrastructure/persistence/repositories/otp_repository.py) và các hàm OTP trong [credentials.py](../../src/backend/app/infrastructure/security/credentials.py).

`secrets.randbelow(1_000_000)` sinh số, định dạng `:06d` giữ đủ sáu chữ số. Hệ thống lưu v2$ + HMAC-SHA256 bằng OTP_HASH_KEY riêng; mã legacy dùng JWT secret cũ đến hết hạn; không lưu mã rõ trong bảng. `hmac.compare_digest` dùng để so sánh hash theo cách hạn chế lộ thông tin thời gian.

OTP có hạn năm phút, tối đa năm lần sai. Truy vấn chọn mã chưa consumed, đúng user, purpose và target, rồi khóa bằng FOR UPDATE. `IS NOT DISTINCT FROM` so sánh được cả trường hợp hai giá trị NULL, phù hợp khi OTP chỉ gắn transaction hoặc payment.

Khi sai OTP, service tăng failed_attempts và commit trước khi ném INVALID_OTP để số lần sai vẫn được giữ. Vì thế không thể nói mọi request trả lỗi đều không commit gì. Khi đúng OTP, chỉ cập nhật consumed_at và để service tài chính commit cùng luồng tiền.

Development trả thêm mã qua `development_otp` để demo; môi trường khác trả `null`. Sau khi commit bước tạo, `GuiThongBao.send_otp` gửi mã qua kênh `OTP_CHANNEL` (email tới Mailpit http://127.0.0.1:8025, hoặc SMS mô phỏng). Gửi lỗi không rollback giao dịch PENDING, chỉ ghi log và audit `NOTIFICATION_DELIVERY_FAILED`. Mã OTP không được ghi vào log hay database dạng rõ.

## 11 Thanh toán hóa đơn và chuyển liên ngân hàng

[Use case tạo thanh toán](../../src/backend/app/application/payments/create_payment.py) lấy số tiền từ invoice trong database. Client chỉ gửi invoice_id và account_id, nên không tự sửa amount thanh toán bằng request.

Bước tạo kiểm tra KYC, invoice thuộc customer và UNPAID, account thuộc customer, ACTIVE và đủ tiền. Sau đó tạo transaction BILL_PAYMENT, payment PENDING, OTP purpose BILL_PAYMENT gắn payment_id rồi commit.

Bước xác nhận khóa payment, xác minh ownership và OTP, khóa account rồi invoice, kiểm tra lại trạng thái/số dư. Nó trừ số dư, ghi DEBIT, cập nhật transaction SUCCESS, payment SUCCESS và invoice PAID, ghi audit/notification rồi commit.

Một invoice có thể có hai payment PENDING, nhưng khi xác nhận, khóa invoice khiến request sau thấy hóa đơn đã PAID. Partial unique index là lớp ràng buộc bổ sung ở database. Bộ test cạnh tranh kiểm tra chỉ một request thành công và số dư bị trừ đúng một lần.

[InterbankGateway](../../src/backend/app/infrastructure/gateway/interbank.py) hiện trả `success=True` và mã tham chiếu giả. Không có tài khoản đích nội bộ để cộng tiền, nên luồng liên ngân hàng chỉ ghi tác động giảm tiền nguồn trong database này. Các entry hiện là sổ phát sinh tài khoản khách hàng; chưa phải hệ thống kế toán ngân hàng đầy đủ với tài khoản đối ứng cho mọi luồng ngoài.

Nếu thay mock bằng ngân hàng thật, PostgreSQL rollback không thể tự thu hồi tác động bên hệ thống ngoài. Cần thiết kế trạng thái xử lý, idempotency phía tích hợp, timeout, đối soát và cơ chế xử lý khi không rõ kết quả. Đây là hướng mở rộng; implementation hiện gọi mock trong bước xác nhận đang giữ transaction database.

## 12 Các module còn lại

| Module | File chính | Cách hoạt động |
|---|---|---|
| Tài khoản và sao kê | [LapSaoKe](../../src/backend/app/application/common/statement.py), [QuyenTaiKhoan](../../src/backend/app/application/common/account_access.py) | Kiểm tra ownership với CUSTOMER; đọc balance; dựng sao kê từ entries SUCCESS theo thời gian |
| Hồ sơ và KYC | [application/customers](../../src/backend/app/application/customers) | Đọc hồ sơ; review cập nhật customer theo version, đóng yêu cầu KYC PENDING mới nhất, ghi audit và notification |
| Hóa đơn | [application/invoices](../../src/backend/app/application/invoices) | Liệt kê hóa đơn theo customer; khi đọc một hóa đơn kiểm tra ownership; staff tạo và nhập file |
| Người thụ hưởng | [application/payees](../../src/backend/app/application/payees) | Lưu/xem danh sách theo customer; kiểm tra quyền khi xóa; soft delete và audit |
| Lịch sử | [application/transactions](../../src/backend/app/application/transactions) | CUSTOMER được giới hạn theo tài khoản nguồn hoặc đích của mình; staff xem phạm vi rộng hơn |
| Báo cáo | [application/reports](../../src/backend/app/application/reports) | Lấy customer rồi gọi các truy vấn tổng hợp trong ReportRepository |
| Audit | [GhiNhatKy](../../src/backend/app/application/common/audit_log.py) | Lưu actor, action, tài nguyên, before/after; che các khóa nhạy cảm ở cấp đầu của dict |
| Thông báo | [GuiThongBao](../../src/backend/app/application/common/notification.py) | Ghi IN_APP vào database; gửi email/SMS mô phỏng sau commit |
| Health | [KiemTraSucKhoe](../../src/backend/app/application/system/health_check.py) | Gọi repository kiểm tra database bằng truy vấn đơn giản |
| Quản trị | [admin.py](../../src/backend/app/api/routes/admin.py) | Phân quyền theo endpoint rồi gọi use case |

Sao kê lấy balance_before của entry đầu và balance_after của entry cuối trong kỳ. Khi không có entry trong kỳ, code tìm entry trước kỳ, rồi đến balance_before của entry đầu tiên sau kỳ; chỉ khi tài khoản không có cả hai mới dùng account.balance. Muốn hỗ trợ lịch sử hoàn chỉnh cần có dữ liệu số dư đầu kỳ đầy đủ; không nên khẳng định fallback luôn đúng cho mọi trường hợp dữ liệu lịch sử thiếu.

Báo cáo summary dùng tổng balance tài khoản, tổng CREDIT/DEBIT của giao dịch SUCCESS. `transaction_count` hiện đếm entry, không phải COUNT DISTINCT transaction. Phân loại chi tiêu đang theo transaction_type, ví dụ BILL_PAYMENT và INTERNAL_TRANSFER, chưa phải phân loại sinh hoạt như ăn uống/du lịch.

Soft delete chỉ đổi is_deleted; actor và thời gian được giữ trong audit_logs, không xóa vật lý. Unique constraint của payee vẫn bao gồm bản ghi đã xóa mềm, nên thêm lại cùng customer/bank/account có thể bị conflict. Phân quyền runtime dựa role và ownership; hai bảng quyền chi tiết chưa dùng đã được bỏ khỏi schema.

KYC review yêu cầu lý do khi REJECTED và dùng version để chống cập nhật dựa trên snapshot cũ. Service hiện chưa bắt buộc trạng thái customer phải PENDING trước review; không trình bày rằng code đã chặn mọi lần xét duyệt lại.

## 13 Truy vấn SQL và xử lý lỗi

Repository truyền giá trị bằng bind parameters, ví dụ:

```python
await query_one(
    self.session,
    "SELECT * FROM accounts WHERE id=:id",
    {"id": account_id},
    AccountRow,
)
```

Đây là ví dụ rút gọn minh họa cách gọi helper. Dữ liệu người dùng không được nối thành cú pháp SQL. Tên bảng/cột là thành phần cú pháp nên helper `where()` và `update_versioned()` lấy chúng từ whitelist cố định. Việc dùng f-string trong update helper dựa whitelist khác với nối trực tiếp tên cột do client tự cung cấp.

`query()` trả danh sách dataclass; `query_one()` trả một dataclass hoặc None; `scalar()` trả một giá trị; `execute()` thực thi câu SQL. `_map()` lấy các trường tương ứng dataclass từ result mapping.

Repository không commit; phần lớn commit nằm ở use case. `DichVuOtp` có commit riêng cho lần nhập sai, và use case đăng nhập cũng commit audit đăng nhập thất bại.

`AppError` mang code, message và status_code. Handler đổi lỗi nghiệp vụ sang JSON nhất quán. ValidationError của Pydantic thành HTTP 422. Mã trạng thái thường gặp:

| HTTP | Ý nghĩa trong repo | Ví dụ |
|---|---|---|
| 200 | Thành công | Đọc dữ liệu, xác nhận chuyển tiền |
| 201 | Đã tạo | Đăng ký, tạo transfer/payment |
| 204 | Thành công không body | Xóa mềm payee |
| 400 | OTP không hợp lệ/hết hạn | INVALID_OTP, OTP_EXPIRED |
| 401 | Chưa xác thực hoặc token không hợp lệ | INVALID_TOKEN |
| 403 | Không có quyền hoặc KYC chưa đạt | PERMISSION_DENIED, KYC_NOT_VERIFIED |
| 404 | Không tìm thấy tài nguyên | ACCOUNT_NOT_FOUND |
| 409 | Xung đột trạng thái/điều kiện | INSUFFICIENT_BALANCE, VERSION_CONFLICT |
| 422 | Dữ liệu đầu vào không hợp lệ | Số tiền âm, OTP sai định dạng |
| 429 | Vượt rate limit | RATE_LIMITED |
| 503 | Database không sẵn sàng ở health | DATABASE_UNAVAILABLE |

Không có handler tổng quát chuyển mọi exception thành AppError. Lỗi bất ngờ vẫn có thể thành HTTP 500. Dependency database vẫn rollback transaction đang mở khi exception đi qua.

### Các lớp bảo vệ HTTP: SQL injection, XSS, CSRF, CORS, rate limit

**SQL injection.** Mọi giá trị do client gửi đi vào SQL dưới dạng bind parameter (`:name`); psycopg gửi giá trị tách khỏi câu lệnh nên giá trị không bao giờ được hiểu là cú pháp SQL. Phần không thể bind (tên bảng, tên cột, chiều sắp xếp) chỉ lấy từ whitelist trong code: `where()` từ chối khóa lọc ngoài danh sách, `update_versioned()` chỉ nhận bảng/cột trong `VERSIONED_COLUMNS`. Pydantic ép kiểu ID là số nguyên và validate body trước khi tới repository. Engine bật `hide_parameters=True` để lỗi SQL không lộ giá trị.

**XSS.** API trả JSON với `Content-Type: application/json` và header `X-Content-Type-Options: nosniff`, nên trình duyệt không đoán lại kiểu nội dung thành HTML. Trang HTML do backend phục vụ (template sao kê ở Phần 6, dashboard ở Phần 11) dùng Jinja2 autoescape và CSP `default-src 'self'`: script lạ hoặc inline script bị trình duyệt chặn. Riêng `/docs`, `/redoc` được nới cho bundle Swagger/ReDoc từ jsDelivr và inline script khởi tạo của FastAPI. `X-Frame-Options: DENY` và `frame-ancestors 'none'` chống clickjacking; `Referrer-Policy: no-referrer` không gửi URL ra ngoài.

**CSRF.** CSRF lợi dụng việc trình duyệt **tự gửi cookie** kèm request do trang khác tạo ra. Backend không dùng cookie phiên: JWT đi trong header `Authorization: Bearer`, trang khác không thể tự gắn header này. CORS chỉ cho các origin trong `CORS_ORIGINS`, `allow_credentials=False`; production từ chối `*` ngay khi khởi động. Vì vậy không cần CSRF token. Nếu sau này lưu token trong cookie thì phải thêm `SameSite`, CSRF token và kiểm tra `Origin`.

**Rate limit.** slowapi đếm theo IP trên Redis: đăng nhập JSON và form OAuth2 dùng chung 10 lần/phút, mỗi endpoint `verify-otp` 10 lần/phút (mỗi OTP còn giới hạn 5 lần sai riêng). Vượt ngưỡng trả HTTP 429, `RATE_LIMITED`, header `Retry-After`. Redis lỗi thì slowapi chuyển sang bộ đếm trong bộ nhớ của tiến trình. Sau reverse proxy cần truyền IP thật của client, nếu không mọi client sẽ chung một IP.

**Cache.** Báo cáo cá nhân cache 60 s, báo cáo admin 30 s, danh mục 1 giờ trên Redis. Sau commit một giao dịch SUCCESS, service xóa cache báo cáo của khách ở cả hai đầu và báo cáo admin. Mọi lệnh Redis có timeout 200 ms; lỗi thì bỏ qua Redis 30 s và đọc thẳng PostgreSQL, nên Redis chết không làm hỏng API. Xử lý chuyển tiền không bao giờ đọc số dư từ cache.

## 14 Kiểm thử và triển khai

[tests/integration/conftest.py](../../src/backend/tests/integration/conftest.py) chọn database tên bắt đầu bằng online_banking_test, tạo database nếu thiếu, chạy migration, rồi TRUNCATE và seed trước mỗi case. Cấu hình database test được đặt trước khi import app để engine sử dụng đúng database.

| File | Số hàm test | Nội dung |
|---|---:|---|
| `test_auth.py` | 5 | Đăng ký, đăng nhập, phân quyền, auth/me và yêu cầu xác thực |
| `test_accounts.py` | 1 | Xem số dư |
| `test_transfers.py` | 5 | Chuyển thành công, thiếu tiền, KYC, OTP sai và hết hạn |
| `test_payments.py` | 1 | Thanh toán hóa đơn |
| `test_api_contract.py` | 4 | Chuỗi API, chuyển khoản cạnh tranh, thanh toán cạnh tranh, version và whitelist |
| `test_schema_migration.py` | 2 | Migration giữ dữ liệu tài chính; audit giữ actor và thời gian xóa payee |

Ngoài 18 test tích hợp ban đầu còn có test thông báo, logging và `tests/unit/` (service với repository giả); số liệu mới nhất ở [PROGRESS.md](../verification/PROGRESS.md). Test cạnh tranh dùng ThreadPoolExecutor gửi hai request xác nhận cùng lúc. Trường hợp hai chuyển khoản 15 triệu từ số dư 20 triệu kỳ vọng một HTTP 200, một HTTP 409 và chỉ trừ 15 triệu. Trường hợp hai payment của một invoice cũng kỳ vọng một thành công và một conflict.

Các test này chứng minh các kịch bản đã kiểm tra, chưa thay thế kiểm thử tải, kiểm toán bảo mật và xác minh mọi trạng thái lỗi.

Lệnh chạy với database test riêng:

```powershell
$env:TEST_POSTGRES_DB = 'online_banking_test_bao_ve'
cd src/backend
..\..\.venv\Scripts\python.exe -m pytest
Remove-Item Env:TEST_POSTGRES_DB
```

[Dockerfile](../../src/backend/Dockerfile) dùng Python 3.12 slim, cài requirements, copy source và chạy bằng appuser. Lệnh khởi động chạy `alembic upgrade head` trước Uvicorn. [docker-compose.yml](../../docker-compose.yml) định nghĩa db, backend và chartdb. ChartDB là công cụ xem sơ đồ database, không tham gia xử lý tiền.

Trên host, PostgreSQL dùng localhost:5433; bên trong mạng Compose, backend kết nối db:5432. Volume postgres_data giữ dữ liệu qua lần tạo lại container. Healthcheck database hỗ trợ backend chờ database sẵn sàng. Trên Windows, session.py chọn event loop tương thích psycopg async; lệnh local được repo hướng dẫn dùng `--reload`.

Alembic là quản lý phiên bản schema, seed là tạo/cập nhật dữ liệu demo. Seed không đồng nghĩa reset: số dư account đã tồn tại không bị đưa về ban đầu, còn credential/trạng thái user seed được cập nhật theo script.

## 15 Những giới hạn nên trả lời trung thực

| Chủ đề | Trạng thái hiện tại | Hướng phát triển phù hợp |
|---|---|---|
| Chuyển liên ngân hàng | Mock gateway luôn trả success | Tích hợp thật, idempotency, timeout và đối soát |
| Gửi OTP | Email SMTP (Mailpit local) qua hàng đợi RQ, SMS mô phỏng; không log mã | Tích hợp nhà cung cấp SMS thật |
| Reset mật khẩu, 2FA | Đã có: token reset và OTP 2FA trong `otp_codes`, thu hồi JWT theo `password_changed_at` (độ phân giải 1 giây) | Refresh token, đăng xuất từng phiên |
| Idempotency tạo giao dịch | Chưa triển khai; đã bỏ cột dự phòng | Nhận key, lưu và trả lại kết quả cho yêu cầu lặp |
| Job nền | RQ + Redis: email và xuất file lớn; trạng thái/file trong Redis TTL 1 giờ, không có bảng jobs | Lưu file ra object storage nếu cần giữ lâu |
| Quản lý account | API chủ yếu đọc | Bổ sung mở, khóa, đóng tài khoản với rule và audit |
| KYC | Review thủ công và version; chưa tích hợp định danh thật | Bổ sung tài liệu, tái nộp và guard chuyển trạng thái |
| Tiền đa loại | Có currency; một số kiểm tra còn cần hoàn thiện | Kiểm tra currency account/invoice và rule số lẻ theo tiền tệ |
| Transaction PENDING | Không giữ chỗ tiền, chưa có job dọn/hủy tự động | Thiết kế expire/cancel và xử lý pending |
| Phân quyền | Role và ownership qua bảng roles | Có thể thiết kế policy resource/action khi mở rộng |
| Khả năng vận hành | Demo local/Docker, rate limit, JSON log, cache và CI | Khôi phục backup, kiểm thử tải và đánh giá trước vận hành |

Cách diễn đạt: “Trong phạm vi hiện tại, em đã làm X bằng đoạn code Y. Để đáp ứng trường hợp Z, cần bổ sung A và B.” Trả lời theo hành vi thực tế, không xem sự tồn tại của bảng hoặc sơ đồ là bằng chứng chức năng đã chạy.

Refresh và idempotency chưa triển khai; schema gọn đã bỏ các bảng dự phòng của thiết kế cũ. Code chuyển tiền/thanh toán hiện chủ yếu tạo PENDING rồi chuyển SUCCESS; không tự đi qua mọi trạng thái có trong CHECK constraint. Hiện có 48 cặp method/path: 45 nghiệp vụ dưới /api/v1 (kể cả auth/token ẩn), ba route hệ thống /, /health, /dashboard. Không tính route tài liệu tự sinh trong số này.

## 16 Kịch bản demo Swagger trong khoảng 6 phút

Demo này có tạo giao dịch và thay đổi số dư trên database local. Ghi lại số dư thực tế trước khi bắt đầu; không lấy số dư seed làm kết quả bắt buộc. Dùng một khoản nhỏ phù hợp số dư. OTP phải được tạo ngay trước bước xác nhận vì chỉ có hạn năm phút.

**Chuẩn bị trước giờ trình bày.** Mở Swagger, editor ở confirm_transfer.py và tests/integration/test_api_contract.py. Chạy GET /health để kiểm tra database. Backend hiện chạy ở cổng 8000; không khởi động thêm một backend khác cùng cổng. Nếu phải mở lại local:

```powershell
cd src/backend
docker compose up -d db
..\..\.venv\Scripts\python.exe -m alembic upgrade head
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Không cần chép đè `.env` đang có. Database chưa có dữ liệu thì mới cân nhắc `python -m app.seed`; seed không phải lệnh reset demo.

**Đăng nhập.** Bấm Authorize, dùng customer1 / Customer@123 nếu credential seed chưa đổi. Gọi GET /api/v1/auth/me để chứng minh username và role. Gọi GET /api/v1/accounts, tìm số tài khoản 1000000001, ghi id và balance. ID database khác với account_number; dùng id thật từ response.

**Tạo yêu cầu chuyển 100.000 đồng.** POST /api/v1/transfers với JSON bên dưới, thay source_account_id bằng id vừa lấy:

```json
{
  "source_account_id": 1,
  "destination_account_number": "1000000002",
  "bank_code": "LOCAL",
  "amount": "100000",
  "description": "Demo bao ve backend"
}
```

Ghi transaction_id và development_otp. Nói: “Giao dịch đã được lưu PENDING, nhưng chưa trừ tiền.” Gọi lại balance để chứng minh.

**Nhập sai OTP một lần.** Chọn một chuỗi sáu số khác mã thật vừa trả về, gọi POST /api/v1/transfers/{transaction_id}/verify-otp. Kỳ vọng HTTP 400, INVALID_OTP, số dư không đổi. Đầu vào dạng 123 hoặc abc sẽ bị 422 từ schema, không chứng minh kiểm tra đúng/sai mã trong nghiệp vụ.

**Xác nhận bằng mã đúng.** Cùng transaction_id, gửi:

```json
{"otp":"MA_SAU_SO_THUC_TE"}
```

Thay toàn bộ chuỗi minh họa bằng development_otp thật. Kỳ vọng HTTP 200, status SUCCESS. Gọi lại balance và statement: số dư nguồn giảm 100.000, có dòng DEBIT của transaction_code vừa tạo. Có thể đăng nhập customer2 để chứng minh nguồn bên kia tăng tương ứng.

**Xác nhận lặp cùng ID.** Gửi lại verify-otp của transaction đã SUCCESS, với body vẫn đúng định dạng sáu số. Kỳ vọng HTTP 409, TRANSACTION_ALREADY_COMPLETED; số dư không giảm thêm. Nói rõ đây là ngăn thực thi lại cùng transaction, còn API tạo mới chưa gộp request theo idempotency key.

**Chứng minh phân quyền.** Vẫn token CUSTOMER, gọi GET /api/v1/admin/users. Kỳ vọng 403. Sau đó đổi Authorize sang admin để xem audit logs; tùy số dòng cần tăng page_size hoặc chọn trang chứa sự kiện mới.

Nếu còn thời gian, lấy một invoice UNPAID qua GET /invoices, tạo payment với invoice_id và account_id, xác nhận bằng OTP riêng của payment, rồi đọc lại invoice PAID. Không dùng lại OTP chuyển khoản cho payment. Khi tất cả hóa đơn đã PAID, ưu tiên demo chuyển tiền và trình bày test thanh toán thay vì sửa trạng thái hóa đơn trực tiếp.

## 17 SQL đọc dữ liệu để minh họa luồng tiền

Các truy vấn sau chỉ đọc. Có thể chạy trong công cụ SQL đã kết nối đúng database local; chúng không yêu cầu biết trước primary key.

Xem hai số dư:

```sql
SELECT account_number, balance, currency, version
FROM accounts
WHERE account_number IN ('1000000001', '1000000002')
ORDER BY account_number;
```

Xem các giao dịch gần nhất:

```sql
SELECT id, transaction_code, transaction_type, status,
       source_account_id, destination_account_id, amount, fee
FROM transactions
ORDER BY id DESC
LIMIT 10;
```

Đối chiếu giao dịch với các dòng sổ phát sinh:

```sql
SELECT t.transaction_code, t.status, a.account_number,
       e.entry_type, e.amount, e.balance_before, e.balance_after
FROM transaction_entries e
JOIN transactions t ON t.id = e.transaction_id
JOIN accounts a ON a.id = e.account_id
ORDER BY e.id DESC
LIMIT 10;
```

Phân biệt invoice với payment attempt:

```sql
SELECT i.invoice_code, i.status AS invoice_status,
       p.id AS payment_id, p.status AS payment_status, p.amount
FROM invoices i
LEFT JOIN payments p ON p.invoice_id = i.id
ORDER BY i.id, p.id;
```

## 18 Câu hỏi phản biện và câu trả lời mẫu

**1. Vì sao chia Router, Service và Repository?** Router tập trung hợp đồng HTTP; Service tập trung quy tắc và transaction; Repository tập trung truy vấn. Cách chia này giúp thay đổi API hoặc câu SQL ít tác động phần khác và kiểm thử luồng nghiệp vụ rõ hơn.

**2. Đề tài hướng dịch vụ thể hiện ở đâu?** Các năng lực Auth, Transfer, Payment, Report được chia thành service có trách nhiệm rõ và được cung cấp qua HTTP API. Cách triển khai hiện tại là một ứng dụng modular monolith, dùng chung database.

**3. Có phải dùng SQLAlchemy tức là CRUD bằng ORM?** Trong repo, SQLAlchemy quản lý kết nối/session và thực thi SQL tham số hóa. Repository runtime trả dataclass. Declarative model vẫn mô tả schema và được dùng trong một phần test.

**4. Tại sao không để repository commit?** Transfer cần cập nhật nhiều account, entry, trạng thái, audit cùng nhau. Nếu mỗi repository commit riêng sẽ có nguy cơ chỉ ghi được một phần. Service điều phối bằng cùng session và commit khi đủ các bước.

**5. Em đảm bảo ACID như thế nào?** PostgreSQL transaction cung cấp nền tảng: Atomicity gom các cập nhật bước xác nhận thành một lần commit; Consistency kết hợp rule service với constraint database; Isolation được hỗ trợ bằng row lock và kiểm tra lại dữ liệu; Durability dựa vào cơ chế lưu trữ/commit của PostgreSQL. Backup và phục hồi vẫn cần thiết khi vận hành.

**6. Tạo transfer có trừ hoặc giữ tiền chưa?** Chưa. Nó lưu PENDING và OTP. Số dư có thể đổi trong thời gian chờ OTP nên bước xác nhận phải kiểm tra lại sau khi khóa.

**7. Hai chuyển khoản cùng thấy đủ tiền thì sao?** Chúng tranh khóa account. Request đến sau đọc lại số dư sau commit của request trước; nếu thiếu tiền thì trả 409. Test dùng hai yêu cầu 15 triệu với 20 triệu để chứng minh chỉ một giao dịch được thực thi.

**8. Chuyển A sang B và B sang A có thể kẹt không?** Code khóa tập account theo ID tăng dần để giảm nguy cơ deadlock do thứ tự tài khoản đối nghịch. Vận hành thực tế vẫn cần xử lý lỗi deadlock/timeout và theo dõi các kiểu khóa khác.

**9. Tại sao vừa có FOR UPDATE vừa có version?** FOR UPDATE điều phối cập nhật đồng thời trong transaction. Điều kiện version bảo vệ cập nhật sử dụng snapshot cũ. Chúng xử lý hai khía cạnh liên quan của xung đột dữ liệu.

**10. Nếu trừ source xong mà cộng destination lỗi?** Trước commit, các câu UPDATE vẫn thuộc transaction đang mở. Ngoại lệ khiến dependency rollback, bao gồm phần trừ source và các entry đã ghi trong bước xác nhận.

**11. Rollback có xóa PENDING được tạo trước đó không?** Không. PENDING được commit ở request tạo. Rollback xác nhận chỉ hủy các thay đổi chưa commit của request xác nhận.

**12. Nhập OTP sai rồi request lỗi, số lần sai có bị rollback không?** Code chủ động commit failed_attempts trước khi trả lỗi. Đây là ngoại lệ có chủ ý để giới hạn thử sai có hiệu lực.

**13. OTP đã đúng nhưng bước chuyển tiền lỗi thì có dùng lại được không?** consumed_at nằm trong transaction xác nhận. Nếu transaction này rollback do lỗi phía sau, việc consume cũng rollback. Muốn thử lại vẫn phải thỏa hạn dùng, trạng thái và điều kiện nghiệp vụ.

**14. Vì sao OTP phải gắn transaction_id hoặc payment_id?** Để mã cho một thao tác không xác nhận được thao tác khác. Truy vấn còn ràng buộc user và purpose.

**15. Tại sao OTP dùng HMAC thay vì lưu sáu số?** Database không cần giữ mã rõ. HMAC kết hợp mã với secret để kiểm tra; compare_digest hỗ trợ so sánh hash. Secret và log phải được bảo vệ, và code hiện còn cần bỏ log OTP rõ.

**16. JWT có giấu thông tin không?** Payload JWT đọc được. Chữ ký giúp kiểm tra tính toàn vẹn. Vì vậy không đưa mật khẩu hay OTP vào token.

**17. Người dùng bị khóa sau khi có JWT thì sao?** Dependency đọc lại user và kiểm tra ACTIVE ở mỗi request bảo vệ. Token còn hạn nhưng user không ACTIVE vẫn bị từ chối.

**18. Role được kiểm tra ở đâu?** get_current_user đọc user và role từ database; require_roles kiểm tra vai trò. Service kiểm tra ownership trên bản ghi. Schema chỉ giữ roles và users.role_id, đã bỏ quyền chi tiết chưa dùng.

**19. Sao không dùng float cho tiền?** Float nhị phân có thể không biểu diễn chính xác số thập phân. Repo dùng Decimal và NUMERIC để tính toán số tiền theo độ chính xác đã chọn.

**20. Vì sao lưu balance rồi vẫn cần entries?** Balance phục vụ đọc nhanh số dư hiện tại. Entries giữ dấu vết biến động và số dư trước/sau để sao kê, đối chiếu. Cả hai được ghi cùng transaction để tránh lệch do chỉ cập nhật một phía.

**21. Có đảm bảo double entry accounting đầy đủ không?** Chuyển nội bộ có DEBIT/CREDIT giữa hai tài khoản khách hàng. Liên ngân hàng và hóa đơn chưa có hệ thống tài khoản đối ứng đầy đủ; nên gọi đây là sổ phát sinh tài khoản cho phạm vi demo.

**22. Một hóa đơn có nhiều payment có sai thiết kế không?** Mỗi payment biểu diễn một lần thử. Nhiều lần PENDING hoặc thất bại là hợp lý, nhưng chỉ một SUCCESS. Row lock invoice và partial unique index hỗ trợ điều kiện này.

**23. Client sửa số tiền thanh toán hóa đơn được không?** PaymentRequest chỉ nhận invoice_id và account_id. Service lấy amount từ invoice trong database.

**24. Request bị timeout thì có được tạo lại ngay không?** Client có thể chưa biết server đã commit hay chưa, nên phải kiểm tra trạng thái/lịch sử trước. Repo chưa có idempotency cho bước tạo mới, nên tạo lại ngay có thể tạo thêm giao dịch.

**25. Ngân hàng ngoài thành công nhưng database local lỗi thì rollback giải quyết được không?** Không thể rollback xuyên hai hệ thống bằng transaction PostgreSQL. Cần trạng thái trung gian, idempotency và đối soát. Mock hiện chưa mô phỏng đầy đủ tình huống đó.

**26. Tại sao xóa mềm?** Giữ được dữ liệu và liên hệ phục vụ truy vết. Với payee, list lọc is_deleted=false. Tuy nhiên unique constraint vẫn có thể ngăn tạo lại cùng bộ khóa đã xóa mềm.

**27. Tại sao có cả kiểm tra service và constraint?** Service tạo lỗi có nghĩa cho người dùng và kiểm tra nghiệp vụ. Constraint là lớp bảo vệ cuối trước các đường ghi khác hoặc request cạnh tranh. Kiểm tra trước INSERT không tự thay thế UNIQUE.

**28. SQL có f-string thì có SQL injection không?** Phải xét dữ liệu đi vào. Giá trị người dùng được bind; tên bảng/cột ở helper bị giới hạn whitelist cố định. Không thể kết luận an toàn chỉ vì có ORM hay nguy hiểm chỉ vì có f-string.

**29. Đăng ký và duyệt KYC xong vì sao chưa chuyển được?** Chưa có API mở account. User mới có hồ sơ nhưng chưa có tài khoản ngân hàng. Demo tài chính dùng account seed đã có.

**30. Các test chứng minh gì?** Chúng kiểm tra các hành vi và kịch bản cụ thể, gồm hai loại cạnh tranh dữ liệu. Chúng chưa chứng minh hệ thống sẵn sàng xử lý giao dịch ngân hàng thực tế ở mọi quy mô và lỗi tích hợp.

## 19 Thứ tự mở code khi giảng viên yêu cầu giải thích trực tiếp

1. Mở main.py: chỉ tiền tố API, include_router và handler lỗi.
2. Mở application/schemas/transaction.py: giải thích Decimal, gt=0 và OTP sáu chữ số.
3. Mở api/dependencies/auth.py: session theo request, rollback, xác thực và role.
4. Mở api/routes/transfers.py: ánh xạ HTTP và gọi service.
5. Mở create_transfer.py rồi confirm_transfer.py, chỉ đúng commit ở mỗi bước.
6. Mở application/common/otp.py: expiry, max attempts, commit lần sai và consume lần đúng.
7. Mở account_repository.py: FOR UPDATE, thứ tự ID, set_balance và add_entry.
8. Mở infrastructure/persistence/sql.py: bind parameters và UPDATE theo version.
9. Mở infrastructure/persistence/models: balance CHECK và constraint của entries/payment.
10. Mở tests/integration/test_api_contract.py: giải thích input, chạy đồng thời, kết quả và số dư sau.

Khi đọc một hàm, trình bày theo năm ý: nhận gì, kiểm tra gì, đọc/ghi gì, commit ở đâu, lỗi nào có thể trả về. Cách này áp dụng được cho mọi service mà không cần học thuộc từng dòng.

## 20 Lịch ôn trong tối nay và bài tự kiểm tra

Nếu có khoảng ba giờ, chia thời gian như sau:

| Thời lượng | Việc cần làm | Kết quả tự kiểm |
|---|---|---|
| 15 phút | Tập bài giới thiệu và vẽ luồng các lớp | Nói liền hai phút mà không đọc |
| 25 phút | Đọc main, dependency, schema, auth | Phân biệt xác thực, role và ownership |
| 50 phút | Theo toàn bộ luồng chuyển tiền | Chỉ đúng create, verify, lock, entry và commit |
| 25 phút | Đọc payment và constraint database | Giải thích hai payment cùng invoice |
| 25 phút | Tập demo và xem test cạnh tranh | Chứng minh PENDING chưa trừ tiền, SUCCESS chỉ trừ một lần |
| 20 phút | Ôn 30 câu phản biện | Trả lời bằng code thực tế |
| 20 phút | Tự nói lại và sửa chỗ vấp | Không nhầm tính năng thiết kế với triển khai |

Nếu chỉ còn một giờ: dành 10 phút giới thiệu/kiến trúc, 25 phút chuyển tiền, 10 phút OTP và bảo mật, 10 phút demo và 5 phút giới hạn. Có thể tra bảng module khi được hỏi phần phụ.

Trước khi nghỉ, tự trả lời không nhìn tài liệu:

- Request vào đâu, dependency chạy để làm gì, ai quyết định commit?
- Tiền có bị trừ khi mới tạo yêu cầu không?
- Hai giao dịch khác ID cùng trừ một số dư được bảo vệ ở đâu?
- Hai lần verify cùng ID được bảo vệ ở đâu?
- Lỗi sau khi trừ source thì rollback những gì?
- OTP sai có commit gì không?
- Một payment thành công liên quan những bảng nào?
- Chức năng nào mới có bảng hoặc mock?

Mẫu trả lời khi gặp phần chưa nhớ: “Em sẽ lần theo router gọi service nào, rồi chỉ truy vấn và transaction liên quan.” Mở code theo mục 19, giải thích luồng và điều kiện thay vì đoán tên công nghệ hoặc khẳng định tính năng chưa có.

## 22 Dashboard và mã hóa

Mở `/dashboard`, dùng kh0001 để thấy lịch sử seed lớn và tải sao kê. ADMIN/EMPLOYEE xem biểu đồ và KYC chờ qua `/api/v1/reports/staff/dashboard`; EMPLOYEE vẫn không gọi được báo cáo admin cũ. Token trong bộ nhớ, textContent, CSP và Chart.js CDN có SRI; reload cần đăng nhập lại. Logout trên trang không thu hồi JWT server.

Fernet giải mã bằng DATA_ENCRYPTION_KEY; HMAC blind index chỉ so sánh, không giải mã. identity_number_hash/phone_hash giữ UNIQUE vì ciphertext Fernet ngẫu nhiên. OTP_HASH_KEY tách JWT_SECRET_KEY, legacy còn hạn vẫn dùng được. Không mở .env khi quay. Xem [quản lý khóa/migration](../deployment/DEPLOYMENT.md), [kịch bản 5–10 phút](../flows/DEMO_SCRIPT.md).
