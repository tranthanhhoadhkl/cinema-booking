"""
Sinh file database/seed.sql từ dữ liệu mẫu database/du_lieu_mau.json.

Chạy:  python scripts/gen_seed.py
Chỉ cần chạy lại khi bạn sửa file JSON. File seed.sql đã có sẵn trong dự án.
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JSON_FILE = ROOT / "database" / "du_lieu_mau.json"
SQL_FILE = ROOT / "database" / "seed.sql"


def sql_str(value):
    """Đổi chuỗi Python thành chuỗi SQL an toàn (bọc nháy đơn, escape ký tự đặc biệt)."""
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return "'" + text + "'"


def to_vn_datetime(iso_text):
    """'2026-12-01T09:00:00+07:00' -> '2026-12-01 09:00:00' (giờ Việt Nam)."""
    dt = datetime.fromisoformat(iso_text)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def main():
    data = json.loads(JSON_FILE.read_text(encoding="utf-8"))
    lines = [
        "-- seed.sql: dữ liệu mẫu, sinh tự động bởi scripts/gen_seed.py từ du_lieu_mau.json",
        "-- Chạy SAU schema.sql. Không có vé, ghế giữ hay tài khoản admin trong file này.",
        "SET NAMES utf8mb4;",
        "SET time_zone = '+07:00';",
        "",
        "-- Bảng giá",
    ]
    for seat_type, price in data["prices"].items():
        lines.append(f"INSERT INTO prices (seat_type, price) VALUES ({sql_str(seat_type)}, {int(price)});")

    lines.append("")
    lines.append("-- Phòng chiếu và ghế")
    for room_id, room in enumerate(data["rooms"], start=1):
        rows = room["rows"]
        cols = room["seats_per_row"]
        lines.append(
            "INSERT INTO rooms (id, code, name, total_rows, total_cols) VALUES "
            f"({room_id}, {sql_str(room['code'])}, {sql_str('Phòng ' + room['code'])}, {len(rows)}, {cols});"
        )
        values = []
        for row in rows:
            seat_type = "vip" if row in room["vip_rows"] else "normal"
            for col in range(1, cols + 1):
                values.append(f"({room_id}, '{row}', {col}, '{row}{col}', '{seat_type}')")
        lines.append("INSERT INTO seats (room_id, row_label, col_num, seat_code, seat_type) VALUES")
        lines.append(",\n".join(values) + ";")

    lines.append("")
    lines.append("-- Phim")
    for m in data["movies"]:
        lines.append(
            "INSERT INTO movies (id, title, genre, duration, description, poster) VALUES "
            f"({int(m['id'])}, {sql_str(m['title'])}, {sql_str(m['genre'])}, {int(m['duration'])}, "
            f"{sql_str(m['description'])}, {sql_str('/' + m['poster'])});"
        )

    lines.append("")
    lines.append("-- Suất chiếu (giờ Việt Nam)")
    room_ids = {room["code"]: i for i, room in enumerate(data["rooms"], start=1)}
    values = []
    for s in data["showtimes"]:
        values.append(
            f"({int(s['id'])}, {int(s['movie_id'])}, {room_ids[s['room']]}, '{to_vn_datetime(s['start_time'])}')"
        )
    lines.append("INSERT INTO showtimes (id, movie_id, room_id, start_time) VALUES")
    lines.append(",\n".join(values) + ";")

    SQL_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Đã ghi", SQL_FILE)


if __name__ == "__main__":
    main()
