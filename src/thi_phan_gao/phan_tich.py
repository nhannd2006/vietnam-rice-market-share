"""Lop va ham tong hop, tra loi cau hoi nghien cuu."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from .lop_co_so import DuLieuKhongHopLeError, ThieuCotError
TRIEU = 1000000
PHAN_TRAM = 100


# ======================================================================
# KHOI: ThiTruongNhapKhau | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): __len__, __getitem__ (loc giai doan), @property thi_phan_viet_nam
# ======================================================================
class ThiTruongNhapKhau:
    """Số liệu nhập khẩu gạo của một nước theo tháng và theo nguồn cung.

    Chỉ giữ các tháng nước đó có báo cáo: tháng thiếu không được điền 0.
    """
    COT_THANG = "period"
    COT_NGUON = "nguon_cung"
    COT_GIA_TRI = "primaryValue"
    COT_BAT_BUOC = (COT_THANG, COT_NGUON, COT_GIA_TRI)

    def __init__(self, ma_iso3, bang, ma_viet_nam):
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang]
        if thieu:
            raise ThieuCotError(f"Thieu cac cot bat buoc: {thieu}")
        self.ma_iso3 = ma_iso3
        self.ma_viet_nam = ma_viet_nam
        co_bao_cao = bang[list(self.COT_BAT_BUOC)].dropna(subset=[self.COT_GIA_TRI])
        self._bang = co_bao_cao.reset_index(drop=True)
    
    @classmethod
    def tach_theo_nuoc(cls, bang, ma_viet_nam, cot_nuoc="ma_iso3_nuoc_nhap", cot_trong_mau="nuoc_trong_mau"):
        thieu = [cot for cot in (cot_nuoc, cot_trong_mau) if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"ThiTruongNhapKhau.tach_theo_nuoc: thiếu cột {thieu}")
        trong_mau = bang[bang[cot_trong_mau].eq(True)]
        return {ma: cls(ma, nhom, ma_viet_nam) for ma, nhom in trong_mau.groupby(cot_nuoc)}
    
    def __len__(self):
        """Số tháng nước này có báo cáo"""
        return int(self._bang[self.COT_THANG].nunique())

    def __repr__(self):
        return f"{type(self).__name__}({self.ma_iso3!r}, so_thang={len(self)}, tong_nhap={self.tong_nhap: ,.0f}, thi_phan_viet_nam={self.thi_phan_viet_nam: .4f})"
    
    def __getitem__(self, khoang: slice):
        if not isinstance(khoang, slice):
            raise DuLieuKhongHopLeError(
                "ThiTruongNhapKhau chỉ nhận lát cắt theo tháng, ví dụ tm['2021-01':'2021-12']"
            )
        thang = self._bang[self.COT_THANG].dt.to_period("M")
        giu = pd.Series(True, index = self._bang.index) # tạo cột giu kiểu boolean mặc định True cho tất cả các dòng
        if khoang.start is not None:
            giu = giu & (thang >= pd.Period(khoang.start, "M")) # chỉ giữ lại những dòng có tháng >= khoang.start 
        if khoang.stop is not None:
            giu = giu & (thang <= pd.Series(khoang.stop, "M")) # chỉ giữ lại những dòng có tháng <= khoang.stop

        return ThiTruongNhapKhau(self.ma_iso3, self._bang[giu], self.ma_viet_nam)
    
    @property
    def tong_nhap(self):
        return float(self._bang[self.COT_GIA_TRI].sum())
    
    @property
    def nhap_tu_viet_nam(self):
        tu_vn = self._bang[self.COT_NGUON].eq(self.ma_viet_nam) # là pd.Series có các giá trị True/ False
        return float(self._bang.loc[tu_vn, self.COT_GIA_TRI].sum())
    
    @property
    def thi_phan_viet_nam(self):
        if self.tong_nhap <= 0:
            return float("nan") # không nên trả về 0 hay 0.0 vì không chính xác ý nghĩa "không có nhập khẩu nên không tính được thị phần"
        return self.nhap_tu_viet_nam / self.tong_nhap
    
    @property
    def trung_binh_thang(self):
        so_thang = len(self)
        return self.tong_nhap / so_thang if so_thang else float("nan")
    
    @property
    def trung_binh_thang_viet_nam(self):
        so_thang = len(self)
        return self.nhap_tu_viet_nam / so_thang if so_thang else float("nan")
    
    def gia_tri_theo_nguon(self):
        return self._bang.groupby(self.COT_NGUON)[self.COT_GIA_TRI].sum().sort_values(ascending=False)
    
        
        


# ======================================================================
# KHOI: NhomThiTruong | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): quan he chua nhieu ThiTruongNhapKhau; __len__; phat sinh CoMauQuaNhoError
# ======================================================================
class NhomThiTruong:
    """Mot nhom nuoc, tinh thi phan nhom va phan giu lai."""


# ======================================================================
# KHOI: CuongDoNhapKhau | Phu trach: Nhan | Viec: <Vxx>
# Can co (muc 10.2): it nhat mot @property, __len__ (ten lop do Nhan dat)
# ======================================================================
class CuongDoNhapKhau:
    """Tinh cuong do nhap khau binh quan dau nguoi, chon thi truong cuong do cao - thi phan thap."""


# ======================================================================
# KHOI: PhanTichThiPhanGao | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @staticmethod phan_ra vector hoa bang NumPy
# ======================================================================
class PhanTichThiPhanGao:
    """Tong hop, phan ra, chia nhom, tra loi cau hoi nghien cuu."""



# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("tong_hop: chua cai dat")


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tinh cac con so tra loi cau hoi nghien cuu.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien dung cho khoa "ket_qua" trong tom_tat.json.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("tra_loi_cau_hoi: chua cai dat")
