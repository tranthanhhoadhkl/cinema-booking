"""
admin_bookings.py: xem vé đã bán. Chỉ có API đọc, không có API sửa hay xóa,
để quản trị viên không thể làm sai lệch lịch sử giao dịch.
  GET /api/admin/bookings          danh sách, tìm kiếm, lọc
  GET /api/admin/bookings/{code}   chi tiết vé
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.db import query_all, query_one
from app.security import get_current_admin
from app.services import booking_service
from app.utils import paginate, parse_date, to_json

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Vé"], dependencies=[Depends(get_current_admin)])


@router.get("/bookings")
def list_bookings(
    q: str = Query("", max_length=100, description="Mã vé, tên khách hoặc số điện thoại"),
    movie_id: Optional[int] = Query(None, gt=0),
    date: Optional[str] = Query(None, description="Ngày chiếu YYYY-MM-DD"),
    status: str = Query("", pattern="^(|booked|cancelled)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    where, params = [], []
    if q:
        q = q.strip()
        where.append("(b.code = %s OR b.phone LIKE %s OR b.customer_name LIKE %s)")
        params += [q.upper(), f"%{q}%", f"%{q}%"]
    if movie_id:
        where.append("st.movie_id = %s")
        params.append(movie_id)
    day = parse_date(date)
    if day:
        where.append("st.start_time >= %s AND st.start_time < DATE_ADD(%s, INTERVAL 1 DAY)")
        params += [day, day]
    if status:
        where.append("b.status = %s")
        params.append(status)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    base = (
        "FROM bookings b JOIN showtimes st ON st.id = b.showtime_id "
        "JOIN movies m ON m.id = st.movie_id JOIN rooms r ON r.id = st.room_id"
    )

    # Tổng hợp theo đúng bộ lọc: doanh thu chỉ tính vé còn hiệu lực
    summary = query_one(
        f"""
        SELECT COUNT(*) AS total,
               COALESCE(SUM(b.status = 'booked'), 0) AS booked_count,
               COALESCE(SUM(b.status = 'cancelled'), 0) AS cancelled_count,
               COALESCE(SUM(CASE WHEN b.status = 'booked' THEN b.total_amount ELSE 0 END), 0) AS revenue
        {base} {where_sql}
        """,
        tuple(params),
    )
    items = query_all(
        f"""
        SELECT b.code, b.customer_name, b.phone, b.total_amount, b.status, b.created_at, b.cancelled_at,
               st.id AS showtime_id, st.start_time, m.title AS movie_title, r.code AS room_code,
               (SELECT GROUP_CONCAT(s.seat_code ORDER BY s.row_label, s.col_num SEPARATOR ', ')
                  FROM booking_seats bs JOIN seats s ON s.id = bs.seat_id
                 WHERE bs.booking_id = b.id) AS seats
        {base} {where_sql}
        ORDER BY b.created_at DESC, b.id DESC LIMIT %s OFFSET %s
        """,
        (*params, page_size, (page - 1) * page_size),
    )
    return {"items": to_json(items), "summary": to_json(summary), **paginate(page, page_size, summary["total"])}


@router.get("/bookings/{code}")
def get_booking(code: str):
    return booking_service.get_booking(code)
