# Stock Lookup Core

[← Trang chủ](../README.md) · [Bản đồ tài liệu](../docs/README.md)

Tám package nghiệp vụ của engine. Các README dưới đây giúp tìm đúng code và contract, không tạo thêm một tầng thẩm quyền.

| Package | Miền | Vai trò |
| :--- | :--- | :--- |
| [acquisition/](acquisition/README.md) | Thu thập dữ liệu | Thu nhận dữ liệu qua các đường nguồn được phép, kiểm soát cách ghi, giữ checkpoint và cô lập lỗi. |
| [evidence/](evidence/README.md) | Bằng chứng và PIT | Kiểm định nguồn gốc, định danh, thời gian, cơ sở giá/cổ phần và điều kiện sử dụng bằng chứng. |
| [financial/](financial/README.md) | Tài chính doanh nghiệp | Chuẩn hóa báo cáo, ngữ nghĩa ngành, kỳ, tiền tệ và tính chỉ tiêu tài chính theo dữ liệu đủ điều kiện. |
| [valuation/](valuation/README.md) | Định giá | Nghiên cứu bội số, định giá tương đối, điều kiện mẫu số và các phương pháp định giá khi đủ căn cứ. |
| [tactical/](tactical/README.md) | Thị trường và giao dịch chiến thuật | Phân tích trạng thái thị trường, động lượng, cấu trúc giá và các thiết lập giao dịch có điều kiện. |
| [decision/](decision/README.md) | Hỗ trợ quyết định và Dashboard | Tổng hợp các chiều phân tích thành bối cảnh cơ hội, lý do, rủi ro và bề mặt trình bày. |
| [portfolio/](portfolio/README.md) | Danh mục và rủi ro | Nghiên cứu danh mục, mức tập trung, cơ hội tương đối, khả năng thực thi và rủi ro. |
| [research/](research/README.md) | Nghiên cứu và phản biện | Tổ chức luận điểm, hồ sơ nghiên cứu, phản biện và delivery cho lớp nghiên cứu AI khi phù hợp. |

## Tổ chức mã nguồn

Một số module gốc và entrypoint vẫn được giữ theo compatibility contract. Không di chuyển file theo tên hoặc chỉ vì hình thức. Xem [layout registry](../config/repository_layout.json), [System Map](../docs/SYSTEM_MAP.md), [layout test](../tests/test_repository_layout.py) và [repository simplification contract](../docs/repository_root_structure_simplification_v1_contract.md).
