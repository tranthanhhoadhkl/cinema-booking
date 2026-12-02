-- =====================================================================
-- schema.sql: tạo toàn bộ bảng cho website đặt vé xem phim (MySQL 8, InnoDB)
--
-- Chạy lại file này sẽ XÓA và TẠO LẠI mọi bảng, tức là đưa database về
-- trạng thái trống. Sau đó chạy seed.sql để nạp dữ liệu mẫu.
-- Cách dễ nhất: python scripts/init_db.py (tự chạy cả hai file).
--
-- Quy ước thời gian: mọi cột DATETIME lưu theo giờ Việt Nam (UTC+7).
-- Ứng dụng luôn chạy "SET time_zone = '+07:00'" khi mở kết nối, nên NOW()
-- trong SQL cũng trả về giờ Việt Nam.
-- =====================================================================
SET NAMES utf8mb4;
SET time_zone = '+07:00';
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS comments;
DROP TABLE IF EXISTS seat_holds;
DROP TABLE IF EXISTS booking_seats;
DROP TABLE IF EXISTS bookings;
DROP TABLE IF EXISTS showtimes;
DROP TABLE IF EXISTS seats;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS rooms;
DROP TABLE IF EXISTS movies;
DROP TABLE IF EXISTS admins;

SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- admins: tài khoản quản trị. Chỉ lưu mật khẩu đã băm bằng bcrypt.
-- role = 'admin'  : toàn quyền (kể cả xóa)
-- role = 'staff'  : nhân viên, xem và thêm/sửa, không được xóa
-- ---------------------------------------------------------------------
CREATE TABLE admins (
    id            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    username      VARCHAR(50)   NOT NULL,
    password_hash VARCHAR(100)  NOT NULL,
    full_name     VARCHAR(100)  NOT NULL DEFAULT '',
    role          ENUM('admin','staff') NOT NULL DEFAULT 'admin',
    is_active     TINYINT(1)    NOT NULL DEFAULT 1,
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_admins_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- movies: thông tin phim. genre có thể chứa nhiều thể loại,
-- ngăn cách bằng dấu phẩy, ví dụ "Hành động, Phiêu lưu".
-- ---------------------------------------------------------------------
CREATE TABLE movies (
    id          INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    title       VARCHAR(200)      NOT NULL,
    genre       VARCHAR(200)      NOT NULL,
    duration    SMALLINT UNSIGNED NOT NULL,
    description TEXT              NOT NULL,
    poster      VARCHAR(255)      NOT NULL DEFAULT '',
    created_at  DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_movies_title (title),
    CONSTRAINT ck_movies_duration CHECK (duration BETWEEN 1 AND 600)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- rooms: phòng chiếu (P1, P2)
-- ---------------------------------------------------------------------
CREATE TABLE rooms (
    id         INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    code       VARCHAR(10)      NOT NULL,
    name       VARCHAR(50)      NOT NULL,
    total_rows TINYINT UNSIGNED NOT NULL,
    total_cols TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_rooms_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- prices: bảng giá theo loại ghế. Server luôn tính tiền từ bảng này.
-- ---------------------------------------------------------------------
CREATE TABLE prices (
    seat_type  ENUM('normal','vip') NOT NULL,
    price      DECIMAL(12,0)        NOT NULL,
    updated_at DATETIME             NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (seat_type),
    CONSTRAINT ck_prices_price CHECK (price >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- seats: danh sách ghế của từng phòng (6 hàng A-F x 8 cột = 48 ghế)
-- ---------------------------------------------------------------------
CREATE TABLE seats (
    id        INT UNSIGNED         NOT NULL AUTO_INCREMENT,
    room_id   INT UNSIGNED         NOT NULL,
    row_label CHAR(1)              NOT NULL,
    col_num   TINYINT UNSIGNED     NOT NULL,
    seat_code VARCHAR(4)           NOT NULL,     -- ví dụ 'A1', 'F8'
    seat_type ENUM('normal','vip') NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_seats_room_code (room_id, seat_code),
    CONSTRAINT fk_seats_room FOREIGN KEY (room_id) REFERENCES rooms(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- showtimes: suất chiếu. Giờ kết thúc = start_time + thời lượng phim,
-- được tính khi cần nên không lưu riêng.
-- ---------------------------------------------------------------------
CREATE TABLE showtimes (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    movie_id   INT UNSIGNED NOT NULL,
    room_id    INT UNSIGNED NOT NULL,
    start_time DATETIME     NOT NULL,
    created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_showtimes_room_start (room_id, start_time),
    KEY ix_showtimes_movie_start (movie_id, start_time),
    KEY ix_showtimes_start (start_time),
    CONSTRAINT fk_showtimes_movie FOREIGN KEY (movie_id) REFERENCES movies(id),
    CONSTRAINT fk_showtimes_room  FOREIGN KEY (room_id)  REFERENCES rooms(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- bookings: vé. Mỗi vé có một mã duy nhất và có thể gồm nhiều ghế.
-- status 'booked' = còn hiệu lực, 'cancelled' = đã hủy (vẫn giữ lại để
-- làm lịch sử, không bao giờ xóa).
-- ---------------------------------------------------------------------
CREATE TABLE bookings (
    id            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    code          CHAR(8)       NOT NULL,
    showtime_id   INT UNSIGNED  NOT NULL,
    customer_name VARCHAR(100)  NOT NULL,
    phone         CHAR(10)      NOT NULL,
    total_amount  DECIMAL(12,0) NOT NULL,
    status        ENUM('booked','cancelled') NOT NULL DEFAULT 'booked',
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at  DATETIME      NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_bookings_code (code),
    KEY ix_bookings_phone (phone),
    KEY ix_bookings_showtime_status (showtime_id, status),
    KEY ix_bookings_created (created_at),
    CONSTRAINT fk_bookings_showtime FOREIGN KEY (showtime_id) REFERENCES showtimes(id),
    CONSTRAINT ck_bookings_total CHECK (total_amount >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- booking_seats: ghế của từng vé.
--
-- Chống bán trùng ghế: cột is_active = 1 khi vé còn hiệu lực và = NULL khi
-- vé đã hủy. UNIQUE (showtime_id, seat_id, is_active) nghĩa là trong một
-- suất chiếu, một ghế chỉ có MỘT dòng is_active = 1. Các dòng NULL (vé đã
-- hủy) không bị tính trùng, nên ghế được bán lại sau khi hủy.
-- ---------------------------------------------------------------------
CREATE TABLE booking_seats (
    id          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    booking_id  INT UNSIGNED  NOT NULL,
    showtime_id INT UNSIGNED  NOT NULL,
    seat_id     INT UNSIGNED  NOT NULL,
    seat_type   ENUM('normal','vip') NOT NULL,
    price       DECIMAL(12,0) NOT NULL,      -- giá tại thời điểm bán
    is_active   TINYINT(1)    NULL DEFAULT 1,
    PRIMARY KEY (id),
    UNIQUE KEY uq_booking_seats_active (showtime_id, seat_id, is_active),
    KEY ix_booking_seats_booking (booking_id),
    CONSTRAINT fk_bs_booking  FOREIGN KEY (booking_id)  REFERENCES bookings(id),
    CONSTRAINT fk_bs_showtime FOREIGN KEY (showtime_id) REFERENCES showtimes(id),
    CONSTRAINT fk_bs_seat     FOREIGN KEY (seat_id)     REFERENCES seats(id),
    CONSTRAINT ck_bs_active CHECK (is_active IS NULL OR is_active = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- seat_holds: ghế đang được giữ tạm. Một ghế trong một suất chỉ có một
-- dòng giữ. Ghế hết hạn giữ khi expires_at <= NOW(), không cần tiến trình
-- dọn dẹp riêng: dòng hết hạn được xóa ở lần giữ ghế tiếp theo.
-- ---------------------------------------------------------------------
CREATE TABLE seat_holds (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    showtime_id INT UNSIGNED NOT NULL,
    seat_id     INT UNSIGNED NOT NULL,
    hold_token  CHAR(32)     NOT NULL,
    expires_at  DATETIME     NOT NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_seat_holds_seat (showtime_id, seat_id),
    KEY ix_seat_holds_token (hold_token),
    CONSTRAINT fk_holds_showtime FOREIGN KEY (showtime_id) REFERENCES showtimes(id) ON DELETE CASCADE,
    CONSTRAINT fk_holds_seat     FOREIGN KEY (seat_id)     REFERENCES seats(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- comments: bình luận và đánh giá 1-5 sao. Quản trị viên có thể ẩn.
-- ---------------------------------------------------------------------
CREATE TABLE comments (
    id          INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    movie_id    INT UNSIGNED     NOT NULL,
    author_name VARCHAR(100)     NOT NULL,
    rating      TINYINT UNSIGNED NOT NULL,
    content     VARCHAR(1000)    NOT NULL,
    status      ENUM('visible','hidden') NOT NULL DEFAULT 'visible',
    created_at  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_comments_movie_status (movie_id, status, created_at),
    CONSTRAINT fk_comments_movie FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    CONSTRAINT ck_comments_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
