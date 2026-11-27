# Data Access Layer kiểu micro-ORM

Ứng dụng vẫn dùng SQLAlchemy để tạo `AsyncEngine`/`AsyncSession` và gọi routine trong PostgreSQL, nhưng **không dùng ORM model để CRUD**. Alembic và các SQLAlchemy Declarative model trong `app/models/` được giữ để mô tả/kiểm tra schema hiện hữu; runtime API không trả ORM object từ repository.

## Luồng phụ thuộc

`Router → Service → Repository → app/common/db.py → function/procedure trong PostgreSQL`

- `app/api/dependencies.py` cấp một `AsyncSession` cho request và rollback khi có lỗi.
- `app/services/` kiểm tra nghiệp vụ, phối hợp nhiều repository và quyết định thời điểm `commit`.
- `app/repositories/` chỉ gọi routine (`SELECT ... fn_*(...)` hoặc `CALL sp_*(...)`) với tham số bind `:name`; kết quả được ánh xạ sang các `@dataclass(frozen=True)` trong `app/repositories/rows.py`. Repository không commit.
- `app/common/db.py` tập trung `query`, `query_one`, `scalar` và `execute`.

Ví dụ trong `AccountRepository`, `SELECT * FROM fn_account_get(:id)` nhận `id` qua mapping tham số; không ghép giá trị do người dùng nhập vào chuỗi SQL.

## Function và procedure

Mã SQL nằm trong `alembic/sql/20261128_0003_routines.sql`, được migration `20261128_0003` tạo trong database.

- `FUNCTION` (`fn_*`) dùng khi cần trả dòng hoặc giá trị. `PROCEDURE` của PostgreSQL không trả được tập kết quả.
- `PROCEDURE` (`sp_*`) dùng cho lệnh chỉ ghi, gọi bằng `CALL`.
- Routine không `commit`; service vẫn quyết định transaction.
- Filter tùy chọn được viết là `(p_x IS NULL OR cột = p_x)`, không còn ghép SQL động.
- Muốn đổi routine, tạo migration mới (`CREATE OR REPLACE`, hoặc `DROP` rồi `CREATE` nếu đổi tham số/kiểu trả về). Không sửa file SQL của migration đã chạy, vì database đã nâng cấp sẽ không chạy lại.

## Transaction và khóa

Chuyển khoản và thanh toán tạo đối tượng `PENDING`, sau đó OTP được xác thực trong request riêng. Khi thực thi, service khóa các dòng liên quan bằng `FOR UPDATE`, kiểm tra lại số dư/trạng thái, cập nhật `accounts.balance` và `version` bằng `fn_account_set_balance` (chỉ cập nhật khi `version` còn khớp), ghi ledger, cập nhật giao dịch/hóa đơn rồi mới `commit`. Nếu một bước lỗi, dependency rollback toàn bộ transaction đang mở. Hai request cạnh tranh không được trừ tiền hai lần.

Schema gọn sau migration `20261126_0002` có **13 bảng, 124 cột và 21 khóa ngoại**. Optimistic locking dùng `version`; function cập nhật tự tăng version. Soft delete chỉ đổi `is_deleted`; actor và thời gian được lưu trong `audit_logs`, tránh lặp `deleted_at`/`deleted_by` trên nhiều bảng. Các cột `updated_at` đã được bỏ; thời điểm nghiệp vụ dùng `created_at`, `completed_at`, `paid_at`, `reviewed_at` hoặc audit tương ứng.

## Kiểm thử

Test chạy trên một database test tách biệt và seed lại trước từng case. Có thể chọn tên database test mới để không chạm database test đang có:

```powershell
$env:TEST_POSTGRES_DB='online_banking_test_micro_local'
python -m pytest -q
```

`tests/test_api_contract.py` đi qua tất cả endpoint nghiệp vụ, kiểm tra hai chuyển khoản cạnh tranh cùng số dư, hai payment cạnh tranh cùng hóa đơn, và version conflict. `alembic check` xác nhận không có thay đổi schema.

`tests/test_schema_migration.py` kiểm tra chuyển đổi từ schema cũ vẫn giữ nguyên account, transaction, entry, invoice và payment; đồng thời kiểm tra audit giữ actor/thời gian khi xóa mềm payee. Tổng bộ test hiện có 18 case.
