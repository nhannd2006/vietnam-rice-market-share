"""Điểm vào duy nhất của chương trình.

Cách gọi:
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
        # TODO: gọi các hàm công khai của gói thi_phan_gao ở đây, ghi tệp trung gian vào data/interim,
        # data/processed và tom_tat.json.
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
        cau_hinh = CauHinh.tu_tep(goc / tham_so.cau_hinh, goc=goc)
        for khoa in ("interim", "processed", "hinh", "bang"):
            cau_hinh.duong_dan(khoa).mkdir(parents=True, exist_ok=True)
        nhat_ky = cai_dat_nhat_ky(cau_hinh.duong_dan("nhat_ky"))
        nhat_ky.info("Cấu hình: %r", cau_hinh)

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
