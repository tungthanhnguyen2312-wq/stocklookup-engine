# evidence — Bằng chứng và PIT

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Kiểm định nguồn gốc, định danh, thời gian, cơ sở giá/cổ phần và điều kiện sử dụng bằng chứng.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Dữ liệu nguồn, tài liệu chính thức, quan sát được giữ lại |
| **Đầu ra** | Bằng chứng có lineage và trạng thái đủ điều kiện theo mục đích |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [canonical_instrument_reconciliation.py](canonical_instrument_reconciliation.py) | Đối soát định danh |
| [evidence_qualification_tiers.py](evidence_qualification_tiers.py) | Cấp độ bằng chứng |
| [bitemporal_semantic_contract.py](bitemporal_semantic_contract.py) | Ngữ nghĩa thời gian |
| [corporate_action_events.py](corporate_action_events.py) | Sự kiện doanh nghiệp |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/market_pit_foundation_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Một dữ liệu dùng được cho nghiên cứu hiện tại không mặc nhiên đủ chuẩn PIT hoặc có quyền công khai.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
