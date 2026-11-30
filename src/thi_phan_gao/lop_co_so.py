"""Lop truu tuong va lop dung chung cua du an."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd


class DoAnError(Exception):
    """Loi goc: moi ngoai le chuong trinh chu dong phat ra deu ke thua lop nay."""


class CauHinhError(DoAnError):
    """Loi khi doc hoac kiem tra tep cau_hinh.yaml."""


class CoMauQuaNhoError(DoAnError):
    """Loi khi mot nhom thi truong co qua it nuoc de tinh thi phan."""


# ======================================================================
# KHOI: NguonDuLieu | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): abc.ABC, @abstractmethod nap, __repr__
# ======================================================================
class NguonDuLieu(ABC):
    """Giao dien chung: moi nguon tra ve mot DataFrame bang nap()."""

    @abstractmethod
    def nap(self) -> pd.DataFrame:
        """Doc du lieu cua nguon thanh mot bang."""


# ======================================================================
# KHOI: NguonApi | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @abstractmethod danh_sach_tep, @staticmethod tai_tep, @property tep_con_thieu
# ======================================================================
class NguonApi(NguonDuLieu):
    """Tai cac tep con thieu vao data/raw/, co thu lai, roi de lop con doc."""

    @abstractmethod
    def danh_sach_tep(self) -> list[Path]:
        """Danh sach tep can co trong data/raw/ cho nguon nay."""


# ======================================================================
# KHOI: BoKhoaApi | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @classmethod tu_bien_moi_truong, __len__, @property khoa_hien_tai
# ======================================================================
class BoKhoaApi:
    """Giu cac khoa API, bo khoa bi may chu tu choi."""


# ======================================================================
# KHOI: BuocLamSach | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @abstractmethod ap_dung; da hinh
# ======================================================================
class BuocLamSach(ABC):
    """Mot buoc lam sach; moi lop con trong lam_sach.py lam mot viec."""

    @abstractmethod
    def ap_dung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ap dung buoc lam sach len ban sao cua df va tra ve bang moi."""
