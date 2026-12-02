// Báo cáo doanh thu theo ngày / tháng
const filter = document.getElementById("filter");
filter.from.value = todayStr(-29);
filter.to.value = todayStr();

async function load() {
  const qs = new URLSearchParams({ from: filter.from.value, to: filter.to.value, group: filter.group.value });
  try {
    const r = await adminApi("/api/admin/reports/revenue?" + qs);
    showAlert(document.getElementById("msg"), "");
    const avg = r.series.length ? r.total_revenue / r.series.length : 0;
    document.getElementById("kpis").innerHTML = `
      <div class="kpi"><span>Tổng doanh thu</span><strong>${money(r.total_revenue)}</strong><small>${fmtDate(r.from + "T00:00")} đến ${fmtDate(r.to + "T00:00")}</small></div>
      <div class="kpi"><span>Số vé bán</span><strong>${r.total_bookings}</strong></div>
      <div class="kpi"><span>Số ghế bán</span><strong>${r.total_seats}</strong></div>
      <div class="kpi"><span>Trung bình mỗi ${r.group === "day" ? "ngày" : "tháng"}</span><strong>${money(Math.round(avg))}</strong></div>`;
    const label = (p) => (r.group === "day" ? p.slice(8, 10) + "/" + p.slice(5, 7) : p.slice(5, 7) + "/" + p.slice(0, 4));
    document.getElementById("chart-title").textContent = r.group === "day" ? "Doanh thu theo ngày" : "Doanh thu theo tháng";
    barChart(document.getElementById("chart"), r.series.map((s) => ({
      label: label(s.period), value: s.revenue, tip: `${money(s.revenue)}<br>${s.bookings} vé, ${s.seats} ghế`,
    })), { format: compactMoney, title: "Doanh thu" });
    document.getElementById("series").innerHTML = r.series.slice().reverse().map((s) => `
      <tr><td>${label(s.period)}</td><td class="num">${s.bookings}</td><td class="num">${s.seats}</td><td class="num">${money(s.revenue)}</td></tr>`).join("");
    document.getElementById("by-movie").innerHTML = r.by_movie.map((m) => `
      <tr><td>${esc(m.title)}</td><td class="num">${m.seats}</td><td class="num">${money(m.revenue)}</td></tr>`).join("")
      || '<tr><td colspan="3" class="empty">Chưa có dữ liệu</td></tr>';
  } catch (e) {
    showAlert(document.getElementById("msg"), e.message);
  }
}
filter.addEventListener("submit", (ev) => { ev.preventDefault(); load(); });
load();
