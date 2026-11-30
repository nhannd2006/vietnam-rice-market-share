from gao.phan_tich import COT_BAT_BUOC
import logging
import math

import numpy as np
import pandas as pd

from collections.abc import Iterable, Mapping
from .lop_co_so import BangRongError, BuocLamSach, KhoaTrungError, ThieuCotError

logger = logging.getLogger(__name__)

class KiemDauVaoMixin:
    """Mixin góp phương thức kiểm bảng đầu vào và chuẩn hóa cột cờ boolean.
    Lớp con sử dụng mixin cần khai báo "COT_BAT_BUOC"; mixin không dùng độc lập."""
    COT_BAT_BUOC: tuple[str, ...] = ()

    def kiem_dau_vao(self, bang: pd.DataFrame) -> None:
        """Kiểm tra bảng không rỗng và có đủ mọi cột bắt buộc trước khi xử lý.
        Tham số: bang: bảng dữ liệu đầu vào cần kiểm tra.
        Trả về: Không trả về giá trị; phát ngoại lai nếu bảng không đạt yêu cầu.
        Ngoai le:
            BangRongError: Khi bảng không có dòng nào
            ThieuCotError: Khi bảng thiếu ít nhất một cột trong "COT_BAT_BUOC"
        """
        ten_lop = type(self).__name__
        if bang.empty:
            raise BangRongError(f"{ten_lop}: bang dau vao rong")
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"{ten_lop}: thieu cot bat buoc {thieu}")
    
    @staticmethod
    def la_dung(cot: pd.Series) -> pd.Series:
        """Chuyển cột cờ (bool, chuỗi 'true'/'false', hoặc NaN) về kiểu bool an toàn
        Tránh lỗi pandas khi cột chứa lẫn giá trị thiếu (NaN) hoặc chuỗi đọc từ CSV/JSON;
        mọi giá trị thiếu đều quy ước là False.
        Tham số: cot: Cột cờ cần chuẩn hóa
        Trả về: Series kiểu bool cùng chỉ số, True khi giá trị biểu diễn đúng."""
        return cot.astype(str).str.strip().str.lower().eq("true")

class BuocChuanHoaDanhMuc(KiemDauVaoMixin, BuocLamSach):
    """Chuẩn hóa danh mục đối tác: gộp đối tác vùng thành nguồn khác và ghi cơ sở giá."""
    
