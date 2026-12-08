"""Doc tep cau_hinh.yaml va kiem tra gia tri."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .lop_co_so import CauHinhError


class CauHinh:
    """Giu noi dung cau_hinh.yaml va tra ra duong dan tuyet doi tu thu muc goc kho."""

    KHOA_BAT_BUOC = ("duong_dan", "seed")

    def __init__(self, du_lieu: dict[str, Any], goc: Path, nguon: Path) -> None:
        """Tao cau hinh tu tu dien da doc.

        Tham so:
            du_lieu: noi dung tep YAML.
            goc: thu muc goc kho, dung de ghep duong dan tuong doi.
            nguon: duong dan tep YAML, dung trong thong bao loi.
        Ngoai le:
            CauHinhError: khi thieu khoa bat buoc hoac sai kieu.
        """
        self._du_lieu = du_lieu
        self._goc = goc
        self._nguon = nguon
        for khoa in self.KHOA_BAT_BUOC:
            if khoa not in du_lieu:
                raise CauHinhError(f"{nguon}: thieu khoa bat buoc '{khoa}'")
        if not isinstance(du_lieu["duong_dan"], dict):
            raise CauHinhError(f"{nguon}: 'duong_dan' phai la mot tu dien")
        if not isinstance(du_lieu["seed"], int):
            raise CauHinhError(f"{nguon}: 'seed' phai la so nguyen")

    @classmethod
    def tu_tep(cls, duong_dan: str | Path, goc: str | Path = ".") -> CauHinh:
        """Doc cau hinh tu tep YAML.

        Tham so:
            duong_dan: duong dan tep cau_hinh.yaml.
            goc: thu muc goc kho.
        Tra ve:
            Doi tuong CauHinh.
        Ngoai le:
            CauHinhError: khi khong co tep, tep sai cu phap YAML hoac thieu khoa.
        """
        duong_dan = Path(duong_dan)
        try:
            with duong_dan.open(encoding="utf-8") as tep:
                du_lieu = yaml.safe_load(tep)
        except FileNotFoundError as loi:
            raise CauHinhError(f"Khong tim thay tep cau hinh: {duong_dan}") from loi
        except yaml.YAMLError as loi:
            raise CauHinhError(f"{duong_dan}: sai cu phap YAML ({loi})") from loi
        if not isinstance(du_lieu, dict):
            raise CauHinhError(f"{duong_dan}: tep rong hoac khong phai tu dien")
        return cls(du_lieu, Path(goc), duong_dan)

    def __getitem__(self, khoa: str) -> Any:
        """Lay gia tri cap ngoai cung, vd. cau_hinh["seed"].

        Ngoai le:
            CauHinhError: khi khoa khong co trong tep.
        """
        try:
            return self._du_lieu[khoa]
        except KeyError as loi:
            raise CauHinhError(f"{self._nguon}: thieu khoa '{khoa}'") from loi

    def __repr__(self) -> str:
        """Chuoi mo ta ngan, dung khi ghi nhat ky."""
        return f"CauHinh(nguon={self._nguon.name!r}, khoa={sorted(self._du_lieu)})"

    @property
    def seed(self) -> int:
        """Gia tri seed dung cho moi buoc co yeu to ngau nhien."""
        return self._du_lieu["seed"]

    def duong_dan(self, ten: str) -> Path:
        """Tra ve duong dan da ghep voi thu muc goc kho.

        Tham so:
            ten: ten khoa trong muc duong_dan, vd. "raw", "hinh".
        Tra ve:
            Duong dan Path.
        Ngoai le:
            CauHinhError: khi muc duong_dan khong co khoa nay.
        """
        bang = self._du_lieu["duong_dan"]
        if ten not in bang:
            raise CauHinhError(f"{self._nguon}: muc duong_dan thieu khoa '{ten}'")
        return self._goc / bang[ten]
