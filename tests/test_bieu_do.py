"""Kiểm thử phần vẽ biểu đồ của Phong (V19): ``VeBieuDo`` và ``ve_bieu_do``.

Dữ liệu dựng ngay trong tệp, không cần thư mục data/; hình chỉ ghi vào ``tmp_path``.
"""

import numpy as np
import pandas as pd
import pytest

from thi_phan_gao import ve_bieu_do
from thi_phan_gao.lop_co_so import BangRongError, CauHinhError
from thi_phan_gao.bieu_do import VeBieuDo

GIAI_DOAN = {
    "truoc": ["2023-01", "2023-02"],
    "trong": ["2023-08", "2023-09"],
    "sau": ["2024-11", "2024-12"],
    "sau_rut_gon": ["2024-11", "2024-11"],
}
THANG = ["2023-01", "2023-02", "2023-08", "2023-09", "2024-11", "2024-12"]
SU_KIEN = {"2023-08": "E06", "2023-09": "E06", "2024-11": "E15;E16", "2024-12": "E15;E16"}


def tao_bang() -> pd.DataFrame:
    """Bảng mẫu bốn nước, sáu tháng."""
    dong = []
    phan_vn = {
        "AAA": [20, 20, 60, 60, 40, 40],
        "BBB": [10, 10, 10, 10, 20, 20],
        "CCC": [50, 50, 50, 50, 50, 50],
        "DDD": [5, 5, 5, 5, 5, 5],
    }
    for nuoc, ds_vn in phan_vn.items():
        for thang, vn in zip(THANG, ds_vn):
            chung = {
                "period": pd.Timestamp(f"{thang}-01"),
                "ma_iso3_nuoc_nhap": nuoc,
                "ten_nuoc_nhap": f"Nước {nuoc}",
                "nhom_thu_nhap": "High income" if nuoc < "CCC" else "Upper middle income",
                "dan_so": 1e6,
                "kl_dung": 1.0,
                "don_gia_hop_le": True,
                "la_nuoc_xuat_khau_chinh": False,
                "nuoc_trong_mau": True,
                "su_kien_hieu_luc": SU_KIEN.get(thang, np.nan),
                "kl_100630_dung": np.nan,
            }
            an_do = nuoc == "AAA" and thang < "2023-07"
            dong.append(
                {**chung, "nguon_cung": "VNM", "primaryValue": float(vn), "gia_tri_100630": np.nan}
            )
            dong.append(
                {
                    **chung,
                    "nguon_cung": "IND" if an_do else "THA",
                    "primaryValue": float(100 - vn),
                    "gia_tri_100630": 60.0 if an_do else np.nan,
                    "kl_100630_dung": 100.0 if an_do else np.nan,
                }
            )
    return pd.DataFrame(dong)


def tao_cau_hinh() -> dict:
    """Cấu hình nhỏ dạng từ điển, đủ khóa cho PhanTichThiPhanGao, CuongDoNhapKhau và VeBieuDo."""
    return {
        "du_lieu": {
            "ma_iso3_viet_nam": "VNM",
            "ma_iso3_an_do": "IND",
            "thi_truong_truyen_thong": ["CCC"],
        },
        "nguong": {
            "nguong_basmati_usd_tan": 800,
            "nguong_phu_thuoc": 0.10,
            "so_nuoc_toi_thieu": 2,
            "muc_tang_toi_thieu_diem": 1.0,
        },
        "giai_doan": GIAI_DOAN,
        "phan_tich": {
            "giai_doan_phan_tich": ["truoc", "trong", "sau", "sau_rut_gon"],
            "nhom_thu_nhap_gop": {"Upper middle income": "trung_binh_cao", "High income": "cao"},
            "cach_bo_nuoc": {"bo_ccc": ["CCC"]},
        },
        "cuong_do": {
            "nam": 2024,
            "nhap_khau_toi_thieu_trieu_usd": 0,
            "so_thang_toi_thieu_trong_nam": 1,
            "phan_vi_cuong_do_cao": 0.5,
            "thi_phan_thap_phan_tram": 30.0,
            "diem_trung_chuyen": [],
            "ranh_gioi_phan_khuc_gia_usd_tan": [700, 1000],
        },
        "su_kien": {"dau_noi": ";"},
        "bieu_do": {"dpi": 150, "su_kien_ve_vach": ["E06", "E15", "E19"]},
    }


def test_ve_bieu_do_tao_du_nam_tep_trong_thu_muc_ra(tmp_path):
    thu_muc = tmp_path / "hinh"

    cac_tep = VeBieuDo(tao_bang(), tao_cau_hinh()).ve_tat_ca(thu_muc)

    assert [tep.name for tep in cac_tep] == list(VeBieuDo.TEN_TEP)
    for tep in cac_tep:
        assert tep.exists() and tep.stat().st_size > 0
        assert tep.parent == thu_muc
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == sorted(VeBieuDo.TEN_TEP)


def test_ve_bieu_do_dung_dpi_trong_cau_hinh(tmp_path):
    from PIL import Image

    tep = VeBieuDo(tao_bang(), tao_cau_hinh()).ve_tat_ca(tmp_path)[0]

    with Image.open(tep) as anh:
        assert anh.info["dpi"][0] == pytest.approx(150, abs=1)


def test_ve_bieu_do_thang_bat_dau_su_kien():
    ve = VeBieuDo(tao_bang(), tao_cau_hinh())

    moc = ve.thang_bat_dau_su_kien()

    assert moc == {"E06": pd.Timestamp("2023-08-01"), "E15": pd.Timestamp("2024-11-01")}
    assert len(ve) == 5 and "4 nước" in repr(ve)


def test_ve_bieu_do_khong_co_cot_su_kien_van_ve(tmp_path):
    bang = tao_bang().drop(columns="su_kien_hieu_luc")

    cac_tep = VeBieuDo(bang, tao_cau_hinh()).ve_tat_ca(tmp_path)

    assert len(cac_tep) == 5


def test_ve_bieu_do_bang_rong_bao_loi(tmp_path):
    with pytest.raises(BangRongError):
        ve_bieu_do(tao_bang().iloc[0:0], tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_ve_bieu_do_thieu_khoa_cau_hinh_bao_loi():
    cau_hinh = tao_cau_hinh()
    del cau_hinh["bieu_do"]

    with pytest.raises(CauHinhError, match="bieu_do"):
        VeBieuDo(tao_bang(), cau_hinh)


def test_ve_bieu_do_ham_cong_khai_doc_cau_hinh(tmp_path):
    cac_tep = ve_bieu_do(tao_bang(), tmp_path)

    assert len(cac_tep) == 5
    assert all(tep.exists() for tep in cac_tep)
