"""Điểm vào duy nhất của chương trình.

Cách gọi:
    python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
    python chay.py --giai-doan nap
"""

from __future__ import annotations

import argparse
import logging
import sys
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from thi_phan_gao.cau_hinh import CauHinh

GIAI_DOAN = ("nap", "lam-sach", "phan-tich", "bieu-do")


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
    for khoa in ("interim", "hinh", "bang", "hop_nhat", "processed", "nhat_ky"):
        gia_tri = duong_dan.get(khoa)
        if not isinstance(gia_tri, str) or not gia_tri.strip():
            raise CauHinhError(f"{tep_cau_hinh}: duong_dan.{khoa} phải là chuỗi đường dẫn")
    tep_nhat_ky = cau_hinh.duong_dan("nhat_ky")
    cac_tep = (
        ("cấu hình", tep_cau_hinh),
        ("nhật ký", tep_nhat_ky),
        ("CSV đầu vào", cau_hinh.duong_dan("hop_nhat")),
        ("CSV đầu ra", cau_hinh.duong_dan("processed") / "gao_sach.csv"),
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

    def __init__(self, cau_hinh: CauHinh, nhat_ky: logging.Logger) -> None:
        """Tạo bộ điều phối.

        Tham số:
            cau_hinh: cấu hình đã đọc và kiểm tra.
            nhat_ky: logger để ghi chi tiết từng giai đoạn.
        """
        self._cau_hinh = cau_hinh
        self._nhat_ky = nhat_ky

    def chay_giai_doan(self, ten: str) -> None:
        """Chạy một giai đoạn.

        Tham số:
            ten: một trong các giá trị của GIAI_DOAN.
        """
        self._nhat_ky.info("Bắt đầu giai đoạn %s", ten)
        if ten == "nap":
            from thi_phan_gao import nap_du_lieu
            from thi_phan_gao.nap import tai_toan_bo

            # Tải dữ liệu thô còn thiếu vào data/raw và data/external (đã có thì không tải lại)
            tai_toan_bo(self._cau_hinh)
            # nap_du_lieu không được ghi tệp nên bảng hợp nhất được ghi ở đây.
            bang = nap_du_lieu(Path(__file__).resolve().parent)
            tep_hop_nhat = self._cau_hinh.duong_dan("hop_nhat")
            bang.to_csv(tep_hop_nhat, index=False)
            self._nhat_ky.info(
                "Đã ghi bảng hợp nhất vào %s: %d dòng, %d cột",
                tep_hop_nhat,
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
                "Đã ghi bảng sạch vào %s: %d dòng vào, %d dòng ra, %d cột; thống kê: %s",
                tep_ra,
                len(truoc),
                len(sau),
                len(sau.columns),
                thong_ke,
            )
        # TODO: nối giai đoạn phân tích, biểu đồ và ghi tom_tat.json.
        self._nhat_ky.info("Kết thúc giai đoạn %s", ten)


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

        dieu_phoi = DieuPhoi(cau_hinh, nhat_ky)
        for ten in can_chay:
            dieu_phoi.chay_giai_doan(ten)
            print(f"[xong] {ten}")
    except (DoAnError, OSError, UnicodeError) as loi:
        chi_tiet = " ".join(str(loi).splitlines())
        if nhat_ky is not None:
            nhat_ky.error("%s", chi_tiet)
        print(f"[loi] {chi_tiet}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
