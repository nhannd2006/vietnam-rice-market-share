"""Lớp và hàm vẽ biểu đồ."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import BangRongError, CauHinhError
from .phan_tich import CuongDoNhapKhau, PhanTichThiPhanGao

DUONG_DAN_CAU_HINH = Path(__file__).resolve().parents[2] / "cau_hinh.yaml"
nhat_ky = logging.getLogger(__name__)


class VeBieuDo:
    """Vẽ và lưu năm biểu đồ PNG cho bốn vế của câu hỏi."""

    TEN_TEP = (
        "h1_thi_phan_theo_thang.png",
        "h2_phan_ra_muc_tang.png",
        "h3_thi_phan_theo_nhom.png",
        "h4_phan_giu_lai.png",
        "h5_cuong_do_va_thi_phan.png",
    )
    MAU_GIAI_DOAN = {"truoc": "#dbe7f3", "trong": "#fde2c8", "sau": "#dcefd9"}  # noqa: RUF012
    MAU_CHINH = "#1f5f99"
    MAU_PHU = "#d9822b"
    MAU_THANH_PHAN = {  # noqa: RUF012
        "trong_tung_nuoc": "#1f5f99",
        "co_cau": "#d9822b",
        "tuong_tac": "#8c8c8c",
    }
    TEN_HIEN_THI = {  # noqa: RUF012
        "truoc": "Trước lệnh cấm",
        "trong": "Trong lệnh cấm",
        "sau": "Sau nới lỏng",
        "sau_rut_gon": "Sau nới lỏng, rút gọn",
        "tat_ca": "Tất cả",
        "phu_thuoc_nhieu": "Phụ thuộc nhiều",
        "phu_thuoc_it": "Phụ thuộc ít",
        "cao": "Thu nhập cao",
        "trung_binh_cao": "Trung bình cao",
        "thap_va_trung_binh_thap": "Thấp và trung bình thấp",
        "khong_ro": "Không rõ",
    }
    TEN_THANH_PHAN = {  # noqa: RUF012
        "trong_tung_nuoc": "Trong từng nước",
        "co_cau": "Cơ cấu",
        "tuong_tac": "Tương tác",
    }

    def __init__(self, bang: pd.DataFrame, cau_hinh: CauHinh | Mapping[str, object]) -> None:
        """Dựng bộ vẽ từ bảng sạch và cấu hình.
        Tham số:
            bang: Bảng do lam_sach trả về.
            cau_hinh: Đối tượng ``CauHinh`` hoặc từ điển cùng cấu trúc; dùng mục ``bieu_do``
                (dpi, mã sự kiện vẽ vạch), ``su_kien`` (ký tự nối mã) và các mục mà
                ``PhanTichThiPhanGao``, ``CuongDoNhapKhau`` cần.
        Ngoại lệ:
            BangRongError: Khi bảng rỗng.
            CauHinhError: Khi cấu hình thiếu khóa.
            DuLieuKhongHopLeError: Khi bảng không đủ cho phần phân tích.
        """
        if len(bang.index) == 0:
            raise BangRongError("VeBieuDo: bảng không có dòng nào")
        try:
            muc = cau_hinh["bieu_do"]
            self.dpi = int(muc["dpi"])
            self.su_kien_ve_vach = list(muc["su_kien_ve_vach"])
            self.dau_noi = cau_hinh["su_kien"]["dau_noi"]
        except (KeyError, TypeError) as loi:
            raise CauHinhError(f"VeBieuDo: cấu hình thiếu hoặc sai khóa {loi}") from loi
        self._bang = bang
        self.phan_tich = PhanTichThiPhanGao(bang, cau_hinh)
        self.cuong_do = CuongDoNhapKhau.tu_cau_hinh(bang, cau_hinh)

    def __repr__(self) -> str:
        """Số nước trong mẫu và dpi, dùng khi ghi nhật ký."""
        return f"{type(self).__name__}({len(self.phan_tich)} nước, dpi={self.dpi})"

    def __len__(self) -> int:
        """Số hình lớp này vẽ."""
        return len(self.TEN_TEP)

    # Phần dùng chung cho các hình

    @staticmethod
    def _plt():
        """Nạp pyplot với nền Agg (không cần màn hình); gọi trong hàm, không ở mức mô-đun."""
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt

    @classmethod
    def ten_hien_thi(cls, ten: str) -> str:
        """Tên tiếng Việt có dấu của một giai đoạn hoặc một nhóm."""
        if ten.endswith("_bo_ba_thi_truong"):
            return cls.ten_hien_thi(ten.removesuffix("_bo_ba_thi_truong")) + ", bỏ 3 thị trường"
        return cls.TEN_HIEN_THI.get(ten, ten)

    @staticmethod
    def _chu_thang(thang: str) -> str:
        """Đổi "2025-12" thành "12/2025"."""
        return pd.Period(thang, "M").strftime("%m/%Y")

    @staticmethod
    def _phay(so: float, mau: str) -> str:
        """Định dạng số theo mẫu rồi đổi dấu chấm thập phân thành dấu phẩy."""
        return format(so, mau).replace(".", ",")

    def _luu(self, hinh, thu_muc: Path, ten_tep: str) -> Path:
        """Lưu hình vào thư mục ra rồi đóng hình."""
        tep = thu_muc / ten_tep
        from matplotlib.ticker import FuncFormatter
        for truc in hinh.axes:
            truc.yaxis.set_major_formatter(FuncFormatter(lambda v, _: self._phay(v, "g")))
        hinh.savefig(tep, dpi=self.dpi, bbox_inches="tight")
        self._plt().close(hinh)
        nhat_ky.info("Đã vẽ %s", tep.name)
        return tep

    def thang_bat_dau_su_kien(self) -> dict[str, pd.Timestamp]:
        """Tháng đầu tiên mỗi sự kiện cần vẽ vạch xuất hiện trong cột ``su_kien_hieu_luc``.
        Trả về:
            Từ điển {mã sự kiện: ngày đầu tháng}; sự kiện không có trong bảng bị bỏ qua, bảng
            không có cột ``su_kien_hieu_luc`` thì từ điển rỗng.
        """
        if "su_kien_hieu_luc" not in self._bang.columns:
            nhat_ky.warning(
                "VeBieuDo: bảng không có cột su_kien_hieu_luc, h1 không có vạch sự kiện"
            )
            return {}
        co_su_kien = self._bang.dropna(subset=["su_kien_hieu_luc"])
        thang = PhanTichThiPhanGao.doi_ve_thang(co_su_kien["period"])
        ma = co_su_kien["su_kien_hieu_luc"].astype(str).str.split(self.dau_noi)
        theo_ma = pd.DataFrame({"thang": thang.to_numpy(), "ma": ma.to_numpy()}).explode("ma")
        dau_tien = theo_ma.groupby("ma")["thang"].min()
        return {
            ma: dau_tien[ma].to_timestamp() for ma in self.su_kien_ve_vach if ma in dau_tien.index
        }

    # Từng hình

    def ve_thi_phan_theo_thang(self, thu_muc: Path) -> Path:
        """h1: thị phần Việt Nam theo tháng, tô nền ba giai đoạn, vạch các sự kiện chính."""
        plt = self._plt()
        theo_thang = self.phan_tich.tong_hop(["period"])
        ngay = pd.to_datetime(theo_thang["period"])
        hinh, truc = plt.subplots(figsize=(10, 4.5))
        for ten, mau in self.MAU_GIAI_DOAN.items():
            if ten in self.phan_tich.giai_doan:
                dau, cuoi = self.phan_tich.giai_doan[ten]
                ket_thuc = pd.Period(cuoi, "M").to_timestamp(how="end")
                truc.axvspan(
                    pd.Timestamp(f"{dau}-01"), ket_thuc, color=mau, label=self.ten_hien_thi(ten)
                )
        truc.plot(
            ngay,
            theo_thang["thi_phan_viet_nam"],
            color=self.MAU_CHINH,
            marker="o",
            markersize=3,
            label="Thị phần Việt Nam",
        )
        cac_moc = self.thang_bat_dau_su_kien()
        for ma, ngay_su_kien in cac_moc.items():
            truc.axvline(ngay_su_kien, color="#555555", linestyle="--", linewidth=0.8)
            truc.annotate(
                ma,
                (ngay_su_kien, 1),
                xycoords=("data", "axes fraction"),
                xytext=(2, -12),
                textcoords="offset points",
                fontsize=8,
            )
        if cac_moc:
            # Một mục chú giải chung cho các vạch sự kiện
            truc.plot(
                [],
                [],
                color="#555555",
                linestyle="--",
                linewidth=0.8,
                label="Mốc sự kiện (mã trong moc_su_kien.csv)",
            )
        truc.set_ylim(0, theo_thang["thi_phan_viet_nam"].max() * 1.15)
        truc.set_title(f"Thị phần gạo Việt Nam theo tháng ({len(self.phan_tich)} nước trong mẫu)")
        truc.set_xlabel("Tháng")
        truc.set_ylabel("Thị phần (%)")
        truc.legend(loc="lower left", fontsize=8)
        return self._luu(hinh, thu_muc, self.TEN_TEP[0])

    def ve_phan_ra(self, thu_muc: Path) -> Path:
        """h2: cột chồng ba thành phần của mức thay đổi thị phần, kèm dấu tổng."""
        plt = self._plt()
        bang = self.phan_tich.bang_phan_ra(
            self.phan_tich.thi_truong,
            self.phan_tich.giai_doan,
            [("truoc", "trong"), ("truoc", "sau")],
        )
        nhan = [
            f"{self.ten_hien_thi(dong.tu)}\n→ {self.ten_hien_thi(dong.sang)}"
            for dong in bang.itertuples()
        ]
        vi_tri = np.arange(len(bang))
        hinh, truc = plt.subplots(figsize=(7, 4.5))
        # Cột chồng ba thành phần
        day_duong, day_am = np.zeros(len(bang)), np.zeros(len(bang))
        for cot, ten in self.TEN_THANH_PHAN.items():
            gia_tri = bang[cot].to_numpy(dtype=float)
            day = np.where(gia_tri >= 0, day_duong, day_am)
            truc.bar(
                vi_tri, gia_tri, bottom=day, width=0.5, color=self.MAU_THANH_PHAN[cot], label=ten
            )
            day_duong += np.where(gia_tri >= 0, gia_tri, 0)
            day_am += np.where(gia_tri < 0, gia_tri, 0)
        truc.scatter(vi_tri, bang["tong"], color="black", zorder=3, label="Tổng")
        for x, tong in zip(vi_tri, bang["tong"]):
            truc.annotate(
                f"{tong:+.2f}".replace(".", ","),
                (x, tong),
                xytext=(0, 8),
                textcoords="offset points",
                ha="center",
                fontsize=9,
                bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "edgecolor": "none"},
            )
        truc.axhline(0, color="black", linewidth=0.8)
        # Giới hạn trục tung
        thap = min(day_am.min(), bang["tong"].min(), 0.0)
        cao = max(day_duong.max(), bang["tong"].max(), 0.0)
        le = 0.2 * (cao - thap) or 1.0
        truc.set_ylim(thap - (le if thap < 0 else 0), cao + le)
        truc.margins(x=0.25)
        truc.set_xticks(vi_tri, nhan)
        truc.set_title("Phân rã mức thay đổi thị phần Việt Nam")
        truc.set_xlabel("Cặp giai đoạn so sánh")
        truc.set_ylabel("Thay đổi (điểm phần trăm)")
        truc.legend(fontsize=8)
        return self._luu(hinh, thu_muc, self.TEN_TEP[1])

    def ve_thi_phan_theo_nhom(self, thu_muc: Path) -> Path:
        """h3: thị phần theo nhóm phụ thuộc và nhóm thu nhập ở ba giai đoạn, ghi số nước."""
        plt = self._plt()
        bang = self.phan_tich.bang_theo_nhom()
        bang = bang[bang["loai"].isin(["chung", "phu_thuoc", "thu_nhap"])].reset_index(drop=True)
        giai_doan = [ten for ten in ("truoc", "trong", "sau") if f"thi_phan_{ten}" in bang]
        vi_tri = np.arange(len(bang))
        rong = 0.8 / len(giai_doan)
        hinh, truc = plt.subplots(figsize=(11, 5))
        for i, ten in enumerate(giai_doan):
            cot = truc.bar(
                vi_tri + (i - (len(giai_doan) - 1) / 2) * rong,
                bang[f"thi_phan_{ten}"].fillna(0),
                width=rong,
                color=self.MAU_GIAI_DOAN[ten],
                edgecolor="#555555",
                label=self.ten_hien_thi(ten),
            )
            # Gạch chéo nhóm quá ít nước
            for thanh, nho in zip(cot, bang["co_mau_nho"]):
                if nho:
                    thanh.set_hatch("//")
        nhan = [
            f"{self.ten_hien_thi(dong.nhom)}\n({dong.so_nuoc} nước)" for dong in bang.itertuples()
        ]
        truc.set_xticks(vi_tri, nhan, rotation=30, ha="right", fontsize=8)
        truc.set_ylim(bottom=0)
        tieu_de = "Thị phần Việt Nam theo nhóm nước"
        if bang["co_mau_nho"].any():
            tieu_de += " (gạch chéo: nhóm quá ít nước)"
        truc.set_title(tieu_de)
        truc.set_xlabel("Nhóm nước")
        truc.set_ylabel("Thị phần (%)")
        truc.legend(fontsize=8)
        return self._luu(hinh, thu_muc, self.TEN_TEP[2])

    def ve_phan_giu_lai(self, thu_muc: Path) -> Path:
        """h4: mức tăng và phần còn lại (điểm %) theo hai mốc kết thúc, ghi tỷ lệ giữ lại."""
        plt = self._plt()
        gd = self.phan_tich.giai_doan
        cac_moc = [ten for ten in ("sau", "sau_rut_gon") if ten in gd]
        ket_qua = []
        for ten in cac_moc:
            ba_gd = {"truoc": gd["truoc"], "trong": gd["trong"], "sau": gd[ten]}
            ket_qua.append(
                self.phan_tich.phan_giu_lai(
                    self.phan_tich.thi_truong, ba_gd, self.phan_tich.muc_tang_toi_thieu
                )
            )
        vi_tri = np.arange(len(cac_moc))
        hinh, truc = plt.subplots(figsize=(7, 4.5))
        tang = [kq["muc_tang_diem"] for kq in ket_qua]
        con_lai = [kq["con_lai_diem"] for kq in ket_qua]
        truc.bar(vi_tri - 0.2, tang, width=0.4, color=self.MAU_PHU, label="Mức tăng trong lệnh cấm")
        truc.bar(
            vi_tri + 0.2,
            con_lai,
            width=0.4,
            color=self.MAU_CHINH,
            label="Phần còn lại sau nới lỏng",
        )
        for x, kq in zip(vi_tri, ket_qua):
            ty_le = kq["ti_le"]
            chu = "không tính" if np.isnan(ty_le) else f"giữ lại {ty_le:.0%}"
            truc.annotate(
                chu,
                (x, max(kq["muc_tang_diem"], kq["con_lai_diem"], 0)),
                xytext=(0, 6),
                textcoords="offset points",
                ha="center",
                fontsize=9,
            )
        nhan = [f"Đến {self._chu_thang(gd[ten][1])}" for ten in cac_moc]
        truc.set_xticks(vi_tri, nhan)
        truc.axhline(0, color="black", linewidth=0.8)
        truc.margins(y=0.25)
        truc.set_title("Phần mức tăng thị phần còn giữ lại sau khi Ấn Độ nới lỏng")
        truc.set_xlabel("Mốc kết thúc giai đoạn sau")
        truc.set_ylabel("So với giai đoạn trước (điểm phần trăm)")
        truc.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
        return self._luu(hinh, thu_muc, self.TEN_TEP[3])

    def ve_cuong_do(self, thu_muc: Path) -> Path:
        """h5: điểm tán cường độ nhập khẩu và thị phần Việt Nam, cỡ chấm theo kim ngạch."""
        plt = self._plt()
        bang = self.cuong_do.bang_cuong_do
        hinh, truc = plt.subplots(figsize=(8, 5.5))
        if len(bang) == 0:
            truc.text(
                0.5,
                0.5,
                "Không có nước nào đủ điều kiện xét",
                ha="center",
                transform=truc.transAxes,
            )
        else:
            co = 20 + 300 * bang["nhap_trieu_usd"] / bang["nhap_trieu_usd"].max()
            mau = np.where(bang["thi_truong_tiem_nang"], self.MAU_PHU, self.MAU_CHINH)
            thi_phan = bang["thi_phan_sau"].fillna(0)
            # Điểm trung chuyển vẽ hình vuông
            for la_tc, hinh_cham in ((False, "o"), (True, "s")):
                chon = bang["la_diem_trung_chuyen"].to_numpy() == la_tc
                truc.scatter(
                    bang["usd_moi_nguoi"][chon],
                    thi_phan[chon],
                    s=co[chon],
                    c=mau[chon],
                    marker=hinh_cham,
                    alpha=0.7,
                    edgecolor="white",
                )
            # Chỉ ghi tên nước tiềm năng, nước cường độ cao, nước thị phần từ 10%
            ghi_ten = (
                bang["thi_truong_tiem_nang"]
                | (bang["usd_moi_nguoi"] >= self.cuong_do.nguong)
                | (thi_phan >= 10)
            )
            # Chốt giới hạn trục trước khi đổi tọa độ dữ liệu sang điểm ảnh
            truc.autoscale_view()
            truc.set_ylim(bottom=0)
            px = hinh.dpi / 72
            # Thử lần lượt: phải, trái, dưới, rồi đẩy dần lên trên
            ung_vien = [
                (4, 3, "left"), (-4, 3, "right"), (4, -10, "left"), (-4, -10, "right"),
                (4, 12, "left"), (-4, 12, "right"), (4, 21, "left"), (-4, 21, "right"),
                (4, 30, "left"), (-4, 30, "right"),
            ]
            da_dat: list[tuple[float, float, float, float]] = []
            khung = truc.bbox.extents
            for dong in bang[ghi_ten].sort_values("usd_moi_nguoi").itertuples():
                x, y = dong.usd_moi_nguoi, float(np.nan_to_num(dong.thi_phan_sau))
                diem_x, diem_y = truc.transData.transform((x, y))
                rong, cao = 4.6 * len(dong.ma_iso3_nuoc_nhap) * px, 8 * px
                for dx, dy, ha in ung_vien:
                    x0 = diem_x + dx * px - (rong if ha == "right" else 0)
                    y0 = diem_y + dy * px
                    hop = (x0, y0, x0 + rong, y0 + cao)
                    trong_khung = khung[0] <= x0 and hop[2] <= khung[2]
                    trong_khung = trong_khung and khung[1] <= y0 and hop[3] <= khung[3]
                    chong = any(
                        x0 < b[2] and b[0] < hop[2] and y0 < b[3] and b[1] < hop[3]
                        for b in da_dat
                    )
                    if trong_khung and not chong:
                        break
                da_dat.append(hop)
                truc.annotate(
                    dong.ma_iso3_nuoc_nhap,
                    (x, y),
                    xytext=(dx, dy),
                    textcoords="offset points",
                    ha=ha,
                    fontsize=7,
                    arrowprops={"arrowstyle": "-", "color": "#999999", "lw": 0.5}
                    if abs(dy) > 3 or dx < 0
                    else None,
                )
            nguong = f"{self.cuong_do.nguong:.1f}".replace(".", ",")
            truc.axvline(
                self.cuong_do.nguong,
                color="#555555",
                linestyle="--",
                linewidth=0.8,
                label=f"Ngưỡng cường độ cao ({nguong} USD/người)",
            )
            nguong_tp = self.cuong_do.tham_so["thi_phan_thap_phan_tram"]
            truc.axhline(
                nguong_tp,
                color="#555555",
                linestyle=":",
                linewidth=0.8,
                label=f"Thị phần thấp (dưới {nguong_tp:g}%)".replace(".", ","),
            )
            truc.scatter([], [], color=self.MAU_PHU, label="Thị trường tiềm năng")
            truc.scatter([], [], color=self.MAU_CHINH, label="Nước khác đủ điều kiện")
            truc.scatter([], [], color="#8c8c8c", marker="s", label="Điểm trung chuyển")
            # Chú giải cỡ chấm: mức nhập tối thiểu và mức nhập lớn nhất
            lon_nhat = bang["nhap_trieu_usd"].max()
            for muc in (self.cuong_do.tham_so["nhap_khau_toi_thieu_trieu_usd"], lon_nhat):
                truc.scatter(
                    [],
                    [],
                    s=20 + 300 * muc / lon_nhat,
                    color="#bbbbbb",
                    label=f"Nhập {muc:,.0f} triệu USD/năm".replace(",", "."),
                )
            truc.legend(fontsize=8)
        truc.set_ylim(bottom=0)
        from matplotlib.ticker import FuncFormatter
        truc.xaxis.set_major_formatter(FuncFormatter(lambda v, _: self._phay(v, "g")))
        nam = self.cuong_do.tham_so["nam"]
        truc.set_title(f"Cường độ nhập khẩu gạo năm {nam} và thị phần Việt Nam")
        truc.set_xlabel(f"Cường độ nhập khẩu năm {nam} (USD/người)")
        truc.set_ylabel("Thị phần Việt Nam giai đoạn sau (%)")
        return self._luu(hinh, thu_muc, self.TEN_TEP[4])

    def ve_tat_ca(self, thu_muc_ra: str | Path) -> list[Path]:
        """Vẽ đủ năm hình vào một thư mục (tạo thư mục nếu chưa có).
        Tham số:
            thu_muc_ra: Thư mục lưu hình; chỉ ghi vào thư mục này.
        Trả về:
            Danh sách năm đường dẫn theo thứ tự h1 đến h5.
        """
        thu_muc = Path(thu_muc_ra)
        thu_muc.mkdir(parents=True, exist_ok=True)
        return [
            self.ve_thi_phan_theo_thang(thu_muc),
            self.ve_phan_ra(thu_muc),
            self.ve_thi_phan_theo_nhom(thu_muc),
            self.ve_phan_giu_lai(thu_muc),
            self.ve_cuong_do(thu_muc),
        ]


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Vẽ và lưu các biểu đồ .png (>= 150 dpi) vào thu_muc_ra.
    Tham số:
        df: bảng dữ liệu đã làm sạch (kết quả lam_sach).
        thu_muc_ra: thư mục lưu hình.
    Trả về:
        Danh sách đường dẫn các tệp hình đã lưu (h1 đến h5).
    Ngoại lệ:
        BangRongError: khi bảng rỗng.
        CauHinhError: khi cau_hinh.yaml thiếu khóa cần dùng.
        DuLieuKhongHopLeError: khi bảng thiếu cột hoặc không có nước nào trong mẫu.
    """
    return VeBieuDo(df, CauHinh.tu_tep(DUONG_DAN_CAU_HINH)).ve_tat_ca(thu_muc_ra)
