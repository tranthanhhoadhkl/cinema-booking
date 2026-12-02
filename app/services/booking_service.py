"""
booking_service.py: nghiệp vụ giữ ghế, đặt vé và hủy vé.

Ý tưởng chống đặt trùng khi nhiều người bấm cùng lúc:
1. Mở transaction.
2. Khóa dòng suất chiếu bằng SELECT ... FOR UPDATE. Mọi thao tác giữ ghế và
   đặt vé của CÙNG suất chiếu phải xếp hàng chờ nhau tại đây, nên không thể
   có hai người cùng kiểm tra "ghế trống" rồi cùng ghi.
3. Kiểm tra ghế đã bán / đang bị người khác giữ -> nếu có thì trả 409.
4. Ghi dữ liệu, COMMIT. Nếu bất kỳ bước nào lỗi thì ROLLBACK toàn bộ.
Thêm một lớp an toàn: UNIQUE (showtime_id, seat_id, is_active) trong
booking_seats khiến MySQL tự từ chối nếu code có sơ suất.
"""
import re
import secrets

from mysql.connector import errors as mysql_errors

from app import config
from app.db import placeholders, query_all, query_one, transaction
from app.utils import error, to_json

TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # bỏ O, 0, I, 1 dễ nhầm


def new_hold_token():
    return secrets.token_hex(16)  # 32 ký tự hex ngẫu nhiên


def new_booking_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def _lock_showtime(cur, showtime_id):
    """Khóa suất chiếu trong transaction hiện tại và kiểm tra còn được đặt không."""
    cur.execute(
        "SELECT id, room_id, start_time, (start_time <= NOW()) AS started "
        "FROM showtimes WHERE id = %s FOR UPDATE",
        (showtime_id,),
    )
    showtime = cur.fetchone()
    if showtime is None:
        raise error(404, "Không tìm thấy suất chiếu")
    if showtime["started"]:
        raise error(400, "Suất chiếu đã bắt đầu, không thể giữ ghế hoặc đặt vé")
    return showtime


def _find_seats(cur, room_id, seat_codes):
    """Đổi danh sách mã ghế ('A1', 'E5') thành các dòng trong bảng seats."""
    if not seat_codes:
        return []
    cur.execute(
        f"SELECT id, seat_code, seat_type FROM seats "
        f"WHERE room_id = %s AND seat_code IN ({placeholders(seat_codes)})",
        (room_id, *seat_codes),
    )
    seats = cur.fetchall()
    if len(seats) != len(seat_codes):
        found = {s["seat_code"] for s in seats}
        missing = [c for c in seat_codes if c not in found]
        raise error(400, "Ghế không tồn tại trong phòng: " + ", ".join(missing))
    return seats


def _check_conflicts(cur, showtime_id, seats, hold_token):
    """Ném lỗi 409 nếu có ghế đã bán hoặc đang được người khác giữ."""
    seat_ids = [s["id"] for s in seats]
    cur.execute(
        f"SELECT s.seat_code FROM booking_seats bs JOIN seats s ON s.id = bs.seat_id "
        f"WHERE bs.showtime_id = %s AND bs.is_active = 1 AND bs.seat_id IN ({placeholders(seat_ids)})",
        (showtime_id, *seat_ids),
    )
    booked = [r["seat_code"] for r in cur.fetchall()]
    if booked:
        raise error(409, "Ghế đã có người đặt: " + ", ".join(sorted(booked)))

    cur.execute(
        f"SELECT s.seat_code FROM seat_holds h JOIN seats s ON s.id = h.seat_id "
        f"WHERE h.showtime_id = %s AND h.expires_at > NOW() AND h.hold_token <> %s "
        f"AND h.seat_id IN ({placeholders(seat_ids)})",
        (showtime_id, hold_token or "", *seat_ids),
    )
    held = [r["seat_code"] for r in cur.fetchall()]
    if held:
        raise error(409, "Ghế đang được người khác giữ: " + ", ".join(sorted(held)))


# ---------------------------------------------------------------------
# Sơ đồ ghế
# ---------------------------------------------------------------------
def get_seat_map(showtime_id, hold_token=None):
    showtime = query_one(
        "SELECT st.id, st.start_time, (st.start_time <= NOW()) AS started, "
        "m.id AS movie_id, m.title AS movie_title, m.duration, m.poster, "
        "r.id AS room_id, r.code AS room_code, r.total_rows, r.total_cols "
        "FROM showtimes st JOIN movies m ON m.id = st.movie_id JOIN rooms r ON r.id = st.room_id "
        "WHERE st.id = %s",
        (showtime_id,),
    )
    if showtime is None:
        raise error(404, "Không tìm thấy suất chiếu")

    token = hold_token if hold_token and TOKEN_RE.match(hold_token) else ""
    seats = query_all(
        """
        SELECT s.seat_code, s.row_label, s.col_num, s.seat_type, p.price,
               CASE
                 WHEN bs.id IS NOT NULL THEN 'booked'
                 WHEN h.id IS NOT NULL AND h.hold_token = %s THEN 'mine'
                 WHEN h.id IS NOT NULL THEN 'held'
                 ELSE 'available'
               END AS status
        FROM seats s
        JOIN prices p ON p.seat_type = s.seat_type
        LEFT JOIN booking_seats bs
               ON bs.seat_id = s.id AND bs.showtime_id = %s AND bs.is_active = 1
        LEFT JOIN seat_holds h
               ON h.seat_id = s.id AND h.showtime_id = %s AND h.expires_at > NOW()
        WHERE s.room_id = %s
        ORDER BY s.row_label, s.col_num
        """,
        (token, showtime_id, showtime_id, showtime["room_id"]),
    )
    my_hold = None
    if token:
        my_hold = query_one(
            "SELECT MIN(expires_at) AS expires_at, "
            "GREATEST(0, TIMESTAMPDIFF(SECOND, NOW(), MIN(expires_at))) AS seconds_left "
            "FROM seat_holds WHERE showtime_id = %s AND hold_token = %s AND expires_at > NOW()",
            (showtime_id, token),
        )
        if my_hold and my_hold["expires_at"] is None:
            my_hold = None
    prices = {r["seat_type"]: r["price"] for r in query_all("SELECT seat_type, price FROM prices")}
    showtime.pop("room_id")
    return to_json({
        "showtime": showtime,
        "prices": prices,
        "hold_seconds": config.HOLD_SECONDS,
        "my_hold": my_hold,
        "seats": seats,
    })


# ---------------------------------------------------------------------
# Giữ ghế
# ---------------------------------------------------------------------
def set_holds(showtime_id, seat_codes, hold_token=None):
    """
    Đặt danh sách ghế đang giữ của một người (nhận diện bằng hold_token)
    thành đúng seat_codes. Gửi danh sách rỗng = bỏ giữ tất cả.
    Hạn giữ tính từ lần giữ đầu tiên, chọn thêm ghế không làm gia hạn.
    """
    token = hold_token if hold_token and TOKEN_RE.match(hold_token) else new_hold_token()
    try:
        with transaction() as cur:
            showtime = _lock_showtime(cur, showtime_id)

            # Dọn các dòng giữ đã hết hạn của suất này
            cur.execute("DELETE FROM seat_holds WHERE showtime_id = %s AND expires_at <= NOW()", (showtime_id,))

            # Hạn giữ hiện tại của người này (nếu đang giữ)
            cur.execute(
                "SELECT MIN(expires_at) AS expires_at FROM seat_holds WHERE showtime_id = %s AND hold_token = %s",
                (showtime_id, token),
            )
            current_expiry = cur.fetchone()["expires_at"]

            seats = _find_seats(cur, showtime["room_id"], seat_codes)
            if seats:
                _check_conflicts(cur, showtime_id, seats, token)

            # Xóa ghế cũ của người này rồi ghi lại danh sách mới
            cur.execute("DELETE FROM seat_holds WHERE showtime_id = %s AND hold_token = %s", (showtime_id, token))
            if not seats:
                return {"hold_token": token, "seats": [], "expires_at": None, "seconds_left": 0}

            if current_expiry is None:
                cur.execute("SELECT DATE_ADD(NOW(), INTERVAL %s SECOND) AS t", (config.HOLD_SECONDS,))
                current_expiry = cur.fetchone()["t"]
            cur.executemany(
                "INSERT INTO seat_holds (showtime_id, seat_id, hold_token, expires_at) VALUES (%s, %s, %s, %s)",
                [(showtime_id, s["id"], token, current_expiry) for s in seats],
            )
            cur.execute("SELECT GREATEST(0, TIMESTAMPDIFF(SECOND, NOW(), %s)) AS s", (current_expiry,))
            seconds_left = cur.fetchone()["s"]
    except mysql_errors.IntegrityError:
        raise error(409, "Ghế vừa được người khác giữ, vui lòng chọn lại")
    return to_json({
        "hold_token": token,
        "seats": sorted(seat_codes),
        "expires_at": current_expiry,
        "seconds_left": seconds_left,
    })


# ---------------------------------------------------------------------
# Đặt vé
# ---------------------------------------------------------------------
def create_booking(data):
    """data là BookingRequest đã được kiểm tra hợp lệ ở schemas.py."""
    try:
        with transaction() as cur:
            showtime = _lock_showtime(cur, data.showtime_id)
            seats = _find_seats(cur, showtime["room_id"], data.seats)
            _check_conflicts(cur, data.showtime_id, seats, data.hold_token)

            # Server tự tính tiền theo bảng giá trong MySQL
            cur.execute("SELECT seat_type, price FROM prices")
            price_of = {r["seat_type"]: r["price"] for r in cur.fetchall()}
            total = sum(price_of[s["seat_type"]] for s in seats)

            # Sinh mã vé, thử lại nếu trùng (rất hiếm)
            booking_id, code = None, None
            for _ in range(5):
                code = new_booking_code()
                try:
                    cur.execute(
                        "INSERT INTO bookings (code, showtime_id, customer_name, phone, total_amount, status) "
                        "VALUES (%s, %s, %s, %s, %s, 'booked')",
                        (code, data.showtime_id, data.customer_name, data.phone, total),
                    )
                    booking_id = cur.lastrowid
                    break
                except mysql_errors.IntegrityError as e:
                    if "uq_bookings_code" not in str(e):
                        raise
            if booking_id is None:
                raise error(500, "Không sinh được mã vé, vui lòng thử lại")

            cur.executemany(
                "INSERT INTO booking_seats (booking_id, showtime_id, seat_id, seat_type, price, is_active) "
                "VALUES (%s, %s, %s, %s, %s, 1)",
                [(booking_id, data.showtime_id, s["id"], s["seat_type"], price_of[s["seat_type"]]) for s in seats],
            )

            # Ghế đã bán thì không cần giữ nữa
            seat_ids = [s["id"] for s in seats]
            cur.execute(
                f"DELETE FROM seat_holds WHERE showtime_id = %s AND seat_id IN ({placeholders(seat_ids)})",
                (data.showtime_id, *seat_ids),
            )
            if data.hold_token:
                cur.execute(
                    "DELETE FROM seat_holds WHERE showtime_id = %s AND hold_token = %s",
                    (data.showtime_id, data.hold_token),
                )
    except mysql_errors.IntegrityError:
        # UNIQUE trong booking_seats chặn được một ghế bán hai lần
        raise error(409, "Có ghế vừa được người khác đặt, vui lòng chọn lại")
    return get_booking(code)


# ---------------------------------------------------------------------
# Tra cứu và hủy vé
# ---------------------------------------------------------------------
BOOKING_SELECT = """
    SELECT b.id, b.code, b.customer_name, b.phone, b.total_amount, b.status,
           b.created_at, b.cancelled_at,
           st.id AS showtime_id, st.start_time, (st.start_time <= NOW()) AS started,
           m.id AS movie_id, m.title AS movie_title, m.poster, m.duration,
           r.code AS room_code
    FROM bookings b
    JOIN showtimes st ON st.id = b.showtime_id
    JOIN movies m ON m.id = st.movie_id
    JOIN rooms r ON r.id = st.room_id
"""


def _attach_seats(bookings):
    if not bookings:
        return bookings
    ids = [b["id"] for b in bookings]
    rows = query_all(
        f"SELECT bs.booking_id, s.seat_code, bs.seat_type, bs.price "
        f"FROM booking_seats bs JOIN seats s ON s.id = bs.seat_id "
        f"WHERE bs.booking_id IN ({placeholders(ids)}) ORDER BY s.row_label, s.col_num",
        tuple(ids),
    )
    for b in bookings:
        b["seats"] = [
            {"seat_code": r["seat_code"], "seat_type": r["seat_type"], "price": r["price"]}
            for r in rows if r["booking_id"] == b["id"]
        ]
        b["can_cancel"] = b["status"] == "booked" and not b["started"]
        b["started"] = bool(b["started"])
        del b["id"]
    return bookings


def get_booking(code):
    code = (code or "").strip().upper()
    booking = query_one(BOOKING_SELECT + " WHERE b.code = %s", (code,))
    if booking is None:
        raise error(404, "Không tìm thấy vé với mã " + code)
    return to_json(_attach_seats([booking])[0])


def find_bookings_by_phone(phone):
    rows = query_all(BOOKING_SELECT + " WHERE b.phone = %s ORDER BY st.start_time DESC LIMIT 50", (phone,))
    return to_json(_attach_seats(rows))


def cancel_booking(code):
    code = (code or "").strip().upper()
    with transaction() as cur:
        cur.execute(
            "SELECT b.id, b.status, (st.start_time <= NOW()) AS started "
            "FROM bookings b JOIN showtimes st ON st.id = b.showtime_id "
            "WHERE b.code = %s FOR UPDATE",
            (code,),
        )
        booking = cur.fetchone()
        if booking is None:
            raise error(404, "Không tìm thấy vé với mã " + code)
        if booking["status"] == "cancelled":
            raise error(400, "Vé này đã được hủy trước đó")
        if booking["started"]:
            raise error(400, "Suất chiếu đã bắt đầu, không thể hủy vé")
        cur.execute(
            "UPDATE bookings SET status = 'cancelled', cancelled_at = NOW() WHERE id = %s",
            (booking["id"],),
        )
        # is_active = NULL: ghế được giải phóng, nhưng dòng dữ liệu vẫn giữ làm lịch sử
        cur.execute("UPDATE booking_seats SET is_active = NULL WHERE booking_id = %s", (booking["id"],))
    return get_booking(code)
