"""Điều phối các bước làm sạch và tổng hợp số ô hoặc dòng đã xử lý."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping, Sequence
from numbers import Integral, Real
from pathlib import Path
from typing import ClassVar

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import (
    KHOA_THONG_KE_LAM_SACH,
    BangRongError,
    BuocLamSach,
    CauHinhError,
    DuLieuKhongHopLeError,
    KhoaTrungError,
    ThieuCotError,
    kiem_tra_bang,
)

DUONG_DAN_CAU_HINH = Path(__file__).resolve().parents[2] / "cau_hinh.yaml"
nhat_ky = logging.getLogger(__name__)

# Một giao dịch là một bộ (chiều, mã hàng, tháng, nước báo cáo, đối tác)
KHOA_BAO_CAO = ["flowCode", "cmdCode", "period", "reporterCode"]
KHOA_GIAO_DICH = KHOA_BAO_CAO + ["partnerCode"]
# Ba cột Comtrade dùng để chia nhỏ một giao dịch: thủ tục hải quan, vận tải, nước gửi hàng
COT_CHIA = ["customsCode", "motCode", "partner2Code"]


class BuocGiuDongTong(BuocLamSach):
    """Giữ mỗi giao dịch một dòng: dòng gộp của một đối tác cụ thể.
    Dòng chia nhỏ cộng lại bằng dòng gộp, dòng World bằng tổng các đối tác, nên giữ chúng thì giá
    trị bị tính nhiều lần. Bước này đối chiếu các tổng rồi bỏ hai loại dòng đó; chạy trước
    BuocChuanHoaDanhMuc và BuocGhepNguonPhu.
    """

    def __init__(
        self,
        ma_thu_tuc_tong: str,
        ma_van_tai_tong: int,
        ma_nuoc_gui_tong: int,
        ma_doi_tac_world: int,
        sai_so: float,
    ) -> None:
        """Tạo bước giữ dòng gộp.
        Tham số:
            ma_thu_tuc_tong: mã thủ tục hải quan của dòng gộp (cột customsCode).
            ma_van_tai_tong: mã phương thức vận tải của dòng gộp (cột motCode).
            ma_nuoc_gui_tong: mã nước gửi hàng của dòng gộp (cột partner2Code).
            ma_doi_tac_world: mã đối tác World (cột partnerCode).
            sai_so: sai lệch tương đối tối đa khi đối chiếu tổng (0.01 là 1%).
        """
        self.ma_thu_tuc_tong = ma_thu_tuc_tong
        self.ma_van_tai_tong = ma_van_tai_tong
        self.ma_nuoc_gui_tong = ma_nuoc_gui_tong
        self.ma_doi_tac_world = ma_doi_tac_world
        self.sai_so = sai_so
        self._doi_chieu: dict[str, int] = {}

    @property
    def ten(self) -> str:
        """Tên của bước, dùng khi ghi nhật ký."""
        return "giu_dong_tong"

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: CauHinh) -> BuocGiuDongTong:
        """Dựng bước từ mục du_lieu và nguong của cau_hinh.yaml.
        Tham số:
            cau_hinh: đối tượng CauHinh.
        Trả về:
            Đối tượng BuocGiuDongTong.
        Ngoại lệ:
            CauHinhError: khi cau_hinh.yaml thiếu khóa cần dùng.
        """
        try:
            du_lieu = cau_hinh["du_lieu"]
            return cls(
                du_lieu["ma_thu_tuc_tong"],
                du_lieu["ma_van_tai_tong"],
                du_lieu["ma_nuoc_gui_tong"],
                du_lieu["ma_doi_tac_world"],
                cau_hinh["nguong"]["sai_so_tong_doi_tac"],
            )
        except KeyError as loi:
            raise CauHinhError(f"cau_hinh.yaml thiếu khóa {loi}")

    @property
    def doi_chieu(self) -> dict[str, int]:
        """Số dòng đã bỏ và kết quả đối chiếu của lần chạy ap_dung gần nhất.
        Trả về:
            Bản sao từ điển số đếm; rỗng nếu chưa chạy.
        """
        return dict(self._doi_chieu)

    def __repr__(self) -> str:
        """Tên lớp và các tham số đang dùng, dùng khi ghi nhật ký."""
        return (
            f"{type(self).__name__}({self.ma_thu_tuc_tong!r}, {self.ma_van_tai_tong!r}, "
            f"{self.ma_nuoc_gui_tong!r}, {self.ma_doi_tac_world!r}, {self.sai_so!r})"
        )

    def la_dong_gop(self, bang: pd.DataFrame) -> pd.Series:
        """Đánh dấu dòng gộp: cả ba cột COT_CHIA đều mang mã "tổng".
        Tham số:
            bang: bảng có ba cột COT_CHIA.
        Trả về:
            Series True ở dòng gộp, False ở dòng chia nhỏ.
        """
        return (
            (bang["customsCode"] == self.ma_thu_tuc_tong)
            & (bang["motCode"] == self.ma_van_tai_tong)
            & (bang["partner2Code"] == self.ma_nuoc_gui_tong)
        )

    def so_sanh_chia_nho(self, bang: pd.DataFrame, la_gop: pd.Series) -> pd.DataFrame:
        """Đặt tổng các dòng chia nhỏ cạnh dòng gộp của cùng giao dịch, theo từng cách chia.
        Cách chia là các cột COT_CHIA khác mã "tổng" (một, hai hoặc cả ba cột); mỗi cách chia
        cộng lại phải bằng dòng gộp.
        Tham số:
            bang: bảng đầu vào của bước.
            la_gop: kết quả của la_dong_gop.
        Trả về:
            Mỗi (giao dịch, cách chia) một dòng: primaryValue là tổng các dòng chia nhỏ,
            gia_tri_gop là giá trị dòng gộp, _merge là "left_only" khi không có dòng gộp.
        """
        chia_nho = bang.loc[~la_gop, KHOA_GIAO_DICH + COT_CHIA + ["primaryValue"]]
        # Dòng được chia theo cột nào thì cột ấy khác mã "tổng"
        chia_nho = chia_nho.assign(
            chia_thu_tuc=chia_nho["customsCode"] != self.ma_thu_tuc_tong,
            chia_van_tai=chia_nho["motCode"] != self.ma_van_tai_tong,
            chia_nuoc_gui=chia_nho["partner2Code"] != self.ma_nuoc_gui_tong,
        )
        cach_chia = ["chia_thu_tuc", "chia_van_tai", "chia_nuoc_gui"]
        # dropna=False: dòng có ô khóa trống vẫn được đối chiếu, không rơi khỏi mọi nhóm
        nhom = chia_nho.groupby(KHOA_GIAO_DICH + cach_chia, as_index=False, dropna=False)
        tong = nhom["primaryValue"].sum()
        gop = bang.loc[la_gop, KHOA_GIAO_DICH + ["primaryValue"]]
        gop = gop.rename(columns={"primaryValue": "gia_tri_gop"})
        # Dòng chia nhỏ nằm bên trái vì đó là dòng sắp bị bỏ: bộ không khớp dòng gộp thì phải đếm
        return tong.merge(gop, how="left", on=KHOA_GIAO_DICH, indicator=True)

    def so_sanh_world(self, gop: pd.DataFrame) -> pd.DataFrame:
        """Đặt mỗi dòng World cạnh tổng các đối tác cụ thể của cùng chiều, mã hàng, tháng, nước.
        Tham số:
            gop: các dòng gộp của bảng đầu vào.
        Trả về:
            Mỗi dòng World một dòng: gia_tri_world là giá trị dòng World, primaryValue là tổng
            các đối tác, _merge là "left_only" khi không có đối tác cụ thể nào.
        """
        la_world = gop["partnerCode"] == self.ma_doi_tac_world
        world = gop.loc[la_world, KHOA_BAO_CAO + ["primaryValue"]]
        world = world.rename(columns={"primaryValue": "gia_tri_world"})
        nhom = gop[~la_world].groupby(KHOA_BAO_CAO, as_index=False, dropna=False)
        tong = nhom["primaryValue"].sum()
        # Dòng World nằm bên trái vì đó là dòng sắp bị bỏ: World không khớp đối tác thì phải đếm
        return world.merge(tong, how="left", on=KHOA_BAO_CAO, indicator=True)

    def tim_lech(self, so_sanh: pd.DataFrame, cot_tong: str) -> pd.DataFrame:
        """Lấy các bộ có tổng các phần (cột primaryValue) lệch dòng tổng quá sai số.
        Tham số:
            so_sanh: bảng do so_sanh_chia_nho hoặc so_sanh_world trả về.
            cot_tong: tên cột giá trị của dòng tổng.
        Trả về:
            Các dòng lệch của so_sanh.
        """
        lech = abs(so_sanh["primaryValue"] - so_sanh[cot_tong])
        return so_sanh[lech > self.sai_so * abs(so_sanh[cot_tong])]

    def doi_chieu_tong(self, bang: pd.DataFrame, la_gop: pd.Series) -> dict[str, int]:
        """Đối chiếu hai mức tổng và ghi kết quả vào nhật ký.
        Bộ lệch chỉ được ghi lại, không bị bỏ, vì dòng gộp là số chính thức của nước báo cáo.
        Tham số:
            bang: bảng đầu vào của bước.
            la_gop: kết quả của la_dong_gop.
        Trả về:
            Từ điển số bộ được so, số bộ lệch và số bộ không có dòng thay thế ở mỗi mức.
        """
        so_sanh_chia = self.so_sanh_chia_nho(bang, la_gop)
        thieu_gop = so_sanh_chia["_merge"] == "left_only"
        lech_chia = self.tim_lech(so_sanh_chia[~thieu_gop], "gia_tri_gop")
        so_sanh_world = self.so_sanh_world(bang[la_gop])
        thieu_doi_tac = so_sanh_world["_merge"] == "left_only"
        lech_world = self.tim_lech(so_sanh_world[~thieu_doi_tac], "gia_tri_world")
        nhat_ky.info(
            "%s: lệch quá sai số %s ở %d/%d bộ chia nhỏ và %d/%d bộ World",
            self.ten,
            self.sai_so,
            len(lech_chia),
            len(so_sanh_chia),
            len(lech_world),
            len(so_sanh_world),
        )
        if thieu_gop.any():
            # Giao dịch không có dòng gộp sẽ mất khi bỏ dòng chia nhỏ
            nhat_ky.warning("%s: %d bộ chia nhỏ không có dòng gộp", self.ten, thieu_gop.sum())
        if thieu_doi_tac.any():
            # Nước báo cáo chỉ khai dòng World sẽ mất giá trị của tháng đó khi bỏ dòng World
            nhat_ky.warning(
                "%s: %d bộ World không có dòng đối tác cụ thể", self.ten, thieu_doi_tac.sum()
            )
        if len(lech_chia):
            nhat_ky.warning(
                "%s: bộ chia nhỏ lệch dòng gộp, ví dụ %s",
                self.ten,
                lech_chia[KHOA_GIAO_DICH].head().values.tolist(),
            )
        if len(lech_world):
            nhat_ky.warning(
                "%s: bộ có tổng đối tác lệch dòng World, ví dụ %s",
                self.ten,
                lech_world[KHOA_BAO_CAO].head().values.tolist(),
            )
        return {
            "bo_chia_nho": len(so_sanh_chia),
            "bo_chia_nho_lech": len(lech_chia),
            "bo_thieu_dong_gop": int(thieu_gop.sum()),
            "bo_world": len(so_sanh_world),
            "bo_world_lech": len(lech_world),
            "bo_world_thieu_doi_tac": int(thieu_doi_tac.sum()),
        }

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Đối chiếu rồi bỏ dòng chia nhỏ và dòng World, giữ dòng gộp của các đối tác cụ thể.
        Tham số:
            bang: bảng do nap_du_lieu trả về; không bị sửa.
        Trả về:
            Bảng mới, mỗi giao dịch một dòng, chỉ số đánh lại từ 0; số dòng đã bỏ ghi vào khóa
            ban_ghi_trung.
        Ngoại lệ:
            BangRongError: khi bảng rỗng hoặc không còn dòng nào sau khi lọc.
            ThieuCotError: khi thiếu cột cần dùng.
            CotToanThieuError: khi một cột nhận diện giao dịch không có giá trị nào.
            KhoaTrungError: khi có hai dòng gộp cùng một giao dịch.
        """
        self.kiem_tra_cot(
            bang,
            KHOA_GIAO_DICH + COT_CHIA + ["primaryValue"],
            cot_can_gia_tri=KHOA_GIAO_DICH + COT_CHIA,
        )
        la_gop = self.la_dong_gop(bang)
        la_world = bang["partnerCode"] == self.ma_doi_tac_world
        so_trung = int(bang[la_gop].duplicated(KHOA_GIAO_DICH).sum())
        if so_trung:
            raise KhoaTrungError(
                f"Bước {self.ten}: {so_trung} dòng gộp trùng khóa {KHOA_GIAO_DICH}"
            )
        ket_qua = bang[la_gop & ~la_world].reset_index(drop=True)
        if len(ket_qua) == 0:
            # Thường do cột mã bị đọc sai kiểu, ví dụ motCode là chuỗi "0" thay vì số 0
            raise BangRongError(
                f"Bước {self.ten}: không còn dòng gộp nào của một đối tác cụ thể; kiểm tra mã "
                f"tổng trong mục du_lieu của cau_hinh.yaml và kiểu của các cột {COT_CHIA}"
            )
        nhat_ky.info(
            "%s: vào %d dòng, bỏ %d dòng chia nhỏ và %d dòng World, còn %d dòng",
            self.ten,
            len(bang),
            (~la_gop).sum(),
            (la_gop & la_world).sum(),
            len(ket_qua),
        )
        self._doi_chieu = {
            "dong_vao": len(bang),
            "dong_chia_nho": int((~la_gop).sum()),
            "dong_world": int((la_gop & la_world).sum()),
            "dong_ra": len(ket_qua),
        }
        self._doi_chieu.update(self.doi_chieu_tong(bang, la_gop))
        return self.ghi_thong_ke(ket_qua, ban_ghi_trung=len(bang) - len(ket_qua))


# ======================================================================
# KHOI: BuocChuyenKieu (lop con BuocLamSach) | Phu trach: Hieu | Viec: V11
# ======================================================================
class BuocChuyenKieu(BuocLamSach):
    """Chuẩn hóa kỳ, mã nước và số lượng sau bước giữ dòng gộp."""

    COT_MA_NUOC = ("reporterCode", "partnerCode")
    COT_BAT_BUOC = ("period", *COT_MA_NUOC, "netWgt", "qty", "qtyUnitCode")

    def __init__(
        self, ma_don_vi_kg: int, ma_don_vi_thieu: int, ty_le_lech_so_luong: float
    ) -> None:
        """Lưu các quy tắc dùng khi chuẩn hóa số lượng.

        Tham so:
            ma_don_vi_kg: mã Comtrade chỉ lượng tính theo kg.
            ma_don_vi_thieu: mã Comtrade chỉ lượng không có đơn vị xác định.
            ty_le_lech_so_luong: ngưỡng lệch tương đối so với khối lượng ròng.
        Ngoai le:
            CauHinhError: khi mã hoặc ngưỡng không hợp lệ.
        """
        if (
            isinstance(ma_don_vi_kg, bool)
            or not isinstance(ma_don_vi_kg, Integral)
            or ma_don_vi_kg <= 0
        ):
            raise CauHinhError("du_lieu.ma_don_vi_kg phải là số nguyên dương")
        if (
            isinstance(ma_don_vi_thieu, bool)
            or not isinstance(ma_don_vi_thieu, Integral)
            or ma_don_vi_thieu >= 0
        ):
            raise CauHinhError("du_lieu.ma_don_vi_thieu phải là số nguyên âm")
        if (
            isinstance(ty_le_lech_so_luong, bool)
            or not isinstance(ty_le_lech_so_luong, Real)
            or not 0 <= ty_le_lech_so_luong <= 1
        ):
            raise CauHinhError("nguong.ty_le_lech_so_luong phải là tỷ lệ từ 0 đến 1")
        self.ma_don_vi_kg = ma_don_vi_kg
        self.ma_don_vi_thieu = ma_don_vi_thieu
        self.ty_le_lech_so_luong = ty_le_lech_so_luong

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: CauHinh) -> BuocChuyenKieu:
        """Dựng bước chuyển kiểu từ mã đơn vị và ngưỡng trong cấu hình.

        Tham so:
            cau_hinh: cấu hình của đồ án.
        Tra ve:
            Bước chuyển kiểu đã nạp tham số.
        Ngoai le:
            CauHinhError: khi thiếu hoặc sai cấu hình.
        """
        try:
            return cls(
                cau_hinh["du_lieu"]["ma_don_vi_kg"],
                cau_hinh["du_lieu"]["ma_don_vi_thieu"],
                cau_hinh["nguong"]["ty_le_lech_so_luong"],
            )
        except (KeyError, TypeError) as loi:
            raise CauHinhError(f"Cấu hình của bước chuyển kiểu không hợp lệ: {loi}") from loi

    @property
    def ten(self) -> str:
        """Trả về tên ngắn dùng trong nhật ký và thông báo lỗi."""
        return "chuyen_kieu"

    def _chuyen_ky(self, cot: pd.Series) -> pd.Series:
        if pd.api.types.is_datetime64_any_dtype(cot.dtype):
            ky = cot.dt.strftime("%Y%m").astype("string")
        else:
            ky = cot.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
        ky = ky.where(ky.str.fullmatch(r"[0-9]{6}", na=False))
        ngay = pd.to_datetime(ky, format="%Y%m", errors="coerce")
        if ngay.isna().any():
            so_loi = int(ngay.isna().sum())
            raise DuLieuKhongHopLeError(f"{self.ten}: period có {so_loi} ô thiếu hoặc sai YYYYMM")
        return ngay

    def _chuyen_ma_nuoc(self, cot: pd.Series) -> pd.Series:
        ma = cot.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
        sai = ma.notna() & ~ma.str.fullmatch(r"[0-9]{1,3}", na=False)
        if sai.any():
            raise DuLieuKhongHopLeError(
                f"{self.ten}: {cot.name} có {int(sai.sum())} mã ngoài dạng 1 đến 3 chữ số"
            )
        return ma.str.zfill(3)

    @staticmethod
    def _doc_so(cot: pd.Series) -> pd.Series:
        la_boolean = cot.astype("string").isin(("True", "False"))
        so = pd.to_numeric(cot.mask(la_boolean), errors="coerce").astype("float64")
        return so.where(np.isfinite(so))

    @staticmethod
    def _dem_o_doi(truoc: pd.Series, sau: pd.Series) -> int:
        return int((truoc.notna() & ~truoc.eq(sau).fillna(False)).sum())

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Chuẩn hóa kiểu và gắn cờ lệch số lượng trên một bảng mới.

        Tham so:
            bang: các giao dịch sau bước giữ dòng gộp.
        Tra ve:
            Cùng các dòng, với kỳ đầu tháng, mã ba chữ số, số lượng đã chuẩn hóa,
            cột thang, cờ co_lech_so_luong và hai số đếm kieu_sai, gia_tri_thieu.
        Ngoai le:
            DuLieuKhongHopLeError: khi thiếu cột, bảng rỗng hoặc có khóa sai định dạng.
        """
        self.kiem_tra_cot(bang, self.COT_BAT_BUOC, cot_can_gia_tri=("period",))
        cot_moi = {"period": self._chuyen_ky(bang["period"])}
        for ten_cot in self.COT_MA_NUOC:
            cot_moi[ten_cot] = self._chuyen_ma_nuoc(bang[ten_cot])

        net_wgt = self._doc_so(bang["netWgt"])
        qty = self._doc_so(bang["qty"])
        don_vi = self._doc_so(bang["qtyUnitCode"])
        kg_bang_khong = net_wgt.eq(0)
        don_vi_thieu = don_vi.eq(self.ma_don_vi_thieu)

        cot_moi["netWgt"] = net_wgt.where(net_wgt.gt(0))
        cot_moi["qty"] = qty.where(qty.ge(0))
        ma_hop_le = don_vi.gt(0) & don_vi.lt(2**63) & don_vi.mod(1).eq(0)
        cot_moi["qtyUnitCode"] = don_vi.where(ma_hop_le).astype("Int64")

        so_khoi_luong_bang_khong = int(kg_bang_khong.sum())
        so_ma_don_vi_thieu = int(don_vi_thieu.sum())
        gia_tri_thieu = so_khoi_luong_bang_khong + so_ma_don_vi_thieu
        kieu_sai = sum(self._dem_o_doi(bang[ten], gia_tri) for ten, gia_tri in cot_moi.items())
        kieu_sai -= gia_tri_thieu
        co_so_sanh = (
            cot_moi["qtyUnitCode"].eq(self.ma_don_vi_kg).fillna(False)
            & cot_moi["qty"].gt(0)
            & cot_moi["netWgt"].notna()
        )
        chenh_lech = (cot_moi["qty"] - cot_moi["netWgt"]).abs()
        vuot_nguong = chenh_lech.gt(self.ty_le_lech_so_luong * cot_moi["netWgt"])
        cot_moi["co_lech_so_luong"] = vuot_nguong.astype("boolean").where(co_so_sanh)
        cot_moi["thang"] = cot_moi["period"].dt.to_period("M")
        nhat_ky.info(
            "%s: %d ô chuẩn hóa kiểu, %d netWgt bằng 0 và %d mã đơn vị chuyển thành thiếu; "
            "%d/%d dòng so được có lệch số lượng",
            self.ten,
            kieu_sai,
            so_khoi_luong_bang_khong,
            so_ma_don_vi_thieu,
            int((co_so_sanh & vuot_nguong).sum()),
            int(co_so_sanh.sum()),
        )
        return self.ghi_thong_ke(
            bang.assign(**cot_moi), kieu_sai=kieu_sai, gia_tri_thieu=gia_tri_thieu
        )


# ======================================================================
# KHOI: BuocChuanHoaDanhMuc (lop con BuocLamSach) | Phu trach: Huyen | Viec: V12
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
KHOA_GHEP = ["period", "ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban"]
COT_TUY_CHON = ["su_kien_hieu_luc"]
COT_GIU = [
    "period",
    "thang",
    "ma_iso3_nuoc_nhap",
    "ten_nuoc_bao_cao",
    "partnerCode",
    "ma_iso3_nuoc_ban",
    "ten_doi_tac",
    "doi_tac_la_quoc_gia",
    "nguon_cung",
    "classificationCode",
    "co_so_gia",
    "primaryValue",
    "cifvalue",
    "fobvalue",
    "netWgt",
    "isNetWgtEstimated",
    "qtyUnitCode",
    "qty",
    "co_lech_so_luong",
    "nhom_thu_nhap",
    "vung",
    "dan_so",
    "giai_doan",
    "xuat_chia_nhap",
    "la_xuat_khau_rong",
]


class KiemDauVaoMixin:
    """Mixin kiểm bảng đầu vào (không rỗng, đủ ``COT_BAT_BUOC``) và chuẩn hóa cờ boolean."""

    COT_BAT_BUOC: tuple[str, ...] = ()

    def kiem_dau_vao(self, bang: pd.DataFrame) -> None:
        """Kiểm tra bảng không rỗng và có đủ mọi cột bắt buộc.
        Tham so: bang: Bảng dữ liệu cần kiểm tra.
        Ngoai le: BangRongError: Khi bảng rỗng.
                  ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``."""
        ten_lop = type(self).__name__
        if bang.empty:
            raise BangRongError(f"{ten_lop}: bảng đầu vào rỗng")
        thieu = [cot for cot in self.COT_BAT_BUOC if cot not in bang.columns]
        if thieu:
            raise ThieuCotError(f"{ten_lop}: thiếu cột bắt buộc {thieu}")

    @staticmethod
    def la_dung(cot: pd.Series) -> pd.Series:
        """Chuẩn hóa cột cờ (bool, chuỗi ``'true'``/``'false'``, NaN) về kiểu ``bool``.
        Tham so: cot: Cột cờ cần chuẩn hóa (ví dụ ``isNetWgtEstimated``).
        Tra ve: Series kiểu ``bool`` cùng chỉ số (giá trị thiếu quy ước ``False``)."""
        return cot.astype(str).str.strip().str.lower().eq("true")


class BuocChuanHoaDanhMuc(KiemDauVaoMixin, BuocLamSach):
    """Gộp đối tác vùng thành nguồn khác và ghi cơ sở giá (CIF/FOB)."""

    COT_BAT_BUOC = ("partnerCode", "ma_iso3_nuoc_ban", "primaryValue")
    DONG_NHAP = "M"
    SAI_SO_TIEN = 0.5

    def __init__(
        self,
        ma_doi_tac_vung: Iterable[int | str],
        nhan_nguon_khac: str = "NGUON_KHAC",
    ) -> None:
        """Khởi tạo bước chuẩn hóa danh mục.
        Tham so:
            ma_doi_tac_vung: Danh sách mã Comtrade đối tác vùng (``danh_muc.ma_doi_tac_vung``).
            nhan_nguon_khac: Nhãn thay thế ở cột ``nguon_cung`` (mặc định ``"NGUON_KHAC"``).
        """
        super().__init__()
        self._ma_doi_tac_vung = set()
        for ma in ma_doi_tac_vung:
            ma_3_ky_tu = str(ma).zfill(3)
            self._ma_doi_tac_vung.add(ma_3_ky_tu)
        self.nhan_nguon_khac = nhan_nguon_khac

    @property
    def ten(self) -> str:
        """Trả về tên ngắn của bước để ghi nhật ký."""
        return "chuan_hoa_danh_muc"

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocChuanHoaDanhMuc":
        """Dựng đối tượng từ mục ``danh_muc`` trong ``cau_hinh.yaml``.
        Tham so: cau_hinh: Đối tượng cấu hình truy cập theo khóa.
        Tra ve: Đối tượng ``BuocChuanHoaDanhMuc`` đã nạp đủ tham số."""
        muc = cau_hinh["danh_muc"]
        return cls(
            ma_doi_tac_vung=muc["ma_doi_tac_vung"],
            nhan_nguon_khac=muc["nhan_nguon_khac"],
        )

    def __repr__(self) -> str:
        """Trả về chuỗi biểu diễn dạng lời gọi khởi tạo."""
        return (
            f"BuocChuanHoaDanhMuc(ma_doi_tac_vung={sorted(self._ma_doi_tac_vung)!r}, "
            f"nhan_nguon_khac={self.nhan_nguon_khac!r})"
        )

    def _la_quoc_gia(self, bang: pd.DataFrame, la_nhap: pd.Series) -> pd.Series:
        """Xác định các dòng có đối tác là quốc gia (không thuộc mã vùng).
        Tham so:
            bang: Bảng dữ liệu đã chuẩn hóa kiểu.
            la_nhap: Mặt nạ boolean đánh dấu dòng nhập khẩu.
        Tra ve: Series kiểu ``bool``, True khi đối tác có ISO-3 và không nằm trong mã vùng."""
        if "ma_iso3_nuoc_nhap" in bang.columns:
            iso_doi_tac = bang["ma_iso3_nuoc_ban"].where(la_nhap, bang["ma_iso3_nuoc_nhap"])
        else:
            iso_doi_tac = bang["ma_iso3_nuoc_ban"]
        ma_doi_tac = bang["partnerCode"].astype(str).str.zfill(3)
        return iso_doi_tac.notna() & ~ma_doi_tac.isin(self._ma_doi_tac_vung)

    def _co_so_gia(self, bang: pd.DataFrame, la_nhap: pd.Series) -> np.ndarray:
        """Xác định cơ sở giá ``CIF``/``FOB`` của ``primaryValue`` (nhập ưu tiên CIF, xuất ưu tiên FOB).
        Tham so:
            bang: Bảng dữ liệu đầu vào.
            la_nhap: Mặt nạ boolean đánh dấu dòng nhập khẩu.
        Tra ve: Mảng chuỗi gồm ``"CIF"``, ``"FOB"`` hoặc ``"khac"``."""
        gia_tri = pd.to_numeric(bang["primaryValue"], errors="coerce")

        if "cifvalue" in bang.columns:
            cif = pd.to_numeric(bang["cifvalue"], errors="coerce")
        else:
            cif = pd.Series(np.nan, index=bang.index)

        if "fobvalue" in bang.columns:
            fob = pd.to_numeric(bang["fobvalue"], errors="coerce")
        else:
            fob = pd.Series(np.nan, index=bang.index)

        # Dùng isclose để chịu sai số làm tròn tiền tệ; > 0 tránh khớp nhầm giá trị 0
        khop_cif = np.isclose(gia_tri, cif, rtol=0, atol=self.SAI_SO_TIEN) & (cif > 0)
        khop_fob = np.isclose(gia_tri, fob, rtol=0, atol=self.SAI_SO_TIEN) & (fob > 0)

        dieu_kien = [la_nhap & khop_cif, khop_fob, khop_cif]
        nhan = ["CIF", "FOB", "CIF"]
        return np.select(dieu_kien, nhan, default="khac")

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Thêm ``doi_tac_la_quoc_gia``, ``nguon_cung`` và ``co_so_gia`` (gộp vùng vào ``nhan_nguon_khac``).
        Tham so: bang: Bảng sau ``BuocChuyenKieu`` (không bị sửa tại chỗ).
        Tra ve: Bảng mới có thêm ba cột chuẩn hóa danh mục.
        Ngoai le:
            BangRongError: Khi bảng đầu vào rỗng.
            ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``."""
        self.kiem_dau_vao(bang)

        if "flowCode" in bang.columns:
            la_nhap = bang["flowCode"] == self.DONG_NHAP
        else:
            la_nhap = pd.Series(True, index=bang.index)

        la_quoc_gia = self._la_quoc_gia(bang, la_nhap)
        la_vung_nhap = la_nhap & ~la_quoc_gia
        nguon_cung = bang["ma_iso3_nuoc_ban"].where(~la_vung_nhap, self.nhan_nguon_khac)
        co_so = self._co_so_gia(bang, la_nhap)

        nhat_ky.info(
            "%s: vào=%d ra=%d; %d dòng nhập có đối tác vùng gộp vào %s; CIF=%d, FOB=%d",
            self.ten,
            len(bang),
            len(bang),
            int(la_vung_nhap.sum()),
            self.nhan_nguon_khac,
            int((co_so == "CIF").sum()),
            int((co_so == "FOB").sum()),
        )
        return bang.assign(
            doi_tac_la_quoc_gia=la_quoc_gia.to_numpy(dtype=bool),
            nguon_cung=nguon_cung,
            co_so_gia=co_so,
        )


# ======================================================================
# KHOI: BuocGhepNguonPhu (lop con BuocLamSach) | Phu trach: Huyen | Viec: V12
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
class BuocGhepNguonPhu(KiemDauVaoMixin, BuocLamSach):
    """Chuyển bảng dài 3 nguồn thành bảng rộng giữ các dòng nhập khẩu mã chính (1006).
    Ghép thêm cột từ nhập khẩu mã phụ (100630) và xuất khẩu mã chính (1006) theo cùng cặp 
    (tháng, nước nhập, nước bán). Không cộng gộp mã 1006 với 100630 để tránh đếm lặp."""

    COT_BAT_BUOC = (*KHOA_GHEP, "flowCode", "cmdCode", "primaryValue", "netWgt", "isNetWgtEstimated")
    KHOA_NAM: ClassVar[list[str]] = ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "nam"]
    COT_SO_LIEU: ClassVar[list[str]] = ["primaryValue", "netWgt", "isNetWgtEstimated"]

    def __init__(self, ma_chinh: str = "1006", ma_phu: str = "100630", ty_so_xuat_nhap_toi_thieu: float = 1.0) -> None:
        """Khởi tạo bước ghép nguồn phụ.

        Tham so:
            ma_chinh: Mã HS bảng chính (nhập khẩu), mặc định ``"1006"``.
            ma_phu: Mã HS nguồn phụ nhập khẩu (gạo xát/trắng), mặc định ``"100630"``.
            ty_so_xuat_nhap_toi_thieu: Ngưỡng cán cân xuất/nhập để xác định nước xuất khẩu ròng
                (đọc từ ``nguong.ty_so_xuat_nhap_toi_thieu``, mặc định ``1.0``).
        """
        super().__init__()
        self.ma_chinh = str(ma_chinh)
        self.ma_phu = str(ma_phu)
        self.ty_so_xuat_nhap_toi_thieu = float(ty_so_xuat_nhap_toi_thieu)

    @property
    def ten(self) -> str:
        """Trả về tên ngắn của bước để ghi nhật ký."""
        return "ghep_nguon_phu"

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocGhepNguonPhu":
        """Dựng đối tượng từ mục ``du_lieu`` và ``nguong`` trong ``cau_hinh.yaml``.
        Tham so: cau_hinh: Đối tượng cấu hình truy cập theo khóa như từ điển.
        Tra ve: Đối tượng ``BuocGhepNguonPhu`` đã nạp đủ tham số."""
        dl = cau_hinh["du_lieu"]
        nguong = cau_hinh["nguong"]
        return cls(
            ma_chinh=dl["ma_hs_thi_phan"],
            ma_phu=dl["ma_hs_phu_thuoc"],
            ty_so_xuat_nhap_toi_thieu=nguong["ty_so_xuat_nhap_toi_thieu"],
        )
    
    def __repr__(self) -> str:
        """Trả về chuỗi biểu diễn đối tượng dạng lời gọi khởi tạo.

        Tra ve:
            str: Chuỗi mô tả ``ma_chinh``, ``ma_phu`` và ``ty_so_xuat_nhap_toi_thieu``.
        """
        return (
            f"BuocGhepNguonPhu(ma_chinh={self.ma_chinh!r}, ma_phu={self.ma_phu!r}, "
            f"ty_so_xuat_nhap_toi_thieu={self.ty_so_xuat_nhap_toi_thieu!r})"
        )

    @staticmethod
    def kiem_tra_khoa(bang: pd.DataFrame, ten_nguon: str) -> None:
        """Kiểm tra khóa ghép ``KHOA_GHEP`` là duy nhất trong từng nguồn.

        Tham so:
            bang (pd.DataFrame): Bảng dữ liệu của một nguồn riêng lẻ.
            ten_nguon (str): Tên nguồn để đưa vào thông báo lỗi khi phát hiện trùng khóa.

        Ngoai le:
            KhoaTrungError: Khi tồn tại ít nhất hai dòng trùng khóa ghép.
        """
        so_trung = int(bang.duplicated(KHOA_GHEP).sum())
        if so_trung:
            raise KhoaTrungError(f"Nguồn {ten_nguon}: {so_trung} dòng trùng khóa {KHOA_GHEP}")

    def _tach_nguon(self, bang: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Tách bảng dài thành 3 bảng con (nhập mã chính, nhập mã phụ, xuất mã chính) và kiểm trùng khóa.

        Tham so:
            bang (pd.DataFrame): Bảng dữ liệu dài đã chuẩn hóa danh mục.

        Tra ve:
            tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]: Bộ ba ``(chinh, phu, xuat)``.

        Ngoai le:
            BangRongError: Khi không có dòng nhập khẩu mã chính (``ma_chinh``).
            KhoaTrungError: Khi một trong ba bảng con bị trùng khóa ``KHOA_GHEP``.
        """
        ma_hang = bang["cmdCode"].astype(str)
        chinh = bang[(bang["flowCode"] == "M") & (ma_hang == self.ma_chinh)].copy()  # .copy() vì chinh sẽ bị thay đổi ở các bước sau, tránh thay đổi bang gốc
        phu = bang[(bang["flowCode"] == "M") & (ma_hang == self.ma_phu)]
        xuat = bang[(bang["flowCode"] == "X") & (ma_hang == self.ma_chinh)]
        if chinh.empty:
            raise BangRongError(f"{self.ten}: không có dòng nhập khẩu mã {self.ma_chinh}")
        for ten, phan in ((f"nhập {self.ma_chinh}", chinh), (f"nhập {self.ma_phu}", phu), (f"xuất {self.ma_chinh}", xuat)):
            self.kiem_tra_khoa(phan, ten)
        return chinh, phu, xuat

    def _gan_can_can_thuong_mai(self, chinh: pd.DataFrame, xuat: pd.DataFrame) -> pd.DataFrame:
        """Tính tỷ số xuất/nhập cả kỳ theo từng nước và gắn cờ nước xuất khẩu ròng.

        Giữ ``NaN`` ở cột ``xuat_chia_nhap`` với nước không tự khai xuất khẩu để
        ``BuocLapLuoiThang`` ở bước sau tự dự phòng sang số gương.

        Tham so:
            chinh (pd.DataFrame): Bảng dòng nhập khẩu mã chính.
            xuat (pd.DataFrame): Bảng dòng xuất khẩu mã chính.

        Tra ve:
            pd.DataFrame: Bảng ``chinh`` được bổ sung hai cột ``xuat_chia_nhap`` (float)
            và ``la_xuat_khau_rong`` (bool).
        """
        nhap_nuoc = chinh.groupby("ma_iso3_nuoc_nhap")["primaryValue"].sum()
        xuat_nuoc = xuat.groupby("ma_iso3_nuoc_ban")["primaryValue"].sum()
        ty_so_nuoc = xuat_nuoc / nhap_nuoc.replace(0.0, np.nan)

        xuat_chia_nhap = chinh["ma_iso3_nuoc_nhap"].map(ty_so_nuoc)
        la_rong = xuat_chia_nhap.gt(self.ty_so_xuat_nhap_toi_thieu).fillna(False)
        return chinh.assign(xuat_chia_nhap=xuat_chia_nhap, la_xuat_khau_rong=la_rong.astype(bool))

    def _chon_cot_chinh(self, chinh: pd.DataFrame) -> pd.DataFrame:
        """Lọc giữ các cột cần thiết (``COT_GIU``, ``COT_TUY_CHON``) và đổi tên cột nước theo vai trò nhập khẩu.

        Tham so:
            chinh (pd.DataFrame): Bảng nhập khẩu mã chính sau khi gắn cán cân thương mại.

        Tra ve:
            pd.DataFrame: Bảng gọn chỉ còn cột dùng cho các bước sau, đã đổi ``ten_nuoc_bao_cao``
            thành ``ten_nuoc_nhap`` và ``ten_doi_tac`` thành ``ten_nuoc_ban``.
        """
        cot_lay = [c for c in COT_GIU if c in chinh.columns] + [c for c in COT_TUY_CHON if c in chinh.columns]
        return chinh[cot_lay].rename(columns={"ten_nuoc_bao_cao": "ten_nuoc_nhap", "ten_doi_tac": "ten_nuoc_ban"})

    def _ghep_100630(self, chinh: pd.DataFrame, phu: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Ghép số liệu nhập khẩu mã phụ (100630) vào bảng chính theo khóa ``KHOA_GHEP``.

        Dòng có mã 1006 nhưng vắng mã 100630 được điền ``0.0`` cho giá trị và khối lượng.

        Tham so:
            chinh (pd.DataFrame): Bảng nhập khẩu mã chính đã chọn cột.
            phu (pd.DataFrame): Bảng nhập khẩu mã phụ (100630).

        Tra ve:
            tuple[pd.DataFrame, int]: ``(ket_qua, so_mo_coi)``, gồm bảng sau khi ghép thêm
            ``gia_tri_100630``, ``kl_100630``, ``kl_100630_uoc_tinh``, ``co_dong_100630`` và số dòng
            mã phụ không khớp được.
        """
        cot_phu = phu[KHOA_GHEP + self.COT_SO_LIEU].rename(
            columns={
                "primaryValue": "gia_tri_100630",
                "netWgt": "kl_100630",
                "isNetWgtEstimated": "kl_100630_uoc_tinh",
            }
        )
        ket_qua = chinh.merge(cot_phu, on=KHOA_GHEP, how="left", validate="one_to_one", indicator="_nguon_phu")
        # Dòng khớp cả 2 bảng là "both", dòng chỉ có ở bảng chính là "left_only"
        ket_qua["co_dong_100630"] = ket_qua["_nguon_phu"] == "both"
        khong_co = ket_qua["_nguon_phu"] == "left_only"
        ket_qua.loc[khong_co, ["gia_tri_100630", "kl_100630"]] = 0.0
        # Giữ cờ ước tính của mã 100630: khối lượng ước tính cho đơn giá sai, làm lệch ranh giới basmati
        ket_qua["kl_100630_uoc_tinh"] = self.la_dung(ket_qua["kl_100630_uoc_tinh"])
        ket_qua = ket_qua.drop(columns="_nguon_phu")

        so_mo_coi = len(phu) - int(ket_qua["co_dong_100630"].sum())
        return ket_qua, so_mo_coi

    def _he_so_xuat_nam(self, xuat: pd.DataFrame) -> pd.DataFrame:
        """Tính hệ số quy đổi khối lượng khai thật (kg/USD) của nước xuất theo từng năm.

        Chỉ dùng các giao dịch xuất khẩu có khối lượng, giá trị dương và không bị ước tính.

        Tham so:
            xuat (pd.DataFrame): Bảng dòng xuất khẩu mã chính.

        Tra ve:
            pd.DataFrame: Bảng gồm khóa ``KHOA_NAM`` (``ma_iso3_nuoc_nhap``, ``ma_iso3_nuoc_ban``,
            ``nam``) và cột ``he_so_xuat_nam`` (float); trả về bảng rỗng đúng cột nếu không có dòng hợp lệ.
        """
        la_uoc_tinh = self.la_dung(xuat["isNetWgtEstimated"])
        khai_that = (xuat["netWgt"] > 0) & (xuat["primaryValue"] > 0) & (~la_uoc_tinh)
        bang_that = xuat[khai_that].copy()

        if bang_that.empty:
            return pd.DataFrame(columns=self.KHOA_NAM + ["he_so_xuat_nam"])

        bang_that["nam"] = bang_that["period"].dt.year
        tong = bang_that.groupby(self.KHOA_NAM, as_index=False)[["netWgt", "primaryValue"]].sum()
        tong["he_so_xuat_nam"] = tong["netWgt"] / tong["primaryValue"]
        return tong[self.KHOA_NAM + ["he_so_xuat_nam"]]

    def _ghep_xuat(self, ket_qua: pd.DataFrame, xuat: pd.DataFrame) -> pd.DataFrame:
        """Ghép số liệu xuất khẩu đối ứng theo tháng và hệ số xuất khẩu khai thật theo năm.

        Tham so:
            ket_qua (pd.DataFrame): Bảng nhập khẩu sau bước ghép mã phụ.
            xuat (pd.DataFrame): Bảng dòng xuất khẩu mã chính.

        Tra ve:
            pd.DataFrame: Bảng được bổ sung ``gia_tri_xuat``, ``kl_xuat``, ``kl_xuat_uoc_tinh``,
            ``co_dong_xuat`` và ``he_so_xuat_nam``.
        """
        cot_xuat = xuat[KHOA_GHEP + self.COT_SO_LIEU].rename(
            columns={
                "primaryValue": "gia_tri_xuat",
                "netWgt": "kl_xuat",
                "isNetWgtEstimated": "kl_xuat_uoc_tinh",
            }
        )
        ket_qua = ket_qua.merge(
            cot_xuat,
            on=KHOA_GHEP,
            how="left",
            validate="one_to_one",
            indicator="_nguon_xuat",
        )
        ket_qua["co_dong_xuat"] = ket_qua["_nguon_xuat"] == "both"
        ket_qua = ket_qua.drop(columns="_nguon_xuat")
        ket_qua["kl_xuat_uoc_tinh"] = self.la_dung(ket_qua["kl_xuat_uoc_tinh"])

        he_so = self._he_so_xuat_nam(xuat)
        if he_so.empty:
            ket_qua["he_so_xuat_nam"] = np.nan
            return ket_qua

        ket_qua["nam"] = ket_qua["period"].dt.year
        ket_qua = ket_qua.merge(he_so, on=self.KHOA_NAM, how="left", validate="many_to_one")
        ket_qua = ket_qua.drop(columns="nam")
        return ket_qua

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Dựng bảng rộng từ bảng dài ba nguồn mà không sửa bảng đầu vào.

        Tham so:
            bang: Bảng dài đã chuẩn hóa danh mục, chứa cột ``flowCode``, ``cmdCode`` và khóa ghép.

        Tra ve:
            Bảng rộng một dòng cho mỗi bộ ``(period, ma_iso3_nuoc_nhap, ma_iso3_nuoc_ban)`` của
            nhập khẩu mã chính, bổ sung các cột từ mã phụ (100630) và xuất khẩu mã chính (1006).

        Ngoai le:
            BangRongError: Khi bảng đầu vào rỗng hoặc không có dòng nhập khẩu mã chính.
            ThieuCotError: Khi thiếu cột bắt buộc.
            KhoaTrungError: Khi tồn tại khóa ghép trùng lặp ở bất kỳ nguồn nào.
        """
        self.kiem_dau_vao(bang)
        chinh, phu, xuat = self._tach_nguon(bang)
        chinh = self._chon_cot_chinh(self._gan_can_can_thuong_mai(chinh, xuat))
        ket_qua, so_mo_coi = self._ghep_100630(chinh, phu)
        ket_qua = self._ghep_xuat(ket_qua, xuat)

        nhat_ky.info(
            "%s: vào=%d ra=%d (nhập %s); ghép %s=%d (mồ côi=%d); ghép xuất=%d",
            self.ten, len(bang), len(ket_qua),
            self.ma_chinh, self.ma_phu,
            int(ket_qua["co_dong_100630"].sum()), so_mo_coi,
            int(ket_qua["co_dong_xuat"].sum())
        )
        return ket_qua


# ======================================================================
# KHOI: BuocHieuChinhKhoiLuong (lop con BuocLamSach) | Phu trach: Huyen | Viec: V13
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
class BuocHieuChinhKhoiLuong(KiemDauVaoMixin, BuocLamSach):
    """Hiệu chỉnh khối lượng theo thứ tự ưu tiên khai thật và gắn cờ ngoại lai Tukey.

    Thứ tự ưu tiên tính ``kl_dung`` (kg):
    1. Khối lượng nước nhập khẩu khai thật (``netWgt > 0`` và không bị UN ước tính).
    2. Giá trị nhập khẩu nhân ``he_so_xuat_nam`` (khối lượng/USD khai thật phía nước xuất cùng năm).
    3. Để thiếu (``NaN``) nếu cả hai nguồn trên đều không có; tuyệt đối không ghi đè ``netWgt``.
    """
    COT_BAT_BUOC = (*KHOA_GHEP, "primaryValue", "netWgt", "isNetWgtEstimated", "he_so_xuat_nam")
    KG_MOI_TAN = 1000.0
    SO_DON_GIA_TOI_THIEU = 4

    def __init__(self, he_so_tukey: float = 1.5) -> None:
        """Khởi tạo bước hiệu chỉnh khối lượng và lọc ngoại lai đơn giá.

        Tham so:
            he_so_tukey (float): Hệ số mở rộng ``k`` trong hàng rào Tukey (mặc định ``1.5``).
        """
        super().__init__()
        self.he_so_tukey = float(he_so_tukey)
        self._hang_rao = None

    @property
    def ten(self) -> str:
        """Trả về tên ngắn của bước để ghi nhật ký."""
        return "hieu_chinh_khoi_luong"

    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocHieuChinhKhoiLuong":
        """Dựng đối tượng từ mục ``nguong.he_so_tukey`` trong ``cau_hinh.yaml``.

        Tham so:
            cau_hinh (Mapping): Đối tượng cấu hình truy cập theo khóa như từ điển.

        Tra ve:
            BuocHieuChinhKhoiLuong: Đối tượng đã nạp hệ số Tukey từ cấu hình.
        """
        return cls(cau_hinh["nguong"]["he_so_tukey"])

    @property
    def hang_rao(self) -> tuple[float, float] | None:
        """Lấy cặp ngưỡng đơn giá hợp lệ đã tính ở lần chạy ``ap_dung`` gần nhất.

        Tra ve:
            tuple[float, float] | None: Cặp ``(nguong_duoi, nguong_tren)`` tính bằng USD/tấn,
            hoặc ``None`` nếu chưa chạy hoặc không đủ mẫu tính hàng rào.
        """
        return self._hang_rao

    def __repr__(self) -> str:
        """Trả về chuỗi biểu diễn đối tượng dạng lời gọi khởi tạo.

        Tra ve:
            str: Chuỗi mô tả ``he_so_tukey``.
        """
        return f"BuocHieuChinhKhoiLuong(he_so_tukey={self.he_so_tukey!r})"

    def _khoi_luong(
        self,
        bang: pd.DataFrame,
        gia_tri: pd.Series,
        cot_kl: str = "netWgt",
        cot_uoc_tinh: str = "isNetWgtEstimated",
    ) -> tuple[pd.Series, pd.Series]:
        """Chọn khối lượng dùng được (kg) theo thứ tự ưu tiên: nhập khẩu thật -> quy đổi từ xuất khẩu -> thiếu.

        Tham so:
            bang (pd.DataFrame): Bảng rộng sau ``BuocGhepNguonPhu``.
            gia_tri (pd.Series): Cột giá trị nhập khẩu (USD) đã ép kiểu số, cùng mã hàng với ``cot_kl``.
            cot_kl (str): Tên cột khối lượng gốc (``netWgt`` của mã 1006 hoặc ``kl_100630``).
            cot_uoc_tinh (str): Tên cột cờ ước tính đi kèm ``cot_kl``.

        Tra ve:
            tuple[pd.Series, pd.Series]: ``(kl_dung, nguon_kl)``, gồm Series khối lượng dùng được
            (float, ``NaN`` nếu thiếu) và Series nhãn nguồn (``"nhap_khau"``, ``"xuat_khau"``, ``"thieu"``).
        """
        kl_nhap = pd.to_numeric(bang[cot_kl], errors="coerce")
        he_so = pd.to_numeric(bang["he_so_xuat_nam"], errors="coerce")

        nhap_that = kl_nhap.gt(0) & ~self.la_dung(bang[cot_uoc_tinh])
        kl_tu_xuat = he_so * gia_tri
        xuat_dung = ~nhap_that & he_so.gt(0) & gia_tri.gt(0) & kl_tu_xuat.gt(0)  # dùng nguồn xuất

        kl_dung = pd.Series(np.nan, index=bang.index, dtype=float)  # khối lượng dùng được (đv: kg)
        kl_dung[nhap_that] = kl_nhap[nhap_that]
        kl_dung[xuat_dung] = kl_tu_xuat[xuat_dung]

        nguon_kl = pd.Series("thieu", index=bang.index)  # nguồn gốc giá trị trong kl_dung
        nguon_kl[nhap_that] = "nhap_khau"
        nguon_kl[xuat_dung] = "xuat_khau"

        return kl_dung, nguon_kl

    def _tinh_hang_rao(self, don_gia: pd.Series) -> tuple[float, float] | None:
        """Tính khoảng đơn giá hợp lệ (USD/tấn) theo hàng rào Tukey trên thang logarit.

        Tham so:
            don_gia (pd.Series): Cột đơn giá nhập khẩu (USD/tấn).

        Tra ve:
            tuple[float, float] | None: Cặp ``(nguong_duoi, nguong_tren)``, hoặc ``None`` nếu
            có ít hơn ``SO_DON_GIA_TOI_THIEU`` (4) đơn giá dương.
        """
        duong = don_gia[don_gia > 0]
        if len(duong) < self.SO_DON_GIA_TOI_THIEU:
            return None
        # Đơn giá lệch phải và luôn dương: lấy log để giảm lệch và tránh ngưỡng dưới bị âm, rồi exp() về lại USD/tấn
        log_gia = np.log(duong.to_numpy(dtype=np.float64))
        q1, q3 = np.quantile(log_gia, [0.25, 0.75])
        do_mo_rong = self.he_so_tukey * float(q3 - q1)
        nguong_duoi = float(np.exp(q1 - do_mo_rong))
        nguong_tren = float(np.exp(q3 + do_mo_rong))
        return nguong_duoi, nguong_tren

    def _don_gia_hop_le(self, don_gia: pd.Series) -> pd.Series:
        """Kiểm tra từng dòng xem đơn giá có nằm trong khoảng hợp lệ của hàng rào Tukey hay không.

        Cập nhật thuộc tính ``_hang_rao``; nếu không đủ mẫu tính hàng rào thì mọi đơn giá ``> 0``
        đều được xem là hợp lệ.

        Tham so:
            don_gia (pd.Series): Cột đơn giá nhập khẩu (USD/tấn).

        Tra ve:
            pd.Series: Mặt nạ boolean (dtype ``bool``), ``True`` nếu đơn giá hợp lệ.
        """
        self._hang_rao = self._tinh_hang_rao(don_gia)
        if self._hang_rao is None:
            return don_gia.gt(0)
        return don_gia.between(*self._hang_rao)  # vì hang_rao là tuple nên phải unpack

    def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Thêm ``kl_dung``, ``nguon_kl``, ``don_gia`` và ``don_gia_hop_le`` mà không sửa cột gốc.

        Tham so:
            bang (pd.DataFrame): Bảng rộng sau ``BuocGhepNguonPhu`` (không bị sửa tại chỗ).

        Tra ve:
            pd.DataFrame: Bảng mới bổ sung bốn cột khối lượng và đơn giá đã hiệu chỉnh; nếu bảng có
            ``kl_100630_uoc_tinh`` thì thêm ``kl_100630_dung`` và ``nguon_kl_100630`` theo cùng cách.

        Ngoai le:
            BangRongError: Khi bảng đầu vào rỗng.
            ThieuCotError: Khi thiếu cột trong ``COT_BAT_BUOC``.
        """
        self.kiem_dau_vao(bang)
        gia_tri = pd.to_numeric(bang["primaryValue"], errors="coerce")
        kl_dung, nguon_kl = self._khoi_luong(bang, gia_tri)
        don_gia = gia_tri.div(kl_dung.where(kl_dung > 0) / self.KG_MOI_TAN)  # tính đơn giá theo tấn
        hop_le = self._don_gia_hop_le(don_gia)

        tong_gt = float(gia_tri.sum())
        if tong_gt > 0:  # để tính tỉ trọng
            # ti_trong cho biết trong tổng số tiền giao dịch của cả bảng, bao nhiêu phần trăm khối lượng đến từ
            # nước nhập tự khai, bao nhiêu phần trăm được bù từ phía nước xuất, và bao nhiêu phần trăm vẫn bị thiếu
            ti_trong = (gia_tri.groupby(nguon_kl).sum() / tong_gt).round(4).to_dict()
            nhat_ky.info(
                "%s: vào=%d ra=%d; nguồn KL theo giá trị=%s; hàng rào Tukey=%s; %d đơn giá ngoại lai",
                self.ten,
                len(bang),
                len(bang),
                ti_trong,
                self._hang_rao,
                int((don_gia.notna() & ~hop_le).sum())
            )
        ket_qua = bang.assign(
            kl_dung=kl_dung,
            nguon_kl=nguon_kl,
            don_gia=don_gia,
            don_gia_hop_le=hop_le.to_numpy(dtype=bool),
        )
        if "kl_100630_uoc_tinh" in bang.columns:
            # Mã 100630 dùng cùng thứ tự ưu tiên; he_so_xuat_nam là hệ số của mã 1006 vì không có số xuất 100630
            gia_tri_phu = pd.to_numeric(bang["gia_tri_100630"], errors="coerce")
            kl_phu, nguon_phu = self._khoi_luong(bang, gia_tri_phu, "kl_100630", "kl_100630_uoc_tinh")
            ket_qua = ket_qua.assign(kl_100630_dung=kl_phu, nguon_kl_100630=nguon_phu)
        return ket_qua


# ======================================================================
# KHOI: <TenBuoc6> (lop con BuocLamSach) | Phu trach: <ten> | Viec: <Vxx>
# Can co (muc 10.2): cai de ap_dung
# ======================================================================
# class <TenBuoc6>(BuocLamSach):
#     """TODO: mot cau mo ta buoc nay."""


# ======================================================================
# KHOI: BoLamSach | Phu trach: Hieu | Viec: V08
# Can co (muc 10.2): quan he chua danh sach BuocLamSach; @classmethod tu_cau_hinh
# ======================================================================
class BoLamSach:
    """Chạy lần lượt các bước làm sạch trên bản sao của bảng."""

    COT_CAN_GIA_TRI = (
        "period", "flowCode", "cmdCode", "reporterCode", "partnerCode", "primaryValue",
    )

    def __init__(
        self,
        cac_buoc: Iterable[BuocLamSach] = (),
        cot_bat_buoc: Sequence[str] = (),
        cot_can_gia_tri: Sequence[str] | None = None,
    ) -> None:
        """Lưu thứ tự chạy và yêu cầu đối với bảng ban đầu.

        Tham so:
            cac_buoc: các bước theo thứ tự chạy.
            cot_bat_buoc: danh sách cột phải có ngay từ đầu.
            cot_can_gia_tri: cột phải có ít nhất một giá trị. Mặc định là các cột bắt buộc.
        """
        self._cac_buoc = tuple(cac_buoc)
        self._cot_bat_buoc = tuple(cot_bat_buoc)
        self._cot_can_gia_tri = (
            self._cot_bat_buoc if cot_can_gia_tri is None else tuple(cot_can_gia_tri)
        )

    @classmethod
    def tu_cau_hinh(
        cls, cau_hinh: CauHinh, cac_buoc: Iterable[BuocLamSach] = ()
    ) -> BoLamSach:
        """Dựng bộ làm sạch theo lược đồ Comtrade trong cấu hình.

        Tham so:
            cau_hinh: cấu hình có danh sách cột Comtrade bắt buộc.
            cac_buoc: các bước làm sạch đã khởi tạo, theo thứ tự chạy.
        Tra ve:
            Bộ làm sạch kiểm cột nhận diện và giá trị giao dịch trước khi chạy.
        Ngoai le:
            CauHinhError: khi cấu hình thiếu danh sách cột Comtrade hợp lệ.
        """
        du_lieu = cau_hinh["du_lieu"]
        cot = du_lieu.get("cot_comtrade") if isinstance(du_lieu, Mapping) else None
        if not isinstance(cot, list) or not cot or not all(isinstance(ten, str) for ten in cot):
            raise CauHinhError("du_lieu.cot_comtrade phải là danh sách tên cột không rỗng")
        return cls(cac_buoc, cot, cls.COT_CAN_GIA_TRI)

    def ap_dung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Kiểm tra đầu vào và chuyển kết quả tuần tự qua các bước làm sạch.

        Tham so:
            df: bảng đầu vào của giai đoạn làm sạch.
        Tra ve:
            Bảng mới, có kèm số đếm của lần chạy.
        Ngoai le:
            DuLieuKhongHopLeError: khi bảng, kiểu kết quả hoặc số đếm không hợp lệ.
        """
        kiem_tra_bang(df, self._cot_bat_buoc, self._cot_can_gia_tri, "Làm sạch")
        bang = df.copy(deep=True)
        bang.attrs.pop(KHOA_THONG_KE_LAM_SACH, None)
        so_dem_cac_buoc = []
        for buoc in self._cac_buoc:
            so_dong_vao = len(bang)
            bang = buoc.ap_dung(bang)
            if not isinstance(bang, pd.DataFrame):
                raise DuLieuKhongHopLeError(
                    f"Bước {buoc.ten}: ap_dung() phải trả về DataFrame, "
                    f"nhận {type(bang).__name__}"
                )
            so_dem_cac_buoc.append(bang.attrs.pop(KHOA_THONG_KE_LAM_SACH, {}))
            nhat_ky.info("Làm sạch [%s]: %d dòng vào, %d dòng ra", buoc.ten, so_dong_vao, len(bang))
        bang.attrs[KHOA_THONG_KE_LAM_SACH] = BaoCaoLamSach.tong_hop(so_dem_cac_buoc)
        return bang


# ======================================================================
# KHOI: BaoCaoLamSach | Phu trach: Hieu | Viec: V08
# Can co (muc 10.2): @property thong_ke, __repr__
# ======================================================================
class BaoCaoLamSach:
    """Báo cáo số dòng trước/sau và bốn số đếm do các bước làm sạch ghi nhận."""

    KHOA = ("gia_tri_thieu", "ban_ghi_trung", "kieu_sai", "danh_muc_chuan_hoa")

    def __init__(self, truoc: pd.DataFrame, sau: pd.DataFrame) -> None:
        """Đọc số liệu của một lần làm sạch.

        Tham so:
            truoc: bảng trước khi làm sạch, dùng ghi nhận số dòng đầu vào.
            sau: kết quả trả về từ bộ làm sạch, chứa số đếm các bước đã báo.
        """
        self._so_dong_truoc = len(truoc)
        self._so_dong_sau = len(sau)
        self._thong_ke = self.tong_hop((sau.attrs.get(KHOA_THONG_KE_LAM_SACH, {}),))

    @classmethod
    def tong_hop(cls, so_dem_cac_buoc: Iterable[Mapping[str, int]]) -> dict[str, int]:
        """Cộng số đếm theo đúng bốn khóa, mỗi khóa mặc định bằng 0.

        Tham so:
            so_dem_cac_buoc: số ô hoặc dòng được xử lý do từng bước ghi nhận.
        Tra ve:
            Từ điển bốn khóa với giá trị nguyên không âm.
        Ngoai le:
            DuLieuKhongHopLeError: khi gặp khóa lạ hoặc số đếm không hợp lệ.
        """
        tong = dict.fromkeys(cls.KHOA, 0)
        for so_dem in so_dem_cac_buoc:
            if not isinstance(so_dem, Mapping):
                raise DuLieuKhongHopLeError("Mỗi bước phải báo số đếm theo dạng từ điển")
            for khoa, so_luong in so_dem.items():
                if khoa not in tong:
                    raise DuLieuKhongHopLeError(f"Khóa thống kê làm sạch không hợp lệ: {khoa}")
                if isinstance(so_luong, bool) or not isinstance(so_luong, Integral) or so_luong < 0:
                    raise DuLieuKhongHopLeError(f"Số đếm của {khoa} phải là số nguyên không âm")
                tong[khoa] += int(so_luong)
        return tong

    @property
    def thong_ke(self) -> dict[str, int]:
        """Trả về bản sao của bốn số đếm đã được ghi nhận."""
        return self._thong_ke.copy()

    def __repr__(self) -> str:
        """Mô tả số dòng đầu vào, đầu ra và thống kê của lần làm sạch."""
        return (
            f"{type(self).__name__}(so_dong_truoc={self._so_dong_truoc}, "
            f"so_dong_sau={self._so_dong_sau}, thong_ke={self._thong_ke!r})"
        )


# ======================================================================
# KHOI: ham cong khai (muc 5.2) - vo mong: tao doi tuong lop roi goi phuong thuc
# ======================================================================


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Kiểm tra và chạy các bước làm sạch trên bản sao của bảng.

    Tham so:
        df: bảng đầu vào của giai đoạn làm sạch.
    Tra ve:
        Bảng mới sau khi chạy các bước đã đăng ký.
    Ngoai le:
        CauHinhError: khi thiếu tệp hoặc mục cấu hình cần dùng.
        DuLieuKhongHopLeError: khi bảng đầu vào hoặc số đếm không hợp lệ.
    """
    cau_hinh = CauHinh.tu_tep(DUONG_DAN_CAU_HINH)
    return BoLamSach.tu_cau_hinh(cau_hinh).ap_dung(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Trả về số ô hoặc dòng được các bước làm sạch ghi nhận.

    Tham so:
        truoc: bảng trước khi làm sạch.
        sau: bảng do bộ làm sạch trả về, còn kèm số đếm của lần chạy.
    Tra ve:
        Từ điển gồm gia_tri_thieu, ban_ghi_trung, kieu_sai và danh_muc_chuan_hoa.
        Khóa chưa có bước nào báo số đếm có giá trị 0.
    Ngoai le:
        DuLieuKhongHopLeError: khi số đếm đã ghi không hợp lệ.
    """
    return BaoCaoLamSach(truoc, sau).thong_ke
