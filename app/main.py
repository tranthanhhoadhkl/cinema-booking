"""
main.py: điểm khởi động của ứng dụng FastAPI.

Chạy trên máy:  uvicorn app.main:app --reload
Rồi mở:         http://127.0.0.1:8000          (trang khách hàng)
                http://127.0.0.1:8000/admin/   (trang quản trị)
                http://127.0.0.1:8000/docs     (thử API trực tiếp)
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from mysql.connector import Error as MySQLError

from app import config
from app.routers import (admin_auth, admin_bookings, admin_comments, admin_movies, admin_reports,
                         admin_showtimes, bookings, comments, movies, showtimes)

logger = logging.getLogger("cinema")

app = FastAPI(title="Cinema - Đặt vé xem phim", version="1.0.0")

# ---------------- Đăng ký các nhóm API ----------------
for module in (movies, showtimes, bookings, comments,
               admin_auth, admin_movies, admin_showtimes, admin_bookings, admin_comments, admin_reports):
    app.include_router(module.router)


# ---------------- Xử lý lỗi chung ----------------
@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Dữ liệu gửi lên sai định dạng -> 422 với thông báo dễ đọc."""
    messages = []
    for err in exc.errors():
        msg = str(err.get("msg", "Dữ liệu không hợp lệ")).removeprefix("Value error, ")
        field = ".".join(str(p) for p in err.get("loc", [])[1:])
        messages.append(f"{field}: {msg}" if field and not msg[:1].isupper() else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages)})


@app.exception_handler(MySQLError)
async def mysql_error(request: Request, exc: MySQLError):
    logger.exception("Lỗi MySQL: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Lỗi kết nối cơ sở dữ liệu, vui lòng thử lại sau"})


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health", tags=["Hệ thống"])
def health():
    from app.db import query_one
    row = query_one("SELECT NOW() AS now")
    return {"status": "ok", "db_time": row["now"].isoformat()}


# ---------------- Giao diện (HTML, CSS, JS) ----------------
# Đặt CUỐI CÙNG để các đường dẫn /api/... ở trên được ưu tiên.
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
