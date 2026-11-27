# Kiểm thử Online Banking bằng Postman

Collection gồm **109 request**, bao phủ **48 cặp method/path** của backend hiện tại và **229 assertion**. Có ca thành công, validation, đăng nhập sai, role/ownership, KYC, OTP sai, xác nhận lặp, số dư, sao kê, audit, danh mục, header bảo mật, file PDF/XLSX/CSV tải về, tìm kiếm/sắp xếp, tạo hóa đơn và nhập file mẫu ở chế độ `dry_run`. Request 81 tạo một hóa đơn thật cho `CUS000020` mỗi lượt chạy. Folder 11 cần Mailpit chạy ở `mailpit_url` (mặc định http://127.0.0.1:8025): request 86–87 đọc email đặt lại mật khẩu thật từ API của Mailpit, rồi đặt lại/đổi mật khẩu và bật/tắt 2FA cho **customer vừa đăng ký trong lượt chạy**, không đổi mật khẩu tài khoản seed. Folder 12 cần worker RQ (`docker compose up -d worker`) để job xuất file chạy xong. Folder 13 kiểm dashboard HTML/CSP, tổng hợp ADMIN/EMPLOYEE, từ chối CUSTOMER/thiếu token. Các HTTP 400/401/403/404/409/422 trong ca âm là kết quả mong đợi.

## Chạy tự động

Giữ BE development chạy ở http://127.0.0.1:8000, database đã migrate và seed. Từ repo root:

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m scripts.run_postman_tests
```

Script tạo hóa đơn riêng 275.000 VND cho lượt chạy, đọc credential seed từ cấu hình local và chạy collection bằng Newman 6.2.3. Node.js/npm cần có nếu chạy Newman. Runner được cài trong `.venv/postman-runner`, không thêm phụ thuộc vào image Python của BE.

Các thao tác tài chính chạy trên database local đang dùng: chuyển nội bộ 100.000 VND từ customer1 sang customer2, chuyển liên ngân hàng mock 50.000 VND và thanh toán hóa đơn test 275.000 VND. Tổng giảm tài khoản nguồn **425.000 VND**; tài khoản đích nội bộ tăng **100.000 VND**. Collection còn tạo một customer, một employee và một payee; payee test được xóa mềm cuối lượt.

Không sửa lại số dư hoặc đưa hóa đơn đã thanh toán về UNPAID để chạy lại. Rate limit đăng nhập là 10 lần/phút/IP và một lượt dùng 6 lần, nên chạy lượt kế tiếp sau ít nhất 1 phút (hoặc khởi động backend với `RATE_LIMIT_ENABLED=false`). Mỗi lượt tự chuẩn bị hóa đơn mới và đọc số dư hiện tại làm baseline.

## Chạy trong ứng dụng Postman

Chuẩn bị hóa đơn và environment mới trước mỗi lần chạy:

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m scripts.run_postman_tests --prepare-only
```

Trong Postman, chọn **Import** rồi nhập hai file:

1. `.venv/postman.local.collection.json` tại repo root, là collection Desktop vừa được chuẩn bị. Bản này có cùng 109 request/assertion và nhúng CSV mẫu trong body multipart của request 83 để không phụ thuộc đường dẫn file hoặc quyền đọc file ngoài working directory của Postman.
2. `.venv/postman.local.environment.json` tại repo root, là environment vừa được script chuẩn bị.

Chọn environment **Online Banking local**, mở collection **Online Banking — API regression**, bấm **Run** và chạy toàn bộ folder theo thứ tự. Không chạy song song hoặc đảo thứ tự vì ID, token và OTP được lấy từ response trước đó. Tài khoản/OTP dùng biến cục bộ của lượt chạy, không ghi vào báo cáo.

File [environment mẫu](online_banking.local.postman_environment.json) chỉ có credential demo mặc định. Environment thực tế nằm trong `.venv` để giữ các giá trị cấu hình local ngoài Git. Muốn chạy lại sau khi đã trả hóa đơn, chạy `--prepare-only` và nhập/cập nhật environment mới.

[Collection public](online_banking.postman_collection.json) tiếp tục dùng cho Newman và làm bản nguồn; nếu import trực tiếp bản public vào Desktop, request 83 cần chọn lại file [invoice_import_sample.csv](../templates/invoice_import_sample.csv) từ máy của bạn. Dùng bản Desktop đã chuẩn bị ở trên để chạy toàn bộ collection mà không phải chọn file.

## Báo cáo

- [HTML](results/latest.html): từng request, HTTP kỳ vọng/thực tế và số dư trước/sau.
- [JSON](results/latest.json): kết quả có cấu trúc và danh sách assertion.
- [Markdown](results/latest.md): bảng kết quả để dùng khi bảo vệ.

Báo cáo được lấy từ kết quả thực thi collection qua Newman, không phải ảnh/chứng nhận thao tác trong cửa sổ Postman. Báo cáo không lưu mật khẩu, access token, OTP, header xác thực hoặc body đăng nhập.

Đối chiếu phạm vi API trong collection với OpenAPI và endpoint OAuth2 ẩn:

```powershell
cd src/backend
..\..\.venv\Scripts\python.exe -m scripts.build_postman_collection
```

Script build chỉ tạo collection và environment mẫu, không thay đổi database. Các test cạnh tranh dữ liệu nằm trong pytest; collection này kiểm thử tuần tự qua HTTP thật.

## Đợt 5 và trình duyệt

Schema 13 bảng / 129 cột / 21 FK, head 20261127_0005. Newman không thay kiểm tra JavaScript: dashboard còn được kiểm Chromium với ba vai trò, 2FA, PDF, mobile, storage trống và XSS/CDN lỗi; xem [PROGRESS.md](../verification/PROGRESS.md). Mã hóa được kiểm bằng pytest và migration round-trip, không xuất bản rõ/khóa trong báo cáo HTTP.
