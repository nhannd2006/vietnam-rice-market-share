"""Lop va ham tong hop, tra loi cau hoi nghien cuu."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from .lop_co_so import DuLieuKhongHopLeError, ThieuCotError

TRIEU = 1_000_000
PHAN_TRAM = 100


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
# KHOI: NhomThiTruong | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): quan he chua nhieu ThiTruongNhapKhau; __len__; phat sinh CoMauQuaNhoError
# ======================================================================
class NhomThiTruong:
    """Mot nhom nuoc, tinh thi phan nhom va phan giu lai."""


# ======================================================================
# KHOI: CuongDoNhapKhau | Phu trach: Nhan | Viec: <Vxx>
# Can co (muc 10.2): it nhat mot @property, __len__ (ten lop do Nhan dat)
# ======================================================================
class CuongDoNhapKhau:
    """Tinh cuong do nhap khau binh quan dau nguoi, chon thi truong cuong do cao - thi phan thap."""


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



# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("tong_hop: chua cai dat")


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tinh cac con so tra loi cau hoi nghien cuu.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien dung cho khoa "ket_qua" trong tom_tat.json.
    Ngoai le:
        TODO: ghi loi nhom tu dinh nghia.
    """
    raise NotImplementedError("tra_loi_cau_hoi: chua cai dat")
