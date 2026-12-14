# Tài liệu Stock Lookup

[← Trang chủ](../README.md) · [Bản đồ mã nguồn](../stocklookup_core/README.md)

Bản đồ điều hướng các tài liệu hiện có; không thay thế native roadmap, contracts hoặc code.

## Bắt đầu theo nhu cầu

| Nhu cầu | Tài liệu |
| :--- | :--- |
| Hiểu sản phẩm và tính năng | [Product North Star](PRODUCT_NORTH_STAR.md) · [Analytics & Decision Feature Spec](ANALYTICS_AND_DECISION_FEATURE_SPEC.md) · [Capabilities](CAPABILITIES.md) |
| Biết hiện trạng | [Active State](ACTIVE_STATE.md) · [Roadmap Current](ROADMAP_CURRENT.md) |
| Hiểu kiến trúc | [System Map](SYSTEM_MAP.md) · [Pipeline Architecture](PIPELINE_ARCHITECTURE.md) |
| Hiểu chất lượng dữ liệu | [Data First](DATA_FIRST_DOCTRINE.md) · [Authority](AUTHORITY.md) |
| Daily và không gian riêng của chủ dự án | [Daily Pipeline](DAILY_PIPELINE.md) · [Local Dashboard](private_owner_surface_contract.md) |
| Phát triển và kiểm thử | [AGENTS](../AGENTS.md) · [Contributing](../CONTRIBUTING.md) · [CI tiers](CI_AND_DEPENDENCY_TIERS.md) |
| Tra cứu lịch sử | [Historical Index](HISTORICAL_INDEX.md) |

## Theo phân hệ

| Chủ đề | Tài liệu và code |
| :--- | :--- |
| Thu thập dữ liệu | [acquisition](../stocklookup_core/acquisition/README.md) · [Tài liệu liên quan](DAILY_PIPELINE.md) |
| Bằng chứng và PIT | [evidence](../stocklookup_core/evidence/README.md) · [Tài liệu liên quan](market_pit_foundation_contract.md) |
| Tài chính doanh nghiệp | [financial](../stocklookup_core/financial/README.md) · [Tài liệu liên quan](financial_statement_canonical_contract.md) |
| Định giá | [valuation](../stocklookup_core/valuation/README.md) · [Tài liệu liên quan](current_state_relative_valuation_contract.md) |
| Thị trường và giao dịch chiến thuật | [tactical](../stocklookup_core/tactical/README.md) · [Tài liệu liên quan](tactical_research_package_v1_contract.md) |
| Hỗ trợ quyết định và Dashboard | [decision](../stocklookup_core/decision/README.md) · [Tài liệu liên quan](decision_research_package_v1_contract.md) |
| Danh mục và rủi ro | [portfolio](../stocklookup_core/portfolio/README.md) · [Tài liệu liên quan](ANALYTICS_AND_DECISION_FEATURE_SPEC.md) |
| Nghiên cứu và phản biện | [research](../stocklookup_core/research/README.md) · [Tài liệu liên quan](research_workflow_package_v1_contract.md) |

## Kiểm chứng một kết quả

- [Quyền sử dụng dữ liệu V-OWNER](vietstock_automated_collection_stop_contract.md) · [Phạm vi hiển thị LOCAL và công khai](private_owner_surface_contract.md)
- [Tiêu chí lọc cơ hội](../config/vowner_research_screen_presets.json) · [Điều kiện đối chiếu kết quả sau T0](empirical_setup_outcome_calibration_contract.md)

## Tài liệu lịch sử

[STATE](STATE.md), [ROADMAP](ROADMAP.md), [DECISIONS](DECISIONS.md) và [internal/](internal/) bảo toàn lịch sử, lý do và evidence. Bắt đầu từ [Historical Index](HISTORICAL_INDEX.md) thay vì đọc toàn bộ lịch sử. [ROADMAP_STATE.json](ROADMAP_STATE.json) là machine state; tuân thủ cách truy vấn trong [AGENTS](../AGENTS.md).
