"""Lớp và hàm nạp dữ liệu."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path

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


def tao_loc_dong_gop(du_lieu: dict) -> str:
    """Phần địa chỉ chỉ lấy dòng gộp, ghép từ ba mã "tổng" trong mục du_lieu của cấu hình."""
    return (
        f"&customsCode={du_lieu['ma_thu_tuc_tong']}"
        f"&motCode={du_lieu['ma_van_tai_tong']}"
        f"&partner2Code={du_lieu['ma_nuoc_gui_tong']}"
    )


def giai_ma_json(noi_dung: bytes) -> object:
    """Giải mã nội dung JSON (UTF-8); trả về None nếu không hợp lệ."""
    try:
        return json.loads(noi_dung.decode("utf-8"))
    except ValueError:  # gồm cả JSON sai cú pháp lẫn lỗi giải mã UTF-8
        return None


def doc_json_neu_duoc(tep: Path) -> object:
    """Đọc một tệp JSON; trả về None nếu không có tệp hoặc tệp hỏng."""
    if not tep.exists():
        return None
    return giai_ma_json(tep.read_bytes())


def doc_json(tep: Path) -> object:
    """Đọc một tệp JSON, báo lỗi nêu tên tệp nếu không có hoặc hỏng.
    Ngoại lệ:
        NguonDuLieuError: khi tệp không có hoặc không phải JSON hợp lệ.
    """
    if not tep.exists():
        raise NguonDuLieuError(f"Không tìm thấy tệp {tep}")
    du_lieu = giai_ma_json(tep.read_bytes())
    if du_lieu is None:
        raise NguonDuLieuError(f"Tệp {tep} không phải JSON hợp lệ")
    return du_lieu


class NguonComtrade(NguonApi):
    """Các tệp JSON Comtrade của một phía (nhập hoặc xuất), mỗi tháng một tệp."""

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
        """Tạo nguồn Comtrade cho một phía.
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
        """Mỗi mục và mỗi kỳ một tệp.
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
        du_lieu = giai_ma_json(noi_dung)
        return isinstance(du_lieu, dict) and not du_lieu.get("error")

    def nap(self) -> pd.DataFrame:
        """Nối mọi tháng của mọi thư mục thành một bảng; chỉ đọc, không ghi tệp.
        Giữ nguyên mọi dòng, kể cả dòng chia nhỏ (việc chọn dòng gộp thuộc bước làm sạch). Thêm
        cột thu_muc_nguon ghi tên thư mục chứa tệp, để biết dòng đến từ nguồn nào.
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
                noi_dung = doc_json(tep)
                if not isinstance(noi_dung, dict) or "data" not in noi_dung:
                    raise NguonDuLieuError(f"Tệp {tep} không có trường 'data'")
                bang = pd.DataFrame(noi_dung["data"])
                thieu = [cot for cot in self.cot_bat_buoc if cot not in bang.columns]
                if len(bang) > 0 and thieu:
                    raise NguonDuLieuError(f"Tệp {tep} thiếu cột {thieu}")
                bang["thu_muc_nguon"] = muc["thu_muc"]
                cac_bang.append(bang)
            nhat_ky.info("Comtrade %s: %d tệp", muc["thu_muc"], len(tep_thang))
        ket_qua = pd.concat(cac_bang, ignore_index=True)
        nhat_ky.info("Comtrade %s: %d dòng từ %d tệp", self.dong, len(ket_qua), len(cac_bang))
        return ket_qua


class NguonWorldBank(NguonApi):
    """Danh mục quốc gia và dân số của World Bank, tải theo trang (không cần khóa API)."""

    def __init__(self, thu_muc: Path, world_bank: dict, bo_khoa: BoKhoaApi | None = None) -> None:
        """Tạo nguồn World Bank.
        Tham số:
            thu_muc: thư mục data/raw/world_bank.
            world_bank: mục nguon.world_bank của cấu hình.
            bo_khoa: các khóa API (World Bank không cần khóa, giữ cho thống nhất với lớp cha).
        """
        super().__init__(bo_khoa)
        self.thu_muc = thu_muc
        self.dia_chi_goc = world_bank["dia_chi_goc"]
        self.so_ban_ghi = world_bank["so_ban_ghi_moi_trang"]
        self.chi_so = world_bank["chi_so_dan_so"]
        self.nam_dan_so = world_bank["nam_dan_so"]
        self.ten_quoc_gia = world_bank["ten_tep_quoc_gia"]
        self.vung_tong_hop = world_bank["vung_tong_hop"]

    def dia_chi_trang(self, duong_dan_api: str, trang: int, tham_so: str = "") -> str:
        """Địa chỉ gọi API cho một trang kết quả.
        Tham số:
            duong_dan_api: phần đường dẫn sau địa chỉ gốc, ví dụ "country".
            trang: số trang.
            tham_so: tham số thêm, ví dụ "&date=2019:2026".
        Trả về:
            Địa chỉ đầy đủ.
        """
        return (
            f"{self.dia_chi_goc}/{duong_dan_api}"
            f"?format=json&per_page={self.so_ban_ghi}&page={trang}{tham_so}"
        )

    def noi_dung_hop_le(self, noi_dung: bytes) -> bool:
        """Nội dung có dạng World Bank: [thông tin trang, danh sách bản ghi].
        Tham số:
            noi_dung: các byte World Bank trả về cho một trang.
        Trả về:
            True nếu là JSON và có đủ hai phần.
        """
        du_lieu = giai_ma_json(noi_dung)
        return isinstance(du_lieu, list) and len(du_lieu) >= 2

    def danh_sach_tep(self) -> dict[Path, str]:
        """Mỗi bảng (danh mục quốc gia, dân số) có nhiều trang, mỗi trang một tệp.
        Trả về:
            Từ điển {tệp: địa chỉ}.
        """
        bang = [
            (self.ten_quoc_gia, "country", ""),
            (self.chi_so, f"country/all/indicator/{self.chi_so}", f"&date={self.nam_dan_so}"),
        ]
        ket_qua = {}
        for ten, duong_dan_api, tham_so in bang:
            # Trang đầu cho biết tổng số trang (trường "pages"); chưa có trang đầu thì tạm một trang
            tep_dau = self.thu_muc / f"{ten}_trang_001.json"
            so_trang = 1
            if self.tep_hop_le(tep_dau):
                so_trang = doc_json_neu_duoc(tep_dau)[0].get("pages", 1)
            for trang in range(1, so_trang + 1):
                tep = self.thu_muc / f"{ten}_trang_{trang:03d}.json"
                ket_qua[tep] = self.dia_chi_trang(duong_dan_api, trang, tham_so)
        return ket_qua

    def doc_cac_trang(self, mau_ten: str) -> list[dict]:
        """Gộp phần bản ghi của mọi trang khớp mẫu tên.
        Tham số:
            mau_ten: mẫu tên tệp, ví dụ "quoc_gia_trang_*.json".
        Trả về:
            Danh sách bản ghi của tất cả các trang.
        Ngoại lệ:
            NguonDuLieuError: khi không có trang nào hoặc trang sai cấu trúc.
        """
        cac_trang = sorted(self.thu_muc.glob(mau_ten))
        if not cac_trang:
            raise NguonDuLieuError(f"Không có tệp {mau_ten} trong {self.thu_muc}")
        ban_ghi = []
        for tep in cac_trang:
            noi_dung = doc_json(tep)
            if not isinstance(noi_dung, list) or len(noi_dung) < 2:
                raise NguonDuLieuError(f"Tệp {tep} không đúng cấu trúc World Bank")
            ban_ghi.extend(noi_dung[1])
        return ban_ghi

    def nap_quoc_gia(self) -> pd.DataFrame:
        """Làm phẳng danh mục quốc gia, bỏ các nhóm tổng hợp.
        Trả về:
            DataFrame có các cột ma_iso3, vung, nhom_thu_nhap.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp hoặc bản ghi sai cấu trúc.
        """
        try:
            dong = [
                {
                    "ma_iso3": b["id"],
                    "vung": b["region"]["value"].strip(),
                    "nhom_thu_nhap": b["incomeLevel"]["value"],
                }
                for b in self.doc_cac_trang(f"{self.ten_quoc_gia}_trang_*.json")
            ]
        except (KeyError, TypeError) as loi:
            raise NguonDuLieuError(f"Danh mục quốc gia sai cấu trúc: thiếu trường {loi}")
        bang = pd.DataFrame(dong)
        # Vùng tổng hợp là nhóm nước (ví dụ Đông Á, Thế giới), không phải một quốc gia
        bang = bang[bang["vung"] != self.vung_tong_hop].reset_index(drop=True)
        nhat_ky.info("World Bank quốc gia: %d dòng sau khi bỏ nhóm tổng hợp", len(bang))
        return bang

    def nap_dan_so(self) -> pd.DataFrame:
        """Làm phẳng dân số theo nước và năm, bỏ dòng không có mã ISO3.
        Trả về:
            DataFrame có các cột ma_iso3, nam, dan_so.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp hoặc bản ghi sai cấu trúc.
        """
        try:
            dong = [
                {"ma_iso3": b["countryiso3code"], "nam": int(b["date"]), "dan_so": b["value"]}
                for b in self.doc_cac_trang(f"{self.chi_so}_trang_*.json")
            ]
        except (KeyError, TypeError, ValueError) as loi:
            raise NguonDuLieuError(f"Dân số sai cấu trúc: thiếu hoặc sai trường {loi}")
        bang = pd.DataFrame(dong)
        # Các nhóm nước (không phải quốc gia) có mã ISO3 rỗng và trùng nhau nên bỏ
        co_ma = bang["ma_iso3"] != ""
        nhat_ky.info(
            "World Bank dân số: %d dòng, bỏ %d dòng không có mã ISO3",
            len(bang),
            int((~co_ma).sum()),
        )
        return bang[co_ma].reset_index(drop=True)

    def nap(self) -> pd.DataFrame:
        """Đọc danh mục quốc gia (bảng chính của nguồn này).
        Trả về:
            DataFrame như nap_quoc_gia.
        """
        return self.nap_quoc_gia()


class NguonBangMaComtrade(NguonApi):
    """Một bảng mã nước của Comtrade (Reporters.json hoặc partnerAreas.json)."""

    def __init__(
        self,
        tep: Path,
        url: str,
        cot_ma: str,
        cot_iso3: str,
        cot_ten: str,
        bo_khoa: BoKhoaApi | None = None,
    ) -> None:
        """Tạo nguồn bảng mã.
        Tham số:
            tep: đường dẫn tệp bảng mã trong data/external.
            url: địa chỉ tải tệp.
            cot_ma: tên trường mã số trong tệp (reporterCode hoặc PartnerCode).
            cot_iso3: tên trường mã ISO 3 chữ cái.
            cot_ten: tên trường tên nước.
            bo_khoa: các khóa API (bảng mã không cần khóa, giữ cho thống nhất với lớp cha).
        """
        super().__init__(bo_khoa)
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
        du_lieu = giai_ma_json(noi_dung)
        return isinstance(du_lieu, dict) and "results" in du_lieu

    def nap(self) -> pd.DataFrame:
        """Đọc bảng mã.
        Trả về:
            DataFrame có bốn cột: ma, ma_iso3, ten, la_nhom.
        Ngoại lệ:
            NguonDuLieuError: khi tệp không có, hỏng hoặc thiếu trường.
        """
        bang = pd.DataFrame(doc_json(self.tep).get("results", []))
        can_co = [self.cot_ma, self.cot_iso3, self.cot_ten, "isGroup"]
        thieu = [cot for cot in can_co if cot not in bang.columns]
        if thieu:
            raise NguonDuLieuError(f"Tệp {self.tep} thiếu trường {thieu}")
        bang = bang[can_co]
        bang.columns = ["ma", "ma_iso3", "ten", "la_nhom"]
        nhat_ky.info("Bảng mã %s: %d dòng", self.tep.name, len(bang))
        return bang


class NguonCsv(NguonDuLieu):
    """Đọc bảng sự kiện CSV."""


class LichChinhSach:
    """Cho biết tháng thuộc giai đoạn nào và sự kiện nào đang có hiệu lực."""


class BoHopNhat:
    """Ghép bảng Comtrade (nhập và xuất) với bảng mã nước và World Bank theo nước nhập khẩu.
    Chỉ đọc, không ghi tệp. Cột giai đoạn và sự kiện chính sách do lịch chính sách gắn thêm sau\n    bước ghép.
    """

    def __init__(
        self,
        nguon_comtrade: list[NguonComtrade],
        bang_nuoc_bao_cao: NguonBangMaComtrade,
        bang_doi_tac: NguonBangMaComtrade,
        world_bank: NguonWorldBank,
    ) -> None:
        """Tạo bộ hợp nhất.
        Tham số:
            nguon_comtrade: các nguồn Comtrade (nhập khẩu và xuất khẩu).
            bang_nuoc_bao_cao: nguồn bảng mã nước báo cáo.
            bang_doi_tac: nguồn bảng mã đối tác.
            world_bank: nguồn World Bank.
        """
        self.nguon_comtrade = nguon_comtrade
        self.bang_nuoc_bao_cao = bang_nuoc_bao_cao
        self.bang_doi_tac = bang_doi_tac
        self.world_bank = world_bank
        self.so_dong_cuoi = 0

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
        bang_nuoc, bang_doi_tac, world_bank, nhap_khau, xuat_khau = tao_cac_nguon(
            cau_hinh, BoKhoaApi([])
        )
        return cls([nhap_khau, xuat_khau], bang_nuoc, bang_doi_tac, world_bank)

    def __len__(self) -> int:
        """Số dòng của bảng hợp nhất lần gần nhất (0 nếu chưa hợp nhất)."""
        return self.so_dong_cuoi

    @staticmethod
    def ghep(
        trai: pd.DataFrame, phai: pd.DataFrame, khoa: list[str], ten_buoc: str
    ) -> pd.DataFrame:
        """Ghép trái theo khóa, kiểm số dòng không đổi và ghi nhật ký số dòng không khớp.
        Tham số:
            trai: bảng giữ nguyên số dòng.
            phai: bảng tra cứu, mỗi khóa một dòng.
            khoa: các cột khóa, có tên giống nhau ở hai bảng.
            ten_buoc: tên bước, để ghi nhật ký.
        Trả về:
            Bảng đã ghép, cùng số dòng với trai.
        Ngoại lệ:
            NguonDuLieuError: khi số dòng đổi sau khi ghép (bảng tra cứu có khóa trùng).
        """
        ket_qua = trai.merge(phai, how="left", on=khoa, indicator=True)
        if len(ket_qua) != len(trai):
            raise NguonDuLieuError(
                f"Bước {ten_buoc}: số dòng đổi từ {len(trai)} thành {len(ket_qua)} "
                f"(bảng tra cứu có khóa {khoa} bị trùng)"
            )
        so_khong_khop = int((ket_qua["_merge"] == "left_only").sum())
        nhat_ky.info(
            "Ghép %s: trái %d, phải %d, kết quả %d, không khớp %d",
            ten_buoc,
            len(trai),
            len(phai),
            len(ket_qua),
            so_khong_khop,
        )
        return ket_qua.drop(columns="_merge")

    def hop_nhat(self) -> pd.DataFrame:
        """Đọc các nguồn và ghép thành một bảng phẳng.
        Nước nhập khẩu là nước báo cáo với dòng nhập khẩu (flowCode "M") và là đối tác với dòng
        xuất khẩu ("X"); nhóm thu nhập, vùng và dân số luôn lấy của nước nhập khẩu.
        Trả về:
            DataFrame cùng số dòng với bảng Comtrade, thêm tên nước và mã ISO3 của nước báo cáo
            và đối tác, mã ISO3 của nước nhập khẩu và nước bán, nhóm thu nhập, vùng, dân số.
        Ngoại lệ:
            NguonDuLieuError: khi thiếu tệp, tệp hỏng hoặc một bước ghép làm đổi số dòng.
        """
        comtrade = pd.concat([nguon.nap() for nguon in self.nguon_comtrade], ignore_index=True)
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
        quoc_gia = self.world_bank.nap_quoc_gia().rename(columns={"ma_iso3": "ma_iso3_nuoc_nhap"})
        # Năm của dân số ghép với cột refYear (năm của kỳ) trong dữ liệu Comtrade
        dan_so = self.world_bank.nap_dan_so().rename(
            columns={"ma_iso3": "ma_iso3_nuoc_nhap", "nam": "refYear"}
        )

        bang = self.ghep(comtrade, bao_cao, ["reporterCode"], "nước báo cáo")
        bang = self.ghep(bang, doi_tac, ["partnerCode"], "đối tác")
        # Dòng nhập khẩu: nước báo cáo mua, đối tác bán; dòng xuất khẩu thì ngược lại
        cac_dong = list(zip(bang["flowCode"], bang["ma_iso3_bao_cao"], bang["ma_iso3_doi_tac"]))
        bang["ma_iso3_nuoc_nhap"] = [bc if dong == "M" else dt for dong, bc, dt in cac_dong]
        bang["ma_iso3_nuoc_ban"] = [dt if dong == "M" else bc for dong, bc, dt in cac_dong]
        bang = self.ghep(bang, quoc_gia, ["ma_iso3_nuoc_nhap"], "World Bank quốc gia")
        bang = self.ghep(bang, dan_so, ["ma_iso3_nuoc_nhap", "refYear"], "World Bank dân số")
        self.so_dong_cuoi = len(bang)
        nhat_ky.info("Hợp nhất: %d dòng Comtrade vào, %d dòng ra", len(comtrade), len(bang))
        return bang


def tao_cac_nguon(cau_hinh: CauHinh, bo_khoa: BoKhoaApi) -> list[NguonApi]:
    """Dựng năm nguồn từ cau_hinh.yaml, dùng chung một bộ khóa.
    Thứ tự trả về: bảng mã nước báo cáo, bảng mã đối tác, World Bank, Comtrade nhập, Comtrade xuất.
    Tham số:
        cau_hinh: đối tượng CauHinh; dùng các mục "duong_dan", "nguon" và "du_lieu".
        bo_khoa: bộ khóa API dùng chung cho mọi nguồn.
    Ngoại lệ:
        CauHinhError: khi cau_hinh.yaml thiếu khóa cần cho việc tải hoặc đọc.
    """
    try:
        nguon = cau_hinh["nguon"]
        bang_ma = nguon["bang_ma_comtrade"]
        du_lieu = cau_hinh["du_lieu"]
        loc_dong_gop = tao_loc_dong_gop(du_lieu)
        cac_nguon: list[NguonApi] = [
            NguonBangMaComtrade(
                cau_hinh.duong_dan("external") / muc["tep"],
                f"{bang_ma['dia_chi_goc']}/{muc['tep']}",
                muc["cot_ma"],
                muc["cot_iso3"],
                muc["cot_ten"],
                bo_khoa,
            )
            for muc in (bang_ma["nuoc_bao_cao"], bang_ma["doi_tac"])
        ]
        cac_nguon.append(
            NguonWorldBank(cau_hinh.duong_dan("world_bank"), nguon["world_bank"], bo_khoa)
        )
        thu_muc = cau_hinh.duong_dan("un_comtrade")
        for dong in ("M", "X"):
            cac_nguon.append(
                NguonComtrade(
                    thu_muc,
                    nguon["un_comtrade"],
                    dong,
                    loc_dong_gop,
                    du_lieu["cot_comtrade"],
                    bo_khoa,
                )
            )
    except KeyError as loi:
        raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}")
    return cac_nguon


def dem_tep_co_san(cac_nguon: list[NguonApi]) -> int:
    """Đếm các tệp mà các nguồn khai báo và đã có trên đĩa."""
    return sum(tep.exists() for nguon in cac_nguon for tep in nguon.danh_sach_tep())


def ghi_cach_lay_du_lieu(cau_hinh: CauHinh, cac_nguon: list[NguonApi]) -> None:
    """Ghi data/raw/CACH_LAY_DU_LIEU.md: ngày lập, địa chỉ tải, kích thước và SHA-256 từng tệp.
    Mã SHA-256 giúp người chấm kiểm tra tệp tải lại có đúng là tệp nhóm đã dùng. Không ghi khóa
    API vào tệp.
    """
    thu_muc_du_lieu = cau_hinh.duong_dan("raw").parent
    dong_md = [
        "# Cách lấy dữ liệu",
        "",
        f"Lập ngày {time.strftime('%d/%m/%Y')}. Đặt biến môi trường "
        f"{cau_hinh['nguon']['bien_moi_truong_khoa']} (khóa UN Comtrade) rồi chạy "
        "`python chay.py --giai-doan nap`; tệp nào chưa có sẽ được tải về, tệp đã có thì giữ "
        "nguyên.",
        "",
        "Dữ liệu UN Comtrade chỉ dùng nội bộ cho đồ án (Source: UN Comtrade); dữ liệu World "
        "Bank theo giấy phép CC BY 4.0. Khóa API của Comtrade gửi ở tiêu đề HTTP "
        "Ocp-Apim-Subscription-Key, không nằm trong địa chỉ và không được ghi vào tệp nào.",
        "",
        "Dòng chia nhỏ là cùng một giao dịch chia theo thủ tục hải quan, phương thức vận tải "
        "hoặc nước gửi hàng; các dòng này cộng lại bằng dòng gộp. Thư mục Comtrade nào có "
        "chi_dong_gop thì chỉ lấy dòng gộp, còn lại lấy đủ dòng (xem cau_hinh.yaml).",
        "",
        "Đường dẫn tệp tính từ thư mục data/.",
        "",
        "| Tệp | Địa chỉ tải | Kích thước (byte) | SHA-256 |",
        "|---|---|---|---|",
    ]
    cac_dong_tep = []
    for nguon in cac_nguon:
        for tep, url in nguon.danh_sach_tep().items():
            noi_dung = tep.read_bytes()
            ma_bam = hashlib.sha256(noi_dung).hexdigest()
            ten = tep.relative_to(thu_muc_du_lieu).as_posix()
            cac_dong_tep.append(f"| `{ten}` | `{url}` | {len(noi_dung)} | `{ma_bam}` |")
    dong_md.extend(sorted(cac_dong_tep))
    tep_md = cau_hinh.duong_dan("raw") / "CACH_LAY_DU_LIEU.md"
    tep_md.write_text("\n".join(dong_md) + "\n", encoding="utf-8")


def tai_toan_bo(cau_hinh: CauHinh) -> None:
    """Bảo đảm có đủ dữ liệu thô: hai bảng mã Comtrade, World Bank, nhập khẩu và xuất khẩu.
    Tệp đã có thì không tải lại và không ghi đè, nên chạy lần hai không gọi mạng.
    CACH_LAY_DU_LIEU.md chỉ ghi lại khi vừa có tệp mới, để data/raw không đổi byte nào khi
    không tải gì.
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
    cac_nguon = tao_cac_nguon(cau_hinh, bo_khoa)
    nhat_ky.info("Các nguồn cần tải: %r", cac_nguon)
    so_tep_truoc = dem_tep_co_san(cac_nguon)
    con_thieu = []
    for nguon in cac_nguon:
        con_thieu.extend(f"{tep.parent.name}/{tep.name}" for tep in nguon.dam_bao_du_lieu())
    so_tep_sau = dem_tep_co_san(cac_nguon)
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

    tep_md = cau_hinh.duong_dan("raw") / "CACH_LAY_DU_LIEU.md"
    if so_tep_sau != so_tep_truoc or not tep_md.exists():
        ghi_cach_lay_du_lieu(cau_hinh, cac_nguon)
        nhat_ky.info("Đã ghi %s", tep_md.name)


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nạp dữ liệu thô và hợp nhất thành một bảng; chỉ đọc, không tải và không ghi tệp.
    Tham số:
        duong_dan: thư mục gốc chứa data/raw và data/external (thường là thư mục gốc kho).
    Trả về:
        Bảng dữ liệu thô chưa làm sạch: mỗi dòng một bản ghi Comtrade (nhập và xuất, cả dòng gộp
        lẫn dòng chia nhỏ), kèm tên nước, mã ISO3, nhóm thu nhập, vùng và dân số của nước nhập
        khẩu.
    Ngoại lệ:
        CauHinhError: khi cau_hinh.yaml thiếu hoặc sai.
        NguonDuLieuError: khi thiếu tệp, tệp hỏng hoặc thiếu cột (thông báo nêu tên tệp).
    """
    cau_hinh = CauHinh.tu_tep(DUONG_DAN_CAU_HINH, goc=Path(duong_dan))
    return BoHopNhat.tu_cau_hinh(cau_hinh).hop_nhat()
