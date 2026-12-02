"""
smoke_test.py: kiểm tra nhanh các nghiệp vụ chính qua API (server phải đang chạy).

    python scripts/smoke_test.py                          # mặc định http://127.0.0.1:8000
    python scripts/smoke_test.py https://ten-mien-cua-ban.vn
    ADMIN_USERNAME=admin ADMIN_PASSWORD=... python scripts/smoke_test.py   # thêm phần quản trị

Chỉ dùng thư viện chuẩn của Python. Script sẽ tạo vài vé thử rồi hủy chúng.
"""
import json
import os
import sys
import threading
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
passed = failed = 0


def call(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, json.loads(res.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def check(name, condition, info=""):
    global passed, failed
    if condition:
        passed += 1
        print("  OK   ", name)
    else:
        failed += 1
        print("  LỖI  ", name, info)


def main():
    print("Kiểm tra", BASE)
    status, movies = call("GET", "/api/movies?page_size=3")
    check("Danh sách phim", status == 200 and movies["items"], movies)
    check("Phân trang", movies.get("page_size") == 3 and movies.get("total", 0) >= 1)

    status, data = call("GET", "/api/showtimes")
    upcoming = [s for s in data["items"] if not s["started"] and s["available_seats"] >= 6]
    if not upcoming:
        print("Không còn suất chiếu sắp tới. Chạy: python scripts/init_db.py --shift-to-today")
        sys.exit(1)
    st = upcoming[-1]["id"]
    status, seat_map = call("GET", f"/api/showtimes/{st}/seats")
    free = [s["seat_code"] for s in seat_map["seats"] if s["status"] == "available"]
    a, b, c = free[0], free[1], free[2]

    # Giữ ghế
    status, hold1 = call("POST", f"/api/showtimes/{st}/holds", {"seats": [a, b]})
    check("Giữ 2 ghế", status == 200 and hold1["seconds_left"] > 0, hold1)
    status, res = call("POST", f"/api/showtimes/{st}/holds", {"seats": [b]})
    check("Người khác giữ ghế đang bị giữ -> 409", status == 409, res)

    # Đặt vé sai dữ liệu
    bad = {"showtime_id": st, "customer_name": "Test", "phone": "12345", "seats": [a]}
    status, res = call("POST", "/api/bookings", bad)
    check("Số điện thoại sai -> 422", status == 422, res)
    status, res = call("POST", "/api/bookings", {**bad, "phone": "0912345678", "customer_name": "  "})
    check("Họ tên rỗng -> 422", status == 422, res)
    status, res = call("POST", "/api/bookings", {**bad, "phone": "0912345678", "hold_token": None})
    check("Đặt ghế người khác đang giữ -> 409", status == 409, res)

    # Đặt vé đúng
    good = {"showtime_id": st, "customer_name": "Khách Kiểm Thử", "phone": "0912345678",
            "seats": [a, b], "hold_token": hold1["hold_token"]}
    status, ticket = call("POST", "/api/bookings", good)
    check("Đặt vé thành công -> 201", status == 201, ticket)
    expected = sum(s["price"] for s in seat_map["seats"] if s["seat_code"] in (a, b))
    check("Server tự tính tổng tiền", ticket.get("total_amount") == expected, ticket)
    code = ticket.get("code")

    status, res = call("POST", "/api/bookings", {**good, "seats": [b, c], "hold_token": None})
    check("Một ghế trùng -> từ chối toàn bộ (409)", status == 409, res)
    status, seat_map2 = call("GET", f"/api/showtimes/{st}/seats")
    c_status = [s["status"] for s in seat_map2["seats"] if s["seat_code"] == c][0]
    check("Ghế còn lại không bị đặt lẻ", c_status == "available", c_status)

    # Tra cứu
    status, res = call("GET", f"/api/bookings/{code}")
    check("Tra cứu theo mã", status == 200 and res["code"] == code)
    status, res = call("GET", "/api/bookings?phone=0912345678")
    check("Tra cứu theo số điện thoại", status == 200 and any(x["code"] == code for x in res))

    # Đặt đồng thời: 5 người cùng đặt ghế c, chỉ 1 người thành công
    results = []

    def worker(i):
        results.append(call("POST", "/api/bookings", {**good, "seats": [c], "hold_token": None,
                                                    "customer_name": f"Đồng thời {i}"}))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    ok = [r for r in results if r[0] == 201]
    check("Đặt đồng thời: đúng 1 vé thành công", len(ok) == 1 and all(r[0] == 409 for r in results if r[0] != 201),
          [r[0] for r in results])

    # Hủy vé
    status, res = call("POST", f"/api/bookings/{code}/cancel")
    check("Hủy vé", status == 200 and res["status"] == "cancelled", res)
    status, res = call("POST", f"/api/bookings/{code}/cancel")
    check("Hủy lần 2 -> 400", status == 400, res)
    status, seat_map3 = call("GET", f"/api/showtimes/{st}/seats")
    freed = {s["seat_code"]: s["status"] for s in seat_map3["seats"]}
    check("Ghế trở về trống sau khi hủy", freed[a] == "available" and freed[b] == "available", freed)
    for _, r in ok:
        call("POST", f"/api/bookings/{r['code']}/cancel")

    # Bình luận
    status, res = call("POST", "/api/movies/1/comments", {"author_name": "Kiểm thử", "rating": 6, "content": "Hay"})
    check("Điểm 6 sao -> 422", status == 422, res)
    status, res = call("POST", "/api/movies/1/comments", {"author_name": "Kiểm thử", "rating": 5, "content": "   "})
    check("Bình luận rỗng -> 422", status == 422, res)

    # Quản trị
    status, res = call("GET", "/api/admin/dashboard")
    check("API quản trị không có token -> 401", status == 401, res)
    user, pw = os.getenv("ADMIN_USERNAME"), os.getenv("ADMIN_PASSWORD")
    if user and pw:
        status, res = call("POST", "/api/admin/login", {"username": user, "password": pw})
        check("Đăng nhập quản trị", status == 200, res)
        token = res.get("token")
        for path in ("/api/admin/dashboard", "/api/admin/movies", "/api/admin/showtimes", "/api/admin/bookings",
                     "/api/admin/comments", "/api/admin/reports/occupancy", "/api/admin/reports/revenue"):
            status, res = call("GET", path, token=token)
            check("GET " + path, status == 200, res)
    else:
        print("  (bỏ qua phần quản trị: chưa đặt ADMIN_USERNAME / ADMIN_PASSWORD)")

    print(f"\nKết quả: {passed} đạt, {failed} lỗi")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
