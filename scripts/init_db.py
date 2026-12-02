"""
init_db.py: tạo database (nếu chưa có), tạo bảng và nạp dữ liệu mẫu.
CHẠY LẠI BẤT CỨ LÚC NÀO để đưa database về trạng thái ban đầu (xóa hết vé).

Cách dùng (trong thư mục gốc dự án, đã kích hoạt venv):
    python scripts/init_db.py                  # tạo bảng + dữ liệu mẫu
    python scripts/init_db.py --shift-to-today # dời lịch chiếu mẫu để bắt đầu từ hôm nay
    python scripts/init_db.py --demo           # thêm vé và bình luận mẫu để xem báo cáo

Tài khoản quản trị: đặt ADMIN_USERNAME và ADMIN_PASSWORD trong .env thì script
tự tạo, hoặc chạy riêng: python scripts/create_admin.py
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mysql.connector  # noqa: E402

from app import config  # noqa: E402


def split_sql(text):
    """Tách file SQL thành từng câu lệnh theo dấu ';' (bỏ qua ';' nằm trong chuỗi và chú thích)."""
    statements, buf, quote, i = [], [], None, 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\":
                buf.append(text[i + 1])
                i += 1
            elif ch == quote:
                quote = None
        elif ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
        elif text.startswith("--", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    if "".join(buf).strip():
        statements.append("".join(buf).strip())
    return statements


def run_file(cur, path):
    for stmt in split_sql(path.read_text(encoding="utf-8")):
        cur.execute(stmt)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shift-to-today", action="store_true", help="dời lịch chiếu mẫu để bắt đầu từ hôm nay")
    parser.add_argument("--demo", action="store_true", help="thêm vé và bình luận mẫu")
    args = parser.parse_args()

    conn = mysql.connector.connect(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
        password=config.DB_PASSWORD, charset="utf8mb4", collation="utf8mb4_unicode_ci",
    )
    cur = conn.cursor()
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{config.DB_NAME}` "
        f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    cur.execute(f"USE `{config.DB_NAME}`")
    cur.execute("SET time_zone = '+07:00'")

    print("1/3 Tạo bảng từ database/schema.sql")
    run_file(cur, ROOT / "database" / "schema.sql")
    print("2/3 Nạp dữ liệu mẫu từ database/seed.sql")
    run_file(cur, ROOT / "database" / "seed.sql")

    if args.shift_to_today:
        # Dời toàn bộ suất chiếu sao cho ngày đầu tiên là hôm nay (giữ nguyên giờ chiếu)
        cur.execute("SELECT DATEDIFF(CURDATE(), MIN(DATE(start_time))) FROM showtimes")
        days = cur.fetchone()[0] or 0
        # Cập nhật theo thứ tự để không đụng ràng buộc UNIQUE (phòng, giờ bắt đầu)
        order = "DESC" if days > 0 else "ASC"
        cur.execute(
            f"UPDATE showtimes SET start_time = DATE_ADD(start_time, INTERVAL %s DAY) ORDER BY start_time {order}",
            (days,),
        )
        print("    Đã dời lịch chiếu để bắt đầu từ hôm nay")
    conn.commit()

    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")
    if username and password:
        from app.security import hash_password
        cur.execute(
            "INSERT INTO admins (username, password_hash, full_name, role) VALUES (%s, %s, %s, 'admin')",
            (username, hash_password(password), "Quản trị viên"),
        )
        conn.commit()
        print(f"3/3 Đã tạo tài khoản quản trị '{username}' (mật khẩu lấy từ ADMIN_PASSWORD)")
    else:
        print("3/3 Chưa tạo tài khoản quản trị. Chạy: python scripts/create_admin.py")
    cur.close()
    conn.close()

    if args.demo:
        from scripts.seed_demo import main as seed_demo
        seed_demo()
    print("Xong.")


if __name__ == "__main__":
    main()
