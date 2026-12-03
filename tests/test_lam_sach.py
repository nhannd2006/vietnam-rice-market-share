"""Kiểm thử phần làm sạch của Huyền; chép vào ``tests/test_lam_sach.py`` khi gộp.

Dữ liệu dựng ngay trong tệp (vài dòng, đáp số tính tay), không cần thư mục data/.
"""

import numpy as np
import pandas as pd
import pytest

from thi_phan_gao.lam_sach import (
    BuocChuanHoaDanhMuc,
    BuocGhepNguonPhu,
    BuocHieuChinhKhoiLuong,
)
from thi_phan_gao.lop_co_so import BangRongError, KhoaTrungError, ThieuCotError


def dong_goc(
    chieu: str,
    ma_hs: str,
    nuoc_nhap: str,
    nuoc_ban: str,
    thang: str,
    gia_tri: float,
    kl: float = np.nan,
    uoc: bool = False,
) -> dict:
    """Một dòng Comtrade sau BuocChuyenKieu, đủ cột cho BuocGhepNguonPhu."""
    return {
        "flowCode": chieu,
        "cmdCode": ma_hs,
        "ma_iso3_nuoc_nhap": nuoc_nhap,
        "ma_iso3_nuoc_ban": nuoc_ban,
        "period": pd.Timestamp(thang),
        "primaryValue": float(gia_tri),
        "netWgt": kl,
        "isNetWgtEstimated": uoc,
    }


@pytest.fixture
def bang_ba_nguon() -> pd.DataFrame:
    """Bảng ba nguồn: 5 dòng nhập 1006, 1 dòng nhập 100630, 3 dòng xuất 1006."""
    cac_dong = [
        dong_goc("M", "1006", "IDN", "VNM", "2023-01-01", 100, 50_000, True),
        dong_goc("M", "1006", "IDN", "VNM", "2023-02-01", 200),
        dong_goc("M", "1006", "IDN", "THA", "2023-01-01", 300, 100_000),
        dong_goc("M", "1006", "IDN", "OTH", "2023-01-01", 50),
        dong_goc("M", "1006", "VNM", "IDN", "2023-01-01", 10),
        dong_goc("M", "100630", "IDN", "THA", "2023-01-01", 120, 40_000),
        dong_goc("X", "1006", "IDN", "VNM", "2023-01-01", 110, 55_000),
        dong_goc("X", "1006", "IDN", "VNM", "2023-02-01", 190, 95_000),
        dong_goc("X", "1006", "IDN", "THA", "2023-01-01", 280),
    ]
    return pd.DataFrame(cac_dong)


@pytest.fixture
def buoc_ghep() -> BuocGhepNguonPhu:
    return BuocGhepNguonPhu(ma_chinh="1006", ma_phu="100630", ty_so_xuat_nhap_toi_thieu=1.0)


@pytest.fixture
def bang_danh_muc() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "flowCode": ["M", "M", "M", "X", "M", "X", "M", "X"],
            "partnerCode": ["704", "490", "5", "360", "704", "360", "704", "360"],
            "ma_iso3_nuoc_nhap": ["IDN"] * 8,
            "ma_iso3_nuoc_ban": ["VNM", np.nan, np.nan, "VNM", "VNM", "VNM", "VNM", "VNM"],
            "primaryValue": [10.0, 5.0, 7.0, 9.0, 8.0, 12.0, 6.0, 6.0],
            "cifvalue": [10.0, 5.0, 0.0, 0.0, 10.0, 12.0, 6.0, 6.0],
            "fobvalue": [0.0, 0.0, 7.0, 9.0, 8.0, 10.0, 6.0, 6.0],
        }
    )


# ----- BuocChuanHoaDanhMuc -----


def test_chuan_hoa_danh_muc_gop_doi_tac_vung(bang_danh_muc):
    buoc = BuocChuanHoaDanhMuc([490], "NGUON_KHAC")
    ket_qua = buoc.ap_dung(bang_danh_muc)
    assert list(ket_qua["doi_tac_la_quoc_gia"][:4]) == [True, False, False, True]
    assert list(ket_qua["nguon_cung"][:4]) == ["VNM", "NGUON_KHAC", "NGUON_KHAC", "VNM"]


def test_chuan_hoa_danh_muc_co_so_gia(bang_danh_muc):
    ket_qua = BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc)
    assert list(ket_qua["co_so_gia"][:4]) == ["CIF", "CIF", "FOB", "FOB"]


def test_chuan_hoa_danh_muc_co_so_gia_khi_hai_cot_cung_duong(bang_danh_muc):
    # Dòng 4 nhập: giá trị 8 trùng FOB dù CIF cũng dương. Dòng 5 xuất: 12 trùng CIF.
    # Dòng 6 nhập và dòng 7 xuất: CIF bằng FOB bằng giá trị, xếp theo chiều dòng.
    ket_qua = BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc)
    assert list(ket_qua["co_so_gia"][4:]) == ["FOB", "CIF", "CIF", "FOB"]


def test_chuan_hoa_danh_muc_co_so_gia_khong_trung_cot_nao(bang_danh_muc):
    bang_danh_muc.loc[0, "primaryValue"] = 999.0
    ket_qua = BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc)
    assert ket_qua.loc[0, "co_so_gia"] == "khac"


def test_chuan_hoa_danh_muc_repr_go_lai_duoc():
    buoc = BuocChuanHoaDanhMuc([490, 5], "NGUON_KHAC")
    lai = eval(repr(buoc))
    assert repr(lai) == repr(buoc) and lai.nhan_nguon_khac == "NGUON_KHAC"


def test_chuan_hoa_danh_muc_ma_vung_thieu_so_0_dau(bang_danh_muc):
    bang_danh_muc.loc[2, "partnerCode"] = "005"
    bang_danh_muc.loc[2, "ma_iso3_nuoc_ban"] = "XXX"
    ket_qua = BuocChuanHoaDanhMuc(["5"], "NGUON_KHAC").ap_dung(bang_danh_muc)
    assert not ket_qua.loc[2, "doi_tac_la_quoc_gia"]


def test_chuan_hoa_danh_muc_khong_doi_so_dong_va_dau_vao(bang_danh_muc):
    truoc = bang_danh_muc.copy()
    ket_qua = BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc)
    assert len(ket_qua) == len(truoc)
    pd.testing.assert_frame_equal(bang_danh_muc, truoc)
    assert "nguon_cung" not in bang_danh_muc.columns


def test_chuan_hoa_danh_muc_bang_rong(bang_danh_muc):
    with pytest.raises(BangRongError):
        BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc.iloc[0:0])


def test_chuan_hoa_danh_muc_thieu_cot(bang_danh_muc):
    with pytest.raises(ThieuCotError):
        BuocChuanHoaDanhMuc([490], "NGUON_KHAC").ap_dung(bang_danh_muc.drop(columns="partnerCode"))


# ----- BuocGhepNguonPhu -----


def test_ghep_nguon_phu_chi_giu_dong_nhap_chinh(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon)
    assert len(ket_qua) == 5
    assert ket_qua["primaryValue"].sum() == pytest.approx(660.0)


def test_ghep_nguon_phu_gia_tri_100630_thieu_thanh_0(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon).set_index(
        ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "period"]
    )
    assert ket_qua.loc[("IDN", "THA", pd.Timestamp("2023-01-01")), "gia_tri_100630"] == 120
    assert ket_qua.loc[("IDN", "VNM", pd.Timestamp("2023-01-01")), "gia_tri_100630"] == 0


def test_ghep_nguon_phu_xuat_dung_cap_nuoc_va_thang(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon).set_index(
        ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "period"]
    )
    mot = ket_qua.loc[("IDN", "VNM", pd.Timestamp("2023-01-01"))]
    assert mot["gia_tri_xuat"] == 110 and mot["kl_xuat"] == 55_000 and mot["co_dong_xuat"]
    khong_co = ket_qua.loc[("IDN", "OTH", pd.Timestamp("2023-01-01"))]
    assert not khong_co["co_dong_xuat"] and np.isnan(khong_co["kl_xuat"])


def test_ghep_nguon_phu_xuat_chia_nhap_la_ty_so_ca_ky_cua_nuoc(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon)
    # VNM: tự khai xuất 110 + 190 = 300, nhập 10, nên tỷ số 30 ở mọi dòng của VNM.
    assert ket_qua.loc[ket_qua["ma_iso3_nuoc_nhap"] == "VNM", "xuat_chia_nhap"].eq(30).all()
    # IDN không tự khai xuất (chỉ có nước khác khai nhập từ nó): giữ NaN.
    assert ket_qua.loc[ket_qua["ma_iso3_nuoc_nhap"] == "IDN", "xuat_chia_nhap"].isna().all()


def test_ghep_nguon_phu_dong_100630_va_khoi_luong_0_khi_khong_co_dong(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon).set_index(
        ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "period"]
    )
    co = ket_qua.loc[("IDN", "THA", pd.Timestamp("2023-01-01"))]
    khong = ket_qua.loc[("IDN", "VNM", pd.Timestamp("2023-01-01"))]
    assert co["co_dong_100630"] and co["kl_100630"] == 40_000
    assert not khong["co_dong_100630"] and khong["kl_100630"] == 0 and khong["gia_tri_100630"] == 0


def test_ghep_nguon_phu_repr_go_lai_duoc(buoc_ghep):
    lai = eval(repr(buoc_ghep))
    assert repr(lai) == repr(buoc_ghep) and lai.ty_so_xuat_nhap_toi_thieu == 1.0


def test_ghep_nguon_phu_he_so_xuat_nam_chi_tinh_so_khai_that(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon).set_index(
        ["ma_iso3_nuoc_nhap", "ma_iso3_nuoc_ban", "period"]
    )
    # (55.000 + 95.000) kg chia (110 + 190) USD = 500 kg/USD, áp cho cả hai tháng năm 2023.
    assert ket_qua.loc[
        ("IDN", "VNM", pd.Timestamp("2023-02-01")), "he_so_xuat_nam"
    ] == pytest.approx(500)
    # Nước bán THA không có khối lượng khai thật nên không có hệ số.
    assert np.isnan(ket_qua.loc[("IDN", "THA", pd.Timestamp("2023-01-01")), "he_so_xuat_nam"])


def test_ghep_nguon_phu_xuat_khau_rong(buoc_ghep, bang_ba_nguon):
    ket_qua = buoc_ghep.ap_dung(bang_ba_nguon)
    assert ket_qua.loc[ket_qua["ma_iso3_nuoc_nhap"] == "VNM", "la_xuat_khau_rong"].all()
    assert not ket_qua.loc[ket_qua["ma_iso3_nuoc_nhap"] == "IDN", "la_xuat_khau_rong"].any()


def test_ghep_nguon_phu_khong_co_xuat_khau(buoc_ghep, bang_ba_nguon):
    chi_nhap = bang_ba_nguon[bang_ba_nguon["flowCode"] == "M"]
    ket_qua = buoc_ghep.ap_dung(chi_nhap)
    assert len(ket_qua) == 5
    assert not ket_qua["co_dong_xuat"].any()
    assert ket_qua["he_so_xuat_nam"].isna().all()
    assert not ket_qua["la_xuat_khau_rong"].any()


def test_ghep_nguon_phu_khong_sua_dau_vao(buoc_ghep, bang_ba_nguon):
    truoc = bang_ba_nguon.copy()
    buoc_ghep.ap_dung(bang_ba_nguon)
    pd.testing.assert_frame_equal(bang_ba_nguon, truoc)


def test_ghep_nguon_phu_goi_hai_lan_cho_ket_qua_bang_nhau(buoc_ghep, bang_ba_nguon):
    pd.testing.assert_frame_equal(
        buoc_ghep.ap_dung(bang_ba_nguon), buoc_ghep.ap_dung(bang_ba_nguon)
    )


def test_ghep_nguon_phu_khoa_trung(buoc_ghep, bang_ba_nguon):
    trung = pd.concat([bang_ba_nguon, bang_ba_nguon.iloc[[5]]], ignore_index=True)
    with pytest.raises(KhoaTrungError):
        buoc_ghep.ap_dung(trung)


def test_ghep_nguon_phu_khong_co_dong_nhap_chinh(buoc_ghep, bang_ba_nguon):
    khong_co_chinh = bang_ba_nguon[
        ~((bang_ba_nguon["flowCode"] == "M") & (bang_ba_nguon["cmdCode"] == "1006"))
    ]
    with pytest.raises(BangRongError):
        buoc_ghep.ap_dung(khong_co_chinh)


def test_ghep_nguon_phu_thieu_cot(buoc_ghep, bang_ba_nguon):
    with pytest.raises(ThieuCotError):
        buoc_ghep.ap_dung(bang_ba_nguon.drop(columns="netWgt"))


# ----- BuocHieuChinhKhoiLuong -----


def bang_rong_hai_dong(gia_tri, kl, uoc, he_so) -> pd.DataFrame:
    n = len(gia_tri)
    return pd.DataFrame(
        {
            "period": pd.date_range("2023-01-01", periods=n, freq="MS"),
            "ma_iso3_nuoc_nhap": ["IDN"] * n,
            "ma_iso3_nuoc_ban": ["VNM"] * n,
            "primaryValue": gia_tri,
            "netWgt": kl,
            "isNetWgtEstimated": uoc,
            "he_so_xuat_nam": he_so,
        }
    )


def test_hieu_chinh_khoi_luong_uu_tien_nuoc_nhap_khai_that():
    bang = bang_rong_hai_dong([1000.0], [2000.0], [False], [0.5])
    ket_qua = BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)
    assert ket_qua.loc[0, "kl_dung"] == 2000
    assert ket_qua.loc[0, "nguon_kl"] == "nhap_khau"
    assert ket_qua.loc[0, "don_gia"] == pytest.approx(500)  # 1.000 USD chia 2 tấn


def test_hieu_chinh_khoi_luong_thay_so_uoc_tinh_bang_so_xuat_khau():
    bang = bang_rong_hai_dong([1000.0], [1500.0], [True], [0.5])
    ket_qua = BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)
    assert ket_qua.loc[0, "kl_dung"] == pytest.approx(500)  # 1.000 USD nhân 0,5 kg/USD
    assert ket_qua.loc[0, "nguon_kl"] == "xuat_khau"
    assert ket_qua.loc[0, "don_gia"] == pytest.approx(2000)


def test_hieu_chinh_khoi_luong_de_thieu_khi_khong_co_nguon():
    bang = bang_rong_hai_dong([500.0], [np.nan], [False], [np.nan])
    ket_qua = BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)
    assert ket_qua.loc[0, "nguon_kl"] == "thieu"
    assert np.isnan(ket_qua.loc[0, "kl_dung"]) and not ket_qua.loc[0, "don_gia_hop_le"]


def test_hieu_chinh_khoi_luong_khong_ghi_de_cot_goc():
    bang = bang_rong_hai_dong([1000.0, 1000.0], [1500.0, np.nan], [True, False], [0.5, 0.5])
    truoc = bang.copy()
    ket_qua = BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)
    pd.testing.assert_frame_equal(bang, truoc)
    pd.testing.assert_frame_equal(ket_qua[list(truoc.columns)], truoc)


def test_hieu_chinh_khoi_luong_gan_co_don_gia_ngoai_hang_rao_tukey():
    gia = list(np.linspace(500, 600, 20)) + [1_000_000.0]
    bang = bang_rong_hai_dong(gia, [1000.0] * 21, [False] * 21, [np.nan] * 21)  # 1 tấn mỗi dòng
    buoc = BuocHieuChinhKhoiLuong(1.5)
    ket_qua = buoc.ap_dung(bang)
    assert not ket_qua["don_gia_hop_le"].iloc[-1]
    assert ket_qua["don_gia_hop_le"].iloc[:-1].all()
    assert len(ket_qua) == 21  # dòng bất thường vẫn được giữ
    assert buoc.hang_rao is not None and buoc.hang_rao[1] < 1_000_000


def test_hieu_chinh_khoi_luong_co_uoc_tinh_viet_thua_dau_cach():
    bang = bang_rong_hai_dong([1000.0], [1500.0], [" True "], [0.5])
    assert BuocHieuChinhKhoiLuong(1.5).ap_dung(bang).loc[0, "nguon_kl"] == "xuat_khau"


def test_hieu_chinh_khoi_luong_tong_gia_tri_bang_0_khong_chia_cho_0():
    bang = bang_rong_hai_dong([0.0, 0.0], [10.0, np.nan], [False, False], [0.5, 0.5])
    ket_qua = BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)
    assert len(ket_qua) == 2 and not ket_qua["don_gia_hop_le"].any()


def test_hieu_chinh_khoi_luong_repr_go_lai_duoc():
    buoc = BuocHieuChinhKhoiLuong(1.5)
    assert repr(eval(repr(buoc))) == repr(buoc)


def test_hieu_chinh_khoi_luong_bang_rong():
    with pytest.raises(BangRongError):
        BuocHieuChinhKhoiLuong(1.5).ap_dung(bang_rong_hai_dong([], [], [], []))


def test_hieu_chinh_khoi_luong_thieu_cot():
    bang = bang_rong_hai_dong([1.0], [1.0], [False], [0.5]).drop(columns="he_so_xuat_nam")
    with pytest.raises(ThieuCotError):
        BuocHieuChinhKhoiLuong(1.5).ap_dung(bang)