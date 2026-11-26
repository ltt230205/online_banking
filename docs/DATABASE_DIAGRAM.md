# Sơ đồ database gọn trên ChartDB

Schema hiện tại có **13 bảng, 124 cột và 21 khóa ngoại**, không tính alembic_version. Bản DBML/JSON được xuất từ PostgreSQL sau migration 20261126_0002 và khớp BE đang chạy.

## Mở sơ đồ

Mở http://127.0.0.1:8080/diagrams/k98w5ebksbms rồi tải lại trang. Script đồng bộ áp dụng một lần cho đúng sơ đồ này trên origin hiện tại, giữ ID bảng/cột còn dùng, thay schema/bố cục và lưu bản sơ đồ cũ trong localStorage trước khi cập nhật. Các sơ đồ khác không bị thay đổi.

ChartDB lưu sơ đồ trong IndexedDB của trình duyệt, không nằm ở PostgreSQL hoặc volume Docker. Tab đã mở cần F5 để chạy đồng bộ. Nếu dùng localhost thay vì 127.0.0.1 hoặc trình duyệt mới, nhập JSON thủ công.

## Bố cục

Sáu nhóm màu: đăng nhập/role; khách hàng/KYC; tài khoản/người nhận; chuyển tiền/sổ phát sinh; thông báo/audit; hóa đơn/OTP. Bảng mặc định hiển thị tối đa 10 cột để giảm chiều cao, có thể mở rộng từng bảng. Các khóa ngoại được giữ đầy đủ.

![Bản xem trước bố cục](diagrams/online_banking_compact_layout.png)

Ảnh được dựng từ JSON để xem trước cách bố trí; ChartDB có thể zoom, kéo và mở rộng bảng. Dùng Hiển thị tất cả để đưa sơ đồ vào khung, rồi zoom nhóm cần trình bày.

## File nguồn và nhập thủ công

- [DBML](diagrams/online_banking.dbml)
- [JSON ChartDB](diagrams/online_banking.chartdb.json)
- [ERD Mermaid](diagrams/erd.mmd)
- [draw.io](diagrams/online_banking_erd.drawio)

Tải JSON tại http://127.0.0.1:8080/schema/online_banking.chartdb.json. Trong ChartDB chọn Hành động → Nhập cơ sở dữ liệu → .json. Có thể nhập vào sơ đồ mới để giữ bản cũ riêng. Xuất bố cục qua Hành động → Xuất thành → JSON.

## Cập nhật

```powershell
.\.venv\Scripts\python.exe -m scripts.export_database_diagram
docker compose up -d chartdb
```

Exporter chỉ đọc metadata, không xuất dữ liệu khách hàng, password hay chuỗi kết nối. Thư mục diagrams mount read-only vào ChartDB. Startup script bổ sung cơ chế đồng bộ một lần vào ứng dụng gốc; không sửa database ngân hàng từ trình duyệt.

CHECK/partial index được giữ trong notes. Invoice có nhiều payment attempt nhưng chỉ một SUCCESS. DBML/ChartDB phục vụ trình bày; thay đổi database phải qua Alembic.
