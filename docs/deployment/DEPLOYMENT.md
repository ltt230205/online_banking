# Triển khai và CI/CD

Tài liệu mô tả cách chạy backend ở máy local, trên một server bằng Docker Compose, và pipeline GitHub Actions. Mọi thành phần đều là mã nguồn mở, chạy local hoặc trên server riêng. Không cần dịch vụ trả phí.

## 1 Thành phần

| Service | Image | Cổng (chỉ bind 127.0.0.1) | Vai trò |
|---|---|---|---|
| `db` | `postgres:17-alpine` | `5433` → 5432 | Dữ liệu nghiệp vụ, volume `postgres_data` |
| `backend` | build từ `Dockerfile` hoặc `ghcr.io/<owner>/online_banking` | `8000` | FastAPI; container chạy `alembic upgrade head` rồi Uvicorn |
| `redis` | `redis:8.12-alpine` | `6379` | Cache báo cáo/danh mục, bộ đếm rate limit; volume `redis_data`. API vẫn chạy nếu Redis dừng |
| `mailpit` | `axllent/mailpit:v1.34.0` | `1025` SMTP, `8025` web | Hộp thư nhận OTP và thông báo khi dev/demo |
| `worker` | build từ `Dockerfile` | — | `rq worker --with-scheduler --worker-ttl 60 default`: email qua hàng đợi (retry 3 lần) và job xuất file; cùng biến môi trường với backend |
| `chartdb` | `ghcr.io/chartdb/chartdb:1.20.1` | `8080` | Xem sơ đồ database, không xử lý tiền |

## 2 Biến môi trường

Sao chép `.env.example` thành `.env` rồi sửa. **Không commit `.env`.** Docker Compose đọc `.env` cho cả biến thay thế (`${...}`) lẫn môi trường container backend.

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `APP_ENV` | `development` | Khác `development` thì response không trả `development_otp` |
| `JWT_SECRET_KEY` | giá trị mẫu | **Bắt buộc đổi** khi deploy; chỉ ký JWT mới. Giữ khóa cũ trong thời gian chuyển tiếp OTP legacy còn hạn |
| `DATA_ENCRYPTION_KEY` | không có | Bắt buộc: khóa Fernet cho CCCD/SĐT, giữ nguyên qua upgrade/downgrade |
| `DATA_HASH_KEY` | không có | Bắt buộc, ít nhất 32 ký tự: HMAC cho blind index tra cứu/UNIQUE |
| `OTP_HASH_KEY` | không có | Bắt buộc, ít nhất 32 ký tự và khác các khóa khác: HMAC OTP/token reset mới |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | mẫu local | Bắt buộc. Đổi mật khẩu khi deploy |
| `POSTGRES_HOST`, `POSTGRES_PORT` | `127.0.0.1`, `5433` | Dùng khi chạy Python trên host; Compose tự đặt `db:5432` cho container |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Mailpit `127.0.0.1:1025` | Dùng khi chạy Python trên host. Dùng `127.0.0.1` thay `localhost`: trên Windows `localhost` thử IPv6 trước và chậm vài giây |
| `SMTP_HOST_DOCKER`, `SMTP_PORT_DOCKER` | `mailpit`, `1025` | SMTP mà container backend dùng |
| `OTP_CHANNEL` | `email` | `email`, `sms` (mô phỏng) hoặc `both` |
| `LOG_LEVEL` | `INFO` | Log JSON ra stdout |
| `REDIS_URL` / `REDIS_URL_DOCKER` | `redis://127.0.0.1:6379/0` / `redis://redis:6379/0` | Host / container |
| `CORS_ORIGINS` | `http://127.0.0.1:8000,http://localhost:8000` | Danh sách origin, phân tách dấu phẩy; production không chấp nhận `*` |
| `RATE_LIMIT_ENABLED`, `CACHE_ENABLED` | `true` | Tắt khi cần debug; pytest tắt mặc định |
| `PASSWORD_RESET_TTL_MINUTES` | `15` | Hạn token đặt lại mật khẩu (5–60) |
| `QUEUE_ENABLED` | `true` | `false`: luôn gửi email trực tiếp, `POST /jobs` trả 503 |
| `JOB_RESULT_TTL_SECONDS` | `3600` | Thời gian giữ trạng thái và file kết quả job trong Redis |
| `SEED_*_PASSWORD` | mật khẩu demo | Chỉ cho database demo |

Tạo secret ngẫu nhiên:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Gửi email thật qua Gmail miễn phí: bật xác minh 2 bước, tạo **App Password**, rồi đặt `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USERNAME=<địa chỉ Gmail>`, `SMTP_PASSWORD=<App Password>`. Với Docker, đặt thêm `SMTP_HOST_DOCKER=smtp.gmail.com`, `SMTP_PORT_DOCKER=587`.

## 3 Chạy local

```powershell
Copy-Item .env.example .env
cd src/backend
..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\..\.venv\Scripts\python.exe -m scripts.generate_local_keys
docker compose up -d db redis mailpit
..\..\.venv\Scripts\python.exe -m alembic upgrade head
docker compose up -d --build worker
..\..\.venv\Scripts\python.exe -m app.seed
..\..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Trên Windows nên giữ `--reload`. Đã kiểm chứng trên cả code gốc `dev`: thiếu cờ này thì Uvicorn dùng Proactor event loop, psycopg async không kết nối được và `/health` trả 503. Container Linux không gặp lỗi này.

Toàn bộ bằng Docker: `docker compose up --build -d`, rồi `docker compose exec backend python -m app.seed` nếu database còn trống.

## 4 Triển khai lên server bằng image GHCR

1. Cài Docker Engine và Docker Compose plugin trên server.
2. Sao chép `docker-compose.yml` và tạo `.env` trên server với secret mới, `APP_ENV=production`.
3. Thay `build: .` của service `backend` bằng `image: ghcr.io/<owner>/online_banking:latest`, hoặc một tag `sha-<commit>` để cố định phiên bản.
4. `docker compose pull backend && docker compose up -d`. Container tự chạy migration trước khi nhận request.
5. Kiểm tra `curl http://127.0.0.1:8000/health` và `docker compose logs backend` (log JSON, mỗi request có `request_id`).

Rollback: đổi tag image về bản trước rồi chạy `up -d`. Nếu bản mới có migration, chạy `docker compose exec backend alembic downgrade <revision>` **trước khi** đổi image, sau khi đã sao lưu.

Sao lưu PostgreSQL (file dump không được commit):

```bash
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > backup_$(date +%F).dump
```

## 5 HTTPS qua reverse proxy

### Mã hóa khi lưu và quản lý khóa

`python -m scripts.generate_local_keys` chỉ bổ sung khóa còn thiếu vào `.env` bị Git bỏ qua, không in giá trị và không thay khóa đã có. Sao lưu khóa ở nơi an toàn cùng kế hoạch khôi phục DB. Không ghi khóa thật vào `.env.example`, ảnh demo hoặc Git. CI tự sinh khóa tạm riêng.

Fernet là **mã hóa có xác thực**, có thể giải mã bằng `DATA_ENCRYPTION_KEY`; PostgreSQL chỉ lưu ciphertext của `customers.identity_number` và `customers.phone`. HMAC-SHA256 là **hash có khóa**, không giải mã được; `DATA_HASH_KEY` và tên trường tạo blind index ổn định cho UNIQUE/tra cứu. Argon2 dùng riêng cho mật khẩu. Không dùng ciphertext Fernet ngẫu nhiên làm điều kiện tìm kiếm hoặc UNIQUE.

Migration `20261127_0005` chuyển dữ liệu cũ theo lô 500 hồ sơ trong transaction. Dừng backend/worker khi nâng/hạ trên DB có dữ liệu, sao lưu DB và khóa trước đó. Chạy `alembic upgrade head`; kiểm tra `alembic check` và đối soát. Hạ bằng `alembic downgrade 20261127_0004` với **đúng khóa mã hóa** rồi chạy image cũ. Downgrade giải mã CCCD/SĐT về bản rõ và làm mất hai blind index; OTP/token reset v2 chưa dùng bị thu hồi vì code cũ không xác minh được, cần tạo yêu cầu mới. Các giao dịch/số dư không bị thay đổi. Sai khóa/tampering làm migration thất bại và rollback, không thay bằng dữ liệu rỗng.

Mã OTP/token reset mới có prefix `v2$`, dùng `OTP_HASH_KEY`. Hash legacy không prefix vẫn được xác minh bằng khóa JWT cũ, nhưng chỉ sau kiểm tra hạn dùng, số lần sai và consumed trong service; không gia hạn. Giữ JWT secret cũ đến khi các challenge legacy hết hạn (OTP 5 phút, reset theo TTL đang cấu hình, tối đa 60 phút). Chưa có công cụ xoay khóa tự động: không sửa khóa Fernet/blind index trực tiếp sau khi có dữ liệu; phải có migration giải mã/mã hóa lại và tính lại index.

### Reverse proxy

Backend chỉ nói HTTP và bind `127.0.0.1`. Khi đưa ra Internet, đặt một reverse proxy mã nguồn mở phía trước để kết thúc TLS. Ví dụ Caddy tự xin chứng chỉ Let's Encrypt miễn phí:

```caddyfile
bank.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Nginx với Certbot cũng tương tự. Proxy nên chuyển tiếp `X-Request-ID` nếu có; backend chấp nhận ID gồm chữ, số, `.`, `_`, `-`, tối đa 64 ký tự, ngoài ra sẽ sinh ID mới. Không mở cổng PostgreSQL, Redis, Mailpit hay ChartDB ra ngoài. Rate limit tính theo IP client: cấu hình proxy gửi IP thật và chạy Uvicorn với `--proxy-headers --forwarded-allow-ips=<IP proxy>`, nếu không mọi request trông như đến từ proxy.

## 6 CI/CD với GitHub Actions

File `.github/workflows/ci.yml` chạy khi push vào `main`, `dev`, `feature/**` và khi có pull request:

1. **test**: service PostgreSQL 17, `pip install -r requirements.txt`, tạo `.env` từ `.env.example`, `alembic upgrade head` và `alembic check`, chạy unit test (không cần DB), rồi chạy toàn bộ pytest với coverage. Job fail nếu coverage dưới 40% (`--cov-fail-under=40`). Báo cáo `coverage.xml` được tải lên làm artifact.
2. **docker**: build image bằng Buildx. Chỉ khi **push vào `main`** mới đăng nhập `ghcr.io` bằng `GITHUB_TOKEN` có sẵn và push tag `latest` cùng `sha-<commit>`. Pull request và nhánh khác chỉ build để kiểm tra.

GitHub Actions và GHCR miễn phí cho repo public. Repo private có hạn mức phút miễn phí. Không cần secret nào ngoài `GITHUB_TOKEN`. Job test có thêm service Redis 8 để chạy test cache với Redis thật.

Chạy giống CI ở máy local:

```powershell
$env:TEST_POSTGRES_DB='online_banking_test_claude'
cd src/backend
..\..\.venv\Scripts\python.exe -m pytest tests/unit
..\..\.venv\Scripts\python.exe -m pytest --cov --cov-report=term --cov-fail-under=40
Remove-Item Env:TEST_POSTGRES_DB
```
