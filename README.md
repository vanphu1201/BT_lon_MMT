# Công cụ CLO4 – Bộ sinh lệnh cấu hình Switch Cisco 2960 từ CSV (Nhóm 06)

Công cụ Python phục vụ Bài tập lớn môn **Mạng máy tính căn bản (NEES330380)** – **Đề #6: Khách sạn 5 tầng**.

## 1. Yêu cầu môi trường
- Python **3.8+** (chỉ dùng thư viện chuẩn, không cần cài thêm package).
- Cisco Packet Tracer **9.0.1.0858** (mô hình Switch Cisco 2960-24TT).

## 2. Cấu trúc file CSV đầu vào
File CSV gồm 5 cột bắt buộc: `switch_name,vlan_id,vlan_name,port_mode,ports`

| Giá trị `port_mode` | Ý nghĩa | Yêu cầu cột đi kèm |
| :--- | :--- | :--- |
| `access` | Tạo VLAN (nếu chưa có) và gán cổng ở chế độ Access | Đủ `vlan_id`, `vlan_name`, `ports` |
| `trunk` | Cấu hình cổng Trunk 802.1Q | Có `ports`; để trống `vlan_id`, `vlan_name` |
| `vlan_only` | Chỉ tạo VLAN (không gán cổng access, tránh Blackhole VLAN khi chạy STP) | Đủ `vlan_id`, `vlan_name`; để trống `ports` |
| `basic` | Chỉ đặt `hostname` và `banner motd` (dùng cho `N06-SW-NH`) | Để trống `vlan_id`, `vlan_name`, `ports` |

## 3. Cách chạy chương trình
Chạy từ thư mục chứa `gen_switch_config.py` và `switches_nhom06.csv`:
```bash
python gen_switch_config.py -i switches_nhom06.csv -o output_configs
```

Khi đóng gói nộp bài, 7 file cấu hình được lưu trong thư mục `configs/`:

```bash
python gen_switch_config.py -i switches_nhom06.csv -o configs
```

Chạy dữ liệu mẫu hợp lệ để kiểm tra hỗ trợ `interface range`:

```bash
python gen_switch_config.py -i sample_test.csv -o demo_output
```

Để kiểm tra trên Packet Tracer, mở switch `2960-24TT`, vào tab CLI và dán
nội dung file `.txt` từ dấu nhắc `Switch>` (có thể dùng chuột phải Paste hoặc
Ctrl+V). Sau đó chạy:

```text
show vlan brief
show interfaces trunk
```

Chạy bộ dữ liệu lỗi để kiểm tra thông báo validate:

```bash
python gen_switch_config.py -i sample_error.csv
```

Lệnh trên phải kết thúc với trạng thái thất bại và in ra 6 lỗi chi tiết.
