"""Điểm vào duy nhất của chương trình.

Cách gọi:
    python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
    python chay.py --giai-doan nap
"""

from __future__ import annotations

import argparse
import json
import logging
import platform
import sys
import time
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

    from thi_phan_gao.cau_hinh import CauHinh
    from thi_phan_gao.phan_tich import CuongDoNhapKhau, PhanTichThiPhanGao

GIAI_DOAN = ("nap", "lam-sach", "phan-tich", "bieu-do")
KHOA_TOM_TAT = (
    "nhom",
    "thanh_vien",
    "cau_hoi",
    "nguon_du_lieu",
    "so_dong_tho",
    "so_dong_sach",
    "thong_ke_lam_sach",
    "ket_qua",
    "hinh",
    "bang",
    "seed",
    "phien_ban_python",
    "thoi_gian_chay_giay",
)


def tao_bo_doc_tham_so() -> argparse.ArgumentParser:
    """Tạo bộ đọc tham số dòng lệnh.
    Trả về:
        Đối tượng ArgumentParser với hai tham số --giai-doan và --cau-hinh.
    """
    bo_doc = argparse.ArgumentParser(description="Chạy đồ án thị phần gạo Việt Nam.")
    bo_doc.add_argument(
        "--giai-doan",
        choices=[*GIAI_DOAN, "tat-ca"],
        default="tat-ca",
        help="Giai đoạn cần chạy.",
    )
    bo_doc.add_argument(
        "--cau-hinh",
        default="cau_hinh.yaml",
        help="Đường dẫn tới tệp cấu hình, tính từ thư mục gốc kho.",
    )
    return bo_doc


def cai_dat_nhat_ky(tep_nhat_ky: Path) -> logging.Logger:
    """Ghi nhật ký vào tệp, mỗi lần chạy ghi đè lần trước.
    Tham số:
        tep_nhat_ky: đường dẫn tệp .log.
    Trả về:
        Logger dùng chung cho chương trình.
    """
    tep_nhat_ky.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=tep_nhat_ky,
        filemode="w",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )
    return logging.getLogger("chay")


def _cung_mot_tep(tep_a: Path, tep_b: Path) -> bool:
    """So sánh cả đường dẫn đã chuẩn hóa và danh tính tệp đã có."""
    return tep_a.resolve() == tep_b.resolve() or (
        tep_a.exists() and tep_b.exists() and tep_a.samefile(tep_b)
    )


def _kiem_duong_dan_lam_sach(cau_hinh: CauHinh, tep_cau_hinh: Path) -> Path:
    """Kiểm tra các đường dẫn làm sạch và trả về tệp nhật ký."""
    from thi_phan_gao.lop_co_so import CauHinhError

    duong_dan = cau_hinh["duong_dan"]
    cac_khoa = (
        "interim", "hinh", "bang", "hop_nhat", "processed", "nhat_ky", "thong_ke_lam_sach",
    )
    for khoa in cac_khoa:
        gia_tri = duong_dan.get(khoa)
        if not isinstance(gia_tri, str) or not gia_tri.strip():
            raise CauHinhError(f"{tep_cau_hinh}: duong_dan.{khoa} phải là chuỗi đường dẫn")
    tep_nhat_ky = cau_hinh.duong_dan("nhat_ky")
    tep_thong_ke = cau_hinh.duong_dan("thong_ke_lam_sach")
    if tep_thong_ke.is_dir():
        raise CauHinhError(f"Đường dẫn thong_ke_lam_sach {tep_thong_ke} phải là tệp")

    # Kiểm tra cả tệp tạm mà _ghi_json dùng trước khi thay tệp thống kê.
    tep_tam = tep_thong_ke.with_name(f".{tep_thong_ke.name}.tam")
    cac_tep = (
        ("cấu hình", tep_cau_hinh),
        ("nhật ký", tep_nhat_ky),
        ("CSV đầu vào", cau_hinh.duong_dan("hop_nhat")),
        ("CSV đầu ra", cau_hinh.duong_dan("processed") / "gao_sach.csv"),
        ("JSON thống kê (thong_ke_lam_sach)", tep_thong_ke),
        ("tệp tạm của thong_ke_lam_sach", tep_tam),
    )
    try:
        for (ten_a, tep_a), (ten_b, tep_b) in combinations(cac_tep, 2):
            if _cung_mot_tep(tep_a, tep_b):
                raise CauHinhError(
                    f"{ten_a} {tep_a} và {ten_b} {tep_b} trỏ tới cùng một tệp"
                )
    except RuntimeError as loi:
        raise CauHinhError(f"Không chuẩn hóa được đường dẫn làm sạch: {loi}") from loi
    if tep_nhat_ky.is_dir():
        raise CauHinhError(f"Đường dẫn nhật ký {tep_nhat_ky} phải là tệp")
    return tep_nhat_ky


class DieuPhoi:
    """Chạy từng giai đoạn, ghi tệp trung gian và tom_tat.json."""

    def __init__(self, cau_hinh: CauHinh, nhat_ky: logging.Logger, goc: Path | None = None) -> None:
        """Tạo bộ điều phối.
        Tham số:
            cau_hinh: cấu hình đã đọc và kiểm tra.
            nhat_ky: logger để ghi chi tiết từng giai đoạn.
            goc: thư mục gốc kho, dùng ghi đường dẫn tương đối trong tom_tat.json.
        """
        self._cau_hinh = cau_hinh
        self._nhat_ky = nhat_ky
        self._goc = goc if goc is not None else Path(__file__).resolve().parent
        self._bang_sach: pd.DataFrame | None = None
        self._tom_tat: dict[str, object] = {}

    def chay_giai_doan(self, ten: str) -> None:
        """Chạy một giai đoạn.
        Tham số:
            ten: một trong các giá trị của GIAI_DOAN.
        """
        self._nhat_ky.info("Bắt đầu giai đoạn %s", ten)
        if ten == "nap":
            from thi_phan_gao.nap import BoHopNhat, LichChinhSach, tai_toan_bo

            # Tải dữ liệu thô còn thiếu vào data/raw và data/external (đã có thì không tải lại)
            tai_toan_bo(self._cau_hinh)
            # Hợp nhất theo cấu hình của lần chạy (cùng cách làm với nap_du_lieu), để
            # --cau-hinh có tác dụng ở cả giai đoạn này; nap_du_lieu luôn đọc cau_hinh.yaml gốc.
            bang = LichChinhSach.tu_cau_hinh(self._cau_hinh).gan_vao(
                BoHopNhat.tu_cau_hinh(self._cau_hinh).hop_nhat()
            )
            tep_hop_nhat = self._cau_hinh.duong_dan("hop_nhat")
            bang.to_csv(tep_hop_nhat, index=False)
            self._nhat_ky.info(
                "Đã ghi bảng hợp nhất vào %s: %d dòng ra, %d cột; giai đoạn nạp không loại dòng "
                "nào (phép ghép giữ mọi dòng Comtrade, số dòng không khớp ghi ở các dòng trên)",
                self._tuong_doi(tep_hop_nhat),
                len(bang),
                len(bang.columns),
            )
        elif ten == "lam-sach":
            from tempfile import TemporaryDirectory

            import pandas as pd

            from thi_phan_gao import thong_ke_lam_sach
            from thi_phan_gao.lam_sach import BoLamSach
            from thi_phan_gao.lop_co_so import DuLieuKhongHopLeError

            tep_vao = self._cau_hinh.duong_dan("hop_nhat")
            tep_ra = self._cau_hinh.duong_dan("processed") / "gao_sach.csv"
            try:
                if _cung_mot_tep(tep_vao, tep_ra):
                    raise DuLieuKhongHopLeError(
                        f"CSV đầu vào {tep_vao} và đầu ra {tep_ra} trỏ tới cùng một tệp"
                    )
                if tep_ra.is_dir():
                    raise DuLieuKhongHopLeError(f"Đầu ra {tep_ra} phải là tệp CSV")
                tep_ra.parent.mkdir(parents=True, exist_ok=True)
            except (OSError, RuntimeError) as loi:
                raise DuLieuKhongHopLeError(f"Không chuẩn bị được đầu ra {tep_ra}: {loi}") from loi

            try:
                # Đọc tiêu đề như dữ liệu để pandas chưa tự thêm hậu tố vào cột trùng.
                tieu_de = pd.read_csv(
                    tep_vao, header=None, nrows=1, dtype=str, keep_default_na=False
                ).iloc[0]
                cot = pd.Index(tieu_de)
                cot_trung = cot[cot.duplicated()].unique().tolist()
                if cot_trung:
                    raise DuLieuKhongHopLeError(f"CSV có tên cột bị trùng {cot_trung}")
                truoc = pd.read_csv(tep_vao, low_memory=False)
                sau = BoLamSach.day_du(self._cau_hinh).ap_dung(truoc)
            except (
                OSError,
                UnicodeError,
                pd.errors.ParserError,
                pd.errors.EmptyDataError,
                DuLieuKhongHopLeError,
            ) as loi:
                chi_tiet = " ".join(str(loi).splitlines())
                raise DuLieuKhongHopLeError(f"{tep_vao}: {chi_tiet}") from loi

            thong_ke = thong_ke_lam_sach(truoc, sau)
            try:
                with TemporaryDirectory(prefix=".gao_sach-", dir=tep_ra.parent) as thu_muc_tam:
                    tep_tam = Path(thu_muc_tam) / tep_ra.name
                    sau.to_csv(tep_tam, index=False, encoding="utf-8")
                    tep_tam.replace(tep_ra)
            except OSError as loi:
                raise DuLieuKhongHopLeError(f"Không ghi được {tep_ra}: {loi}") from loi

            self._nhat_ky.info(
                "Đã ghi bảng sạch vào %s: %d dòng vào, %d dòng ra, giảm %d dòng, %d cột; "
                "lý do của từng bước ghi ở các dòng 'Làm sạch [...]' phía trên; thống kê: %s",
                self._tuong_doi(tep_ra),
                len(truoc),
                len(sau),
                len(truoc) - len(sau),
                len(sau.columns),
                thong_ke,
            )
            # Số dòng và thống kê cho tom_tat.json
            self._ghi_json(
                self._cau_hinh.duong_dan("thong_ke_lam_sach"),
                {
                    "so_dong_tho": len(truoc),
                    "so_dong_sach": len(sau),
                    "thong_ke_lam_sach": thong_ke,
                },
            )
            self._bang_sach = None
        elif ten == "phan-tich":
            from thi_phan_gao.phan_tich import CuongDoNhapKhau, PhanTichThiPhanGao

            bang = self._doc_bang_sach()
            phan_tich = PhanTichThiPhanGao(bang, self._cau_hinh)
            self._ghi_so_dong_mau(ten, bang, phan_tich.thi_truong)
            cuong_do = CuongDoNhapKhau.tu_cau_hinh(bang, self._cau_hinh)
            thu_muc = self._cau_hinh.duong_dan("bang")
            thu_muc.mkdir(parents=True, exist_ok=True)
            cac_tep = []
            for ten_bang, bang_ra in self.lap_bang(bang, phan_tich, cuong_do).items():
                tep = thu_muc / f"{ten_bang}.csv"
                bang_ra.to_csv(tep, index=False, encoding="utf-8")
                cac_tep.append(tep)
                self._nhat_ky.info("Đã ghi %s: %d dòng", tep.name, len(bang_ra))
            ket_qua = phan_tich.tra_loi_cau_hoi()
            self._tom_tat.update(self._thong_tin_chung())
            self._tom_tat.update(self._doc_thong_ke_lam_sach())
            self._tom_tat.update(
                {
                    "ket_qua": ket_qua,
                    "bang": [self._tuong_doi(tep) for tep in cac_tep],
                    "seed": self._cau_hinh.seed,
                    "phien_ban_python": platform.python_version(),
                }
            )
        elif ten == "bieu-do":
            from thi_phan_gao.bieu_do import VeBieuDo

            bang = self._doc_bang_sach()
            ve = VeBieuDo(bang, self._cau_hinh)
            self._ghi_so_dong_mau(ten, bang, ve.phan_tich.thi_truong)
            thu_muc_hinh = self._cau_hinh.duong_dan("hinh")
            cac_hinh = ve.ve_tat_ca(thu_muc_hinh)
            self._nhat_ky.info("Đã vẽ %d hình vào %s", len(cac_hinh), self._tuong_doi(thu_muc_hinh))
            self._tom_tat["hinh"] = [self._tuong_doi(tep) for tep in cac_hinh]
        self._nhat_ky.info("Kết thúc giai đoạn %s", ten)

    def _ghi_so_dong_mau(self, ten: str, bang: pd.DataFrame, cac_nuoc: dict[str, object]) -> None:
        """Ghi vào nhật ký số dòng vào, số dòng dùng và số dòng bị loại của một giai đoạn.
        Phân tích và biểu đồ chỉ tính trên nước trong mẫu (cột nuoc_trong_mau) và
        trên dòng có trị giá; bảng cường độ của Câu hỏi 2 chọn dòng theo mục cuong_do
        của cấu hình.
        Tham số:
            ten: tên giai đoạn.
            bang: bảng sạch đọc từ data/processed/gao_sach.csv.
            cac_nuoc: các nước trong mẫu, khóa là mã ISO3.
        """
        trong_mau = bang["ma_iso3_nuoc_nhap"].isin(list(cac_nuoc))
        co_tri_gia = bang["primaryValue"].notna()
        so_dung = int((trong_mau & co_tri_gia).sum())
        self._nhat_ky.info(
            "Giai đoạn %s: %d dòng vào, %d dòng dùng, %d dòng bị loại "
            "(%d dòng của nước ngoài mẫu, %d dòng tháng không báo cáo của nước trong mẫu)",
            ten,
            len(bang),
            so_dung,
            len(bang) - so_dung,
            int((~trong_mau).sum()),
            int((trong_mau & ~co_tri_gia).sum()),
        )

    def _tuong_doi(self, tep: Path) -> str:
        """Đường dẫn tính từ gốc kho, dạng a/b/c; tệp ngoài kho giữ đường dẫn tuyệt đối."""
        try:
            return tep.resolve().relative_to(self._goc.resolve()).as_posix()
        except ValueError:
            return tep.resolve().as_posix()

    @staticmethod
    def _ghi_json(tep: Path, du_lieu: dict[str, object]) -> None:
        """Ghi tệp JSON qua tệp tạm rồi đổi tên."""
        tep.parent.mkdir(parents=True, exist_ok=True)
        tep_tam = tep.with_name(f".{tep.name}.tam")
        noi_dung = json.dumps(du_lieu, ensure_ascii=False, indent=2, allow_nan=False)
        tep_tam.write_text(noi_dung + "\n", encoding="utf-8")
        tep_tam.replace(tep)

    def _doc_bang_sach(self) -> pd.DataFrame:
        """Đọc data/processed/gao_sach.csv một lần cho cả hai giai đoạn phân tích và biểu đồ.
        Ngoại lệ:
            DuLieuKhongHopLeError: khi chưa có tệp hoặc tệp hỏng.
        """
        import pandas as pd

        from thi_phan_gao.lop_co_so import DuLieuKhongHopLeError

        if self._bang_sach is None:
            tep = self._cau_hinh.duong_dan("processed") / "gao_sach.csv"
            if not tep.is_file():
                raise DuLieuKhongHopLeError(
                    f"Chưa có {tep}; chạy python chay.py --giai-doan lam-sach trước"
                )
            try:
                self._bang_sach = pd.read_csv(tep, low_memory=False)
            except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError) as loi:
                raise DuLieuKhongHopLeError(f"{tep}: {loi}") from loi
        return self._bang_sach

    def _doc_thong_ke_lam_sach(self) -> dict[str, object]:
        """Số dòng thô, số dòng sạch và bốn số đếm do giai đoạn lam-sach ghi lại."""
        tep = self._cau_hinh.duong_dan("thong_ke_lam_sach")
        try:
            du_lieu = json.loads(tep.read_text(encoding="utf-8"))
            return {
                khoa: du_lieu[khoa] for khoa in ("so_dong_tho", "so_dong_sach", "thong_ke_lam_sach")
            }
        except (OSError, ValueError, KeyError, TypeError) as loi:
            self._nhat_ky.warning(
                "Không đọc được %s (%s); chạy lại lam-sach", self._tuong_doi(tep), loi
            )
            return {"so_dong_tho": None, "so_dong_sach": None, "thong_ke_lam_sach": None}

    def _thong_tin_chung(self) -> dict[str, object]:
        """Nhóm, thành viên, câu hỏi và nguồn dữ liệu lấy từ mục tom_tat của cấu hình."""
        from thi_phan_gao.lop_co_so import CauHinhError

        muc = self._cau_hinh["tom_tat"]
        try:
            return {khoa: muc[khoa] for khoa in ("nhom", "thanh_vien", "cau_hoi", "nguon_du_lieu")}
        except (KeyError, TypeError) as loi:
            raise CauHinhError(f"cau_hinh.yaml: mục tom_tat thiếu khóa {loi}") from loi

    @staticmethod
    def lap_bang(
        bang: pd.DataFrame, phan_tich: PhanTichThiPhanGao, cuong_do: CuongDoNhapKhau
    ) -> dict[str, pd.DataFrame]:
        """Các bảng ghi vào ket_qua/bang, lấy từ lớp phân tích.
        Tham số:
            bang: bảng sạch.
            phan_tich: đối tượng PhanTichThiPhanGao.
            cuong_do: đối tượng CuongDoNhapKhau.
        Trả về:
            Từ điển {tên tệp không đuôi: bảng}.
        """
        import pandas as pd

        gd = phan_tich.giai_doan
        cot_b1 = [
            "ma_iso3_nuoc_nhap",
            "ten_nuoc_nhap",
            "nhom_thu_nhap",
            *[cot for cot in bang.columns if cot.startswith("ty_le_thang_")],
            "thi_phan_ban",
            "ban_chia_nhap",
            "la_nuoc_xuat_khau_chinh",
            "trang_thai_bao_cao",
            "nuoc_trong_mau",
        ]
        b1 = (
            bang.dropna(subset=["ma_iso3_nuoc_nhap"])
            .drop_duplicates("ma_iso3_nuoc_nhap")[[c for c in cot_b1 if c in bang.columns]]
            .sort_values("ma_iso3_nuoc_nhap")
        )
        b2 = pd.DataFrame(phan_tich.thi_phan_cac_cach()).T.rename_axis("cach_tinh").reset_index()
        cac_cap = [("truoc", ten) for ten in ("trong", "sau") if ten in gd]
        b3 = phan_tich.bang_phan_ra(phan_tich.thi_truong, gd, cac_cap)
        _, b3b = phan_tich.phan_ra_muc_tang(phan_tich.thi_truong, gd["truoc"], gd["trong"])
        b6 = []
        for ten in ("sau", "sau_rut_gon"):
            if ten in gd:
                ba_gd = {"truoc": gd["truoc"], "trong": gd["trong"], "sau": gd[ten]}
                kq = phan_tich.phan_giu_lai(
                    phan_tich.thi_truong, ba_gd, phan_tich.muc_tang_toi_thieu
                )
                b6.append({"moc_sau": ten, "den_thang": gd[ten][1], **kq})
        return {
            "b1_muc_do_bao_cao": b1,
            "b2_thi_phan_theo_giai_doan": b2,
            "b3_phan_ra_muc_tang": b3,
            "b3b_dong_gop_tung_nuoc": b3b.reset_index(),
            "b4_thi_phan_theo_nhom_nuoc": phan_tich.bang_theo_nhom(),
            "b6_phan_giu_lai": pd.DataFrame(b6),
            "b8_cuong_do_nhap_khau": cuong_do.bang_cuong_do,
            "b12_thi_phan_theo_thang": phan_tich.tong_hop(["period"]),
        }

    def ghi_tom_tat(self, thoi_gian_chay: float) -> Path | None:
        """Ghi ket_qua/tom_tat.json khi lần chạy có giai đoạn phân tích hoặc biểu đồ.
        Khóa của lần chạy này đè lên khóa cũ của tệp; khóa sắp theo thứ tự đề bài.
        Tham số:
            thoi_gian_chay: số giây của lần chạy.
        Trả về:
            Đường dẫn tệp đã ghi; None khi lần chạy không có gì để ghi.
        """
        if not self._tom_tat:
            return None
        tep = self._cau_hinh.duong_dan("tom_tat")
        cu: dict[str, object] = {}
        if tep.is_file():
            try:
                cu = json.loads(tep.read_text(encoding="utf-8"))
            except ValueError:
                self._nhat_ky.warning("%s hỏng, ghi lại từ đầu", self._tuong_doi(tep))
        moi = {**cu, **self._tom_tat, "thoi_gian_chay_giay": round(thoi_gian_chay, 1)}
        thu_tu = [k for k in KHOA_TOM_TAT if k in moi] + [k for k in moi if k not in KHOA_TOM_TAT]
        self._ghi_json(tep, {khoa: moi[khoa] for khoa in thu_tu})
        self._nhat_ky.info("Đã ghi %s", self._tuong_doi(tep))
        return tep


def main(argv: list[str] | None = None) -> int:
    """Đọc tham số, nạp cấu hình và chạy các giai đoạn.
    Tham số:
        argv: danh sách tham số; None thì lấy từ dòng lệnh.
    Trả về:
        Mã thoát: 0 nếu thành công, khác 0 nếu có lỗi.
    """
    goc = Path(__file__).resolve().parent
    sys.path.insert(0, str(goc / "src"))
    from thi_phan_gao.cau_hinh import CauHinh
    from thi_phan_gao.lop_co_so import DoAnError

    tham_so = tao_bo_doc_tham_so().parse_args(argv)
    bat_dau = time.perf_counter()
    nhat_ky: logging.Logger | None = None
    try:
        tep_cau_hinh = goc / tham_so.cau_hinh
        cau_hinh = CauHinh.tu_tep(tep_cau_hinh, goc=goc)
        can_chay = GIAI_DOAN if tham_so.giai_doan == "tat-ca" else (tham_so.giai_doan,)
        if "lam-sach" in can_chay:
            tep_nhat_ky = _kiem_duong_dan_lam_sach(cau_hinh, tep_cau_hinh)
        else:
            tep_nhat_ky = cau_hinh.duong_dan("nhat_ky")
        for khoa in ("interim", "hinh", "bang"):
            cau_hinh.duong_dan(khoa).mkdir(parents=True, exist_ok=True)
        nhat_ky = cai_dat_nhat_ky(tep_nhat_ky)
        nhat_ky.info("Cấu hình: %r", cau_hinh)

        dieu_phoi = DieuPhoi(cau_hinh, nhat_ky, goc)
        for ten in can_chay:
            dieu_phoi.chay_giai_doan(ten)
            print(f"[xong] {ten}")
        dieu_phoi.ghi_tom_tat(time.perf_counter() - bat_dau)
    except (DoAnError, OSError, UnicodeError) as loi:
        chi_tiet = " ".join(str(loi).splitlines())
        if nhat_ky is not None:
            nhat_ky.error("%s", chi_tiet)
        print(f"[loi] {chi_tiet}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
