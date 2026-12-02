// Xác nhận đặt vé: nhập họ tên, số điện thoại rồi gửi POST /api/bookings
const showtimeId = Number(param("showtime_id"));
const TOKEN_KEY = "hold:" + showtimeId;
const token = sessionStorage.getItem(TOKEN_KEY);
const msgEl = document.getElementById("msg");
let mySeats = [];
let deadline = 0;
let timer = null;

document.getElementById("back").href = `seats.html?showtime_id=${showtimeId}`;

async function load() {
  const map = await api(`/api/showtimes/${showtimeId}/seats?hold_token=${encodeURIComponent(token || "")}`);
  const st = map.showtime;
  document.getElementById("crumb").innerHTML =
    `<a href="movie.html?id=${st.movie_id}">${esc(st.movie_title)}</a> / <a href="seats.html?showtime_id=${showtimeId}">Chọn ghế</a> / Xác nhận`;
  const mine = map.seats.filter((s) => s.status === "mine");
  mySeats = mine.map((s) => s.seat_code);
  if (!mine.length || !map.my_hold) {
    document.getElementById("submit").disabled = true;
    msgEl.innerHTML = `<div class="alert alert-error">Bạn chưa giữ ghế nào hoặc thời gian giữ ghế đã hết.
      <a href="seats.html?showtime_id=${showtimeId}"><strong>Chọn ghế lại</strong></a></div>`;
  } else {
    deadline = Date.now() + map.my_hold.seconds_left * 1000;
    document.getElementById("countdown").classList.remove("hidden");
    tick();
    timer = setInterval(tick, 1000);
  }
  const total = mine.reduce((sum, s) => sum + s.price, 0);
  document.getElementById("summary").innerHTML = `
    <h3>${esc(st.movie_title)}</h3>
    <div class="summary-row"><span class="muted">Suất chiếu</span><strong>${fmtDateTime(st.start_time)}</strong></div>
    <div class="summary-row"><span class="muted">Phòng</span><strong>${esc(st.room_code)}</strong></div>
    ${mine.map((s) => `<div class="summary-row small"><span>Ghế ${s.seat_code} · ${s.seat_type === "vip" ? "VIP" : "Thường"}</span><span>${money(s.price)}</span></div>`).join("")}
    <div class="summary-row"><span>Tổng tiền</span><span class="summary-total">${money(total)}</span></div>
    <p class="hint">Tổng tiền cuối cùng do hệ thống tính theo bảng giá hiện hành.</p>`;
}

function tick() {
  const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
  document.getElementById("countdown-time").textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)}`;
  if (left <= 0) {
    clearInterval(timer);
    document.getElementById("submit").disabled = true;
    sessionStorage.removeItem(TOKEN_KEY);
    msgEl.innerHTML = `<div class="alert alert-error">Đã hết thời gian giữ ghế.
      <a href="seats.html?showtime_id=${showtimeId}"><strong>Chọn ghế lại</strong></a></div>`;
  }
}

document.getElementById("booking-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const formMsg = document.getElementById("form-msg");
  const customer_name = document.getElementById("name").value.trim();
  const phone = document.getElementById("phone").value.trim();
  if (customer_name.length < 1 || customer_name.length > 100) return showAlert(formMsg, "Họ tên phải từ 1 đến 100 ký tự");
  if (!/^0\d{9}$/.test(phone)) return showAlert(formMsg, "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0");
  const btn = document.getElementById("submit");
  btn.disabled = true;
  btn.textContent = "Đang xử lý...";
  try {
    // Chỉ gửi mã ghế, KHÔNG gửi giá: server tự tính tiền từ bảng prices trong MySQL
    const ticket = await api("/api/bookings", {
      method: "POST",
      body: { showtime_id: showtimeId, customer_name, phone, seats: mySeats, hold_token: token },
    });
    sessionStorage.removeItem(TOKEN_KEY);
    location.href = `ticket.html?code=${ticket.code}&new=1`;
  } catch (e) {
    showAlert(formMsg, e.message);
    btn.disabled = false;
    btn.textContent = "Xác nhận đặt vé";
  }
});

load().catch((e) => showAlert(msgEl, e.message));
