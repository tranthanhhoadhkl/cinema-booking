"""
admin_showtimes.py: quản lý suất chiếu.
  GET    /api/admin/showtimes          danh sách
  POST   /api/admin/showtimes          thêm suất (kiểm tra trùng lịch phòng)
  PUT    /api/admin/showtimes/{id}     sửa suất (chỉ khi chưa có vé còn hiệu lực)
  DELETE /api/admin/showtimes/{id}     xóa suất (chỉ khi chưa từng bán vé, chỉ role admin)
  GET    /api/admin/rooms              danh sách phòng (cho ô chọn phòng)
"""
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app import config
from app.db import query_all, query_one, transaction
from app.schemas import ShowtimeIn
from app.security import get_current_admin, require_role
from app.utils import error, paginate, parse_date, to_json

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Suất chiếu"], dependencies=[Depends(get_current_admin)])


@router.get("/rooms")
def list_rooms():
    return query_all(
        "SELECT r.code, r.name, r.total_rows, r.total_cols, COUNT(s.id) AS seat_count "
        "FROM rooms r LEFT JOIN seats s ON s.room_id = r.id GROUP BY r.id ORDER BY r.code"
    )


@router.get("/showtimes")
def list_showtimes(
    movie_id: Optional[int] = Query(None, gt=0),
    room: str = Query("", max_length=10),
    date: Optional[str] = None,
    when: str = Query("all", pattern="^(all|upcoming|past)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    where, params = [], []
    if movie_id:
        where.append("st.movie_id = %s")
        params.append(movie_id)
    if room:
        where.append("r.code = %s")
        params.append(room)
    day = parse_date(date)
    if day:
        where.append("st.start_time >= %s AND st.start_time < DATE_ADD(%s, INTERVAL 1 DAY)")
        params += [day, day]
    if when == "upcoming":
        where.append("st.start_time > NOW()")
    elif when == "past":
        where.append("st.start_time <= NOW()")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    base = "FROM showtimes st JOIN movies m ON m.id = st.movie_id JOIN rooms r ON r.id = st.room_id"
    total = query_one(f"SELECT COUNT(*) AS n {base} {where_sql}", tuple(params))["n"]
    items = query_all(
        f"""
        SELECT st.id, st.start_time, DATE_ADD(st.start_time, INTERVAL m.duration MINUTE) AS end_time,
               (st.start_time <= NOW()) AS started,
               m.id AS movie_id, m.title AS movie_title, m.duration, r.code AS room_code,
               (SELECT COUNT(*) FROM seats se WHERE se.room_id = st.room_id) AS capacity,
               (SELECT COUNT(*) FROM booking_seats bs JOIN bookings b ON b.id = bs.booking_id
                 WHERE bs.showtime_id = st.id AND b.status = 'booked') AS sold_seats,
               (SELECT COUNT(*) FROM bookings b WHERE b.showtime_id = st.id) AS booking_count
        {base} {where_sql}
        ORDER BY st.start_time DESC, r.code LIMIT %s OFFSET %s
        """,
        (*params, page_size, (page - 1) * page_size),
    )
    for item in items:
        item["started"] = bool(item["started"])
    return {"items": to_json(items), **paginate(page, page_size, total)}


def _validate_and_check_conflict(cur, body: ShowtimeIn, exclude_id=0):
    """Kiểm tra phim, phòng, thời gian và trùng lịch. Trả về (movie, room)."""
    cur.execute("SELECT id, title, duration FROM movies WHERE id = %s", (body.movie_id,))
    movie = cur.fetchone()
    if movie is None:
        raise error(400, "Phim không tồn tại")
    # Khóa phòng để hai người thêm suất cùng lúc không tạo ra hai suất chồng giờ
    cur.execute("SELECT id, code FROM rooms WHERE code = %s FOR UPDATE", (body.room_code,))
    room = cur.fetchone()
    if room is None:
        raise error(400, "Phòng chiếu không tồn tại")
    cur.execute("SELECT %s > NOW() AS ok", (body.start_time,))
    if not cur.fetchone()["ok"]:
        raise error(400, "Giờ bắt đầu phải ở tương lai")

    # Hai suất A, B trong cùng phòng bị trùng khi:
    #   A.bắt_đầu < B.kết_thúc + dọn_dẹp  VÀ  A.kết_thúc + dọn_dẹp > B.bắt_đầu
    new_start = body.start_time
    new_end = new_start + timedelta(minutes=movie["duration"])
    gap = config.CLEANUP_MINUTES
    cur.execute(
        """
        SELECT st.id, st.start_time, m.title, DATE_ADD(st.start_time, INTERVAL m.duration MINUTE) AS end_time
        FROM showtimes st JOIN movies m ON m.id = st.movie_id
        WHERE st.room_id = %s AND st.id <> %s
          AND st.start_time < DATE_ADD(%s, INTERVAL %s MINUTE)
          AND DATE_ADD(st.start_time, INTERVAL m.duration + %s MINUTE) > %s
        ORDER BY st.start_time LIMIT 1
        """,
        (room["id"], exclude_id, new_end, gap, gap, new_start),
    )
    clash = cur.fetchone()
    if clash:
        raise error(
            409,
            f"Trùng lịch phòng {room['code']} với suất #{clash['id']} \"{clash['title']}\" "
            f"({clash['start_time']:%d/%m %H:%M} - {clash['end_time']:%H:%M}). "
            f"Cần cách nhau ít nhất {gap} phút.",
        )
    return movie, room


def _get_showtime(showtime_id):
    row = query_one(
        "SELECT st.id, st.start_time, st.movie_id, m.title AS movie_title, r.code AS room_code "
        "FROM showtimes st JOIN movies m ON m.id = st.movie_id JOIN rooms r ON r.id = st.room_id WHERE st.id = %s",
        (showtime_id,),
    )
    return to_json(row)


@router.post("/showtimes", status_code=201)
def create_showtime(body: ShowtimeIn):
    with transaction() as cur:
        movie, room = _validate_and_check_conflict(cur, body)
        cur.execute(
            "INSERT INTO showtimes (movie_id, room_id, start_time) VALUES (%s, %s, %s)",
            (movie["id"], room["id"], body.start_time),
        )
        showtime_id = cur.lastrowid
    return _get_showtime(showtime_id)


@router.put("/showtimes/{showtime_id}")
def update_showtime(showtime_id: int, body: ShowtimeIn):
    with transaction() as cur:
        cur.execute("SELECT id, (start_time <= NOW()) AS started FROM showtimes WHERE id = %s FOR UPDATE", (showtime_id,))
        current = cur.fetchone()
        if current is None:
            raise error(404, "Không tìm thấy suất chiếu")
        if current["started"]:
            raise error(409, "Suất chiếu đã bắt đầu, không thể sửa")
        cur.execute("SELECT COUNT(*) AS n FROM bookings WHERE showtime_id = %s AND status = 'booked'", (showtime_id,))
        if cur.fetchone()["n"] > 0:
            raise error(409, "Suất chiếu đã có vé còn hiệu lực, không thể đổi phim, phòng hoặc giờ chiếu")
        movie, room = _validate_and_check_conflict(cur, body, exclude_id=showtime_id)
        cur.execute("DELETE FROM seat_holds WHERE showtime_id = %s", (showtime_id,))
        cur.execute(
            "UPDATE showtimes SET movie_id = %s, room_id = %s, start_time = %s WHERE id = %s",
            (movie["id"], room["id"], body.start_time, showtime_id),
        )
    return _get_showtime(showtime_id)


@router.delete("/showtimes/{showtime_id}", dependencies=[Depends(require_role("admin"))])
def delete_showtime(showtime_id: int):
    with transaction() as cur:
        cur.execute("SELECT id FROM showtimes WHERE id = %s FOR UPDATE", (showtime_id,))
        if cur.fetchone() is None:
            raise error(404, "Không tìm thấy suất chiếu")
        cur.execute("SELECT COUNT(*) AS n FROM bookings WHERE showtime_id = %s", (showtime_id,))
        if cur.fetchone()["n"] > 0:
            raise error(409, "Suất chiếu đã có vé (kể cả vé đã hủy), không thể xóa để giữ lịch sử bán vé")
        cur.execute("DELETE FROM showtimes WHERE id = %s", (showtime_id,))  # ghế giữ tạm bị xóa theo
    return {"deleted": showtime_id}
