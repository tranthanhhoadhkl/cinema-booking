"""
utils.py: các hàm dùng chung.
"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException


def to_json(value):
    """
    Đổi dữ liệu lấy từ MySQL sang dạng gửi được qua JSON:
    - datetime -> '2026-12-01T09:00:00+07:00' (ghi rõ giờ Việt Nam)
    - Decimal  -> int (tiền VNĐ không có phần lẻ)
    """
    if isinstance(value, list):
        return [to_json(v) for v in value]
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items()}
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M:%S") + "+07:00"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def error(status_code, message):
    """Tạo lỗi HTTP với thông báo tiếng Việt. Dùng: raise error(404, '...')"""
    return HTTPException(status_code=status_code, detail=message)


def paginate(page, page_size, total):
    total_pages = max(1, (total + page_size - 1) // page_size)
    return {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages}


def parse_date(text, field="date"):
    """Kiểm tra chuỗi ngày dạng YYYY-MM-DD."""
    if text is None or text == "":
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise error(400, f"{field} phải có dạng YYYY-MM-DD")
