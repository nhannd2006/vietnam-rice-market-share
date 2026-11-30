"""Lop va ham tong hop, tra loi cau hoi nghien cuu."""

from __future__ import annotations

import pandas as pd


# ======================================================================
# KHOI: ThiTruongNhapKhau | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): __len__, __getitem__ (loc giai doan), @property thi_phan_viet_nam
# ======================================================================
class ThiTruongNhapKhau:
    """So lieu nhap gao cua mot nuoc theo thang va nguon cung."""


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
