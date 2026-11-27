"""Ghép use case với các triển khai cụ thể cho một AsyncSession (một request hoặc một job)."""

from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.current_customer import HoSoKhachHang
from app.application.services.password_storage import LuuMatKhauMoi
from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.account_access import QuyenTaiKhoan
from app.application.services.statement import LapSaoKe
from app.application.services.notification import GuiThongBao
from app.application.services.transaction_statistics import ThongKeGiaoDich
from app.application.use_cases.accounts.list_accounts import LietKeTaiKhoan
from app.application.use_cases.accounts.list_all_accounts import LietKeTatCaTaiKhoan
from app.application.use_cases.accounts.view_statement import XemSaoKe
from app.application.use_cases.accounts.view_account import XemTaiKhoan
from app.application.use_cases.accounts.export_statement import XuatSaoKe
from app.application.use_cases.auth.setup_two_factor import CaiDatHaiLop
from app.application.use_cases.auth.register import DangKy
from app.application.use_cases.auth.login import DangNhap
from app.application.use_cases.auth.two_factor_login import DangNhapHaiLop
from app.application.use_cases.auth.reset_password import DatLaiMatKhau
from app.application.use_cases.auth.change_password import DoiMatKhau
from app.application.use_cases.auth.forgot_password import QuenMatKhau
from app.application.use_cases.auth.verify_token import XacThucToken
from app.application.use_cases.customers.review_kyc import DuyetKyc
from app.application.use_cases.customers.list_customers import LietKeKhachHang
from app.application.use_cases.customers.view_profile import XemHoSo
from app.application.use_cases.customers.export_customers import XuatKhachHang
from app.application.use_cases.invoices.list_invoices import LietKeHoaDon
from app.application.use_cases.invoices.import_invoices import NhapHoaDon
from app.application.use_cases.invoices.create_invoice import TaoHoaDon
from app.application.use_cases.invoices.view_invoice import XemHoaDon
from app.application.use_cases.jobs.run_export import ChayXuatFile
from app.application.use_cases.jobs.create_job import TaoCongViec
from app.application.use_cases.jobs.view_job import XemCongViec
from app.application.use_cases.notifications.mark_as_read import DanhDauDaDoc
from app.application.use_cases.notifications.mark_all_as_read import DanhDauTatCaDaDoc
from app.application.use_cases.notifications.view_notifications import XemThongBao
from app.application.use_cases.payees.list_payees import LietKeNguoiThuHuong
from app.application.use_cases.payees.add_payee import ThemNguoiThuHuong
from app.application.use_cases.payees.delete_payee import XoaNguoiThuHuong
from app.application.use_cases.payments.create_payment import TaoThanhToan
from app.application.use_cases.payments.confirm_payment import XacNhanThanhToan
from app.application.use_cases.payments.export_receipt import XuatBienLai
from app.application.use_cases.reports.staff_dashboard import BangDieuKhienNhanVien
from app.application.use_cases.reports.transaction_report import BaoCaoGiaoDich
from app.application.use_cases.reports.spending_by_category import ChiTieuTheoLoai
from app.application.use_cases.reports.spending_by_month import ChiTieuTheoThang
from app.application.use_cases.reports.financial_overview import TongQuanTaiChinh
from app.application.use_cases.reports.export_transaction_report import XuatBaoCaoGiaoDich
from app.application.use_cases.system.health_check import KiemTraSucKhoe
from app.application.use_cases.system.view_catalogs import XemDanhMuc
from app.application.use_cases.system.view_audit_logs import XemNhatKy
from app.application.use_cases.transactions.list_transactions import LietKeGiaoDich
from app.application.use_cases.transactions.export_transactions import XuatGiaoDich
from app.application.use_cases.transfers.create_transfer import TaoChuyenTien
from app.application.use_cases.transfers.confirm_transfer import XacNhanChuyenTien
from app.application.use_cases.users.list_users import LietKeNguoiDung
from app.application.use_cases.users.create_staff import TaoNhanVien
from app.config import settings
from app.infrastructure import exporters
from app.infrastructure.cache import cache
from app.infrastructure.db.repositories.report_repository import ReportRepository
from app.infrastructure.db.repositories.catalog_repository import CatalogRepository
from app.infrastructure.db.repositories.transaction_repository import TransactionRepository
from app.infrastructure.db.repositories.system_repository import SystemRepository
from app.infrastructure.db.repositories.invoice_repository import BillingRepository
from app.infrastructure.db.repositories.customer_repository import CustomerRepository
from app.infrastructure.db.repositories.user_repository import UserRepository
from app.infrastructure.db.repositories.payee_repository import PayeeRepository
from app.infrastructure.db.repositories.audit_log_repository import AuditRepository
from app.infrastructure.db.repositories.otp_repository import OtpRepository
from app.infrastructure.db.repositories.account_repository import AccountRepository
from app.infrastructure.db.repositories.notification_repository import NotificationRepository
from app.infrastructure.import_reader import read_import_rows
from app.infrastructure.gateway.interbank import InterbankGateway
from app.infrastructure.rq_adapters import HangDoiEmailRq, HangDoiXuatFileRq
from app.infrastructure.messaging import senders
from app.infrastructure.security import credentials


class KetNoi:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- kho dữ liệu ------------------------------------------------------------

    @cached_property
    def users(self) -> UserRepository:
        return UserRepository(self.session)

    @cached_property
    def customers(self) -> CustomerRepository:
        return CustomerRepository(self.session)

    @cached_property
    def accounts(self) -> AccountRepository:
        return AccountRepository(self.session)

    @cached_property
    def transactions(self) -> TransactionRepository:
        return TransactionRepository(self.session)

    @cached_property
    def billing(self) -> BillingRepository:
        return BillingRepository(self.session)

    @cached_property
    def payees(self) -> PayeeRepository:
        return PayeeRepository(self.session)

    @cached_property
    def notifications(self) -> NotificationRepository:
        return NotificationRepository(self.session)

    @cached_property
    def audits(self) -> AuditRepository:
        return AuditRepository(self.session)

    @cached_property
    def reports(self) -> ReportRepository:
        return ReportRepository(self.session)

    # ---- dịch vụ dùng chung -----------------------------------------------------

    def nhat_ky(self) -> GhiNhatKy:
        return GhiNhatKy(self.audits)

    def ho_so(self) -> HoSoKhachHang:
        return HoSoKhachHang(self.customers)

    def otp(self) -> DichVuOtp:
        return DichVuOtp(self.session, OtpRepository(self.session), credentials)

    def thong_bao(self) -> GuiThongBao:
        # Gọi qua module tin_nhan tại thời điểm gửi để thay được sender (test dùng sender giả).
        return GuiThongBao(
            self.session, self.notifications, self.nhat_ky(), settings,
            tao_email=lambda: senders.email_sender(), tao_sms=lambda: senders.sms_sender(self.session),
            hang_doi=HangDoiEmailRq(),
        )

    def quyen_tai_khoan(self) -> QuyenTaiKhoan:
        return QuyenTaiKhoan(self.accounts, self.ho_so())

    def sao_ke(self) -> LapSaoKe:
        return LapSaoKe(self.accounts, self.quyen_tai_khoan())

    def thong_ke(self) -> ThongKeGiaoDich:
        return ThongKeGiaoDich(self.reports, cache)

    def luu_mat_khau(self) -> LuuMatKhauMoi:
        return LuuMatKhauMoi(self.session, self.users, credentials, self.otp(), self.nhat_ky(), self.thong_bao())

    # ---- auth, người dùng, khách hàng --------------------------------------------

    def dang_ky(self) -> DangKy:
        return DangKy(self.session, self.users, self.customers, credentials, self.nhat_ky())

    def dang_nhap(self) -> DangNhap:
        return DangNhap(self.session, self.users, credentials, credentials, self.nhat_ky(), self.otp(), self.ho_so(),
                        self.thong_bao())

    def dang_nhap_hai_lop(self) -> DangNhapHaiLop:
        return DangNhapHaiLop(self.session, self.users, credentials, self.otp(), self.nhat_ky())

    def cai_dat_hai_lop(self) -> CaiDatHaiLop:
        return CaiDatHaiLop(self.session, self.users, credentials, self.nhat_ky(), self.thong_bao())

    def quen_mat_khau(self) -> QuenMatKhau:
        return QuenMatKhau(self.session, self.users, self.otp(), self.nhat_ky(), self.thong_bao(), settings)

    def dat_lai_mat_khau(self) -> DatLaiMatKhau:
        return DatLaiMatKhau(self.users, self.otp(), self.luu_mat_khau())

    def doi_mat_khau(self) -> DoiMatKhau:
        return DoiMatKhau(credentials, credentials, self.luu_mat_khau())

    def xac_thuc_token(self) -> XacThucToken:
        return XacThucToken(self.users, credentials)

    def tao_nhan_vien(self) -> TaoNhanVien:
        return TaoNhanVien(self.session, self.users, credentials, self.nhat_ky())

    def liet_ke_nguoi_dung(self) -> LietKeNguoiDung:
        return LietKeNguoiDung(self.users)

    def xem_ho_so(self) -> XemHoSo:
        return XemHoSo(self.ho_so())

    def liet_ke_khach_hang(self) -> LietKeKhachHang:
        return LietKeKhachHang(self.customers)

    def xuat_khach_hang(self) -> XuatKhachHang:
        return XuatKhachHang(self.liet_ke_khach_hang(), exporters)

    def duyet_kyc(self) -> DuyetKyc:
        return DuyetKyc(self.session, self.customers, self.users, self.nhat_ky(), self.thong_bao())

    # ---- tài khoản, giao dịch, tiền ----------------------------------------------

    def liet_ke_tai_khoan(self) -> LietKeTaiKhoan:
        return LietKeTaiKhoan(self.accounts, self.ho_so())

    def liet_ke_tat_ca_tai_khoan(self) -> LietKeTatCaTaiKhoan:
        return LietKeTatCaTaiKhoan(self.accounts)

    def xem_tai_khoan(self) -> XemTaiKhoan:
        return XemTaiKhoan(self.quyen_tai_khoan())

    def xem_sao_ke(self) -> XemSaoKe:
        return XemSaoKe(self.sao_ke())

    def xuat_sao_ke(self) -> XuatSaoKe:
        return XuatSaoKe(self.sao_ke(), self.customers, exporters)

    def tao_chuyen_tien(self) -> TaoChuyenTien:
        return TaoChuyenTien(self.session, self.ho_so(), self.accounts, self.transactions, self.otp(), self.nhat_ky(),
                             self.thong_bao())

    def xac_nhan_chuyen_tien(self) -> XacNhanChuyenTien:
        return XacNhanChuyenTien(self.session, self.ho_so(), self.accounts, self.transactions, self.otp(),
                                 self.nhat_ky(), self.thong_bao(), InterbankGateway(), cache)

    def liet_ke_giao_dich(self) -> LietKeGiaoDich:
        return LietKeGiaoDich(self.transactions, self.ho_so())

    def xuat_giao_dich(self) -> XuatGiaoDich:
        return XuatGiaoDich(self.liet_ke_giao_dich(), exporters)

    def tao_thanh_toan(self) -> TaoThanhToan:
        return TaoThanhToan(self.session, self.ho_so(), self.accounts, self.billing, self.transactions, self.otp(),
                            self.nhat_ky(), self.thong_bao())

    def xac_nhan_thanh_toan(self) -> XacNhanThanhToan:
        return XacNhanThanhToan(self.session, self.ho_so(), self.accounts, self.billing, self.transactions, self.otp(),
                                self.nhat_ky(), self.thong_bao(), cache)

    def xuat_bien_lai(self) -> XuatBienLai:
        return XuatBienLai(self.ho_so(), self.billing, self.accounts, self.transactions, exporters)

    # ---- hóa đơn, người thụ hưởng ------------------------------------------------

    def liet_ke_hoa_don(self) -> LietKeHoaDon:
        return LietKeHoaDon(self.ho_so(), self.billing)

    def xem_hoa_don(self) -> XemHoaDon:
        return XemHoaDon(self.ho_so(), self.billing)

    def tao_hoa_don(self) -> TaoHoaDon:
        return TaoHoaDon(self.session, self.customers, self.billing, self.nhat_ky(), cache)

    def nhap_hoa_don(self) -> NhapHoaDon:
        return NhapHoaDon(self.session, self.customers, self.billing, self.nhat_ky(), cache, read_import_rows)

    def liet_ke_nguoi_thu_huong(self) -> LietKeNguoiThuHuong:
        return LietKeNguoiThuHuong(self.ho_so(), self.payees)

    def them_nguoi_thu_huong(self) -> ThemNguoiThuHuong:
        return ThemNguoiThuHuong(self.session, self.ho_so(), self.accounts, self.payees, self.nhat_ky())

    def xoa_nguoi_thu_huong(self) -> XoaNguoiThuHuong:
        return XoaNguoiThuHuong(self.session, self.ho_so(), self.payees, self.nhat_ky())

    # ---- báo cáo, thông báo, job, hệ thống ---------------------------------------

    def tong_quan_tai_chinh(self) -> TongQuanTaiChinh:
        return TongQuanTaiChinh(self.ho_so(), self.reports, cache)

    def chi_tieu_theo_loai(self) -> ChiTieuTheoLoai:
        return ChiTieuTheoLoai(self.ho_so(), self.reports, cache)

    def chi_tieu_theo_thang(self) -> ChiTieuTheoThang:
        return ChiTieuTheoThang(self.ho_so(), self.reports, cache)

    def bang_dieu_khien_nhan_vien(self) -> BangDieuKhienNhanVien:
        return BangDieuKhienNhanVien(self.thong_ke(), self.reports)

    def bao_cao_giao_dich(self) -> BaoCaoGiaoDich:
        return BaoCaoGiaoDich(self.thong_ke())

    def xuat_bao_cao_giao_dich(self) -> XuatBaoCaoGiaoDich:
        return XuatBaoCaoGiaoDich(self.thong_ke(), self.reports, exporters)

    def xem_thong_bao(self) -> XemThongBao:
        return XemThongBao(self.notifications)

    def danh_dau_da_doc(self) -> DanhDauDaDoc:
        return DanhDauDaDoc(self.session, self.notifications)

    def danh_dau_tat_ca_da_doc(self) -> DanhDauTatCaDaDoc:
        return DanhDauTatCaDaDoc(self.session, self.notifications)

    def tao_cong_viec(self) -> TaoCongViec:
        return TaoCongViec(self.session, HangDoiXuatFileRq(), self.nhat_ky())

    def xem_cong_viec(self) -> XemCongViec:
        return XemCongViec(HangDoiXuatFileRq())

    def chay_xuat_file(self) -> ChayXuatFile:
        return ChayXuatFile(self.users, self.xuat_giao_dich(), self.xuat_khach_hang(), self.xuat_bao_cao_giao_dich())

    def kiem_tra_suc_khoe(self) -> KiemTraSucKhoe:
        return KiemTraSucKhoe(SystemRepository(self.session))

    def xem_danh_muc(self) -> XemDanhMuc:
        return XemDanhMuc(CatalogRepository(self.session), cache)

    def xem_nhat_ky(self) -> XemNhatKy:
        return XemNhatKy(self.audits)
