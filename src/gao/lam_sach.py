from gao.lam_sach import KHOA_GHEP, COT_GIU, COT_TUY_CHON
from gao.phan_tich import COT_BAT_BUOC
import logging
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd

from .lop_co_so import BangRongError, BuocLamSach, KhoaTrungError, ThieuCotError

nhat_ky = logging.getLogger(__name__)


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

    ten = "chuan_hoa_danh_muc"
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

class BuocGhepNguonPhu(KiemDauVaoMixin, BuocLamSach):
    """Chuyển bảng dài 3 nguồn thành bảng rộng giữ các dòng nhập khẩu mã chính (1006).
    Ghép thêm cột từ nhập khẩu mã phụ (100630) và xuất khẩu mã chính (1006) theo cùng cặp 
    (tháng, nước nhập, nước bán). Không cộng gộp mã 1006 với 100630 để tránh đếm lặp."""

    ten = "ghep_nguon_phu"
    COT_BAT_BUOC = (*KHOA_GHEP, "flowCode", "cmdCode", "primaryValue", "netWgt", "isNetWgtEstimated")
    KHOA_NAM = ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "nam"]
    COT_SO_LIEU = ["primaryValue", "netWgt", "isNetWgtEstimated"]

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
    
    @classmethod
    def tu_cau_hinh(cls, cau_hinh: Mapping) -> "BuocGhepNguonPhu":
        """Dựng đối tượng từ mục ``du_lieu`` và ``nguong`` trong ``cau_hinh.yaml``.
        Tham so: cau_hinh: Đối tượng cấu hình truy cập theo khóa như từ điển.
        Tra ve: Đối tượng ``BuocGhepNguonPhu`` đã nạp đủ tham số."""
        dl = cau_hinh["du_lieu"]
        nguong = cau_hinh["nguong"]
        return cls(ma_chinh=dl["ma_hs_thi_phan"], ma_phu = dl["ma_hs_phu_thuoc"], ty_so_xuat_nhap_toi_thieu=nguong["ty_so_xuat_nhap_toi_thieu"])
    
    def __repr__(self) -> str:
        return(f"BuocGhepNguonPhu(ma_chinh={self.ma_chinh!r}, ma_phu={self.ma_phu!r}, ty_so_xuat_nhap_toi_thieu={self.ty_so_xuat_nhap_toi_thieu!r})")
    
    @staticmethod
    def kiem_tra_khoa(bang: pd.DataFrame, ten_nguon: str) -> None:
        """Kiểm tra khóa ghép ``KHOA_GHEP`` là duy nhất trong từng nguồn.
        Tham so:
            bang: Bảng dữ liệu của một nguồn riêng lẻ.
            ten_nguon: Tên nguồn để đưa vào thông báo lỗi khi phát hiện trùng khóa.
        Ngoai le:
            KhoaTrungError: Khi tồn tại ít nhất hai dòng trùng khóa ghép.
        """
        so_trung = int(bang.duplicated(KHOA_GHEP).sum())
        if so_trung:
            raise KhoaTrungError(f"Nguồn {ten_nguon}: {so_trung} dòng trùng khóa {KHOA_GHEP}")
    
    def _tach_nguon(self, bang: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Tách bảng dài thành 3 bảng: nhập mã chính, nhập mã phụ và xuất mã chính."""
        ma_hang = bang["cmdCode"].astype(str)
        chinh = bang[(bang["flowCode"] == "M") & (ma_hang == self.ma_chinh)].copy() # .copy() vì chinh sẽ bị thay đổi ở các bước sau, tránh thay đổi bang gốc
        phu = bang[(bang["flowCode"] == "M") & (ma_hang == self.ma_phu)]
        xuat = bang[(bang["flowCode"] == "X") & (ma_hang == self.ma_chinh)]
        if chinh.empty:
            raise BangRongError(f"{self.ten}: không có dòng nhập khẩu mã {self.ma_chinh}")
        for ten, phan in ((f"nhập {self.ma_chinh}", chinh), (f"nhập {self.ma_phu}", phu), (f"xuất {self.ma_chinh}", xuat)):
            self._kiem_tra_khoa(phan, ten)
        return chinh, phu, xuat
    
    def _gan_can_can_thuong_mai(self, chinh: pd.DataFrame, xuat: pd.DataFrame) -> pd.DataFrame:
        """Tính tỷ số xuất/nhập cả kỳ theo từng nước nhập và gắn cờ xuất khẩu ròng.
        Giữ ``NaN`` ở cột ``xuat_chia_nhap`` với nước không tự khai xuất khẩu để
        ``BuocLapLuoiThang`` ở bước sau tự dự phòng sang số gương.
        """
        nhap_nuoc = chinh.groupby("ma_iso3_nuoc_nhap")["primaryValue"].sum()
        xuat_nuoc = xuat.groupby("ma_iso3_nuoc_ban")["primaryValue"].sum()
        ty_so_nuoc = xuat_nuoc / nhap_nuoc.replace(0.0, np.nan)

        xuat_chia_nhap = chinh["ma_iso3_nuoc_nhap"].map(ty_so_nuoc)
        la_rong = xuat_chia_nhap.gt(self.ty_so_xuat_nhap_toi_thieu).fillna(False)
        return chinh.assign(xuat_chia_nhap = xuat_chia_nhap, la_xuat_khau_rong = la_rong.astype(bool))

    def _chon_cot_chinh(self, chinh: pd.DataFrame) -> pd.DataFrame:
        """Giữ các cột cần thiết theo ``COT_GIU`` / ``COT_TUY_CHON`` và đổi tên cột nước."""
        cot_lay = [c for c in COT_GIU if c in chinh.columns] + [c for c in COT_TUY_CHON if c in chinh.columns]
        return chinh[cot_lay].rename(columns = {"ten_nuoc_bao_cao": "ten_nuoc_nhap", "ten_doi_tac": "ten_nuoc_ban"})
    
    def _ghep_100630(self, chinh: pd.DataFrame, phu: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Ghép mã 100630; tháng có 1006 nhưng vắng 100630 điền 0.0 cho giá trị và khối lượng."""
        cot_phu = phu[KHOA_GHEP + ["primaryValue", "netWgt"]].rename( columns={"primaryValue": "gia_tri_100630", "netWgt": "kl_100630"})
        ket_qua = chinh.merge(cot_phu, on=KHOA_GHEP, how="left", validate="one_to_one", indicator="_nguon_phu")
        # Dòng khớp cả 2 bảng là "both", dòng chỉ có ở bảng chính là "left_only"
        ket_qua["co_dong_100630"] = ket_qua["_nguon_phu"] == "both"
        khong_co = ket_qua["_nguon_phu"] == "left_only"
        ket_qua.loc[khong_co, ["gia_tri_100630", "kl_100630"]] = 0.0
        ket_qua = ket_qua.drop(columns="_nguon_phu")

        so_mo_coi = len(phu) - int(ket_qua["co_dong_100630"].sum())
        return ket_qua, so_mo_coi

    def _he_so_xuat_nam(self, xuat: pd.DataFrame) -> pd.DataFrame:
        """Tính kg/USD khai thật của nước xuất theo cặp (nước nhập, nước bán, năm)."""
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
        """Ghép dòng xuất khẩu cùng cặp nước-tháng và hệ số xuất khẩu khai thật theo năm."""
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