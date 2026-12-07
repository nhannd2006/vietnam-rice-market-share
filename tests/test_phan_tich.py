"""Kiểm thử phần phân tích của Huyền (``ThiTruongNhapKhau`` và ``PhanTichThiPhanGao``).

Dữ liệu dựng ngay trong tệp (vài dòng, đáp số tính tay), không cần thư mục data/.
"""

import numpy as np
import pandas as pd
import pytest

from thi_phan_gao.lop_co_so import DuLieuKhongHopLeError, ThieuCotError
from thi_phan_gao.phan_tich import PhanTichThiPhanGao, ThiTruongNhapKhau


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
