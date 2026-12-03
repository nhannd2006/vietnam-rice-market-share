"""Lớp trừu tượng NguonDuLieu, NguonApi, BuocLamSach, lớp BoKhoaApi và họ ngoại lệ DoAnError."""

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
    """Lớp gốc của mọi lỗi do chương trình chủ động báo.

    chay.py bắt lớp này để in một dòng thông báo thay cho traceback (đề bài mục 5.3).
    """


class NguonDuLieuError(DoAnError):
    """Lỗi khi lấy hoặc đọc một nguồn dữ liệu."""


class ThieuKhoaApiError(NguonDuLieuError):
    """Còn tệp phải tải từ UN Comtrade nhưng không có khóa API dùng được."""


class TaiDuLieuError(NguonDuLieuError):
    """Đã thử tải nhưng vẫn còn tệp dữ liệu thô chưa có (mạng hỏng, máy chủ từ chối)."""


class CauHinhError(DoAnError):
    """Tệp cau_hinh.yaml không có, hoặc thiếu mục bắt buộc."""


class DuLieuKhongHopLeError(DoAnError):
    """Lỗi khi bảng dữ liệu đưa vào một bước xử lý không đạt yêu cầu."""


class BangRongError(DuLieuKhongHopLeError):
    """Bảng không có dòng nào."""


class ThieuCotError(DuLieuKhongHopLeError):
    """Bảng thiếu một hoặc nhiều cột bắt buộc."""


class CotToanThieuError(DuLieuKhongHopLeError):
    """Một cột bắt buộc không có giá trị nào (toàn giá trị thiếu)."""


class KhoaTrungError(DuLieuKhongHopLeError):
    """Khóa của bảng bị trùng, trong khi phải duy nhất."""


class CoMauQuaNhoError(DoAnError):
    """Nhóm nước có ít nước hơn số tối thiểu để tính thị phần nhóm."""


class NguonDuLieu(ABC):
    """Giao diện chung của mọi nguồn dữ liệu: mỗi nguồn trả về một bảng DataFrame."""

    @abstractmethod
    def nap(self) -> pd.DataFrame:
        """Đọc nguồn và trả về bảng phẳng, mỗi dòng một bản ghi.

        Tra ve:
            DataFrame chứa dữ liệu của nguồn, chưa làm sạch.

        Ngoai le:
            NguonDuLieuError: khi thiếu tệp hoặc tệp hỏng.
        """

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


class BoKhoaApi:
    """Bộ các khóa API còn dùng được; khóa bị máy chủ từ chối thì bị bỏ khỏi bộ.

    Khóa đọc từ biến môi trường, không ghi trong mã hay tệp (Bài 6: đường dẫn có khóa không
    đưa vào mã nguồn). Dùng một khóa cho đến khi bị từ chối rồi mới chuyển sang khóa kế tiếp.
    """

    def __init__(self, ds_khoa: list[str]) -> None:
        """Tham so:
        ds_khoa: các khóa API, theo thứ tự dùng.
        """
        self.ds_khoa = list(ds_khoa)

    @classmethod
    def tu_bien_moi_truong(cls, ten_bien: str = "COMTRADE_KEY") -> "BoKhoaApi":
        """Đọc các khóa từ biến môi trường, cách nhau bằng dấu phẩy.

        Tham so:
            ten_bien: tên biến môi trường; thiếu biến thì bộ khóa rỗng.

        Tra ve:
            Đối tượng BoKhoaApi.
        """
        gia_tri = os.environ.get(ten_bien, "")
        return cls([khoa.strip() for khoa in gia_tri.split(",") if khoa.strip()])

    def __len__(self) -> int:
        """Số khóa còn dùng được."""
        return len(self.ds_khoa)

    @property
    def khoa_hien_tai(self) -> str:
        """Khóa đang dùng.

        Ngoai le:
            ThieuKhoaApiError: khi không còn khóa nào.
        """
        if not self.ds_khoa:
            raise ThieuKhoaApiError("Cần tải dữ liệu nhưng không còn khóa API dùng được.")
        return self.ds_khoa[0]

    def bo_khoa_hien_tai(self) -> None:
        """Bỏ khóa đang dùng vì bị máy chủ từ chối (sai khóa hoặc hết hạn mức trong ngày)."""
        self.ds_khoa.pop(0)
        nhat_ky.warning("bỏ một khóa bị từ chối, còn %d khóa", len(self.ds_khoa))

    def __repr__(self) -> str:
        # Không in giá trị khóa để khóa không lọt vào nhật ký
        return f"BoKhoaApi({len(self)} khóa)"


class NguonApi(NguonDuLieu):
    """Tầng giữa: nguồn dữ liệu lấy qua API, tải về tệp có bộ đệm rồi mới đọc.

    Lớp con khai báo tệp nào cần có và tải từ địa chỉ nào (danh_sach_tep) và cách đọc (nap).
    Việc tải (dam_bao_du_lieu) do khâu điều phối gọi; nap chỉ đọc tệp đã có, không gọi mạng và
    không ghi tệp (đề bài mục 5.2 và 5.3). Quan hệ chứa: mỗi nguồn giữ một BoKhoaApi.
    """

    #: số lần thử một tệp trước khi bỏ cuộc
    SO_LAN_THU = 5
    #: nguồn cần khóa API hay không
    can_khoa = False

    def __init__(self, bo_khoa: BoKhoaApi = None) -> None:
        """Tham so:
        bo_khoa: các khóa API dùng khi tải; để trống thì bộ khóa rỗng (nguồn chỉ đọc hoặc
            không cần khóa).
        """
        self.bo_khoa = bo_khoa if bo_khoa is not None else BoKhoaApi([])

    @abstractmethod
    def danh_sach_tep(self) -> dict:
        """Các tệp nguồn này cần có và địa chỉ tải tương ứng.

        Tra ve:
            Từ điển {đường dẫn tệp: địa chỉ tải}; rỗng nếu nguồn chưa khai báo cách tải.
        """

    def tep_hop_le(self, tep: Path) -> bool:
        """Tệp đã có và dùng được chưa; lớp con có thể siết thêm điều kiện."""
        return tep.exists()

    @property
    def tep_con_thieu(self) -> list:
        """Danh sách tệp còn thiếu hoặc chưa dùng được; rỗng nghĩa là không cần mạng."""
        return [tep for tep in self.danh_sach_tep() if not self.tep_hop_le(tep)]

    @staticmethod
    def tai_tep(url: str, dich: Path, khoa_api: str = "") -> str:
        """Tải url về tệp dich nếu tệp chưa có.

        Tham so:
            url: địa chỉ cần tải.
            dich: đường dẫn tệp lưu kết quả.
            khoa_api: khóa API; để trống với nguồn không cần khóa.

        Tra ve:
            "co_tep" nếu tệp đã có sẵn hoặc vừa tải xong; "khoa_bi_tu_choi" nếu máy chủ từ
            chối khóa (khóa sai hoặc hết hạn mức trong ngày); "loi_mang" nếu lỗi mạng, có thể
            thử lại.
        """
        if dich.exists():
            return "co_tep"
        dau_http = {"User-Agent": "mth10605-do-an-sinh-vien"}
        if khoa_api:
            dau_http["Ocp-Apim-Subscription-Key"] = khoa_api
        yeu_cau = urllib.request.Request(url, headers=dau_http)
        try:
            noi_dung = urllib.request.urlopen(yeu_cau, timeout=300).read()
        except urllib.error.HTTPError as loi:
            nhat_ky.warning("máy chủ trả lỗi %s khi tải %s", loi.code, dich.name)
            if loi.code in (401, 403):
                return "khoa_bi_tu_choi"
            return "loi_mang"
        # OSError gồm mất mạng, quá thời gian chờ, bị ngắt kết nối;
        # IncompleteRead: máy chủ ngắt giữa chừng khi đang gửi dữ liệu (đã gặp với Comtrade)
        except (OSError, http.client.IncompleteRead) as loi:
            nhat_ky.warning("lỗi mạng khi tải %s: %s", dich.name, loi)
            return "loi_mang"
        # Chỉ ghi khi đã nhận đủ dữ liệu, nên không bao giờ có tệp tải dở
        dich.parent.mkdir(parents=True, exist_ok=True)
        dich.write_bytes(noi_dung)
        nhat_ky.info("đã tải %s (%d byte)", dich.name, len(noi_dung))
        return "co_tep"

    def tai_mot_tep(self, url: str, tep: Path) -> bool:
        """Tải một tệp, thử lại khi lỗi mạng, đổi khóa khi khóa bị từ chối.

        Tham so:
            url: địa chỉ tải.
            tep: tệp lưu kết quả.

        Tra ve:
            True nếu có tệp dùng được (đã có sẵn hoặc vừa tải); False nếu thử hết số lần
            vẫn hỏng.

        Ngoai le:
            ThieuKhoaApiError: khi phải tải nhưng không còn khóa nào dùng được.
        """
        for lan_thu in range(1, self.SO_LAN_THU + 1):
            if self.tep_hop_le(tep):
                return True
            khoa = self.bo_khoa.khoa_hien_tai if self.can_khoa else ""
            ket_qua = self.tai_tep(url, tep, khoa)
            if ket_qua == "khoa_bi_tu_choi":
                self.bo_khoa.bo_khoa_hien_tai()
            elif ket_qua == "loi_mang":
                time.sleep(30 * lan_thu)
            elif tep.exists() and not self.tep_hop_le(tep):
                tep.unlink()
                nhat_ky.warning("%s: máy chủ trả thông báo lỗi thay cho dữ liệu, đã xóa", tep.name)
                time.sleep(30 * lan_thu)
        return self.tep_hop_le(tep)

    def dam_bao_du_lieu(self) -> list:
        """Tải bù mọi tệp còn thiếu; tệp đã dùng được thì không tải lại.

        Danh sách tệp có thể dài ra sau khi tải một tệp (ví dụ World Bank chỉ biết số trang
        sau khi có trang đầu), nên lặp cho đến khi không còn tệp mới cần thử.

        Tra ve:
            Danh sách tệp vẫn còn thiếu sau khi tải (rỗng nếu đã đủ).

        Ngoai le:
            ThieuKhoaApiError: khi phải tải nhưng không còn khóa nào dùng được.
        """
        da_thu = set()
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


class BuocLamSach(ABC):
    """Giao diện chung của một bước làm sạch: nhận bảng, trả về bảng mới.

    Mỗi lớp con làm đúng một việc và cài đè ap_dung; BoLamSach chạy các bước lần lượt.
    """

    @property
    @abstractmethod
    def ten(self) -> str:
        """Tên ngắn của bước, dùng ghi nhật ký."""

    @abstractmethod
    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Áp dụng bước làm sạch lên bảng.

        Tham so:
            bang: bảng đầu vào; bước không được sửa trực tiếp bảng này.

        Tra ve:
            Bảng mới sau khi làm sạch.

        Ngoai le:
            DuLieuKhongHopLeError: khi bảng thiếu cột hoặc khóa bị trùng.
        """

    def kiem_tra_cot(self, bang: pd.DataFrame, cot_can_co: list) -> None:
        """Kiểm bảng không rỗng, đủ cột bắt buộc và không có cột nào toàn giá trị thiếu.

        Tham so:
            bang: bảng cần kiểm.
            cot_can_co: danh sách tên cột bắt buộc.

        Ngoai le:
            BangRongError: khi bảng không có dòng.
            ThieuCotError: khi thiếu cột.
            CotToanThieuError: khi một cột bắt buộc không có giá trị nào.
        """
        if len(bang) == 0:
            raise BangRongError(f"Bước {self.ten}: bảng không có dòng nào")
        thieu = [c for c in cot_can_co if c not in bang.columns]
        if thieu:
            raise ThieuCotError(f"Bước {self.ten}: thiếu cột {thieu}")
        for cot in cot_can_co:
            if bang[cot].isna().all():
                raise CotToanThieuError(f"Bước {self.ten}: cột {cot} toàn giá trị thiếu")

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"
