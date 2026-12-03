"""Phần phân tích do Huyền phụ trách (việc V15).

Gồm lớp ``ThiTruongNhapKhau`` và các phương thức phân rã đặt trong
``PhanTichThiPhanGao``. Khi gộp vào ``phan_tich.py`` chung, giữ nguyên lớp
``ThiTruongNhapKhau`` và chép các phương thức của khối "Huyền (V15)" vào lớp
``PhanTichThiPhanGao`` của Phong (``tong_hop`` và ``tra_loi_cau_hoi`` do Phong viết).
"""

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from .lop_co_so import DuLieuKhongHopLeError, ThieuCotError
TRIEU = 1000000
PHAN_TRAM = 100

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
    
        
        

