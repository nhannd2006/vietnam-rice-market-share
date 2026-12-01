"""Lớp trừu tượng và lớp dùng chung của dự án."""

from __future__ import annotations

import http.client
import logging
import os
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

nhat_ky = logging.getLogger(__name__)


class DoAnError(Exception):
    """Lỗi gốc: mọi ngoại lệ chương trình chủ động phát ra đều kế thừa lớp này."""


class CauHinhError(DoAnError):
    """Lỗi khi đọc hoặc kiểm tra tệp cau_hinh.yaml."""


class CoMauQuaNhoError(DoAnError):
    """Lỗi khi một nhóm thị trường có quá ít nước để tính thị phần."""


class NguonDuLieuError(DoAnError):
    """Lỗi khi lấy hoặc đọc một nguồn dữ liệu."""


class ThieuKhoaApiError(NguonDuLieuError):
    """Còn tệp phải tải từ UN Comtrade nhưng không có khóa API dùng được."""


class TaiDuLieuError(NguonDuLieuError):
    """Đã thử tải nhưng vẫn còn tệp dữ liệu thô chưa có (mạng hỏng, máy chủ từ chối)."""


class NguonDuLieu(ABC):
    """Giao diện chung: mỗi nguồn trả về một bảng DataFrame bằng nap()."""

    @abstractmethod
    def nap(self) -> pd.DataFrame:
        """Đọc nguồn thành bảng phẳng, chưa làm sạch; không ghi tệp.
        Trả về:
            DataFrame chứa dữ liệu của nguồn.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp hoặc tệp hỏng.
        """

    def __repr__(self) -> str:
        """Tên lớp, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}()"


class NguonApi(NguonDuLieu):
    """Nguồn lấy qua API: tải tệp còn thiếu vào data/ (có thử lại), rồi lớp con đọc.
    Dữ liệu thô là bất biến: chỉ ghi tệp chưa có và chỉ khi nội dung đúng; tệp đã có
    thì không ghi đè, không xóa. Quan hệ chứa: mỗi nguồn giữ một BoKhoaApi.
    """

    SO_LAN_THU = 5  # số lần thử một tệp trước khi bỏ cuộc
    GIAY_CHO = 30  # giây chờ giữa hai lần thử, nhân với số lần đã thử
    can_khoa = False  # nguồn có cần khóa API hay không

    def __init__(self, bo_khoa: BoKhoaApi | None = None) -> None:
        """Tạo nguồn.
        Tham số:
            bo_khoa: các khóa API dùng khi tải; để trống thì bộ khóa rỗng (nguồn không cần khóa).
        """
        self.bo_khoa = bo_khoa if bo_khoa is not None else BoKhoaApi([])

    @abstractmethod
    def danh_sach_tep(self) -> dict[Path, str]:
        """Các tệp nguồn này cần có và địa chỉ tải của từng tệp.
        Trả về:
            Từ điển {đường dẫn tệp: địa chỉ tải}.
        """

    def noi_dung_hop_le(self, noi_dung: bytes) -> bool:
        """Nội dung nhận về có đúng là dữ liệu cần lưu không; lớp con siết điều kiện.
        Tham số:
            noi_dung: các byte máy chủ trả về.
        Trả về:
            True nếu dùng được.
        """
        return True

    def tep_hop_le(self, tep: Path) -> bool:
        """Tệp đã có và nội dung đúng chưa.
        Tham số:
            tep: đường dẫn tệp cần kiểm.
        Trả về:
            True nếu tệp có và nội dung hợp lệ.
        """
        if not tep.exists():
            return False
        return self.noi_dung_hop_le(tep.read_bytes())

    @property
    def tep_con_thieu(self) -> list[Path]:
        """Các tệp còn thiếu hoặc chưa dùng được.
        Trả về:
            Danh sách đường dẫn; rỗng nghĩa là đã đủ.
        """
        return [tep for tep in self.danh_sach_tep() if not self.tep_hop_le(tep)]

    @staticmethod
    def tai_tep(url: str, khoa_api: str = "") -> tuple[str, bytes]:
        """Tải url về bộ nhớ, chưa ghi tệp.
        Tham số:
            url: địa chỉ cần tải.
            khoa_api: khóa API gửi ở tiêu đề HTTP; để trống với nguồn không cần khóa.
        Trả về:
            Cặp (trạng thái, nội dung). Trạng thái là "thanh_cong"; "khoa_bi_tu_choi" (mã 401,
            403: sai khóa hoặc hết hạn mức trong ngày); hoặc "loi_mang" (có thể thử lại). Nội
            dung rỗng khi lỗi.
        """
        dau_http = {"User-Agent": "vietnam-rice-market-share"}
        if khoa_api:
            dau_http["Ocp-Apim-Subscription-Key"] = khoa_api
        yeu_cau = urllib.request.Request(url, headers=dau_http)
        try:
            noi_dung = urllib.request.urlopen(yeu_cau, timeout=300).read()
        except urllib.error.HTTPError as loi:
            nhat_ky.warning("máy chủ trả lỗi %s khi tải %s", loi.code, url)
            return ("khoa_bi_tu_choi" if loi.code in (401, 403) else "loi_mang"), b""
        # OSError gồm mất mạng, quá thời gian chờ; IncompleteRead là máy chủ ngắt giữa chừng
        except (OSError, http.client.IncompleteRead) as loi:
            nhat_ky.warning("lỗi mạng khi tải %s: %s", url, loi)
            return "loi_mang", b""
        return "thanh_cong", noi_dung

    def tai_mot_tep(self, url: str, tep: Path) -> bool:
        """Tải một tệp: thử lại khi lỗi mạng, đổi khóa khi khóa bị từ chối.
        Tệp đã có thì không đụng tới; nếu tệp có mà hỏng thì báo lỗi, không tự ghi đè.
        Tham số:
            url: địa chỉ tải.
            tep: tệp lưu kết quả.
        Trả về:
            True nếu có tệp dùng được; False nếu thử hết số lần vẫn không được, hoặc tệp có sẵn
            nhưng hỏng.
        Ngoại lệ:
            ThieuKhoaApiError: khi phải tải nhưng không còn khóa nào dùng được.
        """
        if tep.exists():
            hop_le = self.tep_hop_le(tep)
            if not hop_le:
                nhat_ky.error("%s đã có nhưng hỏng; không tự ghi đè, hãy xóa tệp rồi chạy lại", tep)
            return hop_le
        for lan_thu in range(1, self.SO_LAN_THU + 1):
            khoa = self.bo_khoa.khoa_hien_tai if self.can_khoa else ""
            trang_thai, noi_dung = self.tai_tep(url, khoa)
            if trang_thai == "khoa_bi_tu_choi":
                self.bo_khoa.bo_khoa_hien_tai()
            elif trang_thai == "loi_mang":
                time.sleep(self.GIAY_CHO * lan_thu)
            elif self.noi_dung_hop_le(noi_dung):
                # Chỉ ghi khi đã nhận đủ và đúng dữ liệu nên không có tệp dở hay tệp lỗi
                tep.parent.mkdir(parents=True, exist_ok=True)
                tep.write_bytes(noi_dung)
                nhat_ky.info("đã tải %s (%d byte)", tep.name, len(noi_dung))
                return True
            else:
                nhat_ky.warning("nội dung trả về cho %s không dùng được, không ghi", tep.name)
                time.sleep(self.GIAY_CHO * lan_thu)
        return False

    def dam_bao_du_lieu(self) -> list[Path]:
        """Tải bù mọi tệp còn thiếu; tệp đã dùng được thì không tải lại.
        Trả về:
            Các tệp vẫn còn thiếu sau khi tải (rỗng nếu đã đủ).
        Ngoại lệ:
            ThieuKhoaApiError: khi phải tải nhưng không còn khóa nào dùng được.
        """
        # Danh sách tệp có thể dài ra sau khi tải một tệp (World Bank chỉ biết số trang sau khi
        # có trang đầu), nên lặp đến khi không còn tệp mới cần thử
        da_thu: set[Path] = set()
        while True:
            can_tai = {
                tep: url
                for tep, url in self.danh_sach_tep().items()
                if tep not in da_thu and not self.tep_hop_le(tep)
            }
            if not can_tai:
                break
            for tep, url in can_tai.items():
                da_thu.add(tep)
                self.tai_mot_tep(url, tep)
        return self.tep_con_thieu


class BoKhoaApi:
    """Bộ khóa API còn dùng được; khóa bị máy chủ từ chối thì bị bỏ khỏi bộ.
    Khóa đọc từ biến môi trường, không ghi trong mã hay tệp.
    """

    def __init__(self, ds_khoa: list[str], ten_bien: str = "") -> None:
        """Tạo bộ khóa.
        Tham số:
            ds_khoa: các khóa API, theo thứ tự dùng.
            ten_bien: tên biến môi trường đã đọc khóa, chỉ để nhắc trong thông báo lỗi.
        """
        self.ds_khoa = list(ds_khoa)
        self.ten_bien = ten_bien

    @classmethod
    def tu_bien_moi_truong(cls, ten_bien: str) -> BoKhoaApi:
        """Đọc các khóa từ biến môi trường, cách nhau bằng dấu phẩy.
        Tham số:
            ten_bien: tên biến môi trường (khai báo trong cau_hinh.yaml); thiếu biến thì bộ
                khóa rỗng.
        Trả về:
            Đối tượng BoKhoaApi.
        """
        gia_tri = os.environ.get(ten_bien, "")
        return cls([khoa.strip() for khoa in gia_tri.split(",") if khoa.strip()], ten_bien)

    def __len__(self) -> int:
        """Số khóa còn dùng được."""
        return len(self.ds_khoa)

    @property
    def khoa_hien_tai(self) -> str:
        """Khóa đang dùng.
        Trả về:
            Khóa đầu tiên trong bộ.
        Ngoại lệ:
            ThieuKhoaApiError: khi không còn khóa nào.
        """
        if not self.ds_khoa:
            raise ThieuKhoaApiError(
                "Cần tải dữ liệu nhưng không còn khóa API dùng được. "
                f"Đặt biến môi trường {self.ten_bien} (nhiều khóa cách nhau bằng dấu phẩy)."
            )
        return self.ds_khoa[0]

    def bo_khoa_hien_tai(self) -> None:
        """Bỏ khóa đang dùng vì bị máy chủ từ chối (sai khóa hoặc hết hạn mức trong ngày)."""
        self.ds_khoa.pop(0)
        nhat_ky.warning("bỏ một khóa bị từ chối, còn %d khóa", len(self))

    def __repr__(self) -> str:
        """Không in giá trị khóa để khóa không lọt vào nhật ký."""
        return f"BoKhoaApi({len(self)} khóa)"


class BuocLamSach(ABC):
    """Mot buoc lam sach; moi lop con trong lam_sach.py lam mot viec."""

    @abstractmethod
    def ap_dung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ap dung buoc lam sach len ban sao cua df va tra ve bang moi."""
