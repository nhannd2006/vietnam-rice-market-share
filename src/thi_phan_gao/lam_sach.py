"""Lop va ham lam sach du lieu."""

from __future__ import annotations

import pandas as pd

# ======================================================================
# KHOI: <TenBuoc1> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung; nho them: from .lop_co_so import BuocLamSach
# ======================================================================
# class <TenBuoc1>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: <TenBuoc2> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc2>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: <TenBuoc3> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc3>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: <TenBuoc4> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc4>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: <TenBuoc5> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc5>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: <TenBuoc6> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc6>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: BoLamSach | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): quan he chua danh sach BuocLamSach; @classmethod tu_cau_hinh
# ======================================================================
class BoLamSach:
    """Chay lan luot cac buoc lam sach tren ban sao cua bang."""


# ======================================================================
# KHOI: BaoCaoLamSach | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @property thong_ke, __repr__
# ======================================================================
class BaoCaoLamSach:
    """So bang truoc va sau lam sach, xuat dung bon khoa thong ke."""



# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Lam sach bang du lieu, khong sua df truyen vao.

    Tham so:
        df: bang du lieu tho.
    Tra ve:
        Bang moi da lam sach.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("lam_sach: chua cai dat")


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Dem so o / so dong da xu ly khi lam sach.

    Tham so:
        truoc: bang truoc khi lam sach.
        sau: bang sau khi lam sach.
    Tra ve:
        Tu dien co dung bon khoa "gia_tri_thieu", "ban_ghi_trung", "kieu_sai",
        "danh_muc_chuan_hoa".
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("thong_ke_lam_sach: chua cai dat")
