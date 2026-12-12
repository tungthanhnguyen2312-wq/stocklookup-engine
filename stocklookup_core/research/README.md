# research — Nghiên cứu và phản biện

[← Package index](../README.md) · [Trang chủ](../../README.md) · [Tài liệu](../../docs/README.md)

Tổ chức luận điểm, hồ sơ nghiên cứu, phản biện và delivery cho lớp nghiên cứu AI khi phù hợp.

| | Nội dung |
| :--- | :--- |
| **Đầu vào** | Bằng chứng và kết quả phân tích được phép |
| **Đầu ra** | Hồ sơ, brief, câu hỏi nghiên cứu và handoff có lineage |

## Các điểm bắt đầu trong code

| Module | Vai trò |
| :--- | :--- |
| [qualified_research_brief.py](qualified_research_brief.py) | Brief nghiên cứu |
| [persistent_research_dossier.py](persistent_research_dossier.py) | Hồ sơ nghiên cứu |
| [evidence_bound_ai_research_human_review.py](evidence_bound_ai_research_human_review.py) | Review có bằng chứng |
| [ai_handoff_publication.py](ai_handoff_publication.py) | Phân phối AI handoff |

## Tài liệu và kiểm thử

[Contract / tài liệu liên quan](../../docs/research_workflow_package_v1_contract.md) · [System Map](../../docs/SYSTEM_MAP.md) · [Capabilities](../../docs/CAPABILITIES.md) · [Tests](../../tests/)

AI bổ sung giải thích và phản biện, không tự tạo numerical authority hoặc dữ liệu thiếu.

Danh sách module trên là điểm bắt đầu, không phải inventory toàn bộ. Trạng thái thực thi và authority xem theo [AGENTS](../../AGENTS.md) và [Authority](../../docs/AUTHORITY.md).
