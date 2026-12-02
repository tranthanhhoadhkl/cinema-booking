"""
admin_reports.py: dashboard và báo cáo. Mọi số liệu lấy trực tiếp từ MySQL,
và CHỈ tính vé có status = 'booked' (bỏ vé đã hủy).
  GET /api/admin/dashboard
  GET /api/admin/reports/revenue     doanh thu theo ngày hoặc tháng
  GET /api/admin/reports/occupancy   tỷ lệ lấp đầy theo phim / suất chiếu / ngày

Tỷ lệ lấp đầy (%) = ghế đã bán / tổng ghế có thể bán x 100
"""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.db import query_all, query_one
from app.security import get_current_admin
from app.utils import error, parse_date, to_json

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Báo cáo"], dependencies=[Depends(get_current_admin)])


def percent(part, whole):
    return round(float(part) * 100 / float(whole), 1) if whole else 0.0


# ----------------------------- Doanh thu -----------------------------
def revenue_series(start: date, end: date, group: str):
    """Doanh thu theo ngày đặt vé (created_at), có đủ mọi ngày/tháng kể cả ngày bằng 0."""
    fmt = "%Y-%m-%d" if group == "day" else "%Y-%m"
    rows = query_all(
        """
        SELECT DATE_FORMAT(b.created_at, %s) AS period,
               COUNT(DISTINCT b.id) AS bookings,
               COUNT(bs.id) AS seats,
               COALESCE(SUM(bs.price), 0) AS revenue
        FROM bookings b JOIN booking_seats bs ON bs.booking_id = b.id
        WHERE b.status = 'booked' AND b.created_at >= %s AND b.created_at < DATE_ADD(%s, INTERVAL 1 DAY)
        GROUP BY period ORDER BY period
        """,
        (fmt, start, end),
    )
    found = {r["period"]: r for r in rows}
    series, cur = [], start
    while cur <= end:
        key = cur.strftime(fmt)
        if not series or series[-1]["period"] != key:
            r = found.get(key, {"bookings": 0, "seats": 0, "revenue": 0})
            series.append({"period": key, "bookings": r["bookings"], "seats": r["seats"], "revenue": r["revenue"]})
        cur += timedelta(days=1)
    return to_json(series)


def top_movies(start: Optional[date] = None, end: Optional[date] = None, limit: int = 5):
    where, params = "", []
    if start and end:
        where = "AND b.created_at >= %s AND b.created_at < DATE_ADD(%s, INTERVAL 1 DAY)"
        params = [start, end]
    return to_json(query_all(
        f"""
        SELECT m.id, m.title,
               COUNT(DISTINCT b.id) AS bookings, COUNT(bs.id) AS seats, COALESCE(SUM(bs.price), 0) AS revenue
        FROM bookings b
        JOIN booking_seats bs ON bs.booking_id = b.id
        JOIN showtimes st ON st.id = b.showtime_id
        JOIN movies m ON m.id = st.movie_id
        WHERE b.status = 'booked' {where}
        GROUP BY m.id, m.title ORDER BY revenue DESC, m.id LIMIT %s
        """,
        (*params, limit),
    ))


def today():
    return query_one("SELECT CURDATE() AS d")["d"]  # ngày hiện tại theo giờ Việt Nam của MySQL


def resolve_range(date_from, date_to, default_days):
    end = parse_date(date_to, "to") or today()
    start = parse_date(date_from, "from") or (end - timedelta(days=default_days - 1))
    if start > end:
        raise error(400, "Ngày bắt đầu phải trước ngày kết thúc")
    if (end - start).days > 1100:
        raise error(400, "Khoảng thời gian tối đa 3 năm")
    return start, end


@router.get("/dashboard")
def dashboard(group: str = Query("day", pattern="^(day|month)$")):
    totals = query_one(
        """
        SELECT
          (SELECT COUNT(*) FROM movies) AS total_movies,
          (SELECT COUNT(*) FROM showtimes) AS total_showtimes,
          (SELECT COUNT(*) FROM showtimes WHERE start_time > NOW()) AS upcoming_showtimes,
          (SELECT COUNT(*) FROM bookings WHERE status = 'booked') AS tickets_sold,
          (SELECT COUNT(*) FROM bookings WHERE status = 'cancelled') AS tickets_cancelled,
          (SELECT COUNT(*) FROM booking_seats bs JOIN bookings b ON b.id = bs.booking_id
            WHERE b.status = 'booked') AS seats_sold,
          (SELECT COALESCE(SUM(total_amount), 0) FROM bookings WHERE status = 'booked') AS total_revenue,
          (SELECT COUNT(*) FROM showtimes st JOIN seats s ON s.room_id = st.room_id) AS total_capacity
        """
    )
    totals["occupancy_rate"] = percent(totals["seats_sold"], totals["total_capacity"])
    end = today()
    if group == "day":
        start = end - timedelta(days=13)  # 14 ngày gần nhất
    else:
        start = (end.replace(day=1) - timedelta(days=330)).replace(day=1)  # 12 tháng gần nhất
    return {
        "totals": to_json(totals),
        "revenue_chart": {"group": group, "series": revenue_series(start, end, group)},
        "top_movies": top_movies(limit=5),
    }


@router.get("/reports/revenue")
def revenue_report(
    date_from: Optional[str] = Query(None, alias="from"),
    date_to: Optional[str] = Query(None, alias="to"),
    group: str = Query("day", pattern="^(day|month)$"),
):
    start, end = resolve_range(date_from, date_to, 30)
    series = revenue_series(start, end, group)
    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "group": group,
        "total_revenue": sum(r["revenue"] for r in series),
        "total_bookings": sum(r["bookings"] for r in series),
        "total_seats": sum(r["seats"] for r in series),
        "series": series,
        "by_movie": top_movies(start, end, limit=100),
    }


# ----------------------------- Lấp đầy -----------------------------
# Bảng tạm "t": mỗi dòng là một suất chiếu với sức chứa và số ghế đã bán
OCCUPANCY_BASE = """
    SELECT st.id AS showtime_id, st.start_time, DATE(st.start_time) AS show_date,
           m.id AS movie_id, m.title AS movie_title, r.code AS room_code,
           cap.n AS capacity, COALESCE(sold.n, 0) AS sold
    FROM showtimes st
    JOIN movies m ON m.id = st.movie_id
    JOIN rooms r ON r.id = st.room_id
    JOIN (SELECT room_id, COUNT(*) AS n FROM seats GROUP BY room_id) cap ON cap.room_id = st.room_id
    LEFT JOIN (
        SELECT bs.showtime_id, COUNT(*) AS n
        FROM booking_seats bs JOIN bookings b ON b.id = bs.booking_id
        WHERE b.status = 'booked'
        GROUP BY bs.showtime_id
    ) sold ON sold.showtime_id = st.id
"""


@router.get("/reports/occupancy")
def occupancy_report(
    date_from: Optional[str] = Query(None, alias="from"),
    date_to: Optional[str] = Query(None, alias="to"),
    movie_id: Optional[int] = Query(None, gt=0),
    group: str = Query("movie", pattern="^(movie|showtime|date)$"),
):
    where, params = [], []
    start = parse_date(date_from, "from")
    end = parse_date(date_to, "to")
    if start:
        where.append("st.start_time >= %s")
        params.append(start)
    if end:
        where.append("st.start_time < DATE_ADD(%s, INTERVAL 1 DAY)")
        params.append(end)
    if movie_id:
        where.append("st.movie_id = %s")
        params.append(movie_id)
    base = OCCUPANCY_BASE + ((" WHERE " + " AND ".join(where)) if where else "")

    if group == "showtime":
        rows = query_all(f"SELECT * FROM ({base}) t ORDER BY t.start_time, t.room_code", tuple(params))
    elif group == "date":
        rows = query_all(
            f"SELECT t.show_date, COUNT(*) AS showtimes, SUM(t.capacity) AS capacity, SUM(t.sold) AS sold "
            f"FROM ({base}) t GROUP BY t.show_date ORDER BY t.show_date",
            tuple(params),
        )
    else:
        rows = query_all(
            f"SELECT t.movie_id, t.movie_title, COUNT(*) AS showtimes, SUM(t.capacity) AS capacity, SUM(t.sold) AS sold "
            f"FROM ({base}) t GROUP BY t.movie_id, t.movie_title ORDER BY SUM(t.sold) / SUM(t.capacity) DESC, t.movie_id",
            tuple(params),
        )
    total_capacity = total_sold = 0
    for r in rows:
        r["capacity"] = int(r["capacity"])
        r["sold"] = int(r["sold"])
        r["empty"] = r["capacity"] - r["sold"]
        r["occupancy_rate"] = percent(r["sold"], r["capacity"])
        total_capacity += r["capacity"]
        total_sold += r["sold"]
    return {
        "group": group,
        "from": start.isoformat() if start else None,
        "to": end.isoformat() if end else None,
        "summary": {
            "capacity": total_capacity,
            "sold": total_sold,
            "empty": total_capacity - total_sold,
            "occupancy_rate": percent(total_sold, total_capacity),
        },
        "rows": to_json(rows),
    }
