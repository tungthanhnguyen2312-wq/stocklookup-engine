# acquisition — Thu thập dữ liệu

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Thu nhận dữ liệu qua các đường nguồn được phép, kiểm soát cách ghi, giữ checkpoint và cô lập lỗi.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Nguồn đã được phép, cấu hình và phiên yêu cầu |
| **Đầu ra** | Dữ liệu landing, receipts và checkpoint có định danh |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [dnse_market_data.py](dnse_market_data.py) | Adapter dữ liệu DNSE |
| [acquisition_landing_contract.py](acquisition_landing_contract.py) | Hợp đồng landing |
| [acquisition_landing_retention.py](acquisition_landing_retention.py) | Lưu giữ dữ liệu |
| [stocklookup_preflight.py](stocklookup_preflight.py) | Kiểm tra điều kiện chạy |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/DAILY_PIPELINE.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Không xem việc một adapter tồn tại trong code là bằng chứng nguồn đang hoạt động. Nguồn và quyền hiện hành do Authority/Active State xác định.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
