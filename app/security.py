"""
security.py: băm mật khẩu và xác thực quản trị viên.

- Mật khẩu được băm bằng bcrypt (có salt ngẫu nhiên, chậm có chủ đích để
  chống dò mật khẩu). Database chỉ lưu chuỗi băm, không lưu mật khẩu gốc.
- Sau khi đăng nhập, server trả về một token JWT có hạn dùng. Trình duyệt
  gửi token này trong header: Authorization: Bearer <token>
"""
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config
from app.db import query_one
from app.utils import error

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_token(admin) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(admin["id"]),
        "role": admin["role"],
        "iat": now,
        "exp": now + timedelta(minutes=config.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def get_current_admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    """
    Dependency của FastAPI: gắn vào mọi API quản trị.
    Không có token, token sai hoặc hết hạn -> 401.
    """
    if credentials is None:
        raise error(401, "Bạn cần đăng nhập quản trị")
    try:
        payload = jwt.decode(credentials.credentials, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise error(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    admin = query_one(
        "SELECT id, username, full_name, role, is_active FROM admins WHERE id = %s",
        (int(payload["sub"]),),
    )
    if admin is None or not admin["is_active"]:
        raise error(401, "Tài khoản không còn hiệu lực")
    return admin


def require_role(*roles):
    """Chỉ cho phép các vai trò trong roles. Ví dụ: Depends(require_role('admin'))."""

    def checker(admin=Depends(get_current_admin)):
        if admin["role"] not in roles:
            raise error(403, "Bạn không có quyền thực hiện thao tác này")
        return admin

    return checker


# ---------------------------------------------------------------------
# Giới hạn số lần thử đơn giản (lưu trong bộ nhớ) để chống dò mật khẩu và spam.
# Khi chạy nhiều tiến trình, mỗi tiến trình có bộ đếm riêng: đủ cho website nhỏ.
# ---------------------------------------------------------------------
_attempts = {}


def rate_limit(key: str, limit: int, window_seconds: int):
    now = time.time()
    recent = [t for t in _attempts.get(key, []) if now - t < window_seconds]
    if len(recent) >= limit:
        _attempts[key] = recent
        raise error(429, "Bạn thao tác quá nhiều lần, vui lòng thử lại sau ít phút")
    recent.append(now)
    _attempts[key] = recent


def reset_rate_limit(key: str):
    _attempts.pop(key, None)


def client_ip(request: Request) -> str:
    # Khi chạy sau Nginx, uvicorn --proxy-headers sẽ tự lấy IP thật của khách.
    return request.client.host if request.client else "unknown"
