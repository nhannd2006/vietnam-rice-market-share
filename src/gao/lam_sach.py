import logging
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd

from .lop_co_so import BangRongError, BuocLamSach, KhoaTrungError, ThieuCotError

nhat_ky = logging.getLogger(__name__)


class KiemDauVaoMixin:
    """Mixin góp phương thức kiểm bảng đầu vào và chuẩn hóa cột cờ boolean.

    Lớp con sử dụng mixin cần khai báo ``COT_BAT_BUOC``; mixin không dùng độc lập.
    """

    COT_BAT_BUOC: tuple[str, ...] = ()

    def kiem_dau_vao(self, bang: pd.DataFrame) -> None:
        """Kiểm tra bảng không rỗng và có đủ mọi cột bắt buộc trước khi xử lý.

        Tham so:
            bang: Bảng dữ liệu đầu vào cần kiểm tra.

        Tra ve:
            Không trả về giá trị; phát ngoại lệ nếu bảng không đạt yêu cầu.

        Ngoai le:
            BangRongError: Khi bảng không có dòng nào.
            ThieuCotError: Khi bảng thiếu ít nhất một cột trong ``COT_BAT_BUOC``.
        """
        ten_lop = type(self).__name__
        if bang.empty:
            raise BangRongError(f"{ten_lop}: bảng đầu vào rỗng")
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"{ten_lop}: thiếu cột bắt buộc {thieu}")

    @staticmethod
    def la_dung(cot: pd.Series) -> pd.Series:
        """Chuyển cột cờ (bool, chuỗi 'true'/'false', hoặc NaN) về kiểu bool an toàn.

        Tránh lỗi pandas khi cột chứa lẫn giá trị thiếu (NaN) hoặc chuỗi đọc từ CSV/JSON;
        mọi giá trị thiếu đều quy ước là False.

        Tham so:
            cot: Cột cờ cần chuẩn hóa.

        Tra ve:
            Series kiểu bool cùng chỉ số, True khi giá trị biểu diễn đúng.
        """
        return cot.astype(str).str.strip().str.lower().eq("true")


class BuocChuanHoaDanhMuc(KiemDauVaoMixin, BuocLamSach):
    """Chuẩn hóa danh mục đối tác: gộp đối tác vùng thành nguồn khác và ghi cơ sở giá."""

    ten = "chuan_hoa_danh_muc"
    COT_BAT_BUOC = ("partnerCode", "ma_iso3_nuoc_ban", "primaryValue")
    DONG_NHAP = "M"

    def __init__(
        self,
        ma_doi_tac_vung: Iterable[int | str],
        nhan_nguon_khac: str = "NGUON_KHAC",
    ) -> None:
        """Khởi tạo bước chuẩn hóa danh mục.

        Tham so:
            ma_doi_tac_vung: Danh sách mã Comtrade của các đối tác là vùng, không phải quốc gia
                (đọc từ ``danh_muc.ma_doi_tac_vung`` trong ``cau_hinh.yaml``).
            nhan_nguon_khac: Nhãn thay thế cho đối tác vùng ở cột ``nguon_cung``
                (đọc từ ``danh_muc.nhan_nguon_khac``, mặc định ``"NGUON_KHAC"``).
        """
        super().__init__()
        self._ma_doi_tac_vung = set()
        for ma in ma_doi_tac_vung:
            ma_3_ky_tu = str(ma).zfill(3)  # chưa đủ 3 ký tự thì tự chèn số 0 đằng trước
            self._ma_doi_tac_vung.add(ma_3_ky_tu)
        self.nhan_nguon_khac = nhan_nguon_khac

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocChuanHoaDanhMuc":
        """Dựng đối tượng từ mục ``danh_muc`` trong ``cau_hinh.yaml``.

        Tham so:
            cau_hinh: Đối tượng cấu hình truy cập theo khóa như từ điển.

        Tra ve:
            Đối tượng ``BuocChuanHoaDanhMuc`` đã nạp đủ ``ma_doi_tac_vung`` và ``nhan_nguon_khac``.
        """
        muc = cau_hinh["danh_muc"]
        return cls(
            ma_doi_tac_vung=muc["ma_doi_tac_vung"],
            nhan_nguon_khac=muc["nhan_nguon_khac"],
        )

    def __repr__(self) -> str:
        """Trả về chuỗi biểu diễn có thể gõ lại đúng tham số khởi tạo."""
        return (
            f"BuocChuanHoaDanhMuc(ma_doi_tac_vung={sorted(self._ma_doi_tac_vung)!r}, "
            f"nhan_nguon_khac={self.nhan_nguon_khac!r})"
        )

    def tinh_co_so_gia(self, bang: pd.DataFrame) -> np.ndarray:
        """Xác định cơ sở giá CIF/FOB của ``primaryValue`` theo chiều thương mại.

        Dòng nhập khẩu ưu tiên CIF khi ``primaryValue`` khớp đồng thời CIF và FOB;
        dòng xuất khẩu ưu tiên FOB. Dòng không khớp giá trị dương nào ghi ``"khac"``.

        Tham so:
            bang: Bảng dữ liệu chứa ``primaryValue`` (và tùy chọn ``flowCode``, ``cifvalue``,
                ``fobvalue``).

        Tra ve:
            Mảng nhãn ``"CIF"``, ``"FOB"`` hoặc ``"khac"`` cùng thứ tự dòng của bảng.
        """
        gia_tri = pd.to_numeric(bang["primaryValue"], errors="coerce")

        if "cifvalue" in bang.columns:
            cif = pd.to_numeric(bang["cifvalue"], errors="coerce")
        else:
            cif = pd.Series(np.nan, index=bang.index)

        if "fobvalue" in bang.columns:
            fob = pd.to_numeric(bang["fobvalue"], errors="coerce")
        else:
            fob = pd.Series(np.nan, index=bang.index)

        khop_cif = (gia_tri == cif) & (cif > 0)
        khop_fob = (gia_tri == fob) & (fob > 0)

        if "flowCode" in bang.columns:
            la_nhap = bang["flowCode"] == self.DONG_NHAP
        else:
            la_nhap = pd.Series(True, index=bang.index)

        dieu_kien = [la_nhap & khop_cif, khop_fob, khop_cif]
        nhan = ["CIF", "FOB", "CIF"]

        return np.select(dieu_kien, nhan, default="khac")

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Thêm ba cột ``doi_tac_la_quoc_gia``, ``nguon_cung`` và ``co_so_gia``.

        Không loại bỏ dòng đối tác vùng mà gộp vào ``nhan_nguon_khac`` để tổng thị phần các
        nguồn cung của một quốc gia vẫn đủ 100%.

        Tham so:
            bang: Bảng dữ liệu sau ``BuocChuyenKieu`` (không bị sửa tại chỗ).

        Tra ve:
            Bảng mới có thêm ``doi_tac_la_quoc_gia``, ``nguon_cung`` và ``co_so_gia``.

        Ngoai le:
            BangRongError: Khi bảng đầu vào rỗng.
            ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``.
        """
        self.kiem_dau_vao(bang)

        # Đảm bảo mã đối tác luôn là chuỗi 3 ký tự kể cả khi hàm được gọi lẻ trong kiểm thử
        ma_doi_tac = bang["partnerCode"].astype(str).str.zfill(3)

        # Ở dòng nhập (M), đối tác là nước bán; ở dòng xuất (X), đối tác là nước mua
        if "flowCode" in bang.columns and "ma_iso3_nuoc_nhap" in bang.columns:
            la_nhap = bang["flowCode"].eq(self.DONG_NHAP)
            iso_doi_tac = bang["ma_iso3_nuoc_ban"].where(la_nhap, bang["ma_iso3_nuoc_nhap"])
        else:
            la_nhap = pd.Series(True, index=bang.index)
            iso_doi_tac = bang["ma_iso3_nuoc_ban"]

        # Đối tác chỉ là quốc gia hợp lệ khi có mã ISO-3 và không nằm trong danh sách mã vùng
        la_quoc_gia = iso_doi_tac.notna() & ~ma_doi_tac.isin(self._ma_doi_tac_vung)

        # Gộp đối tác vùng ở dòng nhập về nhan_nguon_khac để giữ đủ 100% mẫu số thị phần
        nguon_cung = bang["ma_iso3_nuoc_ban"].where(
            ~(la_nhap & ~la_quoc_gia), self.nhan_nguon_khac
        )
        co_so = self.tinh_co_so_gia(bang)

        nhat_ky.info(
            "%s: vào=%d ra=%d; %d dòng đối tác vùng gộp vào %s; CIF=%d, FOB=%d",
            self.ten,
            len(bang),
            len(bang),
            int((~la_quoc_gia).sum()),
            self.nhan_nguon_khac,
            int((co_so == "CIF").sum()),
            int((co_so == "FOB").sum()),
        )
        return bang.assign(
            doi_tac_la_quoc_gia=la_quoc_gia.to_numpy(dtype=bool),
            nguon_cung=nguon_cung,
            co_so_gia=co_so,
        )