"""Lop va ham tong hop, tra loi cau hoi nghien cuu."""

from __future__ import annotations

from os import stat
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
    # ----- Huyền (V15): thị phần chung và phân rã mức tăng -----
    @staticmethod
    def thi_phan_chung(thi_truong, tu, den, bo=()):
        con_lai = [tm[tu:den] for ma, tm in thi_truong.items() if ma not in bo]
        tong = sum(tm.tong_nhap for tm in con_lai) # cộng dồn tổng kim ngạch nhập khẩu gạo từ mọi nguồn
        if tong <= 0:
            raise DuLieuKhongHopLeError(f"Khong co nhap khau nao trong giai doan {tu} den {den}")
        return sum(tm.nhap_tu_viet_nam for tm in con_lai)/tong

    @staticmethod
    def phan_giu_lai(thi_truong, giai_doan, muc_tang_toi_thieu, bo=()):
        thieu = [ten for ten in ("truoc", "trong", "sau") if ten not in giai_doan]
        if thieu:
            raise DuLieuKhongHopLeError(f"phan_giu_lai: thieu giai doan {thieu}")
        thi_phan = {}
        for ten in ("truoc", "trong", "sau"):
            tu, den = giai_doan[ten] # unpacking
            ty_le = PhanTichThiPhanGao.thi_phan_chung(thi_truong, tu, den, bo=bo)
            thi_phan[ten] = ty_le * PHAN_TRAM
        
        muc_tang = thi_phan["trong"] - thi_phan["truoc"] # thị phần tăng thêm trong lệnh cấm so với trước lệnh cấm
        con_lai = thi_phan["sau"] - thi_phan["truoc"] # phần chênh lệch còn giữ lại sau lệnh cấm so với trước lệnh cấm

        return{
            "thi_phan_truoc": thi_phan["truoc"],
            "thi_phan_trong": thi_phan["trong"],
            "thi_phan_sau": thi_phan["sau"],
            "muc_tang_diem": muc_tang,
            "con_lai_diem": con_lai,
            "ti_le": con_lai / muc_tang if muc_tang >= muc_tang_toi_thieu else float("nan")
        }

    @staticmethod
    def _mang_so(*cac_mang): # * cho phép truyền vào nhiều dãy số cùng lúc
        mang = [np.asarray(m, dtype=float) for m in cac_mang]
        if any(m.ndim != 1 or m.shape != mang[0].shape for m in mang):
            raise DuLieuKhongHopLeError("phan_ra can bon mang mot chieu cung do dai")
        return mang
    
    @staticmethod
    def _ty_so(tu_so, mau_so):
        ket_qua = np.zeros_like(tu_so, dtype=float) # tạo sẵn mảng kết quả toàn 0.0
        hop_le = mau_so > 0
        ket_qua[hop_le] = tu_so[hop_le] / mau_so[hop_le]
        return ket_qua

    @staticmethod
    def phan_ra(vn_truoc, tong_truoc, vn_sau, tong_sau):

        # chuẩn hóa 4 dãy đầu vào thành mảng NumPy 1 chiều kiểu float, đồng thời kiểm tra chúng có cùng độ dài (cùng số lượng nước hay không)
        vn0, t0, vn1, t1 = PhanTichThiPhanGao._mang_so(vn_truoc, tong_truoc, vn_sau, tong_sau)
        if t0.sum() <= 0 or t1.sum() <= 0:
            raise DuLieuKhongHopLeError("phan_ra: tong nhap khau cua mot giai doan khong duong")
        w0, w1 = t0 / t0.sum(), t1 / t1.sum() # tính tỉ trọng nhập khẩu wi
        s0, s1 = PhanTichThiPhanGao._ty_so(vn0, t0), PhanTichThiPhanGao._ty_so(vn1, t1) # tính thị phần của VN si tại từng nước
        d_w, d_s = w1 - w0, s1 - s0 # tính độ biến động của từng nước giữa 2 kỳ
        phan = {
            "trong_tung_nuoc": float((w0 * d_s).sum() * PHAN_TRAM),
            "co_cau": float((d_w * s0).sum() * PHAN_TRAM),
            "tuong_tac": float((d_w * d_s).sum() * PHAN_TRAM)
        }
        return {
        "thi_phan_truoc": float((w0 * s0).sum() * PHAN_TRAM),
        "thi_phan_sau": float((w1 * s1).sum() * PHAN_TRAM),
        "trong_tung_nuoc": phan["trong_tung_nuoc"],
        "co_cau": phan["co_cau"],
        "tuong_tac": phan["tuong_tac"],
        "tong": sum(phan.values())
        }
    
    @staticmethod
    def _trung_binh_thang(thi_truong, ma_nuoc, khoang):
        tu, den = khoang
        cat = [thi_truong[ma][tu:den] for ma in ma_nuoc]
        vn = np.array([tm.trung_binh_thang_viet_nam for tm in cat]) # mảng NumPy chứa giá trị nhập tb tháng từ VN của từng nước
        tong = np.array([tm.trung_binh_thang for tm in cat]) # mảng NumPy chứa tổng nhập tb tháng từ mọi nguồn của từng nước

        return np.nan_to_num(vn), np.nan_to_num(tong) # đổi mọi giá trị NAN thành 0.0 để truyền vào hàm phan_ra
    
    @staticmethod
    def phan_ra_muc_tang(thi_truong, truoc, sau):
        if not thi_truong:
            raise DuLieuKhongHopLeError("phan_ra_muc_tang: khong co thi truong nao")
        
        ma_nuoc = sorted(thi_truong)
        vn0, t0 = PhanTichThiPhanGao._trung_binh_thang(thi_truong, ma_nuoc, truoc)
        vn1, t1 = PhanTichThiPhanGao._trung_binh_thang(thi_truong, ma_nuoc, sau)
        dong_gop = pd.DataFrame({"vn_truoc": vn0 / TRIEU, "vn_sau": vn1 / TRIEU},
                    index=pd.Index(ma_nuoc, name="ma_iso3")) # gán nhãn index từng dòng là mã nước tương ứng
        dong_gop["thay_doi"] = dong_gop["vn_sau"] - dong_gop["vn_truoc"]
        tong_thay_doi = dong_gop["thay_doi"].sum()
        dong_gop["ti_le_muc_tang"] = dong_gop["thay_doi"] / tong_thay_doi if tong_thay_doi else np.nan

        bang_phan_ra = pd.DataFrame([PhanTichThiPhanGao.phan_ra(vn0, t0, vn1, t1)]) # dataframe có 1 dòng
        return bang_phan_ra, dong_gop.sort_values("thay_doi", ascending=False)
    
    @staticmethod
    def bang_phan_ra(thi_truong, giai_doan, cac_cap):
        cac_dong = [] # tạo danh sách rỗng, mỗi phần tử là 1 dataframe 1 dòng ứng với 1 cặp giai đoạn
        for ten_truoc, ten_sau in cac_cap:
            thieu = [ten for ten in (ten_truoc, ten_sau) if ten not in giai_doan]
            if thieu:
                raise DuLieuKhongHopLeError(f"bang_phan_ra: khong co giai doan {thieu} trong cau hinh")
            dong, _ = PhanTichThiPhanGao.phan_ra_muc_tang(thi_truong, giai_doan[ten_truoc], giai_doan[ten_sau])
            cac_dong.append(dong.assign(sang=ten_sau, tu=ten_truoc))
            # xếp tất cả các bảng 1 dòng trong cac_dong lại thành 1 df lớn; ignore_index=True đánh lại chỉ số dòng 0,1,2,... liền mạch
            bang=pd.concat(cac_dong, ignore_index=True)
            return bang[["tu", "sang"] + [cot for cot in bang.columns if cot not in ("tu", "sang")]] 












    
        
        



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
