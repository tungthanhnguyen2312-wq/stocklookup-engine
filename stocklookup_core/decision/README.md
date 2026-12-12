# decision — Hỗ trợ quyết định và Dashboard

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Tổng hợp các chiều phân tích thành bối cảnh cơ hội, lý do, rủi ro và bề mặt trình bày.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Kết quả từ các engine đủ điều kiện |
| **Đầu ra** | Decision packets, brief, screener và private owner surface |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [integrated_investment_decision_product.py](integrated_investment_decision_product.py) | Tổng hợp phân tích |
| [daily_integrated_decision_brief.py](daily_integrated_decision_brief.py) | Brief theo phiên |
| [vowner_fundamental_trends.py](vowner_fundamental_trends.py) | Xu hướng tài chính V-OWNER |
| [vowner_research_screen.py](vowner_research_screen.py) | Sàng lọc V-OWNER |
| [private_owner_surface.py](private_owner_surface.py) | Bề mặt local/private |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/decision_research_package_v1_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Consumer không được nâng quyền dữ liệu, thay số thiếu bằng 0 hoặc biến nghiên cứu thành lệnh mua bán.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
