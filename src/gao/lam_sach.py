import logging
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd

from .lop_co_so import BangRongError, BuocLamSach, KhoaTrungError, ThieuCotError

nhat_ky = logging.getLogger(__name__)


class KiemDauVaoMixin:
    """Mixin kiểm bảng đầu vào (không rỗng, đủ ``COT_BAT_BUOC``) và chuẩn hóa cờ boolean."""

    COT_BAT_BUOC: tuple[str, ...] = ()

    def kiem_dau_vao(self, bang: pd.DataFrame) -> None:
        """Kiểm tra bảng không rỗng và có đủ mọi cột bắt buộc.
        Tham so: bang: Bảng dữ liệu cần kiểm tra.
        Ngoai le: BangRongError: Khi bảng rỗng.
                  ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``."""
        ten_lop = type(self).__name__
        if bang.empty:
            raise BangRongError(f"{ten_lop}: bảng đầu vào rỗng")
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"{ten_lop}: thiếu cột bắt buộc {thieu}")

    @staticmethod
    def la_dung(cot: pd.Series) -> pd.Series:
        """Chuẩn hóa cột cờ (bool, chuỗi ``'true'``/``'false'``, NaN) về kiểu ``bool``.
        Tham so: cot: Cột cờ cần chuẩn hóa (ví dụ ``isNetWgtEstimated``).
        Tra ve: Series kiểu ``bool`` cùng chỉ số (giá trị thiếu quy ước ``False``)."""
        return cot.astype(str).str.strip().str.lower().eq("true")


class BuocChuanHoaDanhMuc(KiemDauVaoMixin, BuocLamSach):
    """Gộp đối tác vùng thành nguồn khác và ghi cơ sở giá (CIF/FOB)."""

    ten = "chuan_hoa_danh_muc"
    COT_BAT_BUOC = ("partnerCode", "ma_iso3_nuoc_ban", "primaryValue")
    DONG_NHAP = "M"
    SAI_SO_TIEN = 0.5

    def __init__(
        self,
        ma_doi_tac_vung: Iterable[int | str],
        nhan_nguon_khac: str = "NGUON_KHAC",
    ) -> None:
        """Khởi tạo bước chuẩn hóa danh mục.
        Tham so:
            ma_doi_tac_vung: Danh sách mã Comtrade đối tác vùng (``danh_muc.ma_doi_tac_vung``).
            nhan_nguon_khac: Nhãn thay thế ở cột ``nguon_cung`` (mặc định ``"NGUON_KHAC"``).
        """
        super().__init__()
        self._ma_doi_tac_vung = set()
        for ma in ma_doi_tac_vung:
            ma_3_ky_tu = str(ma).zfill(3)
            self._ma_doi_tac_vung.add(ma_3_ky_tu)
        self.nhan_nguon_khac = nhan_nguon_khac

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocChuanHoaDanhMuc":
        """Dựng đối tượng từ mục ``danh_muc`` trong ``cau_hinh.yaml``.
        Tham so: cau_hinh: Đối tượng cấu hình truy cập theo khóa.
        Tra ve: Đối tượng ``BuocChuanHoaDanhMuc`` đã nạp đủ tham số."""
        muc = cau_hinh["danh_muc"]
        return cls(
            ma_doi_tac_vung=muc["ma_doi_tac_vung"],
            nhan_nguon_khac=muc["nhan_nguon_khac"],
        )

    def __repr__(self) -> str:
        """Trả về chuỗi biểu diễn dạng lời gọi khởi tạo."""
        return (
            f"BuocChuanHoaDanhMuc(ma_doi_tac_vung={sorted(self._ma_doi_tac_vung)!r}, "
            f"nhan_nguon_khac={self.nhan_nguon_khac!r})"
        )

    def _la_quoc_gia(self, bang: pd.DataFrame, la_nhap: pd.Series) -> pd.Series:
        """Xác định các dòng có đối tác là quốc gia (không thuộc mã vùng).
        Tham so:
            bang: Bảng dữ liệu đã chuẩn hóa kiểu.
            la_nhap: Mặt nạ boolean đánh dấu dòng nhập khẩu.
        Tra ve: Series kiểu ``bool``, True khi đối tác có ISO-3 và không nằm trong mã vùng."""
        if "ma_iso3_nuoc_nhap" in bang.columns:
            iso_doi_tac = bang["ma_iso3_nuoc_ban"].where(la_nhap, bang["ma_iso3_nuoc_nhap"])
        else:
            iso_doi_tac = bang["ma_iso3_nuoc_ban"]
        ma_doi_tac = bang["partnerCode"].astype(str).str.zfill(3)
        return iso_doi_tac.notna() & ~ma_doi_tac.isin(self._ma_doi_tac_vung)

    def _co_so_gia(self, bang: pd.DataFrame, la_nhap: pd.Series) -> np.ndarray:
        """Xác định cơ sở giá ``CIF``/``FOB`` của ``primaryValue`` (nhập ưu tiên CIF, xuất ưu tiên FOB).
        Tham so:
            bang: Bảng dữ liệu đầu vào.
            la_nhap: Mặt nạ boolean đánh dấu dòng nhập khẩu.
        Tra ve: Mảng chuỗi gồm ``"CIF"``, ``"FOB"`` hoặc ``"khac"``."""
        gia_tri = pd.to_numeric(bang["primaryValue"], errors="coerce")

        if "cifvalue" in bang.columns:
            cif = pd.to_numeric(bang["cifvalue"], errors="coerce")
        else:
            cif = pd.Series(np.nan, index=bang.index)

        if "fobvalue" in bang.columns:
            fob = pd.to_numeric(bang["fobvalue"], errors="coerce")
        else:
            fob = pd.Series(np.nan, index=bang.index)

        # Dùng isclose để chịu sai số làm tròn tiền tệ; > 0 tránh khớp nhầm giá trị 0
        khop_cif = np.isclose(gia_tri, cif, rtol=0, atol=self.SAI_SO_TIEN) & (cif > 0)
        khop_fob = np.isclose(gia_tri, fob, rtol=0, atol=self.SAI_SO_TIEN) & (fob > 0)

        dieu_kien = [la_nhap & khop_cif, khop_fob, khop_cif]
        nhan = ["CIF", "FOB", "CIF"]
        return np.select(dieu_kien, nhan, default="khac")

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Thêm ``doi_tac_la_quoc_gia``, ``nguon_cung`` và ``co_so_gia`` (gộp vùng vào ``nhan_nguon_khac``).
        Tham so: bang: Bảng sau ``BuocChuyenKieu`` (không bị sửa tại chỗ).
        Tra ve: Bảng mới có thêm ba cột chuẩn hóa danh mục.
        Ngoai le:
            BangRongError: Khi bảng đầu vào rỗng.
            ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``."""
        self.kiem_dau_vao(bang)

        if "flowCode" in bang.columns:
            la_nhap = bang["flowCode"] == self.DONG_NHAP
        else:
            la_nhap = pd.Series(True, index=bang.index)

        la_quoc_gia = self._la_quoc_gia(bang, la_nhap)
        la_vung_nhap = la_nhap & ~la_quoc_gia
        nguon_cung = bang["ma_iso3_nuoc_ban"].where(~la_vung_nhap, self.nhan_nguon_khac)
        co_so = self._co_so_gia(bang, la_nhap)

        nhat_ky.info(
            "%s: vào=%d ra=%d; %d dòng nhập có đối tác vùng gộp vào %s; CIF=%d, FOB=%d",
            self.ten,
            len(bang),
            len(bang),
            int(la_vung_nhap.sum()),
            self.nhan_nguon_khac,
            int((co_so == "CIF").sum()),
            int((co_so == "FOB").sum()),
        )
        return bang.assign(
            doi_tac_la_quoc_gia=la_quoc_gia.to_numpy(dtype=bool),
            nguon_cung=nguon_cung,
            co_so_gia=co_so,
        )