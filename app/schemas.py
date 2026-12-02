"""
schemas.py: mô tả dữ liệu frontend gửi lên (dùng Pydantic).

FastAPI tự kiểm tra dữ liệu theo các lớp này. Dữ liệu sai sẽ bị từ chối
với mã 422 trước khi chạm tới database. Các hàm field_validator bổ sung
thêm quy tắc nghiệp vụ (họ tên, số điện thoại, danh sách ghế...).
"""
import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app import config

PHONE_RE = re.compile(r"^0\d{9}$")          # 10 chữ số, bắt đầu bằng 0
SEAT_RE = re.compile(r"^[A-F][1-8]$")        # A1 ... F8
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: str) -> str:
    """Bỏ khoảng trắng thừa ở hai đầu và ký tự điều khiển vô hình."""
    return CONTROL_CHARS.sub("", value or "").strip()


def check_phone(value: str) -> str:
    value = (value or "").strip()
    if not PHONE_RE.match(value):
        raise ValueError("Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0")
    return value


def check_seat_codes(codes: List[str]) -> List[str]:
    cleaned = []
    for code in codes:
        code = (code or "").strip().upper()
        if not SEAT_RE.match(code):
            raise ValueError(f"Mã ghế không hợp lệ: {code}")
        if code in cleaned:
            raise ValueError(f"Ghế {code} bị chọn trùng")
        cleaned.append(code)
    return cleaned


# ------------------------- Khách hàng -------------------------

class HoldRequest(BaseModel):
    seats: List[str] = Field(default_factory=list, max_length=config.MAX_SEATS_PER_BOOKING)
    hold_token: Optional[str] = Field(default=None, max_length=32)

    _seats = field_validator("seats")(check_seat_codes)


class BookingRequest(BaseModel):
    showtime_id: int = Field(gt=0)
    customer_name: str
    phone: str
    seats: List[str] = Field(min_length=1, max_length=config.MAX_SEATS_PER_BOOKING)
    hold_token: Optional[str] = Field(default=None, max_length=32)

    @field_validator("customer_name")
    @classmethod
    def check_name(cls, v):
        v = clean_text(v)
        if not 1 <= len(v) <= 100:
            raise ValueError("Họ tên phải từ 1 đến 100 ký tự")
        return v

    _phone = field_validator("phone")(check_phone)
    _seats = field_validator("seats")(check_seat_codes)


class CommentRequest(BaseModel):
    author_name: str
    rating: int = Field(ge=1, le=5)
    content: str

    @field_validator("author_name")
    @classmethod
    def check_author(cls, v):
        v = clean_text(v)
        if not 1 <= len(v) <= 100:
            raise ValueError("Tên người bình luận phải từ 1 đến 100 ký tự")
        return v

    @field_validator("content")
    @classmethod
    def check_content(cls, v):
        v = clean_text(v)
        if len(v) < 2:
            raise ValueError("Nội dung bình luận không được để trống")
        if len(v) > 1000:
            raise ValueError("Nội dung bình luận tối đa 1000 ký tự")
        return v


# ------------------------- Quản trị -------------------------

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=72)


class MovieIn(BaseModel):
    title: str
    genre: str
    duration: int = Field(ge=1, le=600)
    description: str = ""
    poster: str = ""

    @field_validator("title")
    @classmethod
    def check_title(cls, v):
        v = clean_text(v)
        if not 1 <= len(v) <= 200:
            raise ValueError("Tên phim phải từ 1 đến 200 ký tự")
        return v

    @field_validator("genre")
    @classmethod
    def check_genre(cls, v):
        parts = [clean_text(p) for p in (v or "").split(",")]
        parts = [p for p in parts if p]
        if not parts:
            raise ValueError("Cần ít nhất một thể loại")
        v = ", ".join(parts)  # chuẩn hóa: "Hành động, Phiêu lưu"
        if len(v) > 200:
            raise ValueError("Thể loại quá dài")
        return v

    @field_validator("description")
    @classmethod
    def check_description(cls, v):
        v = clean_text(v)
        if len(v) > 5000:
            raise ValueError("Mô tả tối đa 5000 ký tự")
        return v

    @field_validator("poster")
    @classmethod
    def check_poster(cls, v):
        v = clean_text(v)
        if len(v) > 255:
            raise ValueError("Đường dẫn poster quá dài")
        if v and not (v.startswith("/") or v.startswith("https://") or v.startswith("http://")):
            raise ValueError("Poster phải là đường dẫn bắt đầu bằng / hoặc http(s)://")
        return v


class ShowtimeIn(BaseModel):
    movie_id: int = Field(gt=0)
    room_code: str = Field(min_length=1, max_length=10)
    start_time: datetime  # ví dụ "2026-12-10T19:30" (giờ Việt Nam)

    @field_validator("start_time")
    @classmethod
    def drop_timezone(cls, v):
        # Quy ước: giờ nhập là giờ Việt Nam. Nếu có kèm múi giờ thì đổi về +07:00.
        if v.tzinfo is not None:
            from datetime import timedelta, timezone
            v = v.astimezone(timezone(timedelta(hours=7))).replace(tzinfo=None)
        return v.replace(second=0, microsecond=0)


class CommentStatusIn(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def check_status(cls, v):
        if v not in ("visible", "hidden"):
            raise ValueError("Trạng thái chỉ nhận 'visible' hoặc 'hidden'")
        return v
