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
| UN Comtrade | Thương mại gạo theo mã **HS 1006** và **HS 100630** | JSON | `data/raw/un_comtrade/` |
| World Bank | **Dân số**, **nhóm thu nhập** và **khu vực** của các quốc gia | JSON | `data/raw/world_bank/` |
| UN Comtrade (bảng mã) | TODO: mô tả hai bảng mã nước | JSON | `data/external/` |
| Bảng sự kiện | TODO: mô tả mốc chính sách | CSV | `data/external/` |

TODO: ghi đường link, ngày tải, điều khoản sử dụng của từng nguồn.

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
| `NguonDuLieu` | `lop_co_so.py` | Giao diện chung: mỗi nguồn trả về một DataFrame bằng `nap()`. |
| `NguonApi` | `lop_co_so.py` | Tải các tệp còn thiếu vào `data/raw/`, có thử lại, rồi để lớp con đọc. |
| `BoKhoaApi` | `lop_co_so.py` | Giữ các khóa API, bỏ khóa bị máy chủ từ chối. |
| `BuocLamSach` | `lop_co_so.py` | Giao diện chung cho một bước làm sạch qua `ap_dung()`. |
| `NguonComtrade` | `nap.py` | Đọc các tệp JSON Comtrade theo danh sách thư mục trong cấu hình, mỗi phía nhập/xuất một lần. |
| `NguonWorldBank` | `nap.py` | Tải theo trang và đọc danh mục quốc gia, dân số. |
| `NguonBangMaComtrade` | `nap.py` | Đọc hai bảng mã nước của Comtrade. |
| `NguonCsv` | `nap.py` | Đọc bảng sự kiện CSV. |
| `LichChinhSach` | `nap.py` | Cho biết tháng thuộc giai đoạn nào và sự kiện nào đang có hiệu lực. |
| `BoHopNhat` | `nap.py` | Ghép bảng Comtrade với bảng mã, World Bank và lịch chính sách theo nước nhập khẩu. |
| TODO: 6 lớp con của `BuocLamSach` | `lam_sach.py` | TODO: mỗi lớp một dòng. |
| `BoLamSach` | `lam_sach.py` | Chạy lần lượt các bước làm sạch trên bản sao của bảng. |
| `BaoCaoLamSach` | `lam_sach.py` | So bảng trước và sau làm sạch, xuất đúng bốn khóa thống kê. |
| `ThiTruongNhapKhau` | `phan_tich.py` | Giữ số liệu nhập gạo của một nước theo tháng và nguồn cung. |
| `NhomThiTruong` | `phan_tich.py` | Tính thị phần và phần giữ lại của một nhóm nước. |
| `CuongDoNhapKhau` | `phan_tich.py` | Tính cường độ nhập khẩu bình quân đầu người và chọn thị trường cường độ cao, thị phần thấp. |
| `PhanTichThiPhanGao` | `phan_tich.py` | Tổng hợp, phân rã, chia nhóm và trả lời câu hỏi phân tích. |
| `VeBieuDo` | `bieu_do.py` | Vẽ và lưu các biểu đồ PNG 150 dpi. |
| `CauHinh` | `cau_hinh.py` | Đọc và kiểm tra `cau_hinh.yaml`. |
| `DieuPhoi` | `chay.py` | Chạy từng giai đoạn, ghi tệp trung gian và `tom_tat.json`. |

Lớp ngoại lệ (kế thừa `DoAnError`, trong `lop_co_so.py`): `CauHinhError`, `CoMauQuaNhoError`, TODO.

---

## Quyết định làm sạch dữ liệu

| Khuyết tật gặp phải | Cách xử lý | Lý do chọn cách đó |
| --- | --- | --- |
| Phân rã bản ghi (record breakdown): một giao dịch xuất hiện ở nhiều dòng chi tiết | Chỉ giữ dòng tổng hợp `partner2Code=0`, `customsCode=C00`, `motCode=0` | Tránh tính trùng giao dịch |
| Khối lượng ước tính SUV (`flag=6`), đặc biệt tại Philippines 2021–2023 | TODO | TODO |
| TODO | TODO | TODO |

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
