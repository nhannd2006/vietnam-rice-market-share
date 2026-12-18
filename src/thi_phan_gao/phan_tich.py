"""Lop va ham tong hop, tra loi cau hoi nghien cuu."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import (
    CauHinhError,
    CoMauQuaNhoError,
    DuLieuKhongHopLeError,
    ThieuCotError,
    kiem_tra_bang,
)

TRIEU = 1_000_000
PHAN_TRAM = 100
DUONG_DAN_CAU_HINH = Path(__file__).resolve().parents[2] / "cau_hinh.yaml"
nhat_ky = logging.getLogger(__name__)


# ======================================================================
# KHOI: ThiTruongNhapKhau | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): __len__, __getitem__ (loc giai doan), @property thi_phan_viet_nam
# ======================================================================
class ThiTruongNhapKhau:
    """Số liệu nhập khẩu gạo của một nước theo tháng và theo nguồn cung.

    Chỉ giữ các tháng nước đó có báo cáo: tháng thiếu không được điền 0.
    """

    COT_THANG = "period"
    COT_NGUON = "nguon_cung"
    COT_GIA_TRI = "primaryValue"
    COT_BAT_BUOC = (COT_THANG, COT_NGUON, COT_GIA_TRI)

    def __init__(self, ma_iso3: str, bang: pd.DataFrame, ma_viet_nam: str) -> None:
        """Khởi tạo thị trường nhập khẩu của một quốc gia.

        Tham so:
            ma_iso3: Mã ISO-3 của nước nhập khẩu.
            bang: Các dòng dữ liệu của nước đó, có đủ cột ``period``, ``nguon_cung``,
                ``primaryValue``.
            ma_viet_nam: Giá trị của ``nguon_cung`` ứng với Việt Nam.

        Ngoai le:
            ThieuCotError: Khi ``bang`` thiếu ít nhất một cột bắt buộc.
            DuLieuKhongHopLeError: Khi cột ``period`` chứa giá trị không đổi sang ngày tháng được.
        """
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"ThiTruongNhapKhau({ma_iso3}): thiếu cột {thieu}")
        self.ma_iso3 = ma_iso3
        self.ma_viet_nam = ma_viet_nam
        co_bao_cao = bang[list(self.COT_BAT_BUOC)].dropna(subset=[self.COT_GIA_TRI]).copy()
        if pd.api.types.is_numeric_dtype(co_bao_cao[self.COT_THANG]):
            # to_datetime hiểu số 202101 là nano giây tính từ 1970, sai mà không báo
            raise DuLieuKhongHopLeError(
                f"ThiTruongNhapKhau({ma_iso3}): cột {self.COT_THANG} là số, cần kiểu ngày"
            )
        if not pd.api.types.is_datetime64_any_dtype(co_bao_cao[self.COT_THANG]):
            try:
                co_bao_cao[self.COT_THANG] = pd.to_datetime(co_bao_cao[self.COT_THANG])
            except (ValueError, TypeError) as loi:
                raise DuLieuKhongHopLeError(
                    f"ThiTruongNhapKhau({ma_iso3}): cột {self.COT_THANG} không hợp lệ"
                ) from loi
        if co_bao_cao[self.COT_THANG].isna().any():
            raise DuLieuKhongHopLeError(
                f"ThiTruongNhapKhau({ma_iso3}): cột {self.COT_THANG} có giá trị thiếu"
            )
        self._bang = co_bao_cao.reset_index(drop=True)

    @classmethod
    def tach_theo_nuoc(
        cls,
        bang: pd.DataFrame,
        ma_viet_nam: str,
        cot_nuoc: str = "ma_iso3_nuoc_nhap",
        cot_trong_mau: str = "nuoc_trong_mau",
    ) -> dict[str, "ThiTruongNhapKhau"]:
        """Tách bảng sau làm sạch thành một đối tượng thị trường cho mỗi nước trong mẫu.

        Tham so:
            bang: Bảng sau làm sạch, có cột nước nhập và cột cờ ``nuoc_trong_mau``.
            ma_viet_nam: Giá trị của ``nguon_cung`` ứng với Việt Nam.
            cot_nuoc: Tên cột mã ISO-3 của nước nhập khẩu.
            cot_trong_mau: Tên cột cờ đánh dấu nước thuộc mẫu phân tích.

        Tra ve:
            Từ điển ánh xạ mã ISO-3 sang ``ThiTruongNhapKhau`` (chỉ gồm nước có cờ True).

        Ngoai le:
            ThieuCotError: Khi thiếu cột nước nhập hoặc cột cờ.
        """
        thieu = [cot for cot in (cot_nuoc, cot_trong_mau) if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"ThiTruongNhapKhau.tach_theo_nuoc: thiếu cột {thieu}")
        trong_mau = bang[bang[cot_trong_mau].eq(True)]
        return {ma: cls(ma, nhom, ma_viet_nam) for ma, nhom in trong_mau.groupby(cot_nuoc)}

    def __len__(self) -> int:
        """Số tháng nước này có báo cáo nhập khẩu."""
        return int(self._bang[self.COT_THANG].nunique())

    def __repr__(self) -> str:
        """Chuỗi biểu diễn gồm tên lớp, mã nước, số tháng, tổng nhập và thị phần Việt Nam."""
        return (
            f"{type(self).__name__}({self.ma_iso3!r}, so_thang={len(self)}, "
            f"tong_nhap={self.tong_nhap:,.0f}, thi_phan_viet_nam={self.thi_phan_viet_nam:.4f})"
        )

    def __getitem__(self, khoang: slice) -> "ThiTruongNhapKhau":
        """Lọc dữ liệu theo khoảng tháng dạng ``tm["2021-01":"2023-06"]`` (gồm cả hai đầu).

        Tham so:
            khoang: Lát cắt có hai đầu là chuỗi ``"YYYY-MM"``; bỏ trống đầu nào thì không
                chặn đầu đó.

        Tra ve:
            Đối tượng ``ThiTruongNhapKhau`` mới chỉ chứa các tháng nằm trong khoảng.

        Ngoai le:
            DuLieuKhongHopLeError: Khi ``khoang`` không phải lát cắt (``slice``).
        """
        if not isinstance(khoang, slice):
            raise DuLieuKhongHopLeError(
                "ThiTruongNhapKhau chỉ nhận lát cắt theo tháng, ví dụ tm['2021-01':'2021-12']"
            )
        thang = self._bang[self.COT_THANG].dt.to_period("M")
        # Tạo mặt nạ boolean mặc định True rồi thu hẹp theo mốc đầu và mốc cuối
        giu = pd.Series(True, index=self._bang.index)
        if khoang.start is not None:
            giu = giu & (thang >= pd.Period(khoang.start, "M"))
        if khoang.stop is not None:
            giu = giu & (thang <= pd.Period(khoang.stop, "M"))
        return ThiTruongNhapKhau(self.ma_iso3, self._bang[giu], self.ma_viet_nam)

    @property
    def tong_nhap(self) -> float:
        """Tổng giá trị nhập khẩu từ mọi nguồn cung (USD)."""
        return float(self._bang[self.COT_GIA_TRI].sum())

    @property
    def nhap_tu_viet_nam(self) -> float:
        """Tổng giá trị nhập khẩu từ Việt Nam (USD)."""
        tu_vn = self._bang[self.COT_NGUON].eq(self.ma_viet_nam)
        return float(self._bang.loc[tu_vn, self.COT_GIA_TRI].sum())

    @property
    def thi_phan_viet_nam(self) -> float:
        """Thị phần Việt Nam theo giá trị (0 đến 1); trả ``NaN`` khi không có nhập khẩu."""
        if self.tong_nhap <= 0:
            return float("nan")
        return self.nhap_tu_viet_nam / self.tong_nhap

    @property
    def trung_binh_thang(self) -> float:
        """Giá trị nhập khẩu trung bình mỗi tháng có báo cáo (USD); ``NaN`` nếu 0 tháng."""
        so_thang = len(self)
        return self.tong_nhap / so_thang if so_thang else float("nan")

    @property
    def trung_binh_thang_viet_nam(self) -> float:
        """Giá trị nhập từ Việt Nam trung bình mỗi tháng có báo cáo (USD); ``NaN`` nếu 0 tháng."""
        so_thang = len(self)
        return self.nhap_tu_viet_nam / so_thang if so_thang else float("nan")

    def gia_tri_theo_nguon(self) -> pd.Series:
        """Tổng giá trị nhập khẩu (USD) theo từng nguồn cung, sắp giảm dần."""
        return (
            self._bang.groupby(self.COT_NGUON)[self.COT_GIA_TRI]
            .sum()
            .sort_values(ascending=False)
        )


# ======================================================================
# KHOI: NhomThiTruong | Phu trach: Phong | Viec: V18
# Can co (muc 10.2): quan he chua nhieu ThiTruongNhapKhau; __len__; phat sinh CoMauQuaNhoError
# ======================================================================
class NhomThiTruong:
    """Một nhóm nước nhập khẩu, tính thị phần Việt Nam của cả nhóm theo từng giai đoạn."""

    def __init__(
        self,
        ten: str,
        cac_thi_truong: Iterable[ThiTruongNhapKhau],
        so_nuoc_toi_thieu: int,
    ) -> None:
        """Tạo nhóm từ các thị trường của V15.

        Tham so:
            ten: Tên nhóm, ví dụ ``"phu_thuoc_nhieu"``.
            cac_thi_truong: Các đối tượng ``ThiTruongNhapKhau`` thuộc nhóm.
            so_nuoc_toi_thieu: Số nước tối thiểu của nhóm.

        Ngoai le:
            DuLieuKhongHopLeError: Khi hai thị trường trong nhóm trùng mã nước.
        """
        self.ten = ten
        self.so_nuoc_toi_thieu = int(so_nuoc_toi_thieu)
        self._thi_truong: dict[str, ThiTruongNhapKhau] = {}
        for tm in cac_thi_truong:
            if tm.ma_iso3 in self._thi_truong:
                raise DuLieuKhongHopLeError(f"Nhóm {ten}: nước {tm.ma_iso3} có hai lần")
            self._thi_truong[tm.ma_iso3] = tm

    def __len__(self) -> int:
        """Số nước trong nhóm."""
        return len(self._thi_truong)

    def __contains__(self, ma_iso3: object) -> bool:
        """Nước có trong nhóm hay không, ví dụ ``"PHL" in nhom``."""
        return ma_iso3 in self._thi_truong

    def __repr__(self) -> str:
        """Tên nhóm, số nước và cờ mẫu nhỏ, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({self.ten!r}, {len(self)} nước, du_mau={self.du_mau})"

    @property
    def ma_nuoc(self) -> list[str]:
        """Mã ISO-3 các nước trong nhóm, sắp theo bảng chữ cái."""
        return sorted(self._thi_truong)

    @property
    def du_mau(self) -> bool:
        """True khi nhóm có từ ``so_nuoc_toi_thieu`` nước trở lên."""
        return len(self) >= self.so_nuoc_toi_thieu

    def kiem_co_mau(self) -> None:
        """Báo lỗi khi nhóm có ít nước hơn số nước tối thiểu.

        Ngoai le:
            CoMauQuaNhoError: Khi số nước nhỏ hơn ``so_nuoc_toi_thieu``.
        """
        if not self.du_mau:
            raise CoMauQuaNhoError(
                f"Nhóm {self.ten} có {len(self)} nước, dưới mức tối thiểu "
                f"{self.so_nuoc_toi_thieu}"
            )

    def thi_phan(self, tu: str, den: str) -> float:
        """Thị phần Việt Nam của cả nhóm trong một khoảng tháng (0 đến 1).

        Tham so:
            tu: Tháng đầu, dạng ``"YYYY-MM"``.
            den: Tháng cuối, dạng ``"YYYY-MM"``.

        Tra ve:
            Thị phần cộng gộp; ``NaN`` khi nhóm rỗng hoặc không có nhập khẩu trong khoảng.
        """
        if not self._thi_truong:
            return float("nan")
        try:
            return PhanTichThiPhanGao.thi_phan_chung(self._thi_truong, tu, den)
        except DuLieuKhongHopLeError:
            # Tổng nhập bằng 0: trả NaN
            return float("nan")

    def dong_ket_qua(
        self, giai_doan: Mapping[str, Sequence[str]], moc: str = "truoc"
    ) -> dict[str, object]:
        """Một dòng của bảng theo nhóm: thị phần mỗi giai đoạn và chênh lệch so với giai đoạn mốc.

        Tham so:
            giai_doan: Tên giai đoạn sang cặp ``(thang_dau, thang_cuoi)``, như mục giai_doan.
            moc: Giai đoạn dùng làm mốc so sánh (mặc định ``"truoc"``).

        Tra ve:
            Từ điển gồm ``nhom``, ``so_nuoc``, ``co_mau_nho``, ``thi_phan_<giai đoạn>`` (%) và
            ``<giai đoạn>_tru_<moc>_diem`` (điểm phần trăm) cho mọi giai đoạn khác mốc.

        Ngoai le:
            DuLieuKhongHopLeError: Khi ``giai_doan`` không có giai đoạn mốc.
        """
        if moc not in giai_doan:
            raise DuLieuKhongHopLeError(f"Nhóm {self.ten}: không có giai đoạn mốc {moc!r}")
        dong: dict[str, object] = {
            "nhom": self.ten,
            "so_nuoc": len(self),
            "co_mau_nho": not self.du_mau,
        }
        thi_phan = {
            ten: self.thi_phan(dau, cuoi) * PHAN_TRAM for ten, (dau, cuoi) in giai_doan.items()
        }
        for ten, gia_tri in thi_phan.items():
            dong[f"thi_phan_{ten}"] = gia_tri
        for ten, gia_tri in thi_phan.items():
            if ten != moc:
                dong[f"{ten}_tru_{moc}_diem"] = gia_tri - thi_phan[moc]
        return dong


class CuongDoNhapKhau:
    """Cường độ nhập khẩu gạo bình quân đầu người và các thị trường còn dư địa.
    Cường độ bằng giá trị nhập khẩu gạo mã 1006 cả năm chia dân số (USD mỗi người). Kết quả chỉ mô
    tả: điểm trung chuyển không tách được phần tái xuất, mã HS 6 số không tách được loại gạo.
    """

    KG_MOI_TAN = 1000
    COT_BAT_BUOC = (
        "period",
        "ma_iso3_nuoc_nhap",
        "ten_nuoc_nhap",
        "nhom_thu_nhap",
        "dan_so",
        "nguon_cung",
        "primaryValue",
        "kl_dung",
        "don_gia_hop_le",
        "la_nuoc_xuat_khau_chinh",
    )
    COT_CAN_GIA_TRI = ("period", "ma_iso3_nuoc_nhap", "primaryValue", "dan_so")
    KHOA_THAM_SO = (
        "nam",
        "nhap_khau_toi_thieu_trieu_usd",
        "so_thang_toi_thieu_trong_nam",
        "phan_vi_cuong_do_cao",
        "thi_phan_thap_phan_tram",
        "diem_trung_chuyen",
        "ranh_gioi_phan_khuc_gia_usd_tan",
    )
    COT_KET_QUA = (
        "ma_iso3_nuoc_nhap",
        "ten_nuoc_nhap",
        "nhom_thu_nhap",
        "so_thang",
        "nhap_trieu_usd",
        "dan_so",
        "usd_moi_nguoi",
        "thi_phan_truoc",
        "thi_phan_sau",
        "don_gia_nhap_usd_tan",
        "phan_khuc_gia",
        "la_diem_trung_chuyen",
        "cuong_do_cao",
        "thi_truong_tiem_nang",
    )

    def __init__(
        self,
        bang: pd.DataFrame,
        tham_so: dict,
        ma_viet_nam: str,
        nuoc_loai: list[str],
        giai_doan: dict[str, list[str]],
    ) -> None:
        """Tính bảng cường độ từ bảng sạch; không sửa bảng truyền vào.
        Tham số:
            bang: bảng do lam_sach trả về (mọi nước nhập, mọi tháng).
            tham_so: mục cuong_do của cấu hình.
            ma_viet_nam: giá trị cột nguon_cung ứng với Việt Nam.
            nuoc_loai: các thị trường truyền thống mà câu hỏi đã loại ra.
            giai_doan: mục giai_doan của cấu hình, cần hai khóa truoc và sau.
        Ngoại lệ:
            BangRongError: khi bảng rỗng.
            ThieuCotError: khi thiếu cột trong COT_BAT_BUOC.
            CotToanThieuError: khi một cột trong COT_CAN_GIA_TRI không có giá trị nào.
            DuLieuKhongHopLeError: khi cột period là số thay vì ngày.
            CauHinhError: khi tham_so hoặc giai_doan thiếu khóa.
        """
        kiem_tra_bang(bang, self.COT_BAT_BUOC, self.COT_CAN_GIA_TRI, type(self).__name__)
        thieu = [khoa for khoa in self.KHOA_THAM_SO if khoa not in tham_so]
        thieu += [ten for ten in ("truoc", "sau") if ten not in giai_doan]
        if thieu:
            raise CauHinhError(f"{type(self).__name__}: cấu hình thiếu khóa {thieu}")
        self.tham_so = dict(tham_so)
        self.ma_viet_nam = ma_viet_nam
        self.nuoc_loai = list(nuoc_loai)
        self.giai_doan = dict(giai_doan)
        # Dòng trống của tháng không báo cáo (primaryValue thiếu) không được tính là có số liệu
        self._bang = bang.loc[~bang["primaryValue"].isna(), list(self.COT_BAT_BUOC)]
        self._bang_cuong_do = self.tinh_bang()

    @classmethod
    def tu_cau_hinh(cls, bang: pd.DataFrame, cau_hinh: CauHinh) -> CuongDoNhapKhau:
        """Dựng đối tượng từ các mục cuong_do, du_lieu và giai_doan của cau_hinh.yaml.
        Tham số:
            bang: bảng do lam_sach trả về.
            cau_hinh: đối tượng CauHinh.
        Trả về:
            Đối tượng CuongDoNhapKhau.
        Ngoại lệ:
            CauHinhError: khi cau_hinh.yaml thiếu khóa cần dùng.
            DuLieuKhongHopLeError: khi bảng rỗng, thiếu cột hoặc cột cần dùng toàn thiếu.
        """
        try:
            ma_viet_nam = cau_hinh["du_lieu"]["ma_iso3_viet_nam"]
            nuoc_loai = cau_hinh["du_lieu"]["thi_truong_truyen_thong"]
        except KeyError as loi:
            raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}")
        return cls(bang, cau_hinh["cuong_do"], ma_viet_nam, nuoc_loai, cau_hinh["giai_doan"])

    @staticmethod
    def phan_khuc_gia(don_gia: pd.Series, ranh_gioi: list[float]) -> pd.Series:
        """Xếp đơn giá nhập (USD/tấn) vào ba phân khúc thấp, trung bình, cao.
        Tham số:
            don_gia: đơn giá nhập của từng nước, có thể có ô thiếu.
            ranh_gioi: hai ranh giới tăng dần; đơn giá bằng ranh giới thuộc phân khúc trên.
        Trả về:
            Series nhãn "thấp", "trung bình", "cao"; "không rõ" khi không có đơn giá.
        """
        duoi, tren = ranh_gioi
        tu_muc_duoi = np.where(don_gia < tren, "trung bình", "cao")
        nhan = np.where(don_gia < duoi, "thấp", tu_muc_duoi)
        # So sánh với ô thiếu luôn cho False nên phải xét riêng, nếu không ô thiếu thành "cao"
        nhan = np.where(don_gia.isna(), "không rõ", nhan)
        return pd.Series(nhan, index=don_gia.index)

    def thi_phan_theo_nuoc(self, ten_giai_doan: str) -> pd.DataFrame:
        """Thị phần Việt Nam theo giá trị của từng nước nhập trong một giai đoạn.
        Tham số:
            ten_giai_doan: một khóa của mục giai_doan, ví dụ "truoc" hoặc "sau".
        Trả về:
            Bảng hai cột ma_iso3_nuoc_nhap và thi_phan_<tên> (phần trăm), gồm các nước có báo cáo.
        Ngoại lệ:
            CauHinhError: khi không có giai đoạn tên ấy.
        """
        if ten_giai_doan not in self.giai_doan:
            raise CauHinhError(f"Không có giai đoạn {ten_giai_doan!r} trong mục giai_doan")
        dau, cuoi = self.giai_doan[ten_giai_doan]
        # period luôn là ngày đầu tháng nên cả hai đầu khoảng đều lấy ngày 01
        trong_ky = self._bang[self._bang["period"].between(f"{dau}-01", f"{cuoi}-01")]
        la_viet_nam = trong_ky["nguon_cung"] == self.ma_viet_nam
        tu_viet_nam = np.where(la_viet_nam, trong_ky["primaryValue"], 0.0)
        nhom = trong_ky.assign(tu_viet_nam=tu_viet_nam)
        nhom = nhom.groupby("ma_iso3_nuoc_nhap", as_index=False)
        ket_qua = nhom.agg(tong=("primaryValue", "sum"), viet_nam=("tu_viet_nam", "sum"))
        cot = f"thi_phan_{ten_giai_doan}"
        ket_qua[cot] = PHAN_TRAM * ket_qua["viet_nam"] / ket_qua["tong"]
        return ket_qua[["ma_iso3_nuoc_nhap", cot]]

    def don_gia_theo_nuoc(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Đơn giá nhập của từng nước, chỉ tính trên các dòng có đơn giá hợp lệ.
        Tham số:
            bang: các dòng cần tính, có cột primaryValue, kl_dung và don_gia_hop_le.
        Trả về:
            Bảng hai cột ma_iso3_nuoc_nhap và don_gia_nhap_usd_tan.
        """
        # isin([True]) bỏ cả đơn giá ngoại lai lẫn ô trống
        hop_le = bang[bang["don_gia_hop_le"].isin([True])]
        nhom = hop_le.groupby("ma_iso3_nuoc_nhap", as_index=False)
        tong = nhom[["primaryValue", "kl_dung"]].sum()
        tong["don_gia_nhap_usd_tan"] = tong["primaryValue"] / tong["kl_dung"] * self.KG_MOI_TAN
        return tong[["ma_iso3_nuoc_nhap", "don_gia_nhap_usd_tan"]]

    def tinh_nguong(self, bang: pd.DataFrame) -> float:
        """Phân vị phan_vi_cuong_do_cao của cột usd_moi_nguoi.
        Tham số:
            bang: bảng các nước đủ điều kiện.
        Trả về:
            Ngưỡng cường độ cao (USD mỗi người); NaN khi bảng không có nước nào.
        """
        return float(bang["usd_moi_nguoi"].quantile(self.tham_so["phan_vi_cuong_do_cao"]))

    def tinh_bang(self) -> pd.DataFrame:
        """Tính bảng cường độ của các nước đủ điều kiện xét trong năm cấu hình.
        Loại nước xuất khẩu chính và thị trường truyền thống; yêu cầu đủ số tháng báo cáo, giá trị
        nhập từ mức tối thiểu và có dân số.
        Trả về:
            Mỗi nước một dòng, các cột COT_KET_QUA, sắp theo usd_moi_nguoi giảm dần.
        """
        nam = self.tham_so["nam"]
        loai = self._bang["la_nuoc_xuat_khau_chinh"].isin([True])
        loai = loai | self._bang["ma_iso3_nuoc_nhap"].isin(self.nuoc_loai)
        try:
            trong_nam = self._bang["period"].between(f"{nam}-01-01", f"{nam}-12-01")
        except TypeError:
            # period dạng số (202401) không so được với chuỗi ngày: báo bằng lỗi của nhóm
            raise DuLieuKhongHopLeError(
                f"{type(self).__name__}: cột period phải là ngày, không phải số"
            )
        x = self._bang[trong_nam & ~loai]
        bang = x.groupby("ma_iso3_nuoc_nhap", as_index=False).agg(
            ten_nuoc_nhap=("ten_nuoc_nhap", "first"),
            nhom_thu_nhap=("nhom_thu_nhap", "first"),
            so_thang=("period", "nunique"),
            nhap_usd=("primaryValue", "sum"),
            dan_so=("dan_so", "first"),
        )
        bang["nhap_trieu_usd"] = bang["nhap_usd"] / TRIEU
        du_dieu_kien = (
            (bang["so_thang"] >= self.tham_so["so_thang_toi_thieu_trong_nam"])
            & (bang["nhap_trieu_usd"] >= self.tham_so["nhap_khau_toi_thieu_trieu_usd"])
            & ~bang["dan_so"].isna()
        )
        bang = bang[du_dieu_kien]
        bang = bang.assign(usd_moi_nguoi=bang["nhap_usd"] / bang["dan_so"])
        cac_phan = (
            self.thi_phan_theo_nuoc("truoc"),
            self.thi_phan_theo_nuoc("sau"),
            self.don_gia_theo_nuoc(x),
        )
        for phan in cac_phan:
            bang = bang.merge(phan, how="left", on="ma_iso3_nuoc_nhap", validate="one_to_one")
        bang["phan_khuc_gia"] = self.phan_khuc_gia(
            bang["don_gia_nhap_usd_tan"], self.tham_so["ranh_gioi_phan_khuc_gia_usd_tan"]
        )
        trung_chuyen = self.tham_so["diem_trung_chuyen"]
        bang["la_diem_trung_chuyen"] = bang["ma_iso3_nuoc_nhap"].isin(trung_chuyen)
        bang["cuong_do_cao"] = bang["usd_moi_nguoi"] >= self.tinh_nguong(bang)
        # Nước không có số liệu giai đoạn sau có thị phần NaN nên không được chọn
        thi_phan_thap = bang["thi_phan_sau"] < self.tham_so["thi_phan_thap_phan_tram"]
        bang["thi_truong_tiem_nang"] = bang["cuong_do_cao"] & thi_phan_thap
        bang = bang.sort_values("usd_moi_nguoi", ascending=False)
        return bang[list(self.COT_KET_QUA)].reset_index(drop=True)

    @property
    def bang_cuong_do(self) -> pd.DataFrame:
        """Bảng cường độ của các nước đủ điều kiện xét.
        Trả về:
            Bản sao của bảng do tinh_bang tính.
        """
        return self._bang_cuong_do.copy()

    @property
    def nguong(self) -> float:
        """Ngưỡng cường độ cao đang dùng.
        Trả về:
            USD mỗi người; NaN khi không có nước nào đủ điều kiện.
        """
        return self.tinh_nguong(self._bang_cuong_do)

    @property
    def thi_truong_tiem_nang(self) -> pd.DataFrame:
        """Các nước cường độ cao mà thị phần Việt Nam giai đoạn sau còn dưới ngưỡng.
        Trả về:
            Phần của bang_cuong_do, giữ thứ tự cường độ giảm dần.
        """
        bang = self._bang_cuong_do
        return bang[bang["thi_truong_tiem_nang"]].reset_index(drop=True)

    def __len__(self) -> int:
        """Số nước đủ điều kiện xét cường độ."""
        return len(self._bang_cuong_do)

    def __repr__(self) -> str:
        """Năm xét, số nước, ngưỡng và số thị trường tiềm năng, dùng khi ghi nhật ký."""
        return (
            f"{type(self).__name__}(năm {self.tham_so['nam']}, {len(self)} nước, "
            f"ngưỡng {self.nguong:.2f}, {len(self.thi_truong_tiem_nang)} thị trường tiềm năng)"
        )

    def theo_nhom_thu_nhap(self) -> pd.DataFrame:
        """Đếm nước và giá trị nhập của thị trường tiềm năng theo nhóm thu nhập.
        Trả về:
            Mỗi nhóm một dòng: nhom_thu_nhap, so_nuoc_xet, so_nuoc_tiem_nang,
            nhap_tiem_nang_trieu_usd.
        """
        bang = self._bang_cuong_do
        nhap = np.where(bang["thi_truong_tiem_nang"], bang["nhap_trieu_usd"], 0.0)
        # dropna=False: nước không có nhóm thu nhập vẫn được đếm
        nhom = bang.assign(nhap_tiem_nang=nhap)
        nhom = nhom.groupby("nhom_thu_nhap", as_index=False, dropna=False)
        return nhom.agg(
            so_nuoc_xet=("ma_iso3_nuoc_nhap", "size"),
            so_nuoc_tiem_nang=("thi_truong_tiem_nang", "sum"),
            nhap_tiem_nang_trieu_usd=("nhap_tiem_nang", "sum"),
        )

    def do_nhay(
        self,
        cac_phan_vi: list[float],
        cac_thi_phan_thap: list[float],
        cac_muc_nhap: list[float],
    ) -> pd.DataFrame:
        """Đếm mỗi nước là thị trường tiềm năng ở bao nhiêu tổ hợp tham số.
        Tham số:
            cac_phan_vi: các giá trị thử của phan_vi_cuong_do_cao.
            cac_thi_phan_thap: các giá trị thử của thi_phan_thap_phan_tram.
            cac_muc_nhap: các giá trị thử của nhap_khau_toi_thieu_trieu_usd.
        Trả về:
            Bảng ma_iso3_nuoc_nhap, so_lan, ty_le (so_lan chia số tổ hợp), so_lan giảm dần.
        Ngoại lệ:
            CauHinhError: khi một danh sách không có giá trị nào.
        """
        so_to_hop = len(cac_phan_vi) * len(cac_thi_phan_thap) * len(cac_muc_nhap)
        if so_to_hop == 0:
            raise CauHinhError("do_nhay: mỗi danh sách tham số cần ít nhất một giá trị")
        so_lan: dict[str, int] = {}
        for phan_vi in cac_phan_vi:
            for thi_phan in cac_thi_phan_thap:
                for muc_nhap in cac_muc_nhap:
                    tham_so = dict(self.tham_so)
                    tham_so["phan_vi_cuong_do_cao"] = phan_vi
                    tham_so["thi_phan_thap_phan_tram"] = thi_phan
                    tham_so["nhap_khau_toi_thieu_trieu_usd"] = muc_nhap
                    thu = CuongDoNhapKhau(
                        self._bang, tham_so, self.ma_viet_nam, self.nuoc_loai, self.giai_doan
                    )
                    for ma in thu.thi_truong_tiem_nang["ma_iso3_nuoc_nhap"]:
                        so_lan[ma] = so_lan.get(ma, 0) + 1
        ket_qua = pd.DataFrame(
            {"ma_iso3_nuoc_nhap": list(so_lan), "so_lan": list(so_lan.values())}
        )
        ket_qua["ty_le"] = ket_qua["so_lan"] / so_to_hop
        ket_qua = ket_qua.sort_values(["so_lan", "ma_iso3_nuoc_nhap"], ascending=[False, True])
        return ket_qua.reset_index(drop=True)


# ======================================================================
# KHOI: PhanTichThiPhanGao | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): @staticmethod phan_ra vector hoa bang NumPy
# ======================================================================
class PhanTichThiPhanGao:
    """Tổng hợp, phân rã và trả lời câu hỏi (khối của Huyền, V15).

    Phong bổ sung ``tong_hop`` và ``tra_loi_cau_hoi`` vào chính lớp này.
    """

    # ----- Huyền (V15): thị phần chung và phân rã mức tăng -----

    @staticmethod
    def thi_phan_chung(
        thi_truong: Mapping[str, ThiTruongNhapKhau],
        tu: str,
        den: str,
        bo: Sequence[str] = (),
    ) -> float:
        """Tính thị phần chung của Việt Nam trong một giai đoạn, cộng gộp theo giá trị.

        Tham so:
            thi_truong: Từ điển ánh xạ mã ISO-3 sang ``ThiTruongNhapKhau``.
            tu: Tháng bắt đầu giai đoạn, dạng ``"YYYY-MM"``.
            den: Tháng kết thúc giai đoạn, dạng ``"YYYY-MM"``.
            bo: Danh sách mã ISO-3 cần loại trừ (ví dụ bỏ Philippines).

        Tra ve:
            Thị phần chung từ 0 đến 1 của các nước còn lại.

        Ngoai le:
            DuLieuKhongHopLeError: Khi tổng nhập khẩu của các nước còn lại không dương.
        """
        con_lai = [tm[tu:den] for ma, tm in thi_truong.items() if ma not in bo]
        tong = sum(tm.tong_nhap for tm in con_lai)
        if tong <= 0:
            raise DuLieuKhongHopLeError(f"Không có nhập khẩu nào trong giai đoạn {tu} đến {den}")
        return sum(tm.nhap_tu_viet_nam for tm in con_lai) / tong

    @staticmethod
    def phan_giu_lai(
        thi_truong: Mapping[str, ThiTruongNhapKhau],
        giai_doan: Mapping[str, tuple[str, str]],
        muc_tang_toi_thieu: float,
        bo: Sequence[str] = (),
    ) -> dict[str, float]:
        """Tính phần mức tăng còn giữ lại sau nới lỏng: ``(sau - truoc) / (trong - truoc)``.

        Tỷ lệ chỉ có nghĩa khi mức tăng đạt ít nhất ``muc_tang_toi_thieu`` điểm phần trăm;
        ngược lại ``ti_le`` là ``NaN``.

        Tham so:
            thi_truong: Từ điển ánh xạ mã ISO-3 sang ``ThiTruongNhapKhau``.
            giai_doan: Từ điển có đủ ba khóa ``truoc``, ``trong``, ``sau``; mỗi giá trị là
                cặp ``(thang_dau, thang_cuoi)`` dạng ``"YYYY-MM"``.
            muc_tang_toi_thieu: Ngưỡng mức tăng tối thiểu (điểm phần trăm) để tính tỷ lệ.
            bo: Danh sách mã ISO-3 cần loại trừ.

        Tra ve:
            Từ điển gồm ``thi_phan_truoc``, ``thi_phan_trong``, ``thi_phan_sau`` (%),
            ``muc_tang_diem``, ``con_lai_diem`` (điểm %) và ``ti_le`` (có thể ``NaN``).

        Ngoai le:
            DuLieuKhongHopLeError: Khi thiếu khóa giai đoạn hoặc giai đoạn không có nhập khẩu.
        """
        thieu = [ten for ten in ("truoc", "trong", "sau") if ten not in giai_doan]
        if thieu:
            raise DuLieuKhongHopLeError(f"phan_giu_lai: thiếu giai đoạn {thieu}")

        thi_phan: dict[str, float] = {}
        for ten in ("truoc", "trong", "sau"):
            tu, den = giai_doan[ten]
            ty_le = PhanTichThiPhanGao.thi_phan_chung(thi_truong, tu, den, bo=bo)
            thi_phan[ten] = ty_le * PHAN_TRAM

        muc_tang = thi_phan["trong"] - thi_phan["truoc"]
        con_lai = thi_phan["sau"] - thi_phan["truoc"]
        return {
            "thi_phan_truoc": thi_phan["truoc"],
            "thi_phan_trong": thi_phan["trong"],
            "thi_phan_sau": thi_phan["sau"],
            "muc_tang_diem": muc_tang,
            "con_lai_diem": con_lai,
            "ti_le": con_lai / muc_tang if muc_tang >= muc_tang_toi_thieu else float("nan"),
        }

    @staticmethod
    def _mang_so(*cac_mang: Sequence[float]) -> list[np.ndarray]:
        """Chuẩn hóa các dãy số thành mảng NumPy 1 chiều cùng độ dài, kiểu thực.

        Ngoai le:
            DuLieuKhongHopLeError: Khi có mảng không phải 1 chiều hoặc khác độ dài.
        """
        mang = [np.asarray(m, dtype=float) for m in cac_mang]
        if any(m.ndim != 1 or m.shape != mang[0].shape for m in mang):
            raise DuLieuKhongHopLeError("phan_ra cần bốn mảng một chiều cùng độ dài")
        return mang

    @staticmethod
    def _ty_so(tu_so: np.ndarray, mau_so: np.ndarray) -> np.ndarray:
        """Chia từng phần tử; vị trí có mẫu số không dương trả về 0.0 thay vì chia cho 0."""
        ket_qua = np.zeros_like(tu_so, dtype=float)
        hop_le = mau_so > 0
        ket_qua[hop_le] = tu_so[hop_le] / mau_so[hop_le]
        return ket_qua

    @staticmethod
    def phan_ra(
        vn_truoc: Sequence[float],
        tong_truoc: Sequence[float],
        vn_sau: Sequence[float],
        tong_sau: Sequence[float],
    ) -> dict[str, float]:
        """Phân rã mức thay đổi thị phần chung thành ba thành phần (điểm phần trăm).

        Công thức: ``dS = sum(w0 * ds) + sum(dw * s0) + sum(dw * ds)``, tương ứng hiệu ứng
        trong từng nước, hiệu ứng cơ cấu và hiệu ứng tương tác.

        Tham so:
            vn_truoc: Giá trị nhập từ Việt Nam của từng nước ở giai đoạn trước.
            tong_truoc: Tổng giá trị nhập của từng nước ở giai đoạn trước.
            vn_sau: Giá trị nhập từ Việt Nam của từng nước ở giai đoạn sau.
            tong_sau: Tổng giá trị nhập của từng nước ở giai đoạn sau.

        Tra ve:
            Từ điển gồm ``thi_phan_truoc``, ``thi_phan_sau`` (%), ``trong_tung_nuoc``,
            ``co_cau``, ``tuong_tac`` và ``tong`` (điểm %).

        Ngoai le:
            DuLieuKhongHopLeError: Khi bốn mảng không cùng độ dài, không phải 1 chiều,
                hoặc tổng nhập khẩu của một giai đoạn không dương.
        """
        vn0, t0, vn1, t1 = PhanTichThiPhanGao._mang_so(vn_truoc, tong_truoc, vn_sau, tong_sau)
        if t0.sum() <= 0 or t1.sum() <= 0:
            raise DuLieuKhongHopLeError("phan_ra: tổng nhập khẩu của một giai đoạn không dương")

        # Tỷ trọng nhập khẩu w_i và thị phần Việt Nam s_i tại từng nước
        w0, w1 = t0 / t0.sum(), t1 / t1.sum()
        s0, s1 = PhanTichThiPhanGao._ty_so(vn0, t0), PhanTichThiPhanGao._ty_so(vn1, t1)
        d_w, d_s = w1 - w0, s1 - s0

        phan = {
            "trong_tung_nuoc": float((w0 * d_s).sum() * PHAN_TRAM),
            "co_cau": float((d_w * s0).sum() * PHAN_TRAM),
            "tuong_tac": float((d_w * d_s).sum() * PHAN_TRAM),
        }
        return {
            "thi_phan_truoc": float((w0 * s0).sum() * PHAN_TRAM),
            "thi_phan_sau": float((w1 * s1).sum() * PHAN_TRAM),
            **phan,
            "tong": sum(phan.values()),
        }

    @staticmethod
    def _trung_binh_thang(
        thi_truong: Mapping[str, ThiTruongNhapKhau],
        ma_nuoc: Sequence[str],
        khoang: tuple[str, str],
    ) -> tuple[np.ndarray, np.ndarray]:
        """Lấy mảng nhập từ Việt Nam và tổng nhập trung bình tháng của từng nước (thiếu là 0)."""
        tu, den = khoang
        cat = [thi_truong[ma][tu:den] for ma in ma_nuoc]
        vn = np.array([tm.trung_binh_thang_viet_nam for tm in cat])
        tong = np.array([tm.trung_binh_thang for tm in cat])
        return np.nan_to_num(vn), np.nan_to_num(tong)

    @staticmethod
    def phan_ra_muc_tang(
        thi_truong: Mapping[str, ThiTruongNhapKhau],
        truoc: tuple[str, str],
        sau: tuple[str, str],
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Phân rã mức thay đổi thị phần giữa hai giai đoạn và đóng góp của từng nước.

        Tham so:
            thi_truong: Từ điển ánh xạ mã ISO-3 sang ``ThiTruongNhapKhau``.
            truoc: Cặp ``(thang_dau, thang_cuoi)`` của giai đoạn trước, dạng ``"YYYY-MM"``.
            sau: Cặp ``(thang_dau, thang_cuoi)`` của giai đoạn sau, dạng ``"YYYY-MM"``.

        Tra ve:
            Cặp ``(bang_phan_ra, dong_gop)``: bảng 1 dòng chứa kết quả phân rã và bảng đóng góp
            từng nước (``vn_truoc``, ``vn_sau``, ``thay_doi`` theo triệu USD/tháng,
            ``ti_le_muc_tang``), sắp giảm dần theo ``thay_doi``.

        Ngoai le:
            DuLieuKhongHopLeError: Khi ``thi_truong`` rỗng hoặc tổng nhập không dương.
        """
        if not thi_truong:
            raise DuLieuKhongHopLeError("phan_ra_muc_tang: không có thị trường nào")

        ma_nuoc = sorted(thi_truong)
        vn0, t0 = PhanTichThiPhanGao._trung_binh_thang(thi_truong, ma_nuoc, truoc)
        vn1, t1 = PhanTichThiPhanGao._trung_binh_thang(thi_truong, ma_nuoc, sau)

        dong_gop = pd.DataFrame(
            {"vn_truoc": vn0 / TRIEU, "vn_sau": vn1 / TRIEU},
            index=pd.Index(ma_nuoc, name="ma_iso3"),
        )
        dong_gop["thay_doi"] = dong_gop["vn_sau"] - dong_gop["vn_truoc"]
        tong_thay_doi = dong_gop["thay_doi"].sum()
        dong_gop["ti_le_muc_tang"] = (
            dong_gop["thay_doi"] / tong_thay_doi if tong_thay_doi else np.nan
        )

        bang_phan_ra = pd.DataFrame([PhanTichThiPhanGao.phan_ra(vn0, t0, vn1, t1)])
        return bang_phan_ra, dong_gop.sort_values("thay_doi", ascending=False)

    @staticmethod
    def bang_phan_ra(
        thi_truong: Mapping[str, ThiTruongNhapKhau],
        giai_doan: Mapping[str, tuple[str, str]],
        cac_cap: Sequence[tuple[str, str]],
    ) -> pd.DataFrame:
        """Lập bảng phân rã cho nhiều cặp giai đoạn (đầu ra ``b3_phan_ra_muc_tang``).

        Tham so:
            thi_truong: Từ điển ánh xạ mã ISO-3 sang ``ThiTruongNhapKhau``.
            giai_doan: Từ điển tên giai đoạn sang cặp ``(thang_dau, thang_cuoi)``.
            cac_cap: Danh sách các cặp ``(ten_truoc, ten_sau)``, ví dụ ``[("truoc", "trong")]``.

        Tra ve:
            Bảng mỗi dòng ứng với một cặp giai đoạn, đặt hai cột ``tu`` và ``sang`` lên đầu.

        Ngoai le:
            DuLieuKhongHopLeError: Khi ``cac_cap`` rỗng hoặc tên giai đoạn không có trong cấu hình.
        """
        if not cac_cap:
            raise DuLieuKhongHopLeError("bang_phan_ra: danh sách cặp giai đoạn rỗng")

        cac_dong = []
        for ten_truoc, ten_sau in cac_cap:
            thieu = [ten for ten in (ten_truoc, ten_sau) if ten not in giai_doan]
            if thieu:
                raise DuLieuKhongHopLeError(
                    f"bang_phan_ra: không có giai đoạn {thieu} trong cấu hình"
                )
            dong, _ = PhanTichThiPhanGao.phan_ra_muc_tang(
                thi_truong, giai_doan[ten_truoc], giai_doan[ten_sau]
            )
            cac_dong.append(dong.assign(tu=ten_truoc, sang=ten_sau))

        bang = pd.concat(cac_dong, ignore_index=True)
        return bang[["tu", "sang"] + [cot for cot in bang.columns if cot not in ("tu", "sang")]]

    # ----- Phong (V18): nhóm nước, mức phụ thuộc, tong_hop và tra_loi_cau_hoi -----

    COT_BAT_BUOC = ("period", "ma_iso3_nuoc_nhap", "nguon_cung", "primaryValue", "nuoc_trong_mau")
    COT_CAN_GIA_TRI = ("period", "ma_iso3_nuoc_nhap", "primaryValue")
    COT_PHU_THUOC = ("gia_tri_100630", "kl_100630_dung", "nhom_thu_nhap")
    KG_MOI_TAN = 1000
    NHIEU = "phu_thuoc_nhieu"
    IT = "phu_thuoc_it"
    KHONG_RO = "khong_ro"

    def __init__(self, bang: pd.DataFrame, cau_hinh: CauHinh | Mapping[str, object]) -> None:
        """Dựng bộ phân tích từ bảng sạch; không sửa bảng truyền vào.

        Tham so:
            bang: Bảng do lam_sach trả về (mọi nước, có cột ``nuoc_trong_mau`` của V14).
            cau_hinh: Đối tượng ``CauHinh`` hoặc từ điển cùng cấu trúc; dùng các mục
                ``du_lieu``, ``nguong``, ``giai_doan``, ``phan_tich`` (và ``cuong_do`` khi
                trả lời câu hỏi).

        Ngoai le:
            BangRongError: Khi bảng rỗng.
            ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``.
            CotToanThieuError: Khi một cột trong ``COT_CAN_GIA_TRI`` không có giá trị nào.
            CauHinhError: Khi cấu hình thiếu khóa hoặc thiếu giai đoạn truoc, trong, sau.
            DuLieuKhongHopLeError: Khi không có nước nào trong mẫu hoặc cột period sai kiểu.
        """
        kiem_tra_bang(bang, self.COT_BAT_BUOC, self.COT_CAN_GIA_TRI, type(self).__name__)
        try:
            du_lieu = cau_hinh["du_lieu"]
            nguong = cau_hinh["nguong"]
            muc = cau_hinh["phan_tich"]
            self.ma_viet_nam = du_lieu["ma_iso3_viet_nam"]
            self.ma_an_do = du_lieu["ma_iso3_an_do"]
            self.thi_truong_truyen_thong = list(du_lieu["thi_truong_truyen_thong"])
            self.giai_doan = {
                ten: tuple(cau_hinh["giai_doan"][ten]) for ten in muc["giai_doan_phan_tich"]
            }
            self.nguong_basmati = float(nguong["nguong_basmati_usd_tan"])
            self.nguong_phu_thuoc = float(nguong["nguong_phu_thuoc"])
            self.so_nuoc_toi_thieu = int(nguong["so_nuoc_toi_thieu"])
            self.muc_tang_toi_thieu = float(nguong["muc_tang_toi_thieu_diem"])
            self.nhom_thu_nhap_gop = dict(muc["nhom_thu_nhap_gop"])
            self.cach_bo_nuoc = {ten: list(ds) for ten, ds in muc["cach_bo_nuoc"].items()}
        except (KeyError, TypeError) as loi:
            raise CauHinhError(
                f"{type(self).__name__}: cấu hình thiếu hoặc sai khóa {loi}"
            ) from loi
        thieu = [ten for ten in ("truoc", "trong", "sau") if ten not in self.giai_doan]
        if thieu:
            raise CauHinhError(
                f"{type(self).__name__}: phan_tich.giai_doan_phan_tich thiếu {thieu}"
            )
        self._cau_hinh = cau_hinh
        self._bang = bang
        self._thang = self.doi_ve_thang(bang["period"])
        self.thi_truong = ThiTruongNhapKhau.tach_theo_nuoc(bang, self.ma_viet_nam)
        if not self.thi_truong:
            raise DuLieuKhongHopLeError(f"{type(self).__name__}: không có nước nào trong mẫu")
        self._phu_thuoc: pd.DataFrame | None = None

    @classmethod
    def tu_tep(cls, bang: pd.DataFrame, tep: str | Path = DUONG_DAN_CAU_HINH) -> PhanTichThiPhanGao:
        """Dựng bộ phân tích với cấu hình đọc từ tệp (mặc định cau_hinh.yaml ở gốc kho).

        Tham so:
            bang: Bảng do lam_sach trả về.
            tep: Đường dẫn tệp cấu hình.

        Tra ve:
            Đối tượng ``PhanTichThiPhanGao``.

        Ngoai le:
            CauHinhError: Khi không đọc được tệp hoặc thiếu khóa.
        """
        return cls(bang, CauHinh.tu_tep(tep))

    def __len__(self) -> int:
        """Số nước trong mẫu phân tích."""
        return len(self.thi_truong)

    def __repr__(self) -> str:
        """Số nước trong mẫu và các giai đoạn, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({len(self)} nước, giai_doan={list(self.giai_doan)})"

    @staticmethod
    def doi_ve_thang(cot: pd.Series) -> pd.Series:
        """Đổi cột period (ngày, hoặc chuỗi ngày đọc từ CSV) về tháng ``pd.Period``.

        Tham so:
            cot: Cột period của bảng sạch.

        Tra ve:
            Series tháng, cùng chỉ số.

        Ngoai le:
            DuLieuKhongHopLeError: Khi cột là số (202301) hoặc có chuỗi không đọc được thành ngày.
        """
        if pd.api.types.is_numeric_dtype(cot):
            raise DuLieuKhongHopLeError("Cột period phải là ngày, không phải số dạng YYYYMM")
        try:
            ngay = cot if pd.api.types.is_datetime64_any_dtype(cot) else pd.to_datetime(cot)
        except (ValueError, TypeError) as loi:
            raise DuLieuKhongHopLeError(f"Cột period có giá trị không đọc được: {loi}") from loi
        return ngay.dt.to_period("M")

    def _trong_khoang(self, ten_giai_doan: str) -> pd.Series:
        """Mặt nạ các dòng có tháng nằm trong một giai đoạn (gồm cả hai đầu)."""
        dau, cuoi = (pd.Period(thang, "M") for thang in self.giai_doan[ten_giai_doan])
        return (self._thang >= dau) & (self._thang <= cuoi)

    @property
    def phu_thuoc_theo_nuoc(self) -> pd.DataFrame:
        """Mức phụ thuộc gạo trắng Ấn Độ của từng nước trong mẫu, giai đoạn trước.

        Mức phụ thuộc = giá trị nhập HS 100630 từ Ấn Độ có đơn giá không quá
        ``nguong_basmati_usd_tan`` chia tổng nhập HS 1006.

        Tra ve:
            Bản sao bảng theo nước: ``ma_iso3_nuoc_nhap``, ``nhom_thu_nhap_gop``,
            ``tong_nhap_truoc_usd``, ``gao_trang_an_do_usd``, ``an_do_khong_ro_gia_usd``,
            ``muc_phu_thuoc`` (0 đến 1), ``nhom_phu_thuoc``; sắp theo mức phụ thuộc giảm dần.

        Ngoai le:
            ThieuCotError: Khi bảng thiếu cột trong ``COT_PHU_THUOC``.
        """
        if self._phu_thuoc is None:
            self._phu_thuoc = self._tinh_phu_thuoc()
        return self._phu_thuoc.copy()

    def _tinh_phu_thuoc(self) -> pd.DataFrame:
        """Tính bảng của ``phu_thuoc_theo_nuoc``."""
        thieu = [cot for cot in self.COT_PHU_THUOC if cot not in self._bang.columns]
        if thieu:
            raise ThieuCotError(f"{type(self).__name__}: thiếu cột {thieu} để đo mức phụ thuộc")
        cac_nuoc = pd.Index(sorted(self.thi_truong), name="ma_iso3_nuoc_nhap")
        trong_mau = self._bang["ma_iso3_nuoc_nhap"].isin(cac_nuoc)
        co_so = self._bang["primaryValue"].notna()
        truoc = self._bang[trong_mau & co_so & self._trong_khoang("truoc")]
        nuoc = truoc["ma_iso3_nuoc_nhap"]

        gia_tri = pd.to_numeric(truoc["gia_tri_100630"], errors="coerce")
        khoi_luong = pd.to_numeric(truoc["kl_100630_dung"], errors="coerce")
        don_gia = gia_tri / (khoi_luong.where(khoi_luong > 0) / self.KG_MOI_TAN)
        tu_an_do = truoc["nguon_cung"].eq(self.ma_an_do) & gia_tri.gt(0)
        la_gao_trang = tu_an_do & don_gia.le(self.nguong_basmati)
        khong_ro_gia = tu_an_do & don_gia.isna()

        ket_qua = pd.DataFrame(index=cac_nuoc)
        ket_qua["tong_nhap_truoc_usd"] = truoc.groupby(nuoc)["primaryValue"].sum()
        ket_qua["gao_trang_an_do_usd"] = gia_tri.where(la_gao_trang, 0.0).groupby(nuoc).sum()
        ket_qua["an_do_khong_ro_gia_usd"] = gia_tri.where(khong_ro_gia, 0.0).groupby(nuoc).sum()
        ket_qua = ket_qua.fillna({"gao_trang_an_do_usd": 0.0, "an_do_khong_ro_gia_usd": 0.0})
        tong = ket_qua["tong_nhap_truoc_usd"].where(ket_qua["tong_nhap_truoc_usd"] > 0)
        ket_qua["muc_phu_thuoc"] = ket_qua["gao_trang_an_do_usd"] / tong
        ket_qua["nhom_phu_thuoc"] = np.select(
            [ket_qua["muc_phu_thuoc"].isna(), ket_qua["muc_phu_thuoc"] >= self.nguong_phu_thuoc],
            [self.KHONG_RO, self.NHIEU],
            default=self.IT,
        )
        # Nhóm thu nhập gộp của từng nước
        nhan_wb = self._bang[trong_mau].dropna(subset=["nhom_thu_nhap"])
        nhan_wb = nhan_wb.groupby("ma_iso3_nuoc_nhap")["nhom_thu_nhap"].first()
        gop = nhan_wb.map(self.nhom_thu_nhap_gop).reindex(cac_nuoc)
        ket_qua.insert(0, "nhom_thu_nhap_gop", gop.fillna(self.KHONG_RO))

        khong_ro = float(ket_qua["an_do_khong_ro_gia_usd"].sum())
        if khong_ro > 0:
            nhat_ky.warning(
                "Phụ thuộc: %.0f USD nhập 100630 từ %s không có khối lượng dùng được, không tính",
                khong_ro,
                self.ma_an_do,
            )
        ket_qua = ket_qua.reset_index().sort_values(
            ["muc_phu_thuoc", "ma_iso3_nuoc_nhap"], ascending=[False, True], na_position="last"
        )
        return ket_qua.reset_index(drop=True)

    def nhom(self, ten: str, ma_nuoc: Iterable[str]) -> NhomThiTruong:
        """Dựng một nhóm từ danh sách mã nước; nước không có trong mẫu bị bỏ qua.

        Tham so:
            ten: Tên nhóm.
            ma_nuoc: Mã ISO-3 các nước của nhóm.

        Tra ve:
            Đối tượng ``NhomThiTruong``.
        """
        cac_ma = sorted(set(ma_nuoc) & set(self.thi_truong))
        return NhomThiTruong(ten, [self.thi_truong[ma] for ma in cac_ma], self.so_nuoc_toi_thieu)

    def cac_nhom(self) -> list[tuple[str, NhomThiTruong]]:
        """Các nhóm của vế 1b, theo thứ tự trình bày trong báo cáo.

        Tra ve:
            Danh sách cặp (loại nhóm, nhóm): ``chung`` (tất cả), ``phu_thuoc`` (nhiều, ít, và
            hai nhóm này khi bỏ ba thị trường truyền thống), ``thu_nhap`` (mỗi nhóm gộp) và
            ``o`` (thu nhập nhân phụ thuộc, tối đa 6 ô).
        """
        bang = self.phu_thuoc_theo_nuoc
        ba_thi_truong = set(self.thi_truong_truyen_thong)
        ket_qua = [("chung", self.nhom("tat_ca", self.thi_truong))]
        for muc in (self.NHIEU, self.IT):
            ma = bang.loc[bang["nhom_phu_thuoc"] == muc, "ma_iso3_nuoc_nhap"]
            ket_qua.append(("phu_thuoc", self.nhom(muc, ma)))
            ket_qua.append(
                ("phu_thuoc", self.nhom(f"{muc}_bo_ba_thi_truong", set(ma) - ba_thi_truong))
            )
        # Nhóm thu nhập và ô thu nhập nhân phụ thuộc
        thu_tu = list(dict.fromkeys(self.nhom_thu_nhap_gop.values()))
        co_mat = set(bang["nhom_thu_nhap_gop"])
        thu_tu += [self.KHONG_RO] if self.KHONG_RO in co_mat else []
        for thu_nhap in thu_tu:
            la_nhom = bang["nhom_thu_nhap_gop"] == thu_nhap
            ket_qua.append(
                ("thu_nhap", self.nhom(thu_nhap, bang.loc[la_nhom, "ma_iso3_nuoc_nhap"]))
            )
        for thu_nhap in thu_tu:
            for muc in (self.NHIEU, self.IT):
                la_o = (bang["nhom_thu_nhap_gop"] == thu_nhap) & (bang["nhom_phu_thuoc"] == muc)
                ten = f"{thu_nhap}__{muc}"
                ket_qua.append(("o", self.nhom(ten, bang.loc[la_o, "ma_iso3_nuoc_nhap"])))
        return ket_qua

    def bang_theo_nhom(self) -> pd.DataFrame:
        """Bảng vế 1b: thị phần Việt Nam theo từng nhóm và từng giai đoạn.

        Nhóm dưới số nước tối thiểu được gắn cờ ``co_mau_nho``.

        Tra ve:
            Mỗi nhóm một dòng: ``loai``, ``nhom``, ``so_nuoc``, ``co_mau_nho``,
            ``thi_phan_<giai đoạn>`` (%) và ``<giai đoạn>_tru_truoc_diem``.
        """
        cac_dong = []
        for loai, nhom in self.cac_nhom():
            try:
                nhom.kiem_co_mau()
                co_mau_nho = False
            except CoMauQuaNhoError as loi:
                nhat_ky.info("%s; chỉ đánh dấu", loi)
                co_mau_nho = True
            dong = {"loai": loai, "co_mau_nho": co_mau_nho, **nhom.dong_ket_qua(self.giai_doan)}
            cac_dong.append(dong)
        bang = pd.DataFrame(cac_dong)
        dau = ["loai", "nhom", "so_nuoc", "co_mau_nho"]
        return bang[dau + [cot for cot in bang.columns if cot not in dau]]

    def thi_phan_cac_cach(self) -> dict[str, dict[str, float | None]]:
        """Thị phần chung (%) mỗi giai đoạn: tất cả và từng cách bỏ nước trong cấu hình.

        Tra ve:
            ``{"thi_phan_chung": {giai đoạn: %}, "thi_phan_<cách bỏ>": {...}}``; ô không có nhập
            khẩu là ``None``.
        """
        cac_cach = {
            "thi_phan_chung": [],
            **{f"thi_phan_{ten}": ds for ten, ds in self.cach_bo_nuoc.items()},
        }
        ket_qua: dict[str, dict[str, float | None]] = {}
        for ten, bo in cac_cach.items():
            ket_qua[ten] = {}
            for giai_doan, (tu, den) in self.giai_doan.items():
                try:
                    ty_le = self.thi_phan_chung(self.thi_truong, tu, den, bo=bo)
                    ket_qua[ten][giai_doan] = ty_le * PHAN_TRAM
                except DuLieuKhongHopLeError:
                    ket_qua[ten][giai_doan] = None
        return ket_qua

    def tong_hop(self, theo: Sequence[str]) -> pd.DataFrame:
        """Tổng hợp nhập khẩu của các nước trong mẫu theo các cột chỉ định.

        Tham so:
            theo: Danh sách tên cột dùng để nhóm; nhận thêm ``nhom_thu_nhap_gop`` và
                ``nhom_phu_thuoc``.

        Tra ve:
            Mỗi nhóm một dòng: các cột ``theo``, ``so_nuoc``, ``so_dong``,
            ``tong_nhap_trieu_usd``, ``nhap_tu_viet_nam_trieu_usd``, ``thi_phan_viet_nam`` (%).

        Ngoai le:
            DuLieuKhongHopLeError: Khi ``theo`` rỗng.
            ThieuCotError: Khi có cột trong ``theo`` không tồn tại (thông báo nêu tên cột).
        """
        theo = [theo] if isinstance(theo, str) else list(theo)
        if not theo:
            raise DuLieuKhongHopLeError("tong_hop: cần ít nhất một cột để nhóm")
        suy_ra = {"nhom_thu_nhap_gop", "nhom_phu_thuoc"}
        thieu = [cot for cot in theo if cot not in self._bang.columns and cot not in suy_ra]
        if thieu:
            raise ThieuCotError(f"tong_hop: không có cột {thieu}")
        la_mau = self._bang["ma_iso3_nuoc_nhap"].isin(self.thi_truong)
        bang = self._bang[la_mau & self._bang["primaryValue"].notna()]
        if suy_ra & set(theo):
            theo_nuoc = self.phu_thuoc_theo_nuoc.set_index("ma_iso3_nuoc_nhap")
            for cot in suy_ra & set(theo):
                bang = bang.assign(**{cot: bang["ma_iso3_nuoc_nhap"].map(theo_nuoc[cot])})
        tu_viet_nam = np.where(bang["nguon_cung"].eq(self.ma_viet_nam), bang["primaryValue"], 0.0)
        nhom = bang.assign(_tu_viet_nam=tu_viet_nam).groupby(theo, as_index=False, dropna=False)
        ket_qua = nhom.agg(
            so_nuoc=("ma_iso3_nuoc_nhap", "nunique"),
            so_dong=("primaryValue", "size"),
            tong_nhap_trieu_usd=("primaryValue", "sum"),
            nhap_tu_viet_nam_trieu_usd=("_tu_viet_nam", "sum"),
        )
        tong = ket_qua["tong_nhap_trieu_usd"].where(ket_qua["tong_nhap_trieu_usd"] > 0)
        ket_qua["thi_phan_viet_nam"] = PHAN_TRAM * ket_qua["nhap_tu_viet_nam_trieu_usd"] / tong
        ket_qua[["tong_nhap_trieu_usd", "nhap_tu_viet_nam_trieu_usd"]] /= TRIEU
        return ket_qua

    def tra_loi_cau_hoi(self) -> dict[str, object]:
        """Các con số trả lời bốn vế của câu hỏi, dùng cho khóa ``ket_qua`` của tom_tat.json.

        Tra ve:
            Từ điển chỉ chứa kiểu ghi được ra JSON (số, chuỗi, ``None``, danh sách, từ điển).

        Ngoai le:
            CauHinhError, DuLieuKhongHopLeError: Khi cấu hình hoặc bảng không đủ cho một vế.
        """
        ket_qua: dict[str, object] = {"so_nuoc_trong_mau": len(self)}
        ket_qua.update(self.thi_phan_cac_cach())

        # Vế 1a: mức tăng và phân rã
        phan_ra = self.bang_phan_ra(
            self.thi_truong, self.giai_doan, [("truoc", "trong"), ("truoc", "sau")]
        ).set_index("sang")
        cot_phan_ra = ["trong_tung_nuoc", "co_cau", "tuong_tac", "tong"]
        ket_qua["muc_tang_trong_lenh_cam_diem"] = phan_ra.loc["trong", "tong"]
        ket_qua["phan_ra_trong_lenh_cam_diem"] = phan_ra.loc["trong", cot_phan_ra].to_dict()
        ket_qua["phan_ra_sau_noi_long_diem"] = phan_ra.loc["sau", cot_phan_ra].to_dict()

        # Vế 1c: phần giữ lại
        cac_moc = {"phan_giu_lai_den_12_2025": "sau", "phan_giu_lai_den_08_2025": "sau_rut_gon"}
        for khoa, ten_sau in cac_moc.items():
            if ten_sau not in self.giai_doan:
                continue
            ba_gd = {"truoc": self.giai_doan["truoc"], "trong": self.giai_doan["trong"]}
            ba_gd["sau"] = self.giai_doan[ten_sau]
            giu_lai = self.phan_giu_lai(self.thi_truong, ba_gd, self.muc_tang_toi_thieu)
            ket_qua[f"{khoa}_ty_le"] = giu_lai["ti_le"]
            ket_qua[f"{khoa}_diem"] = giu_lai["con_lai_diem"]

        # Vế 1b: nhóm theo mức phụ thuộc và thu nhập
        phu_thuoc = self.phu_thuoc_theo_nuoc
        nhieu = phu_thuoc[phu_thuoc["nhom_phu_thuoc"] == self.NHIEU]
        ket_qua["nhom_phu_thuoc_an_do"] = {
            "nguong_basmati_usd_tan": self.nguong_basmati,
            "nguong_phu_thuoc": self.nguong_phu_thuoc,
            "so_nuoc_phu_thuoc_nhieu": len(nhieu),
            "muc_phu_thuoc": dict(zip(nhieu["ma_iso3_nuoc_nhap"], nhieu["muc_phu_thuoc"])),
        }
        theo_nhom = self.bang_theo_nhom().set_index("nhom")
        for ten in (self.NHIEU, self.IT, f"{self.NHIEU}_bo_ba_thi_truong"):
            ket_qua[ten] = theo_nhom.loc[ten].drop("loai").to_dict()
        for loai, khoa in (("thu_nhap", "theo_nhom_thu_nhap"), ("o", "theo_o_thu_nhap_phu_thuoc")):
            phan = theo_nhom[theo_nhom["loai"] == loai].drop(columns="loai").reset_index()
            ket_qua[khoa] = phan.to_dict("records")

        # Vế 2: cường độ nhập khẩu
        cuong_do = CuongDoNhapKhau.tu_cau_hinh(self._bang, self._cau_hinh)
        ket_qua["so_nuoc_du_dieu_kien_cuong_do"] = len(cuong_do)
        ket_qua["nguong_cuong_do_usd_moi_nguoi"] = cuong_do.nguong
        ket_qua["thi_truong_tiem_nang"] = cuong_do.thi_truong_tiem_nang.to_dict("records")
        return self.sach_json(ket_qua)

    @staticmethod
    def sach_json(gia_tri: object) -> object:
        """Đổi đệ quy về kiểu ghi được ra JSON: số NumPy thành số Python, NaN thành ``None``.

        Tham so:
            gia_tri: Số, chuỗi, danh sách, từ điển hoặc giá trị NumPy/pandas.

        Tra ve:
            Giá trị cùng nội dung, chỉ gồm kiểu chuẩn của Python.
        """
        if isinstance(gia_tri, Mapping):
            return {str(k): PhanTichThiPhanGao.sach_json(v) for k, v in gia_tri.items()}
        if isinstance(gia_tri, (list, tuple)):
            return [PhanTichThiPhanGao.sach_json(v) for v in gia_tri]
        if isinstance(gia_tri, (bool, np.bool_)):
            return bool(gia_tri)
        if isinstance(gia_tri, (int, np.integer)):
            return int(gia_tri)
        if isinstance(gia_tri, (float, np.floating)):
            return None if np.isnan(gia_tri) else float(gia_tri)
        if gia_tri is pd.NA or gia_tri is pd.NaT:
            return None
        return gia_tri


# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tổng hợp nhập khẩu của các nước trong mẫu theo các cột được chỉ định.

    Tham so:
        df: bảng dữ liệu đã làm sạch (kết quả lam_sach).
        theo: danh sách tên cột dùng để nhóm; ngoài cột của bảng còn nhận nhom_thu_nhap_gop
            và nhom_phu_thuoc.
    Tra ve:
        Bảng mới, mỗi dòng là một nhóm, kèm số nước, số dòng, tổng nhập, nhập từ Việt Nam
        (triệu USD) và thị phần Việt Nam (%).
    Ngoai le:
        ThieuCotError: khi cột trong theo không tồn tại (nêu tên cột) hoặc bảng thiếu cột cần.
        BangRongError: khi bảng rỗng.
        CauHinhError: khi cau_hinh.yaml thiếu khóa cần dùng.
    """
    return PhanTichThiPhanGao.tu_tep(df).tong_hop(theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tính các con số trả lời câu hỏi nghiên cứu.

    Tham so:
        df: bảng dữ liệu đã làm sạch (kết quả lam_sach).
    Tra ve:
        Từ điển dùng cho khóa "ket_qua" trong tom_tat.json, chỉ gồm kiểu ghi được ra JSON.
    Ngoai le:
        DuLieuKhongHopLeError: khi bảng rỗng, thiếu cột hoặc không có nước nào trong mẫu.
        CauHinhError: khi cau_hinh.yaml thiếu khóa cần dùng.
    """
    return PhanTichThiPhanGao.tu_tep(df).tra_loi_cau_hoi()
