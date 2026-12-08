"""Lop va ham ve bieu do."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


# ======================================================================
# KHOI: VeBieuDo | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): (xem muc 10.2)
# ======================================================================
class VeBieuDo:
    """Ve va luu cac bieu do PNG 150 dpi."""



# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Ve va luu cac bieu do .png (>= 150 dpi) vao thu_muc_ra.

    Tham so:
        df: bang du lieu da lam sach.
        thu_muc_ra: thu muc luu hinh.
    Tra ve:
        Danh sach duong dan cac tep hinh da luu.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("ve_bieu_do: chua cai dat")
