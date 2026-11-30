# Thị phần gạo Việt Nam khi Ấn Độ hạn chế xuất khẩu gạo trắng giai đoạn 2021 - 2025

> **Đồ án cuối kỳ môn MTH10605 – Python cho Khoa học Dữ liệu**  
> Trường Đại học Khoa học Tự nhiên, Đại học Quốc gia TP. Hồ Chí Minh (ĐH KHTN, ĐHQG-HCM)

---

## 1. Giới thiệu & Mục tiêu

Dự án xây dựng một chương trình Python hoàn chỉnh, tổ chức theo lập trình hướng đối tượng (OOP) và **tái lập được hoàn toàn** nhằm phân tích mô tả diễn biến thị phần gạo Việt Nam trong tổng kim ngạch nhập khẩu gạo của các quốc gia báo cáo giai đoạn **2021–2025** — đặt trong bối cảnh **trước, trong và sau lệnh hạn chế xuất khẩu gạo của Ấn Độ**.

---

## 2. Câu hỏi phân tích chính

1. **Biến động & mức độ giữ lại thị phần:**  
   Trong giai đoạn Ấn Độ hạn chế xuất khẩu gạo trắng (07/2023 – 09/2024), thị phần gạo Việt Nam trong nhập khẩu của các nước báo cáo thay đổi bao nhiêu, tập trung ở nhóm nước nào (xét theo mức thu nhập và mức độ phụ thuộc vào gạo Ấn Độ), và giữ lại được bao nhiêu sau khi lệnh hạn chế được nới lỏng (có xét đến hiệu ứng cơ cấu vs. nội tại và độ nhạy)?

2. **Dư địa mở rộng thị trường ngoài nhóm truyền thống:**  
   Ngoài 3 thị trường truyền thống (**Indonesia, Philippines, Malaysia**), những quốc gia và nhóm thu nhập nào có cường độ nhập khẩu gạo bình quân đầu người (**USD/người**) cao nhưng nhưng thị phần gạo Việt Nam vẫn còn thấp?

---

## 3. Dữ liệu & Xử lý kỹ thuật

### Nguồn dữ liệu
Chương trình hợp nhất **2 nguồn dữ liệu độc lập** bằng phép `merge` theo khóa chuẩn hóa:
- **UN Comtrade:** Dữ liệu thương mại gạo theo mã **HS 1006** và **HS 100630**.
- **World Bank:** Dữ liệu **dân số**, **nhóm thu nhập** và **khu vực** của các quốc gia.

### Xử lý làm sạch dữ liệu trọng yếu
- **Lỗi phân rã bản ghi (record breakdown):** Lọc giữ đúng dòng tổng hợp theo quy ước `partner2Code=0`, `customsCode=C00`, `motCode=0` để tránh tính trùng giao dịch.
- **Lỗi khối lượng ước tính SUV (`flag=6`):** Phát hiện và xử lý triệt để các bản ghi có khối lượng ước tính từ đơn giá chuẩn (đặc biệt tại **Philippines giai đoạn 2021–2023**).

---

## 4. Yêu cầu kiến trúc & Kỹ thuật

- **Thiết kế hướng đối tượng (OOP):** Sử dụng lớp cơ sở trừu tượng (`abc.ABC`), kế thừa, quan hệ chứa (composition) và hệ thống lớp ngoại lệ riêng.
- **Giao diện lập trình:** Thiết kế **6 hàm giao diện công khai** cho toàn bộ quy trình nạp, làm sạch, tổng hợp, trả lời câu hỏi và vẽ biểu đồ.
- **Cấu hình tách biệt:** Toàn bộ tham số đường dẫn, ngưỡng và mốc giai đoạn được quản lý qua tệp `cau_hinh.yaml`.
- **Kiểm thử tự động:** Sử dụng `pytest` với tối thiểu **12 test case**, bao phủ đầy đủ các trường hợp biên và tính bất biến của dữ liệu/chỉ tiêu.

---

## 5. Cài đặt môi trường (tham khảo)

```powershell
# Tạo và kích hoạt môi trường ảo (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài đặt các thư viện cần thiết
pip install -r requirements.txt
```

Chạy kiểm thử:
```powershell
pytest -q
```

---

## 6. Thành viên thực hiện

*Đang cập nhật danh sách thành viên nhóm.*
