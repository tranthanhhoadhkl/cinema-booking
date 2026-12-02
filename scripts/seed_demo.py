"""
seed_demo.py: tạo vé và bình luận mẫu để dashboard và báo cáo có số liệu.
Chỉ dùng khi học / demo, KHÔNG chạy trên website thật.

    python scripts/seed_demo.py
"""
import random
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import query_all, query_one, transaction  # noqa: E402
from app.services.booking_service import new_booking_code  # noqa: E402

NAMES = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Minh Châu", "Phạm Quốc Dũng", "Hoàng Thu Hà",
         "Vũ Đức Huy", "Đặng Mai Lan", "Bùi Thanh Long", "Đỗ Ngọc Mai", "Ngô Gia Phúc"]
COMMENTS = [
    (5, "Phim rất hay, kịch bản chặt chẽ, diễn viên diễn xuất tốt."),
    (4, "Hình ảnh đẹp, âm thanh ổn. Đoạn giữa hơi chậm một chút."),
    (5, "Đáng tiền, sẽ giới thiệu cho bạn bè."),
    (3, "Tạm được, phần kết chưa thật sự thuyết phục."),
    (4, "Xem cùng gia đình rất vui, các bạn nhỏ thích lắm."),
    (2, "Không hợp gu của mình lắm, nhịp phim khá chậm."),
]


def main(seed=7):
    rnd = random.Random(seed)
    now = query_one("SELECT NOW() AS t")["t"]
    showtimes = query_all("SELECT id, room_id, start_time FROM showtimes ORDER BY start_time")
    prices = {r["seat_type"]: r["price"] for r in query_all("SELECT seat_type, price FROM prices")}
    count = 0
    with transaction() as cur:
        for st in showtimes:
            cur.execute("SELECT id, seat_code, seat_type FROM seats WHERE room_id = %s", (st["room_id"],))
            free = cur.fetchall()
            rnd.shuffle(free)
            for _ in range(rnd.randint(2, 9)):
                n = rnd.randint(1, 4)
                if len(free) < n:
                    break
                chosen, free = free[:n], free[n:]
                created = min(st["start_time"] - timedelta(hours=rnd.randint(1, 72)),
                              now - timedelta(minutes=rnd.randint(5, 4 * 24 * 60)))
                cancelled = rnd.random() < 0.12
                total = sum(prices[s["seat_type"]] for s in chosen)
                cur.execute(
                    "INSERT INTO bookings (code, showtime_id, customer_name, phone, total_amount, status, created_at, cancelled_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (new_booking_code(), st["id"], rnd.choice(NAMES), "09" + str(rnd.randint(10000000, 99999999)),
                     total, "cancelled" if cancelled else "booked", created,
                     created + timedelta(minutes=30) if cancelled else None),
                )
                booking_id = cur.lastrowid
                cur.executemany(
                    "INSERT INTO booking_seats (booking_id, showtime_id, seat_id, seat_type, price, is_active) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    [(booking_id, st["id"], s["id"], s["seat_type"], prices[s["seat_type"]], None if cancelled else 1)
                     for s in chosen],
                )
                if cancelled:
                    free.extend(chosen)
                count += 1
        for movie in query_all("SELECT id FROM movies"):
            for _ in range(rnd.randint(2, 5)):
                rating, content = rnd.choice(COMMENTS)
                cur.execute(
                    "INSERT INTO comments (movie_id, author_name, rating, content, created_at) VALUES (%s, %s, %s, %s, %s)",
                    (movie["id"], rnd.choice(NAMES), rating, content, now - timedelta(hours=rnd.randint(1, 200))),
                )
    print(f"Đã tạo {count} vé mẫu và bình luận mẫu")


if __name__ == "__main__":
    main()
