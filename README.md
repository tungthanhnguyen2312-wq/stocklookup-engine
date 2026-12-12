# Stock Lookup — Evidence-driven Vietnamese Equity Research System

<img align="right" src="docs/assets/stocklookup-mark.svg" width="86" alt="Stock Lookup" />

Stock Lookup là hệ thống nghiên cứu cổ phiếu Việt Nam độc lập do một nhà đầu tư xây dựng cho chính mình. [Mục tiêu của chủ dự án](docs/PRODUCT_NORTH_STAR.md) là hiểu doanh nghiệp để tích lũy trong 10–20 năm, theo dõi rủi ro danh mục và nhận diện cơ hội chiến thuật. Đây là dự án cá nhân, không phải dịch vụ thương mại hay bộ công cụ cài xong là có sẵn dữ liệu.

[![Producer CI](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml/badge.svg?branch=main)](https://github.com/tungthanhnguyen2312-wq/stocklookup-engine/actions/workflows/producer-ci.yml)
[![Python 3.13 in CI](https://img.shields.io/badge/CI-Python%203.13-33345C)](docs/CI_AND_DEPENDENCY_TIERS.md)
[![MIT License](https://img.shields.io/badge/License-MIT-33345C)](LICENSE)

## Lợi nhuận tăng, tiền có về?

Một doanh nghiệp báo lãi 100 tỷ đồng trong năm, tăng 25%. Cùng kỳ, dòng tiền từ hoạt động kinh doanh chỉ đạt 60 tỷ đồng. Trước khi dùng mức tăng trưởng ấy để định giá, nhà đầu tư cần kiểm tra điều gì?

![Minh họa Dashboard bằng dữ liệu giả lập. Lợi nhuận tăng từ 80 lên 100 tỷ đồng, dòng tiền kinh doanh giảm từ 72 xuống 60 tỷ đồng.](docs/assets/research-note.svg)

*Bố cục minh họa với số liệu giả lập. Không có dữ liệu cá nhân hay dữ liệu từ nhà cung cấp.*

**Kiểm tra nguồn và thời điểm.** [Engine lưu bản gốc](stocklookup_core/acquisition/README.md) và [truy nguồn từng quan sát](stocklookup_core/evidence/README.md) theo kỳ báo cáo và mục đích sử dụng. Báo cáo kết thúc ngày 31/12 có thể đến tháng 3 mới được công bố. Khi dựng lại góc nhìn tháng 1 (point-in-time, PIT), hệ thống cần bằng chứng thông tin đã có vào lúc đó. Ngày kết thúc kỳ không đủ để xác nhận.

**Đọc đúng loại báo cáo.** [Phân tích tài chính](stocklookup_core/financial/README.md) phân biệt doanh nghiệp thông thường với ngân hàng, công ty chứng khoán và bảo hiểm. Chẳng hạn, EBITDA của ngân hàng được đánh dấu *không áp dụng*, khác với *thiếu dữ liệu*. Với doanh nghiệp trong ví dụ, dòng tiền kinh doanh trên lợi nhuận sau thuế cùng năm tài chính (FY) giảm từ 0,90 xuống 0,60. Một bước tiếp theo là xem biến động khoản phải thu và hàng tồn kho.

**Đặt giá vào bối cảnh.** [Định giá](stocklookup_core/valuation/README.md) kiểm tra mẫu số của P/E, P/B và khả năng so sánh với doanh nghiệp cùng nhóm. Các phép tính dùng quy tắc xác định, có thể tính lại từ cùng đầu vào và cấu hình. [Các bộ lọc cơ hội](config/vowner_research_screen_presets.json) tách riêng tăng trưởng có dòng tiền hỗ trợ, cổ tức có nguồn chi trả và cổ phiếu giá thấp kèm cảnh báo. Bộ lọc tăng trưởng dùng 12 tháng gần nhất (TTM). Chỉ riêng ví dụ FY chưa đủ để kết luận cổ phiếu qua bộ lọc.

## Từ quan sát đến kiểm chứng

- [Theo dõi chiến thuật](stocklookup_core/tactical/README.md) đặt cấu trúc nền giá trong bối cảnh xu hướng và độ rộng thị trường, ghi rõ điều kiện xác nhận hoặc vô hiệu hóa một thiết lập.
- [Xem lại danh mục](stocklookup_core/portfolio/README.md) giúp nhận ra rủi ro tập trung và tương quan. [Hồ sơ nghiên cứu](stocklookup_core/research/README.md) lưu luận điểm và phản biện. AI có thể hỗ trợ đọc bằng chứng, còn engine chịu trách nhiệm tính số liệu.
- [Học từ kết quả](docs/empirical_setup_outcome_calibration_contract.md) bắt đầu bằng việc lưu nhận định tại thời điểm T0. Khi có dữ liệu mới, người nghiên cứu có thể xem lại bối cảnh ban đầu và đối chiếu với diễn biến sau đó. Mẫu quan sát còn hạn chế. Việc xem lại này không mô phỏng khớp lệnh hay chứng minh hiệu quả chiến lược.

## Engine và hai chế độ Dashboard

| Thành phần | Phạm vi |
| --- | --- |
| [Engine · Producer](stocklookup_core/README.md) | Kho mã này thu thập, chuẩn hóa, tính toán và tạo kết quả nghiên cứu cho các giao diện đọc. |
| [Dashboard · LOCAL](docs/private_owner_surface_contract.md) | Không gian nghiên cứu chính của chủ dự án trên máy cá nhân, cổng `8770`. Dữ liệu riêng, danh mục và các chỉ số chỉ được phép dùng nội bộ luôn ở máy cá nhân, không bao giờ công bố. |
| [Dashboard · GitHub](https://github.com/tungthanhnguyen2312-wq/stocklookup-dashboard) | Giao diện công khai phụ với dữ liệu giới hạn. Với các chỉ số V-OWNER, bản công khai chỉ thể hiện trạng thái. Cần kiểm tra ngày dữ liệu trước khi sử dụng. |

## Giới hạn dữ liệu

Dữ liệu trên HOSE, HNX và UPCoM có độ phủ khác nhau theo mã, kỳ và chỉ tiêu. Các giá trị tính từ nguồn cung cấp mang nhãn `PROVIDER_RESEARCH` chỉ phục vụ nghiên cứu hiện tại. Muốn xác nhận số liệu chính thức cần đối chiếu báo cáo gốc. Khả năng nhận dạng chữ (OCR) trên báo cáo dạng ảnh còn hạn chế.

Lịch sử [Vietstock trong bộ V-OWNER](docs/vietstock_automated_collection_stop_contract.md) hiện bắt đầu từ FY2024. Một số mã thiếu kỳ để so sánh. Ngày do nhà cung cấp ghi nhận chưa đủ để dùng cho kiểm định lịch sử PIT. [Bộ lọc](stocklookup_core/decision/README.md) không thay giá trị thiếu bằng số 0.

**Kết quả chỉ phục vụ nghiên cứu, không phải lời khuyên đầu tư. Stock Lookup không đặt lệnh.**

## Đọc tiếp

[Bản đồ tài liệu](docs/README.md) · [Năng lực hiện có](docs/CAPABILITIES.md) · [Trạng thái](docs/ACTIVE_STATE.md) · [Lộ trình](docs/ROADMAP_CURRENT.md)

Để tìm hiểu mã nguồn, bắt đầu từ [System Map](docs/SYSTEM_MAP.md) và [hướng dẫn đóng góp](CONTRIBUTING.md). [Quy trình Daily](docs/DAILY_PIPELINE.md) dành riêng cho chủ dự án và cần môi trường dữ liệu đã chuẩn bị.

[Giấy phép MIT](LICENSE) áp dụng cho mã nguồn. Quyền sử dụng và phân phối dữ liệu phụ thuộc từng nguồn. Xem [quy tắc sử dụng bằng chứng](docs/AUTHORITY.md) và [hướng dẫn bảo mật](SECURITY.md).
