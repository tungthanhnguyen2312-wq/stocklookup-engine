<div align="center">

<img src="docs/assets/stocklookup-mark.svg" width="76" height="76" alt="Stock Lookup" />

# Stock Lookup

**Nền tảng nghiên cứu chứng khoán Việt Nam và hỗ trợ quyết định đầu tư**

*Dữ liệu có nguồn gốc · Phân tích có thể kiểm chứng · Quyết định thuộc về nhà đầu tư*

[![CI](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml/badge.svg?branch=main)](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-16835D?style=flat-square)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/CI-Python%203.13-3776AB?style=flat-square&logo=python&logoColor=white)](docs/CI_AND_DEPENDENCY_TIERS.md)
[![Data first](https://img.shields.io/badge/Data-Evidence%20first-245C73?style=flat-square)](docs/DATA_FIRST_DOCTRINE.md)
[![Local first](https://img.shields.io/badge/Research-Local%20first-7053A0?style=flat-square)](docs/private_owner_surface_contract.md)

[**Tính năng**](#tính-năng) · [**Kiến trúc**](#kiến-trúc) · [**Bắt đầu**](#bắt-đầu) · [**Cấu trúc**](#cấu-trúc) · [**Tài liệu**](#tài-liệu) · [**Lộ trình**](#lộ-trình)

</div>

---

## Tính năng

Stock Lookup nghiên cứu cổ phiếu trên HOSE, HNX và UPCoM. Thay vì chỉ đưa ra một tín hiệu mua/bán, hệ thống cung cấp bối cảnh thị trường, bằng chứng, rủi ro và những điều cần theo dõi.

| Nhóm | Năng lực nghiên cứu | Khám phá |
| :--- | :--- | :--- |
| 🌐 Thị trường | Xu hướng, độ rộng, sức mạnh ngành và dòng tiền | [Tactical](stocklookup_core/tactical/README.md) |
| 🏢 Doanh nghiệp | Báo cáo tài chính, lợi nhuận, dòng tiền và chất lượng tăng trưởng | [Financial](stocklookup_core/financial/README.md) |
| 🧮 Định giá | Bội số nghiên cứu, so sánh tương đối, phương pháp và giới hạn | [Valuation](stocklookup_core/valuation/README.md) |
| 📈 Cơ hội đầu tư | Tìm ứng viên dài hạn và ngắn hạn, điều kiện xác nhận và vô hiệu hóa | [Decision](stocklookup_core/decision/README.md) |
| 🛡️ Danh mục và rủi ro | Bối cảnh danh mục, tập trung, thanh khoản và rủi ro | [Portfolio](stocklookup_core/portfolio/README.md) |
| 🔎 Bằng chứng | Nguồn gốc, kỳ báo cáo, chất lượng và điều kiện sử dụng theo thời điểm (PIT) | [Evidence](stocklookup_core/evidence/README.md) |
| 🧠 Nghiên cứu | Hồ sơ nghiên cứu, luận điểm đối lập và lớp hỗ trợ AI | [Research](stocklookup_core/research/README.md) |
| 🖥️ Dashboard | Tổng quan, sàng lọc và khám phá kết quả nghiên cứu | [Giao diện và phạm vi dữ liệu](docs/private_owner_surface_contract.md) |

> [!NOTE]
> Danh mục trên mô tả các miền năng lực, không khẳng định mọi tính năng đã đủ dữ liệu hoặc đã được nghiệm thu production. Xem [trạng thái hiện hành](docs/ACTIVE_STATE.md), [danh mục capability](docs/CAPABILITIES.md) và [lộ trình](docs/ROADMAP_CURRENT.md). Mục tiêu dài hạn là vận hành chức năng cốt lõi không cần AI; lớp AI bổ sung không phải nguồn thẩm quyền số liệu.

## Kiến trúc

```mermaid
flowchart TB
    subgraph SRC["Nguồn dữ liệu được phép"]
        M["Dữ liệu thị trường / DNSE"]
        F["BCTC và công bố chính thức"]
        L["Nguồn nghiên cứu có cấp phép"]
    end
    A["Acquisition · Thu thập và lưu nguồn"]
    E["Evidence · Nguồn gốc · Kỳ · PIT · Điều kiện sử dụng"]
    subgraph CORE["Deterministic analytics"]
        T["Tactical / thị trường"]
        Q["Financial / doanh nghiệp"]
        V["Valuation / định giá"]
        P["Portfolio / rủi ro"]
    end
    D["Decision · Cơ hội · Luận điểm · Điều kiện"]
    B["Dashboard · Local / private"]
    R["Research · AI hỗ trợ khi phù hợp"]
    H["Nhà đầu tư · quyết định cuối cùng"]
    M --> A
    F --> A
    L --> A
    A --> E
    E --> T
    E --> Q
    E --> V
    E --> P
    T --> D
    Q --> D
    V --> D
    P --> D
    D --> B
    D --> R
    B --> H
    R --> H
```

Sơ đồ mô tả trách nhiệm logic, không phải thứ tự stage hoặc biểu đồ tiến trình production. Tham khảo [System Map](docs/SYSTEM_MAP.md), [kiến trúc pipeline](docs/PIPELINE_ARCHITECTURE.md), [Daily pipeline](docs/DAILY_PIPELINE.md) và [nguyên tắc thẩm quyền](docs/AUTHORITY.md) để biết luồng vận hành và giới hạn chính xác.

| Thành phần | Công nghệ / phương thức | Tài liệu |
| :--- | :--- | :--- |
| Lõi phân tích | Python; pandas, NumPy | [requirements.txt](requirements.txt) |
| Dữ liệu và artifacts | SQLite, Parquet, JSON; PyArrow | [System Map](docs/SYSTEM_MAP.md) |
| Báo cáo tài chính | Trích xuất tài liệu, pypdf và pipeline ngữ nghĩa | [Financial](stocklookup_core/financial/README.md) |
| Giao diện | Ứng dụng web, vật hóa bề mặt local/private | [Dashboard source](https://github.com/tungthanhnguyen2312-wq/stocklookup-dashboard) |
| Kiểm thử | pytest, GitHub Actions, Python 3.13 trong CI | [CI và dependency tiers](docs/CI_AND_DEPENDENCY_TIERS.md) |

## Bắt đầu

### Dành cho nhà đầu tư

Đọc [hướng dẫn bề mặt local/private](docs/private_owner_surface_contract.md) và [quy trình Daily](docs/DAILY_PIPELINE.md). Dashboard local cần runtime và dữ liệu phiên đã được chuẩn bị hợp lệ. GitHub Pages cũ không phải nguồn dữ liệu private; không mặc định dữ liệu trên đó còn mới.

### Dành cho người phát triển

Sau khi clone mã nguồn, có thể cài lõi kiểm thử offline trong môi trường Python 3.13 riêng (PowerShell):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-test.txt -c constraints.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_repository_layout.py
```

Lệnh trên là điểm bắt đầu cho kiểm tra cấu trúc, không phải lệnh chạy Daily hoặc cài production. Các bài kiểm thử khác có thể cần retained evidence hoặc repository phụ. Xem [CONTRIBUTING](CONTRIBUTING.md) và [CI tiers](docs/CI_AND_DEPENDENCY_TIERS.md). Không đưa secret, database hoặc dữ liệu private vào Git.

## Cấu trúc

| Đường dẫn | Vai trò |
| :--- | :--- |
| [stocklookup_core/](stocklookup_core/README.md) | Tám package nghiệp vụ chính |
| [tools/](tools/) | CLI, công cụ vận hành và kiểm thử |
| [config/](config/) | Cấu hình, quyền nguồn và quy tắc hệ thống |
| [contracts/](contracts/) | Hợp đồng máy đọc được |
| [docs/](docs/README.md) | Kiến trúc, hướng dẫn, đặc tả và lịch sử |
| [tests/](tests/) | Kiểm thử hồi quy và fixtures |
| [.github/](.github/) | CI và quy trình GitHub |
| [stocklookup.py](stocklookup.py) / [stocklookup.ps1](stocklookup.ps1) | Entrypoint hiện hữu |

Một số module nghiệp vụ và launcher vẫn ở thư mục gốc để bảo toàn các đường dẫn và hợp đồng hiện hành. Xem [quy tắc tổ chức repository](docs/repository_root_structure_simplification_v1_contract.md) và [layout registry](config/repository_layout.json).

## Tài liệu

| Tôi muốn biết… | Bắt đầu ở đây |
| :--- | :--- |
| Hệ thống đang làm được gì? | [Capability registry](docs/CAPABILITIES.md) |
| Trạng thái và việc tiếp theo? | [Active State](docs/ACTIVE_STATE.md) · [Roadmap](docs/ROADMAP_CURRENT.md) |
| Luồng xử lý và mã nguồn ở đâu? | [System Map](docs/SYSTEM_MAP.md) · [Package index](stocklookup_core/README.md) |
| Dữ liệu nào đủ điều kiện sử dụng? | [Data-first doctrine](docs/DATA_FIRST_DOCTRINE.md) · [Authority](docs/AUTHORITY.md) |
| Chạy và kiểm thử thế nào? | [Daily pipeline](docs/DAILY_PIPELINE.md) · [CI tiers](docs/CI_AND_DEPENDENCY_TIERS.md) |
| Các quyết định và mốc trước đây? | [Historical index](docs/HISTORICAL_INDEX.md) |

**[Mở toàn bộ bản đồ tài liệu →](docs/README.md)**

## Lộ trình

Định hướng sản phẩm: mở rộng nghiên cứu doanh nghiệp, chất lượng và chiều sâu dữ liệu, hỗ trợ cơ hội dài hạn và chiến thuật; cải thiện một Dashboard local dễ sử dụng và giảm phụ thuộc AI trong vận hành. Các mục tiêu không đồng nghĩa đã hoàn thành. Xem [lộ trình hiện hành](docs/ROADMAP_CURRENT.md) và [trạng thái thực tế](docs/ACTIVE_STATE.md).

Stock Lookup gồm engine này, [Dashboard source](https://github.com/tungthanhnguyen2312-wq/stocklookup-dashboard) và lớp nghiên cứu AI riêng (không công khai).

## Đóng góp, bảo mật và giấy phép

[Đóng góp](CONTRIBUTING.md) · [Quy tắc coding agent](AGENTS.md) · [Bảo mật](SECURITY.md) · [Giấy phép MIT](LICENSE)

Mã nguồn MIT không đồng nghĩa quyền phân phối dữ liệu, tài liệu hoặc dịch vụ của bên thứ ba. Tuân thủ quyền nguồn và phạm vi public/private. Không lưu secret hay raw data riêng tư trong repo.

> [!IMPORTANT]
> Stock Lookup phục vụ nghiên cứu và hỗ trợ quyết định, không bảo đảm dự báo, không tự đặt lệnh và không cung cấp khuyến nghị đầu tư cá nhân hóa. Dữ liệu thiếu hoặc chưa đủ điều kiện phải được hiển thị rõ, không thay bằng giá trị suy đoán.
