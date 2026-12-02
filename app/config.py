
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")  # nạp các dòng KEY=VALUE trong .env vào biến môi trường


def _required(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Thiếu biến môi trường {name}. Hãy kiểm tra file .env")
    return value


DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = _required("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = _required("DB_NAME")
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))

# Khóa bí mật để ký token đăng nhập quản trị. Bắt buộc phải đặt.
JWT_SECRET = _required("JWT_SECRET")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))

# Thời gian giữ ghế (giây), mặc định 5 phút
HOLD_SECONDS = int(os.getenv("HOLD_SECONDS", "300"))

# Khoảng nghỉ tối thiểu giữa hai suất trong cùng phòng (dọn dẹp), tính bằng phút
CLEANUP_MINUTES = int(os.getenv("CLEANUP_MINUTES", "15"))

# Số ghế tối đa trong một vé
MAX_SEATS_PER_BOOKING = int(os.getenv("MAX_SEATS_PER_BOOKING", "8"))

# Múi giờ Việt Nam, dùng cho mọi kết nối MySQL
DB_TIME_ZONE = "+07:00"

STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = STATIC_DIR / "uploads"
