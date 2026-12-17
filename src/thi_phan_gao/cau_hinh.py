"""Đọc tệp cau_hinh.yaml và kiểm tra giá trị."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .lop_co_so import CauHinhError


class CauHinh:
    """Giữ nội dung cau_hinh.yaml và trả ra đường dẫn tuyệt đối từ thư mục gốc kho."""

    KHOA_BAT_BUOC = ("duong_dan", "seed")

    def __init__(self, du_lieu: dict[str, Any], goc: Path, nguon: Path) -> None:
        """Tạo cấu hình từ từ điển đã đọc.
        Tham số:
            du_lieu: nội dung tệp YAML.
            goc: thư mục gốc kho, dùng để ghép đường dẫn tương đối.
            nguon: đường dẫn tệp YAML, dùng trong thông báo lỗi.
        Ngoại lệ:
            CauHinhError: khi thiếu khóa bắt buộc hoặc sai kiểu.
        """
        self._du_lieu = du_lieu
        self._goc = goc
        self._nguon = nguon
        for khoa in self.KHOA_BAT_BUOC:
            if khoa not in du_lieu:
                raise CauHinhError(f"{nguon}: thiếu khóa bắt buộc '{khoa}'")
        if not isinstance(du_lieu["duong_dan"], dict):
            raise CauHinhError(f"{nguon}: 'duong_dan' phải là một từ điển")
        if not isinstance(du_lieu["seed"], int):
            raise CauHinhError(f"{nguon}: 'seed' phải là số nguyên")

    @classmethod
    def tu_tep(cls, duong_dan: str | Path, goc: str | Path = ".") -> CauHinh:
        """Đọc cấu hình từ tệp YAML.
        Tham số:
            duong_dan: đường dẫn tệp cau_hinh.yaml.
            goc: thư mục gốc kho.
        Trả về:
            Đối tượng CauHinh.
        Ngoại lệ:
            CauHinhError: khi không có tệp, tệp sai cú pháp YAML hoặc thiếu khóa.
        """
        duong_dan = Path(duong_dan)
        try:
            with duong_dan.open(encoding="utf-8") as tep:
                du_lieu = yaml.safe_load(tep)
        except FileNotFoundError as loi:
            raise CauHinhError(f"Không tìm thấy tệp cấu hình: {duong_dan}") from loi
        except yaml.YAMLError as loi:
            raise CauHinhError(f"{duong_dan}: sai cú pháp YAML ({loi})") from loi
        if not isinstance(du_lieu, dict):
            raise CauHinhError(f"{duong_dan}: tệp rỗng hoặc không phải từ điển")
        return cls(du_lieu, Path(goc), duong_dan)

    def __getitem__(self, khoa: str) -> Any:
        """Lấy giá trị cấp ngoài cùng, ví dụ cau_hinh["seed"].
        Ngoại lệ:
            CauHinhError: khi khóa không có trong tệp.
        """
        try:
            return self._du_lieu[khoa]
        except KeyError as loi:
            raise CauHinhError(f"{self._nguon}: thiếu khóa '{khoa}'") from loi

    def __repr__(self) -> str:
        """Chuỗi mô tả ngắn, dùng khi ghi nhật ký."""
        return f"CauHinh(nguon={self._nguon.name!r}, khoa={sorted(self._du_lieu)})"

    @property
    def seed(self) -> int:
        """Giá trị seed dùng cho mọi bước có yếu tố ngẫu nhiên."""
        return self._du_lieu["seed"]

    def duong_dan(self, ten: str) -> Path:
        """Trả về đường dẫn đã ghép với thư mục gốc kho.
        Tham số:
            ten: tên khóa trong mục duong_dan, ví dụ "raw", "hinh".
        Trả về:
            Đường dẫn Path.
        Ngoại lệ:
            CauHinhError: khi mục duong_dan không có khóa này.
        """
        bang = self._du_lieu["duong_dan"]
        if ten not in bang:
            raise CauHinhError(f"{self._nguon}: mục duong_dan thiếu khóa '{ten}'")
        return self._goc / bang[ten]
