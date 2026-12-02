"""
create_admin.py: tạo (hoặc đặt lại mật khẩu) tài khoản quản trị.
Mật khẩu được nhập ẩn trên terminal và lưu dưới dạng băm bcrypt.

    python scripts/create_admin.py
    python scripts/create_admin.py --role staff
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import query_one, transaction  # noqa: E402
from app.security import hash_password  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--username")
    parser.add_argument("--full-name", default="")
    parser.add_argument("--role", choices=["admin", "staff"], default="admin")
    args = parser.parse_args()

    username = (args.username or input("Tên đăng nhập: ")).strip()
    if not 3 <= len(username) <= 50:
        sys.exit("Tên đăng nhập phải từ 3 đến 50 ký tự")
    password = getpass.getpass("Mật khẩu (ít nhất 8 ký tự): ")
    if not 8 <= len(password.encode("utf-8")) <= 72:
        sys.exit("Mật khẩu phải từ 8 đến 72 byte")
    if password != getpass.getpass("Nhập lại mật khẩu: "):
        sys.exit("Hai lần nhập không khớp")

    password_hash = hash_password(password)
    with transaction() as cur:
        if query_one("SELECT id FROM admins WHERE username = %s", (username,)):
            cur.execute(
                "UPDATE admins SET password_hash = %s, role = %s, is_active = 1 WHERE username = %s",
                (password_hash, args.role, username),
            )
            print("Đã đặt lại mật khẩu cho", username)
        else:
            cur.execute(
                "INSERT INTO admins (username, password_hash, full_name, role) VALUES (%s, %s, %s, %s)",
                (username, password_hash, args.full_name or username, args.role),
            )
            print("Đã tạo tài khoản", username, "với vai trò", args.role)


if __name__ == "__main__":
    main()
