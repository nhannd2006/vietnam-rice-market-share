# Từ điển dữ liệu

## Bảng hợp nhất `data/interim/gao_hop_nhat.csv`

Giai đoạn nạp (`python chay.py --giai-doan nap`) ghi bảng này: 838.654 dòng, 60 cột. Mỗi dòng là một bản ghi UN Comtrade của mã HS 1006 hoặc 100630, từ 01/2021 đến 12/2025, gồm cả dòng gộp lẫn dòng chia nhỏ (chưa làm sạch). 47 cột đầu giữ nguyên tên và giá trị của tệp Comtrade gốc; 13 cột sau do giai đoạn nạp thêm vào: 11 cột của bước hợp nhất (`BoHopNhat`) và 2 cột của lịch chính sách (`LichChinhSach`). Miền giá trị đo trên dữ liệu tải ngày 01/12/2026.

### Cột gốc của UN Comtrade

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa |
|---|---|---|---|---|
| `typeCode` | chuỗi | không | `C` | Loại thương mại: hàng hóa |
| `freqCode` | chuỗi | không | `M` | Tần suất: tháng |
| `refPeriodId` | int64 | ngày `YYYYMMDD` | 20210101 đến 20251201 | Ngày đầu của kỳ |
| `refYear` | int64 | năm | 2021 đến 2025 | Năm của kỳ |
| `refMonth` | int64 | tháng | 1 đến 12 | Tháng của kỳ |
| `period` | chuỗi | `YYYYMM` | 202101 đến 202512 | Kỳ báo cáo |
| `reporterCode` | int64 | không | 140 mã | Mã nước báo cáo |
| `flowCode` | chuỗi | không | `M` (735.167), `X` (103.487) | Chiều: nhập khẩu, xuất khẩu |
| `partnerCode` | int64 | không | 240 mã; 0 là thế giới | Mã đối tác |
| `partner2Code` | int64 | không | 182 mã; 0 là tổng | Mã nước gửi hàng |
| `classificationCode` | chuỗi | không | `H3` đến `H6` | Phiên bản danh mục HS nước báo cáo dùng |
| `classificationSearchCode` | chuỗi | không | `HS` | Hệ phân loại khi truy vấn |
| `isOriginalClassification` | bool | không | Đúng ở mọi dòng | Mã hàng theo đúng phiên bản nước khai |
| `cmdCode` | chuỗi | không | `1006` (748.252), `100630` (90.402) | Mã hàng: gạo; gạo đã xát |
| `customsCode` | chuỗi | không | 9 mã; `C00` là tổng | Thủ tục hải quan |
| `mosCode` | chuỗi | không | `0` | Phương thức cung cấp, chỉ dùng cho dịch vụ |
| `motCode` | int64 | không | 15 mã; 0 là tổng | Phương thức vận tải |
| `qtyUnitCode` | int64 | không | 8 là kg; −1 là không có | Đơn vị của `qty` |
| `qty` | float64 | theo `qtyUnitCode` | 0 đến 2,53 tỷ | Lượng |
| `isQtyEstimated` | bool | không | Đúng 55.350 | `qty` do UN Comtrade ước tính |
| `altQtyUnitCode` | int64 | không | 7 mã; 8 là kg; −1 là không có | Đơn vị của `altQty` |
| `altQty` | float64 | theo `altQtyUnitCode` | 0 đến 268,8 tỷ | Lượng theo đơn vị phụ |
| `isAltQtyEstimated` | bool | không | Sai ở mọi dòng | `altQty` là số ước tính |
| `netWgt` | float64 | kg | 0 đến 2,53 tỷ; trống 5.474 dòng | Khối lượng tịnh |
| `isNetWgtEstimated` | bool | không | Đúng 52.271 | `netWgt` do UN Comtrade ước tính |
| `grossWgt` | float64 | kg | 0 đến 609,8 triệu; lớn hơn 0 ở 9.444 dòng | Khối lượng cả bì |
| `isGrossWgtEstimated` | bool | không | Sai ở mọi dòng | `grossWgt` là số ước tính |
| `cifvalue` | float64 | USD | 0 đến 371,6 triệu; trống 118.403 dòng | Trị giá CIF |
| `fobvalue` | float64 | USD | 0 đến 1,43 tỷ; trống 467.548 dòng | Trị giá FOB |
| `primaryValue` | float64 | USD | 0 đến 1,43 tỷ | Trị giá chính: dòng nhập lấy CIF, không có thì lấy FOB; dòng xuất lấy FOB |
| `legacyEstimationFlag` | int64 | không | 0, 2, 4, 6 | Cờ ước tính: không; lượng; khối lượng; cả hai |
| `isReported` | bool | không | Đúng 30.077, chỉ ở mã 100630 | Dòng do nước báo cáo khai đúng mức mã hàng này |
| `isAggregate` | bool | không | Đúng 808.577 | Dòng do UN Comtrade cộng từ mức chi tiết hơn |
| `reporterISO`, `reporterDesc`, `flowDesc`, `partnerISO`, `partnerDesc`, `partner2ISO`, `partner2Desc`, `cmdDesc`, `aggrLevel`, `isLeaf`, `customsDesc`, `motDesc`, `qtyUnitAbbr`, `altQtyUnitAbbr` | object | không | Trống ở mọi dòng | Tên và thuộc tính của các mã; trống vì gọi API với `includeDesc=false` |

### Cột thêm khi nạp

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

## Chuẩn hóa kiểu và giá trị thiếu

`BoLamSach` đọc `primaryValue` dưới dạng số trên bản sao. Với kiểu số cho phép giá trị
thiếu của pandas, bước này đổi `pd.NA` thành `NaN` khi chuyển sang NumPy. Bốn cột
`reporterCode`, `partnerCode`, `partner2Code` và `motCode` phải có mã nguyên khi có
dữ liệu để nhận diện đúng dòng tổng. Bảng dưới mô tả kết quả của `BuocChuyenKieu`.

| Cột | Kiểu sau chuyển đổi | Đơn vị | Miền giá trị và cách dùng | Nguồn |
| --- | --- | --- | --- | --- |
| `period` | datetime | ngày đầu tháng | Kỳ `YYYYMM` hợp lệ, ví dụ `202305` thành `2023-05-01`. Dùng làm khóa thời gian khi ghép nguồn. | UN Comtrade, chuyển kiểu từ `period` |
| `thang` | `Period[M]` | tháng | Cùng kỳ với `period`, ví dụ `2023-05`. Ở bước này chỉ có tháng xuất hiện trong dữ liệu đầu vào. | Từ `period` |
| `reporterCode` | chuỗi Pandas | mã Comtrade | Ba chữ số, giữ số 0 đầu. Ô thiếu có sẵn được giữ là thiếu. | UN Comtrade, nước báo cáo |
| `partnerCode` | chuỗi Pandas | mã Comtrade | Ba chữ số, giữ số 0 đầu. Ô thiếu có sẵn được giữ là thiếu. | UN Comtrade, đối tác sau khi giữ dòng tổng |
| `netWgt` | `float64` | kg | Số dương hoặc `NaN`. Giá trị 0, âm và giá trị không đọc được thành số hữu hạn được coi là thiếu. | UN Comtrade, khối lượng ròng. Cờ ước tính giữ ở `isNetWgtEstimated` |
| `qty` | `float64` | theo `qtyUnitCode` | Số không âm hoặc `NaN`. Bước so sánh chỉ dùng khi `qty` dương và đơn vị là kg. | UN Comtrade, lượng chính |
| `qtyUnitCode` | `Int64` | mã đơn vị Comtrade | Mã nguyên dương hoặc `<NA>`. Mã 8 là kg, mã −1 chuyển thành thiếu. Mã dương khác được giữ nguyên. | [Bảng mã đơn vị UN Comtrade](https://comtradeplus.un.org/en/reference-tables?table=qtyunit) |
| `co_lech_so_luong` | `boolean` nhận giá trị thiếu | cờ | `True` nếu `abs(qty - netWgt) > nguong.ty_le_lech_so_luong × netWgt`. `False` nếu đã so và trong ngưỡng. `<NA>` nếu thiếu số dương hoặc đơn vị chưa phải kg. | Từ `qty`, `qtyUnitCode` và `netWgt` |

## Thống kê làm sạch

Lấy thống kê từ DataFrame trả về bởi `lam_sach` trước khi ghi CSV. Các số trong bảng là
giá trị đối chiếu khi chạy trên bộ dữ liệu của nhóm.

| Khóa thống kê | Kiểu | Đơn vị | Cách tính |
| --- | --- | --- | --- |
| `ban_ghi_trung` | Số nguyên không âm | Dòng | Dòng chia nhỏ và dòng World mà `BuocGiuDongTong` bỏ: 561.321. |
| `kieu_sai` | Số nguyên không âm | Ô | Ô được `BuocChuyenKieu` đổi kiểu hoặc cách biểu diễn: 831.999, gồm `period`, `reporterCode`, `partnerCode` của 277.333 dòng. |
| `gia_tri_thieu` | Số nguyên không âm | Ô và dòng | Tổng 3.353, gồm 394 ô `netWgt = 0`, 1.252 ô `qtyUnitCode = -1` và 1.707 dòng tháng không báo cáo. Hai ô trên cùng một dòng được tính riêng. |
| `danh_muc_chuan_hoa` | Số nguyên không âm | Dòng | Đếm 3.688 dòng nhập có đối tác được gộp vào `NGUON_KHAC` trước khi ghép mã HS, gồm 1.952 dòng HS 1006 và 1.736 dòng HS 100630. |

## Bảng sạch `data/processed/gao_sach.csv`

Kết quả của sáu bước làm sạch theo thứ tự `BuocGiuDongTong`, `BuocChuyenKieu`, `BuocChuanHoaDanhMuc`, `BuocGhepNguonPhu`, `BuocHieuChinhKhoiLuong`, `BuocLapLuoiThang`: 97.120 dòng, 50 cột. Trong đó 95.413 dòng có số liệu, mỗi dòng là một bộ (tháng, nước nhập, nước bán) của nhập khẩu mã HS 1006; số liệu mã 100630 và số liệu xuất khẩu của nước bán nằm ở cột riêng, không cộng vào `primaryValue`. 1.707 dòng còn lại đại diện cho tháng một nước không báo cáo (`thang_co_bao_cao` sai): chỉ có kỳ, nước nhập, giai đoạn và các cột tính theo nước, các cột giao dịch và `dan_so` để trống. Miền giá trị đo trên dữ liệu tải ngày 01/12/2026; số ô trống ghi dưới đây tính trên 95.413 dòng có số liệu.

Các cột `period`, `thang`, `partnerCode`, `netWgt`, `qty`, `qtyUnitCode` và
`co_lech_so_luong` dùng quy ước ở mục chuẩn hóa kiểu. Với pandas 3.1.1 và dữ liệu của nhóm,
`qtyUnitCode` có kiểu `Int64` ngay sau bước chuyển kiểu và `Float64` trong bảng sạch
sau khi thêm các dòng tháng không báo cáo. Các mã đơn vị vẫn có giá trị nguyên.
Các cột `ma_iso3_nuoc_nhap`,
`ma_iso3_nuoc_ban`, `vung`, `nhom_thu_nhap`, `dan_so`, `giai_doan` và
`su_kien_hieu_luc` dùng quy ước ở mục bảng hợp nhất. Trong các dòng có báo cáo,
`vung`, `nhom_thu_nhap` và `dan_so` trống ở 105 dòng của Montserrat. Có thể đọc CSV với
`parse_dates=["period"]` để khôi phục kiểu ngày và `dtype={"partnerCode": "string"}`
để giữ số 0 đầu. Cột `thang` có dạng `YYYY-MM` trong CSV.

### Giá trị, danh mục và nguồn cung

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `ten_nuoc_nhap` | chuỗi | không | 140 tên | Tên nước nhập khẩu (đổi tên từ `ten_nuoc_bao_cao`) | `data/external/Reporters.json` |
| `ten_nuoc_ban` | chuỗi | không | 209 tên | Tên nước bán (đổi tên từ `ten_doi_tac`) | `data/external/partnerAreas.json` |
| `primaryValue` | float64 | USD | 0,002 đến 239,2 triệu | Giá trị nhập khẩu HS 1006, dùng để tính thị phần | UN Comtrade |
| `cifvalue` | float64 | USD | 0 đến 239,2 triệu; trống 3.587 dòng | Giá trị CIF nước báo cáo khai | UN Comtrade |
| `fobvalue` | float64 | USD | 0 đến 232,9 triệu; trống 63.316 dòng | Giá trị FOB nước báo cáo khai | UN Comtrade |
| `classificationCode` | chuỗi | không | `H6` (69.855), `H5` (23.004), `H4` (1.783), `H3` (771) | Phiên bản danh mục HS nước báo cáo dùng | UN Comtrade |
| `isNetWgtEstimated` | đúng/sai | không | Đúng 8.975, sai 86.438 | `netWgt` là số do UN Comtrade ước tính | UN Comtrade |
| `co_so_gia` | chuỗi | không | `CIF` (91.268), `FOB` (4.145: BMU, CAN, MEX, PRY, ZAF), `khac` (không có) | `primaryValue` trùng với giá CIF hay giá FOB | `BuocChuanHoaDanhMuc` |
| `doi_tac_la_quoc_gia` | đúng/sai | không | Đúng 93.461, sai 1.952 | Đối tác là một quốc gia, không phải vùng gộp | `BuocChuanHoaDanhMuc`, `danh_muc.ma_doi_tac_vung` |
| `nguon_cung` | chuỗi | không | 205 giá trị: mã ISO3 hoặc `NGUON_KHAC` | Nguồn cung dùng khi tính thị phần; đối tác vùng gộp vào `NGUON_KHAC` | `BuocChuanHoaDanhMuc` |

### Mã 100630 và số liệu xuất khẩu

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `gia_tri_100630` | float64 | USD | 0 đến 223,8 triệu; bằng 0 ở 11.618 dòng không có mã 100630 | Giá trị nhập mã 100630 cùng tháng, nước nhập, nước bán | Comtrade `100630_nhap` |
| `kl_100630` | float64 | kg | 0 đến 437,0 triệu; trống 359 dòng | Khối lượng ròng mã 100630; bằng 0 khi không có mã này | Comtrade `100630_nhap` |
| `kl_100630_uoc_tinh` | đúng/sai | không | Đúng 7.030 | `kl_100630` là số ước tính | Comtrade `100630_nhap` |
| `co_dong_100630` | đúng/sai | không | Đúng 83.795, sai 11.618 | Có dòng nhập mã 100630 tương ứng | `BuocGhepNguonPhu` |
| `gia_tri_xuat` | float64 | USD | 0,327 đến 245,0 triệu; trống 43.834 dòng | Giá trị nước bán khai xuất mã 1006 sang nước nhập trong tháng | Comtrade `1006_xuat` |
| `kl_xuat` | float64 | kg | 0,06 đến 623,5 triệu; trống 43.975 dòng | Khối lượng nước bán khai xuất | Comtrade `1006_xuat` |
| `kl_xuat_uoc_tinh` | đúng/sai | không | Đúng 2.622 | `kl_xuat` là số ước tính | Comtrade `1006_xuat` |
| `co_dong_xuat` | đúng/sai | không | Đúng 51.579, sai 43.834 | Nước bán có khai xuất tương ứng | `BuocGhepNguonPhu` |
| `he_so_xuat_nam` | float64 | kg/USD | 0,0094 đến 20,46; trống 31.891 dòng | Khối lượng chia giá trị mà nước bán khai thật (không ước tính) cho cùng nước mua trong năm | `BuocGhepNguonPhu` |
| `xuat_chia_nhap` | float64 | lần | Lớn hơn 0 đến 1.887,6. Trống ở 1.694 dòng có báo cáo nhập khẩu của 8 nước và vùng lãnh thổ thiếu số liệu xuất khẩu tự khai trong kỳ. | Giá trị xuất khẩu chia giá trị nhập khẩu gạo do chính nước nhập khai, cả kỳ | `BuocGhepNguonPhu` |
| `la_xuat_khau_rong` | đúng/sai | không | Đúng ở 20 nước (9.918 dòng) | `xuat_chia_nhap` lớn hơn `nguong.ty_so_xuat_nhap_toi_thieu` | `BuocGhepNguonPhu` |

### Khối lượng dùng được và đơn giá

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `kl_dung` | float64 | kg | Lớn hơn 0 đến 469,0 triệu; trống 3.085 dòng | `netWgt` khai thật; nếu thiếu hoặc là ước tính thì `primaryValue` nhân `he_so_xuat_nam` | `BuocHieuChinhKhoiLuong` |
| `nguon_kl` | chuỗi | không | `nhap_khau` (85.859 dòng, 82,7% giá trị), `xuat_khau` (6.469, 16,2%), `thieu` (3.085, 1,1%) | Nguồn của `kl_dung` | `BuocHieuChinhKhoiLuong` |
| `don_gia` | float64 | USD/tấn | 0,99 đến 552.905; trống khi thiếu `kl_dung` | `primaryValue` chia `kl_dung` quy ra tấn | `BuocHieuChinhKhoiLuong` |
| `don_gia_hop_le` | đúng/sai | không | Đúng 87.838, sai 7.575 (4.490 đơn giá ngoại lai, 3.085 không có đơn giá) | Đơn giá nằm trong hàng rào Tukey trên thang logarit, khoảng 193,8 đến 9.311,4 USD/tấn | `BuocHieuChinhKhoiLuong` |
| `kl_100630_dung` | float64 | kg | Lớn hơn 0 đến 437,0 triệu; trống 13.939 dòng | Như `kl_dung` cho mã 100630, dùng `he_so_xuat_nam` của mã 1006 vì không tải xuất khẩu mã 100630 | `BuocHieuChinhKhoiLuong` |
| `nguon_kl_100630` | chuỗi | không | `nhap_khau` (76.409), `xuat_khau` (5.065), `thieu` (13.939, gồm 11.618 dòng không có mã 100630) | Nguồn của `kl_100630_dung` | `BuocHieuChinhKhoiLuong` |

### Lưới tháng và chọn mẫu

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `thang_co_bao_cao` | bool | không | Đúng 95.413, sai 1.707 | Dòng có số liệu hay là dòng trống của tháng không báo cáo | `BuocLapLuoiThang` |
| `ty_le_thang_truoc` | float64 | tỷ lệ | 0 đến 1 | Tỷ lệ tháng nước nhập có báo cáo ở giai đoạn `truoc` | `BuocLapLuoiThang` |
| `ty_le_thang_trong` | float64 | tỷ lệ | 0 đến 1 | Như trên cho giai đoạn `trong` | `BuocLapLuoiThang` |
| `ty_le_thang_sau` | float64 | tỷ lệ | 0 đến 1 | Như trên cho giai đoạn `sau` | `BuocLapLuoiThang` |
| `thi_phan_ban` | float64 | tỷ lệ | 0 đến 0,242 | Phần của nước này, với tư cách nước bán, trong tổng giá trị nhập khẩu cả kỳ | `BuocLapLuoiThang` |
| `ban_chia_nhap` | float64 | lần | 0 đến 897,3 | Giá trị các nước khai nhập từ nước này chia giá trị nước này nhập | `BuocLapLuoiThang` |
| `la_nuoc_xuat_khau_chinh` | bool | không | Đúng ở 8 nước: IND, ITA, KHM, MMR, PAK, THA, USA, VNM | Xuất khẩu ròng và `thi_phan_ban` từ `nguong.thi_phan_ban_toi_thieu` | `BuocLapLuoiThang` |
| `trang_thai_bao_cao` | chuỗi | không | `vao_mau` (76 nước), `thieu_thang` (56), `xuat_khau_chinh` (8) | Lý do nước được giữ hay loại | `BuocLapLuoiThang` |
| `nuoc_trong_mau` | bool | không | Đúng ở 76 nước (75.921 dòng) | Nước thuộc mẫu tính thị phần | `BuocLapLuoiThang` |

## Bảng cường độ nhập khẩu (`CuongDoNhapKhau.bang_cuong_do`)

Mỗi dòng là một nước đủ điều kiện xét trong năm `cuong_do.nam` (2024): không phải nước xuất khẩu chính hay thị trường truyền thống, báo cáo từ 11 tháng, nhập từ 100 triệu USD và có dân số. Bảng có 37 nước, sắp theo `usd_moi_nguoi` giảm dần.

| Cột | Kiểu | Đơn vị | Miền giá trị | Ý nghĩa | Nguồn |
|---|---|---|---|---|---|
| `ma_iso3_nuoc_nhap` | chuỗi | không | 37 mã | Mã ISO3 của nước nhập khẩu | Bảng sạch |
| `ten_nuoc_nhap` | chuỗi | không | 37 tên | Tên nước nhập khẩu | Bảng sạch |
| `nhom_thu_nhap` | chuỗi | không | High income (22), Upper middle income (8), Lower middle income (5), Low income (2) | Nhóm thu nhập | World Bank |
| `so_thang` | int64 | tháng | 12 | Số tháng có báo cáo trong năm xét | `primaryValue` |
| `nhap_trieu_usd` | float64 | triệu USD | 100,48 đến 2.012,58 | Giá trị nhập khẩu HS 1006 cả năm | `primaryValue` |
| `dan_so` | float64 | người | 4.897.263 đến 1.408.975.000 | Dân số năm xét | World Bank |
| `usd_moi_nguoi` | float64 | USD/người | 0,65 đến 61,52 | Cường độ nhập khẩu bình quân đầu người | Giá trị nhập chia dân số |
| `thi_phan_truoc` | float64 | phần trăm | 0 đến 68,98; trống 1 nước | Thị phần Việt Nam theo giá trị ở giai đoạn `truoc` | `nguon_cung`, `primaryValue` |
| `thi_phan_sau` | float64 | phần trăm | 0 đến 81,42 | Thị phần Việt Nam theo giá trị ở giai đoạn `sau` | `nguon_cung`, `primaryValue` |
| `don_gia_nhap_usd_tan` | float64 | USD/tấn | 443,23 đến 1.410,37 | Giá trị chia khối lượng trên các dòng có đơn giá hợp lệ của năm xét | `kl_dung`, `don_gia_hop_le` |
| `phan_khuc_gia` | chuỗi | không | `thấp` (8), `trung bình` (20), `cao` (9), `không rõ` (không có) | Phân khúc theo `cuong_do.ranh_gioi_phan_khuc_gia_usd_tan`; chỉ đại diện cho loại gạo | `don_gia_nhap_usd_tan` |
| `la_diem_trung_chuyen` | bool | không | Đúng 4 (BEL, NLD, SGP, HKG) | Nước tái xuất nhiều theo `cuong_do.diem_trung_chuyen` | Cấu hình |
| `cuong_do_cao` | bool | không | Đúng 12 | `usd_moi_nguoi` từ phân vị `cuong_do.phan_vi_cuong_do_cao` (11,34 USD/người) | `CuongDoNhapKhau` |
| `thi_truong_tiem_nang` | bool | không | Đúng 10 | Cường độ cao và `thi_phan_sau` dưới `cuong_do.thi_phan_thap_phan_tram` | `CuongDoNhapKhau` |
