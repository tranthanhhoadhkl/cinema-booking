"""
db.py: kết nối MySQL bằng mysql-connector-python, chỉ dùng SQL thuần.

Cách dùng trong code:
    rows = query_all("SELECT * FROM movies WHERE id = %s", (5,))
    row  = query_one("SELECT ...", (...))

    with transaction() as cur:      # tự COMMIT nếu thành công, ROLLBACK nếu lỗi
        cur.execute("UPDATE ...", (...))

Luôn truyền tham số qua %s, KHÔNG nối chuỗi SQL, để chống SQL injection.
"""
from contextlib import contextmanager

import mysql.connector
from mysql.connector import pooling

from app import config

_pool = None


def _connect_args():
    return dict(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        autocommit=True,
    )


def _get_pool():
    """Tạo pool (bể kết nối) một lần, dùng lại cho mọi request để chạy nhanh hơn."""
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="cinema_pool", pool_size=config.DB_POOL_SIZE, **_connect_args()
        )
    return _pool


@contextmanager
def get_connection():
    """Lấy một kết nối, đặt múi giờ Việt Nam, trả kết nối lại khi dùng xong."""
    try:
        conn = _get_pool().get_connection()
    except pooling.PoolError:
        # Pool đang bận hết: mở thêm một kết nối thường
        conn = mysql.connector.connect(**_connect_args())
    try:
        cur = conn.cursor()
        cur.execute("SET time_zone = %s", (config.DB_TIME_ZONE,))
        cur.close()
        yield conn
    finally:
        conn.close()  # với kết nối từ pool, close() là trả lại pool


def query_all(sql, params=()):
    """Chạy SELECT, trả về danh sách dict, ví dụ [{'id': 1, 'title': '...'}]."""
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        return rows


def query_one(sql, params=()):
    """Chạy SELECT, trả về một dict hoặc None nếu không có dòng nào."""
    rows = query_all(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction():
    """
    Mở một transaction. Mọi câu lệnh trong khối with chạy chung một transaction:
    - không có lỗi: COMMIT (lưu tất cả)
    - có lỗi: ROLLBACK (hủy tất cả), rồi ném lỗi ra ngoài
    """
    with get_connection() as conn:
        conn.start_transaction(isolation_level="READ COMMITTED")
        cur = conn.cursor(dictionary=True)
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()


def placeholders(items):
    """Tạo chuỗi '%s, %s, %s' cho câu IN (...) với số phần tử bằng len(items)."""
    return ", ".join(["%s"] * len(items))
