// Hiển thị vé và cho phép hủy vé
const code = (param("code") || "").toUpperCase();
const msgEl = document.getElementById("msg");

function statusBadge(b) {
  return b.status === "booked" ? '<span class="badge badge-ok">Đã đặt</span>' : '<span class="badge badge-danger">Đã hủy</span>';
}

async function load() {
  const b = await api(`/api/bookings/${encodeURIComponent(code)}`);
  if (param("new")) showAlert(msgEl, "Đặt vé thành công. Thông tin vé của bạn ở bên dưới.", "success");
  document.getElementById("ticket").innerHTML = `
    <div class="ticket">
      <div class="ticket-head">
        <div><div class="small" style="color:#9ca3af">Mã vé</div><div class="ticket-code">${esc(b.code)}</div></div>
        ${statusBadge(b)}
      </div>
      <div class="ticket-body">
        <div class="full"><span>Phim</span><strong style="font-size:19px">${esc(b.movie_title)}</strong></div>
        <div><span>Suất chiếu</span><strong>${fmtDateTime(b.start_time)}</strong></div>
        <div><span>Phòng</span><strong>${esc(b.room_code)}</strong></div>
        <div><span>Ghế</span><strong>${b.seats.map((s) => s.seat_code + (s.seat_type === "vip" ? " (VIP)" : "")).join(", ")}</strong></div>
        <div><span>Số lượng</span><strong>${b.seats.length} ghế</strong></div>
        <div><span>Khách hàng</span><strong>${esc(b.customer_name)}</strong></div>
        <div><span>Số điện thoại</span><strong>${esc(b.phone)}</strong></div>
        <div><span>Thời gian đặt</span><strong>${fmtDateTime(b.created_at)}</strong></div>
        ${b.cancelled_at ? `<div><span>Thời gian hủy</span><strong>${fmtDateTime(b.cancelled_at)}</strong></div>` : ""}
      </div>
      <div class="ticket-foot">
        <div><span class="muted small">Tổng tiền</span><div class="summary-total">${money(b.total_amount)}</div></div>
        <div class="toolbar">
          <a class="btn btn-outline" href="lookup.html">Tra cứu vé khác</a>
          ${b.can_cancel ? '<button class="btn btn-danger" id="cancel">Hủy vé</button>' : ""}
        </div>
      </div>
    </div>
    ${!b.can_cancel && b.status === "booked" ? '<p class="muted small" style="text-align:center">Suất chiếu đã bắt đầu nên không thể hủy vé.</p>' : ""}`;

  const cancelBtn = document.getElementById("cancel");
  if (cancelBtn) {
    // Bấm 2 lần để xác nhận, tránh hủy nhầm
    cancelBtn.addEventListener("click", async () => {
      if (!cancelBtn.dataset.confirm) {
        cancelBtn.dataset.confirm = "1";
        cancelBtn.textContent = "Bấm lần nữa để xác nhận hủy";
        return;
      }
      cancelBtn.disabled = true;
      try {
        await api(`/api/bookings/${encodeURIComponent(code)}/cancel`, { method: "POST" });
        history.replaceState(null, "", `?code=${code}`);
        await load();
        showAlert(msgEl, "Đã hủy vé. Ghế đã được trả lại.", "success");
      } catch (e) {
        showAlert(msgEl, e.message);
        cancelBtn.disabled = false;
      }
    });
  }
}

if (!code) showAlert(msgEl, "Thiếu mã vé.");
else load().catch((e) => showAlert(msgEl, e.message));
