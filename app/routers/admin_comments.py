"""
admin_comments.py: kiểm duyệt bình luận.
  GET    /api/admin/comments          danh sách, lọc
  PUT    /api/admin/comments/{id}     ẩn / hiện bình luận
  DELETE /api/admin/comments/{id}     xóa bình luận (chỉ role admin)
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.db import query_all, query_one, transaction
from app.schemas import CommentStatusIn
from app.security import get_current_admin, require_role
from app.utils import error, paginate, to_json

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Bình luận"], dependencies=[Depends(get_current_admin)])


@router.get("/comments")
def list_comments(
    q: str = Query("", max_length=100),
    movie_id: Optional[int] = Query(None, gt=0),
    status: str = Query("", pattern="^(|visible|hidden)$"),
    rating: Optional[int] = Query(None, ge=1, le=5),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    where, params = [], []
    if q:
        where.append("(c.content LIKE %s OR c.author_name LIKE %s)")
        params += [f"%{q.strip()}%", f"%{q.strip()}%"]
    if movie_id:
        where.append("c.movie_id = %s")
        params.append(movie_id)
    if status:
        where.append("c.status = %s")
        params.append(status)
    if rating:
        where.append("c.rating = %s")
        params.append(rating)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one(f"SELECT COUNT(*) AS n FROM comments c {where_sql}", tuple(params))["n"]
    items = query_all(
        f"SELECT c.id, c.movie_id, m.title AS movie_title, c.author_name, c.rating, c.content, c.status, c.created_at "
        f"FROM comments c JOIN movies m ON m.id = c.movie_id {where_sql} "
        f"ORDER BY c.created_at DESC, c.id DESC LIMIT %s OFFSET %s",
        (*params, page_size, (page - 1) * page_size),
    )
    return {"items": to_json(items), **paginate(page, page_size, total)}


@router.put("/comments/{comment_id}")
def update_comment(comment_id: int, body: CommentStatusIn):
    with transaction() as cur:
        cur.execute("UPDATE comments SET status = %s WHERE id = %s", (body.status, comment_id))
        cur.execute("SELECT id FROM comments WHERE id = %s", (comment_id,))
        if cur.fetchone() is None:
            raise error(404, "Không tìm thấy bình luận")
    return {"id": comment_id, "status": body.status}


@router.delete("/comments/{comment_id}", dependencies=[Depends(require_role("admin"))])
def delete_comment(comment_id: int):
    with transaction() as cur:
        cur.execute("DELETE FROM comments WHERE id = %s", (comment_id,))
        if cur.rowcount == 0:
            raise error(404, "Không tìm thấy bình luận")
    return {"deleted": comment_id}
