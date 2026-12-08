# Thị phần gạo Việt Nam khi Ấn Độ hạn chế xuất khẩu gạo trắng giai đoạn 2021 - 2025

> **Đồ án cuối kỳ môn MTH10605 – Python cho Khoa học Dữ liệu**  
> Trường Đại học Khoa học Tự nhiên, Đại học Quốc gia TP. Hồ Chí Minh (ĐH KHTN, ĐHQG-HCM)  
> Thành viên và số commit: xem [PHAN_CONG.md](PHAN_CONG.md).

Dự án xây dựng một chương trình Python hoàn chỉnh, tổ chức theo lập trình hướng đối tượng (OOP) và **tái lập được hoàn toàn** nhằm phân tích mô tả diễn biến thị phần gạo Việt Nam trong tổng kim ngạch nhập khẩu gạo của các quốc gia báo cáo giai đoạn **2021–2025** — đặt trong bối cảnh **trước, trong và sau lệnh hạn chế xuất khẩu gạo của Ấn Độ**. Mọi tham số đường dẫn, ngưỡng và mốc giai đoạn nằm trong `cau_hinh.yaml`; chương trình chạy bằng một lệnh duy nhất qua `chay.py`.

---

## Câu hỏi phân tích

1. **Biến động & mức độ giữ lại thị phần:**  
   Trong giai đoạn Ấn Độ hạn chế xuất khẩu gạo trắng (07/2023 – 09/2024), thị phần gạo Việt Nam trong nhập khẩu của các nước báo cáo thay đổi bao nhiêu, tập trung ở nhóm nước nào (xét theo mức thu nhập và mức độ phụ thuộc vào gạo Ấn Độ), và giữ lại được bao nhiêu sau khi lệnh hạn chế được nới lỏng (có xét đến hiệu ứng cơ cấu vs. nội tại và độ nhạy)?

2. **Dư địa mở rộng thị trường ngoài nhóm truyền thống:**  
   Ngoài 3 thị trường truyền thống (**Indonesia, Philippines, Malaysia**), những quốc gia và nhóm thu nhập nào có cường độ nhập khẩu gạo bình quân đầu người (**USD/người**) cao nhưng thị phần gạo Việt Nam vẫn còn thấp?

---

## Nguồn dữ liệu

Chương trình hợp nhất **2 nguồn dữ liệu độc lập** bằng phép `merge` theo khóa chuẩn hóa:

| Nguồn | Nội dung | Định dạng | Đường dẫn |
| --- | --- | --- | --- |
| UN Comtrade | Thương mại gạo theo tháng 01/2021–12/2025, mã **HS 1006** và **HS 100630**, chiều nhập khẩu và xuất khẩu, mọi nước báo cáo | JSON | `data/raw/un_comtrade/` |
| World Bank | **Dân số**, **nhóm thu nhập** và **khu vực** của các quốc gia | JSON | `data/raw/world_bank/` |
| UN Comtrade (bảng mã) | Bảng mã nước báo cáo (`Reporters.json`) và đối tác (`partnerAreas.json`): mã số Comtrade, mã ISO3, tên nước, cờ nhóm nước | JSON | `data/external/` |
| Bảng sự kiện | TODO: mô tả mốc chính sách | CSV | `data/external/` |

| Nguồn | Địa chỉ | Ngày tải | Điều khoản sử dụng |
| --- | --- | --- | --- |
| UN Comtrade | API `https://comtradeapi.un.org/data/v1/get/C/M/HS` (cần khóa, trang chủ https://comtradeplus.un.org) | 01/12/2026 | Chỉ dùng nội bộ cho đồ án, ghi nguồn "Source: UN Comtrade" |
| UN Comtrade (bảng mã) | `https://comtradeapi.un.org/files/v1/app/reference/` | 01/12/2026 | Như UN Comtrade |
| World Bank | API `https://api.worldbank.org/v2` (chỉ số `SP.POP.TOTL` và danh mục `country`) | 01/12/2026 | Giấy phép CC BY 4.0 |
| Bảng sự kiện | TODO | TODO | TODO |

Địa chỉ tải chính xác, kích thước và SHA-256 của từng tệp ghi ở `data/raw/CACH_LAY_DU_LIEU.md`.

---

## Cách chạy

TODO: kiểm tra lại toàn bộ dãy lệnh trên một máy sạch.

**Windows (PowerShell):**
```powershell
git clone https://github.com/nhannd2006/vietnam-rice-market-share.git
cd vietnam-rice-market-share
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
pytest -q
```

**macOS / Linux / Git Bash:**
```bash
git clone https://github.com/nhannd2006/vietnam-rice-market-share.git
cd vietnam-rice-market-share
python -m venv .venv
source .venv/bin/activate        # Git Bash tren Windows: source .venv/Scripts/activate
pip install -r requirements.txt
python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
pytest -q
```

**Lấy dữ liệu thô:** thư mục `data/` không nằm trong Git. Cần có dữ liệu trong `data/raw/` và `data/external/` trước khi chạy:

1. Chép sẵn hai thư mục này vào kho (nếu đã có dữ liệu): không cần khóa.
2. Tải từ UN Comtrade và World Bank: đặt khóa API của UN Comtrade vào biến môi trường `COMTRADE_KEY` (nhiều khóa cách nhau bằng dấu phẩy) rồi chạy giai đoạn nạp. Tệp đã có thì không tải lại.

```powershell
$env:COMTRADE_KEY = "khoa1,khoa2"      # PowerShell
python chay.py --giai-doan nap
```

```bash
export COMTRADE_KEY="khoa1,khoa2"      # macOS / Linux / Git Bash
python chay.py --giai-doan nap
```

Địa chỉ tải, kích thước và SHA-256 từng tệp ghi ở `data/raw/CACH_LAY_DU_LIEU.md`.

Bảng sự kiện `data/external/moc_su_kien.csv` do nhóm biên soạn, chép từ gói nộp bài.

Sau khi tải, giai đoạn nạp ghép các nguồn thành một bảng chưa làm sạch và ghi vào `data/interim/gao_hop_nhat.csv`; ý nghĩa các cột ghi ở `tai_lieu/tu_dien_du_lieu.md`.

---

## Cấu trúc thư mục

```
vietnam-rice-market-share/
|-- README.md
|-- PHAN_CONG.md
|-- requirements.txt
|-- cau_hinh.yaml
|-- chay.py
|-- .gitignore
|-- data/
|   |-- raw/          # du lieu goc, chi doc
|   |-- external/     # bang tra cuu tu nguon ngoai
|   |-- interim/      # du lieu trung gian, sinh ra tu ma
|   `-- processed/    # du lieu sach cho phan tich
|-- src/
|   `-- thi_phan_gao/
|       |-- __init__.py
|       |-- cau_hinh.py
|       |-- lop_co_so.py
|       |-- nap.py
|       |-- lam_sach.py
|       |-- phan_tich.py
|       `-- bieu_do.py
|-- tests/
|   |-- du_lieu_mau/
|   |-- test_nap.py
|   |-- test_lam_sach.py
|   |-- test_phan_tich.py
|   `-- test_bieu_do.py
|-- notebooks/
|   `-- 1.0-khao-sat-ban-dau.ipynb
|-- ket_qua/
|   |-- hinh/
|   |-- bang/
|   |-- tom_tat.json
|   `-- nhat_ky.log
`-- tai_lieu/
    |-- BAO_CAO.pdf
    |-- SLIDE.pdf
    `-- tu_dien_du_lieu.md
```

---

## Danh sách lớp

| Lớp | Tệp | Trách nhiệm |
| --- | --- | --- |
| `NguonDuLieu` | `lop_co_so.py` | Lớp trừu tượng: mỗi nguồn đọc thành một DataFrame bằng `nap()`; giữ phần đọc JSON và kiểm cột dùng chung. |
| `NguonApi` | `lop_co_so.py` | Lớp trừu tượng: tải các tệp còn thiếu vào `data/`, có thử lại và đổi khóa, không ghi đè tệp đã có. |
| `BoKhoaApi` | `lop_co_so.py` | Giữ các khóa API, bỏ khóa bị máy chủ từ chối. |
| `BuocLamSach` | `lop_co_so.py` | Giao diện chung gồm thuộc tính `ten` và phương thức `ap_dung()`. |
| `NguonComtrade` | `nap.py` | Tải và đọc các tệp JSON Comtrade theo tháng của một chiều (nhập hoặc xuất). |
| `NguonWorldBank` | `nap.py` | Lớp trừu tượng: tải và gộp các trang của một bảng World Bank; lớp con làm phẳng bản ghi. |
| `NguonQuocGia` | `nap.py` | Đọc danh mục quốc gia World Bank (vùng, nhóm thu nhập), bỏ nhóm tổng hợp. |
| `NguonDanSo` | `nap.py` | Đọc dân số theo nước và năm của World Bank. |
| `NguonBangMaComtrade` | `nap.py` | Tải và đọc một bảng mã nước của Comtrade. |
| `BoNguonDuLieu` | `nap.py` | Giữ sáu nguồn API theo tên, tải bù tệp còn thiếu và ghi `CACH_LAY_DU_LIEU.md`. |
| `NguonCsv` | `nap.py` | Đọc bảng sự kiện CSV. |
| `LichChinhSach` | `nap.py` | Cho biết tháng thuộc giai đoạn nào và sự kiện nào đang có hiệu lực. |
| `BoHopNhat` | `nap.py` | Ghép bảng Comtrade (nhập và xuất) với hai bảng mã nước và World Bank theo nước nhập khẩu. |
| `BuocGiuDongTong` | `lam_sach.py` | Đối chiếu các tổng rồi giữ mỗi giao dịch một dòng gộp, bỏ dòng chia nhỏ và dòng World. |
| `BuocChuyenKieu` | `lam_sach.py` | Chuẩn hóa kỳ, mã nước, khối lượng và số lượng sau bước giữ dòng gộp. |
| TODO: 6 lớp con của `BuocLamSach` | `lam_sach.py` | TODO: mỗi lớp một dòng. |
| `BoLamSach` | `lam_sach.py` | Chạy lần lượt các bước làm sạch trên bản sao của bảng. |
| `BaoCaoLamSach` | `lam_sach.py` | Tổng hợp bốn số đếm do các bước làm sạch ghi nhận. |
| `ThiTruongNhapKhau` | `phan_tich.py` | Giữ số liệu nhập gạo của một nước theo tháng và nguồn cung. |
| `NhomThiTruong` | `phan_tich.py` | Tính thị phần và phần giữ lại của một nhóm nước. |
| `CuongDoNhapKhau` | `phan_tich.py` | Tính cường độ nhập khẩu bình quân đầu người và chọn thị trường cường độ cao, thị phần thấp. |
| `PhanTichThiPhanGao` | `phan_tich.py` | Tổng hợp, phân rã, chia nhóm và trả lời câu hỏi phân tích. |
| `VeBieuDo` | `bieu_do.py` | Vẽ và lưu các biểu đồ PNG 150 dpi. |
| `CauHinh` | `cau_hinh.py` | Đọc và kiểm tra `cau_hinh.yaml`. |
| `DieuPhoi` | `chay.py` | Chạy từng giai đoạn, ghi tệp trung gian và `tom_tat.json`. |

Lớp ngoại lệ trong `lop_co_so.py` kế thừa `DoAnError`. Họ lỗi làm sạch gồm
`DuLieuKhongHopLeError` và bốn lỗi con `BangRongError`, `ThieuCotError`, `CotToanThieuError`,
`KhoaTrungError`. Các lỗi khác gồm `CauHinhError`, `CoMauQuaNhoError` và `NguonDuLieuError`
(với hai lớp con `ThieuKhoaApiError`, `TaiDuLieuError`).

---

## Quyết định làm sạch dữ liệu

Khi dùng `kiem_tra_cot()` trong một bước, truyền các cột cần có và chỉ thêm vào
`cot_can_gia_tri` những cột mà bước đó thực sự cần ít nhất một giá trị.

Mỗi bước có thể ghi số ô hoặc dòng đã xử lý. Ví dụ, bước lọc dòng gọi
`self.ghi_thong_ke(bang_ket_qua, ban_ghi_trung=so_dong_da_loai)`.
Gọi `thong_ke_lam_sach(truoc, sau)` trên DataFrame kết quả trước khi ghi CSV để giữ số đếm
của từng bước, kể cả khi bước ghép bảng làm thay đổi số dòng.

| Khuyết tật gặp phải | Cách xử lý | Lý do chọn cách đó |
| --- | --- | --- |
| Bảng rỗng, thiếu cột bắt buộc hoặc cột nhận diện giao dịch hay `primaryValue` toàn thiếu | Dừng và báo lỗi cấu trúc tương ứng | Bước sau cần nhận diện giao dịch và có giá trị để xử lý. Các cột như `netWgt` có thể toàn thiếu để bước hiệu chỉnh xử lý tiếp. |
| Bản ghi trùng do dòng chia nhỏ theo thủ tục hải quan, vận tải, nước gửi hàng (542.659 dòng, chỉ ở tệp nhập khẩu 1006) | `BuocGiuDongTong` giữ dòng gộp (`customsCode` = C00, `motCode` = 0, `partner2Code` = 0), bỏ dòng chia nhỏ | Các dòng chia nhỏ cộng lại bằng dòng gộp: 236.445/236.447 bộ khớp trong 1%, không bộ nào thiếu dòng gộp. Giữ cả hai mức thì giá trị gấp 2,40 lần |
| Bản ghi trùng do dòng đối tác World (`partnerCode` = 0, 18.662 dòng) | Đối chiếu rồi bỏ. Cả bước bỏ 561.321 dòng (`ban_ghi_trung`), còn 277.333 | Dòng World bằng tổng các đối tác: 18.660/18.662 bộ khớp trong 1%, không dòng nào thiếu đối tác. Giữ thì giá trị bị tính hai lần |
| Kỳ và mã nước cần đổi kiểu (ví dụ `202305` và mã `36`) | Đổi kỳ sang ngày đầu tháng, thêm `thang` kiểu tháng và chuẩn hóa mã nước báo cáo/đối tác thành chuỗi ba chữ số | V12 dùng được `period.dt.year` và mã ngắn giữ đúng số 0 đầu. Kỳ thiếu hoặc mã sai định dạng báo lỗi để tránh ghép sai tháng hoặc nước |
| Khối lượng bằng 0, mã đơn vị bằng −1 | Đổi về giá trị thiếu ở từng cột. Giữ USD, khối lượng dương và cờ ước tính để bước sau dùng | Có 89 dòng sau V10 vừa có mã đơn vị −1 vừa có kg dương. Mã đơn vị mô tả `qty`, nên bỏ luôn kg dương sẽ làm mất dữ liệu dùng được |
| `qty` và `netWgt` có thể lệch khi cùng đo bằng kg | Nếu cả hai dương và mã đơn vị bằng 8, gắn cờ khi độ lệch tuyệt đối vượt 10% của `netWgt`. Cờ thiếu khi chưa đủ dữ liệu để so | Trên 94.758 dòng nhập HS 1006 so được sau V10, ngưỡng 5%, 10% và 20% lần lượt gắn cờ 2.468, 2.286 và 2.000 dòng. Cờ dùng để rà soát, mọi dòng vẫn được giữ |
| Khối lượng ước tính SUV (`flag=6`), đặc biệt tại Philippines 2021–2023 | TODO | TODO |
| TODO | TODO | TODO |

V11 ghi hai bộ đếm vào thống kê làm sạch.

- `kieu_sai` đếm các ô có giá trị được đổi kiểu hoặc biểu diễn, kể cả số sai
  chuyển thành thiếu. Ví dụ, kỳ `202305` và hai mã nước dạng số nguyên đóng góp
  ba ô khi chuyển sang ngày đầu tháng và hai chuỗi ba chữ số.
- `gia_tri_thieu` đếm các ô `netWgt = 0` và `qtyUnitCode = -1` được chuyển
  thành thiếu. Mỗi ô thuộc hai trường hợp này chỉ được tính vào khóa này. Nếu
  cả hai giá trị xuất hiện trên cùng một dòng thì bộ đếm tăng hai. Nhật ký ghi
  số ô theo từng cột.

Hai bộ đếm của V11 chỉ xét các ô đã có giá trị trong bảng đầu vào. Bước lập
lưới tháng ghi số kỳ không có báo cáo vào cùng khóa `gia_tri_thieu`. Số liệu
trên slide lấy từ lần chạy chuỗi làm sạch của nhóm.
[Bảng mã đơn vị của UN Comtrade](https://comtradeplus.un.org/en/reference-tables?table=qtyunit).

Để tái lập kiểm tra ngưỡng trên dữ liệu của nhóm, chạy đoạn Python sau từ thư
mục gốc của kho, với `src/` trong `PYTHONPATH` và dữ liệu thô đã có trong `data/`.

```python
from thi_phan_gao import nap_du_lieu
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lam_sach import BuocChuyenKieu, BuocGiuDongTong

cau_hinh = CauHinh.tu_tep("cau_hinh.yaml")
bang_gop = BuocGiuDongTong.tu_cau_hinh(cau_hinh).ap_dung(nap_du_lieu("."))
nhap_hs_1006 = bang_gop.loc[bang_gop["flowCode"].eq("M") & bang_gop["cmdCode"].eq("1006")]
du_lieu = cau_hinh["du_lieu"]
for nguong in (0.05, 0.10, 0.20):
    buoc = BuocChuyenKieu(du_lieu["ma_don_vi_kg"], du_lieu["ma_don_vi_thieu"], nguong)
    co_lech = buoc.ap_dung(nhap_hs_1006)["co_lech_so_luong"]
    print(f"{nguong:.0%} {int(co_lech.sum()):,}/{int(co_lech.notna().sum()):,}")
```

---

## Kết quả chính

TODO: điền các con số trả lời câu hỏi, trùng với khóa `"ket_qua"` trong `ket_qua/tom_tat.json`.

| Chỉ tiêu | Giá trị |
| --- | --- |
| TODO | TODO |

---

## Môi trường

| Thành phần | Phiên bản |
| --- | --- |
| Python | TODO (vd. 3.12.x) |
| Hệ điều hành đã chạy thử | TODO (vd. Windows 11, macOS 15) |
| Thư viện | Xem `requirements.txt` (ghim bằng `pip freeze`) |
