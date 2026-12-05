"""Lớp và hàm nạp dữ liệu."""

from __future__ import annotations

import hashlib
import logging
import time
from abc import abstractmethod
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import (
    BoKhoaApi,
    CauHinhError,
    NguonApi,
    NguonDuLieu,
    NguonDuLieuError,
    TaiDuLieuError,
)

nhat_ky = logging.getLogger(__name__)

# Tệp cấu hình nằm ở thư mục gốc kho (src/thi_phan_gao/nap.py, lên hai cấp)
DUONG_DAN_CAU_HINH = Path(__file__).resolve().parents[2] / "cau_hinh.yaml"


class NguonComtrade(NguonApi):
    """Các tệp JSON Comtrade của một chiều (nhập hoặc xuất), mỗi mục hàng mỗi tháng một tệp."""

    can_khoa = True

    def __init__(
        self,
        thu_muc: Path,
        comtrade: dict,
        dong: str,
        loc_dong_gop: str = "",
        cot_bat_buoc: list[str] | None = None,
        bo_khoa: BoKhoaApi | None = None,
    ) -> None:
        """Tạo nguồn Comtrade cho một chiều.
        Tham số:
            thu_muc: thư mục data/raw/un_comtrade.
            comtrade: mục nguon.un_comtrade của cấu hình.
            dong: "M" nhập khẩu hoặc "X" xuất khẩu.
            loc_dong_gop: phần địa chỉ để chỉ lấy dòng gộp (cho mục có chi_dong_gop).
            cot_bat_buoc: các cột phải có trong mỗi tệp khi đọc; cột khác vẫn được giữ.
            bo_khoa: các khóa API của Comtrade.
        """
        super().__init__(bo_khoa)
        self.thu_muc = thu_muc
        self.dia_chi = comtrade["dia_chi"]
        self.tham_so = f"&maxRecords={comtrade['so_dong_toi_da']}{comtrade['tham_so_them']}"
        self.dong = dong
        self.ds_muc = comtrade["nhap_khau"] if dong == "M" else comtrade["xuat_khau"]
        self.ds_ky = [
            f"{nam}{thang:02d}"
            for nam in range(comtrade["tu_nam"], comtrade["den_nam"] + 1)
            for thang in range(1, 13)
        ]
        self.loc_dong_gop = loc_dong_gop
        self.cot_bat_buoc = list(cot_bat_buoc or [])

    @staticmethod
    def tao_loc_dong_gop(du_lieu: dict) -> str:
        """Phần địa chỉ chỉ lấy dòng gộp, ghép từ ba mã "tổng" trong mục du_lieu của cấu hình.
        Tham số:
            du_lieu: mục du_lieu của cấu hình.
        Trả về:
            Chuỗi tham số thêm vào cuối địa chỉ gọi API.
        """
        return (
            f"&customsCode={du_lieu['ma_thu_tuc_tong']}"
            f"&motCode={du_lieu['ma_van_tai_tong']}"
            f"&partner2Code={du_lieu['ma_nuoc_gui_tong']}"
        )

    def dia_chi_thang(self, ky: str, ma_hang: str, chi_dong_gop: bool) -> str:
        """Địa chỉ gọi API cho một tháng của một mã hàng (khóa API gửi ở tiêu đề HTTP).
        Tham số:
            ky: kỳ dạng YYYYMM.
            ma_hang: mã hàng HS, ví dụ "1006".
            chi_dong_gop: True thì chỉ lấy dòng gộp, False thì lấy đủ dòng.
        Trả về:
            Địa chỉ đầy đủ; bỏ trống reporterCode nên có mọi nước báo cáo.
        """
        loc = self.loc_dong_gop if chi_dong_gop else ""
        return (
            f"{self.dia_chi}?period={ky}&cmdCode={ma_hang}&flowCode={self.dong}{self.tham_so}{loc}"
        )

    def danh_sach_tep(self) -> dict[Path, str]:
        """Mỗi mục hàng và mỗi kỳ một tệp.
        Trả về:
            Từ điển {tệp: địa chỉ}.
        """
        ket_qua = {}
        for muc in self.ds_muc:
            for ky in self.ds_ky:
                url = self.dia_chi_thang(ky, muc["ma_hang"], muc["chi_dong_gop"])
                ket_qua[self.thu_muc / muc["thu_muc"] / f"{ky}.json"] = url
        return ket_qua

    def noi_dung_hop_le(self, noi_dung: bytes) -> bool:
        """Nội dung là JSON đọc được và trường "error" rỗng (không phải thông báo lỗi).
        Tham số:
            noi_dung: các byte Comtrade trả về.
        Trả về:
            True nếu dùng được.
        """
        du_lieu = self.giai_ma_json(noi_dung)
        return isinstance(du_lieu, dict) and not du_lieu.get("error")

    def nap(self) -> pd.DataFrame:
        """Nối mọi tháng của mọi mục hàng thành một bảng; chỉ đọc, không ghi tệp.
        Giữ nguyên mọi dòng, kể cả dòng chia nhỏ (việc chọn dòng gộp thuộc bước làm sạch). Thêm
        cột thu_muc_nguon ghi tên thư mục chứa tệp, để biết dòng đến từ mục nào.
        Trả về:
            DataFrame giữ đủ dòng và cột của các tệp gốc, thêm cột thu_muc_nguon.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu thư mục, tệp hỏng hoặc thiếu cột bắt buộc.
        """
        cac_bang = []
        for muc in self.ds_muc:
            thu_muc_muc = self.thu_muc / muc["thu_muc"]
            tep_thang = sorted(thu_muc_muc.glob("*.json"))
            if not tep_thang:
                raise NguonDuLieuError(f"Không có tệp .json nào trong {thu_muc_muc}")
            for tep in tep_thang:
                noi_dung = self.doc_json(tep)
                if not isinstance(noi_dung, dict) or "data" not in noi_dung:
                    raise NguonDuLieuError(f"Tệp {tep} không có trường 'data'")
                if not noi_dung["data"]:
                    continue  # tháng không có nước nào báo cáo
                bang = pd.DataFrame(noi_dung["data"])
                self.kiem_cot(bang, self.cot_bat_buoc, tep)
                bang["thu_muc_nguon"] = muc["thu_muc"]
                cac_bang.append(bang)
            nhat_ky.info("Comtrade %s: %d tệp", muc["thu_muc"], len(tep_thang))
        if not cac_bang:
            raise NguonDuLieuError(f"Các tệp Comtrade chiều {self.dong} không có dòng dữ liệu nào")
        ket_qua = pd.concat(cac_bang, ignore_index=True)
        nhat_ky.info("Comtrade %s: %d dòng", self.dong, len(ket_qua))
        return ket_qua

    def __repr__(self) -> str:
        """Tên lớp, chiều nhập hay xuất và số tệp, để phân biệt hai nguồn Comtrade trong nhật ký."""
        return f"{type(self).__name__}({self.dong}, {len(self.danh_sach_tep())} tệp)"


class NguonWorldBank(NguonApi):
    """Một bảng của World Bank tải theo trang, mỗi trang một tệp (không cần khóa API).
    Lớp cha lo phần chung: dựng địa chỉ từng trang, biết số trang từ trang đầu, gộp các trang.
    Lớp con chỉ lo phần khác nhau: làm phẳng bản ghi của bảng mình thành DataFrame.
    """

    def __init__(
        self, thu_muc: Path, world_bank: dict, ten_tep: str, duong_dan_api: str, tham_so: str = ""
    ) -> None:
        """Tạo nguồn một bảng World Bank.
        Tham số:
            thu_muc: thư mục data/raw/world_bank.
            world_bank: mục nguon.world_bank của cấu hình.
            ten_tep: tiền tố tên tệp, mỗi trang lưu thành <ten_tep>_trang_NNN.json.
            duong_dan_api: phần đường dẫn sau địa chỉ gốc, ví dụ "country".
            tham_so: tham số thêm vào địa chỉ, ví dụ "&date=2019:2026".
        """
        super().__init__()
        self.thu_muc = thu_muc
        self.dia_chi_goc = world_bank["dia_chi_goc"]
        self.so_ban_ghi = world_bank["so_ban_ghi_moi_trang"]
        self.ten_tep = ten_tep
        self.duong_dan_api = duong_dan_api
        self.tham_so = tham_so

    def dia_chi_trang(self, trang: int) -> str:
        """Địa chỉ gọi API cho một trang kết quả.
        Tham số:
            trang: số trang, đếm từ 1.
        Trả về:
            Địa chỉ đầy đủ.
        """
        return (
            f"{self.dia_chi_goc}/{self.duong_dan_api}"
            f"?format=json&per_page={self.so_ban_ghi}&page={trang}{self.tham_so}"
        )

    def noi_dung_hop_le(self, noi_dung: bytes) -> bool:
        """Nội dung có dạng World Bank: [thông tin trang, danh sách bản ghi].
        Tham số:
            noi_dung: các byte World Bank trả về cho một trang.
        Trả về:
            True nếu là JSON và có đủ hai phần.
        """
        du_lieu = self.giai_ma_json(noi_dung)
        return isinstance(du_lieu, list) and len(du_lieu) >= 2

    def danh_sach_tep(self) -> dict[Path, str]:
        """Mỗi trang một tệp; trang đầu cho biết tổng số trang.
        Trả về:
            Từ điển {tệp: địa chỉ}; chưa có trang đầu thì chỉ có trang đầu.
        """
        tep_dau = self.thu_muc / f"{self.ten_tep}_trang_001.json"
        so_trang = 1
        if self.tep_hop_le(tep_dau):
            so_trang = self.doc_json(tep_dau)[0].get("pages", 1)
        return {
            self.thu_muc / f"{self.ten_tep}_trang_{trang:03d}.json": self.dia_chi_trang(trang)
            for trang in range(1, so_trang + 1)
        }

    def doc_cac_trang(self) -> list[dict]:
        """Gộp phần bản ghi của mọi trang đã có.
        Trả về:
            Danh sách bản ghi của tất cả các trang.
        Ngoại lệ:
            NguonDuLieuError: khi không có trang nào hoặc trang sai cấu trúc.
        """
        cac_trang = sorted(self.thu_muc.glob(f"{self.ten_tep}_trang_*.json"))
        if not cac_trang:
            raise NguonDuLieuError(f"Không có tệp {self.ten_tep}_trang_*.json trong {self.thu_muc}")
        ban_ghi = []
        for tep in cac_trang:
            noi_dung = self.doc_json(tep)
            if not isinstance(noi_dung, list) or len(noi_dung) < 2:
                raise NguonDuLieuError(f"Tệp {tep} không đúng cấu trúc World Bank")
            ban_ghi.extend(noi_dung[1] or [])  # trang rỗng có phần bản ghi là null
        return ban_ghi

    @abstractmethod
    def lam_phang(self, ban_ghi: list[dict]) -> pd.DataFrame:
        """Biến các bản ghi JSON của bảng thành DataFrame.
        Tham số:
            ban_ghi: bản ghi của mọi trang.
        Trả về:
            DataFrame của bảng.
        Ngoại lệ:
            NguonDuLieuError: khi bản ghi thiếu trường.
        """

    def nap(self) -> pd.DataFrame:
        """Đọc mọi trang rồi làm phẳng theo cách của lớp con; chỉ đọc, không ghi tệp.
        Trả về:
            DataFrame của bảng.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp, tệp hỏng hoặc bản ghi thiếu trường.
        """
        return self.lam_phang(self.doc_cac_trang())


class NguonQuocGia(NguonWorldBank):
    """Danh mục quốc gia của World Bank: vùng và nhóm thu nhập của từng nước."""

    def __init__(self, thu_muc: Path, world_bank: dict) -> None:
        """Tạo nguồn danh mục quốc gia.
        Tham số:
            thu_muc: thư mục data/raw/world_bank.
            world_bank: mục nguon.world_bank của cấu hình.
        """
        super().__init__(thu_muc, world_bank, world_bank["ten_tep_quoc_gia"], "country")
        self.vung_tong_hop = world_bank["vung_tong_hop"]

    def lam_phang(self, ban_ghi: list[dict]) -> pd.DataFrame:
        """Lấy mã ISO3, vùng, nhóm thu nhập; bỏ các nhóm tổng hợp (không phải quốc gia).
        Tham số:
            ban_ghi: bản ghi danh mục quốc gia.
        Trả về:
            DataFrame có các cột ma_iso3, vung, nhom_thu_nhap.
        Ngoại lệ:
            NguonDuLieuError: khi bản ghi thiếu trường.
        """
        try:
            dong = [
                {
                    "ma_iso3": b["id"],
                    "vung": b["region"]["value"].strip(),
                    "nhom_thu_nhap": b["incomeLevel"]["value"],
                }
                for b in ban_ghi
            ]
        except (KeyError, TypeError) as loi:
            raise NguonDuLieuError(f"Danh mục quốc gia sai cấu trúc: thiếu trường {loi}")
        bang = pd.DataFrame(dong, columns=["ma_iso3", "vung", "nhom_thu_nhap"])
        # Vùng tổng hợp là nhóm nước (ví dụ Đông Á, Thế giới), không phải một quốc gia
        bang = bang[bang["vung"] != self.vung_tong_hop].reset_index(drop=True)
        nhat_ky.info("World Bank quốc gia: %d dòng sau khi bỏ nhóm tổng hợp", len(bang))
        return bang


class NguonDanSo(NguonWorldBank):
    """Dân số theo nước và năm của World Bank."""

    def __init__(self, thu_muc: Path, world_bank: dict) -> None:
        """Tạo nguồn dân số.

        Tham số:
            thu_muc: thư mục data/raw/world_bank.
            world_bank: mục nguon.world_bank của cấu hình.
        """
        chi_so = world_bank["chi_so_dan_so"]
        super().__init__(
            thu_muc,
            world_bank,
            chi_so,
            f"country/all/indicator/{chi_so}",
            f"&date={world_bank['nam_dan_so']}",
        )

    def lam_phang(self, ban_ghi: list[dict]) -> pd.DataFrame:
        """Lấy mã ISO3, năm, dân số; bỏ dòng không có mã ISO3 (nhóm nước, mã rỗng và trùng nhau).
        Tham số:
            ban_ghi: bản ghi dân số.
        Trả về:
            DataFrame có các cột ma_iso3, nam, dan_so.
        Ngoại lệ:
            NguonDuLieuError: khi bản ghi thiếu hoặc sai trường.
        """
        try:
            dong = [
                {"ma_iso3": b["countryiso3code"], "nam": int(b["date"]), "dan_so": b["value"]}
                for b in ban_ghi
            ]
        except (KeyError, TypeError, ValueError) as loi:
            raise NguonDuLieuError(f"Dân số sai cấu trúc: thiếu hoặc sai trường {loi}")
        bang = pd.DataFrame(dong, columns=["ma_iso3", "nam", "dan_so"])
        co_ma = bang["ma_iso3"] != ""
        nhat_ky.info(
            "World Bank dân số: %d dòng, bỏ %d dòng không có mã ISO3", len(bang), (~co_ma).sum()
        )
        return bang[co_ma].reset_index(drop=True)


class NguonBangMaComtrade(NguonApi):
    """Một bảng mã nước của Comtrade (Reporters.json hoặc partnerAreas.json)."""

    def __init__(self, tep: Path, url: str, cot_ma: str, cot_iso3: str, cot_ten: str) -> None:
        """Tạo nguồn bảng mã.
        Tham số:
            tep: đường dẫn tệp bảng mã trong data/external.
            url: địa chỉ tải tệp.
            cot_ma: tên trường mã số trong tệp (reporterCode hoặc PartnerCode).
            cot_iso3: tên trường mã ISO 3 chữ cái.
            cot_ten: tên trường tên nước.
        """
        super().__init__()
        self.tep = tep
        self.url = url
        self.cot_ma = cot_ma
        self.cot_iso3 = cot_iso3
        self.cot_ten = cot_ten

    def danh_sach_tep(self) -> dict[Path, str]:
        """Một tệp bảng mã và địa chỉ tải.
        Trả về:
            Từ điển {tệp: địa chỉ} chỉ có một phần tử.
        """
        return {self.tep: self.url}

    def noi_dung_hop_le(self, noi_dung: bytes) -> bool:
        """Nội dung là JSON có trường "results".
        Tham số:
            noi_dung: các byte máy chủ trả về cho bảng mã.
        Trả về:
            True nếu dùng được.
        """
        du_lieu = self.giai_ma_json(noi_dung)
        return isinstance(du_lieu, dict) and "results" in du_lieu

    def nap(self) -> pd.DataFrame:
        """Đọc bảng mã và đổi tên cột về dạng chung.
        Trả về:
            DataFrame có bốn cột: ma, ma_iso3, ten, la_nhom.
        Ngoại lệ:
            NguonDuLieuError: khi tệp không có, hỏng hoặc thiếu trường.
        """
        noi_dung = self.doc_json(self.tep)
        if not isinstance(noi_dung, dict) or "results" not in noi_dung:
            raise NguonDuLieuError(f"Tệp {self.tep} không có trường 'results'")
        bang = pd.DataFrame(noi_dung["results"])
        can_co = [self.cot_ma, self.cot_iso3, self.cot_ten, "isGroup"]
        self.kiem_cot(bang, can_co, self.tep)
        bang = bang[can_co].rename(
            columns={
                self.cot_ma: "ma",
                self.cot_iso3: "ma_iso3",
                self.cot_ten: "ten",
                "isGroup": "la_nhom",
            }
        )
        nhat_ky.info("Bảng mã %s: %d dòng", self.tep.name, len(bang))
        return bang


class BoNguonDuLieu:
    """Giữ đủ sáu nguồn API của dự án theo tên; tải bù tệp còn thiếu và ghi cách lấy dữ liệu.
    Quan hệ chứa: một bộ giữ nhiều NguonApi. Dùng ở cả giai đoạn tải (có khóa) lẫn khi đọc
    (bộ khóa rỗng, không gọi mạng).
    """

    def __init__(
        self, cac_nguon: dict[str, NguonApi], thu_muc_raw: Path, ten_bien_khoa: str
    ) -> None:
        """Tạo bộ nguồn.
        Tham số:
            cac_nguon: từ điển {tên nguồn: nguồn}.
            thu_muc_raw: thư mục data/raw, nơi ghi CACH_LAY_DU_LIEU.md.
            ten_bien_khoa: tên biến môi trường chứa khóa Comtrade, chỉ để ghi vào hướng dẫn.
        """
        self.cac_nguon = dict(cac_nguon)
        self.thu_muc_raw = thu_muc_raw
        self.ten_bien_khoa = ten_bien_khoa

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: CauHinh, bo_khoa: BoKhoaApi) -> BoNguonDuLieu:
        """Dựng sáu nguồn từ cau_hinh.yaml, các nguồn Comtrade dùng chung một bộ khóa.
        Tham số:
            cau_hinh: đối tượng CauHinh; dùng các mục "duong_dan", "nguon" và "du_lieu".
            bo_khoa: bộ khóa API cho Comtrade; khi chỉ đọc thì truyền bộ khóa rỗng.
        Trả về:
            Đối tượng BoNguonDuLieu với các tên nguồn: nuoc_bao_cao, doi_tac, quoc_gia, dan_so,
            comtrade_nhap, comtrade_xuat.
        Ngoại lệ:
            CauHinhError: khi cau_hinh.yaml thiếu khóa cần cho việc tải hoặc đọc.
        """
        try:
            nguon = cau_hinh["nguon"]
            bang_ma = nguon["bang_ma_comtrade"]
            du_lieu = cau_hinh["du_lieu"]
            cac_nguon: dict[str, NguonApi] = {}
            for ten in ("nuoc_bao_cao", "doi_tac"):
                muc = bang_ma[ten]
                cac_nguon[ten] = NguonBangMaComtrade(
                    cau_hinh.duong_dan("external") / muc["tep"],
                    f"{bang_ma['dia_chi_goc']}/{muc['tep']}",
                    muc["cot_ma"],
                    muc["cot_iso3"],
                    muc["cot_ten"],
                )
            thu_muc_wb = cau_hinh.duong_dan("world_bank")
            cac_nguon["quoc_gia"] = NguonQuocGia(thu_muc_wb, nguon["world_bank"])
            cac_nguon["dan_so"] = NguonDanSo(thu_muc_wb, nguon["world_bank"])
            loc_dong_gop = NguonComtrade.tao_loc_dong_gop(du_lieu)
            for ten, dong in (("comtrade_nhap", "M"), ("comtrade_xuat", "X")):
                cac_nguon[ten] = NguonComtrade(
                    cau_hinh.duong_dan("un_comtrade"),
                    nguon["un_comtrade"],
                    dong,
                    loc_dong_gop,
                    du_lieu["cot_comtrade"],
                    bo_khoa,
                )
            ten_bien = nguon["bien_moi_truong_khoa"]
        except KeyError as loi:
            raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}")
        return cls(cac_nguon, cau_hinh.duong_dan("raw"), ten_bien)

    def __getitem__(self, ten: str) -> NguonApi:
        """Lấy một nguồn theo tên, ví dụ bo["dan_so"].
        Tham số:
            ten: tên nguồn.
        Trả về:
            Nguồn có tên ấy.
        Ngoại lệ:
            NguonDuLieuError: khi không có nguồn tên ấy.
        """
        if ten not in self.cac_nguon:
            raise NguonDuLieuError(f"Không có nguồn tên {ten!r}; có {sorted(self.cac_nguon)}")
        return self.cac_nguon[ten]

    def __repr__(self) -> str:
        """Các nguồn trong bộ, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({list(self.cac_nguon.values())})"

    def dem_tep_co_san(self) -> int:
        """Đếm các tệp mà các nguồn khai báo và đã có trên đĩa.
        Trả về:
            Số tệp đã có.
        """
        return sum(
            tep.exists() for nguon in self.cac_nguon.values() for tep in nguon.danh_sach_tep()
        )

    def tai_het(self) -> None:
        """Bảo đảm có đủ dữ liệu thô; tệp đã có thì không tải lại và không ghi đè.
        Chạy lần hai không gọi mạng. CACH_LAY_DU_LIEU.md chỉ ghi lại khi vừa có tệp mới, để
        data/raw không đổi byte nào khi không tải gì.
        Ngoại lệ:
            ThieuKhoaApiError: khi còn tệp Comtrade phải tải mà chưa đặt khóa hoặc mọi khóa đều bị
                từ chối.
            TaiDuLieuError: khi đã thử tải mà vẫn còn tệp chưa có.
        """
        nhat_ky.info("Các nguồn cần tải: %r", self)
        so_tep_truoc = self.dem_tep_co_san()
        con_thieu = []
        for nguon in self.cac_nguon.values():
            con_thieu.extend(f"{tep.parent.name}/{tep.name}" for tep in nguon.dam_bao_du_lieu())
        so_tep_sau = self.dem_tep_co_san()
        nhat_ky.info(
            "Tệp trước khi tải: %d, sau khi tải: %d, còn thiếu: %d",
            so_tep_truoc,
            so_tep_sau,
            len(con_thieu),
        )
        if con_thieu:
            raise TaiDuLieuError(
                f"Còn {len(con_thieu)} tệp chưa tải được (ví dụ {', '.join(con_thieu[:3])}). "
                "Kiểm tra mạng và khóa API rồi chạy lại để tải tiếp; tệp đã có nhưng hỏng thì xóa "
                "tệp đó trước (chương trình không tự ghi đè dữ liệu thô)."
            )
        tep_md = self.thu_muc_raw / "CACH_LAY_DU_LIEU.md"
        if so_tep_sau != so_tep_truoc or not tep_md.exists():
            self.ghi_cach_lay_du_lieu()
            nhat_ky.info("Đã ghi %s", tep_md.name)

    def ghi_cach_lay_du_lieu(self) -> None:
        """Ghi data/raw/CACH_LAY_DU_LIEU.md: ngày lập, địa chỉ tải, kích thước, SHA-256 từng tệp.
        Mã SHA-256 giúp người chấm kiểm tra tệp tải lại có đúng là tệp nhóm đã dùng. Không ghi
        khóa API vào tệp.
        """
        thu_muc_du_lieu = self.thu_muc_raw.parent
        dong_md = [
            "# Cách lấy dữ liệu",
            "",
            (
                f"Lập ngày {time.strftime('%d/%m/%Y')}. Đặt biến môi trường {self.ten_bien_khoa} "
                "(khóa UN Comtrade) rồi chạy `python chay.py --giai-doan nap`; tệp nào chưa có sẽ "
                "được tải về, tệp đã có thì giữ nguyên."
            ),
            "",
            (
                "Dữ liệu UN Comtrade chỉ dùng nội bộ cho đồ án (Source: UN Comtrade); dữ liệu World "
                "Bank theo giấy phép CC BY 4.0. Khóa API của Comtrade gửi ở tiêu đề HTTP "
                "Ocp-Apim-Subscription-Key, không nằm trong địa chỉ và không được ghi vào tệp nào."
            ),
            "",
            (
                "Dòng chia nhỏ là cùng một giao dịch chia theo thủ tục hải quan, phương thức vận tải "
                "hoặc nước gửi hàng; các dòng này cộng lại bằng dòng gộp. Thư mục Comtrade nào có "
                "chi_dong_gop thì chỉ lấy dòng gộp, còn lại lấy đủ dòng (xem cau_hinh.yaml)."
            ),
            "",
            "Đường dẫn tệp tính từ thư mục data/.",
            "",
            "| Tệp | Địa chỉ tải | Kích thước (byte) | SHA-256 |",
            "|---|---|---|---|",
        ]
        cac_dong_tep = []
        for nguon in self.cac_nguon.values():
            for tep, url in nguon.danh_sach_tep().items():
                noi_dung = tep.read_bytes()
                ma_bam = hashlib.sha256(noi_dung).hexdigest()
                ten = tep.relative_to(thu_muc_du_lieu).as_posix()
                cac_dong_tep.append(f"| `{ten}` | `{url}` | {len(noi_dung)} | `{ma_bam}` |")
        dong_md.extend(sorted(cac_dong_tep))
        tep_md = self.thu_muc_raw / "CACH_LAY_DU_LIEU.md"
        tep_md.write_text("\n".join(dong_md) + "\n", encoding="utf-8")


class NguonCsv(NguonDuLieu):
    """Đọc bảng sự kiện chính sách (CSV), kiểm tra đủ cột và đổi các cột ngày sang kiểu ngày."""

    def __init__(
        self,
        tep: Path,
        cot_bat_buoc: list[str],
        cot_ngay: list[str],
        dinh_dang_ngay: str = "%Y-%m-%d",
    ) -> None:
        """Tạo nguồn CSV.
        Tham số:
            tep: đường dẫn tệp CSV, thường là data/external/moc_su_kien.csv.
            cot_bat_buoc: các cột phải có trong tệp.
            cot_ngay: các cột ngày; ô trống được hiểu là không có ngày (NaT).
            dinh_dang_ngay: định dạng ngày trong tệp, ví dụ "%Y-%m-%d".
        """
        super().__init__()
        self.tep = tep
        self.cot_bat_buoc = list(dict.fromkeys([*cot_bat_buoc, *cot_ngay]))
        self.cot_ngay = list(cot_ngay)
        self.dinh_dang_ngay = dinh_dang_ngay

    def nap(self) -> pd.DataFrame:
        """Đọc tệp CSV; chỉ đọc, không ghi tệp.
        Trả về:
            DataFrame giữ mọi cột của tệp; các cột ngày có kiểu datetime, ô trống là NaT.
        Ngoại lệ:
            NguonDuLieuError: khi không có tệp, tệp rỗng, thiếu cột hoặc có ngày sai định dạng
                (thông báo nêu tên tệp, cột và số dòng).
        """
        if not self.tep.is_file():
            raise NguonDuLieuError(f"Không tìm thấy tệp {self.tep}")
        try:
            bang = pd.read_csv(self.tep, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as loi:
            raise NguonDuLieuError(f"Tệp {self.tep} không đọc được: {loi}") from loi
        thieu = [cot for cot in self.cot_bat_buoc if cot not in bang.columns]
        if thieu:
            raise NguonDuLieuError(f"Tệp {self.tep} thiếu cột {thieu}")
        for cot in self.cot_ngay:
            chuoi = bang[cot].str.strip()
            ngay = pd.to_datetime(chuoi, format=self.dinh_dang_ngay, errors="coerce")
            sai = ngay.isna() & (chuoi != "")
            if sai.any():
                vi_tri = int(sai.to_numpy().argmax())
                raise NguonDuLieuError(
                    f"Tệp {self.tep}, cột {cot}, dòng {vi_tri + 2}: ngày {chuoi.iloc[vi_tri]!r} "
                    f"không đúng định dạng {self.dinh_dang_ngay}"
                )
            bang[cot] = ngay
        nhat_ky.info("Bảng sự kiện %s: %d dòng", self.tep.name, len(bang))
        return bang

    def __repr__(self) -> str:
        """Tên lớp và tên tệp, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({self.tep.name})"


class LichChinhSach:
    """Cho biết tháng thuộc giai đoạn nào và sự kiện nào đang có hiệu lực.
    Giai đoạn lấy từ mục giai_doan của cấu hình (không suy ra từ bảng sự kiện). Một sự kiện có
    hiệu lực trong tháng nếu khoảng [ngày bắt đầu, ngày kết thúc] chạm ít nhất một ngày của tháng;
    sự kiện không có ngày kết thúc được coi là còn hiệu lực đến hết dữ liệu.
    """

    COT = ("ma", "bat_dau", "ket_thuc", "nuoc", "ben")

    def __init__(
        self,
        giai_doan: dict[str, tuple[pd.Period, pd.Period]],
        su_kien: pd.DataFrame,
        nhan_chuyen_tiep: str = "chuyen_tiep",
        ben_nhap: str = "nhap",
        dau_noi: str = ";",
    ) -> None:
        """Tạo lịch từ các giai đoạn và bảng sự kiện đã chuẩn hóa tên cột.
        Tham số:
            giai_doan: {tên giai đoạn: (tháng đầu, tháng cuối)}, các khoảng không chồng nhau.
            su_kien: bảng có các cột ma, bat_dau, ket_thuc, nuoc, ben.
            nhan_chuyen_tiep: nhãn cho tháng nằm ngoài mọi giai đoạn.
            ben_nhap: giá trị cột ben của sự kiện phía nhập khẩu; sự kiện này chỉ gắn vào dòng có
                nước nhập khẩu trùng nuoc.
            dau_noi: ký tự nối nhiều mã sự kiện trong một ô.
        Ngoại lệ:
            CauHinhError: khi hai giai đoạn chồng nhau hoặc tháng đầu sau tháng cuối.
            NguonDuLieuError: khi bảng sự kiện thiếu cột, trùng mã, thiếu ngày bắt đầu hoặc
                ngày kết thúc trước ngày bắt đầu.
        """
        self.giai_doan = dict(sorted(giai_doan.items(), key=lambda muc: muc[1][0]))
        khoang = list(self.giai_doan.items())
        for ten, (dau, cuoi) in khoang:
            if dau > cuoi:
                raise CauHinhError(f"Giai đoạn {ten}: tháng đầu {dau} sau tháng cuối {cuoi}")
        for (ten_a, (_, cuoi_a)), (ten_b, (dau_b, _)) in pairwise(khoang):
            if dau_b <= cuoi_a:
                raise CauHinhError(f"Giai đoạn {ten_a} và {ten_b} chồng nhau")
        thieu = [cot for cot in self.COT if cot not in su_kien.columns]
        if thieu:
            raise NguonDuLieuError(f"Bảng sự kiện thiếu cột {thieu}")
        if su_kien["ma"].duplicated().any():
            trung = sorted(su_kien.loc[su_kien["ma"].duplicated(), "ma"].unique())
            raise NguonDuLieuError(f"Bảng sự kiện trùng mã {trung}")
        if su_kien["bat_dau"].isna().any():
            ma = su_kien.loc[su_kien["bat_dau"].isna(), "ma"].tolist()
            raise NguonDuLieuError(f"Sự kiện {ma} thiếu ngày bắt đầu")
        nguoc = su_kien["ket_thuc"].notna() & (su_kien["ket_thuc"] < su_kien["bat_dau"])
        if nguoc.any():
            raise NguonDuLieuError(
                f"Sự kiện {su_kien.loc[nguoc, 'ma'].tolist()} có ngày kết thúc trước ngày bắt đầu"
            )
        self.su_kien = su_kien[list(self.COT)].sort_values(["bat_dau", "ma"]).reset_index(drop=True)
        self.nhan_chuyen_tiep = nhan_chuyen_tiep
        self.ben_nhap = ben_nhap
        self.dau_noi = dau_noi

    @classmethod
    def tu_bang(
        cls,
        bang: pd.DataFrame,
        giai_doan: dict[str, list[str]],
        cot: dict[str, str],
        nhan_chuyen_tiep: str = "chuyen_tiep",
        ben_nhap: str = "nhap",
        dau_noi: str = ";",
    ) -> LichChinhSach:
        """Dựng lịch từ bảng sự kiện do NguonCsv đọc và các giai đoạn dạng chuỗi "YYYY-MM".
        Tham số:
            bang: bảng sự kiện, cột ngày đã là kiểu datetime.
            giai_doan: {tên: ["YYYY-MM", "YYYY-MM"]}, ví dụ lấy từ mục giai_doan của cấu hình.
            cot: {tên chuẩn: tên cột trong tệp} cho các khóa ma, bat_dau, ket_thuc, nuoc, ben.
            nhan_chuyen_tiep: nhãn cho tháng nằm ngoài mọi giai đoạn.
            ben_nhap: giá trị cột ben của sự kiện phía nhập khẩu.
            dau_noi: ký tự nối nhiều mã sự kiện trong một ô.
        Trả về:
            Đối tượng LichChinhSach.
        Ngoại lệ:
            CauHinhError: khi giai đoạn viết sai dạng, chồng nhau, hoặc cot thiếu khóa.
            NguonDuLieuError: khi bảng sự kiện thiếu cột hoặc sai logic ngày.
        """
        try:
            khoang = {
                ten: (pd.Period(dau, freq="M"), pd.Period(cuoi, freq="M"))
                for ten, (dau, cuoi) in giai_doan.items()
            }
        except (ValueError, TypeError) as loi:
            raise CauHinhError(f"Giai đoạn phải có dạng [\"YYYY-MM\", \"YYYY-MM\"]: {loi}") from loi
        try:
            doi_ten = {cot[ten]: ten for ten in cls.COT}
        except KeyError as loi:
            raise CauHinhError(f"Thiếu tên cột {loi} cho bảng sự kiện") from loi
        thieu = [ten_tep for ten_tep in doi_ten if ten_tep not in bang.columns]
        if thieu:
            raise NguonDuLieuError(f"Bảng sự kiện thiếu cột {thieu}")
        su_kien = bang[list(doi_ten)].rename(columns=doi_ten)
        return cls(khoang, su_kien, nhan_chuyen_tiep, ben_nhap, dau_noi)

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: CauHinh) -> LichChinhSach:
        """Đọc bảng sự kiện bằng NguonCsv theo mục su_kien rồi dựng lịch theo mục giai_doan.
        Tham số:
            cau_hinh: đối tượng CauHinh; dùng các mục "duong_dan", "su_kien" và "giai_doan".
        Trả về:
            Đối tượng LichChinhSach.
        Ngoại lệ:
            CauHinhError: khi cau_hinh.yaml thiếu khóa hoặc giai đoạn sai.
            NguonDuLieuError: khi tệp sự kiện thiếu, hỏng hoặc sai logic ngày.
        """
        try:
            muc = cau_hinh["su_kien"]
            cot = {ten: muc[f"cot_{ten}"] for ten in cls.COT}
            nguon = NguonCsv(
                cau_hinh.duong_dan("external") / muc["tep"],
                list(cot.values()),
                [cot["bat_dau"], cot["ket_thuc"]],
                muc["dinh_dang_ngay"],
            )
            giai_doan = {ten: cau_hinh["giai_doan"][ten] for ten in muc["giai_doan_chinh"]}
            tham_so = (muc["nhan_chuyen_tiep"], muc["ben_nhap"], muc["dau_noi"])
        except KeyError as loi:
            raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}") from loi
        return cls.tu_bang(nguon.nap(), giai_doan, cot, *tham_so)

    @staticmethod
    def chuyen_thang(gia_tri: str | int | pd.Period) -> pd.Period:
        """Đổi một kỳ về tháng: nhận pd.Period, "YYYY-MM", "YYYYMM" hoặc số YYYYMM (cột period).
        Tham số:
            gia_tri: kỳ cần đổi.
        Trả về:
            pd.Period tần suất tháng.
        Ngoại lệ:
            NguonDuLieuError: khi không đọc được kỳ.
        """
        if isinstance(gia_tri, pd.Period):
            return gia_tri.asfreq("M")
        chuoi = str(gia_tri).strip()
        if len(chuoi) == 6 and chuoi.isdigit():
            chuoi = f"{chuoi[:4]}-{chuoi[4:]}"
        try:
            return pd.Period(chuoi, freq="M")
        except (ValueError, TypeError) as loi:
            raise NguonDuLieuError(f"Kỳ {gia_tri!r} không đọc được thành tháng") from loi

    def __getitem__(self, thang: str | int | pd.Period) -> str:
        """Tên giai đoạn của một tháng, ví dụ lich["2024-03"] trả về "trong".
        Tham số:
            thang: kỳ dạng pd.Period, "YYYY-MM", "YYYYMM" hoặc số YYYYMM.
        Trả về:
            Tên giai đoạn, hoặc nhãn chuyển tiếp khi tháng nằm ngoài mọi giai đoạn.
        Ngoại lệ:
            NguonDuLieuError: khi không đọc được kỳ.
        """
        thang = self.chuyen_thang(thang)
        for ten, (dau, cuoi) in self.giai_doan.items():
            if dau <= thang <= cuoi:
                return ten
        return self.nhan_chuyen_tiep

    def __contains__(self, thang: object) -> bool:
        """Tháng có thuộc một giai đoạn (không phải chuyển tiếp) hay không, ví dụ "2023-07" in lich.
        Tham số:
            thang: kỳ cần hỏi; kỳ không đọc được thì trả về False.
        Trả về:
            True nếu tháng thuộc một giai đoạn.
        """
        try:
            return self[thang] != self.nhan_chuyen_tiep
        except NguonDuLieuError:
            return False

    def su_kien_hieu_luc(self, thang: str | int | pd.Period, nuoc_nhap: str = "") -> list[str]:
        """Mã các sự kiện có hiệu lực ít nhất một ngày trong tháng, theo thứ tự ngày bắt đầu.
        Tham số:
            thang: kỳ cần hỏi.
            nuoc_nhap: mã ISO3 nước nhập khẩu; sự kiện phía nhập khẩu (ben bằng ben_nhap) chỉ được
                tính khi nuoc của sự kiện trùng nước này.
        Trả về:
            Danh sách mã sự kiện, rỗng nếu không có.
        Ngoại lệ:
            NguonDuLieuError: khi không đọc được kỳ.
        """
        thang = self.chuyen_thang(thang)
        sk = self.su_kien
        trong_thang = (sk["bat_dau"] <= thang.end_time) & (
            sk["ket_thuc"].isna() | (sk["ket_thuc"] >= thang.start_time)
        )
        theo_nuoc = sk["ben"] == self.ben_nhap
        hop_le = trong_thang & (~theo_nuoc | (sk["nuoc"] == nuoc_nhap))
        return sk.loc[hop_le, "ma"].tolist()

    def gan_vao(
        self, bang: pd.DataFrame, cot_ky: str = "period", cot_nuoc_nhap: str = "ma_iso3_nuoc_nhap"
    ) -> pd.DataFrame:
        """Thêm cột giai_doan và su_kien_hieu_luc vào bản sao của bảng; không sửa bảng truyền vào.
        Tham số:
            bang: bảng đã hợp nhất (kết quả BoHopNhat.hop_nhat).
            cot_ky: cột kỳ dạng YYYYMM.
            cot_nuoc_nhap: cột mã ISO3 nước nhập khẩu.
        Trả về:
            Bảng mới cùng số dòng, thêm hai cột; ô su_kien_hieu_luc là các mã nối bằng dau_noi,
            chuỗi rỗng nếu không có sự kiện.
        Ngoại lệ:
            NguonDuLieuError: khi bảng thiếu cột hoặc có kỳ không đọc được.
        """
        thieu = [cot for cot in (cot_ky, cot_nuoc_nhap) if cot not in bang.columns]
        if thieu:
            raise NguonDuLieuError(f"Bảng hợp nhất thiếu cột {thieu} để gắn lịch chính sách")
        ket_qua = bang.copy()
        ky = ket_qua[cot_ky]
        ket_qua["giai_doan"] = ky.map({k: self[k] for k in ky.unique()})
        cap = list(zip(ky, ket_qua[cot_nuoc_nhap].fillna("").astype(str)))
        theo_cap = {c: self.dau_noi.join(self.su_kien_hieu_luc(*c)) for c in set(cap)}
        ket_qua["su_kien_hieu_luc"] = [theo_cap[c] for c in cap]
        nhat_ky.info(
            "Lịch chính sách: %d dòng, theo giai đoạn %s",
            len(ket_qua),
            ket_qua["giai_doan"].value_counts().to_dict(),
        )
        return ket_qua

    def __repr__(self) -> str:
        """Các giai đoạn và số sự kiện, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({list(self.giai_doan)}, {len(self.su_kien)} sự kiện)"


class BoHopNhat:
    """Ghép bảng Comtrade (nhập và xuất) với bảng mã nước và World Bank theo nước nhập khẩu.
    Chỉ đọc, không ghi tệp. Cột giai đoạn và sự kiện chính sách do lịch chính sách gắn thêm sau
    bước ghép.
    """

    def __init__(
        self,
        nguon_comtrade: list[NguonComtrade],
        bang_nuoc_bao_cao: NguonBangMaComtrade,
        bang_doi_tac: NguonBangMaComtrade,
        quoc_gia: NguonQuocGia,
        dan_so: NguonDanSo,
    ) -> None:
        """Tạo bộ hợp nhất.
        Tham số:
            nguon_comtrade: các nguồn Comtrade (nhập khẩu và xuất khẩu).
            bang_nuoc_bao_cao: nguồn bảng mã nước báo cáo.
            bang_doi_tac: nguồn bảng mã đối tác.
            quoc_gia: nguồn danh mục quốc gia World Bank.
            dan_so: nguồn dân số World Bank.
        """
        self.nguon_comtrade = list(nguon_comtrade)
        self.bang_nuoc_bao_cao = bang_nuoc_bao_cao
        self.bang_doi_tac = bang_doi_tac
        self.quoc_gia = quoc_gia
        self.dan_so = dan_so

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: CauHinh) -> BoHopNhat:
        """Dựng bộ hợp nhất từ cau_hinh.yaml (các nguồn chỉ để đọc, không cần khóa API).
        Tham số:
            cau_hinh: đối tượng CauHinh; đường dẫn dữ liệu tính từ thư mục gốc đã khai báo.
        Trả về:
            Đối tượng BoHopNhat.
        Ngoại lệ:
            CauHinhError: khi cau_hinh.yaml thiếu khóa cần cho việc đọc.
        """
        bo = BoNguonDuLieu.tu_cau_hinh(cau_hinh, BoKhoaApi([]))
        return cls(
            [bo["comtrade_nhap"], bo["comtrade_xuat"]],
            bo["nuoc_bao_cao"],
            bo["doi_tac"],
            bo["quoc_gia"],
            bo["dan_so"],
        )

    @staticmethod
    def ghep(
        trai: pd.DataFrame, phai: pd.DataFrame, khoa: list[str], ten_buoc: str
    ) -> pd.DataFrame:
        """Ghép trái theo khóa (nhiều dòng trái ứng với một dòng phải), ghi số dòng không khớp.
        Tham số:
            trai: bảng giữ nguyên số dòng.
            phai: bảng tra cứu, mỗi khóa một dòng.
            khoa: các cột khóa, có tên giống nhau ở hai bảng.
            ten_buoc: tên bước, để ghi nhật ký.
        Trả về:
            Bảng đã ghép, cùng số dòng với trai.
        Ngoại lệ:
            NguonDuLieuError: khi bảng tra cứu có khóa trùng (phép ghép sẽ làm nở số dòng).
        """
        try:
            ket_qua = trai.merge(phai, how="left", on=khoa, indicator=True, validate="many_to_one")
        except pd.errors.MergeError:
            raise NguonDuLieuError(
                f"Bước ghép {ten_buoc}: bảng tra cứu có khóa {khoa} bị trùng, "
                f"ghép sẽ làm số dòng tăng lên"
            )
        so_khong_khop = (ket_qua["_merge"] == "left_only").sum()
        nhat_ky.info(
            "Ghép %s: trái %d, phải %d, kết quả %d, không khớp %d",
            ten_buoc,
            len(trai),
            len(phai),
            len(ket_qua),
            so_khong_khop,
        )
        return ket_qua.drop(columns="_merge")

    def doc_bang_tra_cuu(self) -> list[pd.DataFrame]:
        """Đọc bốn bảng tra cứu và đặt tên cột theo vai trò khi ghép.
        Trả về:
            Danh sách [nước báo cáo, đối tác, quốc gia, dân số].
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp hoặc tệp hỏng.
        """
        bao_cao = (
            self.bang_nuoc_bao_cao.nap()
            .drop(columns="la_nhom")
            .rename(
                columns={
                    "ma": "reporterCode",
                    "ma_iso3": "ma_iso3_bao_cao",
                    "ten": "ten_nuoc_bao_cao",
                }
            )
        )
        doi_tac = self.bang_doi_tac.nap().rename(
            columns={
                "ma": "partnerCode",
                "ma_iso3": "ma_iso3_doi_tac",
                "ten": "ten_doi_tac",
                "la_nhom": "doi_tac_la_nhom",
            }
        )
        quoc_gia = self.quoc_gia.nap().rename(columns={"ma_iso3": "ma_iso3_nuoc_nhap"})
        # Năm của dân số ghép với cột refYear (năm của kỳ) trong dữ liệu Comtrade
        dan_so = self.dan_so.nap().rename(
            columns={"ma_iso3": "ma_iso3_nuoc_nhap", "nam": "refYear"}
        )
        return [bao_cao, doi_tac, quoc_gia, dan_so]

    def hop_nhat(self) -> pd.DataFrame:
        """Đọc các nguồn và ghép thành một bảng phẳng.
        Nước nhập khẩu là nước báo cáo với dòng nhập khẩu (flowCode "M") và là đối tác với dòng
        xuất khẩu ("X"); nhóm thu nhập, vùng và dân số luôn lấy của nước nhập khẩu.
        Trả về:
            DataFrame cùng số dòng với bảng Comtrade, thêm tên nước và mã ISO3 của nước báo cáo
            và đối tác, mã ISO3 của nước nhập khẩu và nước bán, nhóm thu nhập, vùng, dân số.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp, tệp hỏng hoặc bảng tra cứu có khóa trùng.
        """
        comtrade = pd.concat([nguon.nap() for nguon in self.nguon_comtrade], ignore_index=True)
        bao_cao, doi_tac, quoc_gia, dan_so = self.doc_bang_tra_cuu()

        bang = self.ghep(comtrade, bao_cao, ["reporterCode"], "nước báo cáo")
        bang = self.ghep(bang, doi_tac, ["partnerCode"], "đối tác")
        # Dòng nhập khẩu: nước báo cáo mua, đối tác bán; dòng xuất khẩu thì ngược lại
        la_nhap = bang["flowCode"] == "M"
        bang["ma_iso3_nuoc_nhap"] = np.where(
            la_nhap, bang["ma_iso3_bao_cao"], bang["ma_iso3_doi_tac"]
        )
        bang["ma_iso3_nuoc_ban"] = np.where(
            la_nhap, bang["ma_iso3_doi_tac"], bang["ma_iso3_bao_cao"]
        )
        bang = self.ghep(bang, quoc_gia, ["ma_iso3_nuoc_nhap"], "World Bank quốc gia")
        bang = self.ghep(bang, dan_so, ["ma_iso3_nuoc_nhap", "refYear"], "World Bank dân số")
        nhat_ky.info("Hợp nhất: %d dòng Comtrade vào, %d dòng ra", len(comtrade), len(bang))
        return bang


def tai_toan_bo(cau_hinh: CauHinh) -> None:
    """Tải bù dữ liệu thô còn thiếu: hai bảng mã Comtrade, World Bank, nhập khẩu và xuất khẩu.
    Hàm vỏ mỏng: đọc khóa từ biến môi trường rồi gọi BoNguonDuLieu.tai_het.
    Tham số:
        cau_hinh: đối tượng CauHinh; dùng các mục "duong_dan", "nguon" và "du_lieu".
    Ngoại lệ:
        CauHinhError: khi cau_hinh.yaml thiếu khóa cần cho việc tải.
        ThieuKhoaApiError: khi còn tệp Comtrade phải tải mà chưa đặt khóa hoặc mọi khóa đều bị
            từ chối.
        TaiDuLieuError: khi đã thử tải mà vẫn còn tệp chưa có.
    """
    try:
        ten_bien = cau_hinh["nguon"]["bien_moi_truong_khoa"]
    except KeyError as loi:
        raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}")
    bo_khoa = BoKhoaApi.tu_bien_moi_truong(ten_bien)
    nhat_ky.info("Giai đoạn nạp: %r", bo_khoa)
    BoNguonDuLieu.tu_cau_hinh(cau_hinh, bo_khoa).tai_het()


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nạp dữ liệu thô và hợp nhất thành một bảng; chỉ đọc, không tải và không ghi tệp.
    Tham số:
        duong_dan: thư mục gốc chứa data/raw và data/external (thường là thư mục gốc kho).
    Trả về:
        Bảng dữ liệu thô chưa làm sạch: mỗi dòng một bản ghi Comtrade (nhập và xuất, cả dòng gộp
        lẫn dòng chia nhỏ), kèm tên nước, mã ISO3, nhóm thu nhập, vùng và dân số của nước nhập
        khẩu, cùng cột giai_doan và su_kien_hieu_luc do LichChinhSach gắn thêm.
    Ngoại lệ:
        CauHinhError: khi cau_hinh.yaml thiếu hoặc sai.
        NguonDuLieuError: khi thiếu tệp, tệp hỏng hoặc thiếu cột (thông báo nêu tên tệp).
    """
    cau_hinh = CauHinh.tu_tep(DUONG_DAN_CAU_HINH, goc=Path(duong_dan))
    return LichChinhSach.tu_cau_hinh(cau_hinh).gan_vao(BoHopNhat.tu_cau_hinh(cau_hinh).hop_nhat())
