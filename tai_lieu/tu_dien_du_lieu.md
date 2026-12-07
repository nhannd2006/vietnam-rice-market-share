# Từ điển dữ liệu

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
