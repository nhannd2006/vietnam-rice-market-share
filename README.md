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
| Bảng sự kiện | 22 mốc chính sách và sự kiện thị trường gạo từ 02/2022 đến 11/2026 (hạn chế xuất khẩu của Ấn Độ, chính sách nhập khẩu của Philippines, Indonesia, Malaysia), mỗi dòng có ngày, nước, loại sự kiện, mức xác minh và nguồn; nhóm tự biên soạn | CSV | `data/external/moc_su_kien.csv` |

| Nguồn | Địa chỉ | Ngày tải | Điều khoản sử dụng |
| --- | --- | --- | --- |
| UN Comtrade | API `https://comtradeapi.un.org/data/v1/get/C/M/HS` (cần khóa, trang chủ https://comtradeplus.un.org) | 01/12/2026 | Chỉ dùng nội bộ cho đồ án, ghi nguồn "Source: UN Comtrade" |
| UN Comtrade (bảng mã) | `https://comtradeapi.un.org/files/v1/app/reference/` | 01/12/2026 | Như UN Comtrade |
| World Bank | API `https://api.worldbank.org/v2` (chỉ số `SP.POP.TOTL` và danh mục `country`) | 01/12/2026 | Giấy phép CC BY 4.0 |
| Bảng sự kiện | Văn bản chính thức và báo chí; địa chỉ gốc của từng sự kiện ghi ở cột `nguon` của tệp | 05/12/2026 | Chỉ trích dẫn ngày và nội dung sự kiện, ghi nguồn theo từng dòng; nội dung gốc thuộc về trang nguồn |

Địa chỉ tải chính xác, kích thước và SHA-256 của từng tệp ghi ở `data/raw/CACH_LAY_DU_LIEU.md`.

---

## Cách chạy

Cần Python 3.13 và Git. Dữ liệu thô nằm sẵn trong kho (`data/raw/` và ba tệp của `data/external/`,
xem phần **Dữ liệu thô** ngay dưới), nên sau khi tải kho về chỉ cần cài thư viện rồi chạy lệnh dưới;
lệnh chạy toàn bộ không cần mạng và không cần khóa API. `pytest -q` chỉ dùng dữ liệu mẫu trong
`tests/du_lieu_mau/` nên không cần tệp nào trong `data/`.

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

**Dữ liệu thô:** `data/raw/` (183 tệp JSON của UN Comtrade và World Bank, khoảng 720 MB) và ba tệp `Reporters.json`, `partnerAreas.json`, `moc_su_kien.csv` của `data/external/` được đưa vào Git bằng `git add -f`. `.gitignore` vẫn loại `data/`, nên các tệp sinh ra trong `data/interim/` và `data/processed/` không vào kho. Khi đã đủ tệp, giai đoạn nạp chỉ đọc, không ghi gì vào `data/raw/`.

Hai tệp mẫu trong `data/external/mau_web/` chỉ notebook 0.0 dùng; chúng không nằm trong kho, notebook tự tải về bằng `gdown` khi chạy.

Muốn tải lại dữ liệu thô từ đầu (xóa tệp trong `data/raw/` trước): đặt khóa API của UN Comtrade vào biến môi trường `COMTRADE_KEY` (nhiều khóa cách nhau bằng dấu phẩy) rồi chạy giai đoạn nạp. Tệp đã có thì không tải lại. Các nước có thể sửa số liệu trên Comtrade sau ngày tải, nên tệp tải lại có thể khác SHA-256 đã ghi.

```powershell
$env:COMTRADE_KEY = "khoa1,khoa2"      # PowerShell
python chay.py --giai-doan nap
```

```bash
export COMTRADE_KEY="khoa1,khoa2"      # macOS / Linux / Git Bash
python chay.py --giai-doan nap
```

Địa chỉ tải, kích thước và SHA-256 từng tệp ghi ở `data/raw/CACH_LAY_DU_LIEU.md`.

Bảng sự kiện `data/external/moc_su_kien.csv` do nhóm biên soạn.

Giai đoạn nạp ghép các nguồn thành một bảng chưa làm sạch và ghi vào `data/interim/gao_hop_nhat.csv`; ý nghĩa các cột ghi ở `tai_lieu/tu_dien_du_lieu.md`.

---

## Cấu trúc thư mục

```
vietnam-rice-market-share/
|-- README.md
|-- PHAN_CONG.md
|-- requirements.txt
|-- pyproject.toml    # cấu hình pytest và ruff
|-- cau_hinh.yaml
|-- chay.py
|-- .gitignore
|-- data/
|   |-- raw/          # dữ liệu gốc, chỉ đọc; CACH_LAY_DU_LIEU.md ghi địa chỉ và SHA-256
|   |-- external/     # hai bảng mã Comtrade và moc_su_kien.csv
|   |-- interim/      # gao_hop_nhat.csv, sinh ra ở giai đoạn nap
|   `-- processed/    # gao_sach.csv và thong_ke_lam_sach.json, sinh ra ở giai đoạn lam-sach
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
|   |-- 0.0-thu-thap-du-lieu.ipynb
|   |-- 1.0-khao-sat-ban-dau.ipynb
|   |-- 2.0-kham-pha-thi-truong.ipynb
|   |-- 3.0-can-cu-cac-quyet-dinh.ipynb
|   |-- 4.0-khoi-luong-uoc-tinh.ipynb
|   |-- 5.0-do-nhay.ipynb
|   |-- 6.0-kiem-dinh.ipynb
|   |-- 7.0-doi-chieu.ipynb
|   |-- 8.0-du-bao-2026.ipynb
|   `-- 9.0-phan-cum.ipynb
|-- ket_qua/
|   |-- hinh/         # 5 hình PNG 150 dpi
|   |-- bang/         # 8 bảng CSV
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
| `KiemDauVaoMixin` | `lam_sach.py` | Mixin kiểm bảng đầu vào không rỗng, đủ cột bắt buộc và chuẩn hóa cờ đúng/sai cho ba bước dưới. |
| `BuocChuanHoaDanhMuc` | `lam_sach.py` | Gộp đối tác vùng hoặc thiếu mã ISO3 vào `NGUON_KHAC` và ghi cơ sở giá CIF/FOB. |
| `BuocGhepNguonPhu` | `lam_sach.py` | Giữ dòng nhập HS 1006 làm gốc, ghép thêm cột của nhập HS 100630 và xuất HS 1006 theo tháng và cặp nước. |
| `BuocHieuChinhKhoiLuong` | `lam_sach.py` | Chọn khối lượng dùng được theo thứ tự khai thật phía nhập, quy đổi từ phía xuất, để thiếu; gắn cờ đơn giá ngoại lai Tukey. |
| `BuocLapLuoiThang` | `lam_sach.py` | Thêm dòng trống cho tháng không báo cáo, đo tỷ lệ tháng báo cáo, loại nước xuất khẩu chính và chọn nước vào mẫu. |
| `_BuocChuanHoaDanhMucCoThongKe` | `lam_sach.py` | Lớp nội bộ của `BoLamSach`: chạy `BuocChuanHoaDanhMuc` và đếm số dòng đổi nguồn cung cho khóa `danh_muc_chuan_hoa`. |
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

Chạy `python chay.py --giai-doan lam-sach` sau giai đoạn nạp. Lệnh đọc
`data/interim/gao_hop_nhat.csv`, chạy sáu bước theo thứ tự dưới đây và ghi
`data/processed/gao_sach.csv`. Khi dùng `--cau-hinh`, lệnh lấy cả đường dẫn và tham số
làm sạch từ tệp YAML đã chọn. Tệp cấu hình, nhật ký, CSV đầu vào và CSV đầu ra phải
riêng biệt. Lệnh kiểm tra các đường dẫn này trước khi mở nhật ký.

Lệnh gọi `thong_ke_lam_sach(truoc, sau)` trên DataFrame còn trong bộ nhớ, ghi bốn bộ đếm
vào nhật ký và vào `data/processed/thong_ke_lam_sach.json` cùng số dòng thô và số dòng sạch.
Giai đoạn phân tích đọc tệp này để điền các khóa `so_dong_tho`, `so_dong_sach` và
`thong_ke_lam_sach` của `tom_tat.json`, vì CSV chỉ lưu các cột dữ liệu và đọc lại CSV sẽ mất
các bộ đếm.

| Khuyết tật gặp phải | Cách xử lý | Lý do chọn cách đó |
| --- | --- | --- |
| Bảng rỗng, thiếu hoặc trùng tên cột, cột nhận diện giao dịch hay `primaryValue` toàn thiếu | Dừng và báo lỗi cấu trúc tương ứng. CLI kiểm cả tiêu đề CSV trước khi pandas đổi tên cột trùng. | Bước sau cần nhận diện giao dịch và đọc đúng cột USD. Các cột như `netWgt` có thể toàn thiếu để bước hiệu chỉnh xử lý tiếp. |
| Ô có dữ liệu trong `primaryValue` không đọc được thành số hữu hạn | Dừng trước bước giữ dòng tổng và báo tên cột cùng số ô lỗi | Các phép cộng và đối chiếu trị giá USD cần số hợp lệ. Dừng sớm để tránh bỏ sót trị giá giao dịch. |
| Kiểu số nullable của pandas trong `primaryValue` | `BoLamSach` chuyển sang kiểu số NumPy trên bản sao trước khi tính đơn giá. Giữ USD hợp lệ và giữ trống đơn giá khi thiếu kg. | Các bước đối chiếu và tính giá dùng được cùng cách biểu diễn giá trị thiếu. |
| Mã nước hoặc mã vận tải được đọc dưới dạng chuỗi chữ số | `BoLamSach` đọc `reporterCode`, `partnerCode`, `partner2Code` và `motCode` thành số trước khi giữ dòng tổng. `BuocChuyenKieu` tiếp tục đưa mã nước về chuỗi ba chữ số. | `BuocGiuDongTong` nhận đúng mã tổng và mã World ở cả hai kiểu đầu vào, tránh tính lặp trị giá nhập khẩu. |
| Bản ghi trùng do dòng chia nhỏ theo thủ tục hải quan, vận tải, nước gửi hàng (542.659 dòng, chỉ ở tệp nhập khẩu 1006) | `BuocGiuDongTong` giữ dòng gộp (`customsCode` = C00, `motCode` = 0, `partner2Code` = 0), bỏ dòng chia nhỏ | Các dòng chia nhỏ cộng lại bằng dòng gộp: 236.445/236.447 bộ khớp trong 1%, không bộ nào thiếu dòng gộp. Giữ cả hai mức thì giá trị gấp 2,40 lần |
| Bản ghi trùng do dòng đối tác World (`partnerCode` = 0, 18.662 dòng) | Đối chiếu rồi bỏ. Cả bước bỏ 561.321 dòng (`ban_ghi_trung`), còn 277.333 | Dòng World bằng tổng các đối tác: 18.660/18.662 bộ khớp trong 1%, không dòng nào thiếu đối tác. Giữ thì giá trị bị tính hai lần |
| Kỳ và mã nước cần đổi kiểu (ví dụ `202305` và mã `36`) | Đổi kỳ sang ngày đầu tháng, thêm `thang` kiểu tháng và chuẩn hóa mã nước báo cáo/đối tác thành chuỗi ba chữ số | Các bước sau dùng được `period.dt.year` và mã ngắn giữ đúng số 0 đầu. Kỳ thiếu hoặc mã sai định dạng báo lỗi để tránh ghép sai tháng hoặc nước |
| Khối lượng bằng 0, mã đơn vị bằng −1 | Đổi về giá trị thiếu ở từng cột. Giữ USD, khối lượng dương và cờ ước tính để bước sau dùng | Có 89 dòng sau bước giữ dòng gộp vừa có mã đơn vị −1 vừa có kg dương. Mã đơn vị mô tả `qty`, nên bỏ luôn kg dương sẽ làm mất dữ liệu dùng được |
| `qty` và `netWgt` có thể lệch khi cùng đo bằng kg | Nếu cả hai dương và mã đơn vị bằng 8, gắn cờ khi độ lệch tuyệt đối vượt 10% của `netWgt`. Cờ thiếu khi chưa đủ dữ liệu để so | Trên 94.758 dòng nhập HS 1006 so được sau bước giữ dòng gộp, ngưỡng 5%, 10% và 20% lần lượt gắn cờ 2.468, 2.286 và 2.000 dòng. Cờ dùng để rà soát, mọi dòng vẫn được giữ |
| Mã đối tác vùng hoặc đối tác thiếu ISO3, cơ sở giá CIF/FOB khác nhau | `BuocChuanHoaDanhMuc` gộp các dòng nhập tương ứng vào `NGUON_KHAC` và ghi cơ sở giá. `danh_muc_chuan_hoa` đếm số dòng nhập đổi nguồn ở cả hai mã HS trước khi ghép. | Giữ giá trị của các nguồn này trong tổng nhập và biết giá gốc dựa trên CIF hay FOB. |
| Dữ liệu nhập HS 1006, nhập HS 100630 và xuất HS 1006 nằm trên các dòng riêng | `BuocGhepNguonPhu` lấy nhập HS 1006 làm gốc, ghép hai bảng phụ theo tháng và cặp nước. Giao dịch HS 1006 không có dòng HS 100630 tương ứng nhận giá trị HS 100630 bằng 0. | Giữ một dòng cho mỗi giao dịch HS 1006 và tránh cộng trùng mã con vào tổng giá trị nhập. |
| Khối lượng ước tính hoặc thiếu, đơn giá bất thường | `BuocHieuChinhKhoiLuong` ưu tiên kg dương do nước nhập khai thật. Nếu thiếu nguồn này thì dùng USD nhập nhân hệ số kg/USD khai thật phía xuất theo cặp nước và năm. Khi thiếu cả hai nguồn, giữ kg hiệu chỉnh là thiếu. Gắn cờ đơn giá bằng hàng rào Tukey trên logarit. | Giữ giá trị USD phục vụ tính thị phần và truy được nguồn khối lượng dùng để tính đơn giá. |
| Nước nhập không báo cáo một số tháng hoặc là nước xuất khẩu chính | `BuocLapLuoiThang` thêm một dòng để trống số giao dịch cho mỗi tháng không báo cáo. Mẫu chính yêu cầu báo cáo ít nhất 80% số tháng ở từng giai đoạn và áp dụng tiêu chí nước xuất khẩu chính trong cấu hình. | Phân biệt tháng thiếu báo cáo với giao dịch có giá trị 0 và giữ mẫu nước nhất quán giữa các giai đoạn. |

`BuocChuyenKieu` ghi hai bộ đếm vào thống kê làm sạch.

- `kieu_sai` đếm các ô có giá trị được đổi kiểu hoặc biểu diễn, kể cả số sai
  chuyển thành thiếu. Ví dụ, kỳ `202305` và hai mã nước dạng số nguyên đóng góp
  ba ô khi chuyển sang ngày đầu tháng và hai chuỗi ba chữ số.
- `gia_tri_thieu` đếm các ô `netWgt = 0` và `qtyUnitCode = -1` được chuyển
  thành thiếu. Mỗi ô thuộc hai trường hợp này chỉ được tính vào khóa này. Nếu
  cả hai giá trị xuất hiện trên cùng một dòng thì bộ đếm tăng hai. Nhật ký ghi
  số ô theo từng cột.

Hai bộ đếm của `BuocChuyenKieu` chỉ xét các ô đã có giá trị trong bảng đầu vào. Bước lập
lưới tháng ghi số dòng tháng không có báo cáo vào cùng khóa `gia_tri_thieu`.
Định nghĩa của cả bốn bộ đếm và ý nghĩa các cột có trong `tai_lieu/tu_dien_du_lieu.md`.
Mã đơn vị 8 (kg) và −1 (không ghi đơn vị) lấy theo
[bảng mã đơn vị của UN Comtrade](https://comtradeplus.un.org/en/reference-tables?table=qtyunit).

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

Các con số dưới đây lấy từ khóa `"ket_qua"` của `ket_qua/tom_tat.json`, làm tròn hai chữ số thập
phân. Mỗi khóa trong `"ket_qua"` là một con số hoặc một chuỗi; bảng đầy đủ theo nhóm và theo nước
nằm ở `ket_qua/bang/`. Thị phần tính bằng % trị giá nhập khẩu gạo (HS 1006) của 76 nước trong mẫu;
giai đoạn trước là 01/2021–06/2023, trong là 08/2023–09/2024, sau là 11/2024–12/2025.
Tháng 07/2023 và 10/2024 là tháng chuyển tiếp nên không thuộc giai đoạn nào.

**Câu hỏi 1: biến động và mức giữ lại thị phần**

| Chỉ tiêu | Khóa trong `ket_qua` | Giá trị |
| --- | --- | --- |
| Số nước trong mẫu | `so_nuoc_trong_mau` | 76 |
| Thị phần Việt Nam trước / trong / sau (%) | `thi_phan_chung_truoc`, `_trong`, `_sau` | 14,89 / 18,60 / 16,03 |
| Mức tăng trong lệnh cấm (điểm %) | `muc_tang_trong_lenh_cam_diem` | 3,71 |
| Phân rã mức tăng trong lệnh cấm: cơ cấu / trong từng nước / tương tác (điểm %) | `phan_ra_trong_lenh_cam_co_cau_diem`, `_trong_tung_nuoc_diem`, `_tuong_tac_diem` | 3,91 / −0,05 / −0,15 |
| Phân rã mức chênh sau so với trước: cơ cấu / trong từng nước / tương tác / tổng (điểm %) | `phan_ra_sau_noi_long_co_cau_diem`, `_trong_tung_nuoc_diem`, `_tuong_tac_diem`, `_tong_diem` | 2,29 / −0,17 / −0,41 / 1,71 |
| Phần giữ lại đến 12/2025 | `phan_giu_lai_den_12_2025_ty_le`, `_diem` | 30,83% (1,14 điểm %) |
| Phần giữ lại đến 08/2025, trước khi Philippines ngừng nhập | `phan_giu_lai_den_08_2025_ty_le`, `_diem` | 75,92% (2,81 điểm %) |
| Thị phần khi bỏ Philippines, trước / trong / sau (%) | `thi_phan_bo_philippines_truoc`, `_trong`, `_sau` | 7,54 / 11,31 / 7,60 |
| Thị phần khi bỏ Indonesia, Philippines, Malaysia, trước / trong / sau (%) | `thi_phan_bo_ba_thi_truong_truoc`, `_trong`, `_sau` | 5,48 / 4,96 / 5,71 |
| Số nước phụ thuộc nhiều vào gạo trắng Ấn Độ (ngưỡng basmati 800 USD/tấn, phụ thuộc từ 10%) | `so_nuoc_phu_thuoc_nhieu` (ngưỡng: `nguong_basmati_usd_tan`, `nguong_phu_thuoc`) | 11 |
| Nhóm phụ thuộc nhiều: thị phần trước / trong / sau (%), mức tăng trong lệnh cấm | `phu_thuoc_nhieu_thi_phan_truoc`, `_trong`, `_sau`; `phu_thuoc_nhieu_trong_tru_truoc_diem` | 12,61 / 18,21 / 13,72; +5,60 điểm % |
| Nhóm phụ thuộc ít (65 nước): thị phần trước / trong / sau (%), mức tăng trong lệnh cấm | `phu_thuoc_it_so_nuoc`; `phu_thuoc_it_thi_phan_truoc`, `_trong`, `_sau`; `phu_thuoc_it_trong_tru_truoc_diem` | 15,34 / 18,67 / 16,49; +3,33 điểm % |
| Nhóm phụ thuộc nhiều khi bỏ ba thị trường truyền thống (10 nước): mức tăng trong lệnh cấm | `phu_thuoc_nhieu_bo_ba_thi_truong_so_nuoc`, `phu_thuoc_nhieu_bo_ba_thi_truong_trong_tru_truoc_diem` | +2,42 điểm % |
| Mức tăng trong lệnh cấm theo nhóm thu nhập: thấp và trung bình thấp (8 nước) / trung bình cao (24) / cao (44) | `thu_nhap_<nhóm>_so_nuoc`, `thu_nhap_<nhóm>_trong_tru_truoc_diem` | −2,70 / +0,21 / +0,12 điểm % |

Hai số 1,71 (tổng phân rã sau so với trước) và 1,14 (phần giữ lại đến 12/2025) cùng so thị phần
giai đoạn sau với giai đoạn trước nhưng tính theo hai cách. Phép phân rã (`b3_phan_ra_muc_tang.csv`,
hình h2) lấy trị giá nhập bình quân mỗi tháng có báo cáo của từng nước rồi mới cộng các nước. Phần
giữ lại (`b6_phan_giu_lai.csv`, hình h4) cộng mọi giá trị quan sát được, giống hiệu
`thi_phan_chung_sau` − `thi_phan_chung_truoc` (16,03 − 14,89 = 1,14). Hai cách chỉ khác nhau khi
có nước thiếu tháng báo cáo. Philippines không
báo cáo tháng 10/2025; theo cách bình quân, tháng thiếu này không làm giảm trọng số của Philippines,
nước mua phần lớn gạo từ Việt Nam, nên thị phần giai đoạn sau là 16,60% thay vì 16,03%. Ở mức tăng
trong lệnh cấm, hai cách cùng cho 3,71. Nhóm dùng 1,14 điểm % khi nêu phần giữ lại; notebook 5.0
mục 3.2 so sánh chi tiết hai cách.

**Câu hỏi 2: dư địa ngoài ba thị trường truyền thống**

Năm xét là 2024. Có 37 nước đủ điều kiện (nhập từ 100 triệu USD, báo cáo từ 11 tháng, khóa
`so_nuoc_du_dieu_kien_cuong_do`). Danh sách này chọn riêng theo năm 2024, 29 trong 37 nước thuộc mẫu
76 nước. Ngưỡng cường độ cao là 11,34 USD/người (phân vị 66,7%, khóa
`nguong_cuong_do_usd_moi_nguoi`).
Mười thị trường có cường độ cao và thị phần gạo Việt Nam giai đoạn sau dưới 5% (khóa
`so_thi_truong_tiem_nang` và `thi_truong_tiem_nang`). Cường độ, thị phần giai đoạn sau và giá trị
nhập của từng nước lấy từ các khóa `tiem_nang_<mã nước>_usd_moi_nguoi`, `_thi_phan_sau`,
`_nhap_trieu_usd`; điểm trung chuyển lấy từ khóa
`thi_truong_tiem_nang_trung_chuyen`, nhóm thu nhập lấy từ `b8_cuong_do_nhap_khau.csv`:

| Nước | Nhóm thu nhập | Cường độ (USD/người) | Thị phần Việt Nam giai đoạn sau (%) | Ghi chú |
| --- | --- | --- | --- | --- |
| Kuwait | Cao | 61,52 | 0,84 | |
| Oman | Cao | 57,51 | 0,63 | |
| Saudi Arabia | Cao | 57,01 | 1,58 | Nhập 2.013 triệu USD, lớn nhất nhóm |
| Bỉ | Cao | 32,61 | 0,07 | Điểm trung chuyển |
| Hà Lan | Cao | 25,18 | 1,84 | Điểm trung chuyển |
| Palestine | Trung bình thấp | 19,00 | 0,65 | |
| Bồ Đào Nha | Cao | 16,02 | 0,60 | |
| Israel | Cao | 15,90 | 3,95 | |
| Cộng hòa Dominica | Trung bình cao | 15,09 | 0,47 | |
| Zimbabwe | Trung bình thấp | 11,45 | 0,00 | |

Ở giai đoạn sau, Kuwait và Palestine chỉ báo cáo 2 trong 14 tháng, Zimbabwe 3 tháng, Oman 7 tháng
(cột `ty_le_thang_sau` của `b1_muc_do_bao_cao.csv`).

---

## Môi trường

| Thành phần | Phiên bản |
| --- | --- |
| Python | 3.13.15 (khóa `phien_ban_python` trong `tom_tat.json`) |
| Hệ điều hành đã chạy thử | Windows 11 |
| Thư viện | Xem `requirements.txt` (ghim bằng `pip freeze`) |
