"""
admin_movies.py: quản lý phim (cần đăng nhập quản trị).
  GET    /api/admin/movies         danh sách, tìm kiếm, lọc
  POST   /api/admin/movies         thêm phim
  PUT    /api/admin/movies/{id}    sửa phim
  DELETE /api/admin/movies/{id}    xóa phim (chỉ khi chưa có suất chiếu, chỉ role admin)
  POST   /api/admin/uploads/poster tải ảnh poster lên
"""
import secrets

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app import config
from app.db import query_all, query_one, transaction
from app.routers.movies import build_movie_filter
from app.schemas import MovieIn
from app.security import get_current_admin, require_role
from app.utils import error, paginate, to_json

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Phim"], dependencies=[Depends(get_current_admin)])


@router.get("/movies")
def list_movies(
    q: str = Query("", max_length=100),
    genre: str = Query("", max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    where_sql, params = build_movie_filter(q, genre)
    total = query_one(f"SELECT COUNT(*) AS n FROM movies m {where_sql}", tuple(params))["n"]
    items = query_all(
        f"""
        SELECT m.id, m.title, m.genre, m.duration, m.description, m.poster, m.created_at,
               (SELECT COUNT(*) FROM showtimes st WHERE st.movie_id = m.id) AS showtime_count,
               (SELECT COUNT(*) FROM showtimes st WHERE st.movie_id = m.id AND st.start_time > NOW()) AS upcoming_count
        FROM movies m {where_sql}
        ORDER BY m.id DESC LIMIT %s OFFSET %s
        """,
        (*params, page_size, (page - 1) * page_size),
    )
    return {"items": to_json(items), **paginate(page, page_size, total)}


@router.get("/movies/{movie_id}")
def get_movie(movie_id: int):
    movie = query_one("SELECT * FROM movies WHERE id = %s", (movie_id,))
    if movie is None:
        raise error(404, "Không tìm thấy phim")
    return to_json(movie)


@router.post("/movies", status_code=201)
def create_movie(body: MovieIn):
    with transaction() as cur:
        cur.execute(
            "INSERT INTO movies (title, genre, duration, description, poster) VALUES (%s, %s, %s, %s, %s)",
            (body.title, body.genre, body.duration, body.description, body.poster),
        )
        movie_id = cur.lastrowid
    return get_movie(movie_id)


@router.put("/movies/{movie_id}")
def update_movie(movie_id: int, body: MovieIn):
    with transaction() as cur:
        cur.execute("SELECT id, duration FROM movies WHERE id = %s FOR UPDATE", (movie_id,))
        movie = cur.fetchone()
        if movie is None:
            raise error(404, "Không tìm thấy phim")
        # Tăng thời lượng có thể làm các suất sắp tới bị chồng giờ, nên không cho đổi
        # thời lượng khi phim đã có suất chiếu trong tương lai.
        if body.duration != movie["duration"]:
            cur.execute("SELECT COUNT(*) AS n FROM showtimes WHERE movie_id = %s AND start_time > NOW()", (movie_id,))
            if cur.fetchone()["n"] > 0:
                raise error(409, "Phim đã có suất chiếu sắp tới, không thể đổi thời lượng")
        cur.execute(
            "UPDATE movies SET title = %s, genre = %s, duration = %s, description = %s, poster = %s WHERE id = %s",
            (body.title, body.genre, body.duration, body.description, body.poster, movie_id),
        )
    return get_movie(movie_id)


@router.delete("/movies/{movie_id}", dependencies=[Depends(require_role("admin"))])
def delete_movie(movie_id: int):
    with transaction() as cur:
        cur.execute("SELECT id FROM movies WHERE id = %s FOR UPDATE", (movie_id,))
        if cur.fetchone() is None:
            raise error(404, "Không tìm thấy phim")
        cur.execute("SELECT COUNT(*) AS n FROM showtimes WHERE movie_id = %s", (movie_id,))
        if cur.fetchone()["n"] > 0:
            raise error(409, "Phim đã có suất chiếu nên không thể xóa. Hãy xóa các suất chưa bán vé trước.")
        cur.execute("DELETE FROM movies WHERE id = %s", (movie_id,))  # bình luận bị xóa theo (ON DELETE CASCADE)
    return {"deleted": movie_id}


# Ảnh hợp lệ được nhận diện qua vài byte đầu tiên, không tin phần mở rộng của tên file
IMAGE_SIGNATURES = {b"\x89PNG\r\n\x1a\n": ".png", b"\xff\xd8\xff": ".jpg", b"RIFF": ".webp"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024


@router.post("/uploads/poster")
def upload_poster(file: UploadFile = File(...)):
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise error(400, "Ảnh tối đa 2 MB")
    ext = None
    for signature, extension in IMAGE_SIGNATURES.items():
        if content.startswith(signature):
            if extension == ".webp" and content[8:12] != b"WEBP":
                continue
            ext = extension
    if ext is None:
        raise error(400, "Chỉ nhận ảnh PNG, JPG hoặc WEBP")
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(12) + ext
    (config.UPLOAD_DIR / name).write_bytes(content)
    return {"url": "/uploads/" + name}
