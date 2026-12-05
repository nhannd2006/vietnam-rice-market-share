"""Kiểm thử cho src/thi_phan_gao/lam_sach.py: khung làm sạch, bộ điều phối và các bước làm sạch."""

import json
from pathlib import Path

import pandas as pd
import pytest

from thi_phan_gao import lam_sach, nap_du_lieu, thong_ke_lam_sach
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lam_sach import BaoCaoLamSach, BoLamSach, BuocGiuDongTong
from thi_phan_gao.lop_co_so import (
    BangRongError,
    BuocLamSach,
    CauHinhError,
    CotToanThieuError,
    DuLieuKhongHopLeError,
    KhoaTrungError,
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


# ---------------------------------------------------------------- BuocGiuDongTong

GOC_KHO = Path(__file__).resolve().parents[1]
MAU = Path(__file__).resolve().parent / "du_lieu_mau"
CAU_HINH_TEP = GOC_KHO / "cau_hinh.yaml"


def tao_buoc_giu_dong_tong() -> BuocGiuDongTong:
    """Bước giữ dòng gộp với mã "tổng" của Comtrade, đối tác World mã 0 và sai số 1%."""
    return BuocGiuDongTong("C00", 0, 0, 0, 0.01)


def dong_nhap(doi_tac: int, gia_tri: float, thu_tuc: str = "C00", van_tai: int = 0) -> dict:
    """Một dòng Indonesia (360) nhập mã 1006 tháng 05/2023, đủ các cột BuocGiuDongTong cần."""
    return {
        "flowCode": "M",
        "cmdCode": "1006",
        "period": "202305",
        "reporterCode": 360,
        "partnerCode": doi_tac,
        "customsCode": thu_tuc,
        "motCode": van_tai,
        "partner2Code": 0,
        "primaryValue": float(gia_tri),
    }


@pytest.fixture
def bang_hai_muc():
    # Indonesia mua của Việt Nam (704) 100 và Thái Lan (764) 50, nên dòng World (0) là 150
    return pd.DataFrame(
        [
            dong_nhap(0, 150),  # 0: dòng gộp World
            dong_nhap(0, 100, thu_tuc="C01"),  # 1, 2: World chia theo thủ tục
            dong_nhap(0, 50, thu_tuc="C02"),
            dong_nhap(704, 100),  # 3: dòng gộp Việt Nam
            dong_nhap(704, 60, van_tai=1000),  # 4, 5: Việt Nam chia theo vận tải
            dong_nhap(704, 40, van_tai=2000),
            dong_nhap(704, 60, thu_tuc="C01", van_tai=1000),  # 6, 7: chia theo thủ tục và vận tải
            dong_nhap(704, 40, thu_tuc="C01", van_tai=2000),
            dong_nhap(764, 50),  # 8: dòng gộp Thái Lan
        ]
    )


def test_giu_dong_tong_chi_giu_dong_gop_cua_doi_tac(bang_hai_muc):
    sau = tao_buoc_giu_dong_tong().ap_dung(bang_hai_muc)
    assert list(sau["partnerCode"]) == [704, 764]
    assert list(sau.index) == [0, 1]
    # cộng mọi dòng thì ra 650; chỉ giữ dòng gộp thì bằng đúng dòng World
    assert bang_hai_muc["primaryValue"].sum() == 650
    assert sau["primaryValue"].sum() == 150


def test_giu_dong_tong_dem_ban_ghi_trung_qua_bo_lam_sach(bang_hai_muc):
    buoc = tao_buoc_giu_dong_tong()
    sau = BoLamSach([buoc]).ap_dung(bang_hai_muc)
    assert thong_ke_lam_sach(bang_hai_muc, sau) == {
        "gia_tri_thieu": 0,
        "ban_ghi_trung": 7,
        "kieu_sai": 0,
        "danh_muc_chuan_hoa": 0,
    }
    # ba bộ chia nhỏ: World theo thủ tục, Việt Nam theo vận tải, Việt Nam theo thủ tục và vận tải
    assert buoc.doi_chieu == {
        "dong_vao": 9,
        "dong_chia_nho": 6,
        "dong_world": 1,
        "dong_ra": 2,
        "bo_chia_nho": 3,
        "bo_chia_nho_lech": 0,
        "bo_thieu_dong_gop": 0,
        "bo_world": 1,
        "bo_world_lech": 0,
        "bo_world_thieu_doi_tac": 0,
    }


def test_giu_dong_tong_khong_sua_dau_vao(bang_hai_muc):
    truoc = bang_hai_muc.copy()
    tao_buoc_giu_dong_tong().ap_dung(bang_hai_muc)
    pd.testing.assert_frame_equal(bang_hai_muc, truoc)
    assert not bang_hai_muc.attrs


def test_giu_dong_tong_dem_bo_lech_va_ghi_nhat_ky(bang_hai_muc, caplog):
    bang_hai_muc.loc[5, "primaryValue"] = 70  # Việt Nam chia theo vận tải: 60 + 70 khác 100
    bang_hai_muc.loc[8, "primaryValue"] = 80  # tổng đối tác 100 + 80 khác World 150
    buoc = tao_buoc_giu_dong_tong()
    sau = buoc.ap_dung(bang_hai_muc)
    assert buoc.doi_chieu["bo_chia_nho_lech"] == 1 and buoc.doi_chieu["bo_world_lech"] == 1
    assert "lệch dòng gộp" in caplog.text and "lệch dòng World" in caplog.text
    # lệch chỉ được ghi lại, dòng gộp vẫn được giữ
    assert list(sau["primaryValue"]) == [100, 80]


def test_giu_dong_tong_lech_trong_sai_so_khong_tinh(bang_hai_muc):
    bang_hai_muc.loc[5, "primaryValue"] = 40.5  # lệch 0,5%, dưới sai số 1%
    buoc = tao_buoc_giu_dong_tong()
    buoc.ap_dung(bang_hai_muc)
    assert buoc.doi_chieu["bo_chia_nho_lech"] == 0


def test_giu_dong_tong_dem_bo_thieu_dong_gop(bang_hai_muc, caplog):
    buoc = tao_buoc_giu_dong_tong()
    sau = buoc.ap_dung(bang_hai_muc.drop(index=3))  # bỏ dòng gộp Việt Nam
    assert buoc.doi_chieu["bo_thieu_dong_gop"] == 2
    assert list(sau["partnerCode"]) == [764]
    assert "không có dòng gộp" in caplog.text


def test_giu_dong_tong_doi_chieu_ca_dong_trong_ma_doi_tac(bang_hai_muc):
    # dòng 4, 5 trống mã đối tác: vẫn vào phép đối chiếu và không khớp dòng gộp nào
    bang = bang_hai_muc.assign(partnerCode=[0, 0, 0, 704, None, None, 704, 704, 764])
    buoc = tao_buoc_giu_dong_tong()
    buoc.ap_dung(bang)
    assert buoc.doi_chieu["bo_chia_nho"] == 3 and buoc.doi_chieu["bo_thieu_dong_gop"] == 1


def test_giu_dong_tong_dem_bo_world_thieu_doi_tac(bang_hai_muc, caplog):
    bang_hai_muc.loc[[0, 1, 2], "period"] = "202306"  # tháng 06 chỉ có dòng World
    buoc = tao_buoc_giu_dong_tong()
    buoc.ap_dung(bang_hai_muc)
    assert buoc.doi_chieu["bo_world_thieu_doi_tac"] == 1
    assert "không có dòng đối tác cụ thể" in caplog.text


def test_giu_dong_tong_trung_khoa_bao_loi(bang_hai_muc):
    bang = bang_hai_muc.loc[[3, 3, 8]]  # dòng gộp Việt Nam lặp hai lần
    with pytest.raises(KhoaTrungError, match="trùng khóa"):
        tao_buoc_giu_dong_tong().ap_dung(bang)


def test_giu_dong_tong_thieu_cot_bao_loi(bang_hai_muc):
    with pytest.raises(ThieuCotError, match="motCode"):
        tao_buoc_giu_dong_tong().ap_dung(bang_hai_muc.drop(columns="motCode"))


def test_giu_dong_tong_bang_rong_bao_loi(bang_hai_muc):
    with pytest.raises(BangRongError):
        tao_buoc_giu_dong_tong().ap_dung(bang_hai_muc.head(0))


def test_giu_dong_tong_ma_tong_sai_kieu_bao_loi(bang_hai_muc):
    # motCode đọc thành chuỗi "0" thì không dòng nào khớp mã tổng 0
    bang = bang_hai_muc.assign(motCode="0")
    with pytest.raises(BangRongError, match="không còn dòng gộp"):
        tao_buoc_giu_dong_tong().ap_dung(bang)


def test_giu_dong_tong_tu_cau_hinh_doc_dung_khoa():
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    buoc = BuocGiuDongTong.tu_cau_hinh(cau_hinh)
    du_lieu = cau_hinh["du_lieu"]
    assert buoc.ma_thu_tuc_tong == du_lieu["ma_thu_tuc_tong"]
    assert buoc.ma_van_tai_tong == du_lieu["ma_van_tai_tong"]
    assert buoc.ma_nuoc_gui_tong == du_lieu["ma_nuoc_gui_tong"]
    assert buoc.ma_doi_tac_world == du_lieu["ma_doi_tac_world"]
    assert buoc.sai_so == cau_hinh["nguong"]["sai_so_tong_doi_tac"]


def test_giu_dong_tong_tu_cau_hinh_thieu_khoa_bao_loi():
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    del cau_hinh["du_lieu"]["ma_doi_tac_world"]
    with pytest.raises(CauHinhError, match="ma_doi_tac_world"):
        BuocGiuDongTong.tu_cau_hinh(cau_hinh)


def test_giu_dong_tong_repr_ghi_du_tham_so():
    assert repr(tao_buoc_giu_dong_tong()) == "BuocGiuDongTong('C00', 0, 0, 0, 0.01)"


def test_giu_dong_tong_tren_du_lieu_mau():
    buoc = BuocGiuDongTong.tu_cau_hinh(CauHinh.tu_tep(CAU_HINH_TEP))
    sau = buoc.ap_dung(nap_du_lieu(MAU))
    # đếm thẳng trong các tệp JSON mẫu: dòng gộp có đối tác khác World
    so_dong_gop = sum(
        d["customsCode"] == "C00"
        and d["motCode"] == 0
        and d["partner2Code"] == 0
        and d["partnerCode"] != 0
        for tep in (MAU / "data/raw/un_comtrade").glob("*/*.json")
        for d in json.loads(tep.read_bytes())["data"]
    )
    khoa = ["flowCode", "cmdCode", "period", "reporterCode", "partnerCode"]
    assert len(sau) == so_dong_gop and not sau.duplicated(khoa).any()
    assert buoc.doi_chieu["bo_chia_nho_lech"] == 0 and buoc.doi_chieu["bo_world_lech"] == 0
