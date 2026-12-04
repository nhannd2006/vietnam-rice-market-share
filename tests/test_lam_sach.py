"""Kiểm thử cấu trúc bảng và bộ điều phối làm sạch của V08."""

import json
from pathlib import Path

import pandas as pd
import pytest

from thi_phan_gao import lam_sach, thong_ke_lam_sach
from thi_phan_gao.lam_sach import BaoCaoLamSach, BoLamSach
from thi_phan_gao.lop_co_so import (
    BangRongError,
    BuocLamSach,
    CotToanThieuError,
    DuLieuKhongHopLeError,
    ThieuCotError,
)


@pytest.fixture
def bang_comtrade_v08() -> pd.DataFrame:
    """Đọc một tệp mẫu V05 có các trường đầu vào của V08."""
    tep = (
        Path(__file__).parent
        / "du_lieu_mau/data/raw/un_comtrade/1006_nhap_day_du/202306.json"
    )
    return pd.DataFrame(json.loads(tep.read_text(encoding="utf-8"))["data"])


def test_lam_sach_bang_rong() -> None:
    with pytest.raises(BangRongError, match="không có dòng"):
        lam_sach(pd.DataFrame())


def test_lam_sach_thieu_cot_bat_buoc(bang_comtrade_v08: pd.DataFrame) -> None:
    with pytest.raises(ThieuCotError, match="period"):
        lam_sach(bang_comtrade_v08.drop(columns="period"))


def test_lam_sach_cot_bat_buoc_toan_thieu(bang_comtrade_v08: pd.DataFrame) -> None:
    with pytest.raises(CotToanThieuError, match="primaryValue"):
        lam_sach(bang_comtrade_v08.assign(primaryValue=pd.NA))


def test_lam_sach_cho_phep_khoi_luong_toan_thieu(bang_comtrade_v08: pd.DataFrame) -> None:
    truoc = bang_comtrade_v08.assign(netWgt=pd.NA)
    sau = lam_sach(truoc)

    pd.testing.assert_frame_equal(sau, truoc)
    pd.testing.assert_frame_equal(lam_sach(truoc), sau)
    assert sau is not truoc


def test_bo_lam_sach_bao_loi_ten_cot_trung() -> None:
    bang = pd.DataFrame([[1, 2]], columns=["period", "period"])

    with pytest.raises(DuLieuKhongHopLeError, match="tên cột bị trùng"):
        BoLamSach(cot_bat_buoc=("period",)).ap_dung(bang)


def test_buoc_lam_sach_bat_buoc_co_ten() -> None:
    class BuocThieuTen(BuocLamSach):
        def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
            return bang

    with pytest.raises(TypeError, match="ten"):
        BuocThieuTen()


def test_buoc_lam_sach_kiem_tra_cot_va_gia_tri_rieng() -> None:
    class BuocKiemCot(BuocLamSach):
        @property
        def ten(self) -> str:
            return "kiem_cot"

        def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
            self.kiem_tra_cot(bang, ("netWgt",), cot_can_gia_tri=("primaryValue",))
            return bang

    buoc = BuocKiemCot()
    bang = pd.DataFrame({"netWgt": [pd.NA], "primaryValue": [0]})

    buoc.kiem_tra_cot(bang, ("netWgt",))
    pd.testing.assert_frame_equal(buoc.ap_dung(bang), bang)
    with pytest.raises(ThieuCotError, match="netWgt"):
        buoc.ap_dung(bang.drop(columns="netWgt"))
    with pytest.raises(ThieuCotError, match="primaryValue"):
        buoc.ap_dung(bang.drop(columns="primaryValue"))
    with pytest.raises(CotToanThieuError, match="primaryValue"):
        buoc.ap_dung(bang.assign(primaryValue=pd.NA))


@pytest.mark.parametrize(("ket_qua", "kieu"), [(None, "NoneType"), ([], "list")])
def test_bo_lam_sach_bao_ten_buoc_tra_sai_kieu(ket_qua: object, kieu: str) -> None:
    class BuocSaiKieu(BuocLamSach):
        @property
        def ten(self) -> str:
            return "tra_sai_kieu"

        def ap_dung(self, bang: pd.DataFrame) -> object:
            return ket_qua

    bo = BoLamSach([BuocSaiKieu()])
    with pytest.raises(DuLieuKhongHopLeError, match=f"tra_sai_kieu.*DataFrame.*{kieu}"):
        bo.ap_dung(pd.DataFrame({"period": [202301]}))


def test_bo_lam_sach_chay_tuan_tu_va_tong_hop_so_dem() -> None:
    class BuocDoiKy(BuocLamSach):
        @property
        def ten(self) -> str:
            return "doi_ky"

        def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
            bang["period"] = pd.to_datetime(bang["period"], format="%Y%m")
            return self.ghi_thong_ke(bang, kieu_sai=len(bang))

    class BuocChonNam(BuocLamSach):
        @property
        def ten(self) -> str:
            return "chon_nam"

        def ap_dung(self, bang: pd.DataFrame) -> pd.DataFrame:
            return bang.loc[bang["period"].dt.year == 2023].copy()

    truoc = pd.DataFrame({"period": ["202301", "202401"]})
    bo = BoLamSach([BuocDoiKy(), BuocChonNam()], cot_bat_buoc=("period",))

    sau = bo.ap_dung(truoc)

    assert sau["period"].tolist() == [pd.Timestamp("2023-01-01")]
    assert thong_ke_lam_sach(truoc, sau) == {
        "gia_tri_thieu": 0,
        "ban_ghi_trung": 0,
        "kieu_sai": 2,
        "danh_muc_chuan_hoa": 0,
    }
    pd.testing.assert_frame_equal(truoc, pd.DataFrame({"period": ["202301", "202401"]}))
    pd.testing.assert_frame_equal(bo.ap_dung(truoc), sau)
    assert bo.ap_dung(truoc).attrs == sau.attrs
    assert not truoc.attrs


def test_thong_ke_lam_sach_co_du_bon_khoa_khi_chua_co_buoc_bao_so() -> None:
    truoc = pd.DataFrame({"period": [202301]})
    sau = BoLamSach().ap_dung(truoc)

    assert thong_ke_lam_sach(truoc, sau) == {
        "gia_tri_thieu": 0,
        "ban_ghi_trung": 0,
        "kieu_sai": 0,
        "danh_muc_chuan_hoa": 0,
    }


def test_bao_cao_lam_sach_tra_ban_sao_thong_ke() -> None:
    bang = pd.DataFrame({"period": [202301]})
    bao_cao = BaoCaoLamSach(bang, BuocLamSach.ghi_thong_ke(bang.copy(), kieu_sai=1))

    thong_ke = bao_cao.thong_ke
    thong_ke["kieu_sai"] = 9

    assert bao_cao.thong_ke["kieu_sai"] == 1
