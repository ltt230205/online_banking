# Kịch bản video Online Banking — 8 đến 9 phút

Demo local; ngân hàng ngoài và SMS là mô phỏng. Không mở `.env`, khóa, bearer token hoặc bản rõ CCCD/SĐT khi quay. Chuyển tiền/thanh toán làm thay đổi số dư demo: ghi số dư thực tế trước/sau, không chạy seed để hoàn tác.

## Chuẩn bị trước khi quay

Các lệnh `python -m ...` bên dưới chạy trong `src/backend/`; `.env` và `.venv` nằm ở gốc repo.

1. Có Python 3.12 và `.venv` đã cài `requirements.txt`. Cài mới thì chép `.env.example` thành `.env` một lần, chạy `python -m scripts.generate_local_keys`. Không chép đè `.env` hoặc thay khóa của DB đã mã hóa.
2. `docker compose up -d db redis mailpit`; `python -m alembic upgrade head`; `docker compose up -d --build worker`. Nếu DB trống mới chạy `python -m scripts.seed_data --customers 100 --months 12`.
3. Chạy `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`; không chạy backend Docker cùng cổng. Dùng Python trong `.venv`. Kiểm `/health` báo connected.
4. Mở `http://127.0.0.1:8000/dashboard`, Swagger `/docs`, Mailpit `http://127.0.0.1:8025`, báo cáo `docs/postman/results/latest.html`, editor ở `app/application/transfers/confirm_transfer.py`.
5. Demo: `kh0001/Customer@123` có lịch sử 12 tháng; `customer1/Customer@123`, `admin/Admin@123`, `employee/Employee@123`. Nếu đã đổi credential seed, dùng cấu hình local. Khách mới đăng ký/KYC không tự có account.

## Các cảnh quay

| Thời gian | Thao tác và URL | Lời thoại gợi ý |
|---|---|---|
| 00:00–00:40 | Mở `/health` và `/docs`, giới thiệu vai trò | “Đây là backend theo Route → Use case → Repository → PostgreSQL, có 48 endpoint, 13 bảng, 129 cột và 21 khóa ngoại. Redis/RQ và Mailpit chạy local.” |
| 00:40–01:50 | Đăng nhập `kh0001` tại `/dashboard`, chỉ các chỉ số, biểu đồ loại/tháng, account, giao dịch | “Dashboard HTML tĩnh dùng lại báo cáo backend. Tổng do SQL tính, JavaScript chỉ hiển thị. Token chỉ trong bộ nhớ trang. Seed có nhiều loại giao dịch trải qua 12 tháng.” |
| 01:50–02:20 | Chọn kỳ sao kê có dữ liệu, tải PDF, chỉ số dư đầu/cuối và ghi nợ/có | “Sao kê kiểm tra chủ tài khoản và dùng cùng logic số dư. PDF có font Unicode DejaVu và giấy phép trong repo; hỗ trợ cả HTML, CSV BOM và Excel.” |
| 02:20–03:40 | Swagger Authorize `customer1`. `GET /api/v1/accounts`, ghi số dư. `POST /api/v1/transfers`: source ID vừa lấy, destination `1000000002`, bank `OUR_BANK`, amount `10000`, description `Demo video`. Lưu ID, xem balance chưa đổi. Lấy OTP đúng user trong Mailpit, `POST /api/v1/transfers/{id}/verify-otp`. | “Tạo yêu cầu chỉ ghi PENDING và OTP, chưa trừ tiền. Gửi OTP sau commit. Xác nhận khóa giao dịch, OTP và account theo ID tăng dần, kiểm tra lại rồi commit số dư, ledger và audit cùng nhau.” |
| 03:40–04:15 | Gọi balance/transactions, verify lại cùng ID | “Nguồn giảm đúng 10.000 VND, đích tăng tương ứng. Xác nhận lại bị từ chối, không trừ lần hai. Test cạnh tranh nằm trong pytest, không suy ra từ demo tuần tự.” |
| 04:15–05:05 | EMPLOYEE tạo hóa đơn qua `POST /api/v1/admin/invoices`: customer_code `CUS000001`, provider `EVN`, service `ELECTRICITY`, reference `VIDEO`, amount `5000`, due_date sau hôm quay, bỏ invoice_code. CUSTOMER lấy invoice ID, tạo `/payments` và verify bằng OTP mới. | “Amount lấy từ hóa đơn trong DB. Khóa invoice và partial unique index chỉ cho một payment SUCCESS. Thành công có biên lai PDF và thông báo.” |
| 05:05–05:50 | Dashboard EMPLOYEE xem KYC chờ và biểu đồ; Swagger gọi `/api/v1/admin/users` bị 403. ADMIN xem thống kê và audit | “Nhân viên được xem dashboard tổng hợp và duyệt KYC; báo cáo admin cũ, user và audit vẫn có quyền riêng. Backend kiểm tra quyền.” |
| 05:50–06:35 | CUSTOMER bật `PUT /api/v1/auth/2fa` với mật khẩu. Đăng xuất dashboard, đăng nhập, nhập OTP từ Mailpit. Tắt lại sau demo qua Swagger | “Khi bật 2FA, mật khẩu đúng chỉ nhận challenge, chưa có JWT. OTP đúng, một lần và còn hạn mới cấp token. Reload dashboard phải đăng nhập lại.” |
| 06:35–07:15 | `POST /api/v1/jobs` với `{"kind":"transactions_export","format":"csv"}`; poll `GET /api/v1/jobs/{job_id}` rồi `?download=true`. Xem `/api/v1/notifications/me` và đánh dấu đã đọc | “File và trạng thái trong Redis có TTL một giờ, chỉ chủ job hoặc ADMIN đọc. Không tạo bảng jobs. Thiếu worker trả 503; có thể xuất đồng bộ bằng format=.” |
| 07:15–08:00 | Mở `app/infrastructure/security/encryption.py`, migration 0005, `DEPLOYMENT.md`; không hiển thị bản rõ/khóa | “CCCD và điện thoại mã hóa Fernet. Blind index HMAC có khóa riêng giữ UNIQUE và tra cứu. Mật khẩu băm Argon2. OTP mới có khóa riêng, không dùng JWT secret.” |
| 08:00–08:40 | Mở báo cáo Newman và `docs/verification/PROGRESS.md`, chỉ kết quả; nêu giới hạn | “138 pytest đạt: 52 unit và 86 integration, coverage 88,37%. Newman 109 request, 48 endpoint, 229 assertion đạt. GitHub Actions chưa chạy vì chưa push. Liên ngân hàng/SMS là mock, chưa refresh token, idempotency hay tự xoay khóa.” |

API nghiệp vụ luôn có tiền tố `/api/v1`. Chọn OTP đúng user/purpose/ID; mã giao dịch chỉ hạn 5 phút. Nếu bật 2FA, Swagger OAuth2 Authorize trả `TWO_FACTOR_REQUIRED`: dùng login JSON rồi login/2fa, hoặc tắt 2FA trước phần Swagger. Không lưu mã/token vào video bàn giao.

## Kết thúc

Tắt 2FA nếu vừa bật chỉ để demo, đăng xuất dashboard, giữ dữ liệu lịch sử để đối chiếu. Logout dashboard xóa token trong bộ nhớ trang, không thu hồi JWT ở server. Nếu đã chuyển tiền/thanh toán theo kịch bản trên thì nguồn giảm 15.000 VND (phí hiện bằng 0); xác nhận theo response và số dư thực tế. Khôi phục backup là thao tác riêng. Kết quả và hạn chế ở [PROGRESS.md](../verification/PROGRESS.md).
