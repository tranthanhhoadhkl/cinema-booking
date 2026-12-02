"""
comments.py: bình luận và đánh giá phim.
  GET  /api/movies/{id}/comments   xem bình luận (chỉ bình luận đang hiển thị)
  POST /api/movies/{id}/comments   gửi bình luận và chấm 1-5 sao
"""
from fastapi import APIRouter, Query, Request

from app.db import query_all, query_one, transaction
from app.schemas import CommentRequest
from app.security import client_ip, rate_limit
from app.utils import error, paginate, to_json

router = APIRouter(prefix="/api/movies", tags=["Bình luận"])


def _ensure_movie(movie_id):
    if query_one("SELECT id FROM movies WHERE id = %s", (movie_id,)) is None:
        raise error(404, "Không tìm thấy phim")


@router.get("/{movie_id}/comments")
def list_comments(movie_id: int, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50)):
    _ensure_movie(movie_id)
    summary = query_one(
        "SELECT COUNT(*) AS rating_count, COALESCE(ROUND(AVG(rating), 1), 0) AS avg_rating "
        "FROM comments WHERE movie_id = %s AND status = 'visible'",
        (movie_id,),
    )
    distribution = {str(i): 0 for i in range(1, 6)}
    for row in query_all(
        "SELECT rating, COUNT(*) AS n FROM comments WHERE movie_id = %s AND status = 'visible' GROUP BY rating",
        (movie_id,),
    ):
        distribution[str(row["rating"])] = row["n"]
    items = query_all(
        "SELECT id, author_name, rating, content, created_at FROM comments "
        "WHERE movie_id = %s AND status = 'visible' ORDER BY created_at DESC, id DESC LIMIT %s OFFSET %s",
        (movie_id, page_size, (page - 1) * page_size),
    )
    return to_json({
        "avg_rating": summary["avg_rating"],
        "rating_count": summary["rating_count"],
        "distribution": distribution,
        "items": items,
        **paginate(page, page_size, summary["rating_count"]),
    })


@router.post("/{movie_id}/comments", status_code=201)
def create_comment(movie_id: int, body: CommentRequest, request: Request):
    rate_limit("comment:" + client_ip(request), limit=5, window_seconds=600)
    _ensure_movie(movie_id)
    with transaction() as cur:
        cur.execute(
            "INSERT INTO comments (movie_id, author_name, rating, content) VALUES (%s, %s, %s, %s)",
            (movie_id, body.author_name, body.rating, body.content),
        )
        comment_id = cur.lastrowid
    row = query_one("SELECT id, author_name, rating, content, created_at FROM comments WHERE id = %s", (comment_id,))
    return to_json(row)
