# Website đặt vé xem phim (FastAPI + MySQL)

Website đặt vé xem phim gồm trang khách hàng và trang quản trị rạp.
Backend viết bằng Python FastAPI, database là MySQL, kết nối bằng
`mysql-connector-python` với SQL thuần.
Frontend là HTML, CSS và JavaScript thuần, giao tiếp với backend qua REST API.

## 1. Cấu trúc thư mục

```
cinema/
├── .env.example            mẫu biến môi trường (chép thành .env)
├── requirements.txt        thư viện Python
├── app/                    BACKEND
│   ├── main.py             khởi động FastAPI, đăng ký router, phục vụ giao diện
│   ├── config.py           đọc cấu hình từ .env
│   ├── db.py               kết nối MySQL, hàm query_all / query_one / transaction
│   ├── schemas.py          kiểm tra dữ liệu gửi lên (họ tên, SĐT, ghế, bình luận...)
│   ├── security.py         băm mật khẩu bcrypt, token JWT, phân quyền, chống spam
│   ├── utils.py            hàm phụ (đổi datetime, Decimal sang JSON...)
│   ├── services/
│   │   └── booking_service.py   giữ ghế, đặt vé, hủy vé (transaction + khóa)
│   └── routers/            mỗi file là một nhóm API
│       ├── movies.py  showtimes.py  bookings.py  comments.py      (khách hàng)
│       └── admin_auth.py  admin_movies.py  admin_showtimes.py
│           admin_bookings.py  admin_comments.py  admin_reports.py (quản trị)
├── database/
│   ├── schema.sql          tạo 10 bảng (chạy lại = xóa và tạo lại)
│   ├── seed.sql            dữ liệu mẫu: giá, 2 phòng, 96 ghế, 8 phim, 63 suất
│   └── du_lieu_mau.json    dữ liệu gốc dùng để sinh seed.sql
├── scripts/
│   ├── init_db.py          tạo database + bảng + dữ liệu mẫu (+ tài khoản admin)
│   ├── create_admin.py     tạo / đổi mật khẩu tài khoản quản trị
│   ├── seed_demo.py        tạo vé và bình luận mẫu để xem báo cáo
│   ├── smoke_test.py       kiểm tra tự động 28 nghiệp vụ qua API
│   ├── gen_seed.py         sinh lại seed.sql từ file JSON
│   └── gen_posters.py      sinh poster mẫu
├── static/                 FRONTEND
│   ├── index.html  movies.html  movie.html  showtimes.html
│   ├── seats.html  confirm.html  lookup.html  ticket.html
│   ├── admin/              login, dashboard, phim, suất chiếu, vé, bình luận, báo cáo
│   ├── css/  js/  posters/  uploads/
└── deploy/                 file cấu hình mẫu khi đưa lên hosting
```

## 2. Chạy trên máy (macOS, Windows, Linux)

Yêu cầu: Python 3.10 trở lên, MySQL 8.0 trở lên.

### Bước 1. Tạo tài khoản MySQL riêng cho dự án

Mở MySQL bằng tài khoản root (`mysql -u root -p` hoặc MySQL Workbench), chạy:

```sql
CREATE DATABASE cinema_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'cinema_user'@'localhost' IDENTIFIED BY 'mat_khau_cua_ban';
GRANT ALL PRIVILEGES ON cinema_db.* TO 'cinema_user'@'localhost';
FLUSH PRIVILEGES;
```

### Bước 2. Cài thư viện Python

```bash
cd cinema
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Bước 3. Tạo file .env

```bash
cp .env.example .env              # Windows: copy .env.example .env
```

Mở `.env` và điền:
- `DB_USER`, `DB_PASSWORD`: tài khoản MySQL ở bước 1.
- `JWT_SECRET`: chạy `python -c "import secrets; print(secrets.token_hex(32))"` rồi dán kết quả vào.
- `ADMIN_PASSWORD`: mật khẩu cho tài khoản quản trị đầu tiên (ít nhất 8 ký tự).

### Bước 4. Khởi tạo database

```bash
python scripts/init_db.py --shift-to-today --demo
```

- `--shift-to-today`: dữ liệu mẫu có lịch chiếu 01/12 đến 07/12/2026. Tùy chọn này dời lịch để bắt đầu từ hôm nay, nhờ vậy luôn có suất để đặt thử.
- `--demo`: thêm vé và bình luận mẫu để dashboard và báo cáo có số liệu. Bỏ tùy chọn này nếu muốn database sạch.
- Chạy lại lệnh này bất cứ lúc nào để đưa database về trạng thái ban đầu.

Sau khi tạo xong tài khoản admin, nên xóa giá trị `ADMIN_PASSWORD` trong `.env`.

### Bước 5. Chạy server

```bash
uvicorn app.main:app --reload
```

Mở trình duyệt:
- Trang khách hàng: http://127.0.0.1:8000
- Trang quản trị: http://127.0.0.1:8000/admin/
- Tài liệu và thử API: http://127.0.0.1:8000/docs

### Bước 6. Kiểm tra tự động

Mở terminal thứ hai (server vẫn đang chạy):

```bash
source venv/bin/activate
ADMIN_USERNAME=admin ADMIN_PASSWORD=mat_khau_admin python scripts/smoke_test.py
```

Kết quả mong đợi: `28 đạt, 0 lỗi`. Script kiểm tra giữ ghế, đặt trùng (409),
đặt đồng thời 5 người cùng một ghế, hủy vé, kiểm tra dữ liệu sai, phân quyền quản trị...

## 3. Dữ liệu đi như thế nào

Ví dụ khi khách bấm "Xác nhận đặt vé":

1. `static/js/confirm.js` gửi `POST /api/bookings` với JSON gồm `showtime_id`,
   `customer_name`, `phone`, `seats` (chỉ mã ghế, không gửi giá) và `hold_token`.
2. FastAPI kiểm tra dữ liệu bằng `BookingRequest` trong `app/schemas.py`
   (họ tên 1-100 ký tự, SĐT 10 số bắt đầu bằng 0, ít nhất 1 ghế). Sai thì trả 422.
3. `app/routers/bookings.py` gọi `booking_service.create_booking()`.
4. Trong một transaction MySQL:
   - `SELECT ... FROM showtimes WHERE id = ? FOR UPDATE` khóa suất chiếu, nên các
     yêu cầu đặt cùng suất phải xếp hàng, không thể cùng lúc chiếm một ghế.
   - Kiểm tra suất chưa bắt đầu, ghế tồn tại, ghế chưa bán, ghế không bị người khác giữ.
     Chỉ cần một ghế vướng là trả 409 và không lưu gì cả.
   - Tính tiền từ bảng `prices`, sinh mã vé 8 ký tự ngẫu nhiên.
   - Ghi `bookings` và `booking_seats`, xóa các dòng giữ ghế, rồi `COMMIT`.
5. Server trả JSON thông tin vé, trình duyệt chuyển sang `ticket.html?code=...`.

## 4. Các quyết định thiết kế quan trọng

| Yêu cầu | Cách làm |
|---|---|
| Một ghế chỉ bán cho một vé còn hiệu lực | `booking_seats.is_active` = 1 khi vé còn hiệu lực, NULL khi đã hủy, kèm `UNIQUE (showtime_id, seat_id, is_active)`. MySQL cho phép nhiều NULL nên ghế đã hủy được bán lại. |
| Đặt vé đồng thời | Transaction + `SELECT ... FOR UPDATE` trên suất chiếu, cộng ràng buộc UNIQUE làm lớp bảo vệ cuối. |
| Giữ ghế 5 phút | Bảng `seat_holds` có `expires_at = NOW() + HOLD_SECONDS`. Ghế chỉ tính là đang giữ khi `expires_at > NOW()`, nên hết giờ là tự trống, không cần tiến trình dọn dẹp. |
| Không đặt / hủy khi suất đã bắt đầu | So sánh `start_time <= NOW()` ngay trong MySQL. |
| Tiền tệ | `DECIMAL(12,0)`. Giá từng ghế lưu lại trong `booking_seats.price` để lịch sử không đổi khi bảng giá đổi. |
| Múi giờ | Mọi kết nối chạy `SET time_zone = '+07:00'`. Cột `DATETIME` lưu giờ Việt Nam, API trả dạng `2026-12-02T19:30:00+07:00`. |
| Mật khẩu admin | Băm bằng bcrypt, không lưu mật khẩu gốc. Đăng nhập sai 5 lần trong 5 phút sẽ bị chặn tạm. |
| Phân quyền | Token JWT. Vai trò `admin` được xóa, vai trò `staff` chỉ xem, thêm, sửa. |
| Lịch sử giao dịch | Không có API sửa hoặc xóa vé. Không xóa được suất chiếu hay phim đã có vé. |
| Báo cáo | Mọi câu SQL thống kê đều lọc `status = 'booked'`. |
| Tìm phim không dấu | Collation `utf8mb4_unicode_ci` không phân biệt dấu, gõ "mat bao" vẫn ra "Mắt Bão". |

## 5. Danh sách API

Khách hàng:

| Method | Endpoint | Chức năng |
|---|---|---|
| GET | /api/movies?q=&genre=&page=&page_size= | Danh sách phim, tìm kiếm, lọc, phân trang |
| GET | /api/movies/{movie_id} | Chi tiết phim |
| GET | /api/genres | Danh sách thể loại |
| GET | /api/showtimes?movie_id=&date= | Suất chiếu, sắp xếp theo giờ |
| GET | /api/showtimes/{id}/seats?hold_token= | Sơ đồ ghế và trạng thái |
| POST | /api/showtimes/{id}/holds | Giữ ghế (gửi danh sách rỗng để bỏ giữ) |
| POST | /api/bookings | Đặt vé |
| GET | /api/bookings/{code} | Tra cứu bằng mã vé |
| GET | /api/bookings?phone= | Tra cứu bằng số điện thoại |
| POST | /api/bookings/{code}/cancel | Hủy vé |
| GET, POST | /api/movies/{id}/comments | Xem / gửi bình luận và đánh giá |

Quản trị (cần header `Authorization: Bearer <token>`):

| Method | Endpoint |
|---|---|
| POST | /api/admin/login |
| GET | /api/admin/me, /api/admin/dashboard, /api/admin/rooms |
| GET, POST | /api/admin/movies |
| GET, PUT, DELETE | /api/admin/movies/{id} |
| POST | /api/admin/uploads/poster |
| GET, POST | /api/admin/showtimes |
| PUT, DELETE | /api/admin/showtimes/{id} |
| GET | /api/admin/bookings, /api/admin/bookings/{code} |
| GET | /api/admin/comments |
| PUT, DELETE | /api/admin/comments/{id} |
| GET | /api/admin/reports/occupancy?from=&to=&movie_id=&group=movie\|showtime\|date |
| GET | /api/admin/reports/revenue?from=&to=&group=day\|month |

Mã lỗi: 400 dữ liệu không hợp lệ về nghiệp vụ, 401 chưa đăng nhập, 403 không đủ quyền,
404 không tìm thấy, 409 ghế đã bán / đang giữ / trùng lịch, 422 sai định dạng, 429 thao tác quá nhiều.

## 6. Lỗi thường gặp

| Thông báo | Nguyên nhân và cách sửa |
|---|---|
| `Thiếu biến môi trường DB_USER` | Chưa tạo file `.env` hoặc chạy lệnh ở sai thư mục. Hãy `cd` vào thư mục `cinema`. |
| `Access denied for user` | Sai `DB_USER` / `DB_PASSWORD` trong `.env`. |
| `Can't connect to MySQL server` | MySQL chưa chạy. macOS: System Settings > MySQL > Start, hoặc `brew services start mysql`. |
| `Unknown database 'cinema_db'` | Chưa chạy `python scripts/init_db.py`. |
| `ModuleNotFoundError` | Chưa kích hoạt venv (`source venv/bin/activate`) hoặc chưa `pip install -r requirements.txt`. |
| Không có suất chiếu để đặt | Lịch mẫu đã qua. Chạy `python scripts/init_db.py --shift-to-today`. |
| `Address already in use` | Cổng 8000 đang bận. Chạy `uvicorn app.main:app --reload --port 8001`. |

## 7. Đưa lên Internet

Xem [DEPLOY.md](DEPLOY.md).
