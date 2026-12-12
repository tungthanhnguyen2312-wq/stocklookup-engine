# portfolio — Danh mục và rủi ro

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Nghiên cứu danh mục, mức tập trung, cơ hội tương đối, khả năng thực thi và rủi ro.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Bối cảnh vị thế được cung cấp và các đầu vào nghiên cứu đủ điều kiện |
| **Đầu ra** | Risk context, phân tích danh mục và giới hạn sử dụng |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [portfolio_risk_analysis.py](portfolio_risk_analysis.py) | Phân tích rủi ro |
| [correlation_concentration_guard.py](correlation_concentration_guard.py) | Tập trung và tương quan |
| [private_portfolio_context.py](private_portfolio_context.py) | Bối cảnh danh mục riêng |
| [execution_capacity_research.py](execution_capacity_research.py) | Nghiên cứu khả năng thực thi |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/ANALYTICS_AND_DECISION_FEATURE_SPEC.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Không suy danh mục chưa xác nhận, không công khai holdings và không tự động định cỡ lệnh nếu thiếu điều kiện.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
