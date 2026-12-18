"""Kiểm thử phần phân tích (``ThiTruongNhapKhau`` và ``PhanTichThiPhanGao``).

Dữ liệu dựng ngay trong tệp (vài dòng, đáp số tính tay), không cần thư mục data/.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from thi_phan_gao import tong_hop, tra_loi_cau_hoi
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lop_co_so import (
    BangRongError,
    CauHinhError,
    CoMauQuaNhoError,
    CotToanThieuError,
    DuLieuKhongHopLeError,
    ThieuCotError,
)
from thi_phan_gao.phan_tich import (
    CuongDoNhapKhau,
    NhomThiTruong,
    PhanTichThiPhanGao,
    ThiTruongNhapKhau,
)


def dong_nhap(
    nuoc_nhap: str,
    nguon: str,
    thang: str,
    gia_tri: float,
    trong_mau: bool = True,
) -> dict:
    """Một dòng dữ liệu sau làm sạch, đủ cột để dựng ThiTruongNhapKhau."""
    return {
        "ma_iso3_nuoc_nhap": nuoc_nhap,
        "nguon_cung": nguon,
        "period": pd.Timestamp(thang),
        "primaryValue": gia_tri,
        "nuoc_trong_mau": trong_mau,
    }


@pytest.fixture
def bang_hai_nuoc() -> pd.DataFrame:
    """Bảng mẫu 2 nước (PHL, IDN) qua 3 giai đoạn với đáp số tính nhẩm được."""
    return pd.DataFrame(
        [
            # Trước lệnh cấm (2023-01, 2023-02): PHL nhập 40/100 từ VNM; IDN nhập 10/100 từ VNM
            dong_nhap("PHL", "VNM", "2023-01-01", 20.0),
            dong_nhap("PHL", "THA", "2023-01-01", 30.0),
            dong_nhap("PHL", "VNM", "2023-02-01", 20.0),
            dong_nhap("PHL", "IND", "2023-02-01", 30.0),
            dong_nhap("IDN", "VNM", "2023-01-01", 10.0),
            dong_nhap("IDN", "THA", "2023-01-01", 90.0),
            # Dòng thiếu giá trị (phải bị loại, không điền 0 vào số tháng báo cáo)
            dong_nhap("IDN", "VNM", "2023-02-01", np.nan),
            # Trong lệnh cấm (2023-08): PHL nhập 60/100 từ VNM; IDN nhập 40/100 từ VNM
            dong_nhap("PHL", "VNM", "2023-08-01", 60.0),
            dong_nhap("PHL", "THA", "2023-08-01", 40.0),
            dong_nhap("IDN", "VNM", "2023-08-01", 40.0),
            dong_nhap("IDN", "THA", "2023-08-01", 60.0),
            # Sau lệnh cấm (2024-11): PHL nhập 50/100 từ VNM; IDN nhập 25/100 từ VNM
            dong_nhap("PHL", "VNM", "2024-11-01", 50.0),
            dong_nhap("PHL", "IND", "2024-11-01", 50.0),
            dong_nhap("IDN", "VNM", "2024-11-01", 25.0),
            dong_nhap("IDN", "IND", "2024-11-01", 75.0),
            # Nước ngoài mẫu (cờ False -> tach_theo_nuoc phải bỏ qua)
            dong_nhap("USA", "THA", "2023-01-01", 500.0, trong_mau=False),
        ]
    )


@pytest.fixture
def thi_truong_mau(bang_hai_nuoc: pd.DataFrame) -> dict[str, ThiTruongNhapKhau]:
    return ThiTruongNhapKhau.tach_theo_nuoc(bang_hai_nuoc, "VNM")


# ----- ThiTruongNhapKhau -----


def test_thi_truong_bo_thang_thieu_va_tinh_chi_tieu(thi_truong_mau):
    idn = thi_truong_mau["IDN"]["2023-01":"2023-06"]
    assert len(idn) == 1
    assert idn.tong_nhap == pytest.approx(100.0)
    assert idn.nhap_tu_viet_nam == pytest.approx(10.0)
    assert idn.thi_phan_viet_nam == pytest.approx(0.10)
    assert idn.trung_binh_thang == pytest.approx(100.0)
    assert idn.trung_binh_thang_viet_nam == pytest.approx(10.0)


def test_thi_truong_ep_kieu_chuoi_ngay_an_toan():
    bang = pd.DataFrame(
        {
            "period": ["2023-01-01", "2023-03-01"],
            "nguon_cung": ["VNM", "THA"],
            "primaryValue": [40.0, 60.0],
        }
    )
    tm = ThiTruongNhapKhau("PHL", bang, "VNM")
    cat = tm["2023-01":"2023-02"]
    assert len(cat) == 1
    assert cat.tong_nhap == pytest.approx(40.0)


def test_thi_truong_period_dang_so_bao_loi():
    bang = pd.DataFrame(
        {
            "period": [202101],
            "nguon_cung": ["VNM"],
            "primaryValue": [10.0],
        }
    )
    with pytest.raises(DuLieuKhongHopLeError):
        ThiTruongNhapKhau("PHL", bang, "VNM")


def test_thi_truong_period_khong_hop_le_bao_loi():
    bang = pd.DataFrame(
        {
            "period": ["khong-phai-ngay"],
            "nguon_cung": ["VNM"],
            "primaryValue": [10.0],
        }
    )
    with pytest.raises(DuLieuKhongHopLeError):
        ThiTruongNhapKhau("PHL", bang, "VNM")


def test_thi_truong_tach_theo_nuoc_chi_giu_nuoc_trong_mau(thi_truong_mau):
    assert set(thi_truong_mau) == {"PHL", "IDN"}


def test_thi_truong_cat_lat_mot_dau_va_rong(thi_truong_mau):
    phl = thi_truong_mau["PHL"]
    assert len(phl[:"2023-02"]) == 2
    assert len(phl["2023-08":]) == 2
    rong = phl["2021-01":"2021-06"]
    assert len(rong) == 0
    assert np.isnan(rong.thi_phan_viet_nam)
    assert np.isnan(rong.trung_binh_thang)


def test_thi_truong_gia_tri_theo_nguon_va_repr(thi_truong_mau):
    phl = thi_truong_mau["PHL"]
    theo_nguon = phl.gia_tri_theo_nguon()
    assert list(theo_nguon.index) == ["VNM", "IND", "THA"]
    assert theo_nguon["VNM"] == pytest.approx(150.0)
    assert "ThiTruongNhapKhau('PHL'" in repr(phl)


def test_thi_truong_ngoai_le_thieu_cot_va_chi_so_sai(thi_truong_mau):
    with pytest.raises(ThieuCotError):
        ThiTruongNhapKhau("PHL", pd.DataFrame({"period": []}), "VNM")
    with pytest.raises(ThieuCotError):
        ThiTruongNhapKhau.tach_theo_nuoc(pd.DataFrame({"ma_iso3_nuoc_nhap": ["PHL"]}), "VNM")
    with pytest.raises(DuLieuKhongHopLeError):
        _ = thi_truong_mau["PHL"]["2023-01"]


# ----- PhanTichThiPhanGao -----


def test_thi_phan_chung_va_loai_tru_nuoc(thi_truong_mau):
    # Trước lệnh cấm: (40 + 10) / (100 + 100) = 0.25; bỏ IDN thì còn 40 / 100 = 0.40
    tp_chung = PhanTichThiPhanGao.thi_phan_chung(thi_truong_mau, "2023-01", "2023-06")
    tp_bo_idn = PhanTichThiPhanGao.thi_phan_chung(
        thi_truong_mau, "2023-01", "2023-06", bo=("IDN",)
    )
    assert tp_chung == pytest.approx(0.25)
    assert tp_bo_idn == pytest.approx(0.40)


def test_thi_phan_chung_khong_co_nhap_khau_bao_loi(thi_truong_mau):
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.thi_phan_chung(thi_truong_mau, "2020-01", "2020-12")


def test_phan_giu_lai_dat_nguong_va_duoi_nguong(thi_truong_mau):
    gd = {
        "truoc": ("2023-01", "2023-06"),
        "trong": ("2023-08", "2024-09"),
        "sau": ("2024-11", "2025-12"),
    }
    # Thị phần (%): trước = 25%, trong = 50% (+25 điểm), sau = 37.5% (+12.5 điểm) -> giữ lại 0.5
    kq = PhanTichThiPhanGao.phan_giu_lai(thi_truong_mau, gd, muc_tang_toi_thieu=1.0)
    assert kq["muc_tang_diem"] == pytest.approx(25.0)
    assert kq["con_lai_diem"] == pytest.approx(12.5)
    assert kq["ti_le"] == pytest.approx(0.5)

    kq_thap = PhanTichThiPhanGao.phan_giu_lai(thi_truong_mau, gd, muc_tang_toi_thieu=30.0)
    assert np.isnan(kq_thap["ti_le"])


def test_phan_giu_lai_thieu_khoa_giai_doan(thi_truong_mau):
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.phan_giu_lai(
            thi_truong_mau, {"truoc": ("2023-01", "2023-06")}, muc_tang_toi_thieu=1.0
        )


def test_phan_ra_ba_thanh_phan_cong_bang_tong():
    kq = PhanTichThiPhanGao.phan_ra(
        vn_truoc=[20.0, 10.0],
        tong_truoc=[100.0, 100.0],
        vn_sau=[60.0, 30.0],
        tong_sau=[150.0, 50.0],
    )
    tong_ba = kq["trong_tung_nuoc"] + kq["co_cau"] + kq["tuong_tac"]
    assert kq["tong"] == pytest.approx(tong_ba)
    assert kq["tong"] == pytest.approx(kq["thi_phan_sau"] - kq["thi_phan_truoc"])


def test_phan_ra_ngoai_le_dau_vao():
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.phan_ra([10.0], [100.0], [10.0, 20.0], [100.0, 100.0])
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.phan_ra([0.0], [0.0], [10.0], [100.0])


def test_bang_phan_ra_va_dong_gop(thi_truong_mau):
    gd = {
        "truoc": ("2023-01", "2023-06"),
        "trong": ("2023-08", "2024-09"),
    }
    bang_pr, dong_gop = PhanTichThiPhanGao.phan_ra_muc_tang(
        thi_truong_mau, gd["truoc"], gd["trong"]
    )
    assert bang_pr.loc[0, "tong"] == pytest.approx(
        bang_pr.loc[0, "thi_phan_sau"] - bang_pr.loc[0, "thi_phan_truoc"]
    )
    assert dong_gop["ti_le_muc_tang"].sum() == pytest.approx(1.0)
    assert list(dong_gop.index) == ["PHL", "IDN"]

    nhieu_cap = PhanTichThiPhanGao.bang_phan_ra(thi_truong_mau, gd, [("truoc", "trong")])
    assert list(nhieu_cap.columns[:2]) == ["tu", "sang"]


def test_bang_phan_ra_ngoai_le(thi_truong_mau):
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.phan_ra_muc_tang({}, ("2023-01", "2023-06"), ("2023-08", "2024-09"))
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.bang_phan_ra(thi_truong_mau, {}, [])
    with pytest.raises(DuLieuKhongHopLeError):
        PhanTichThiPhanGao.bang_phan_ra(
            thi_truong_mau, {"truoc": ("2023-01", "2023-06")}, [("truoc", "sau")]
        )


# ---------------------------------------------------------------- CuongDoNhapKhau

THAM_SO_CUONG_DO = {
    "nam": 2024,
    "nhap_khau_toi_thieu_trieu_usd": 1,
    "so_thang_toi_thieu_trong_nam": 3,
    "phan_vi_cuong_do_cao": 0.5,
    "thi_phan_thap_phan_tram": 5.0,
    "diem_trung_chuyen": ["AAA"],
    "ranh_gioi_phan_khuc_gia_usd_tan": [700, 1000],
}
GIAI_DOAN_CUONG_DO = {"truoc": ["2021-01", "2021-12"], "sau": ["2024-01", "2024-12"]}


def dong_cuong_do(nuoc, nguon, thang, gia_tri, don_gia=600.0, dan_so=1e6, xuat_chinh=False):
    """Một dòng bảng sạch; khối lượng suy từ đơn giá để tính tay được."""
    return {
        "period": pd.Timestamp(f"{thang}-01"),
        "ma_iso3_nuoc_nhap": nuoc,
        "ten_nuoc_nhap": f"Nước {nuoc}",
        "nhom_thu_nhap": "Upper middle income" if nuoc == "CCC" else "High income",
        "dan_so": dan_so,
        "nguon_cung": nguon,
        "primaryValue": gia_tri,
        "kl_dung": gia_tri / don_gia * 1000,
        "don_gia_hop_le": True,
        "la_nuoc_xuat_khau_chinh": xuat_chinh,
    }


def tao_bang_cuong_do():
    """Năm 2024: AAA 12 USD mỗi người, CCC 6, BBB 3; các nước còn lại không đủ điều kiện.

    AAA mua 2,5% từ Việt Nam (2021: 50%), CCC mua 25%. DDD chỉ có hai tháng, EEE là nước xuất khẩu
    chính, PHL là thị trường truyền thống, FFF thiếu dân số, GGG nhập dưới 1 triệu USD.
    """
    dong = []
    for thang in ("2024-01", "2024-02", "2024-03"):
        dong += [
            dong_cuong_do("AAA", "THA", thang, 3.9e6),
            dong_cuong_do("AAA", "VNM", thang, 0.1e6),
            dong_cuong_do("BBB", "THA", thang, 2e6, don_gia=1000.0, dan_so=2e6),
            dong_cuong_do("CCC", "THA", thang, 1.5e6, don_gia=700.0),
            dong_cuong_do("CCC", "VNM", thang, 0.5e6, don_gia=700.0),
            dong_cuong_do("EEE", "THA", thang, 9e6, xuat_chinh=True),
            dong_cuong_do("PHL", "VNM", thang, 9e6),
            dong_cuong_do("FFF", "THA", thang, 2e6, dan_so=np.nan),
            dong_cuong_do("GGG", "THA", thang, 0.1e6),
        ]
    dong += [dong_cuong_do("DDD", "THA", thang, 9e6) for thang in ("2024-01", "2024-02")]
    dong += [
        dong_cuong_do("AAA", "THA", "2021-01", 1e6),
        dong_cuong_do("AAA", "VNM", "2021-01", 1e6),
    ]
    # Dòng trống của tháng không báo cáo, như BuocLapLuoiThang thêm vào
    trong = dong_cuong_do("AAA", "THA", "2024-04", 1.0)
    trong.update(primaryValue=np.nan, kl_dung=np.nan, don_gia_hop_le=np.nan, nguon_cung=np.nan)
    bang = pd.DataFrame(dong + [trong])
    # Một dòng đơn giá ngoại lai: vẫn tính vào giá trị nhập, không tính vào đơn giá
    bang.loc[0, ["kl_dung", "don_gia_hop_le"]] = [1e12, False]
    return bang


def tao_cuong_do(bang=None, **thay_doi):
    """Đối tượng dựng từ bảng mẫu; truyền tên tham số để đổi một giá trị."""
    tham_so = dict(THAM_SO_CUONG_DO)
    tham_so.update(thay_doi)
    bang = tao_bang_cuong_do() if bang is None else bang
    return CuongDoNhapKhau(bang, tham_so, "VNM", ["PHL"], GIAI_DOAN_CUONG_DO)


def test_cuong_do_nhap_khau_khop_so_tinh_tay():
    bang = tao_cuong_do().bang_cuong_do.set_index("ma_iso3_nuoc_nhap")

    aaa = bang.loc["AAA"]
    assert aaa["so_thang"] == 3  # tháng 04/2024 không báo cáo nên không đếm
    assert aaa["nhap_trieu_usd"] == pytest.approx(12.0)
    assert aaa["usd_moi_nguoi"] == pytest.approx(12.0)
    assert aaa["thi_phan_truoc"] == pytest.approx(50.0)
    assert aaa["thi_phan_sau"] == pytest.approx(2.5)
    assert aaa["don_gia_nhap_usd_tan"] == pytest.approx(600.0)
    assert bang.loc["BBB", "usd_moi_nguoi"] == pytest.approx(3.0)
    assert bang["phan_khuc_gia"].to_dict() == {"AAA": "thấp", "CCC": "trung bình", "BBB": "cao"}
    assert bang["la_diem_trung_chuyen"].to_dict() == {"AAA": True, "CCC": False, "BBB": False}


def test_cuong_do_nhap_khau_chi_xet_nuoc_du_dieu_kien():
    cuong_do = tao_cuong_do()

    assert cuong_do.bang_cuong_do["ma_iso3_nuoc_nhap"].tolist() == ["AAA", "CCC", "BBB"]
    assert len(cuong_do) == 3
    assert "3 nước" in repr(cuong_do)


def test_cuong_do_nhap_khau_nguong_va_thi_truong_tiem_nang():
    cuong_do = tao_cuong_do()

    assert cuong_do.nguong == pytest.approx(6.0)  # trung vị của 12, 6 và 3
    bang = cuong_do.bang_cuong_do
    assert bang["cuong_do_cao"].tolist() == [True, True, False]  # bằng ngưỡng vẫn là cao
    # CCC cường độ cao nhưng đã mua 25% từ Việt Nam
    assert cuong_do.thi_truong_tiem_nang["ma_iso3_nuoc_nhap"].tolist() == ["AAA"]


def test_cuong_do_nhap_khau_theo_nhom_thu_nhap():
    nhom = tao_cuong_do().theo_nhom_thu_nhap().set_index("nhom_thu_nhap")

    assert nhom.loc["High income"].tolist() == [2, 1, 12.0]
    assert nhom.loc["Upper middle income"].tolist() == [1, 0, 0.0]


def test_cuong_do_nhap_khau_theo_nhom_thu_nhap_giu_nuoc_thieu_nhom():
    bang = tao_bang_cuong_do()
    bang.loc[bang["ma_iso3_nuoc_nhap"] == "BBB", "nhom_thu_nhap"] = np.nan

    nhom = tao_cuong_do(bang).theo_nhom_thu_nhap()

    assert nhom["so_nuoc_xet"].sum() == 3


def test_cuong_do_nhap_khau_khong_nuoc_nao_du_dieu_kien():
    cuong_do = tao_cuong_do(so_thang_toi_thieu_trong_nam=99)

    assert len(cuong_do) == 0
    assert np.isnan(cuong_do.nguong)
    assert len(cuong_do.thi_truong_tiem_nang) == 0
    assert len(cuong_do.theo_nhom_thu_nhap()) == 0


def test_cuong_do_nhap_khau_phan_khuc_gia_theo_ranh_gioi():
    don_gia = pd.Series([600.0, 700.0, 999.0, 1000.0, np.nan])

    nhan = CuongDoNhapKhau.phan_khuc_gia(don_gia, [700, 1000])

    assert nhan.tolist() == ["thấp", "trung bình", "trung bình", "cao", "không rõ"]
    assert CuongDoNhapKhau.phan_khuc_gia(don_gia, [500, 900]).tolist()[0] == "trung bình"


def test_cuong_do_nhap_khau_nhan_period_dang_chuoi_cua_tep_csv():
    bang = tao_bang_cuong_do()
    bang["period"] = bang["period"].dt.strftime("%Y-%m-%d")

    pd.testing.assert_frame_equal(
        tao_cuong_do(bang).bang_cuong_do, tao_cuong_do().bang_cuong_do
    )


def test_cuong_do_nhap_khau_period_dang_so_bao_loi():
    bang = tao_bang_cuong_do()
    bang["period"] = [int(str(ngay)[:7].replace("-", "")) for ngay in bang["period"]]

    with pytest.raises(DuLieuKhongHopLeError, match="period"):
        tao_cuong_do(bang)


def test_cuong_do_nhap_khau_khong_sua_bang_dau_vao():
    bang = tao_bang_cuong_do()

    cuong_do = tao_cuong_do(bang)
    ban_sao = cuong_do.bang_cuong_do
    ban_sao.loc[0, "nhap_trieu_usd"] = -1.0

    pd.testing.assert_frame_equal(bang, tao_bang_cuong_do())
    assert cuong_do.bang_cuong_do.loc[0, "nhap_trieu_usd"] == pytest.approx(12.0)


def test_cuong_do_nhap_khau_bang_loi_bao_ngoai_le():
    bang = tao_bang_cuong_do()

    with pytest.raises(BangRongError):
        tao_cuong_do(bang.iloc[0:0])
    with pytest.raises(ThieuCotError, match="dan_so"):
        tao_cuong_do(bang.drop(columns="dan_so"))
    with pytest.raises(CotToanThieuError, match="dan_so"):
        tao_cuong_do(bang.assign(dan_so=np.nan))


def test_cuong_do_nhap_khau_thieu_khoa_cau_hinh():
    bang = tao_bang_cuong_do()

    with pytest.raises(CauHinhError, match="nam"):
        CuongDoNhapKhau(bang, {}, "VNM", [], GIAI_DOAN_CUONG_DO)
    with pytest.raises(CauHinhError, match="sau"):
        CuongDoNhapKhau(bang, THAM_SO_CUONG_DO, "VNM", [], {"truoc": ["2021-01", "2021-12"]})
    with pytest.raises(CauHinhError, match="khong_co"):
        tao_cuong_do().thi_phan_theo_nuoc("khong_co")


def test_cuong_do_nhap_khau_phan_vi_ngoai_khoang_bao_loi():
    with pytest.raises(CauHinhError, match="phan_vi_cuong_do_cao = 1.2"):
        tao_cuong_do(phan_vi_cuong_do_cao=1.2)
    with pytest.raises(CauHinhError, match="phan_vi_cuong_do_cao"):
        tao_cuong_do(phan_vi_cuong_do_cao="0.5")


def test_cuong_do_nhap_khau_tu_cau_hinh_doc_dung_muc():
    cau_hinh = CauHinh.tu_tep(Path(__file__).resolve().parents[1] / "cau_hinh.yaml")

    cuong_do = CuongDoNhapKhau.tu_cau_hinh(tao_bang_cuong_do(), cau_hinh)

    assert cuong_do.tham_so == cau_hinh["cuong_do"]
    assert cuong_do.ma_viet_nam == "VNM"
    assert cuong_do.nuoc_loai == cau_hinh["du_lieu"]["thi_truong_truyen_thong"]
    assert len(cuong_do) == 0  # bảng mẫu chỉ có ba tháng, cấu hình đòi 11 tháng


# ---------------------------------------------------------------- PhanTichThiPhanGao
# Bảng mẫu 4 nước: AAA phụ thuộc 0,6; BBB, CCC, DDD phụ thuộc 0
# Thị phần chung: trước 21,25%; trong 31,25%; sau 28,75%

THU_NHAP_MAU = {
    "AAA": "High income",
    "BBB": "High income",
    "CCC": "Upper middle income",
    "DDD": "Lower middle income",
    "USA": "High income",
}
GIAI_DOAN_MAU = {
    "truoc": ["2023-01", "2023-02"],
    "trong": ["2023-08", "2023-08"],
    "sau": ["2024-11", "2024-11"],
    "sau_rut_gon": ["2024-11", "2024-11"],
}


def dong_mau(nuoc, nguon, thang, gia_tri, gt_100630=np.nan, kl_100630=np.nan, trong_mau=True):
    """Một dòng bảng sạch đủ cột cho PhanTichThiPhanGao và CuongDoNhapKhau."""
    return {
        "period": pd.Timestamp(f"{thang}-01"),
        "giai_doan": {"2023-01": "truoc", "2023-08": "trong", "2024-11": "sau"}[thang],
        "ma_iso3_nuoc_nhap": nuoc,
        "ten_nuoc_nhap": f"Nước {nuoc}",
        "nhom_thu_nhap": THU_NHAP_MAU[nuoc],
        "dan_so": 1e6,
        "nguon_cung": nguon,
        "primaryValue": gia_tri,
        "gia_tri_100630": gt_100630,
        "kl_100630_dung": kl_100630,
        "kl_dung": gia_tri,
        "don_gia_hop_le": True,
        "la_nuoc_xuat_khau_chinh": False,
        "nuoc_trong_mau": trong_mau,
    }


def tao_bang_mau() -> pd.DataFrame:
    """Bảng mẫu bốn nước qua ba giai đoạn."""
    dong = [
        # Trước (2023-01)
        dong_mau("AAA", "VNM", "2023-01", 20.0),
        dong_mau("AAA", "IND", "2023-01", 80.0, gt_100630=60.0, kl_100630=100.0),
        dong_mau("BBB", "VNM", "2023-01", 10.0),
        dong_mau("BBB", "IND", "2023-01", 90.0, gt_100630=90.0, kl_100630=90.0),
        dong_mau("CCC", "VNM", "2023-01", 50.0),
        dong_mau("CCC", "THA", "2023-01", 50.0),
        dong_mau("DDD", "VNM", "2023-01", 5.0),
        dong_mau("DDD", "IND", "2023-01", 95.0, gt_100630=20.0),
        # Trong (2023-08)
        dong_mau("AAA", "VNM", "2023-08", 60.0),
        dong_mau("AAA", "THA", "2023-08", 40.0),
        dong_mau("BBB", "VNM", "2023-08", 10.0),
        dong_mau("BBB", "IND", "2023-08", 90.0),
        dong_mau("CCC", "VNM", "2023-08", 50.0),
        dong_mau("CCC", "THA", "2023-08", 50.0),
        dong_mau("DDD", "VNM", "2023-08", 5.0),
        dong_mau("DDD", "THA", "2023-08", 95.0),
        # Sau (2024-11)
        dong_mau("AAA", "VNM", "2024-11", 40.0),
        dong_mau("AAA", "THA", "2024-11", 60.0),
        dong_mau("BBB", "VNM", "2024-11", 20.0),
        dong_mau("BBB", "IND", "2024-11", 80.0),
        dong_mau("CCC", "VNM", "2024-11", 50.0),
        dong_mau("CCC", "THA", "2024-11", 50.0),
        dong_mau("DDD", "VNM", "2024-11", 5.0),
        dong_mau("DDD", "THA", "2024-11", 95.0),
        # Ngoài mẫu
        dong_mau("USA", "VNM", "2023-01", 999.0, trong_mau=False),
    ]
    return pd.DataFrame(dong)


def tao_cau_hinh_mau(**nguong_thay) -> dict:
    """Cấu hình nhỏ dạng từ điển; truyền tên ngưỡng để đổi một giá trị."""
    nguong = {
        "nguong_basmati_usd_tan": 800,
        "nguong_phu_thuoc": 0.10,
        "so_nuoc_toi_thieu": 2,
        "muc_tang_toi_thieu_diem": 1.0,
    }
    nguong.update(nguong_thay)
    return {
        "du_lieu": {
            "ma_iso3_viet_nam": "VNM",
            "ma_iso3_an_do": "IND",
            "thi_truong_truyen_thong": ["AAA"],
        },
        "nguong": nguong,
        "giai_doan": GIAI_DOAN_MAU,
        "phan_tich": {
            "giai_doan_phan_tich": ["truoc", "trong", "sau", "sau_rut_gon"],
            "nhom_thu_nhap_gop": {
                "Low income": "thap_va_trung_binh_thap",
                "Lower middle income": "thap_va_trung_binh_thap",
                "Upper middle income": "trung_binh_cao",
                "High income": "cao",
            },
            "cach_bo_nuoc": {"bo_aaa": ["AAA"]},
        },
        "cuong_do": dict(
            THAM_SO_CUONG_DO,
            nam=2024,
            so_thang_toi_thieu_trong_nam=1,
            nhap_khau_toi_thieu_trieu_usd=0,
        ),
    }


@pytest.fixture
def phan_tich_mau() -> PhanTichThiPhanGao:
    return PhanTichThiPhanGao(tao_bang_mau(), tao_cau_hinh_mau())


def test_nhom_thi_truong_thi_phan_cong_gop_va_len(phan_tich_mau):
    nhom = phan_tich_mau.nhom("ba_nuoc", ["BBB", "CCC", "DDD", "USA"])

    assert len(nhom) == 3
    assert "BBB" in nhom and "USA" not in nhom
    assert nhom.thi_phan("2023-01", "2023-02") == pytest.approx(65 / 300)
    assert nhom.thi_phan("2024-11", "2024-11") == pytest.approx(75 / 300)
    assert "3 nước" in repr(nhom)


def test_nhom_thi_truong_duoi_so_nuoc_toi_thieu_bao_loi(phan_tich_mau):
    nhom = phan_tich_mau.nhom("mot_nuoc", ["AAA"])

    assert not nhom.du_mau
    with pytest.raises(CoMauQuaNhoError, match="mot_nuoc"):
        nhom.kiem_co_mau()


def test_nhom_thi_truong_rong_tra_nan(phan_tich_mau):
    nhom = phan_tich_mau.nhom("rong", [])

    assert len(nhom) == 0
    assert np.isnan(nhom.thi_phan("2023-01", "2023-02"))
    dong = nhom.dong_ket_qua(GIAI_DOAN_MAU)
    assert dong["so_nuoc"] == 0 and np.isnan(dong["thi_phan_truoc"])


def test_nhom_thi_truong_trung_nuoc_bao_loi(phan_tich_mau):
    aaa = phan_tich_mau.thi_truong["AAA"]

    with pytest.raises(DuLieuKhongHopLeError, match="AAA"):
        NhomThiTruong("trung", [aaa, aaa], 1)


def test_phu_thuoc_theo_nuoc_khop_so_tinh_tay(phan_tich_mau):
    bang = phan_tich_mau.phu_thuoc_theo_nuoc.set_index("ma_iso3_nuoc_nhap")

    assert bang.loc["AAA", "muc_phu_thuoc"] == pytest.approx(0.6)
    assert bang.loc["BBB", "muc_phu_thuoc"] == pytest.approx(0.0)
    assert bang.loc["DDD", "an_do_khong_ro_gia_usd"] == pytest.approx(20.0)
    assert bang["nhom_phu_thuoc"].to_dict() == {
        "AAA": "phu_thuoc_nhieu",
        "BBB": "phu_thuoc_it",
        "CCC": "phu_thuoc_it",
        "DDD": "phu_thuoc_it",
    }
    assert bang.loc["DDD", "nhom_thu_nhap_gop"] == "thap_va_trung_binh_thap"
    assert "USA" not in bang.index


def test_phu_thuoc_theo_nuoc_doi_nguong_basmati():
    phan_tich = PhanTichThiPhanGao(tao_bang_mau(), tao_cau_hinh_mau(nguong_basmati_usd_tan=1200))

    bang = phan_tich.phu_thuoc_theo_nuoc.set_index("ma_iso3_nuoc_nhap")

    assert bang.loc["BBB", "muc_phu_thuoc"] == pytest.approx(0.9)
    assert bang.loc["BBB", "nhom_phu_thuoc"] == "phu_thuoc_nhieu"


def test_phu_thuoc_theo_nuoc_thieu_cot_bao_loi():
    phan_tich = PhanTichThiPhanGao(
        tao_bang_mau().drop(columns="kl_100630_dung"), tao_cau_hinh_mau()
    )

    with pytest.raises(ThieuCotError, match="kl_100630_dung"):
        _ = phan_tich.phu_thuoc_theo_nuoc


def test_bang_theo_nhom_danh_dau_nhom_nho(phan_tich_mau):
    bang = phan_tich_mau.bang_theo_nhom().set_index("nhom")

    nhieu = bang.loc["phu_thuoc_nhieu"]
    assert nhieu["so_nuoc"] == 1 and nhieu["co_mau_nho"]
    assert nhieu["thi_phan_trong"] == pytest.approx(60.0)
    assert nhieu["trong_tru_truoc_diem"] == pytest.approx(40.0)
    it = bang.loc["phu_thuoc_it"]
    assert it["so_nuoc"] == 3 and not it["co_mau_nho"]
    assert it["sau_tru_truoc_diem"] == pytest.approx(100 * (75 - 65) / 300)
    assert bang.loc["cao", "thi_phan_trong"] == pytest.approx(35.0)
    assert bang.loc["phu_thuoc_nhieu_bo_ba_thi_truong", "so_nuoc"] == 0
    assert (bang["loai"] == "o").sum() == 6


def test_tong_hop_theo_giai_doan_khop_so_tinh_tay(phan_tich_mau):
    bang = phan_tich_mau.tong_hop(["giai_doan"]).set_index("giai_doan")

    assert bang.loc["truoc", "so_nuoc"] == 4
    assert bang.loc["truoc", "thi_phan_viet_nam"] == pytest.approx(21.25)
    assert bang.loc["trong", "thi_phan_viet_nam"] == pytest.approx(31.25)
    assert bang.loc["sau", "tong_nhap_trieu_usd"] == pytest.approx(400 / 1e6)


def test_tong_hop_theo_cot_suy_ra(phan_tich_mau):
    bang = phan_tich_mau.tong_hop(["nhom_phu_thuoc", "giai_doan"])
    bang = bang.set_index(["nhom_phu_thuoc", "giai_doan"])

    assert bang.loc[("phu_thuoc_nhieu", "trong"), "thi_phan_viet_nam"] == pytest.approx(60.0)
    assert bang.loc[("phu_thuoc_it", "truoc"), "so_nuoc"] == 3


def test_tong_hop_cot_khong_ton_tai_bao_loi(phan_tich_mau):
    with pytest.raises(ThieuCotError, match="cot_khong_co"):
        phan_tich_mau.tong_hop(["giai_doan", "cot_khong_co"])
    with pytest.raises(DuLieuKhongHopLeError):
        phan_tich_mau.tong_hop([])


def test_tong_hop_ham_cong_khai_doc_cau_hinh():
    bang = tong_hop(tao_bang_mau(), ["nguon_cung"]).set_index("nguon_cung")

    assert bang.loc["VNM", "thi_phan_viet_nam"] == pytest.approx(100.0)
    assert bang.loc["THA", "thi_phan_viet_nam"] == pytest.approx(0.0)


def test_tong_hop_ham_cong_khai_bang_rong_bao_loi():
    with pytest.raises(BangRongError):
        tong_hop(tao_bang_mau().iloc[0:0], ["giai_doan"])


def test_tra_loi_cau_hoi_du_khoa_va_ghi_duoc_json(phan_tich_mau):
    ket_qua = phan_tich_mau.tra_loi_cau_hoi()

    can_co = {
        "so_nuoc_trong_mau",
        "thi_phan_chung_truoc",
        "muc_tang_trong_lenh_cam_diem",
        "phan_ra_trong_lenh_cam_co_cau_diem",
        "phan_giu_lai_den_11_2024_ty_le",
        "so_nuoc_phu_thuoc_nhieu",
        "phu_thuoc_nhieu_trong_tru_truoc_diem",
        "phu_thuoc_it_trong_tru_truoc_diem",
        "phu_thuoc_nhieu_bo_ba_thi_truong_trong_tru_truoc_diem",
        "so_nuoc_du_dieu_kien_cuong_do",
        "nguong_cuong_do_usd_moi_nguoi",
        "thi_truong_tiem_nang",
    }
    assert can_co <= set(ket_qua)
    # Mỗi khóa của ket_qua là một con số hoặc một chuỗi (đề mục 5.4)
    for gia_tri in ket_qua.values():
        assert gia_tri is None or type(gia_tri) in (int, float, str)
    json.dumps(ket_qua, allow_nan=False)
    assert ket_qua["so_nuoc_trong_mau"] == 4
    assert ket_qua["thi_phan_chung_truoc"] == pytest.approx(21.25)
    assert ket_qua["thi_phan_bo_aaa_trong"] == pytest.approx(65 / 3)
    assert ket_qua["muc_tang_trong_lenh_cam_diem"] == pytest.approx(10.0)
    # Tên khóa lấy tháng cuối của giai đoạn sau trong cấu hình (GIAI_DOAN_MAU: 2024-11)
    assert ket_qua["phan_giu_lai_den_11_2024_ty_le"] == pytest.approx(0.75)
    assert "phan_giu_lai_den_12_2025_ty_le" not in ket_qua
    assert ket_qua["nuoc_phu_thuoc_nhieu"] == "AAA"
    assert ket_qua["muc_phu_thuoc_AAA"] == pytest.approx(0.6)
    assert ket_qua["phu_thuoc_nhieu_so_nuoc"] == 1


def test_tra_loi_cau_hoi_ham_cong_khai_doc_cau_hinh():
    ket_qua = tra_loi_cau_hoi(tao_bang_mau())

    assert ket_qua["so_nuoc_trong_mau"] == 4
    assert ket_qua["thi_phan_chung_sau_cuoi"] is None
    assert "phan_giu_lai_den_12_2025_ty_le" in ket_qua
    assert ket_qua["so_nuoc_du_dieu_kien_cuong_do"] == 0
    assert ket_qua["nguong_cuong_do_usd_moi_nguoi"] is None
    assert ket_qua["thi_truong_tiem_nang"] == ""


def test_tra_loi_cau_hoi_bang_rong_bao_loi():
    with pytest.raises(BangRongError):
        tra_loi_cau_hoi(tao_bang_mau().iloc[0:0])


def test_tra_loi_cau_hoi_khong_nuoc_trong_mau_bao_loi():
    bang = tao_bang_mau()
    bang["nuoc_trong_mau"] = False

    with pytest.raises(DuLieuKhongHopLeError, match="không có nước nào trong mẫu"):
        tra_loi_cau_hoi(bang)


def test_phan_tich_cau_hinh_thieu_khoa_bao_loi():
    cau_hinh = tao_cau_hinh_mau()
    del cau_hinh["phan_tich"]

    with pytest.raises(CauHinhError, match="phan_tich"):
        PhanTichThiPhanGao(tao_bang_mau(), cau_hinh)


def test_phan_tich_period_dang_so_bao_loi():
    bang = tao_bang_mau()
    bang["period"] = bang["period"].dt.strftime("%Y%m").astype(int)

    with pytest.raises(DuLieuKhongHopLeError, match="period"):
        PhanTichThiPhanGao(bang, tao_cau_hinh_mau())


def test_phan_tich_khong_sua_bang_dau_vao():
    bang = tao_bang_mau()

    PhanTichThiPhanGao(bang, tao_cau_hinh_mau()).tra_loi_cau_hoi()

    pd.testing.assert_frame_equal(bang, tao_bang_mau())
