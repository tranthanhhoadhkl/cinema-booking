"""
admin_auth.py: đăng nhập quản trị.
  POST /api/admin/login   nhận username/password, trả về token
  GET  /api/admin/me      thông tin tài khoản đang đăng nhập
"""
from fastapi import APIRouter, Depends, Request

from app.db import query_one
from app.schemas import LoginRequest
from app.security import (client_ip, create_token, get_current_admin, rate_limit,
                          reset_rate_limit, verify_password)
from app.utils import error

router = APIRouter(prefix="/api/admin", tags=["Quản trị - Đăng nhập"])


@router.post("/login")
def login(body: LoginRequest, request: Request):
    # Tối đa 5 lần sai trong 5 phút cho mỗi IP + tài khoản
    key = f"login:{client_ip(request)}:{body.username.lower()}"
    rate_limit(key, limit=5, window_seconds=300)

    admin = query_one(
        "SELECT id, username, password_hash, full_name, role, is_active FROM admins WHERE username = %s",
        (body.username.strip(),),
    )
    # Cùng một thông báo cho "sai tên" và "sai mật khẩu" để không lộ tài khoản nào tồn tại
    if admin is None or not admin["is_active"] or not verify_password(body.password, admin["password_hash"]):
        raise error(401, "Tên đăng nhập hoặc mật khẩu không đúng")

    reset_rate_limit(key)
    return {
        "token": create_token(admin),
        "admin": {"username": admin["username"], "full_name": admin["full_name"], "role": admin["role"]},
    }


@router.get("/me")
def me(admin=Depends(get_current_admin)):
    return {"username": admin["username"], "full_name": admin["full_name"], "role": admin["role"]}
