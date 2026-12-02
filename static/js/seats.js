// Sơ đồ ghế: chọn / bỏ chọn ghế, giữ ghế 5 phút, đếm ngược, tính tổng tiền
const showtimeId = Number(param("showtime_id"));
const TOKEN_KEY = "hold:" + showtimeId;
let seatMap = null;          // dữ liệu từ GET /api/showtimes/{id}/seats
let selected = new Set();    // các ghế mình đang giữ
let deadline = 0;            // thời điểm hết hạn giữ ghế (ms)
let busy = false;
let timer = null;

const msgEl = document.getElementById("msg");

async function loadMap() {
  const token = sessionStorage.getItem(TOKEN_KEY) || "";
  seatMap = await api(`/api/showtimes/${showtimeId}/seats?hold_token=${encodeURIComponent(token)}`);
  const st = seatMap.showtime;
  document.getElementById("title").textContent = st.movie_title;
  document.getElementById("subtitle").textContent = `${fmtDateTime(st.start_time)} · Phòng ${st.room_code} · ${st.duration} phút`;
  document.getElementById("crumb").innerHTML =
    `<a href="movie.html?id=${st.movie_id}">${esc(st.movie_title)}</a> / <a href="showtimes.html?movie_id=${st.movie_id}">Lịch chiếu</a> / Chọn ghế`;
  if (st.started) showAlert(msgEl, "Suất chiếu đã bắt đầu, không thể đặt vé.");

  // Ghế có trạng thái "mine" là ghế mình đang giữ (ví dụ khi tải lại trang)
  selected = new Set(seatMap.seats.filter((s) => s.status === "mine").map((s) => s.seat_code));
  if (seatMap.my_hold && selected.size) startCountdown(seatMap.my_hold.seconds_left);
  else stopCountdown();
  render();
}

function render() {
  const rows = {};
  seatMap.seats.forEach((s) => (rows[s.row_label] = rows[s.row_label] || []).push(s));
  const disabled = seatMap.showtime.started;
  const half = Math.ceil((seatMap.seats.length / Object.keys(rows).length) / 2);
  document.getElementById("seat-map").innerHTML = Object.entries(rows).map(([row, seats]) => `
    <div class="seat-row">
      <span class="row-label">${row}</span>
      ${seats.map((s) => {
        const cls = ["seat", s.seat_type === "vip" ? "vip" : ""];
        if (selected.has(s.seat_code)) cls.push("selected");
        else if (s.status === "booked") cls.push("booked");
        else if (s.status === "held") cls.push("held");
        if (s.col_num === half) cls.push("aisle");
        const blocked = disabled || s.status === "booked" || s.status === "held";
        const label = `${s.seat_code}, ${s.seat_type === "vip" ? "ghế VIP" : "ghế thường"}, ${money(s.price)}`;
        return `<button class="${cls.join(" ")}" data-code="${s.seat_code}" ${blocked ? "disabled" : ""} title="${label}" aria-label="${label}">${s.seat_code}</button>`;
      }).join("")}
      <span class="row-label">${row}</span>
    </div>`).join("");
  document.querySelectorAll(".seat:not([disabled])").forEach((b) => b.addEventListener("click", () => toggle(b.dataset.code)));
  renderSummary();
}

function renderSummary() {
  const chosen = seatMap.seats.filter((s) => selected.has(s.seat_code));
  const total = chosen.reduce((sum, s) => sum + s.price, 0);   // chỉ để hiển thị, server sẽ tự tính lại
  document.getElementById("summary").innerHTML = `
    <div class="summary-row"><span class="muted">Suất chiếu</span><strong>${fmtTime(seatMap.showtime.start_time)} ${fmtDate(seatMap.showtime.start_time)}</strong></div>
    <div class="summary-row"><span class="muted">Phòng</span><strong>${esc(seatMap.showtime.room_code)}</strong></div>
    <div class="summary-row"><span class="muted">Ghế đã chọn</span><strong>${chosen.length ? chosen.map((s) => s.seat_code).join(", ") : "Chưa chọn"}</strong></div>
    ${chosen.map((s) => `<div class="summary-row small"><span>${s.seat_code} · ${s.seat_type === "vip" ? "VIP" : "Thường"}</span><span>${money(s.price)}</span></div>`).join("")}
    <div class="summary-row"><span>Tổng tiền</span><span class="summary-total">${money(total)}</span></div>`;
  document.getElementById("continue").disabled = chosen.length === 0;
}

async function toggle(code) {
  if (busy) return;
  const next = new Set(selected);
  next.has(code) ? next.delete(code) : next.add(code);
  if (next.size > 8) return showAlert(msgEl, "Mỗi lần đặt tối đa 8 ghế.");
  busy = true;
  // Cập nhật giao diện ngay để người dùng thấy phản hồi tức thì
  const previous = selected;
  selected = next;
  render();
  try {
    // Gửi TOÀN BỘ danh sách ghế muốn giữ. Server giữ thêm ghế mới và trả ghế đã bỏ chọn.
    const res = await api(`/api/showtimes/${showtimeId}/holds`, {
      method: "POST",
      body: { seats: [...next], hold_token: sessionStorage.getItem(TOKEN_KEY) },
    });
    sessionStorage.setItem(TOKEN_KEY, res.hold_token);
    showAlert(msgEl, "");
    if (res.seats.length) startCountdown(res.seconds_left);
    else stopCountdown();
  } catch (e) {
    selected = previous;
    showAlert(msgEl, e.message);
    await loadMap();   // 409: ghế vừa bị người khác giữ/đặt -> tải lại sơ đồ
  } finally {
    busy = false;
    render();
  }
}

function startCountdown(seconds) {
  deadline = Date.now() + seconds * 1000;
  document.getElementById("countdown").classList.remove("hidden");
  clearInterval(timer);
  tick();
  timer = setInterval(tick, 1000);
}

function stopCountdown() {
  clearInterval(timer);
  document.getElementById("countdown").classList.add("hidden");
}

function tick() {
  const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
  document.getElementById("countdown-time").textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)}`;
  if (left <= 0) {
    stopCountdown();
    sessionStorage.removeItem(TOKEN_KEY);
    showAlert(msgEl, "Đã hết thời gian giữ ghế. Ghế đã được trả lại, vui lòng chọn lại.");
    loadMap();
  }
}

document.getElementById("continue").addEventListener("click", () => {
  location.href = `confirm.html?showtime_id=${showtimeId}`;
});

// Cập nhật sơ đồ mỗi 15 giây để thấy ghế người khác vừa giữ hoặc đặt
setInterval(() => { if (!busy && !document.hidden) loadMap().catch(() => {}); }, 15000);

loadMap().catch((e) => showAlert(msgEl, e.message));
