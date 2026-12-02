// Tra cứu vé theo mã vé hoặc số điện thoại
let mode = "code";
const input = document.getElementById("keyword");
const msgEl = document.getElementById("msg");
const results = document.getElementById("results");

document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
  mode = b.dataset.tab;
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
  input.value = "";
  input.placeholder = mode === "code" ? "Nhập mã vé gồm 8 ký tự" : "Nhập số điện thoại, ví dụ 0912345678";
  input.inputMode = mode === "code" ? "text" : "numeric";
  results.classList.add("hidden");
  showAlert(msgEl, "");
  input.focus();
}));

function row(b) {
  return `
    <div class="booking-item">
      <div>
        <div><strong>${esc(b.movie_title)}</strong> ${b.status === "booked" ? '<span class="badge badge-ok">Đã đặt</span>' : '<span class="badge badge-danger">Đã hủy</span>'}</div>
        <div class="muted small">Mã vé ${esc(b.code)} · ${fmtDateTime(b.start_time)} · Phòng ${esc(b.room_code)} · Ghế ${b.seats.map((s) => s.seat_code).join(", ")}</div>
      </div>
      <div class="toolbar"><strong>${money(b.total_amount)}</strong><a class="btn btn-outline" href="ticket.html?code=${encodeURIComponent(b.code)}">Xem vé</a></div>
    </div>`;
}

document.getElementById("lookup-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const value = input.value.trim();
  showAlert(msgEl, "");
  results.classList.add("hidden");
  try {
    let list;
    if (mode === "code") {
      if (!/^[A-Za-z0-9]{8}$/.test(value)) return showAlert(msgEl, "Mã vé gồm 8 ký tự chữ và số");
      list = [await api(`/api/bookings/${encodeURIComponent(value.toUpperCase())}`)];
    } else {
      if (!/^0\d{9}$/.test(value)) return showAlert(msgEl, "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0");
      list = await api(`/api/bookings?phone=${value}`);
    }
    if (!list.length) return showAlert(msgEl, "Không tìm thấy vé nào với số điện thoại này.", "info");
    results.innerHTML = list.map(row).join("");
    results.classList.remove("hidden");
  } catch (e) {
    showAlert(msgEl, e.message);
  }
});
