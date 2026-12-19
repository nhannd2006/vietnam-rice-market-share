# Thị phần gạo Việt Nam khi Ấn Độ hạn chế xuất khẩu gạo trắng giai đoạn 2021 - 2025

> **Đồ án cuối kỳ môn MTH10605 – Python cho Khoa học Dữ liệu**  
> Trường Đại học Khoa học Tự nhiên, Đại học Quốc gia TP. Hồ Chí Minh (ĐH KHTN, ĐHQG-HCM)  
> Thành viên và số commit: xem [PHAN_CONG.md](PHAN_CONG.md).

Dự án xây dựng một chương trình Python hoàn chỉnh, tổ chức theo lập trình hướng đối tượng (OOP) và **tái lập được hoàn toàn** nhằm phân tích mô tả diễn biến thị phần gạo Việt Nam trong tổng kim ngạch nhập khẩu gạo của các quốc gia báo cáo giai đoạn **2021–2025** — đặt trong bối cảnh **trước, trong và sau lệnh hạn chế xuất khẩu gạo của Ấn Độ**. Mọi tham số đường dẫn, ngưỡng và mốc giai đoạn nằm trong `cau_hinh.yaml`; chương trình chạy bằng một lệnh duy nhất qua `chay.py`.

---

## Cau hoi phan tich

1. **Biến động & mức độ giữ lại thị phần:**  
   Trong giai đoạn Ấn Độ hạn chế xuất khẩu gạo trắng (07/2023 – 09/2024), thị phần gạo Việt Nam trong nhập khẩu của các nước báo cáo thay đổi bao nhiêu, tập trung ở nhóm nước nào (xét theo mức thu nhập và mức độ phụ thuộc vào gạo Ấn Độ), và giữ lại được bao nhiêu sau khi lệnh hạn chế được nới lỏng (có xét đến hiệu ứng cơ cấu vs. nội tại và độ nhạy)?

2. **Dư địa mở rộng thị trường ngoài nhóm truyền thống:**  
   Ngoài 3 thị trường truyền thống (**Indonesia, Philippines, Malaysia**), những quốc gia và nhóm thu nhập nào có cường độ nhập khẩu gạo bình quân đầu người (**USD/người**) cao nhưng thị phần gạo Việt Nam vẫn còn thấp?

---

## Nguon du lieu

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

## Cach chay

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

## Cau truc thu muc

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

## Danh sach lop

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

Sau bước nạp, chạy `python chay.py --giai-doan lam-sach` để chuyển
`data/interim/gao_hop_nhat.csv` thành `data/processed/gao_sach.csv`.
Tùy chọn `--cau-hinh` cho phép chọn tệp YAML chứa đường dẫn và tham số làm sạch.
Trước khi mở nhật ký, chương trình kiểm tra để các tệp cấu hình, nhật ký,
CSV đầu vào và CSV đầu ra có đường dẫn riêng.

`thong_ke_lam_sach(truoc, sau)` lấy bốn số đếm khi bảng còn ở trong bộ nhớ vì CSV
không lưu `DataFrame.attrs`. Trên nhánh này, lệnh ghi các số đếm vào nhật ký.

| Vấn đề | Cách xử lý | Lý do |
| --- | --- | --- |
| Bảng rỗng, thiếu cột, trùng tên cột hoặc cột nhận diện hay `primaryValue` toàn thiếu | Dừng và báo lỗi. Kiểm tra tiêu đề CSV trước khi pandas tự đổi tên cột trùng. | Cần nhận diện đúng giao dịch và cột USD. Riêng `netWgt` có thể toàn thiếu vì vẫn còn bước hiệu chỉnh. |
| `primaryValue` chứa dữ liệu không phải số hữu hạn | Báo tên cột và số ô lỗi trước khi giữ dòng tổng. | Bỏ qua ô lỗi có thể làm giảm tổng USD. |
| `primaryValue` dùng kiểu số của pandas cho phép giá trị thiếu | `BoLamSach` chuyển sang số NumPy trên bản sao. Nếu thiếu kg, giữ USD và để trống đơn giá. | Các bước đối chiếu và tính giá cần cùng cách biểu diễn ô trống. |
| Mã đọc dưới dạng chuỗi | Đọc `reporterCode`, `partnerCode`, `partner2Code` và `motCode` thành số, từ chối mã có phần lẻ. | Nhận đúng mã tổng và mã World trước khi chuẩn hóa mã nước, tránh tính lặp. |
| 542.659 dòng chia nhỏ theo hải quan, vận tải hoặc nước gửi hàng trong nhập khẩu HS 1006 | `BuocGiuDongTong` giữ dòng gộp có `customsCode = C00`, `motCode = 0` và `partner2Code = 0`. | Cả 236.447 bộ đều có dòng gộp, 236.445 bộ khớp trong 1%. Giữ cả hai mức làm trị giá tăng lên 2,40 lần. |
| 18.662 dòng World (`partnerCode = 0`) | Đối chiếu với tổng theo đối tác rồi bỏ World. | Cả 18.662 bộ đều có đối tác, 18.660 bộ khớp trong 1%. Giữ World sẽ tính trùng trị giá. |
| Kỳ và mã nước khác định dạng | `BuocChuyenKieu` đổi `202305` thành ngày đầu tháng, tạo `thang` và đưa mã `36` về `036`. Báo lỗi nếu kỳ thiếu hoặc mã sai định dạng. | Tránh ghép sai nước hoặc tháng, giữ số 0 đầu và cho phép lấy năm bằng `period.dt.year`. |
| `netWgt = 0` hoặc `qtyUnitCode = -1` | Chỉ đổi ô tương ứng thành thiếu. Giữ USD, kg dương và cờ ước tính. | Mã đơn vị mô tả `qty`. Sau khi giữ dòng tổng, 89 dòng có mã −1 vẫn có kg dương. |
| `qty` khác `netWgt` | Khi cả hai dương và mã đơn vị là 8 (kg), gắn cờ nếu chênh lệch tuyệt đối vượt 10% của `netWgt`. Thiếu căn cứ thì để cờ trống. | Trong 94.758 dòng nhập HS 1006 so được, ngưỡng 5%, 10%, 20% lần lượt gắn cờ 2.468, 2.286, 2.000 dòng. Cờ chỉ phục vụ rà soát. |
| Đối tác là vùng hoặc thiếu ISO3, cơ sở giá khác nhau | `BuocChuanHoaDanhMuc` gộp các đối tác này vào `NGUON_KHAC` và ghi cơ sở giá CIF/FOB. | Giữ đủ tổng nhập và truy được cơ sở tính giá. |
| Nhập HS 1006, nhập HS 100630 và xuất HS 1006 nằm ở các dòng riêng | `BuocGhepNguonPhu` ghép hai nguồn phụ vào nhập HS 1006 theo tháng và cặp nước. Nếu giao dịch thiếu dòng HS 100630 thì giá trị mã con bằng 0. | Mỗi giao dịch gốc chỉ còn một dòng, tránh cộng mã con hai lần. |
| Kg thiếu hoặc ước tính, đơn giá bất thường | `BuocHieuChinhKhoiLuong` ưu tiên kg thực khai bên nhập, sau đó dùng USD nhập nhân hệ số kg/USD thực khai bên xuất theo cặp nước và năm. Thiếu cả hai thì để trống. Dùng hàng rào Tukey trên logarit để gắn cờ đơn giá. | Giữ USD để tính thị phần và truy được nguồn kg dùng tính giá. |
| Thiếu tháng báo cáo hoặc nước nhập là nước xuất khẩu chính | `BuocLapLuoiThang` thêm dòng trống cho tháng thiếu. Mẫu yêu cầu báo cáo ít nhất 80% số tháng trong từng giai đoạn và loại nước xuất khẩu chính theo cấu hình. | Phân biệt tháng vắng báo cáo với giao dịch bằng 0, giữ cùng mẫu qua các giai đoạn. |

### Đối chiếu kết quả trên dữ liệu 2021–2025

| Khóa thống kê | Kết quả | Cách tính |
| --- | ---: | --- |
| `ban_ghi_trung` | 561.321 dòng | 542.659 dòng chia nhỏ + 18.662 dòng World |
| `kieu_sai` | 831.999 ô | 277.333 dòng × 3 ô đổi cách biểu diễn (kỳ và hai mã nước) |
| `gia_tri_thieu` | 3.353 | 394 ô `netWgt = 0` + 1.252 ô `qtyUnitCode = -1` + 1.707 dòng tháng thiếu |
| `danh_muc_chuan_hoa` | 3.688 dòng | Gộp nguồn cung trước khi ghép mã HS, gồm 1.952 dòng nhập HS 1006 và 1.736 dòng nhập HS 100630 |

Sau khi bỏ 561.321 dòng, bảng giảm từ 838.654 xuống 277.333 dòng. Ghép hai nguồn phụ
thành cột còn 95.413 giao dịch. Thêm 1.707 dòng tháng thiếu đưa tổng lên **97.120 dòng**.
Vì vậy, mức giảm ròng 741.534 dòng bao gồm cả việc đổi cách tổ chức bảng.

Bước chuyển kiểu chỉ đếm ô ban đầu có dữ liệu. Nếu cùng một dòng có kg bằng 0 và mã
đơn vị −1, cả hai ô đều tính vào `gia_tri_thieu` và được loại khỏi `kieu_sai`.
Các giá trị sai khác chuyển thành thiếu được tính vào `kieu_sai`.
Xem [từ điển dữ liệu](tai_lieu/tu_dien_du_lieu.md) và
[bảng mã đơn vị UN Comtrade](https://comtradeplus.un.org/en/reference-tables?table=qtyunit).

Để kiểm tra các ngưỡng chênh lệch, chạy đoạn sau từ thư mục gốc với `src/` trong
`PYTHONPATH` và dữ liệu thô trong `data/`.

```python
from thi_phan_gao import nap_du_lieu
from thi_phan_gao.cau_hinh import CauHinh
from thi_phan_gao.lam_sach import BuocChuyenKieu, BuocGiuDongTong

cau_hinh = CauHinh.tu_tep("cau_hinh.yaml")
bang_gop = BuocGiuDongTong.tu_cau_hinh(cau_hinh).ap_dung(nap_du_lieu("."))
la_nhap = bang_gop["flowCode"] == "M"
la_gao = bang_gop["cmdCode"] == "1006"
nhap_hs_1006 = bang_gop.loc[la_nhap & la_gao]
du_lieu = cau_hinh["du_lieu"]
for nguong in (0.05, 0.10, 0.20):
    buoc = BuocChuyenKieu(du_lieu["ma_don_vi_kg"], du_lieu["ma_don_vi_thieu"], nguong)
    co_lech = buoc.ap_dung(nhap_hs_1006)["co_lech_so_luong"]
    print(f"{nguong:.0%} {int(co_lech.sum()):,}/{int(co_lech.notna().sum()):,}")
```

---

## Ket qua chinh

TODO: điền các con số trả lời câu hỏi, trùng với khóa `"ket_qua"` trong `ket_qua/tom_tat.json`.

| Chỉ tiêu | Giá trị |
| --- | --- |
| TODO | TODO |

---

## Moi truong

| Thành phần | Phiên bản |
| --- | --- |
| Python | TODO (vd. 3.12.x) |
| Hệ điều hành đã chạy thử | TODO (vd. Windows 11, macOS 15) |
| Thư viện | Xem `requirements.txt` (ghim bằng `pip freeze`) |
