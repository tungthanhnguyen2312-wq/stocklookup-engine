# valuation — Định giá

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Nghiên cứu bội số, định giá tương đối, điều kiện mẫu số và các phương pháp định giá khi đủ căn cứ.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Giá, số cổ phần, số liệu tài chính và bối cảnh được phép |
| **Đầu ra** | Kết quả định giá nghiên cứu, cơ sở phương pháp và trạng thái eligibility |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [relative_valuation.py](relative_valuation.py) | Định giá tương đối |
| [current_valuation_denominator_integrity.py](current_valuation_denominator_integrity.py) | Kiểm tra mẫu số |
| [historical_valuation_snapshot.py](historical_valuation_snapshot.py) | Snapshot định giá lịch sử |
| [valuation_input_readiness.py](valuation_input_readiness.py) | Độ sẵn sàng dữ liệu |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/current_state_relative_valuation_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

Không suy giá trị hợp lý, lịch sử giá hay xác suất khi chưa đủ đầu vào và cơ sở.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
