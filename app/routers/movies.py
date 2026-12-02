"""
movies.py: API phim cho khách hàng.
  GET /api/movies              danh sách phim (tìm kiếm, lọc thể loại, phân trang)
  GET /api/movies/{movie_id}   chi tiết phim
  GET /api/genres              danh sách thể loại
"""
from fastapi import APIRouter, Query

from app.db import query_all, query_one
from app.utils import error, paginate, to_json

router = APIRouter(prefix="/api", tags=["Phim"])

# Điểm đánh giá trung bình chỉ tính bình luận đang hiển thị
MOVIE_COLUMNS = """
    m.id, m.title, m.genre, m.duration, m.description, m.poster,
    COALESCE(rt.avg_rating, 0) AS avg_rating, COALESCE(rt.rating_count, 0) AS rating_count,
    (SELECT MIN(st.start_time) FROM showtimes st
      WHERE st.movie_id = m.id AND st.start_time > NOW()) AS next_showtime
"""
RATING_JOIN = """
    LEFT JOIN (
        SELECT movie_id, ROUND(AVG(rating), 1) AS avg_rating, COUNT(*) AS rating_count
        FROM comments WHERE status = 'visible' GROUP BY movie_id
    ) rt ON rt.movie_id = m.id
"""


def build_movie_filter(q, genre):
    """Tạo phần WHERE và danh sách tham số cho tìm kiếm phim."""
    where, params = [], []
    if q:
        # Collation utf8mb4_unicode_ci không phân biệt hoa thường và dấu,
        # nên gõ "mat bao" vẫn tìm ra "Mắt Bão".
        where.append("m.title LIKE %s")
        params.append(f"%{q.strip()}%")
    if genre:
        # genre lưu dạng "Hành động, Phiêu lưu" -> đổi thành "Hành động,Phiêu lưu" để dùng FIND_IN_SET
        where.append("FIND_IN_SET(%s, REPLACE(m.genre, ', ', ',')) > 0")
        params.append(genre.strip())
    sql = (" WHERE " + " AND ".join(where)) if where else ""
    return sql, params


@router.get("/movies")
def list_movies(
    q: str = Query("", max_length=100, description="Tìm theo tên phim"),
    genre: str = Query("", max_length=100, description="Lọc theo thể loại"),
    page: int = Query(1, ge=1),
    page_size: int = Query(8, ge=1, le=50),
):
    where_sql, params = build_movie_filter(q, genre)
    total = query_one(f"SELECT COUNT(*) AS n FROM movies m {where_sql}", tuple(params))["n"]
    # Phân trang phía server: chỉ lấy đúng số dòng của trang hiện tại
    items = query_all(
        f"SELECT {MOVIE_COLUMNS} FROM movies m {RATING_JOIN} {where_sql} "
        f"ORDER BY m.id LIMIT %s OFFSET %s",
        (*params, page_size, (page - 1) * page_size),
    )
    return {"items": to_json(items), **paginate(page, page_size, total)}


@router.get("/movies/{movie_id}")
def get_movie(movie_id: int):
    movie = query_one(f"SELECT {MOVIE_COLUMNS} FROM movies m {RATING_JOIN} WHERE m.id = %s", (movie_id,))
    if movie is None:
        raise error(404, "Không tìm thấy phim")
    return to_json(movie)


@router.get("/genres")
def list_genres():
    genres = set()
    for row in query_all("SELECT genre FROM movies"):
        for part in row["genre"].split(","):
            if part.strip():
                genres.add(part.strip())
    return sorted(genres)
