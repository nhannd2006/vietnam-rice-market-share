"""Lop va ham nap du lieu."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .lop_co_so import NguonApi, NguonDuLieu


# ======================================================================
# KHOI: NguonComtrade | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de nap, danh_sach_tep; quan he chua BoKhoaApi
# ======================================================================
class NguonComtrade(NguonApi):
    """Doc cac tep JSON Comtrade (nhap hoac xuat, theo thu muc trong cau hinh); dung hai lan, moi
    phia mot lan.
    """


# ======================================================================
# KHOI: NguonWorldBank | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de nap, danh_sach_tep (danh sach dai ra khi da biet so trang)
# ======================================================================
class NguonWorldBank(NguonApi):
    """Tai theo trang va doc danh muc quoc gia, dan so."""


# ======================================================================
# KHOI: NguonBangMaComtrade | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de nap, danh_sach_tep
# ======================================================================
class NguonBangMaComtrade(NguonApi):
    """Doc hai bang ma nuoc cua Comtrade."""


# ======================================================================
# KHOI: NguonCsv | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de nap
# ======================================================================
class NguonCsv(NguonDuLieu):
    """Doc bang su kien CSV."""


# ======================================================================
# KHOI: LichChinhSach | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): __getitem__, __contains__, @classmethod tu_bang
# ======================================================================
class LichChinhSach:
    """Cho biet thang thuoc giai doan nao va su kien nao dang co hieu luc."""


# ======================================================================
# KHOI: BoHopNhat | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): quan he chua cac nguon va LichChinhSach; __len__
# ======================================================================
class BoHopNhat:
    """Ghep bang Comtrade voi bang ma, World Bank va lich chinh sach theo nuoc nhap khau, kiem so
    dong, ghi khoa khong khop.
    """


# ======================================================================
# KHOI: ham tai du lieu (muc 12.1) | Phu trach: <ten> | Viec: <Vxx>
# tai_toan_bo(...): dung ba nguon tu cau hinh voi mot BoKhoaApi dung chung,
#     roi goi dam_bao_du_lieu().
# ghi_cach_lay_du_lieu(...): ghi CACH_LAY_DU_LIEU.md.
# chay.py goi ca hai o giai doan nap.
# ======================================================================


# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nap du lieu tu mot tep hoac thu muc.

    Tham so:
        duong_dan: tep hoac thu muc du lieu tho.
    Tra ve:
        Bang du lieu tho, chua lam sach.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("nap_du_lieu: chua cai dat")
