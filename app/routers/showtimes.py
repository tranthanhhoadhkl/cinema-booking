"""
showtimes.py: API suất chiếu, sơ đồ ghế và giữ ghế.
  GET  /api/showtimes                 danh sách suất (lọc theo phim, ngày)
  GET  /api/showtimes/{id}/seats      sơ đồ ghế và trạng thái từng ghế
  POST /api/showtimes/{id}/holds      giữ ghế (5 phút)
"""
from typing import Optional

from fastapi import APIRouter, Query

from app.db import query_all
from app.schemas import HoldRequest
from app.services import booking_service
from app.utils import parse_date, to_json

router = APIRouter(prefix="/api/showtimes", tags=["Suất chiếu"])

TOTAL_SEATS_SQL = "(SELECT COUNT(*) FROM seats se WHERE se.room_id = st.room_id)"
BOOKED_SEATS_SQL = "(SELECT COUNT(*) FROM booking_seats bs WHERE bs.showtime_id = st.id AND bs.is_active = 1)"
HELD_SEATS_SQL = "(SELECT COUNT(*) FROM seat_holds h WHERE h.showtime_id = st.id AND h.expires_at > NOW())"


@router.get("")
def list_showtimes(
    movie_id: Optional[int] = Query(None, gt=0),
    date: Optional[str] = Query(None, description="Ngày chiếu, dạng YYYY-MM-DD"),
):
    day = parse_date(date)
    where, params = [], []
    if movie_id:
        where.append("st.movie_id = %s")
        params.append(movie_id)
    if day:
        where.append("st.start_time >= %s AND st.start_time < DATE_ADD(%s, INTERVAL 1 DAY)")
        params += [day, day]
    else:
        where.append("st.start_time >= CURDATE()")  # mặc định: từ hôm nay trở đi
    where_sql = " WHERE " + " AND ".join(where)

    items = query_all(
        f"""
        SELECT st.id, st.start_time,
               DATE_ADD(st.start_time, INTERVAL m.duration MINUTE) AS end_time,
               (st.start_time <= NOW()) AS started,
               m.id AS movie_id, m.title AS movie_title, m.duration,
               r.code AS room_code,
               {TOTAL_SEATS_SQL} - {BOOKED_SEATS_SQL} - {HELD_SEATS_SQL} AS available_seats
        FROM showtimes st
        JOIN movies m ON m.id = st.movie_id
        JOIN rooms r ON r.id = st.room_id
        {where_sql}
        ORDER BY st.start_time, r.code
        """,
        tuple(params),
    )
    for item in items:
        item["started"] = bool(item["started"])

    # Các ngày còn suất chiếu (để hiển thị thanh chọn ngày)
    date_where, date_params = "WHERE st.start_time >= CURDATE()", []
    if movie_id:
        date_where += " AND st.movie_id = %s"
        date_params.append(movie_id)
    dates = query_all(
        f"SELECT DISTINCT DATE(st.start_time) AS d FROM showtimes st {date_where} ORDER BY d",
        tuple(date_params),
    )
    return {"items": to_json(items), "dates": [to_json(r["d"]) for r in dates]}


@router.get("/{showtime_id}/seats")
def get_seats(showtime_id: int, hold_token: Optional[str] = Query(None, max_length=32)):
    return booking_service.get_seat_map(showtime_id, hold_token)


@router.post("/{showtime_id}/holds")
def hold_seats(showtime_id: int, body: HoldRequest):
    return booking_service.set_holds(showtime_id, body.seats, body.hold_token)
