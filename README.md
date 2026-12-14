# Demo Publisher–Subscriber với RabbitMQ

Demo minh họa quy trình đăng ký học phần. Registration Service phát sự kiện lên RabbitMQ. Email mô phỏng gửi xác nhận, Tuition cộng học phí, Timetable lưu lịch học và Statistics đếm số sinh viên theo học phần. Mỗi dịch vụ chạy trong một tiến trình Python riêng trên Windows. RabbitMQ chạy trong Docker.

## Kiến trúc

```mermaid
flowchart LR
    P["Registration Service"] -->|JSON| E["Fanout · course.registration"]
    P --- H[("SQLite · lịch sử phát")]
    E --> EQ["email.queue"] --> EM["Email Service"]
    E --> TQ["tuition.queue"] --> TU["Tuition Service"] --> TD[("SQLite · học phí")]
    E --> RQ["timetable.queue"] --> TT["Timetable Service"] --> RD[("SQLite · lịch học")]
    E -. "binding thêm ở Q4" .-> SQ["statistics.queue"]
    SQ --> ST["Statistics Service"] --> SD[("SQLite · số sinh viên")]
```

Publisher chỉ cần biết tên exchange và cấu trúc sự kiện. **Binding** nối exchange với queue. **Fanout** gửi một bản sao của mỗi sự kiện đến từng queue đang được bind. Chạy `setup_topology.py` trước khi phát sự kiện để cả ba queue gốc nhận được bản sao ngay cả khi các subscriber chưa khởi động. Statistics tự tạo binding khi khởi động và nhận các sự kiện phát từ thời điểm đó. [RabbitMQ Exchanges](https://www.rabbitmq.com/docs/exchanges)

Q2 dùng exchange riêng `course.registration.shared` với duy nhất `shared.queue`. Ba dịch vụ cùng đọc queue này. Trong lần giao thành công, mỗi thông điệp được một consumer xử lý. Thứ tự và số lượng từng consumer nhận có thể thay đổi giữa các lần chạy.

## Cấu trúc dự án

```text
RabbitMQDemo/
├── docker-compose.yml, rabbitmq.conf   # RabbitMQ 4 + Management
├── registration.py                    # Publisher, phát theo lô và gửi lại
├── email_service.py, tuition_service.py
├── timetable_service.py, statistics_service.py
├── event.py, demo_common.py, management.py
├── setup_topology.py, reset_demo.py
├── temporary_queue_demo.py            # Thử nghiệm bổ sung cho Q3
├── scripts/                           # demo_q1.ps1 đến demo_q5.ps1
├── run_demo.py                        # Khởi chạy, kiểm tra và lưu log
├── tests/                             # unittest
├── state/                             # SQLite, được tạo khi cần
└── evidence/                          # Log, JSON từ broker và hướng dẫn chụp ảnh
```

## Cài đặt trên Windows

Cần Windows 11, Windows PowerShell 5.1 hoặc PowerShell 7, Python 3.11 trở lên, Docker Desktop chạy Linux containers và Docker Compose v2 trở lên. Cổng 5672 và 15672 trên máy phải còn trống.

Mở PowerShell tại thư mục gốc của dự án và chạy các lệnh sau. Đường dẫn trực tiếp đến Python trong venv dùng được trong mọi terminal mà không cần kích hoạt venv.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
docker compose ps
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Nếu máy dùng lệnh `python` thay cho `py`, dùng `python -m venv .venv` ở dòng đầu. Mở [RabbitMQ Management](http://127.0.0.1:15672/), đăng nhập `guest` / `guest` và chọn virtual host `course-demo`. Compose chỉ mở cổng AMQP 5672 và Management 15672 trên `127.0.0.1`. Dùng `docker compose stop` để dừng broker và giữ dữ liệu trong volume.

## Chạy năm câu hỏi

Chạy từng lệnh trong cùng cửa sổ PowerShell. Mỗi kịch bản bắt đầu từ trạng thái sạch, chờ Management API báo đủ consumer và đối chiếu kết quả với log xử lý thật. Khi thấy `SCREENSHOT`, giữ nguyên cửa sổ, chụp bằng **Win + Shift + S** rồi nhấn **Enter**. Thêm `-NoPause` vào lệnh khi chạy tự động. Script in `PASS` hoặc `FAIL`, trả mã thoát tương ứng và dừng các tiến trình con do chính nó tạo.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo_q1.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo_q2.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo_q3.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo_q4.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo_q5.ps1
```

Có thể thay `powershell.exe` bằng `pwsh` nếu đã cài PowerShell 7. Mỗi lần chạy tạo một thư mục `evidence/runs/qN-<thời điểm>` chứa `summary.log`, log từng dịch vụ và các phản hồi JSON từ Management API.

| Câu | Kết quả dự kiến | Vị trí chụp |
| --- | --- | --- |
| Q1 | Cùng một `event_id` ở cả ba dịch vụ. Tuition cộng 1.500.000 VND và Timetable có `INT3105`. | Terminal tại điểm dừng, giữ đủ ba dòng `PROCESSED`. |
| Q2 | Sáu ID khác nhau, mỗi ID xuất hiện trong một log xử lý. Script đếm phân phối thực tế. | Dòng `Actual distribution` và mục **Consumers (3)** của [shared.queue](http://127.0.0.1:15672/#/queues/course-demo/shared.queue). |
| Q3 | Trước khi khởi động lại Tuition có **Ready = 5**, **Consumers (0)**. Sau đó có năm ACK, **Ready = 0** và tổng 7.000.000 VND. | [tuition.queue](http://127.0.0.1:15672/#/queues/course-demo/tuition.queue) ở điểm dừng đầu. Ở điểm dừng sau chụp thêm log `tuition-restarted` và trạng thái queue trống. |
| Q4 | Statistics đạt `Enrollment=3`, các subscriber gốc vẫn xử lý, hai giá trị SHA-256 giống nhau. | Log và mục **Bindings** của [course.registration](http://127.0.0.1:15672/#/exchanges/course-demo/course.registration), gồm `statistics.queue`. |
| Q5 | Cùng ID được gửi lại. Lần A cộng thành 3.000.000 VND. Lần B nhận diện `DUPLICATE` và giữ 1.500.000 VND, kể cả sau khi khởi động lại Tuition. | Log ở cả ba điểm dừng. Giữ ID, trạng thái và tổng tiền trong khung ảnh. |

Tên tệp và checklist chi tiết nằm trong [evidence/README.md](evidence/README.md).

## Chạy thủ công trong các terminal riêng

Mở các terminal tại thư mục gốc. Dừng các subscriber cũ bằng **Ctrl+C** trước mỗi lần reset. Reset xóa các queue và exchange có tên cố định của demo trong `course-demo` cùng các tệp SQLite tương ứng trong `state/`. Công cụ từ chối khi phát hiện subscriber của demo đang chạy và giữ lại các log, ảnh, container và volume.

```powershell
.\.venv\Scripts\python.exe reset_demo.py --yes
.\.venv\Scripts\python.exe setup_topology.py
```

Chạy mỗi dòng sau ở một terminal riêng. Đợi cả ba dịch vụ in `READY` rồi phát sự kiện ở terminal thứ tư.

```powershell
.\.venv\Scripts\python.exe email_service.py
.\.venv\Scripts\python.exe tuition_service.py
.\.venv\Scripts\python.exe timetable_service.py
.\.venv\Scripts\python.exe registration.py SV001 INT3105 3
```

**Q2.** Sau khi reset, chạy các lệnh sau. Kiểm tra mục **Consumers (3)** trước khi chạy lệnh phát theo lô.

```powershell
.\.venv\Scripts\python.exe setup_topology.py --shared
.\.venv\Scripts\python.exe email_service.py --shared
.\.venv\Scripts\python.exe tuition_service.py --shared
.\.venv\Scripts\python.exe timetable_service.py --shared
.\.venv\Scripts\python.exe registration.py --shared --batch SV001 INT3105 3 --batch SV002 INT3105 3 --batch SV003 INT3105 3 --batch SV004 INT3105 3 --batch SV005 INT3105 3 --batch SV006 INT3105 3
```

**Q3.** Reset, chạy topology và ba subscriber gốc. Nhấn **Ctrl+C** riêng ở Tuition, giữ broker, Email và Timetable chạy. Phát theo lô, mở trang `tuition.queue` và chụp khi có năm tin sẵn sàng. Chạy lại `tuition_service.py` để cộng 14 tín chỉ thành 7.000.000 VND.

```powershell
.\.venv\Scripts\python.exe registration.py --batch SV001 COURSE01 3 --batch SV001 COURSE02 2 --batch SV001 COURSE03 3 --batch SV001 COURSE04 4 --batch SV001 COURSE05 2
```

**Q4.** Reset và chạy ba subscriber gốc. Tính hash trước khi mở terminal Statistics, đợi Statistics in `READY`, rồi phát lô và tính lại hash ở terminal publisher.

```powershell
(Get-FileHash .\registration.py -Algorithm SHA256).Hash
.\.venv\Scripts\python.exe statistics_service.py
.\.venv\Scripts\python.exe registration.py --batch SV001 INT3105 3 --batch SV002 INT3105 3 --batch SV003 INT3105 3
(Get-FileHash .\registration.py -Algorithm SHA256).Hash
```

**Q5.** Reset; trong mỗi thử nghiệm chỉ cần chạy Tuition vì nó tự khai báo queue và binding. Dùng `--no-idempotency` cho A. Phát và chép ID từ dòng `PUBLISHED` vào biến `$eventId`, rồi gửi lại. Dừng Tuition, reset, khởi động ở chế độ mặc định và lặp lại với ID mới cho B. Sau B, dừng và khởi động Tuition lần nữa, giữ nguyên SQLite và gửi lại ID của B.

```powershell
.\.venv\Scripts\python.exe tuition_service.py --no-idempotency  # A
.\.venv\Scripts\python.exe tuition_service.py                  # B, sau khi reset
.\.venv\Scripts\python.exe registration.py SV001 INT3105 3
$eventId = Read-Host 'Nhap event_id tu dong PUBLISHED'
.\.venv\Scripts\python.exe registration.py --resend $eventId
```

## Hành vi khi dừng dịch vụ và khi gửi lại

- **Subscriber offline.** Broker vẫn nhận và giữ thông điệp trong queue đã bind. Khi subscriber trở lại, nó tiếp tục đọc các tin đang chờ. Q3 kiểm tra tình huống này.
- **Broker khởi động lại.** Durable exchange, durable queue và binding giữa chúng có thể phục hồi từ dữ liệu broker. Demo đánh dấu thông điệp là persistent và chờ publisher confirm. Giữ volume Compose khi dừng hoặc khởi động lại broker. Tin chưa được confirm có thể ở trạng thái chưa xác định, nên khi cần thử lại, dùng ID đã lưu. [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues)
- **Publisher confirm và manual ACK.** Broker xác nhận việc nhận bản phát. `mandatory=True` phát hiện khi sự kiện không vào được queue nào. Consumer gửi ACK riêng sau khi xử lý, với `prefetch_count=1` để mỗi consumer giữ tối đa một delivery chưa ACK. JSON sai cấu trúc bị reject với `requeue=no`. Lỗi SQLite khiến dịch vụ NACK để hàng đợi giữ tin và thoát, cho phép khởi động lại sau khi sửa lỗi. [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) · [Pika BlockingChannel](https://pika.readthedocs.io/en/stable/modules/adapters/blocking.html)
- **Idempotency.** Publisher lưu nguyên bytes JSON và exchange trước khi gửi, rồi đánh dấu lịch sử khi broker confirm. `--resend` đọc lại đúng bản ghi đó. Tuition lưu `event_id` và cộng 500.000 VND mỗi tín chỉ trong cùng giao dịch SQLite, rồi mới ACK. Nếu delivery lặp lại sau khi commit, khóa `event_id` giữ tổng không đổi. Timetable và Statistics dùng khóa ghép sinh viên–học phần.

Thử nghiệm bổ sung chạy bằng `.\.venv\Scripts\python.exe temporary_queue_demo.py`. Queue riêng có tên do broker sinh và có một tin persistent đang chờ. Consumer nhận tin và đóng kết nối khi chưa ACK. Lần kiểm tra tiếp theo nhận mã 404 vì queue đã bị xóa. Queue bền có tên cố định giữ các tin còn chờ và có thể giao lại tin chưa ACK khi consumer ngắt kết nối.

## Xử lý sự cố

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Compose không kết nối được engine hoặc báo cổng đã dùng | Mở Docker Desktop, dùng Linux containers, chạy `docker compose ps` và kiểm tra cổng bằng `Get-NetTCPConnection -LocalPort 5672,15672 -ErrorAction SilentlyContinue`. |
| Kết nối AMQP hoặc HTTP lỗi | Chờ `healthy` trong `docker compose ps`. Xem `docker compose logs rabbitmq` và kiểm tra virtual host `course-demo`. |
| Publisher báo `UNROUTABLE` | Chạy `setup_topology.py` cho chế độ thường, hoặc `setup_topology.py --shared` cho Q2. Kiểm tra đúng exchange rồi dùng `--resend` với ID được in. |
| Reset từ chối hoặc số liệu khác dự kiến | Dừng các subscriber thủ công, kiểm tra consumer count ở giao diện quản trị và chạy lại từng kịch bản. Các kịch bản dùng cùng virtual host nên chạy lần lượt. |
| PowerShell chặn chạy script hoặc Python thiếu Pika | Dùng lệnh `powershell.exe -ExecutionPolicy Bypass -File ...` ở trên và cài lại `requirements.txt` bằng Python trong venv. |
