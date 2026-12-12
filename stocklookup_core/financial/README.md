# financial — Tài chính doanh nghiệp

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Chuẩn hóa báo cáo, ngữ nghĩa ngành, kỳ, tiền tệ và tính chỉ tiêu tài chính theo dữ liệu đủ điều kiện.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Quan sát tài chính có kỳ, nguồn và phạm vi |
| **Đầu ra** | Canonical facts, panels, phân tích tài chính và trạng thái thiếu/xung đột |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [canonical_financial_facts.py](canonical_financial_facts.py) | Canonical facts |
| [canonical_financial_analytical_panel.py](canonical_financial_analytical_panel.py) | Panel tài chính |
| [financial_analysis_engine_v2.py](financial_analysis_engine_v2.py) | Engine phân tích V2 |
| [financial_flow_semantics_ttm_bridge.py](financial_flow_semantics_ttm_bridge.py) | Ngữ nghĩa dòng tiền và TTM |
| [financial_entity_applicability.py](financial_entity_applicability.py) | Áp dụng theo loại hình |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/financial_statement_canonical_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Không trộn hợp nhất/riêng, FY/quý hoặc đơn vị khác cơ sở. Không áp chỉ tiêu corporate máy móc cho doanh nghiệp tài chính.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
