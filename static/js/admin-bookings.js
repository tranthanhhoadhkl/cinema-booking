// Vé đã bán: tìm kiếm, lọc, xem chi tiết (chỉ đọc)
const filter = document.getElementById("filter");
const dlg = document.getElementById("dlg");
let page = 1;

async function load() {
  const qs = new URLSearchParams({ page, page_size: 15 });
  ["q", "movie_id", "date", "status"].forEach((k) => filter[k].value && qs.set(k, filter[k].value.trim()));
  const data = await adminApi("/api/admin/bookings?" + qs);
  const s = data.summary;
  document.getElementById("kpis").innerHTML = `
    <div class="kpi"><span>Số vé (theo bộ lọc)</span><strong>${s.total}</strong></div>
    <div class="kpi"><span>Vé còn hiệu lực</span><strong>${s.booked_count}</strong></div>
    <div class="kpi"><span>Vé đã hủy</span><strong>${s.cancelled_count}</strong></div>
    <div class="kpi"><span>Doanh thu vé hiệu lực</span><strong>${money(s.revenue)}</strong></div>`;
  document.getElementById("rows").innerHTML = data.items.map((b) => `
    <tr>
      <td class="mono">${esc(b.code)}</td>
      <td>${esc(b.customer_name)}<div class="muted small">${esc(b.phone)}</div></td>
      <td>${esc(b.movie_title)}<div class="muted small">${fmtTime(b.start_time)} ${fmtDate(b.start_time)} · Phòng ${esc(b.room_code)}</div></td>
      <td>${esc(b.seats)}</td>
      <td class="num">${money(b.total_amount)}</td>
      <td>${statusBadge(b.status)}</td>
      <td class="small">${fmtTime(b.created_at)} ${fmtDate(b.created_at)}</td>
      <td class="actions"><button class="btn btn-outline" data-code="${esc(b.code)}">Chi tiết</button></td>
    </tr>`).join("") || '<tr><td colspan="8" class="empty">Không có vé phù hợp</td></tr>';
  document.getElementById("count").textContent = `${data.total} vé`;
  renderPagination(document.getElementById("pages"), data.page, data.total_pages, (p) => { page = p; load(); });
  document.querySelectorAll("[data-code]").forEach((b) => b.addEventListener("click", () => detail(b.dataset.code)));
}

async function detail(code) {
  const b = await adminApi(`/api/admin/bookings/${encodeURIComponent(code)}`);
  document.getElementById("detail").innerHTML = `
    <div class="summary-row"><span class="muted">Mã vé</span><strong class="mono">${esc(b.code)}</strong></div>
    <div class="summary-row"><span class="muted">Trạng thái</span>${statusBadge(b.status)}</div>
    <div class="summary-row"><span class="muted">Khách hàng</span><strong>${esc(b.customer_name)}</strong></div>
    <div class="summary-row"><span class="muted">Số điện thoại</span><strong>${esc(b.phone)}</strong></div>
    <div class="summary-row"><span class="muted">Phim</span><strong>${esc(b.movie_title)}</strong></div>
    <div class="summary-row"><span class="muted">Suất chiếu</span><strong>${fmtDateTime(b.start_time)}</strong></div>
    <div class="summary-row"><span class="muted">Phòng</span><strong>${esc(b.room_code)}</strong></div>
    ${b.seats.map((s) => `<div class="summary-row small"><span>Ghế ${s.seat_code} · ${s.seat_type === "vip" ? "VIP" : "Thường"}</span><span>${money(s.price)}</span></div>`).join("")}
    <div class="summary-row"><span>Tổng tiền</span><span class="summary-total">${money(b.total_amount)}</span></div>
    <div class="summary-row small"><span class="muted">Đặt lúc</span><span>${fmtDateTime(b.created_at)}</span></div>
    ${b.cancelled_at ? `<div class="summary-row small"><span class="muted">Hủy lúc</span><span>${fmtDateTime(b.cancelled_at)}</span></div>` : ""}`;
  dlg.showModal();
}

dlg.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => dlg.close()));
filter.addEventListener("submit", (ev) => { ev.preventDefault(); page = 1; load(); });
fillMovieSelect(filter.movie_id).then(load).catch((e) => showAlert(document.getElementById("msg"), e.message));
