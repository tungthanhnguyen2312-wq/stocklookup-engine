# tactical — Thị trường và giao dịch chiến thuật

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Phân tích trạng thái thị trường, động lượng, cấu trúc giá và các thiết lập giao dịch có điều kiện.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Dữ liệu giá/khối lượng và feature đã có cơ sở |
| **Đầu ra** | Bối cảnh thị trường, setup và điều kiện xác nhận/vô hiệu hóa |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [market_regime_breadth_context.py](market_regime_breadth_context.py) | Trạng thái và độ rộng |
| [contextual_technical_features_v2.py](contextual_technical_features_v2.py) | Feature kỹ thuật |
| [structure_base_setup_watch.py](structure_base_setup_watch.py) | Theo dõi tạo nền |
| [tactical_confirmation_invalidation_boundaries.py](tactical_confirmation_invalidation_boundaries.py) | Điều kiện xác nhận và vô hiệu hóa |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/tactical_research_package_v1_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Tín hiệu kỹ thuật là nghiên cứu định lượng, không phải bằng chứng chắc chắn về dòng tiền tổ chức hay lệnh giao dịch.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
