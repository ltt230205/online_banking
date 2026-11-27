# Tiến độ bổ sung yêu cầu còn thiếu

Nhánh: `feature/missing-requirements`, tách từ `dev` tại `42fdd8a`. Chưa push.

Trạng thái: Chưa làm / Đang làm / Xong / Xong có hạn chế / Bị chặn.

| Đợt | Phần | Nội dung | Trạng thái | Commit | Ghi chú |
|---|---|---|---|---|---|
| 1 | 0 | Dọn tài liệu và file thừa | Chưa làm | | Đã lập bảng rà soát, chờ duyệt trước khi xóa |
| 1 | 1 | Gửi OTP/thông báo qua email/SMS (adapter) | Chưa làm | | `development_otp` chỉ trả khi `APP_ENV=development` đã có sẵn |
| 1 | 2 | Logging có cấu trúc | Chưa làm | | |
| 1 | 3 | Unit test, coverage, CI/CD | Chưa làm | | |
| 2 | 4 | Seed ≥ 2.000 bản ghi | Chưa làm | | |
| 2 | 5 | CORS, rate limit, cache, header bảo mật | Chưa làm | | |
| 3 | 6 | Template sao kê và PDF | Chưa làm | | |
| 3 | 7 | Nhập/xuất Excel/CSV, tìm kiếm, sắp xếp | Chưa làm | | |
| 4 | 8 | Đặt lại/đổi mật khẩu, 2FA | Chưa làm | | |
| 4 | 9 | Thông báo in-app và hàng đợi | Chưa làm | | |
| 5 | 10 | Mã hóa dữ liệu khi lưu | Chưa làm | | |
| 5 | 11 | Dashboard tài chính | Chưa làm | | |
| 5 | 12 | Tài liệu, Postman, kịch bản demo | Chưa làm | | |

## Số liệu mới nhất

Đo ngày 27/11/2026 trên nhánh mới, trước khi sửa code.

| Chỉ số | Giá trị | Cách đo |
|---|---|---|
| pytest | 18/18 đạt | `TEST_POSTGRES_DB=online_banking_test_claude` |
| Coverage | Chưa đo | Chưa có `pytest-cov` |
| Postman/Newman | 69 request, 138/138 assertion đạt | Lượt Newman 26/11/2026 21:58 (`postman/results/latest.md`); chưa chạy lại trong phiên này |
| Bảng | 13 (không tính `alembic_version`) | `information_schema.tables` |
| Cột | 124 | `information_schema.columns` |
| Khóa ngoại | 21 | `information_schema.table_constraints` |
| Endpoint | 31 | 30 trong OpenAPI + `POST /api/v1/auth/token` ẩn |
| Migration head | `20261126_0002` | `alembic_version` |

## Bảng, cột, endpoint mới và lý do

Chưa có.

## Nhật ký

### 27/11/2026, phiên 1

- Xác minh baseline: nhánh `dev` tại `42fdd8a`, working tree sạch trừ file chưa track `docs/SESSION_HANDOFF_CLAUDE_2026-11-27.md` (không commit).
- Schema thực tế khớp 13 bảng / 124 cột / 21 FK, head `20261126_0002`. Endpoint khớp 31. pytest 18/18 đạt.
- Tạo nhánh `feature/missing-requirements` và file này.
- Mục đã có sẵn trong code: `development_otp` chỉ trả khi `APP_ENV=development` (`TransferService.expose_otp`, `PaymentService.expose_otp`). `NotificationService.send_sms/send_email` có bản mock chỉ ghi log nhưng chưa được gọi.
- Phát hiện cần sửa: `OtpService.create` log OTP dạng rõ (`app/services/otp_service.py:26`).
- Đã rà toàn bộ tài liệu cho Phần 0, đang chờ duyệt.
