# Demo Publisher–Subscriber với RabbitMQ

Publisher gửi sự kiện đăng ký học phần đến exchange fanout `course.registration`. RabbitMQ chuyển một bản sao đến mỗi queue đã bind. Email, Tuition, Timetable và Statistics chạy trong các tiến trình Python riêng. Trong chế độ `--shared`, ba dịch vụ gốc cùng đọc một queue trên exchange `course.registration.shared`.

## Cài đặt và khởi động

Cần Python 3.11 trở lên và Docker Desktop dùng Linux containers. Mở PowerShell tại thư mục dự án.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
docker compose up -d
```

Mở [RabbitMQ Management](http://127.0.0.1:15672), đăng nhập `guest` / `guest` và chọn virtual host `course-demo`. Trong mỗi terminal mới, chạy lại lệnh kích hoạt venv. Nếu PowerShell chặn lệnh kích hoạt, thay `python` bằng `.\.venv\Scripts\python.exe`.

## Chạy thủ công

Mở một terminal cho mỗi lệnh cần dùng. Chờ các subscriber in `Ready` trước khi phát để các queue đã được tạo và bind. Trong menu publisher, chọn **1** để nhập sinh viên, học phần và số tín chỉ, **2** để dán `event_id` đã phát trong chính phiên đó, **3** để thoát.

```powershell
python email_service.py
python tuition_service.py
python timetable_service.py
python publisher.py
```

### Q1 · Fanout

Chạy Email, Tuition, Timetable và publisher. Phát `23020112 / INT3105 / 3`. 

Kết quả: Ba terminal có cùng ID, email xác nhận, học phí 1.500.000 VND và lịch có `INT3105`.

![q1_finish](./evidence/screenshots/q1_finish.png)

#### Kết luận: Khi đăng ký 1 môn thì toàn bộ các chương trình Email, Học phí và Thời khóa biểu đều nhận được thông báo vì Fanout Exchange phân phối một bản sao của thông báo đến mỗi hàng đợi riêng đã được binding với exchange.

### Q2 · Shared queue

Dừng các tiến trình cũ. Chạy `python email_service.py --shared`, `python tuition_service.py --shared` và `python timetable_service.py --shared` trong ba terminal. Mở [shared.queue](http://127.0.0.1:15672/#/queues/course-demo/shared.queue) và chờ **Consumers (3)**. Chạy `python publisher.py --shared` và dùng mục **1** ba lần tạo ba sự kiện với ID khác nhau, với `23020112`, cùng học phần `INT3105` và 3 tín chỉ.

Kết quả: Mỗi sự kiện chỉ được chuyển đến xử lý tại 1 trong 3 tiến trình Subscriber. Ảnh minh chứng cho thấy Publisher đã gửi 3 sự kiện, còn mỗi tiến trình xử lý 1 sự kiện riêng biệt với ID khác nhau.

![q2_finish](./evidence/screenshots/q2_finish.png)

#### Kết luận: Nếu cả ba chương trình cùng đọc một hàng đợi thì trong điều kiện hoạt động bình thường, mỗi thông báo chỉ được xử lý bởi một trong ba chương trình. Nguyên nhân là RabbitMQ phân phối thông báo trong cùng một hàng đợi giữa các consumer theo cơ chế Competing Consumers, thay vì tạo một bản sao cho mỗi consumer. Khi một thông báo được xử lý thành công và ACK, nó sẽ được loại bỏ khỏi hàng đợi.

### Q3 · Tuition offline

Chạy ba subscriber gốc ở chế độ thường. Khi Tuition báo `Ready`, nhấn **Ctrl+C** chỉ ở terminal Tuition. Giữ nguyên RabbitMQ và hai subscriber còn lại. Dùng publisher thường để phát năm sự kiện cho `23020112`.

| Học phần | Tín chỉ |
| --- | --- |
| COURSE01 | 3 |
| COURSE02 | 2 |
| COURSE03 | 3 |
| COURSE04 | 4 |
| COURSE05 | 2 |

Kết quả: 2 tiến trình email_service.py và timetable_service.py vẫn xử lý sự kiện nhận được bình thường. Các sự kiện trong tuition.queue vẫn đang được giữ lại.

![q3_tuition_off](./evidence/screenshots/q3_tuition_off.png)

Chạy lại `python tuition_service.py`. 

Kết quả: Tiến trình tuition_service.py lần lượt xử lý 5 sự kiện nhận từ tuition.queue, tổng 7.000.000 VND và queue đã về **Ready = 0**. Queue bền vẫn giữ binding khi consumer ngắt kết nối. Consumer gửi ACK sau khi xử lý và publisher gửi thông điệp ở chế độ persistent.

![q3_tuition_on](./evidence/screenshots/q3_tuition_on.png)

#### Kết luận: Tắt chương trình Học phí, đăng ký năm môn rồi bật lại, chương trình vẫn nhận đủ năm thông báo vì hàng đợi `tuition.queue` đã được tạo và binding với exchange, đồng thời không bị xóa khi consumer ngắt kết nối. RabbitMQ lưu các thông báo trong hàng đợi cho đến khi chương trình hoạt động trở lại. Ngoài ra, sử dụng durable queue, persistent message và manual ACK giúp tăng độ tin cậy của quá trình truyền nhận thông báo.

### Q4 · Thêm Statistics

Khởi động ba subscriber gốc và publisher thường. Nếu `statistics.queue` còn từ lần trước, dừng Statistics và xóa riêng queue đó theo hướng dẫn bên dưới. Giữ publisher đang chạy, mở terminal mới và chạy `python statistics_service.py`. Sau `Ready`, phát `23020112`, `23020113` và `23020114`, mỗi người đăng ký `INT3105` với 3 tín chỉ. 

Kết quả: Tổng `Enrollment=3`, các chương trình đều chạy bình thường.

![q4_finish](./evidence/screenshots/q4_finish.png)

#### Kết luận: Muốn thêm chương trình Thống kê sĩ số từng môn, không cần phải sửa chương trình Đăng ký. Chỉ cần tạo hàng đợi `statistics.queue`, binding với exchange `course.registration` đã có sẵn và cho chương trình mới nhận thông báo từ hàng đợi này.

### Q5 · Gửi trùng

1. Xóa tin cũ trong `tuition.queue`. Chạy `python tuition_service.py --no-idempotency` và publisher thường. Phát `23020112 / INT3105 / 3`, chép ID, rồi dùng mục **2** với cùng ID. 

Kết quả: Tổng học phí là 3.000.000 VND sau khi gửi lại sự kiện cũ.

![q5_no_idempotency](./evidence/screenshots/q5_no_idempotency.png)

2. Dừng Tuition và publisher, xóa tin cũ trong `tuition.queue`, rồi chạy lại cả hai. Lần này dùng `python tuition_service.py`. Phát một sự kiện mới với cùng thông tin và gửi lại ID mới thêm một lần. 

Kết quả: Chương trình phát hiện `[DUPLICATE]` và tổng 1.500.000 VND.

![q5_fix](./evidence/screenshots/q5_fix.png)

#### Kết luận: Một thông báo bị gửi 2 lần: học phí bị cộng 2 lần nếu không xử lý đúng cách. Cách sửa: Áp dụng Subscriber idempotent, chương trình tính học phí lưu 1 tập hợp set các ID của sự kiện đã xử lý, mỗi khi chương trình nhận được sự kiện mới thì kiểm tra ID trong tập hợp này. Nếu ID đã tồn tại thì bỏ qua việc cộng học phí, nếu chưa tồn tại thì xử lý sự kiện và lưu ID vào tập hợp.
