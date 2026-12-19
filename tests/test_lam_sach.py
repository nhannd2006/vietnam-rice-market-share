"""Kiểm thử cho src/thi_phan_gao/lam_sach.py: khung làm sạch, bộ điều phối và các bước làm sạch."""

import json
import subprocess
import sys
from pathlib import Path
from shutil import copyfile

import numpy as np
import pandas as pd
import pytest
import yaml

from thi_phan_gao import lam_sach, nap_du_lieu, thong_ke_lam_sach
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lam_sach import (
    BaoCaoLamSach,
    BoLamSach,
    BuocChuanHoaDanhMuc,
    BuocChuyenKieu,
    BuocGhepNguonPhu,
    BuocGiuDongTong,
    BuocHieuChinhKhoiLuong,
    BuocLapLuoiThang,
)
from thi_phan_gao.lop_co_so import (
    BangRongError,
    BuocLamSach,
    CauHinhError,
    CotToanThieuError,
    DuLieuKhongHopLeError,
    KhoaTrungError,
    ThieuCotError,
)

TEP_HOP_NHAT_MAU = Path(__file__).parent / "du_lieu_mau" / "gao_hop_nhat_v17.csv"
GOC_KHO = Path(__file__).resolve().parents[1]


def doc_bang_comtrade_mau() -> pd.DataFrame:
    """Đọc dữ liệu Comtrade mẫu để kiểm tra các cột đầu vào."""
    tep = MAU / "data/raw/un_comtrade/1006_nhap_day_du/202306.json"
    du_lieu = json.loads(tep.read_text(encoding="utf-8"))
    return pd.DataFrame(du_lieu["data"])


def test_lam_sach_bang_rong() -> None:
    with pytest.raises(BangRongError, match="không có dòng"):
        lam_sach(pd.DataFrame())


def test_lam_sach_thieu_cot_bat_buoc() -> None:
    bang = doc_bang_comtrade_mau()
    bang = bang.drop(columns="period")

    with pytest.raises(ThieuCotError, match="period"):
        lam_sach(bang)


def test_lam_sach_cot_bat_buoc_toan_thieu() -> None:
    bang = doc_bang_comtrade_mau()
    bang["primaryValue"] = pd.NA

    with pytest.raises(CotToanThieuError, match="primaryValue"):
        lam_sach(bang)


def test_lam_sach_cho_phep_khoi_luong_toan_thieu() -> None:
    truoc = pd.read_csv(TEP_HOP_NHAT_MAU)
    truoc["netWgt"] = pd.NA
    sau = lam_sach(truoc)
    co_bao_cao = sau.loc[sau["thang_co_bao_cao"]].set_index("nguon_cung")

    assert co_bao_cao["primaryValue"].to_dict() == {"VNM": 100, "NGUON_KHAC": 50}
    assert co_bao_cao["kl_dung"].isna().all()
    assert (co_bao_cao["nguon_kl"] == "thieu").all()


def _kiem_tra_usd_khi_thieu_kg(kieu_usd: str) -> None:
    """Giữ trị giá giao dịch khi khối lượng thiếu và không thể tính đơn giá."""
    truoc = pd.read_csv(TEP_HOP_NHAT_MAU, dtype={"primaryValue": kieu_usd})
    ban_sao = truoc.copy(deep=True)

    sau = lam_sach(truoc)

    dong_vnm = sau.loc[sau["nguon_cung"] == "VNM"].iloc[0]
    assert dong_vnm["primaryValue"] == 100
    assert pd.isna(dong_vnm["kl_dung"])
    assert pd.isna(dong_vnm["don_gia"])
    assert not dong_vnm["don_gia_hop_le"]
    pd.testing.assert_frame_equal(truoc, ban_sao)


def test_lam_sach_giu_usd_kieu_int64_khi_thieu_kg() -> None:
    _kiem_tra_usd_khi_thieu_kg("Int64")


def test_lam_sach_giu_usd_kieu_float64_khi_thieu_kg() -> None:
    _kiem_tra_usd_khi_thieu_kg("Float64")


def test_lam_sach_giu_dung_tong_khi_cac_ma_tong_doc_dang_chuoi() -> None:
    truoc = pd.read_csv(
        TEP_HOP_NHAT_MAU,
        dtype={
            "reporterCode": "string", "partnerCode": "string",
            "motCode": "string", "partner2Code": "string",
        },
    )
    truoc["partnerCode"] = truoc["partnerCode"].str.zfill(3)

    sau = lam_sach(truoc)

    assert sau["primaryValue"].sum() == 150
    assert sau.loc[sau["thang_co_bao_cao"], "nguon_cung"].tolist() == ["VNM", "NGUON_KHAC"]
    assert thong_ke_lam_sach(truoc, sau)["ban_ghi_trung"] == 2


def test_lam_sach_ma_van_tai_khong_nguyen() -> None:
    bang = pd.read_csv(TEP_HOP_NHAT_MAU, dtype={"motCode": float})
    bang.loc[0, "motCode"] = 0.5
    with pytest.raises(DuLieuKhongHopLeError, match="motCode phải chứa mã nguyên"):
        lam_sach(bang)


def test_lam_sach_ma_doi_tac_khong_nguyen() -> None:
    bang = pd.read_csv(TEP_HOP_NHAT_MAU, dtype={"partnerCode": "string"})
    bang.loc[0, "partnerCode"] = "704.5"
    with pytest.raises(DuLieuKhongHopLeError, match="partnerCode phải chứa mã nguyên"):
        lam_sach(bang)


def test_thong_ke_lam_sach_khop_tinh_tay() -> None:
    truoc = pd.read_csv(TEP_HOP_NHAT_MAU)
    ban_sao = truoc.copy(deep=True)
    sau = lam_sach(truoc)

    # Bỏ World và dòng chia nhỏ, còn 3 dòng. Mỗi dòng đổi kỳ và 2 mã nước.
    # Úc chỉ báo cáo 1/60 tháng. Cộng 59 tháng thiếu với 2 ô (kg = 0 và mã đơn vị = -1).
    # Hai dòng nhập từ vùng mẫu được đếm trước khi ghép HS 100630 vào cột phụ.
    assert thong_ke_lam_sach(truoc, sau) == {
        "gia_tri_thieu": 61,
        "ban_ghi_trung": 2,
        "kieu_sai": 9,
        "danh_muc_chuan_hoa": 2,
    }
    co_bao_cao = sau.loc[sau["thang_co_bao_cao"]].set_index("nguon_cung")
    assert co_bao_cao["primaryValue"].to_dict() == {"VNM": 100, "NGUON_KHAC": 50}
    assert co_bao_cao["gia_tri_100630"].to_dict() == {"VNM": 0, "NGUON_KHAC": 30}
    assert sau.loc[~sau["thang_co_bao_cao"], "primaryValue"].isna().all()

    lan_hai = lam_sach(truoc)
    pd.testing.assert_frame_equal(lan_hai, sau)
    assert lan_hai.attrs == sau.attrs
    pd.testing.assert_frame_equal(truoc, ban_sao)
    assert truoc.attrs == ban_sao.attrs


@pytest.fixture
def tep_cau_hinh_cli(tmp_path: Path) -> Path:
    """Đặt các đầu ra CLI trong thư mục kiểm thử tạm."""
    cau_hinh = yaml.safe_load((GOC_KHO / "cau_hinh.yaml").read_text(encoding="utf-8"))
    cau_hinh["duong_dan"].update(
        interim=str(tmp_path),
        hop_nhat=str(tmp_path / "gao_hop_nhat.csv"),
        processed=str(tmp_path / "processed"),
        thong_ke_lam_sach=str(tmp_path / "processed" / "thong_ke_lam_sach.json"),
        hinh=str(tmp_path / "hinh"),
        bang=str(tmp_path / "bang"),
        nhat_ky=str(tmp_path / "nhat_ky.log"),
    )
    tep = tmp_path / "cau_hinh.yaml"
    tep.write_text(yaml.safe_dump(cau_hinh, allow_unicode=True), encoding="utf-8")
    return tep


def _chay_cli_lam_sach(
    tep_cau_hinh: Path, giai_doan: str = "lam-sach"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable, "-X", "utf8", str(GOC_KHO / "chay.py"),
            "--giai-doan", giai_doan, "--cau-hinh", str(tep_cau_hinh),
        ],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


def _doi_duong_dan(tep: Path, khoa: str, gia_tri: str | int) -> None:
    """Thay một đường dẫn trong bản cấu hình tạm của kiểm thử."""
    cau_hinh = yaml.safe_load(tep.read_text(encoding="utf-8"))
    cau_hinh["duong_dan"][khoa] = gia_tri
    tep.write_text(yaml.safe_dump(cau_hinh, allow_unicode=True), encoding="utf-8")


def _kiem_tra_loi_cli(tep: Path, giai_doan: str = "lam-sach") -> str:
    """Kiểm tra lệnh thất bại và trả về dòng báo lỗi để đối chiếu nội dung."""
    ket_qua = _chay_cli_lam_sach(tep, giai_doan)
    assert ket_qua.returncode == 1
    assert ket_qua.stdout == ""
    cac_dong = ket_qua.stderr.splitlines()
    assert len(cac_dong) == 1
    assert cac_dong[0].startswith("[loi] ")
    return cac_dong[0]


def _kiem_tra_csv_va_thong_ke(tep_cau_hinh_cli: Path, den_nam: int, so_dong: int) -> None:
    """Kiểm tra kết quả theo năm kết thúc do người dùng chọn."""
    thu_muc = tep_cau_hinh_cli.parent
    copyfile(TEP_HOP_NHAT_MAU, thu_muc / "gao_hop_nhat.csv")
    cau_hinh = yaml.safe_load(tep_cau_hinh_cli.read_text(encoding="utf-8"))
    cau_hinh["nguon"]["un_comtrade"]["den_nam"] = den_nam
    tep_cau_hinh_cli.write_text(
        yaml.safe_dump(cau_hinh, allow_unicode=True), encoding="utf-8"
    )

    ket_qua = _chay_cli_lam_sach(tep_cau_hinh_cli)

    assert ket_qua.returncode == 0, ket_qua.stderr
    assert ket_qua.stdout.splitlines() == ["[xong] lam-sach"]
    sau = pd.read_csv(thu_muc / "processed" / "gao_sach.csv", parse_dates=["period"])
    assert len(sau) == so_dong
    assert sau["period"].max() == pd.Timestamp(den_nam, 12, 1)
    assert sau.loc[sau["thang_co_bao_cao"], "primaryValue"].sum() == 150
    nhat_ky = (thu_muc / "nhat_ky.log").read_text(encoding="utf-8")
    assert "'danh_muc_chuan_hoa': 2" in nhat_ky

    tep_json = thu_muc / "processed" / "thong_ke_lam_sach.json"
    bao_cao = json.loads(tep_json.read_text(encoding="utf-8"))
    assert bao_cao["so_dong_tho"] == 5
    assert bao_cao["so_dong_sach"] == so_dong
    # Hai ô thiếu và tất cả các tháng sau tháng 1/2021.
    so_thang = (den_nam - 2021 + 1) * 12
    assert bao_cao["thong_ke_lam_sach"] == {
        "gia_tri_thieu": 2 + (so_thang - 1),
        "ban_ghi_trung": 2,
        "kieu_sai": 9,
        "danh_muc_chuan_hoa": 2,
    }


def test_chay_lam_sach_ghi_csv_va_thong_ke(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_csv_va_thong_ke(tep_cau_hinh_cli, 2025, 61)


def test_chay_lam_sach_theo_nam_ket_thuc(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_csv_va_thong_ke(tep_cau_hinh_cli, 2021, 13)


def test_chay_lam_sach_thieu_csv_dau_vao(tep_cau_hinh_cli: Path) -> None:
    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "gao_hop_nhat.csv" in dong_loi
    assert not (tep_cau_hinh_cli.parent / "processed" / "gao_sach.csv").exists()


def test_chay_lam_sach_bao_loi_khi_processed_la_tep(tep_cau_hinh_cli: Path) -> None:
    thu_muc = tep_cau_hinh_cli.parent
    copyfile(TEP_HOP_NHAT_MAU, thu_muc / "gao_hop_nhat.csv")
    tep_co_san = thu_muc / "processed"
    tep_co_san.write_text("Giữ tệp có sẵn", encoding="utf-8")
    _doi_duong_dan(tep_cau_hinh_cli, "processed", str(tep_co_san))

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert str(tep_co_san) in dong_loi
    assert tep_co_san.read_text(encoding="utf-8") == "Giữ tệp có sẵn"


def test_chay_lam_sach_khong_ghi_de_csv_dau_vao(tep_cau_hinh_cli: Path) -> None:
    thu_muc = tep_cau_hinh_cli.parent
    processed = thu_muc / "processed"
    processed.mkdir()
    tep_vao = processed / "gao_sach.csv"
    copyfile(TEP_HOP_NHAT_MAU, tep_vao)
    ban_dau = tep_vao.read_bytes()
    duong_dan_trung = processed / ".." / "processed" / "gao_sach.csv"
    _doi_duong_dan(tep_cau_hinh_cli, "hop_nhat", str(duong_dan_trung))

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "cùng một tệp" in dong_loi
    assert tep_vao.read_bytes() == ban_dau


def _kiem_tra_trung_tep(
    tep_cau_hinh_cli: Path, khoa: str, vai_tro: str, giai_doan: str = "lam-sach"
) -> None:
    """Khi hai đường dẫn trùng nhau, lệnh phải dừng trước khi ghi bất kỳ tệp nào."""
    thu_muc = tep_cau_hinh_cli.parent
    tep_vao = thu_muc / "gao_hop_nhat.csv"
    copyfile(TEP_HOP_NHAT_MAU, tep_vao)
    tep_ra = thu_muc / "processed" / "gao_sach.csv"
    tep_ra.parent.mkdir()
    tep_ra.write_text("Kết quả của lần chạy trước", encoding="utf-8")
    cac_tep = {"hop_nhat": tep_vao, "gao_sach": tep_ra, "cau_hinh": tep_cau_hinh_cli}
    tep_nhat_ky = thu_muc / "nhat_ky.log"
    tep_nhat_ky.write_text("Nhật ký cũ", encoding="utf-8")
    cac_tep["nhat_ky"] = tep_nhat_ky
    _doi_duong_dan(tep_cau_hinh_cli, khoa, str(cac_tep[vai_tro]))
    ban_dau = {}
    for tep in cac_tep.values():
        ban_dau[tep] = tep.read_bytes()

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli, giai_doan)
    assert "cùng một tệp" in dong_loi
    ten = "nhật ký" if khoa == "nhat_ky" else khoa
    assert ten in dong_loi
    for tep, noi_dung in ban_dau.items():
        assert tep.read_bytes() == noi_dung


def test_chay_lam_sach_nhat_ky_trung_dau_vao(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "nhat_ky", "hop_nhat")


def test_chay_lam_sach_nhat_ky_trung_dau_ra(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "nhat_ky", "gao_sach")


def test_chay_lam_sach_nhat_ky_trung_cau_hinh(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "nhat_ky", "cau_hinh")


def test_chay_lam_sach_bao_ve_dau_vao_khi_chay_tat_ca(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "nhat_ky", "hop_nhat", "tat-ca")


def test_chay_lam_sach_json_trung_csv_dau_vao(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "thong_ke_lam_sach", "hop_nhat")


def test_chay_lam_sach_json_trung_csv_dau_ra(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "thong_ke_lam_sach", "gao_sach")


def test_chay_lam_sach_json_trung_nhat_ky(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "thong_ke_lam_sach", "nhat_ky")


def test_chay_lam_sach_json_trung_cau_hinh(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_trung_tep(tep_cau_hinh_cli, "thong_ke_lam_sach", "cau_hinh")


def test_chay_lam_sach_tep_tam_json_trung_dau_vao(tep_cau_hinh_cli: Path) -> None:
    tep_vao = tep_cau_hinh_cli.parent / "processed" / ".thong_ke_lam_sach.json.tam"
    tep_vao.parent.mkdir()
    copyfile(TEP_HOP_NHAT_MAU, tep_vao)
    _doi_duong_dan(tep_cau_hinh_cli, "hop_nhat", str(tep_vao))

    loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "cùng một tệp" in loi
    assert tep_vao.read_bytes() == TEP_HOP_NHAT_MAU.read_bytes()


def test_chay_lam_sach_duong_dan_json_sai_kieu(tep_cau_hinh_cli: Path) -> None:
    _doi_duong_dan(tep_cau_hinh_cli, "thong_ke_lam_sach", 5)
    loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "duong_dan.thong_ke_lam_sach" in loi
    assert not (tep_cau_hinh_cli.parent / "nhat_ky.log").exists()


def test_chay_lam_sach_duong_dan_json_la_thu_muc(tep_cau_hinh_cli: Path) -> None:
    _doi_duong_dan(tep_cau_hinh_cli, "thong_ke_lam_sach", str(tep_cau_hinh_cli.parent))
    loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "thong_ke_lam_sach" in loi and "phải là tệp" in loi


def test_chay_lam_sach_bao_loi_khi_duong_dan_nhat_ky_la_thu_muc(
    tep_cau_hinh_cli: Path,
) -> None:
    thu_muc = tep_cau_hinh_cli.parent
    tep_nhat_ky = thu_muc / "nhat_ky.log"
    tep_nhat_ky.mkdir()

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert str(tep_nhat_ky) in dong_loi
    assert "phải là tệp" in dong_loi


def test_chay_lam_sach_bao_khoa_duong_dan_sai_kieu(tep_cau_hinh_cli: Path) -> None:
    _doi_duong_dan(tep_cau_hinh_cli, "processed", 5)

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert str(tep_cau_hinh_cli) in dong_loi
    assert "duong_dan.processed" in dong_loi


def test_chay_lam_sach_tu_choi_ten_cot_csv_trung(tep_cau_hinh_cli: Path) -> None:
    thu_muc = tep_cau_hinh_cli.parent
    bang = pd.read_csv(TEP_HOP_NHAT_MAU)
    cot_trung = pd.DataFrame({"primaryValue": [999] * len(bang)})
    pd.concat([bang, cot_trung], axis=1).to_csv(thu_muc / "gao_hop_nhat.csv", index=False)

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "gao_hop_nhat.csv" in dong_loi
    assert "tên cột bị trùng" in dong_loi and "primaryValue" in dong_loi
    assert not (thu_muc / "processed" / "gao_sach.csv").exists()


def _kiem_tra_usd_sai(tep_cau_hinh_cli: Path, gia_tri_sai: str) -> None:
    """Kiểm tra lỗi giá trị USD khi chưa có tệp đầu ra."""
    thu_muc = tep_cau_hinh_cli.parent
    bang = pd.read_csv(TEP_HOP_NHAT_MAU, dtype={"primaryValue": "string"})
    bang.loc[0, "primaryValue"] = gia_tri_sai
    bang.to_csv(thu_muc / "gao_hop_nhat.csv", index=False)

    dong_loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "gao_hop_nhat.csv" in dong_loi
    assert "primaryValue" in dong_loi
    assert not (thu_muc / "processed" / "gao_sach.csv").exists()


def test_chay_lam_sach_usd_la_chu(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_usd_sai(tep_cau_hinh_cli, "khong_phai_so")


def test_chay_lam_sach_usd_vo_cuc(tep_cau_hinh_cli: Path) -> None:
    _kiem_tra_usd_sai(tep_cau_hinh_cli, "inf")


def test_chay_lam_sach_giu_ket_qua_cu_khi_dau_vao_sai(tep_cau_hinh_cli: Path) -> None:
    thu_muc = tep_cau_hinh_cli.parent
    bang = pd.read_csv(TEP_HOP_NHAT_MAU, dtype={"primaryValue": "string"})
    bang.loc[0, "primaryValue"] = "sai"
    bang.to_csv(thu_muc / "gao_hop_nhat.csv", index=False)

    tep_ra = thu_muc / "processed" / "gao_sach.csv"
    tep_ra.parent.mkdir()
    tep_ra.write_bytes(b"primaryValue\n150\n")
    tep_json = tep_ra.parent / "thong_ke_lam_sach.json"
    tep_json.write_bytes(b'{"so_dong_sach": 61}')

    loi = _kiem_tra_loi_cli(tep_cau_hinh_cli)
    assert "primaryValue" in loi
    assert tep_ra.read_bytes() == b"primaryValue\n150\n"
    assert tep_json.read_bytes() == b'{"so_dong_sach": 61}'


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

    lan_hai = bo.ap_dung(truoc)
    pd.testing.assert_frame_equal(lan_hai, sau)
    assert lan_hai.attrs == sau.attrs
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


def test_bao_cao_lam_sach_cong_so_dem_cua_hai_buoc() -> None:
    cac_buoc = [{"kieu_sai": 2}, {"kieu_sai": 3}]

    assert BaoCaoLamSach.tong_hop(cac_buoc) == {
        "gia_tri_thieu": 0,
        "ban_ghi_trung": 0,
        "kieu_sai": 5,
        "danh_muc_chuan_hoa": 0,
    }


def test_bao_cao_lam_sach_tu_choi_so_am() -> None:
    with pytest.raises(DuLieuKhongHopLeError, match="kieu_sai"):
        BaoCaoLamSach.tong_hop([{"kieu_sai": -1}])


def test_bao_cao_lam_sach_tu_choi_so_thap_phan() -> None:
    with pytest.raises(DuLieuKhongHopLeError, match="kieu_sai"):
        BaoCaoLamSach.tong_hop([{"kieu_sai": 1.5}])


def test_bao_cao_lam_sach_tu_choi_gia_tri_logic() -> None:
    with pytest.raises(DuLieuKhongHopLeError, match="kieu_sai"):
        BaoCaoLamSach.tong_hop([{"kieu_sai": True}])


def test_bao_cao_lam_sach_tu_choi_khoa_la() -> None:
    with pytest.raises(DuLieuKhongHopLeError, match="khoa_la"):
        BaoCaoLamSach.tong_hop([{"khoa_la": 1}])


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


def test_chuyen_kieu_chuan_hoa_va_dem_o() -> None:
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    buoc = BuocChuyenKieu.tu_cau_hinh(cau_hinh)
    truoc = pd.DataFrame(
        {
            "period": [202305, "202307", 202307.0, "202307"],
            "reporterCode": [36, "036", 36.0, "036"],
            "partnerCode": ["4", None, "704", "764"],
            "netWgt": ["100", 0, 50, None],
            "qty": [110, 20, 0, "sai"],
            "qtyUnitCode": [8, "8", -1, None],
            "primaryValue": [100, 200, 300, 400],
            "isNetWgtEstimated": [False, True, False, False],
        },
        index=[11, 22, 33, 44],
    )
    ban_sao = truoc.copy(deep=True)
    bo = BoLamSach([buoc])
    sau = bo.ap_dung(truoc)

    pd.testing.assert_frame_equal(truoc, ban_sao)
    assert not truoc.attrs
    assert sau.index.equals(truoc.index)
    assert sau["period"].dt.day.eq(1).all()
    assert sau["thang"].tolist() == [pd.Period(thang) for thang in ["2023-05"] + ["2023-07"] * 3]
    assert sau["reporterCode"].tolist() == ["036"] * 4
    assert sau.at[11, "partnerCode"] == "004" and pd.isna(sau.at[22, "partnerCode"])
    assert pd.isna(sau.at[22, "netWgt"])
    assert sau.at[33, "netWgt"] == 50 and pd.isna(sau.at[33, "qtyUnitCode"])
    assert pd.isna(sau.at[44, "qty"])
    assert not sau.at[11, "co_lech_so_luong"]
    assert sau.loc[[22, 33, 44], "co_lech_so_luong"].isna().all()
    pd.testing.assert_series_equal(sau["primaryValue"], truoc["primaryValue"])
    pd.testing.assert_series_equal(sau["isNetWgtEstimated"], truoc["isNetWgtEstimated"])
    # 4 kỳ, 2 mã nước báo cáo, 1 mã đối tác, 1 kg dạng chuỗi, 1 qty sai và 1 mã đơn vị dạng chuỗi.
    assert thong_ke_lam_sach(truoc, sau) == {
        "gia_tri_thieu": 2,  # Một netWgt bằng 0 và một qtyUnitCode bằng -1.
        "ban_ghi_trung": 0,
        "kieu_sai": 10,
        "danh_muc_chuan_hoa": 0,
    }
    chay_lai = bo.ap_dung(sau)
    pd.testing.assert_frame_equal(chay_lai, sau)
    assert thong_ke_lam_sach(sau, chay_lai) == {
        "gia_tri_thieu": 0,
        "ban_ghi_trung": 0,
        "kieu_sai": 0,
        "danh_muc_chuan_hoa": 0,
    }


def test_chuyen_kieu_chi_so_sanh_luong_co_don_vi_kg() -> None:
    buoc = BuocChuyenKieu.tu_cau_hinh(CauHinh.tu_tep(CAU_HINH_TEP))
    bang = pd.DataFrame(
        {
            "period": "202305",
            "reporterCode": 36,
            "partnerCode": 704,
            "netWgt": [100, 100, 100, 100, 100, -10, float("inf")],
            "qty": [90, 110, 111, 1, 0, 120, 120],
            "qtyUnitCode": [8, 8, 8, 7, 8, 8, 8],
        }
    )
    sau = buoc.ap_dung(bang)
    mong_doi = pd.Series(
        [False, False, True, pd.NA, pd.NA, pd.NA, pd.NA],
        dtype="boolean",
        name="co_lech_so_luong",
    )
    pd.testing.assert_series_equal(sau["co_lech_so_luong"], mong_doi)
    assert sau["qtyUnitCode"].iloc[3] == 7
    assert sau["netWgt"].iloc[5:].isna().all()


def tao_bang_chuyen_kieu() -> pd.DataFrame:
    """Tạo một giao dịch hợp lệ để mỗi kiểm thử thay các ô cần kiểm tra."""
    bang = pd.DataFrame([dong_nhap(704, 100)])
    bang["netWgt"] = 100
    bang["qty"] = 100
    bang["qtyUnitCode"] = 8
    return bang


def tao_buoc_chuyen_kieu() -> BuocChuyenKieu:
    """Đọc mã đơn vị và ngưỡng so sánh từ cấu hình của nhóm."""
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    return BuocChuyenKieu.tu_cau_hinh(cau_hinh)


def test_chuyen_kieu_ky_khong_hop_le() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["period"] = "202313"

    with pytest.raises(DuLieuKhongHopLeError, match="period"):
        buoc.ap_dung(bang)


def test_chuyen_kieu_ma_nuoc_khong_hop_le() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["partnerCode"] = "70A"

    with pytest.raises(DuLieuKhongHopLeError, match="partnerCode"):
        buoc.ap_dung(bang)


def test_chuyen_kieu_ky_thieu_chu_so() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["period"] = "20231"

    with pytest.raises(DuLieuKhongHopLeError, match="period"):
        buoc.ap_dung(bang)


def test_chuyen_kieu_ma_nuoc_bon_chu_so() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["partnerCode"] = "1234"

    with pytest.raises(DuLieuKhongHopLeError, match="partnerCode"):
        buoc.ap_dung(bang)


def test_chuyen_kieu_nguong_lon_hon_mot() -> None:
    with pytest.raises(CauHinhError, match="ty_le_lech_so_luong"):
        BuocChuyenKieu(ma_don_vi_kg=8, ma_don_vi_thieu=-1, ty_le_lech_so_luong=1.1)


def test_chuyen_kieu_so_luong_la_gia_tri_logic() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["netWgt"] = True
    bang["qty"] = False

    sau = buoc.ap_dung(bang)

    assert pd.isna(sau.at[0, "netWgt"])
    assert pd.isna(sau.at[0, "qty"])
    assert pd.isna(sau.at[0, "co_lech_so_luong"])


def test_chuyen_kieu_hai_o_thieu_tren_cung_mot_dong() -> None:
    buoc = tao_buoc_chuyen_kieu()
    bang = tao_bang_chuyen_kieu()
    bang["netWgt"] = 0
    bang["qtyUnitCode"] = -1

    sau = buoc.ap_dung(bang)

    assert pd.isna(sau.at[0, "netWgt"])
    assert pd.isna(sau.at[0, "qtyUnitCode"])
    assert sau.at[0, "primaryValue"] == 100
    # Chỉ kỳ và hai mã nước được tính vào kieu_sai.
    assert thong_ke_lam_sach(bang, sau) == {
        "gia_tri_thieu": 2,
        "ban_ghi_trung": 0,
        "kieu_sai": 3,
        "danh_muc_chuan_hoa": 0,
    }


def test_chuyen_kieu_noi_giu_dong_tong_va_ghep_nguon_phu() -> None:
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    buoc_tong = BuocGiuDongTong.tu_cau_hinh(cau_hinh)
    buoc_kieu = BuocChuyenKieu.tu_cau_hinh(cau_hinh)
    truoc = nap_du_lieu(MAU)
    sau_tong = buoc_tong.ap_dung(truoc)
    sau_kieu = BoLamSach.tu_cau_hinh(cau_hinh, [buoc_tong, buoc_kieu]).ap_dung(truoc)
    so_dem = thong_ke_lam_sach(truoc, sau_kieu)

    assert len(sau_kieu) == len(sau_tong)
    assert so_dem["ban_ghi_trung"] == len(truoc) - len(sau_tong)
    assert so_dem["kieu_sai"] == 3 * len(sau_tong)
    assert so_dem["gia_tri_thieu"] == int(
        sau_tong["netWgt"].eq(0).sum() + sau_tong["qtyUnitCode"].eq(-1).sum()
    )
    assert sau_kieu["period"].dt.day.eq(1).all()
    pd.testing.assert_series_equal(sau_kieu["ma_iso3_nuoc_nhap"], sau_tong["ma_iso3_nuoc_nhap"])
    pd.testing.assert_series_equal(sau_kieu["ma_iso3_nuoc_ban"], sau_tong["ma_iso3_nuoc_ban"])
    pd.testing.assert_series_equal(sau_kieu["giai_doan"], sau_tong["giai_doan"])

    danh_muc = BuocChuanHoaDanhMuc.tu_cau_hinh(cau_hinh).ap_dung(sau_kieu)
    bang_rong = BuocGhepNguonPhu.tu_cau_hinh(cau_hinh).ap_dung(danh_muc)
    nhap_hs_chinh = sau_kieu["flowCode"].eq("M") & sau_kieu["cmdCode"].eq("1006")
    assert len(bang_rong) == int(nhap_hs_chinh.sum())
    assert {"period", "thang", "co_lech_so_luong"} <= set(bang_rong.columns)
# ---------------------------------------------------------------- BuocLapLuoiThang

GIAI_DOAN_LUOI = {"truoc": ["2023-01", "2023-03"], "sau": ["2023-04", "2023-06"]}


def tao_buoc_lap_luoi(ty_le_thang: float = 0.8) -> BuocLapLuoiThang:
    """Lưới 6 tháng 01–06/2023, hai giai đoạn ba tháng, ngưỡng thị phần bán 3%, xuất/nhập 1."""
    return BuocLapLuoiThang(
        "2023-01", "2023-06", GIAI_DOAN_LUOI, ["truoc", "sau"], ty_le_thang, 0.03, 1.0
    )


def dong_rong(thang: int, nhap: str, ban: str, gia_tri: float, tu_khai: float) -> dict:
    """Một dòng bảng rộng đầu vào lưới tháng: nước nhap mua của nước ban trong tháng thang/2023."""
    return {
        "period": pd.Timestamp(f"2023-{thang:02d}-01"),
        "ma_iso3_nuoc_nhap": nhap,
        "ma_iso3_nuoc_ban": ban,
        "primaryValue": float(gia_tri),
        "nhom_thu_nhap": {"PHL": "LMC", "MYS": "UMC", "IND": "LMC", "THA": "UMC"}[nhap],
        "giai_doan": "truoc" if thang <= 3 else "sau",
        "xuat_chia_nhap": tu_khai,
    }


@pytest.fixture
def bang_luoi():
    """Bốn nước nhập trong 6 tháng; tổng giá trị 2262.

    PHL mua VNM 100, THA 50, IND 200 mỗi tháng (đủ 6 tháng); MYS mua VNM 30 trong 5 tháng
    (thiếu 06/2023); IND mua THA 1 mỗi tháng và tự khai xuất/nhập 5,0; THA mua VNM 1 mỗi tháng
    và không tự khai xuất khẩu (NaN). Thị phần bán: IND 1200/2262, THA 306/2262, VNM 756/2262.
    """
    dong = []
    for thang in range(1, 7):
        dong += [
            dong_rong(thang, "PHL", "VNM", 100, 0.0),
            dong_rong(thang, "PHL", "THA", 50, 0.0),
            dong_rong(thang, "PHL", "IND", 200, 0.0),
            dong_rong(thang, "IND", "THA", 1, 5.0),
            dong_rong(thang, "THA", "VNM", 1, float("nan")),
        ]
        if thang <= 5:
            dong.append(dong_rong(thang, "MYS", "VNM", 30, 0.0))
    return pd.DataFrame(dong)


def theo_nuoc_luoi(bang: pd.DataFrame, cot: str) -> dict:
    """Giá trị của một cột theo nước nhập (mỗi nước một giá trị)."""
    return bang.groupby("ma_iso3_nuoc_nhap")[cot].first().to_dict()


def test_lap_luoi_thang_them_dong_thang_khong_bao_cao_de_trong(bang_luoi):
    sau = tao_buoc_lap_luoi().ap_dung(bang_luoi)
    assert len(sau) == len(bang_luoi) + 1  # 4 nước x 6 tháng, chỉ MYS thiếu 06/2023
    trong = sau[~sau["thang_co_bao_cao"]]
    assert len(trong) == 1
    dong = trong.iloc[0]
    assert dong["ma_iso3_nuoc_nhap"] == "MYS" and dong["period"] == pd.Timestamp("2023-06-01")
    assert pd.isna(dong["primaryValue"]) and pd.isna(dong["ma_iso3_nuoc_ban"])  # không điền 0
    assert dong["nhom_thu_nhap"] == "UMC" and dong["giai_doan"] == "sau"


def test_lap_luoi_thang_ty_le_thang_khop_tinh_tay(bang_luoi):
    sau = tao_buoc_lap_luoi().ap_dung(bang_luoi)
    assert theo_nuoc_luoi(sau, "ty_le_thang_truoc")["MYS"] == 1.0
    assert theo_nuoc_luoi(sau, "ty_le_thang_sau")["MYS"] == pytest.approx(2 / 3)
    assert theo_nuoc_luoi(sau, "ty_le_thang_sau")["PHL"] == 1.0


def test_lap_luoi_thang_chon_mau_va_trang_thai(bang_luoi):
    buoc = tao_buoc_lap_luoi()
    sau = buoc.ap_dung(bang_luoi)
    assert theo_nuoc_luoi(sau, "trang_thai_bao_cao") == {
        "IND": "xuat_khau_chinh",
        "MYS": "thieu_thang",
        "PHL": "vao_mau",
        "THA": "xuat_khau_chinh",
    }
    assert theo_nuoc_luoi(sau, "nuoc_trong_mau") == {
        "IND": False, "MYS": False, "PHL": True, "THA": False
    }
    assert buoc.ds_nuoc_xuat_khau_chinh == ["IND", "THA"]


def test_lap_luoi_thang_thieu_mot_thang_van_vao_mau_khi_tren_nguong(bang_luoi):
    # MYS có 2/3 tháng ở giai đoạn sau: ngưỡng 0.6 thì vẫn vào mẫu, như Philippines thiếu 10/2025
    sau = tao_buoc_lap_luoi(ty_le_thang=0.6).ap_dung(bang_luoi)
    assert theo_nuoc_luoi(sau, "trang_thai_bao_cao")["MYS"] == "vao_mau"


def test_lap_luoi_thang_thi_phan_ban_khop_tinh_tay(bang_luoi):
    sau = tao_buoc_lap_luoi().ap_dung(bang_luoi)
    thi_phan = theo_nuoc_luoi(sau, "thi_phan_ban")
    assert thi_phan["IND"] == pytest.approx(1200 / 2262)
    assert thi_phan["THA"] == pytest.approx(306 / 2262)
    assert thi_phan["PHL"] == 0.0


def test_lap_luoi_thang_xuat_khau_chinh_dung_so_guong_khi_khong_tu_khai(bang_luoi):
    # THA không tự khai xuất khẩu: các nước khác khai nhập từ THA 306, THA nhập 6 → 51 lần
    sau = tao_buoc_lap_luoi().ap_dung(bang_luoi)
    assert theo_nuoc_luoi(sau, "ban_chia_nhap")["THA"] == pytest.approx(51.0)
    assert theo_nuoc_luoi(sau, "la_nuoc_xuat_khau_chinh")["THA"]


def test_lap_luoi_thang_so_tu_khai_uu_tien_hon_so_guong(bang_luoi):
    bang = bang_luoi.copy()
    bang.loc[bang["ma_iso3_nuoc_nhap"] == "THA", "xuat_chia_nhap"] = 0.5
    sau = tao_buoc_lap_luoi().ap_dung(bang)
    assert not theo_nuoc_luoi(sau, "la_nuoc_xuat_khau_chinh")["THA"]


def test_lap_luoi_thang_dem_gia_tri_thieu_qua_bo_lam_sach(bang_luoi):
    sau = BoLamSach([tao_buoc_lap_luoi()]).ap_dung(bang_luoi)
    assert thong_ke_lam_sach(bang_luoi, sau) == {
        "gia_tri_thieu": 1,
        "ban_ghi_trung": 0,
        "kieu_sai": 0,
        "danh_muc_chuan_hoa": 0,
    }


def test_lap_luoi_thang_khong_sua_dau_vao(bang_luoi):
    truoc = bang_luoi.copy()
    buoc = tao_buoc_lap_luoi()
    sau = buoc.ap_dung(bang_luoi)
    pd.testing.assert_frame_equal(bang_luoi, truoc)
    assert not bang_luoi.attrs
    pd.testing.assert_frame_equal(buoc.ap_dung(bang_luoi), sau)


def test_lap_luoi_thang_ky_so_nguyen_giu_kieu(bang_luoi):
    bang = bang_luoi.assign(period=bang_luoi["period"].dt.strftime("%Y%m").astype(int))
    sau = tao_buoc_lap_luoi().ap_dung(bang)
    assert sau.loc[~sau["thang_co_bao_cao"], "period"].tolist() == [202306]


def test_lap_luoi_thang_bang_rong_bao_loi(bang_luoi):
    with pytest.raises(BangRongError):
        tao_buoc_lap_luoi().ap_dung(bang_luoi.head(0))


def test_lap_luoi_thang_thieu_cot_bao_loi(bang_luoi):
    with pytest.raises(ThieuCotError, match="ma_iso3_nuoc_ban"):
        tao_buoc_lap_luoi().ap_dung(bang_luoi.drop(columns="ma_iso3_nuoc_ban"))


def test_lap_luoi_thang_cot_nuoc_nhap_toan_thieu_bao_loi(bang_luoi):
    with pytest.raises(CotToanThieuError, match="ma_iso3_nuoc_nhap"):
        tao_buoc_lap_luoi().ap_dung(bang_luoi.assign(ma_iso3_nuoc_nhap=None))


def test_lap_luoi_thang_ky_khong_doc_duoc_bao_loi(bang_luoi):
    bang = bang_luoi.assign(period="thang_sai")
    with pytest.raises(DuLieuKhongHopLeError, match="không đọc được"):
        tao_buoc_lap_luoi().ap_dung(bang)


def test_lap_luoi_thang_giai_doan_xet_khong_co_bao_loi():
    with pytest.raises(CauHinhError, match="giua"):
        BuocLapLuoiThang("2023-01", "2023-06", GIAI_DOAN_LUOI, ["giua"], 0.8, 0.03, 1.0)


def test_lap_luoi_thang_tu_cau_hinh_doc_dung_khoa():
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    buoc = BuocLapLuoiThang.tu_cau_hinh(cau_hinh)
    comtrade = cau_hinh["nguon"]["un_comtrade"]
    so_nam = comtrade["den_nam"] - comtrade["tu_nam"] + 1
    assert len(buoc.cac_thang) == 12 * so_nam
    assert list(buoc.giai_doan) == cau_hinh["luoi_thang"]["giai_doan_xet"]
    assert buoc.ty_le_thang_toi_thieu == cau_hinh["nguong"]["ty_le_thang_toi_thieu"]
    assert buoc.thi_phan_ban_toi_thieu == cau_hinh["nguong"]["thi_phan_ban_toi_thieu"]
    assert cau_hinh["nguong"]["ty_le_thang_toi_thieu"] in cau_hinh["do_nhay"]["ty_le_thang"]


def test_lap_luoi_thang_tu_cau_hinh_thieu_khoa_bao_loi():
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP)
    del cau_hinh["luoi_thang"]["giai_doan_xet"]
    with pytest.raises(CauHinhError, match="giai_doan_xet"):
        BuocLapLuoiThang.tu_cau_hinh(cau_hinh)


# ---------------- BuocChuanHoaDanhMuc, BuocGhepNguonPhu, BuocHieuChinhKhoiLuong
# Dữ liệu dựng ngay trong tệp (vài dòng, đáp số tính tay), không cần thư mục data/.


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


def test_tu_cau_hinh_thieu_khoa_bao_cau_hinh_error():
    for lop in (BuocChuanHoaDanhMuc, BuocGhepNguonPhu, BuocHieuChinhKhoiLuong):
        with pytest.raises(CauHinhError):
            lop.tu_cau_hinh({})
