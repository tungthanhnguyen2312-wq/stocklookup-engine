# Stock Lookup — Vietnamese Equity Research Engine

<img align="right" src="docs/assets/stocklookup-mark.svg" width="86" alt="Stock Lookup" />

**Tự thu thập dữ liệu. Tự tính toán. Tự kiểm chứng.**

Stock Lookup là hệ thống nghiên cứu cổ phiếu Việt Nam tôi xây dựng để chủ động đầu tư, từ tích lũy dài hạn đến nhận diện cơ hội ngắn hạn, mà không phải liên tục tìm kiếm số liệu trên nhiều website hay phụ thuộc vào nhận định của người khác.

Hệ thống thu thập và lưu giữ dữ liệu từ các nguồn phù hợp, sau đó dùng Python trên máy tính cá nhân để chuẩn hóa, tính toán và phân tích. Mục tiêu là tập trung những thông tin cần thiết để hiểu doanh nghiệp, đánh giá cổ phiếu và theo dõi danh mục trong một không gian nghiên cứu nhất quán.

[![Producer CI](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml/badge.svg?branch=main)](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml)
[![Python 3.13 in CI](https://img.shields.io/badge/CI-Python%203.13-33345C)](docs/CI_AND_DEPENDENCY_TIERS.md)
[![MIT License](https://img.shields.io/badge/License-MIT-33345C)](LICENSE)

## Từ dữ liệu gốc đến góc nhìn đầu tư

![Luồng nghiên cứu của Stock Lookup: thu thập, kiểm chứng, tính toán bằng Python, trình bày kết quả và hỗ trợ quyết định. AI hỗ trợ đọc và phản biện bằng chứng.](docs/assets/research-flow.svg)

Dữ liệu thị trường, báo cáo tài chính và công bố doanh nghiệp là đầu vào. Engine chịu trách nhiệm lưu bằng chứng, xác định phạm vi và thời điểm của dữ liệu, tính các chỉ số tài chính, định giá, đặc trưng giá–khối lượng và rủi ro. Kết quả được tổ chức thành hồ sơ nghiên cứu và Dashboard để có thể xem xét trên máy cá nhân.

Việc cập nhật nguồn vẫn cần kết nối mạng và quyền truy cập phù hợp. Với dữ liệu đã lưu và đủ điều kiện, các phép tính được thực hiện tại chỗ, có thể chạy lại mà không cần tìm kiếm web hay gọi AI cho từng chỉ số.

## Stock Lookup giúp trả lời những câu hỏi nào?

| Câu hỏi đầu tư | Năng lực nghiên cứu |
| --- | --- |
| **Doanh nghiệp tốt hay xấu?** | [Phân tích tài chính](stocklookup_core/financial/README.md): tăng trưởng, chất lượng lợi nhuận, dòng tiền, hiệu quả sử dụng vốn, cấu trúc tài chính và giá trị trên mỗi cổ phiếu; phân biệt đặc thù từng nhóm ngành. |
| **Cổ phiếu rẻ hay đắt?** | [Định giá](stocklookup_core/valuation/README.md): P/E, P/B, EV và các phương pháp so sánh phù hợp; nghiên cứu P/B–ROE, lợi nhuận thặng dư và kỳ vọng hàm ý khi đủ dữ liệu, giả định. |
| **Giá và thị trường đang diễn biến thế nào?** | [Phân tích kỹ thuật](stocklookup_core/tactical/README.md): dữ liệu nến, xu hướng, cấu trúc giá, khối lượng, động lượng, bối cảnh thị trường và điều kiện xác nhận hoặc vô hiệu hóa. |
| **Đâu là cơ hội, đâu là rủi ro?** | [Bộ lọc và quyết định nghiên cứu](stocklookup_core/decision/README.md): tăng trưởng, chất lượng, định giá, cổ tức, tín hiệu chiến thuật và cảnh báo bẫy giá trị. |
| **Cổ phiếu có phù hợp với danh mục?** | [Quản trị danh mục](stocklookup_core/portfolio/README.md): tập trung, tương quan, rủi ro và sự phù hợp với luận điểm đầu tư. |
| **Điều gì đã thay đổi?** | [Hồ sơ nghiên cứu](stocklookup_core/research/README.md): lưu luận điểm, phản biện, điều kiện theo dõi và [đối chiếu với kết quả sau đó](docs/empirical_setup_outcome_calibration_contract.md). |

Mục tiêu là nghiên cứu một cổ phiếu trong bối cảnh đầy đủ, thay vì kết luận tốt/xấu hay rẻ/đắt chỉ từ một chỉ số hoặc một tín hiệu. Các phương pháp chỉ được sử dụng trong phạm vi dữ liệu phù hợp; không phải mọi chỉ tiêu đều có đủ đầu vào cho mọi mã.

## Lợi nhuận tăng, tiền có về?

Một doanh nghiệp báo lãi 100 tỷ đồng, tăng 25% so với năm trước. Nhưng dòng tiền kinh doanh giảm từ 72 xuống 60 tỷ đồng. Tỷ lệ dòng tiền kinh doanh trên lợi nhuận giảm từ 0,90 xuống 0,60.

![Ví dụ giả lập: lợi nhuận tăng từ 80 lên 100 tỷ đồng, dòng tiền kinh doanh giảm từ 72 xuống 60 tỷ đồng.](docs/assets/research-note.svg)

*Số liệu giả lập minh họa phương pháp nghiên cứu.*

Sự khác biệt này không tự động chứng minh doanh nghiệp yếu đi. Nó đặt ra những câu hỏi cần kiểm tra: khoản phải thu và hàng tồn kho có tăng không, lợi nhuận có yếu tố bất thường không, dòng tiền giảm là tạm thời hay kéo dài? Trước khi đưa kết quả vào định giá, cần hiểu chất lượng lợi nhuận và bối cảnh kinh doanh.

Đó là cách Stock Lookup kết nối những con số thành một quá trình nghiên cứu, thay vì chỉ hiển thị chúng trên bảng lọc.

## Nguyên tắc thiết kế

- **Dựa trên bằng chứng.** Có thể truy nguồn quan sát, kỳ báo cáo, đơn vị và phạm vi sử dụng.
- **Đúng thời điểm.** Khi dựng lại quá khứ (point-in-time), chỉ sử dụng thông tin có bằng chứng đã được biết tại thời điểm đó; lịch sử thu thập sau này không tự trở thành dữ liệu PIT.
- **Tính toán tái lập.** Python tính chỉ số theo quy tắc xác định. Phân biệt số liệu đủ điều kiện, giá trị ước tính, thiếu dữ liệu và chỉ tiêu không áp dụng.
- **Độc lập với nhận định bên ngoài.** AI có thể giúp đọc bằng chứng, tổng hợp và phản biện; không phải nguồn số liệu hay người quyết định thay nhà đầu tư.

## Engine và không gian nghiên cứu

| Thành phần | Vai trò |
| --- | --- |
| [Engine · Producer](stocklookup_core/README.md) | Thu thập, lưu bằng chứng, chuẩn hóa và tính toán. Đây là kho mã nguồn chính. |
| [Dashboard · LOCAL](docs/private_owner_surface_contract.md) | Không gian nghiên cứu chính trên máy cá nhân: hồ sơ doanh nghiệp, điều kiện theo dõi, định giá, thị trường và danh mục riêng. |
| [Dashboard · GitHub](https://github.com/tungthanhnguyen2312-wq/stocklookup-dashboard) | Giao diện công khai phụ với phạm vi thông tin được phép chia sẻ. |

## Tìm hiểu mã nguồn

[Bản đồ hệ thống](docs/SYSTEM_MAP.md) · [Năng lực hiện có](docs/CAPABILITIES.md) · [Trạng thái](docs/ACTIVE_STATE.md) · [Lộ trình](docs/ROADMAP_CURRENT.md)

[Bản đồ tài liệu](docs/README.md) · [Quy trình Daily](docs/DAILY_PIPELINE.md) · [Mục tiêu dự án](docs/PRODUCT_NORTH_STAR.md) · [Đóng góp](CONTRIBUTING.md)

## Phạm vi và dữ liệu

Stock Lookup là dự án nghiên cứu cá nhân, tập trung vào thị trường HOSE, HNX và UPCoM. Độ phủ, độ mới và chất lượng dữ liệu khác nhau theo nguồn, mã, kỳ và chỉ tiêu. Nghiên cứu hiện tại, số liệu proxy và kiểm định lịch sử PIT là các phạm vi riêng biệt; không dùng giá trị thiếu thay bằng 0. Những giới hạn của từng phương pháp được ghi trong [tài liệu năng lực](docs/CAPABILITIES.md) và [quy tắc bằng chứng](docs/AUTHORITY.md).

Mã nguồn được công bố theo [giấy phép MIT](LICENSE). Repository không đóng gói sẵn dữ liệu thị trường; quyền sử dụng dữ liệu tùy thuộc từng nguồn. Dữ liệu cá nhân, danh mục và dữ liệu chỉ được phép sử dụng nội bộ không xuất bản. Xem [bảo mật](SECURITY.md).

Kết quả phục vụ nghiên cứu và hỗ trợ quyết định; Stock Lookup không đặt lệnh.