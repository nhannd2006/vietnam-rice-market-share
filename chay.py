"""Diem vao duy nhat cua chuong trinh.

Cach goi:
    python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
    python chay.py --giai-doan nap
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from thi_phan_gao.cau_hinh import CauHinh

GIAI_DOAN = ("nap", "lam-sach", "phan-tich", "bieu-do")


def tao_bo_doc_tham_so() -> argparse.ArgumentParser:
    """Tao bo doc tham so dong lenh.

    Tra ve:
        Doi tuong ArgumentParser voi hai tham so --giai-doan va --cau-hinh.
    """
    bo_doc = argparse.ArgumentParser(description="Chay do an thi phan gao Viet Nam.")
    bo_doc.add_argument(
        "--giai-doan",
        choices=[*GIAI_DOAN, "tat-ca"],
        default="tat-ca",
        help="Giai doan can chay.",
    )
    bo_doc.add_argument(
        "--cau-hinh",
        default="cau_hinh.yaml",
        help="Duong dan toi tep cau hinh, tinh tu thu muc goc kho.",
    )
    return bo_doc


def cai_dat_nhat_ky(tep_nhat_ky: Path) -> logging.Logger:
    """Ghi nhat ky vao tep, moi lan chay ghi de lan truoc.

    Tham so:
        tep_nhat_ky: duong dan tep .log.
    Tra ve:
        Logger dung chung cho chuong trinh.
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


class DieuPhoi:
    """Chay tung giai doan, ghi tep trung gian va tom_tat.json."""

    def __init__(self, cau_hinh: CauHinh, nhat_ky: logging.Logger) -> None:
        """Tao bo dieu phoi.

        Tham so:
            cau_hinh: cau hinh da doc va kiem tra.
            nhat_ky: logger de ghi chi tiet tung giai doan.
        """
        self._cau_hinh = cau_hinh
        self._nhat_ky = nhat_ky

    def chay_giai_doan(self, ten: str) -> None:
        """Chay mot giai doan.

        Tham so:
            ten: mot trong cac gia tri cua GIAI_DOAN.
        """
        self._nhat_ky.info("Bat dau giai doan %s", ten)
        # TODO (V07, V08, V12 ...): goi cac ham cong khai cua goi thi_phan_gao o day,
        # ghi tep trung gian vao data/interim, data/processed va tom_tat.json.
        self._nhat_ky.info("Ket thuc giai doan %s", ten)


def main(argv: list[str] | None = None) -> int:
    """Doc tham so, nap cau hinh va chay cac giai doan.

    Tham so:
        argv: danh sach tham so; None thi lay tu dong lenh.
    Tra ve:
        Ma thoat: 0 neu thanh cong, khac 0 neu co loi.
    """
    goc = Path(__file__).resolve().parent
    sys.path.insert(0, str(goc / "src"))
    from thi_phan_gao.cau_hinh import CauHinh
    from thi_phan_gao.lop_co_so import DoAnError

    tham_so = tao_bo_doc_tham_so().parse_args(argv)
    nhat_ky: logging.Logger | None = None
    try:
        cau_hinh = CauHinh.tu_tep(goc / tham_so.cau_hinh, goc=goc)
        for khoa in ("interim", "processed", "hinh", "bang"):
            cau_hinh.duong_dan(khoa).mkdir(parents=True, exist_ok=True)
        nhat_ky = cai_dat_nhat_ky(cau_hinh.duong_dan("nhat_ky"))
        nhat_ky.info("Cau hinh: %r", cau_hinh)

        can_chay = GIAI_DOAN if tham_so.giai_doan == "tat-ca" else (tham_so.giai_doan,)
        dieu_phoi = DieuPhoi(cau_hinh, nhat_ky)
        for ten in can_chay:
            dieu_phoi.chay_giai_doan(ten)
            print(f"[xong] {ten}")
    except DoAnError as loi:
        if nhat_ky is not None:
            nhat_ky.error("%s", loi)
        print(f"[loi] {loi}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
