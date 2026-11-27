"""Ghép use case với các triển khai cụ thể cho một AsyncSession (một request hoặc một job)."""

from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.services.luu_mat_khau import LuuMatKhauMoi
from app.application.services.nhat_ky import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.quyen_tai_khoan import QuyenTaiKhoan
from app.application.services.sao_ke import LapSaoKe
from app.application.services.thong_bao import GuiThongBao
from app.application.services.thong_ke_giao_dich import ThongKeGiaoDich
from app.application.use_cases.accounts.liet_ke_tai_khoan import LietKeTaiKhoan
from app.application.use_cases.accounts.liet_ke_tat_ca_tai_khoan import LietKeTatCaTaiKhoan
from app.application.use_cases.accounts.xem_sao_ke import XemSaoKe
from app.application.use_cases.accounts.xem_tai_khoan import XemTaiKhoan
from app.application.use_cases.accounts.xuat_sao_ke import XuatSaoKe
from app.application.use_cases.auth.cai_dat_hai_lop import CaiDatHaiLop
from app.application.use_cases.auth.dang_ky import DangKy
from app.application.use_cases.auth.dang_nhap import DangNhap
from app.application.use_cases.auth.dang_nhap_hai_lop import DangNhapHaiLop
from app.application.use_cases.auth.dat_lai_mat_khau import DatLaiMatKhau
from app.application.use_cases.auth.doi_mat_khau import DoiMatKhau
from app.application.use_cases.auth.quen_mat_khau import QuenMatKhau
from app.application.use_cases.auth.xac_thuc_token import XacThucToken
from app.application.use_cases.customers.duyet_kyc import DuyetKyc
from app.application.use_cases.customers.liet_ke_khach_hang import LietKeKhachHang
from app.application.use_cases.customers.xem_ho_so import XemHoSo
from app.application.use_cases.customers.xuat_khach_hang import XuatKhachHang
from app.application.use_cases.invoices.liet_ke_hoa_don import LietKeHoaDon
from app.application.use_cases.invoices.nhap_hoa_don import NhapHoaDon
from app.application.use_cases.invoices.tao_hoa_don import TaoHoaDon
from app.application.use_cases.invoices.xem_hoa_don import XemHoaDon
from app.application.use_cases.jobs.chay_xuat_file import ChayXuatFile
from app.application.use_cases.jobs.tao_cong_viec import TaoCongViec
from app.application.use_cases.jobs.xem_cong_viec import XemCongViec
from app.application.use_cases.notifications.danh_dau_da_doc import DanhDauDaDoc
from app.application.use_cases.notifications.danh_dau_tat_ca_da_doc import DanhDauTatCaDaDoc
from app.application.use_cases.notifications.xem_thong_bao import XemThongBao
from app.application.use_cases.payees.liet_ke_nguoi_thu_huong import LietKeNguoiThuHuong
from app.application.use_cases.payees.them_nguoi_thu_huong import ThemNguoiThuHuong
from app.application.use_cases.payees.xoa_nguoi_thu_huong import XoaNguoiThuHuong
from app.application.use_cases.payments.tao_thanh_toan import TaoThanhToan
from app.application.use_cases.payments.xac_nhan_thanh_toan import XacNhanThanhToan
from app.application.use_cases.payments.xuat_bien_lai import XuatBienLai
from app.application.use_cases.reports.bang_dieu_khien_nhan_vien import BangDieuKhienNhanVien
from app.application.use_cases.reports.bao_cao_giao_dich import BaoCaoGiaoDich
from app.application.use_cases.reports.chi_tieu_theo_loai import ChiTieuTheoLoai
from app.application.use_cases.reports.chi_tieu_theo_thang import ChiTieuTheoThang
from app.application.use_cases.reports.tong_quan_tai_chinh import TongQuanTaiChinh
from app.application.use_cases.reports.xuat_bao_cao_giao_dich import XuatBaoCaoGiaoDich
from app.application.use_cases.system.kiem_tra_suc_khoe import KiemTraSucKhoe
from app.application.use_cases.system.xem_danh_muc import XemDanhMuc
from app.application.use_cases.system.xem_nhat_ky import XemNhatKy
from app.application.use_cases.transactions.liet_ke_giao_dich import LietKeGiaoDich
from app.application.use_cases.transactions.xuat_giao_dich import XuatGiaoDich
from app.application.use_cases.transfers.tao_chuyen_tien import TaoChuyenTien
from app.application.use_cases.transfers.xac_nhan_chuyen_tien import XacNhanChuyenTien
from app.application.use_cases.users.liet_ke_nguoi_dung import LietKeNguoiDung
from app.application.use_cases.users.tao_nhan_vien import TaoNhanVien
from app.config import settings
from app.infrastructure import exporters
from app.infrastructure.cache import cache
from app.infrastructure.db.repositories.kho_bao_cao import ReportRepository
from app.infrastructure.db.repositories.kho_danh_muc import CatalogRepository
from app.infrastructure.db.repositories.kho_giao_dich import TransactionRepository
from app.infrastructure.db.repositories.kho_he_thong import SystemRepository
from app.infrastructure.db.repositories.kho_hoa_don import BillingRepository
from app.infrastructure.db.repositories.kho_khach_hang import CustomerRepository
from app.infrastructure.db.repositories.kho_nguoi_dung import UserRepository
from app.infrastructure.db.repositories.kho_nguoi_thu_huong import PayeeRepository
from app.infrastructure.db.repositories.kho_nhat_ky import AuditRepository
from app.infrastructure.db.repositories.kho_otp import OtpRepository
from app.infrastructure.db.repositories.kho_tai_khoan import AccountRepository
from app.infrastructure.db.repositories.kho_thong_bao import NotificationRepository
from app.infrastructure.doc_file_nhap import read_import_rows
from app.infrastructure.gateway.lien_ngan_hang import InterbankGateway
from app.infrastructure.hang_doi import HangDoiEmailRq, HangDoiXuatFileRq
from app.infrastructure.messaging import tin_nhan
from app.infrastructure.security import bao_mat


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
        return DichVuOtp(self.session, OtpRepository(self.session), bao_mat)

    def thong_bao(self) -> GuiThongBao:
        # Gọi qua module tin_nhan tại thời điểm gửi để thay được sender (test dùng sender giả).
        return GuiThongBao(
            self.session, self.notifications, self.nhat_ky(), settings,
            tao_email=lambda: tin_nhan.email_sender(), tao_sms=lambda: tin_nhan.sms_sender(self.session),
            hang_doi=HangDoiEmailRq(),
        )

    def quyen_tai_khoan(self) -> QuyenTaiKhoan:
        return QuyenTaiKhoan(self.accounts, self.ho_so())

    def sao_ke(self) -> LapSaoKe:
        return LapSaoKe(self.accounts, self.quyen_tai_khoan())

    def thong_ke(self) -> ThongKeGiaoDich:
        return ThongKeGiaoDich(self.reports, cache)

    def luu_mat_khau(self) -> LuuMatKhauMoi:
        return LuuMatKhauMoi(self.session, self.users, bao_mat, self.otp(), self.nhat_ky(), self.thong_bao())

    # ---- auth, người dùng, khách hàng --------------------------------------------

    def dang_ky(self) -> DangKy:
        return DangKy(self.session, self.users, self.customers, bao_mat, self.nhat_ky())

    def dang_nhap(self) -> DangNhap:
        return DangNhap(self.session, self.users, bao_mat, bao_mat, self.nhat_ky(), self.otp(), self.ho_so(),
                        self.thong_bao())

    def dang_nhap_hai_lop(self) -> DangNhapHaiLop:
        return DangNhapHaiLop(self.session, self.users, bao_mat, self.otp(), self.nhat_ky())

    def cai_dat_hai_lop(self) -> CaiDatHaiLop:
        return CaiDatHaiLop(self.session, self.users, bao_mat, self.nhat_ky(), self.thong_bao())

    def quen_mat_khau(self) -> QuenMatKhau:
        return QuenMatKhau(self.session, self.users, self.otp(), self.nhat_ky(), self.thong_bao(), settings)

    def dat_lai_mat_khau(self) -> DatLaiMatKhau:
        return DatLaiMatKhau(self.users, self.otp(), self.luu_mat_khau())

    def doi_mat_khau(self) -> DoiMatKhau:
        return DoiMatKhau(bao_mat, bao_mat, self.luu_mat_khau())

    def xac_thuc_token(self) -> XacThucToken:
        return XacThucToken(self.users, bao_mat)

    def tao_nhan_vien(self) -> TaoNhanVien:
        return TaoNhanVien(self.session, self.users, bao_mat, self.nhat_ky())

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
