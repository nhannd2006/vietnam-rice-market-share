# Từ điển dữ liệu

## Bảng hợp nhất `data/interim/gao_hop_nhat.csv`

Giai đoạn nạp (`python chay.py --giai-doan nap`) ghi bảng này: 838.654 dòng, 60 cột. Mỗi dòng là một bản ghi UN Comtrade của mã HS 1006 hoặc 100630, từ 01/2021 đến 12/2025, gồm cả dòng gộp lẫn dòng chia nhỏ (chưa làm sạch). 47 cột đầu giữ nguyên tên và giá trị của tệp Comtrade gốc; bảng dưới mô tả 13 cột do giai đoạn nạp thêm vào: 11 cột của bước hợp nhất (`BoHopNhat`) và 2 cột của lịch chính sách (`LichChinhSach`, V09). Miền giá trị đo trên dữ liệu tải ngày 01/12/2026.

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `thu_muc_nguon` | chuỗi | không | `1006_nhap_day_du` (644.765 dòng), `100630_nhap` (90.402 dòng), `1006_xuat` (103.487 dòng) | Thư mục con trong `data/raw/un_comtrade` chứa tệp của dòng, cho biết mã hàng và chiều (nhập hay xuất) | `NguonComtrade` |
| `ma_iso3_bao_cao` | chuỗi | không | 140 mã | Mã ISO3 của nước báo cáo (ghép theo `reporterCode`) | `data/external/Reporters.json` |
| `ten_nuoc_bao_cao` | chuỗi | không | 140 tên | Tên nước báo cáo | `data/external/Reporters.json` |
| `ma_iso3_doi_tac` | chuỗi | không | 240 mã; `W00` là thế giới; các mã vùng `_X`, `X1`, `X2`, `XX` có dấu cách ở cuối | Mã ISO3 của đối tác (ghép theo `partnerCode`) | `data/external/partnerAreas.json` |
| `ten_doi_tac` | chuỗi | không | 240 tên | Tên đối tác | `data/external/partnerAreas.json` |
| `doi_tac_la_nhom` | bool | không | True ở 155.034 dòng (đều là đối tác `World`, mã 0), False ở 683.620 dòng | True nếu đối tác là một nhóm nước theo bảng mã Comtrade (trường `isGroup`) | `data/external/partnerAreas.json` |
| `ma_iso3_nuoc_nhap` | chuỗi | không | 237 mã | Mã ISO3 của nước nhập khẩu: nước báo cáo với dòng nhập khẩu (`flowCode` M), đối tác với dòng xuất khẩu (X) | `BoHopNhat` |
| `ma_iso3_nuoc_ban` | chuỗi | không | 213 mã | Mã ISO3 của nước bán: đối tác với dòng nhập khẩu, nước báo cáo với dòng xuất khẩu | `BoHopNhat` |
| `vung` | chuỗi | không | 7 vùng: East Asia & Pacific; Europe & Central Asia; Latin America & Caribbean; Middle East, North Africa, Afghanistan & Pakistan; North America; South Asia; Sub-Saharan Africa. Trống ở 8.157 dòng | Vùng của nước nhập khẩu | World Bank, danh mục quốc gia |
| `nhom_thu_nhap` | chuỗi | không | High income, Upper middle income, Lower middle income, Low income. Trống ở 8.157 dòng | Nhóm thu nhập của nước nhập khẩu | World Bank, danh mục quốc gia |
| `dan_so` | float64 | người | 9.492 (Tuvalu, 2025) đến 1.463.865.525 (Ấn Độ, 2025). Trống ở 8.157 dòng | Dân số của nước nhập khẩu trong năm `refYear` của dòng | World Bank, chỉ số SP.POP.TOTL |
| `giai_doan` | chuỗi | không | `truoc` (417.874 dòng), `trong` (194.888 dòng), `sau` (197.902 dòng), `chuyen_tiep` (27.990 dòng) | Giai đoạn chính sách của tháng `period` theo mục `giai_doan` trong `cau_hinh.yaml`; `chuyen_tiep` là tháng 07/2023 và 10/2024 | `LichChinhSach` |
| `su_kien_hieu_luc` | chuỗi | không | Mã `E01` đến `E19` nối bằng `;` (48 tổ hợp); chuỗi rỗng ở 174.388 dòng | Các sự kiện chính sách có hiệu lực trong tháng; sự kiện phía nhập khẩu chỉ gắn vào dòng của nước ban hành | `LichChinhSach`, `data/external/moc_su_kien.csv` |

Ba cột `vung`, `nhom_thu_nhap`, `dan_so` trống ở cùng 8.157 dòng (0,97%) vì nước nhập khẩu không có trong danh mục quốc gia của World Bank: 312 dòng của Montserrat (282 dòng nhập khẩu, 30 dòng xuất khẩu) và 7.845 dòng xuất khẩu có nước nhận là `World` (5.362 dòng), một mục gộp của Comtrade (ví dụ Areas, nes; Other Asia, nes; Bunkers; Free Zones) hoặc một vùng lãnh thổ nhỏ. Các dòng này vẫn được giữ; bước làm sạch quyết định cách xử lý.

## Chuẩn hóa kiểu và giá trị thiếu (V11)

| Cột | Kiểu sau V11 | Đơn vị | Miền giá trị và cách dùng | Nguồn |
| --- | --- | --- | --- | --- |
| `period` | datetime | ngày đầu tháng | Kỳ `YYYYMM` hợp lệ, ví dụ `202305` thành `2023-05-01`. Dùng làm khóa thời gian khi ghép nguồn. | UN Comtrade, chuyển kiểu từ `period` |
| `thang` | `Period[M]` | tháng | Cùng kỳ với `period`, ví dụ `2023-05`. V11 chỉ biểu diễn tháng có giao dịch trong đầu vào. | Từ `period` |
| `reporterCode` | chuỗi Pandas | mã Comtrade | Ba chữ số, giữ số 0 đầu. Ô thiếu có sẵn được giữ là thiếu. | UN Comtrade, nước báo cáo |
| `partnerCode` | chuỗi Pandas | mã Comtrade | Ba chữ số, giữ số 0 đầu. Ô thiếu có sẵn được giữ là thiếu. | UN Comtrade, đối tác sau V10 |
| `netWgt` | `float64` | kg | Số dương hoặc `NaN`. Giá trị 0, âm và giá trị không đọc được thành số hữu hạn được coi là thiếu. | UN Comtrade, khối lượng ròng. Cờ ước tính giữ ở `isNetWgtEstimated` |
| `qty` | `float64` | theo `qtyUnitCode` | Số không âm hoặc `NaN`. Bước so sánh chỉ dùng khi `qty` dương và đơn vị là kg. | UN Comtrade, lượng chính |
| `qtyUnitCode` | `Int64` | mã đơn vị Comtrade | Mã nguyên dương hoặc `<NA>`. Mã 8 là kg, mã −1 chuyển thành thiếu. Mã dương khác được giữ nguyên. | [Bảng mã đơn vị UN Comtrade](https://comtradeplus.un.org/en/reference-tables?table=qtyunit) |
| `co_lech_so_luong` | `boolean` nhận giá trị thiếu | cờ | `True` nếu `abs(qty - netWgt) > nguong.ty_le_lech_so_luong × netWgt`. `False` nếu đã so và trong ngưỡng. `<NA>` nếu thiếu số dương hoặc đơn vị chưa phải kg. | Từ `qty`, `qtyUnitCode` và `netWgt` |

## Thống kê làm sạch (V11)

| Khóa thống kê | Kiểu | Đơn vị | Cách tính |
| --- | --- | --- | --- |
| `gia_tri_thieu` | Số nguyên không âm | Ô | Đếm các ô `netWgt = 0` và `qtyUnitCode = -1` được V11 chuyển thành thiếu. Hai ô trên cùng một dòng được tính là hai. |
