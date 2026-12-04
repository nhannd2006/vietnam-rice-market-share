"""Kiểm thử cho src/thi_phan_gao/nap.py: các nguồn, bộ nguồn, ghép nguồn, tải, lịch chính sách.

Dữ liệu mẫu nằm trong tests/du_lieu_mau/ (V05). Phần tải dùng một nguồn giả kế thừa NguonApi:
tai_tep trả kết quả soạn sẵn nên không gọi mạng. Riêng tai_tep được kiểm bằng cách thay
urllib.request.urlopen bằng hàm giả, để xem yêu cầu gửi đi có đúng tiêu đề HTTP không.
"""

import hashlib
import http.client
import json
import logging
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

from thi_phan_gao import nap_du_lieu
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lop_co_so import (
    BoKhoaApi,
    CauHinhError,
    NguonApi,
    NguonDuLieu,
    NguonDuLieuError,
    TaiDuLieuError,
    ThieuKhoaApiError,
)
from thi_phan_gao.nap import (
    BoHopNhat,
    BoNguonDuLieu,
    LichChinhSach,
    NguonBangMaComtrade,
    NguonComtrade,
    NguonCsv,
    NguonDanSo,
    NguonQuocGia,
    NguonWorldBank,
    tai_toan_bo,
)

GOC_KHO = Path(__file__).resolve().parents[1]
MAU = Path(__file__).resolve().parent / "du_lieu_mau"
CAU_HINH_TEP = GOC_KHO / "cau_hinh.yaml"


def tao_cau_hinh(goc: Path) -> CauHinh:
    """Đọc cau_hinh.yaml của kho, đường dẫn dữ liệu tính từ goc, chỉ lấy năm 2021 cho gọn."""
    cau_hinh = CauHinh.tu_tep(CAU_HINH_TEP, goc=goc)
    cau_hinh["nguon"]["un_comtrade"].update(tu_nam=2021, den_nam=2021)
    return cau_hinh


def bam_thu_muc(thu_muc: Path) -> dict[str, str]:
    """Mã SHA-256 của mọi tệp trong thư mục, để so trước và sau."""
    return {
        str(tep.relative_to(thu_muc)): hashlib.sha256(tep.read_bytes()).hexdigest()
        for tep in sorted(thu_muc.rglob("*"))
        if tep.is_file()
    }


def dien_du_tep(cau_hinh: CauHinh, bo_qua_comtrade: bool = False) -> None:
    """Ghi các tệp tối thiểu hợp lệ cho mọi nguồn, như thể đã tải xong (không gọi mạng)."""
    bo = BoNguonDuLieu.tu_cau_hinh(cau_hinh, BoKhoaApi([]))
    for nguon in bo.cac_nguon.values():
        if bo_qua_comtrade and isinstance(nguon, NguonComtrade):
            continue
        for tep in nguon.danh_sach_tep():
            if isinstance(nguon, NguonComtrade):
                noi_dung = {"data": [], "error": ""}
            elif isinstance(nguon, NguonWorldBank):
                noi_dung = [{"pages": 1}, []]
            else:
                noi_dung = {"results": []}
            tep.parent.mkdir(parents=True, exist_ok=True)
            tep.write_text(json.dumps(noi_dung), encoding="utf-8")


def ban_sao_mau(tmp_path: Path) -> Path:
    """Chép dữ liệu mẫu vào thư mục tạm để kiểm thử được phép sửa."""
    goc = tmp_path / "mau"
    shutil.copytree(MAU, goc)
    return goc


# ---------------------------------------------------------------- nap_du_lieu và BoHopNhat


@pytest.fixture(scope="module")
def bang_tho():
    return nap_du_lieu(MAU)


def test_nap_du_lieu_doc_du_cac_nguon(bang_tho):
    assert set(bang_tho["flowCode"]) == {"M", "X"}
    assert set(bang_tho["thu_muc_nguon"]) == {"1006_nhap_day_du", "100630_nhap", "1006_xuat"}


def test_nap_du_lieu_khong_doi_so_dong_khi_ghep(bang_tho):
    # số dòng sau ghép bằng tổng số dòng trong các tệp JSON gốc
    tong = sum(
        len(json.loads(tep.read_text(encoding="utf-8"))["data"])
        for tep in (MAU / "data/raw/un_comtrade").glob("*/*.json")
    )
    assert len(bang_tho) == tong


def test_nap_du_lieu_nuoc_nhap_khau_theo_chieu(bang_tho):
    # dòng nhập khẩu: nước nhập là nước báo cáo; dòng xuất khẩu: nước nhập là đối tác
    nhap = bang_tho[bang_tho["flowCode"] == "M"]
    xuat = bang_tho[bang_tho["flowCode"] == "X"]
    assert (nhap["ma_iso3_nuoc_nhap"] == nhap["ma_iso3_bao_cao"]).all()
    assert (xuat["ma_iso3_nuoc_nhap"] == xuat["ma_iso3_doi_tac"]).all()
    assert (xuat["ma_iso3_nuoc_ban"] == xuat["ma_iso3_bao_cao"]).all()


def test_nap_du_lieu_nhom_thu_nhap_lay_cua_nuoc_nhap_khau(bang_tho):
    # Australia báo cáo xuất sang Indonesia: dòng mang nhóm thu nhập của Indonesia
    xuat_idn = bang_tho[(bang_tho["flowCode"] == "X") & (bang_tho["ma_iso3_nuoc_nhap"] == "IDN")]
    assert len(xuat_idn) > 0 and set(xuat_idn["nhom_thu_nhap"]) == {"Upper middle income"}
    nhap_aus = bang_tho[(bang_tho["flowCode"] == "M") & (bang_tho["ma_iso3_nuoc_nhap"] == "AUS")]
    assert len(nhap_aus) > 0 and set(nhap_aus["nhom_thu_nhap"]) == {"High income"}


def test_nap_du_lieu_dan_so_co_o_moi_dong_cua_nuoc_co_trong_world_bank(bang_tho):
    co_nuoc = bang_tho["nhom_thu_nhap"].notna()  # nước nhập khẩu có trong danh mục World Bank
    assert co_nuoc.any() and bang_tho.loc[co_nuoc, "dan_so"].notna().all()


def test_nap_du_lieu_khong_ghi_tep():
    truoc = bam_thu_muc(MAU)
    nap_du_lieu(MAU)
    assert bam_thu_muc(MAU) == truoc


def test_nap_du_lieu_thu_muc_khong_ton_tai(tmp_path):
    with pytest.raises(NguonDuLieuError, match="khong_co_thu_muc"):
        nap_du_lieu(tmp_path / "khong_co_thu_muc")


def test_nap_du_lieu_thieu_bang_ma_bao_loi_neu_ten_tep(tmp_path):
    goc = ban_sao_mau(tmp_path)
    (goc / "data/external/Reporters.json").unlink()
    with pytest.raises(NguonDuLieuError, match="Reporters.json"):
        nap_du_lieu(goc)


def test_nap_du_lieu_thieu_cot_bat_buoc_bao_loi_neu_ten_tep_va_cot(tmp_path):
    goc = ban_sao_mau(tmp_path)
    tep = goc / "data/raw/un_comtrade/1006_nhap_day_du/202306.json"
    noi_dung = json.loads(tep.read_text(encoding="utf-8"))
    for dong in noi_dung["data"]:
        del dong["netWgt"]
    tep.write_text(json.dumps(noi_dung), encoding="utf-8")
    with pytest.raises(NguonDuLieuError, match="202306.json.*netWgt"):
        nap_du_lieu(goc)


def test_nap_du_lieu_tep_json_hong_bao_loi_neu_ten_tep(tmp_path):
    goc = ban_sao_mau(tmp_path)
    (goc / "data/raw/world_bank/quoc_gia_trang_001.json").write_text("{hong", encoding="utf-8")
    with pytest.raises(NguonDuLieuError, match="quoc_gia_trang_001.json"):
        nap_du_lieu(goc)


def test_bo_hop_nhat_ghi_nhat_ky_so_dong_khong_khop(caplog):
    caplog.set_level(logging.INFO, logger="thi_phan_gao.nap")
    nap_du_lieu(MAU)
    # dòng có đối tác ngoài bảng mã mẫu thì không khớp ở bước ghép đối tác
    ma_doi_tac = {
        dong["PartnerCode"]
        for dong in json.loads((MAU / "data/external/partnerAreas.json").read_bytes())["results"]
    }
    khong_khop = sum(
        dong["partnerCode"] not in ma_doi_tac
        for tep in (MAU / "data/raw/un_comtrade").glob("*/*.json")
        for dong in json.loads(tep.read_bytes())["data"]
    )
    assert any("Ghép đối tác" in m and f"không khớp {khong_khop}" in m for m in caplog.messages)


def test_bo_hop_nhat_ghep_bang_tra_cuu_trung_khoa_bao_loi():
    trai = pd.DataFrame({"khoa": [1, 2]})
    phai = pd.DataFrame({"khoa": [1, 1], "gia_tri": ["a", "b"]})
    with pytest.raises(NguonDuLieuError, match="bị trùng"):
        BoHopNhat.ghep(trai, phai, ["khoa"], "thử")


def test_bo_hop_nhat_ghep_giu_so_dong_va_dien_nan_cho_khoa_khong_khop():
    trai = pd.DataFrame({"khoa": [1, 2, 2]})
    phai = pd.DataFrame({"khoa": [1], "gia_tri": ["a"]})
    ket_qua = BoHopNhat.ghep(trai, phai, ["khoa"], "thử")
    assert len(ket_qua) == 3 and ket_qua["gia_tri"].isna().sum() == 2
    assert "_merge" not in ket_qua.columns


# ---------------------------------------------------------------- lớp trừu tượng và đa hình


def test_lop_truu_tuong_khong_tao_duoc_doi_tuong():
    for lop in (NguonDuLieu, NguonApi, NguonWorldBank):
        with pytest.raises(TypeError):
            lop()


def test_lop_truu_tuong_danh_sach_phuong_thuc_phai_cai():
    assert sorted(NguonApi.__abstractmethods__) == ["danh_sach_tep", "nap"]
    assert sorted(NguonWorldBank.__abstractmethods__) == ["lam_phang"]
    for lop in (NguonComtrade, NguonQuocGia, NguonDanSo, NguonBangMaComtrade):
        assert lop.__abstractmethods__ == frozenset()


def test_bo_nguon_du_lieu_moi_nguon_nap_duoc_qua_cung_giao_dien():
    bo = BoNguonDuLieu.tu_cau_hinh(CauHinh.tu_tep(CAU_HINH_TEP, goc=MAU), BoKhoaApi([]))
    assert sorted(bo.cac_nguon) == [
        "comtrade_nhap",
        "comtrade_xuat",
        "dan_so",
        "doi_tac",
        "nuoc_bao_cao",
        "quoc_gia",
    ]
    for nguon in bo.cac_nguon.values():
        assert isinstance(nguon, NguonDuLieu)
        assert isinstance(nguon.nap(), pd.DataFrame)


def test_bo_nguon_du_lieu_lay_nguon_sai_ten_bao_loi(tmp_path):
    bo = BoNguonDuLieu.tu_cau_hinh(tao_cau_hinh(tmp_path), BoKhoaApi([]))
    assert isinstance(bo["dan_so"], NguonDanSo)
    with pytest.raises(NguonDuLieuError, match="khong_co"):
        bo["khong_co"]


def test_bo_nguon_du_lieu_thieu_muc_nguon_bao_cau_hinh_error(tmp_path):
    cau_hinh = CauHinh({"duong_dan": {}, "seed": 1}, tmp_path, Path("cau_hinh.yaml"))
    with pytest.raises(CauHinhError, match="nguon"):
        BoNguonDuLieu.tu_cau_hinh(cau_hinh, BoKhoaApi([]))


def test_nguon_comtrade_repr_phan_biet_chieu_nhap_xuat(tmp_path):
    bo = BoNguonDuLieu.tu_cau_hinh(tao_cau_hinh(tmp_path), BoKhoaApi([]))
    assert repr(bo["comtrade_nhap"]) == "NguonComtrade(M, 24 tệp)"
    assert repr(bo["comtrade_xuat"]) == "NguonComtrade(X, 12 tệp)"


# ---------------------------------------------------------------- các nguồn đọc


def test_nguon_bang_ma_nap_doi_ten_cot_ve_dang_chung():
    nguon = NguonBangMaComtrade(
        MAU / "data/external/Reporters.json",
        "",
        "reporterCode",
        "reporterCodeIsoAlpha3",
        "reporterDesc",
    )
    bang = nguon.nap()
    assert list(bang.columns) == ["ma", "ma_iso3", "ten", "la_nhom"]
    assert set(bang["ma_iso3"]) == {"AUS", "CHL", "IDN", "PHL"}


def test_nguon_quoc_gia_nap_bo_nhom_tong_hop(tmp_path):
    ban_ghi = [
        {"id": "VNM", "region": {"value": "East Asia & Pacific"}, "incomeLevel": {"value": "LMC"}},
        {"id": "WLD", "region": {"value": "Aggregates"}, "incomeLevel": {"value": "NA"}},
    ]
    (tmp_path / "quoc_gia_trang_001.json").write_text(json.dumps([{}, ban_ghi]), encoding="utf-8")
    nguon = NguonQuocGia(tmp_path, tao_cau_hinh(tmp_path)["nguon"]["world_bank"])
    assert list(nguon.nap()["ma_iso3"]) == ["VNM"]


def test_nguon_quoc_gia_ban_ghi_thieu_truong_bao_loi(tmp_path):
    (tmp_path / "quoc_gia_trang_001.json").write_text(
        json.dumps([{}, [{"id": "VNM"}]]), encoding="utf-8"
    )
    nguon = NguonQuocGia(tmp_path, tao_cau_hinh(tmp_path)["nguon"]["world_bank"])
    with pytest.raises(NguonDuLieuError, match="region"):
        nguon.nap()


def test_nguon_dan_so_nap_bo_dong_khong_co_ma_iso3(tmp_path):
    ban_ghi = [
        {"countryiso3code": "VNM", "date": "2024", "value": 100},
        {"countryiso3code": "", "date": "2024", "value": 999},
    ]
    (tmp_path / "SP.POP.TOTL_trang_001.json").write_text(
        json.dumps([{}, ban_ghi]), encoding="utf-8"
    )
    bang = NguonDanSo(tmp_path, tao_cau_hinh(tmp_path)["nguon"]["world_bank"]).nap()
    assert list(bang["ma_iso3"]) == ["VNM"] and list(bang["nam"]) == [2024]


def test_nguon_dan_so_them_trang_sau_khi_co_trang_dau(tmp_path):
    nguon = NguonDanSo(tmp_path, tao_cau_hinh(tmp_path)["nguon"]["world_bank"])
    assert len(nguon.danh_sach_tep()) == 1  # chưa biết số trang: chỉ trang đầu
    (tmp_path / "SP.POP.TOTL_trang_001.json").write_text(
        json.dumps([{"pages": 3}, []]), encoding="utf-8"
    )
    ds = nguon.danh_sach_tep()
    assert sorted(tep.name for tep in ds) == [
        "SP.POP.TOTL_trang_001.json",
        "SP.POP.TOTL_trang_002.json",
        "SP.POP.TOTL_trang_003.json",
    ]
    assert all("indicator/SP.POP.TOTL" in url and "&date=" in url for url in ds.values())


# ---------------------------------------------------------------- bộ khóa và danh sách tệp


def test_bo_khoa_api_tu_bien_moi_truong_tach_theo_dau_phay(monkeypatch):
    monkeypatch.setenv("KHOA_THU", " a1 , b2,, c3 ")
    bo = BoKhoaApi.tu_bien_moi_truong("KHOA_THU")
    assert len(bo) == 3 and bo.khoa_hien_tai == "a1"


def test_bo_khoa_api_bo_khoa_bi_tu_choi_roi_het_khoa_nhac_ten_bien(monkeypatch):
    monkeypatch.setenv("KHOA_THU", "a1,b2")
    bo = BoKhoaApi.tu_bien_moi_truong("KHOA_THU")
    bo.bo_khoa_hien_tai()
    assert bo.khoa_hien_tai == "b2"
    bo.bo_khoa_hien_tai()
    with pytest.raises(ThieuKhoaApiError, match="KHOA_THU"):
        _ = bo.khoa_hien_tai


def test_bo_khoa_api_repr_khong_lo_gia_tri_khoa():
    assert repr(BoKhoaApi(["bi_mat"])) == "BoKhoaApi(1 khóa)"


def test_nguon_comtrade_danh_sach_tep_dung_url_va_loc_dong_gop(tmp_path):
    cau_hinh = tao_cau_hinh(tmp_path)
    loc = NguonComtrade.tao_loc_dong_gop(cau_hinh["du_lieu"])
    nguon = NguonComtrade(tmp_path, cau_hinh["nguon"]["un_comtrade"], "M", loc)
    ds = nguon.danh_sach_tep()
    assert len(ds) == 24  # hai mục nhập khẩu x 12 tháng của 2021
    url_day_du = ds[tmp_path / "1006_nhap_day_du" / "202101.json"]
    url_gop = ds[tmp_path / "100630_nhap" / "202102.json"]
    assert "flowCode=M" in url_day_du and "customsCode" not in url_day_du
    assert "cmdCode=100630" in url_gop and url_gop.endswith(loc)


def test_nguon_comtrade_tep_con_thieu_coi_tep_loi_la_chua_co(tmp_path):
    cau_hinh = tao_cau_hinh(tmp_path)
    nguon = NguonComtrade(tmp_path, cau_hinh["nguon"]["un_comtrade"], "X")
    thu_muc = tmp_path / "1006_xuat"
    thu_muc.mkdir()
    (thu_muc / "202101.json").write_text(json.dumps({"data": []}), encoding="utf-8")
    (thu_muc / "202102.json").write_text(json.dumps({"error": "het han muc"}), encoding="utf-8")
    con_thieu = [tep.name for tep in nguon.tep_con_thieu]
    assert "202101.json" not in con_thieu and "202102.json" in con_thieu and len(con_thieu) == 11


def test_nguon_comtrade_dam_bao_du_lieu_thieu_tep_va_khong_khoa_bao_loi(tmp_path):
    cau_hinh = tao_cau_hinh(tmp_path)
    nguon = NguonComtrade(tmp_path, cau_hinh["nguon"]["un_comtrade"], "X")
    with pytest.raises(ThieuKhoaApiError):
        nguon.dam_bao_du_lieu()


# ---------------------------------------------------------------- tai_tep (urlopen giả)


class PhanHoiGia:
    """Phản hồi giả của urlopen: chỉ cần phương thức read()."""

    def __init__(self, noi_dung):
        self.noi_dung = noi_dung

    def read(self):
        return self.noi_dung


def gia_urlopen(monkeypatch, cac_ket_qua):
    """Thay urllib.request.urlopen bằng hàm giả, trả lần lượt từng phần tử của cac_ket_qua.

    Phần tử là bytes thì coi như máy chủ trả nội dung đó; là ngoại lệ thì phát ra ngoại lệ đó.
    Trả về danh sách các yêu cầu (urllib.request.Request) đã gửi, để kiểm tiêu đề HTTP.
    """
    cac_ket_qua = list(cac_ket_qua)
    da_gui = []

    def urlopen(yeu_cau, timeout):
        da_gui.append(yeu_cau)
        ket_qua = cac_ket_qua.pop(0)
        if isinstance(ket_qua, Exception):
            raise ket_qua
        return PhanHoiGia(ket_qua)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return da_gui


def loi_http(ma):
    """Lỗi HTTP giả với mã ma, giống lỗi urlopen phát ra khi máy chủ trả mã lỗi."""
    return urllib.error.HTTPError("http://gia/a", ma, "loi", {}, None)


# Lớp Request đổi tên tiêu đề về dạng str.capitalize() (chỉ chữ đầu viết hoa), nên khi tra phải
# viết "User-agent", "Ocp-apim-subscription-key". Máy chủ không phân biệt hoa thường ở tên tiêu
# đề nên gửi đi như vậy vẫn đúng.
TIEU_DE_TEN_CHUONG_TRINH = "User-agent"
TIEU_DE_KHOA = "Ocp-apim-subscription-key"


def test_nguon_api_tai_tep_thanh_cong_tra_ve_noi_dung(monkeypatch):
    gia_urlopen(monkeypatch, [b'{"data": []}'])
    assert NguonApi.tai_tep("http://gia/a") == ("thanh_cong", b'{"data": []}')


def test_nguon_api_tai_tep_luon_gui_user_agent(monkeypatch):
    da_gui = gia_urlopen(monkeypatch, [b"x"])
    NguonApi.tai_tep("http://gia/a")
    assert da_gui[0].get_header(TIEU_DE_TEN_CHUONG_TRINH) == "vietnam-rice-market-share"


def test_nguon_api_tai_tep_khoa_rong_thi_khong_gui_tieu_de_khoa(monkeypatch):
    # nguồn World Bank và bảng mã không cần khóa
    da_gui = gia_urlopen(monkeypatch, [b"x"])
    NguonApi.tai_tep("http://gia/a", "")
    assert not da_gui[0].has_header(TIEU_DE_KHOA)


def test_nguon_api_tai_tep_gui_khoa_o_tieu_de_khong_o_dia_chi(monkeypatch):
    da_gui = gia_urlopen(monkeypatch, [b"x"])
    NguonApi.tai_tep("http://gia/a?cmdCode=1006", "khoa_bi_mat")
    assert da_gui[0].get_header(TIEU_DE_KHOA) == "khoa_bi_mat"
    assert "khoa_bi_mat" not in da_gui[0].full_url  # địa chỉ giữ nguyên, không chứa khóa
    assert da_gui[0].full_url == "http://gia/a?cmdCode=1006"


def test_nguon_api_tai_tep_ma_401_403_la_khoa_bi_tu_choi(monkeypatch):
    for ma in (401, 403):
        gia_urlopen(monkeypatch, [loi_http(ma)])
        assert NguonApi.tai_tep("http://gia/a", "k1") == ("khoa_bi_tu_choi", b"")


def test_nguon_api_tai_tep_ma_loi_khac_la_loi_mang(monkeypatch):
    # 404, 429 (gọi quá nhanh), 500, 503 không phải lỗi khóa nên để thử lại
    for ma in (404, 429, 500, 503):
        gia_urlopen(monkeypatch, [loi_http(ma)])
        assert NguonApi.tai_tep("http://gia/a", "k1") == ("loi_mang", b"")


def test_nguon_api_tai_tep_qua_thoi_gian_cho_la_loi_mang(monkeypatch):
    gia_urlopen(monkeypatch, [TimeoutError("het thoi gian")])  # TimeoutError là con của OSError
    assert NguonApi.tai_tep("http://gia/a") == ("loi_mang", b"")


def test_nguon_api_tai_tep_may_chu_ngat_giua_chung_la_loi_mang(monkeypatch):
    gia_urlopen(monkeypatch, [http.client.IncompleteRead(b"mot nua")])
    assert NguonApi.tai_tep("http://gia/a") == ("loi_mang", b"")


def test_nguon_api_tai_tep_mat_ket_noi_la_loi_mang(monkeypatch):
    # không gọi mạng thật (mục 5.5): giả lỗi máy chủ từ chối kết nối, cũng là con của OSError
    gia_urlopen(monkeypatch, [ConnectionRefusedError("tu choi ket noi")])
    assert NguonApi.tai_tep("http://gia/a") == ("loi_mang", b"")


def test_nguon_api_tai_tep_nhat_ky_co_ma_loi_nhung_khong_co_khoa(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="thi_phan_gao.lop_co_so")
    gia_urlopen(monkeypatch, [loi_http(401)])
    NguonApi.tai_tep("http://gia/a", "khoa_bi_mat")
    assert "401" in caplog.text and "khoa_bi_mat" not in caplog.text


# ---------------------------------------------------------------- tải một tệp (nguồn giả)


class NguonMotTep(NguonApi):
    """Nguồn chỉ có một tệp a.json, nội dung đúng là b"hop_le"; tai_tep là bản thật."""

    can_khoa = True
    GIAY_CHO = 0  # không chờ giữa các lần thử

    def __init__(self, thu_muc, bo_khoa=None):
        super().__init__(bo_khoa)
        self.thu_muc = thu_muc

    def danh_sach_tep(self):
        return {self.thu_muc / "a.json": "http://gia/a"}

    def noi_dung_hop_le(self, noi_dung):
        return noi_dung == b"hop_le"

    def nap(self):
        return pd.DataFrame()


class NguonGia(NguonMotTep):
    """Nguồn giả: tai_tep trả lần lượt các kết quả soạn sẵn, không gọi mạng."""

    def __init__(self, thu_muc, tra_loi, bo_khoa=None):
        super().__init__(thu_muc, bo_khoa)
        self.tra_loi = list(tra_loi)
        self.khoa_da_dung = []

    def tai_tep(self, url, khoa_api=""):
        self.khoa_da_dung.append(khoa_api)
        return self.tra_loi.pop(0)


def test_tai_mot_tep_ghi_tep_khi_noi_dung_hop_le(tmp_path):
    nguon = NguonGia(tmp_path, [("thanh_cong", b"hop_le")], BoKhoaApi(["k1"]))
    assert nguon.dam_bao_du_lieu() == []
    assert (tmp_path / "a.json").read_bytes() == b"hop_le"


def test_tai_mot_tep_doi_khoa_khi_khoa_bi_tu_choi(tmp_path):
    bo = BoKhoaApi(["sai", "dung"])
    nguon = NguonGia(tmp_path, [("khoa_bi_tu_choi", b""), ("thanh_cong", b"hop_le")], bo)
    assert nguon.dam_bao_du_lieu() == []
    assert nguon.khoa_da_dung == ["sai", "dung"] and len(bo) == 1


def test_tai_mot_tep_thu_lai_khi_loi_mang(tmp_path):
    tra_loi = [("loi_mang", b""), ("loi_mang", b""), ("thanh_cong", b"hop_le")]
    nguon = NguonGia(tmp_path, tra_loi, BoKhoaApi(["k1"]))
    assert nguon.dam_bao_du_lieu() == []
    assert len(nguon.khoa_da_dung) == 3


def test_tai_mot_tep_noi_dung_sai_khong_duoc_ghi_thanh_tep(tmp_path):
    tra_loi = [("thanh_cong", b"thong bao loi")] * NguonApi.SO_LAN_THU
    nguon = NguonGia(tmp_path, tra_loi, BoKhoaApi(["k1"]))
    assert nguon.dam_bao_du_lieu() == [tmp_path / "a.json"]  # bỏ cuộc, báo còn thiếu
    assert not (tmp_path / "a.json").exists()


def test_tai_mot_tep_tep_co_san_hong_khong_bi_ghi_de(tmp_path):
    (tmp_path / "a.json").write_bytes(b"hong")
    nguon = NguonGia(tmp_path, [], BoKhoaApi(["k1"]))  # gọi tai_tep sẽ lỗi vì hết kết quả soạn sẵn
    assert nguon.dam_bao_du_lieu() == [tmp_path / "a.json"]
    assert (tmp_path / "a.json").read_bytes() == b"hong"
    assert nguon.khoa_da_dung == []  # không gọi mạng


def test_tai_mot_tep_tep_co_san_hop_le_khong_tai_lai(tmp_path):
    (tmp_path / "a.json").write_bytes(b"hop_le")
    nguon = NguonGia(tmp_path, [], BoKhoaApi([]))
    assert nguon.dam_bao_du_lieu() == [] and nguon.khoa_da_dung == []


def test_tai_mot_tep_het_khoa_bao_thieu_khoa_nhac_ten_bien(tmp_path):
    nguon = NguonGia(tmp_path, [("khoa_bi_tu_choi", b"")], BoKhoaApi(["sai"], "COMTRADE_KEY"))
    with pytest.raises(ThieuKhoaApiError, match="COMTRADE_KEY"):
        nguon.dam_bao_du_lieu()


def test_tai_mot_tep_loi_mang_het_so_lan_thu_thi_bo_cuoc(tmp_path):
    tra_loi = [("loi_mang", b"")] * NguonApi.SO_LAN_THU
    nguon = NguonGia(tmp_path, tra_loi, BoKhoaApi(["k1"]))
    assert nguon.tai_mot_tep("http://gia/a", tmp_path / "a.json") is False
    assert len(nguon.khoa_da_dung) == NguonApi.SO_LAN_THU and not (tmp_path / "a.json").exists()


def test_tai_mot_tep_cho_lau_dan_giua_cac_lan_thu(tmp_path, monkeypatch):
    da_ngu = []
    monkeypatch.setattr(time, "sleep", da_ngu.append)  # ghi lại số giây thay vì ngủ thật
    tra_loi = [("loi_mang", b""), ("loi_mang", b""), ("thanh_cong", b"hop_le")]
    nguon = NguonGia(tmp_path, tra_loi, BoKhoaApi(["k1"]))
    nguon.GIAY_CHO = 2
    assert nguon.tai_mot_tep("http://gia/a", tmp_path / "a.json") is True
    assert da_ngu == [2, 4]  # GIAY_CHO x lần thử thứ 1, rồi thứ 2


def test_tai_mot_tep_khoa_bi_tu_choi_thi_doi_khoa_ngay_khong_cho(tmp_path, monkeypatch):
    da_ngu = []
    monkeypatch.setattr(time, "sleep", da_ngu.append)
    tra_loi = [("khoa_bi_tu_choi", b""), ("thanh_cong", b"hop_le")]
    nguon = NguonGia(tmp_path, tra_loi, BoKhoaApi(["sai", "dung"]))
    nguon.GIAY_CHO = 2
    assert nguon.tai_mot_tep("http://gia/a", tmp_path / "a.json") is True
    assert da_ngu == []


def test_tai_mot_tep_nguon_khong_can_khoa_gui_khoa_rong(tmp_path):
    # bộ khóa rỗng mà không báo ThieuKhoaApiError vì nguồn không đọc khóa
    nguon = NguonGia(tmp_path, [("thanh_cong", b"hop_le")], BoKhoaApi([]))
    nguon.can_khoa = False
    assert nguon.tai_mot_tep("http://gia/a", tmp_path / "a.json") is True
    assert nguon.khoa_da_dung == [""]


def test_tai_mot_tep_tao_thu_muc_con_neu_chua_co(tmp_path):
    tep = tmp_path / "thu_muc_moi" / "a.json"
    nguon = NguonGia(tmp_path, [("thanh_cong", b"hop_le")], BoKhoaApi(["k1"]))
    assert nguon.tai_mot_tep("http://gia/a", tep) is True and tep.read_bytes() == b"hop_le"


def test_tai_mot_tep_khoa_moi_di_vao_tieu_de_sau_khi_doi(tmp_path, monkeypatch):
    # dùng tai_tep thật với urlopen giả: khóa trong bộ khóa phải đi đúng vào tiêu đề HTTP
    da_gui = gia_urlopen(monkeypatch, [loi_http(401), b"hop_le"])
    nguon = NguonMotTep(tmp_path, BoKhoaApi(["sai", "dung"]))
    assert nguon.dam_bao_du_lieu() == []
    assert [yeu_cau.get_header(TIEU_DE_KHOA) for yeu_cau in da_gui] == ["sai", "dung"]
    assert (tmp_path / "a.json").read_bytes() == b"hop_le"


# ---------------------------------------------------------------- tai_toan_bo khi đã đủ tệp


def test_tai_toan_bo_du_tep_thi_khong_can_khoa_va_ghi_cach_lay(tmp_path, monkeypatch):
    monkeypatch.delenv("COMTRADE_KEY", raising=False)
    cau_hinh = tao_cau_hinh(tmp_path)
    dien_du_tep(cau_hinh)
    tai_toan_bo(cau_hinh)
    van_ban = (tmp_path / "data/raw/CACH_LAY_DU_LIEU.md").read_text(encoding="utf-8")
    dong_tep = [dong for dong in van_ban.splitlines() if dong.startswith("| `")]
    assert len(dong_tep) == 36 + 2 + 2  # ba thư mục x 12 tháng, World Bank 2 bảng, 2 bảng mã
    assert all("https://" in dong for dong in dong_tep)  # mỗi tệp có địa chỉ tải riêng
    mau = tmp_path / "data/external/Reporters.json"
    ma_bam = hashlib.sha256(mau.read_bytes()).hexdigest()
    assert f"| {len(mau.read_bytes())} | `{ma_bam}` |" in van_ban
    assert "Ocp-Apim-Subscription-Key" in van_ban  # chỉ nhắc tên tiêu đề, không có giá trị khóa


def test_tai_toan_bo_chay_lai_khong_doi_byte_nao(tmp_path, monkeypatch):
    monkeypatch.delenv("COMTRADE_KEY", raising=False)
    cau_hinh = tao_cau_hinh(tmp_path)
    dien_du_tep(cau_hinh)
    tai_toan_bo(cau_hinh)
    truoc = bam_thu_muc(tmp_path / "data")
    tai_toan_bo(cau_hinh)
    assert bam_thu_muc(tmp_path / "data") == truoc


def test_tai_toan_bo_thieu_tep_comtrade_va_khong_co_khoa_bao_loi_nhac_ten_bien(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("COMTRADE_KEY", raising=False)
    cau_hinh = tao_cau_hinh(tmp_path)
    dien_du_tep(cau_hinh, bo_qua_comtrade=True)
    with pytest.raises(ThieuKhoaApiError, match="COMTRADE_KEY"):
        tai_toan_bo(cau_hinh)
    assert not (tmp_path / "data/raw/CACH_LAY_DU_LIEU.md").exists()  # chưa đủ thì chưa ghi


def test_tai_toan_bo_tep_comtrade_hong_bao_loi_neu_ten_tep_va_khong_ghi_de(tmp_path, monkeypatch):
    monkeypatch.setenv("COMTRADE_KEY", "khoa_bat_ky")
    cau_hinh = tao_cau_hinh(tmp_path)
    dien_du_tep(cau_hinh)
    hong = tmp_path / "data/raw/un_comtrade/1006_xuat/202103.json"
    hong.write_text("{khong phai json", encoding="utf-8")
    truoc = bam_thu_muc(tmp_path / "data")
    with pytest.raises(TaiDuLieuError, match="202103.json"):
        tai_toan_bo(cau_hinh)
    assert bam_thu_muc(tmp_path / "data") == truoc  # tệp hỏng còn nguyên, không đổi byte nào


def test_tai_toan_bo_thieu_khoa_nguon_trong_cau_hinh_bao_loi(tmp_path):
    cau_hinh = CauHinh({"duong_dan": {}, "seed": 1, "nguon": {}}, tmp_path, Path("cau_hinh.yaml"))
    with pytest.raises(CauHinhError, match="bien_moi_truong_khoa"):
        tai_toan_bo(cau_hinh)


def test_tai_du_lieu_error_la_con_cua_nguon_du_lieu_error():
    assert issubclass(TaiDuLieuError, NguonDuLieuError)


# ---------------------------------------------------------------- NguonCsv và LichChinhSach (V09)


COT_SU_KIEN = {
    "ma": "ma_su_kien",
    "bat_dau": "tu_ngay",
    "ket_thuc": "den_ngay",
    "nuoc": "quoc_gia_iso3",
    "ben": "ben",
}
GIAI_DOAN_MAU = {
    "truoc": ["2021-01", "2023-06"],
    "trong": ["2023-08", "2024-09"],
    "sau": ["2024-11", "2025-12"],
}
CSV_MAU = (
    "ma_su_kien,tu_ngay,den_ngay,quoc_gia_iso3,ben,loai\n"
    "E01,2023-07-20,2024-09-27,IND,xuat,XK_CAM\n"
    "E02,2024-07-06,,PHL,nhap,NK_THUE_GIAM\n"
    "E03,2025-09-01,2025-12-31,PHL,nhap,NK_NGUNG\n"
)


def tao_lich(tmp_path, noi_dung=CSV_MAU, giai_doan=None):
    """Ghi CSV mau vao thu muc tam roi dung lich nhu trong chuong trinh."""
    tep = tmp_path / "moc_su_kien.csv"
    tep.write_text(noi_dung, encoding="utf-8")
    bang = NguonCsv(tep, list(COT_SU_KIEN.values()), ["tu_ngay", "den_ngay"]).nap()
    return LichChinhSach.tu_bang(bang, giai_doan or GIAI_DOAN_MAU, COT_SU_KIEN)


def test_nguon_csv_doc_ngay(tmp_path):
    tep = tmp_path / "moc_su_kien.csv"
    tep.write_text(CSV_MAU, encoding="utf-8")
    bang = NguonCsv(tep, list(COT_SU_KIEN.values()), ["tu_ngay", "den_ngay"]).nap()
    assert len(bang) == 3
    assert bang.loc[0, "tu_ngay"] == pd.Timestamp("2023-07-20")
    assert pd.isna(bang.loc[1, "den_ngay"])


def test_nguon_csv_thieu_cot(tmp_path):
    tep = tmp_path / "moc_su_kien.csv"
    tep.write_text("ma_su_kien,tu_ngay\nE01,2023-07-20\n", encoding="utf-8")
    with pytest.raises(NguonDuLieuError, match="thiếu cột"):
        NguonCsv(tep, list(COT_SU_KIEN.values()), ["tu_ngay", "den_ngay"]).nap()


def test_nguon_csv_ngay_sai_dinh_dang(tmp_path):
    noi_dung = CSV_MAU.replace("2023-07-20", "20/07/2023")
    with pytest.raises(NguonDuLieuError, match="tu_ngay, dòng 2"):
        tao_lich(tmp_path, noi_dung)


def test_nguon_csv_khong_co_tep(tmp_path):
    with pytest.raises(NguonDuLieuError, match="Không tìm thấy"):
        NguonCsv(tmp_path / "khong_co.csv", ["ma_su_kien"], []).nap()


def test_lich_chinh_sach_giai_doan_theo_thang(tmp_path):
    lich = tao_lich(tmp_path)
    assert lich["2022-05"] == "truoc"
    assert lich[202403] == "trong"
    assert lich["202512"] == "sau"


def test_lich_chinh_sach_thang_chuyen_tiep(tmp_path):
    lich = tao_lich(tmp_path)
    assert lich["2023-07"] == "chuyen_tiep"
    assert lich["2024-10"] == "chuyen_tiep"
    assert "2023-07" not in lich
    assert "2023-08" in lich


def test_lich_chinh_sach_su_kien_tu_giua_thang(tmp_path):
    lich = tao_lich(tmp_path)
    assert lich.su_kien_hieu_luc("2023-07") == ["E01"]
    assert lich.su_kien_hieu_luc("2023-06") == []
    assert lich.su_kien_hieu_luc("2024-09") == ["E01"]


def test_lich_chinh_sach_su_kien_khong_ngay_ket_thuc(tmp_path):
    lich = tao_lich(tmp_path)
    assert lich.su_kien_hieu_luc("2025-12", "PHL") == ["E02", "E03"]


def test_lich_chinh_sach_su_kien_ben_nhap_chi_gan_nuoc_ban_hanh(tmp_path):
    lich = tao_lich(tmp_path)
    assert lich.su_kien_hieu_luc("2025-10", "IDN") == []
    assert lich.su_kien_hieu_luc("2025-10", "PHL") == ["E02", "E03"]


def test_lich_chinh_sach_giai_doan_chong_nhau(tmp_path):
    giai_doan = {"truoc": ["2021-01", "2023-08"], "trong": ["2023-08", "2024-09"]}
    with pytest.raises(CauHinhError, match="chồng nhau"):
        tao_lich(tmp_path, giai_doan=giai_doan)


def test_lich_chinh_sach_ket_thuc_truoc_bat_dau(tmp_path):
    noi_dung = CSV_MAU.replace("2023-07-20,2024-09-27", "2024-09-27,2023-07-20")
    with pytest.raises(NguonDuLieuError, match="trước ngày bắt đầu"):
        tao_lich(tmp_path, noi_dung)


def test_lich_chinh_sach_gan_vao_giu_so_dong(tmp_path):
    lich = tao_lich(tmp_path)
    bang = pd.DataFrame(
        {
            "period": [202306, 202307, 202403, 202510, 202510],
            "ma_iso3_nuoc_nhap": ["PHL", "PHL", "MYS", "PHL", None],
            "primaryValue": [1.0, 2.0, 3.0, 4.0, 5.0],
        }
    )
    ban_goc = bang.copy()
    ket_qua = lich.gan_vao(bang)
    assert len(ket_qua) == len(bang)
    pd.testing.assert_frame_equal(bang, ban_goc)
    assert ket_qua["giai_doan"].tolist() == ["truoc", "chuyen_tiep", "trong", "sau", "sau"]
    assert ket_qua["su_kien_hieu_luc"].tolist() == ["", "E01", "E01", "E02;E03", ""]


def test_lich_chinh_sach_gan_vao_bang_rong(tmp_path):
    lich = tao_lich(tmp_path)
    bang = pd.DataFrame({"period": pd.Series([], dtype=int), "ma_iso3_nuoc_nhap": []})
    ket_qua = lich.gan_vao(bang)
    assert ket_qua.empty
    assert {"giai_doan", "su_kien_hieu_luc"} <= set(ket_qua.columns)


def test_lich_chinh_sach_gan_vao_thieu_cot(tmp_path):
    lich = tao_lich(tmp_path)
    with pytest.raises(NguonDuLieuError, match="thiếu cột"):
        lich.gan_vao(pd.DataFrame({"period": [202301]}))
