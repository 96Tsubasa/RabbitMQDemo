# Bằng chứng chạy demo

Chạy từng kịch bản với tuỳ chọn mặc định để giữ tiến trình chạy tại các mốc `SCREENSHOT`. Dùng **Win + Shift + S**, lưu PNG vào `evidence/screenshots/`, rồi nhấn **Enter**. Đăng nhập RabbitMQ Management bằng `guest` / `guest` và dùng virtual host `course-demo`. Với mốc cần cả trình duyệt và log, có thể chụp hai ảnh hoặc đặt hai cửa sổ cạnh nhau.

| Mốc | Nội dung cần thấy trong ảnh | Tên tệp gợi ý |
| --- | --- | --- |
| 1 · Q1 | Ba dòng `PROCESSED` của Email, Tuition và Timetable có cùng ID, học phí 1.500.000 VND và `Courses=[INT3105]`. | `q1-fanout.png` |
| 2 · Q2 | Tab **Queues and Streams**, chọn [shared.queue](http://127.0.0.1:15672/#/queues/course-demo/shared.queue), mở **Consumers (3)**. Chụp thêm dòng `Actual distribution` và sáu delivery trên terminal. | `q2-shared-consumers.png`, `q2-shared-distribution.png` |
| 3 · Q3 | Tại điểm dừng đầu, mở [tuition.queue](http://127.0.0.1:15672/#/queues/course-demo/tuition.queue), chụp **Ready = 5**, **Unacked = 0** và **Consumers (0)** trước khi nhấn Enter. | `q3-tuition-offline.png` |
| 4 · Q3 | Tại điểm dừng thứ hai, chụp năm dòng ACK trong log `tuition-restarted` với tổng 7.000.000 VND, rồi chụp **Ready = 0** trên cùng queue. | `q3-five-processed.png`, `q3-tuition-drained.png` |
| 5 · Q4 | Chụp `Enrollment=3` và hai hash giống nhau. Trên trang [course.registration](http://127.0.0.1:15672/#/exchanges/course-demo/course.registration), mở **Bindings** để thấy bốn queue, gồm `statistics.queue`. | `q4-enrollment-and-hash.png`, `q4-statistics-binding.png` |
| 6 · Q5 | Tại điểm dừng A, chụp hai dòng `PROCESSED` có cùng ID và tổng sau cùng 3.000.000 VND. | `q5-without-idempotency.png` |
| 7 · Q5 | Tại điểm dừng B, chụp cùng ID với dòng `DUPLICATE` và tổng 1.500.000 VND. Sau khi Tuition khởi động lại, chụp thêm dòng `DUPLICATE` của chính ID đó. | `q5-with-idempotency.png`, `q5-after-restart.png` |

`evidence/runs/` nhận log của mỗi lần chạy. `summary.log` chứa kỳ vọng, kết quả thực tế và PASS/FAIL; các tệp JSON là phản hồi của Management API tại các mốc kiểm tra. Để xem log gốc trong PowerShell, dùng `Get-Content -Encoding UTF8` với tệp tương ứng từ thư mục kịch bản.

## Kết quả đã lưu

Năm kịch bản chạy trên RabbitMQ 4.4.1 và Windows PowerShell 5.1. Bốn ảnh dưới đây chụp trực tiếp giao diện RabbitMQ Management khi kịch bản đang dừng tại mốc chụp. Bảng trên chỉ dẫn cách chụp các màn hình terminal từ những lần chạy tiếp theo.

| Kịch bản | Kết quả đã xác minh | Log và ảnh |
| --- | --- | --- |
| Q1 | Cùng một ID xuất hiện trong ba log subscriber. | [Log Q1](verified/q1/summary.log) |
| Q2 | Sáu tin được ACK một lần mỗi tin. Phân phối quan sát được nằm trong log. | [Log Q2](verified/q2/summary.log) · [Ba consumer](screenshots/q2-shared-consumers.png) |
| Q3 | Năm tin sẵn sàng khi Tuition offline. Sau khi khởi động lại, queue trống và tổng học phí là 7.000.000 VND. | [Log Q3](verified/q3/summary.log) · [Trước](screenshots/q3-tuition-offline.png) · [Sau](screenshots/q3-tuition-drained.png) |
| Q4 | Bốn binding, `Enrollment=3` và hai hash SHA-256 trùng nhau. | [Log Q4](verified/q4/summary.log) · [Bốn binding](screenshots/q4-statistics-binding.png) |
| Q5 | Lần A đạt 3.000.000 VND. Lần B giữ 1.500.000 VND sau hai lần gửi lại, gồm lần sau khởi động lại. | [Log Q5](verified/q5/summary.log) |

Đã chạy [9 unit test](verified/unit-tests.log), [thử nghiệm queue tạm](verified/temporary-queue.log) và [kiểm tra bổ sung trên broker](verified/broker-edge-cases.log) cho tin không có đích, tin JSON lỗi, gửi lại đúng bytes và reset khi có subscriber hoạt động.
